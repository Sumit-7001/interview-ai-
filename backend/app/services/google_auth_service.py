"""
Google ID Token Verification Service.

Verifies Google Identity Services (GIS) ID tokens server-side using Google's
official public JWKS certificates (RS256) with `python-jose` and `httpx`.
No extra Google SDK dependency is required.
"""

import logging
import re
import time
from typing import Dict, List, Optional

import httpx
from jose import JWTError, jwt

logger = logging.getLogger(__name__)

GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")
DEFAULT_CACHE_SECONDS = 3600

_jwks_cache: Dict[str, object] = {
    "keys": None,
    "expires_at": 0.0,
}


class GoogleAuthError(ValueError):
    """Raised when a Google ID token is invalid, expired, or unverified."""


def _parse_max_age(cache_control: str) -> int:
    match = re.search(r"max-age=(\d+)", cache_control or "")
    if not match:
        return DEFAULT_CACHE_SECONDS
    return max(60, min(86400, int(match.group(1))))


async def fetch_google_jwks(force_refresh: bool = False) -> List[dict]:
    """Fetch and cache Google's public JWK signing keys."""
    now = time.monotonic()
    cached_keys = _jwks_cache.get("keys")
    expires_at = float(_jwks_cache.get("expires_at") or 0.0)
    if not force_refresh and cached_keys and now < expires_at:
        return cached_keys  # type: ignore[return-value]

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.get(GOOGLE_JWKS_URL)
            response.raise_for_status()
            data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.error("Failed to fetch Google JWKS certificates: %s", exc)
        if cached_keys:
            return cached_keys  # type: ignore[return-value]
        raise GoogleAuthError("Unable to reach Google verification service. Please try again.") from exc

    keys = data.get("keys")
    if not isinstance(keys, list) or not keys:
        raise GoogleAuthError("Google returned an invalid certificate list.")

    ttl = _parse_max_age(response.headers.get("cache-control", ""))
    _jwks_cache["keys"] = keys
    _jwks_cache["expires_at"] = now + ttl
    return keys


def _find_key_for_token(token: str, keys: List[dict]) -> Optional[dict]:
    try:
        header = jwt.get_unverified_header(token)
    except JWTError as exc:
        raise GoogleAuthError("Malformed Google credential.") from exc
    if header.get("alg") != "RS256":
        raise GoogleAuthError("Unsupported Google token algorithm.")
    kid = header.get("kid")
    if not kid:
        raise GoogleAuthError("Missing key identifier in Google credential.")
    for key in keys:
        if key.get("kid") == kid:
            return key
    return None


def _split_name(payload: dict) -> tuple[str, str]:
    given = (payload.get("given_name") or "").strip()
    family = (payload.get("family_name") or "").strip()
    if given and family:
        return given[:60], family[:60]
    full = (payload.get("name") or "").strip()
    if full:
        parts = full.split(None, 1)
        first = given or parts[0]
        last = family or (parts[1] if len(parts) > 1 else "User")
        return first[:60], last[:60]
    email_local = (payload.get("email") or "Google User").split("@")[0]
    return (given or email_local or "Google")[:60], (family or "User")[:60]


async def verify_google_id_token(credential: str, expected_client_id: str) -> dict:
    """
    Cryptographically verify a Google ID token and return normalized profile claims.
    Checks RS256 signature, issuer, audience, expiration, and email_verified.
    """
    client_id = (expected_client_id or "").strip()
    if not client_id:
        raise GoogleAuthError("Google sign-in is not configured on the server.")
    token = (credential or "").strip()
    if not token:
        raise GoogleAuthError("Missing Google credential.")

    keys = await fetch_google_jwks(force_refresh=False)
    signing_key = _find_key_for_token(token, keys)
    if signing_key is None:
        # Google rotates signing keys periodically — retry once with fresh JWKS
        keys = await fetch_google_jwks(force_refresh=True)
        signing_key = _find_key_for_token(token, keys)
    if signing_key is None:
        raise GoogleAuthError("Google signing key was not recognized. Please try again.")

    try:
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=["RS256"],
            audience=client_id,
            options={"verify_iss": False, "verify_at_hash": False},
        )
    except JWTError as exc:
        logger.warning("Google ID token verification failed: %s", exc)
        raise GoogleAuthError("Google sign-in token is invalid or expired. Please try again.") from exc

    issuer = payload.get("iss")
    if issuer not in GOOGLE_ISSUERS:
        raise GoogleAuthError("Invalid Google token issuer.")

    email = (payload.get("email") or "").strip().lower()
    sub = (payload.get("sub") or "").strip()
    if not email or not sub:
        raise GoogleAuthError("Google account did not provide an email address.")
    if payload.get("email_verified") is not True:
        raise GoogleAuthError("Your Google email address must be verified to sign in.")

    first_name, last_name = _split_name(payload)
    picture = payload.get("picture")
    if not isinstance(picture, str) or not picture.startswith("https://"):
        picture = None

    return {
        "sub": sub,
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
        "picture": picture,
    }
