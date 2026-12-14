"""Web Push sender for login-approval and security alerts.

Why this exists: Miguel asked for 2FA approval requests (and
revoked-device attempts) to appear in the phone's notification
centre, even with the C_A app closed. The usual route is a push
server (Firebase Cloud Messaging with Cloud Functions), but the
project rules forbid the Blaze plan, paid services and Functions
deploys. So the push is sent by the OS itself, at the moment it
creates the login-approval request or spots the revoked device:

- The PWA generates a per-user VAPID keypair in the browser
  (WebCrypto ECDSA P-256) when the user enables notifications,
  subscribes with PushManager, and stores the subscription plus
  the keypair in ``users/{uid}/settings/push`` — an owner-only
  Firestore document (see ``validPushSettings`` in
  ``site/firestore.rules``). The private key therefore lives in
  the owner's own account area, readable only by that account,
  and it can only send pushes to that user's own subscription.
  There is deliberately NO shared VAPID private key in this
  repository: every user has their own.
- The OS, signed in as the same user, reads that document and
  sends one Web Push message to the subscription endpoint:
  a VAPID JWT (RFC 8292, ES256) for authentication and an
  RFC 8291 ``aes128gcm`` encrypted payload, implemented here
  with the existing ``cryptography`` dependency. No new
  dependencies, no server, no cost.
- The PWA service worker receives the ``push`` event and shows
  the notification, which is what lands in the phone's
  notification centre. Tapping it opens the app at the Shield
  tab; approving still happens in the app (the service worker
  has no Firebase session, so it never writes anything).

Everything here is best-effort by design: a failed push must
never block a login approval or a revocation refusal. Callers
catch every exception.
"""

import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Optional

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

# The VAPID "sub" claim: a contact URI for the push service.
# RFC 8292 allows an https URL; this is the project's own site,
# not an invented mailbox.
VAPID_SUBJECT = "https://caoos.netlify.app"

# How long the push service should keep trying to deliver. A
# login approval waits at most 5 minutes, so a push older than
# that is useless; revoked-device alerts use the same window.
PUSH_TTL_SECONDS = 300

# aes128gcm record size declared in the payload header. The
# payload is one small JSON document, far below this.
_RECORD_SIZE = 4096


class WebPushError(Exception):
    """A push could not be built or sent (never blocks login)."""


