"""Regression tests for camera sampling using the project's bundled sample image."""
import base64
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

import cv2
import numpy as np

from app.services.cv_service import analyze_emotion


def encode(frame):
    encoded, jpeg = cv2.imencode(".jpg", frame)
    assert encoded
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()


class CameraTests(IsolatedAsyncioTestCase):
    async def test_missing_frame_and_blank_frame_are_different(self):
        with self.assertRaises(ValueError):
            await analyze_emotion("not an image")
        frame = np.full((360, 640, 3), 145, dtype=np.uint8)
        self.assertEqual(await analyze_emotion(encode(frame)), (None, {}, False, None, False))

    async def test_dim_face_without_emotion_model(self):
        fixture = Path(__file__).resolve().parents[2] / "frontend/public/mock_webcam_feed.jpg"
        original = cv2.imread(str(fixture))
        self.assertIsNotNone(original)
        for brightness in (1.0, .35):
            frame = cv2.convertScaleAbs(cv2.resize(original, (640, 360)), alpha=brightness)
            with patch("app.services.cv_service._get_onnx_net", return_value=None):
                label, probs, eyes, score, face = await analyze_emotion(encode(frame))
            self.assertTrue(face)
            self.assertIsNone(label)
            self.assertEqual(probs, {})
            self.assertEqual(eyes, score is not None)
