"""Web Push sender tests (webpush.py): VAPID JWT + RFC 8291.

No network: the JWT signature is verified with the public key,
the payload encryption is decrypted with a test user-agent
keypair implementing the RFC 8291 receiver side, and the HTTP
request is inspected without being sent. This is the code that
puts login-approval requests and revoked-device alerts in the
phone's notification centre without a push server.
"""

import base64
import json
import os
import unittest
import urllib.error

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import (
    encode_dss_signature,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from caoatrevido_os import webpush
from caoatrevido_os.admin import security_alert_fields


def _public_bytes(key):
    return key.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _make_settings(endpoint="https://push.example.com/sub-1"):
    """A settings dict shaped like the PWA writes it, plus the UA key."""
    vapid = ec.generate_private_key(ec.SECP256R1())
    ua = ec.generate_private_key(ec.SECP256R1())
    auth = os.urandom(16)
    settings = {
        "endpoint": endpoint,
        "p256dh": _b64url(_public_bytes(ua)),
        "auth": _b64url(auth),
        "vapidPublicKey": _b64url(_public_bytes(vapid)),
        "vapidPrivateKey": _b64url(
            vapid.private_numbers().private_value.to_bytes(32, "big")
        ),
        "enabled": True,
    }
    return settings, vapid, ua, auth


def _decrypt_as_receiver(body: bytes, ua_key, auth_secret: bytes) -> bytes:
    """RFC 8291 receiver side: what the browser does with a push."""
    salt = body[0:16]
    record_size = int.from_bytes(body[16:20], "big")
    id_length = body[20]
    as_public = body[21 : 21 + id_length]
    ciphertext = body[21 + id_length :]
    assert record_size == 4096
    assert id_length == 65
    as_key = ec.EllipticCurvePublicKey.from_encoded_point(
        ec.SECP256R1(), as_public
    )
    shared = ua_key.exchange(ec.ECDH(), as_key)
    key_info = b"WebPush: info\x00" + _public_bytes(ua_key) + as_public
    ikm = HKDF(
        algorithm=hashes.SHA256(), length=32, salt=auth_secret, info=key_info
    ).derive(shared)
    cek = HKDF(
        algorithm=hashes.SHA256(),
        length=16,
        salt=salt,
        info=b"Content-Encoding: aes128gcm\x00",
    ).derive(ikm)
    nonce = HKDF(
        algorithm=hashes.SHA256(),
        length=12,
        salt=salt,
        info=b"Content-Encoding: nonce\x00",
    ).derive(ikm)
    record = AESGCM(cek).decrypt(nonce, ciphertext, None)
    # Last record ends with the 0x02 padding delimiter.
    assert record.endswith(b"\x02")
    return record[:-1]


class VapidJwtTests(unittest.TestCase):
    def test_jwt_structure_claims_and_signature(self):
        settings, vapid, _ua, _auth = _make_settings(
            endpoint="https://fcm.googleapis.com/fcm/send/abc123"
        )
        token = webpush.vapid_jwt(
            settings["endpoint"],
            settings["vapidPrivateKey"],
            now=1_700_000_000,
        )
        header_b64, claims_b64, signature_b64 = token.split(".")
        header = json.loads(webpush.b64url_decode(header_b64))
        claims = json.loads(webpush.b64url_decode(claims_b64))
        self.assertEqual(header, {"typ": "JWT", "alg": "ES256"})
        # Audience is the push service origin, never the full URL.
        self.assertEqual(claims["aud"], "https://fcm.googleapis.com")
        self.assertEqual(claims["sub"], webpush.VAPID_SUBJECT)
        self.assertGreater(claims["exp"], 1_700_000_000)
        # Verify the raw r||s signature with the public key.
        signature = webpush.b64url_decode(signature_b64)
        self.assertEqual(len(signature), 64)
        der = encode_dss_signature(
            int.from_bytes(signature[:32], "big"),
            int.from_bytes(signature[32:], "big"),
        )
        vapid.public_key().verify(
            der,
            (header_b64 + "." + claims_b64).encode("ascii"),
            ec.ECDSA(hashes.SHA256()),
        )

    def test_jwt_rejects_non_https_endpoint_and_bad_key(self):
        settings, _vapid, _ua, _auth = _make_settings()
        with self.assertRaises(webpush.WebPushError):
            webpush.vapid_jwt(
                "http://push.example.com/x", settings["vapidPrivateKey"]
            )
        with self.assertRaises(webpush.WebPushError):
            webpush.vapid_jwt(settings["endpoint"], "not-a-key")


class PayloadEncryptionTests(unittest.TestCase):
    def test_payload_round_trips_through_the_receiver(self):
        settings, _vapid, ua, auth = _make_settings()
        payload = {
            "title": "Pedido de login — C_A Shield",
            "body": "PC do Miguel quer entrar no C_A OS.",
            "tag": "login-approval-abc",
            "url": "./#shield",
        }
        body = webpush.encrypt_payload(
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            settings["p256dh"],
            settings["auth"],
        )
        recovered = _decrypt_as_receiver(body, ua, auth)
        self.assertEqual(json.loads(recovered.decode("utf-8")), payload)

    def test_encryption_rejects_bad_subscription_keys(self):
        settings, _vapid, _ua, _auth = _make_settings()
        with self.assertRaises(webpush.WebPushError):
            webpush.encrypt_payload(b"x", "AAAA", settings["auth"])
        with self.assertRaises(webpush.WebPushError):
            webpush.encrypt_payload(b"x", settings["p256dh"], "AA")


class PushRequestTests(unittest.TestCase):
    def test_request_headers_carry_vapid_and_encoding(self):
        settings, _vapid, _ua, _auth = _make_settings()
        request = webpush.build_push_request(
            settings, {"title": "Pedido de login"}
        )
        self.assertEqual(request.full_url, settings["endpoint"])
        self.assertEqual(request.get_method(), "POST")
        authorization = request.get_header("Authorization")
        self.assertTrue(authorization.startswith("vapid t="))
        self.assertIn(", k=" + settings["vapidPublicKey"], authorization)
        self.assertEqual(request.get_header("Content-encoding"), "aes128gcm")
        self.assertEqual(
            request.get_header("Content-type"), "application/octet-stream"
        )
        self.assertEqual(request.get_header("Ttl"), "300")
        self.assertEqual(request.get_header("Urgency"), "high")
        self.assertTrue(request.data)

    def test_send_returns_status_and_tolerates_gone_subscription(self):
        settings, _vapid, _ua, _auth = _make_settings()

        class Response:
            status = 201

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        self.assertEqual(
            webpush.send_web_push(
                settings,
                {"title": "x"},
                opener=lambda request, timeout=None: Response(),
            ),
            201,
        )

        def gone(request, timeout=None):
            raise urllib.error.HTTPError(
                request.full_url, 410, "Gone", None, None
            )

        # 404/410: subscription gone — a status, not an exception.
        self.assertEqual(
            webpush.send_web_push(settings, {"title": "x"}, opener=gone),
            410,
        )

        def unreachable(request, timeout=None):
            raise urllib.error.URLError("sem rede")

        with self.assertRaises(webpush.WebPushError):
            webpush.send_web_push(
                settings, {"title": "x"}, opener=unreachable
            )


class PushSettingsParsingTests(unittest.TestCase):
    def _document(self, **overrides):
        fields = {
            "endpoint": {"stringValue": "https://push.example.com/sub-1"},
            "p256dh": {"stringValue": "p256dh-value"},
            "auth": {"stringValue": "auth-value"},
            "vapidPublicKey": {"stringValue": "public-value"},
            "vapidPrivateKey": {"stringValue": "private-value"},
            "enabled": {"booleanValue": True},
            "updatedAt": {"timestampValue": "2026-12-14T14:50:00Z"},
        }
        fields.update(overrides)
        return {"fields": fields}

    def test_enabled_document_parses(self):
        settings = webpush.parse_push_settings(self._document())
        self.assertIsNotNone(settings)
        self.assertEqual(
            settings["endpoint"], "https://push.example.com/sub-1"
        )
        self.assertTrue(settings["enabled"])

    def test_disabled_missing_or_malformed_means_no_push(self):
        self.assertIsNone(webpush.parse_push_settings(None))
        self.assertIsNone(webpush.parse_push_settings({}))
        self.assertIsNone(
            webpush.parse_push_settings(
                self._document(enabled={"booleanValue": False})
            )
        )
        self.assertIsNone(
            webpush.parse_push_settings(
                self._document(
                    endpoint={"stringValue": "http://push.example.com/x"}
                )
            )
        )
        document = self._document()
        del document["fields"]["vapidPrivateKey"]
        self.assertIsNone(webpush.parse_push_settings(document))


class SecurityAlertFieldsTests(unittest.TestCase):
    def test_fields_are_exactly_the_validated_four(self):
        fields = security_alert_fields(
            "revoked_device_login", "device-1", "PC (Windows)"
        )
        self.assertEqual(
            set(fields), {"type", "deviceId", "deviceName", "createdAt"}
        )
        self.assertEqual(fields["type"]["stringValue"], "revoked_device_login")
        with self.assertRaises(ValueError):
            security_alert_fields("something_else", "device-1", "PC")


if __name__ == "__main__":
    unittest.main()