def b64url_encode(data: bytes) -> str:
    """Base64url without padding, as Web Push keys are written."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64url_decode(text: str) -> bytes:
    """Decode base64url with or without padding."""
    if not isinstance(text, str):
        raise WebPushError("Chave de notificações inválida.")
    padded = text.strip() + "=" * (-len(text.strip()) % 4)
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii"))
    except Exception as error:
        raise WebPushError("Chave de notificações inválida.") from error


def _private_key_from_d(private_d_b64: str) -> ec.EllipticCurvePrivateKey:
    """Rebuild the VAPID private key from its JWK ``d`` value.

    The PWA stores only the ``d`` component (base64url, 32 bytes)
    of the keypair it generated; the public half is stored next
    to it and is what the subscription was created with.
    """
    raw = b64url_decode(private_d_b64)
    if len(raw) != 32:
        raise WebPushError("Chave privada de notificações inválida.")
    value = int.from_bytes(raw, "big")
    # Order of the P-256 curve: a valid private value is below it.
    p256_order = (
        0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
    )
    if not 1 <= value < p256_order:
        raise WebPushError("Chave privada de notificações inválida.")
    return ec.derive_private_key(value, ec.SECP256R1())


def _public_key_bytes(key: ec.EllipticCurvePrivateKey) -> bytes:
    return key.public_key().public_bytes(
        serialization.Encoding.X962,
        serialization.PublicFormat.UncompressedPoint,
    )


def vapid_jwt(
    endpoint: str,
    private_d_b64: str,
    subject: str = VAPID_SUBJECT,
    expires_in: int = 12 * 60 * 60,
    now: Optional[int] = None,
) -> str:
    """Build the ES256 VAPID JWT for one push endpoint (RFC 8292).

    The audience is the push service origin (scheme + host of the
    subscription endpoint), never the full endpoint URL.
    """
    parts = urllib.parse.urlsplit(endpoint)
    if parts.scheme != "https" or not parts.netloc:
        raise WebPushError("Endpoint de notificações inválido.")
    audience = parts.scheme + "://" + parts.netloc
    issued = int(time.time()) if now is None else int(now)
    header = {"typ": "JWT", "alg": "ES256"}
    claims = {
        "aud": audience,
        "exp": issued + int(expires_in),
        "sub": subject,
    }
    signing_input = (
        b64url_encode(json.dumps(header, separators=(",", ":")).encode())
        + "."
        + b64url_encode(json.dumps(claims, separators=(",", ":")).encode())
    )
    key = _private_key_from_d(private_d_b64)
    # JWS ES256 signatures are raw r||s, not DER: sign with
    # cryptography (DER) and convert.
    from cryptography.hazmat.primitives.asymmetric.utils import (
        decode_dss_signature,
    )

    der = key.sign(
        signing_input.encode("ascii"), ec.ECDSA(hashes.SHA256())
    )
    r, s = decode_dss_signature(der)
    signature = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return signing_input + "." + b64url_encode(signature)


def _hkdf(
    secret: bytes, salt: bytes, info: bytes, length: int
) -> bytes:
    return HKDF(
        algorithm=hashes.SHA256(), length=length, salt=salt, info=info
    ).derive(secret)


def encrypt_payload(
    plaintext: bytes,
    subscription_p256dh_b64: str,
    subscription_auth_b64: str,
    salt: Optional[bytes] = None,
    ephemeral_key: Optional[ec.EllipticCurvePrivateKey] = None,
) -> bytes:
    """Encrypt one push payload per RFC 8291 (aes128gcm).

    ``salt``/``ephemeral_key`` are injectable only so tests can
    pin the output; production always generates fresh ones.
    """
    ua_public = b64url_decode(subscription_p256dh_b64)
    auth_secret = b64url_decode(subscription_auth_b64)
    if len(ua_public) != 65 or ua_public[0] != 0x04:
        raise WebPushError("Chave pública da subscrição inválida.")
    if len(auth_secret) < 16:
        raise WebPushError("Segredo de autenticação da subscrição inválido.")
    try:
        ua_key = ec.EllipticCurvePublicKey.from_encoded_point(
            ec.SECP256R1(), ua_public
        )
    except Exception as error:
        raise WebPushError(
            "Chave pública da subscrição inválida."
        ) from error
    ephemeral = ephemeral_key or ec.generate_private_key(ec.SECP256R1())
    as_public = _public_key_bytes(ephemeral)
    shared = ephemeral.exchange(ec.ECDH(), ua_key)
    # RFC 8291 section 3.3: combine the ECDH secret with the
    # subscription auth secret, binding both public keys.
    key_info = b"WebPush: info\x00" + ua_public + as_public
    ikm = _hkdf(shared, auth_secret, key_info, 32)
    salt = salt if salt is not None else os.urandom(16)
    cek = _hkdf(ikm, salt, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(ikm, salt, b"Content-Encoding: nonce\x00", 12)
    # One record: plaintext + 0x02 padding delimiter (last record).
    ciphertext = AESGCM(cek).encrypt(nonce, plaintext + b"\x02", None)
    header = (
        salt
        + _RECORD_SIZE.to_bytes(4, "big")
        + bytes([len(as_public)])
        + as_public
    )
    return header + ciphertext


def build_push_request(
    settings: Dict[str, Any],
    payload: Dict[str, Any],
    ttl: int = PUSH_TTL_SECONDS,
) -> urllib.request.Request:
    """Build (but do not send) the HTTPS request for one push.

    Split from sending so tests can inspect the headers without
    any network.
    """
    endpoint = settings.get("endpoint") or ""
    token = vapid_jwt(endpoint, settings.get("vapidPrivateKey") or "")
    body = encrypt_payload(
        json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        settings.get("p256dh") or "",
        settings.get("auth") or "",
    )
    request = urllib.request.Request(
        endpoint, data=body, method="POST"
    )
    request.add_header(
        "Authorization",
        "vapid t=" + token + ", k=" + (settings.get("vapidPublicKey") or ""),
    )
    request.add_header("Content-Encoding", "aes128gcm")
    request.add_header("Content-Type", "application/octet-stream")
    request.add_header("TTL", str(int(ttl)))
    request.add_header("Urgency", "high")
    return request


def send_web_push(
    settings: Dict[str, Any],
    payload: Dict[str, Any],
    timeout: float = 10.0,
    opener=None,
) -> int:
    """Send one push; return the push service's HTTP status.

    201/202 mean accepted. 404/410 mean the subscription is gone
    (app uninstalled or permission revoked) — returned, not
    raised, so the caller can log it and move on. Network and
    build failures raise WebPushError. Callers treat every
    outcome as best-effort: the login flow never waits on this
    beyond the short timeout and never fails because of it.
    """
    request = build_push_request(settings, payload)
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(request, timeout=timeout) as response:
            return int(getattr(response, "status", 201) or 201)
    except urllib.error.HTTPError as error:
        return int(error.code)
    except Exception as error:
        raise WebPushError(
            "Não foi possível enviar a notificação: " + str(error)
        ) from error


def parse_push_settings(document: Any) -> Optional[Dict[str, Any]]:
    """Parse users/{uid}/settings/push, or None when unusable.

    Returns the settings only when notifications are enabled and
    every field the sender needs is a non-empty string; anything
    else (missing document, disabled, malformed) means "do not
    push", never an error.
    """
    if not isinstance(document, dict):
        return None
    fields = document.get("fields", {})
    if not isinstance(fields, dict):
        return None

    def string_field(name: str) -> str:
        value = fields.get(name, {})
        if isinstance(value, dict):
            text = value.get("stringValue")
            if isinstance(text, str):
                return text
        return ""

    enabled = fields.get("enabled", {})
    if not isinstance(enabled, dict) or enabled.get("booleanValue") is not True:
        return None
    settings = {
        "endpoint": string_field("endpoint"),
        "p256dh": string_field("p256dh"),
        "auth": string_field("auth"),
        "vapidPublicKey": string_field("vapidPublicKey"),
        "vapidPrivateKey": string_field("vapidPrivateKey"),
        "enabled": True,
    }
    if not settings["endpoint"].startswith("https://"):
        return None
    if not all(
        settings[name]
        for name in ("p256dh", "auth", "vapidPublicKey", "vapidPrivateKey")
    ):
        return None
    return settings
