"""Minimal Web Push sender: VAPID (RFC 8292) + aes128gcm payload encryption
(RFC 8291), using only `cryptography` and `requests`, both already installed
with Frappe.

    send(subscription, payload_bytes, vapid_private, vapid_public, subject)

`subscription` is what the browser's PushManager returns:
{"endpoint": ..., "keys": {"p256dh": ..., "auth": ...}} (base64url strings).
Returns the push service's HTTP status code: 201 = accepted; 404/410 = the
subscription is gone and should be deleted.
"""
import base64
import json
import os
import struct
import time
from urllib.parse import urlparse

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

RECORD_SIZE = 4096


def b64u_encode(data: bytes) -> str:
	return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def b64u_decode(text: str) -> bytes:
	text = text.strip()
	return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _public_bytes(key) -> bytes:
	return key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def generate_vapid_keys():
	"""(private, public) as base64url: raw 32-byte scalar and 65-byte point."""
	key = ec.generate_private_key(ec.SECP256R1())
	private = key.private_numbers().private_value.to_bytes(32, "big")
	return b64u_encode(private), b64u_encode(_public_bytes(key))


def _private_key(b64_private: str):
	return ec.derive_private_key(int.from_bytes(b64u_decode(b64_private), "big"), ec.SECP256R1())


def _hkdf(salt: bytes, ikm: bytes, info: bytes, length: int) -> bytes:
	return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt, info=info).derive(ikm)


def encrypt(payload: bytes, p256dh: str, auth: str, salt: bytes | None = None, server_key=None) -> bytes:
	"""aes128gcm body (RFC 8291 §4, single record)."""
	ua_public = b64u_decode(p256dh)
	auth_secret = b64u_decode(auth)
	server_key = server_key or ec.generate_private_key(ec.SECP256R1())
	as_public = _public_bytes(server_key)
	ua_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public)
	ecdh_secret = server_key.exchange(ec.ECDH(), ua_key)

	ikm = _hkdf(auth_secret, ecdh_secret, b"WebPush: info\x00" + ua_public + as_public, 32)
	salt = salt or os.urandom(16)
	cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
	nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)

	if len(payload) > RECORD_SIZE - 16 - 1:
		raise ValueError("Push payload too large")
	ciphertext = AESGCM(cek).encrypt(nonce, payload + b"\x02", None)  # 0x02 = last record
	header = salt + struct.pack("!L", RECORD_SIZE) + struct.pack("!B", len(as_public)) + as_public
	return header + ciphertext


def vapid_header(endpoint: str, b64_private: str, b64_public: str, subject: str, ttl_hours: int = 12) -> str:
	"""Authorization header value: vapid t=<ES256 JWT>, k=<public key>."""
	url = urlparse(endpoint)
	claims = {"aud": f"{url.scheme}://{url.netloc}", "exp": int(time.time()) + ttl_hours * 3600, "sub": subject}
	header = {"typ": "JWT", "alg": "ES256"}
	signing_input = (
		b64u_encode(json.dumps(header, separators=(",", ":")).encode())
		+ "."
		+ b64u_encode(json.dumps(claims, separators=(",", ":")).encode())
	)
	der = _private_key(b64_private).sign(signing_input.encode(), ec.ECDSA(hashes.SHA256()))
	r, s = decode_dss_signature(der)
	signature = r.to_bytes(32, "big") + s.to_bytes(32, "big")
	return f"vapid t={signing_input}.{b64u_encode(signature)}, k={b64_public}"


def send(subscription: dict, payload: bytes, vapid_private: str, vapid_public: str, subject: str,
         ttl: int = 86400, urgency: str = "high", topic: str | None = None, timeout: int = 10) -> int:
	keys = subscription.get("keys") or {}
	body = encrypt(payload, keys["p256dh"], keys["auth"])
	headers = {
		"Authorization": vapid_header(subscription["endpoint"], vapid_private, vapid_public, subject),
		"Content-Encoding": "aes128gcm",
		"Content-Type": "application/octet-stream",
		"TTL": str(ttl),
		"Urgency": urgency,
	}
	if topic:
		headers["Topic"] = topic  # replaces an undelivered push with the same topic
	r = requests.post(subscription["endpoint"], data=body, headers=headers, timeout=timeout)
	return r.status_code
