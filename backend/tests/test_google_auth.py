"""Offline cryptographic tests for Google Sign-In (RS256 ID token verification + account linking)."""
import base64
import time
from copy import deepcopy
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from bson import ObjectId
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from jose import jwt

from app.routes import auth
from app.schemas.auth import GoogleLoginRequest, UserLogin
from app.services import google_auth_service


def _int_to_b64url(value: int) -> str:
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _generate_rsa_keypair(kid: str = "test-key-1"):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub = private_key.public_key().public_numbers()
    jwk_dict = {
        "kty": "RSA",
        "alg": "RS256",
        "use": "sig",
        "kid": kid,
        "n": _int_to_b64url(pub.n),
        "e": _int_to_b64url(pub.e),
    }
    return private_pem, jwk_dict


class GoogleAuthTests(IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.private_pem, cls.jwk = _generate_rsa_keypair("test-key-1")
        cls.client_id = "123456-test.apps.googleusercontent.com"

    def _sign(self, overrides=None, kid="test-key-1"):
        now = int(time.time())
        claims = {
            "iss": "https://accounts.google.com",
            "aud": self.client_id,
            "sub": "google-sub-999",
            "email": "Moumi@Example.com",
            "email_verified": True,
            "given_name": "Moumi",
            "family_name": "Dey",
            "picture": "https://lh3.googleusercontent.com/a/avatar",
            "iat": now - 10,
            "exp": now + 3600,
        }
        if overrides:
            claims.update(overrides)
        return jwt.encode(claims, self.private_pem, algorithm="RS256", headers={"kid": kid})

    async def test_verify_valid_and_reject_invalid_tokens(self):
        with patch.object(google_auth_service, "fetch_google_jwks", return_value=[self.jwk]):
            profile = await google_auth_service.verify_google_id_token(self._sign(), self.client_id)
            self.assertEqual(profile["email"], "moumi@example.com")
            self.assertEqual(profile["sub"], "google-sub-999")
            self.assertEqual(profile["first_name"], "Moumi")
            self.assertEqual(profile["last_name"], "Dey")

            # Wrong audience
            with self.assertRaises(google_auth_service.GoogleAuthError):
                await google_auth_service.verify_google_id_token(
                    self._sign({"aud": "other-app.apps.googleusercontent.com"}), self.client_id
                )
            # Unverified email
            with self.assertRaises(google_auth_service.GoogleAuthError):
                await google_auth_service.verify_google_id_token(
                    self._sign({"email_verified": False}), self.client_id
                )
            # Invalid issuer
            with self.assertRaises(google_auth_service.GoogleAuthError):
                await google_auth_service.verify_google_id_token(
                    self._sign({"iss": "https://evil.example.com"}), self.client_id
                )
            # Expired token
            with self.assertRaises(google_auth_service.GoogleAuthError):
                await google_auth_service.verify_google_id_token(
                    self._sign({"exp": int(time.time()) - 60}), self.client_id
                )

    async def test_auth_config_and_unconfigured_guard(self):
        with patch.object(auth.settings, "GOOGLE_CLIENT_ID", ""):
            cfg = await auth.auth_config()
            self.assertFalse(cfg["google_enabled"])
            self.assertIsNone(cfg["google_client_id"])
            with self.assertRaises(HTTPException) as exc:
                await auth.google_login(GoogleLoginRequest(credential="x" * 30))
            self.assertEqual(exc.exception.status_code, 503)

        with patch.object(auth.settings, "GOOGLE_CLIENT_ID", self.client_id):
            cfg = await auth.auth_config()
            self.assertTrue(cfg["google_enabled"])
            self.assertEqual(cfg["google_client_id"], self.client_id)

    async def test_google_creates_user_links_existing_and_password_login_safe(self):
        docs = {}
        users = AsyncMock()

        async def _find_one(query):
            for doc in docs.values():
                if all(doc.get(k) == v for k, v in query.items()):
                    return deepcopy(doc)
            return None

        async def _insert_one(doc):
            oid = ObjectId()
            stored = {**deepcopy(doc), "_id": oid}
            docs[oid] = stored
            return type("R", (), {"inserted_id": oid})()

        async def _update_one(query, update):
            for doc in docs.values():
                if all(doc.get(k) == v for k, v in query.items()):
                    doc.update(update.get("$set", {}))
                    return type("U", (), {"matched_count": 1})()
            return type("U", (), {"matched_count": 0})()

        users.find_one.side_effect = _find_one
        users.insert_one.side_effect = _insert_one
        users.update_one.side_effect = _update_one
        login_events = AsyncMock()
        db = {"users": users, "login_events": login_events}

        with (
            patch.object(auth.settings, "GOOGLE_CLIENT_ID", self.client_id),
            patch.object(auth, "get_database", return_value=db),
            patch.object(google_auth_service, "fetch_google_jwks", return_value=[self.jwk]),
        ):
            # 1. First Google sign-in creates a brand new account
            res1 = await auth.google_login(GoogleLoginRequest(credential=self._sign()))
            self.assertTrue(res1["access_token"])
            self.assertEqual(res1["user"].email, "moumi@example.com")
            self.assertEqual(res1["user"].auth_provider, "google")
            self.assertEqual(len(docs), 1)

            # 2. Password login on Google-only account returns clean 401 (never 500 TypeError)
            with self.assertRaises(HTTPException) as pw_exc:
                await auth.login(UserLogin(email="moumi@example.com", password="any-password"))
            self.assertEqual(pw_exc.exception.status_code, 401)

            # 3. Existing password user signing in with same verified Google email gets linked, not duplicated
            oid2 = ObjectId()
            docs[oid2] = {
                "_id": oid2,
                "email": "existing@example.com",
                "first_name": "Ex",
                "last_name": "User",
                "hashed_password": "hashed-pw-value",
            }
            res2 = await auth.google_login(GoogleLoginRequest(credential=self._sign({
                "sub": "google-sub-existing",
                "email": "existing@example.com",
                "given_name": "Ex",
                "family_name": "User",
            })))
            self.assertEqual(res2["user"].id, str(oid2))
            self.assertEqual(docs[oid2]["google_sub"], "google-sub-existing")
            self.assertEqual(len(docs), 2)
