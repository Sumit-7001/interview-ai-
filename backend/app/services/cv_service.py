"""Face framing and optional expression estimates for recorded answers."""
import asyncio
import base64
import logging
import os
from functools import lru_cache
from threading import Lock
from typing import Dict, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)
MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models", "emotion-ferplus-8.onnx")
CV_LIBS_AVAILABLE = all(
    os.path.isfile(os.path.join(cv2.data.haarcascades, f"haarcascade_{name}.xml"))
    for name in ("frontalface_default", "frontalface_alt2", "profileface", "eye")
)
# OpenCV classifiers and the ONNX network share mutable inference buffers.
_inference_lock = Lock()
FrameResult = Tuple[Optional[str], Dict[str, float], bool, Optional[float], bool]


@lru_cache(maxsize=None)
def _cascade(name):
    classifier = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, f"haarcascade_{name}.xml"))
    if classifier.empty():
        raise RuntimeError(f"Missing OpenCV classifier: {name}")
    return classifier


@lru_cache(maxsize=1)
def _get_onnx_net():
    try:
        return cv2.dnn.readNetFromONNX(MODEL_PATH)
    except cv2.error:
        logger.warning("Expression model unavailable")
        return None


def decode_base64_to_cv2(frame):
    if not frame:
        raise ValueError("Missing camera frame")
    encoded = frame.partition(",")[2] if "," in frame else frame
    raw = base64.b64decode(encoded, validate=True)
    if not raw:
        raise ValueError("Empty camera frame")
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Invalid camera frame")
    return image


def _find_face(gray):
    height, width = gray.shape
    minimum = max(30, min(height, width) // 8)
    # Low light and backlighting can hide the edges used by the frontal detector.
    # Retry with locally normalized contrast and a second classifier before profiles.
    normal = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    for name, frame, flipped in (
        ("frontalface_default", gray, False),
        ("frontalface_alt2", normal, False),
        ("frontalface_default", normal, False),
        ("profileface", normal, False),
        ("profileface", cv2.flip(normal, 1), True),
    ):
        faces = _cascade(name).detectMultiScale(
            frame, scaleFactor=1.07, minNeighbors=5, minSize=(minimum, minimum)
        )
        if len(faces):
            x, y, w, h = map(int, max(faces, key=lambda rect: rect[2] * rect[3]))
            if flipped:
                x = width - x - w
            return (x, y, w, h), normal, name == "profileface"
    return None


def _expression(face):
    net = _get_onnx_net()
    if net is None:
        return None, {}
    try:
        resized = cv2.resize(face, (64, 64)).astype(np.float32)
        net.setInput(resized.reshape(1, 1, 64, 64))
        logits = net.forward().reshape(-1)
        exp = np.exp(logits - np.max(logits))
        weights = exp / exp.sum()
        names = ("neutral", "happy", "surprise", "sad", "angry", "disgust", "fear", "contempt")
        if len(weights) != len(names) or not np.isfinite(weights).all():
            return None, {}
        probs = {name: round(float(p * 100), 1) for name, p in zip(names, weights)}
        return max(probs, key=probs.get), probs
    except cv2.error:
        logger.warning("Expression inference failed")
        return None, {}


def _analyze(frame: str) -> FrameResult:
    img = decode_base64_to_cv2(frame)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    height, width = gray.shape
    if max(height, width) > 640:
        scale = 640 / max(height, width)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        height, width = gray.shape

    with _inference_lock:
        detection = _find_face(gray)
        if detection is None:
            return None, {}, False, None, False

        (x, y, w, h), normalized, profile = detection
        upper = normalized[y + h // 8:y + int(h * .63), x:x + w]
        minimum = max(8, w // 10)
        eyes = _cascade("eye").detectMultiScale(
            upper, scaleFactor=1.08, minNeighbors=3, minSize=(minimum, minimum)
        )
        # Framing and eye visibility are only a proxy, not direct gaze tracking.
        # When the eyes cannot be resolved, leave this sample out of the score.
        score = None
        if len(eyes) and not profile:
            dx = abs(2 * x + w - width) / width
            dy = abs(2 * y + h - height) / height
            penalty = max(0, max(dx, dy) - .35) * 40
            score = round((96 if len(eyes) >= 2 else 80) - penalty, 1)
        label, probabilities = _expression(gray[y:y + h, x:x + w])
        return label, probabilities, bool(len(eyes)), score, True


async def analyze_emotion(base64_frame: str) -> FrameResult:
    return await asyncio.to_thread(_analyze, base64_frame)
