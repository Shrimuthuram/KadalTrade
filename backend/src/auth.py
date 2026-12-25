"""Authentication, JWT signing/verification, password hashing, and strict RBAC."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from config import AUTH_MODE, JWT_SECRET, JWT_TTL_SECONDS, VALID_ROLES


class AuthError(Exception):
    """Authentication or authorization error with HTTP status code."""

    def __init__(self, message: str, status_code: int = 401):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class AuthContext:
    """Verified caller identity extracted strictly from signed JWT / Cognito claims."""

    user_id: str
    email: str
    role: str
    business_name: str = ""
    gstin: str = ""


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
    """Hash password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    if not password or len(password) < 6:
        raise ValueError("Password must be at least 6 characters")
    salt_hex = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        120_000,
    )
    return digest.hex(), salt_hex


def verify_password(password: str, stored_hash: str, salt_hex: str) -> bool:
    """Constant-time verification of password against PBKDF2 hash."""
    candidate, _ = hash_password(password, salt=salt_hex)
    return hmac.compare_digest(candidate, stored_hash)


def sign_jwt(claims: Dict[str, Any], secret: Optional[str] = None, ttl_seconds: int = JWT_TTL_SECONDS) -> str:
    """Create a signed HS256 JWT token."""
    signing_key = (secret or os.environ.get("JWT_SECRET", JWT_SECRET)).encode("utf-8")
    now = int(time.time())
    payload = {
        **claims,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    header_b64 = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(signing_key, signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"


def verify_jwt(token: str, secret: Optional[str] = None) -> Dict[str, Any]:
    """Verify HS256 JWT signature and expiration."""
    if not token or token.count(".") != 2:
        raise AuthError("Invalid authentication token format", 401)
    header_b64, payload_b64, sig_b64 = token.split(".")
    signing_key = (secret or os.environ.get("JWT_SECRET", JWT_SECRET)).encode("utf-8")
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(signing_key, signing_input, hashlib.sha256).digest()
    try:
        actual_sig = _b64url_decode(sig_b64)
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise AuthError("Malformed authentication token", 401) from exc

    if not hmac.compare_digest(expected_sig, actual_sig):
        raise AuthError("Invalid token signature", 401)

    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or int(exp) < int(time.time()):
        raise AuthError("Authentication token has expired", 401)

    return payload


def extract_auth_context(event: Dict[str, Any]) -> AuthContext:
    """Extract and verify caller identity strictly from verified API Gateway Cognito claims or signed JWT.

    Never trusts role or user_id from request payloads.
    """
    # 1. Check API Gateway Cognito Authorizer claims (REST API v1 / HTTP API v2)
    req_ctx = event.get("requestContext") or {}
    authorizer = req_ctx.get("authorizer") or {}
    claims = authorizer.get("claims") or (authorizer.get("jwt") or {}).get("claims")
    if isinstance(claims, dict) and claims.get("sub"):
        groups = claims.get("cognito:groups") or ""
        if isinstance(groups, str):
            group_list = [g.strip() for g in groups.replace("[", "").replace("]", "").split(",") if g.strip()]
        else:
            group_list = list(groups)
        role = claims.get("custom:role") or (group_list[0] if group_list else "")
        if role not in VALID_ROLES:
            raise AuthError("Forbidden: missing valid KadalTrade role claim", 403)
        return AuthContext(
            user_id=str(claims["sub"]),
            email=str(claims.get("email", "")),
            role=role,
            business_name=str(claims.get("custom:business_name", "")),
            gstin=str(claims.get("custom:gstin", "")),
        )

    # 2. Extract Bearer JWT from Authorization header
    headers = event.get("headers") or {}
    auth_header = ""
    for k, v in headers.items():
        if k.lower() == "authorization" and v:
            auth_header = str(v)
            break

    if not auth_header.startswith("Bearer "):
        raise AuthError("Missing or invalid Authorization Bearer token", 401)

    token = auth_header[len("Bearer "):].strip()
    mode = os.environ.get("AUTH_MODE", AUTH_MODE)

    # Support explicit local dev adapter token only when AUTH_MODE == 'local'
    if mode == "local" and token.startswith("local-dev:"):
        # Format: local-dev:<signed-jwt> is still preferred; reject unsigned role spoofing
        raise AuthError("Unsigned local tokens are not permitted; use signed /auth/login token", 401)

    payload = verify_jwt(token)
    role = str(payload.get("role", ""))
    sub = str(payload.get("sub", ""))
    if not sub or role not in VALID_ROLES:
        raise AuthError("Token claims missing valid sub or role", 403)

    return AuthContext(
        user_id=sub,
        email=str(payload.get("email", "")),
        role=role,
        business_name=str(payload.get("business_name", "")),
        gstin=str(payload.get("gstin", "")),
    )


def require_role(ctx: AuthContext, *allowed_roles: str) -> None:
    """Enforce role-based access control, raising 403 Forbidden on mismatch."""
    if ctx.role not in allowed_roles:
        raise AuthError(
            f"Forbidden: role '{ctx.role}' is not permitted for this action (requires {', '.join(allowed_roles)})",
            403,
        )
