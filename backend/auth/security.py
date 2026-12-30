"""Bearer-token auth.

Two token sources:
  * env NIRL_API_TOKEN  -> role "admin", actor "env-admin" (bootstrap)
  * users table         -> SHA-256(token) matched against users.token_hash,
                           role from roles.name (admin|reviewer|readonly)

POST endpoints require admin or reviewer; readonly tokens get 403,
missing/invalid tokens get 401. GET endpoints are public.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from dataclasses import dataclass

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database.models import Role, User, utcnow

ROLES = ("admin", "reviewer", "readonly")
WRITE_ROLES = ("admin", "reviewer")


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_token() -> str:
    return "nirl_" + secrets.token_urlsafe(32)


@dataclass
class Principal:
    username: str
    role: str
    user_id: int | None = None


def ensure_roles(session: Session) -> dict[str, Role]:
    roles = {}
    for name in ROLES:
        role = session.scalar(select(Role).where(Role.name == name))
        if role is None:
            role = Role(name=name, description=f"NIRL {name} role")
            session.add(role)
            session.flush()
        roles[name] = role
    return roles


def create_user(session: Session, username: str, role: str,
                token: str | None = None) -> tuple[User, str]:
    """Create a user; returns (user, plaintext token shown exactly once)."""
    if role not in ROLES:
        raise ValueError(f"role must be one of {ROLES}")
    roles = ensure_roles(session)
    token = token or generate_token()
    user = User(username=username, token_hash=hash_token(token),
                role_id=roles[role].id, is_active=True)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user, token


def authenticate(session: Session, authorization: str | None,
                 env_token: str | None = None) -> Principal | None:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization[7:].strip()
    if not token:
        return None
    expected = env_token if env_token is not None else os.environ.get("NIRL_API_TOKEN")
    if expected and hmac.compare_digest(token, expected):
        return Principal(username="env-admin", role="admin")
    user = session.scalar(select(User).where(User.token_hash == hash_token(token)))
    if user is None or not user.is_active:
        return None
    user.last_login_at = utcnow()
    session.commit()
    return Principal(username=user.username, role=user.role.name, user_id=user.id)


def require_write(request: Request) -> Principal:
    """FastAPI dependency: authenticated admin/reviewer or raise 401/403."""
    factory = request.app.state.session_factory
    with factory() as session:
        principal = authenticate(session, request.headers.get("authorization"),
                                 env_token=request.app.state.api_token)
    if principal is None:
        raise HTTPException(status_code=401, detail={
            "code": "unauthorized",
            "message": "missing or invalid Bearer token"})
    if principal.role not in WRITE_ROLES:
        raise HTTPException(status_code=403, detail={
            "code": "forbidden",
            "message": f"role '{principal.role}' may not write"})
    request.state.principal = principal
    return principal
