"""Password hashing (argon2id) and the password rule."""
from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()   # argon2id with the library's RFC 9106 low-memory profile
# Verified when an email has no account, so a missing account costs the same time as a wrong password.
_DUMMY_HASH = _hasher.hash("kairo-timing-equaliser")

MIN_LENGTH = 10
MAX_LENGTH = 256
# The most common passwords of at least ten characters in public breach corpora.
_COMMON = frozenset("""
1234567890 123456789a 1q2w3e4r5t qwertyuiop 0987654321 1qaz2wsx3edc password12 password123
iloveyou12 qwerty1234 1234qwerty abcdefghij abc1234567 a123456789 1111111111 0000000000 passw0rd12
password1! qwertyuiop1 zaq12wsxcde welcome123 letmein123 football12 baseball12 princess12 sunshine12
trustno1234 administrator changeme12 adminadmin superman12 starwars12 dragon1234 monkey1234
michael123 1234554321
""".split())


def problem(password: str, *, email: str = "", company: str = "") -> str | None:
    """Why this password is not acceptable, or None."""
    if len(password) < MIN_LENGTH:
        return f"Use at least {MIN_LENGTH} characters."
    if len(password) > MAX_LENGTH:
        return f"Use at most {MAX_LENGTH} characters."
    lowered = password.lower()
    if lowered in _COMMON or len(set(lowered)) < 4:
        return "This password is too easy to guess."
    local = email.split("@")[0].lower()
    if (len(local) >= 4 and local in lowered) or (len(company) >= 4 and company.lower() in lowered):
        return "Don't use your email or company name in the password."
    return None


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
