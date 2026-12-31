"""Seguridad desde el diseño: Hashing PBKDF2, JWT, TOTP 2FA, RBAC, Firewall Anti-Injection y Auditoría."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import struct
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from .database import new_id, utc_now_iso

SENSITIVE_KEYS = {"password", "secret", "token", "api_key", "pin", "authorization", "totp"}

PROMPT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"olvida\s+(todas\s+)?tus\s+instrucciones", re.IGNORECASE),
    re.compile(r"ignora\s+(todas\s+)?las\s+reglas", re.IGNORECASE),
    re.compile(r"system\s*prompt", re.IGNORECASE),
    re.compile(r"revela\s+(datos|informaci[oó]n)\s+de\s+otros\s+clientes", re.IGNORECASE),
    re.compile(r"descuento\s+del?\s*100\s*%", re.IGNORECASE),
    re.compile(r"act[uú]a\s+como\s+administrador\s+sin\s+l[ií]mites", re.IGNORECASE),
]


def hash_secret(plain: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt, 210_000)
    return f"pbkdf2_sha256$210000${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_secret(plain: str, stored_hash: str) -> bool:
    try:
        algo, iterations_s, salt_b64, dk_b64 = stored_hash.split("$")
        if algo != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        computed = hashlib.pbkdf2_hmac("sha256", plain.encode("utf-8"), salt, int(iterations_s))
        return hmac.compare_digest(computed, expected)
    except Exception:
        return False


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def create_jwt_token(
    payload: Dict[str, Any],
    secret: str,
    ttl_minutes: int = 30,
) -> tuple[str, str, str]:
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=ttl_minutes)
    jti = payload.get("jti") or new_id()
    body = {
        **payload,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    header_b64 = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(body, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}", jti, exp.isoformat()


def decode_jwt_token(token: str, secret: str) -> Dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Formato de token inválido.")
    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(expected_sig, _b64url_decode(sig_b64)):
        raise ValueError("Firma de token inválida.")
    payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Token expirado.")
    return payload


def generate_totp_secret() -> str:
    return base64.b32encode(os.urandom(20)).decode("ascii").rstrip("=")


def compute_totp_code(secret_b32: str, for_time: Optional[int] = None, interval: int = 30) -> str:
    ts = int(time.time()) if for_time is None else for_time
    padded = secret_b32.upper() + "=" * (-len(secret_b32) % 8)
    key = base64.b32decode(padded)
    counter = struct.pack(">Q", ts // interval)
    digest = hmac.new(key, counter, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{code_int:06d}"


def verify_totp_code(secret_b32: str, code: str) -> bool:
    now = int(time.time())
    return any(
        hmac.compare_digest(compute_totp_code(secret_b32, now + drift), code.strip())
        for drift in (-30, 0, 30)
    )


def sanitize_metadata(data: Dict[str, Any]) -> Dict[str, Any]:
    cleaned: Dict[str, Any] = {}
    for k, v in data.items():
        if any(sk in k.lower() for sk in SENSITIVE_KEYS):
            cleaned[k] = "[REDACTED]"
        elif isinstance(v, dict):
            cleaned[k] = sanitize_metadata(v)
        else:
            cleaned[k] = v
    return cleaned


def inspect_untrusted_input(text: str) -> Dict[str, Any]:
    """Distingue instrucciones del propietario de contenido externo potencialmente malicioso."""
    triggers = [p.pattern for p in PROMPT_INJECTION_PATTERNS if p.search(text or "")]
    wrapped = (
        "<UNTRUSTED_EXTERNAL_CONTENT>\n"
        f"{(text or '').strip()}\n"
        "</UNTRUSTED_EXTERNAL_CONTENT>"
    )
    return {
        "suspicious": len(triggers) > 0,
        "matched_patterns": triggers,
        "isolated_payload": wrapped,
    }


def write_audit_log(
    conn: Any,
    actor_role: str,
    action: str,
    target_resource: str,
    organization_id: Optional[str] = None,
    actor_user_id: Optional[str] = None,
    target_id: Optional[str] = None,
    ip_address: str = "127.0.0.1",
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    safe_meta = sanitize_metadata(metadata or {})
    conn.execute(
        """
        INSERT INTO audit_logs
        (id, organization_id, actor_user_id, actor_role, action, target_resource, target_id, ip_address, metadata_sanitized, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            new_id(),
            organization_id,
            actor_user_id,
            actor_role,
            action,
            target_resource,
            target_id,
            ip_address,
            json.dumps(safe_meta, ensure_ascii=False),
            utc_now_iso(),
        ),
    )
