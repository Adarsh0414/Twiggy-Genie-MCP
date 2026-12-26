import hashlib, os, secrets
from datetime import timedelta
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from sqlalchemy import select
from .models import AuthToken, User, now

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash("not-a-real-password")
TTL_DAYS = int(os.getenv("TOKEN_TTL_DAYS", "30"))

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def verify_password(stored, password):
    try:
        return hasher.verify(stored, password)
    except VerificationError:
        return False

def issue_token(session, user_id, kind):
    raw = secrets.token_urlsafe(32)
    session.add(AuthToken(user_id=user_id, token_hash=digest(raw), token_type=kind,
                          expires_at=now() + timedelta(days=TTL_DAYS)))
    return raw

def resolve_user_id(session, raw):
    """The one token check, shared by REST and (Part 6) MCP. None if invalid."""
    return session.scalar(select(User.id).join(AuthToken, AuthToken.user_id == User.id).where(
        AuthToken.token_hash == digest(raw), AuthToken.revoked_at.is_(None),
        AuthToken.expires_at > now(), User.is_active))
