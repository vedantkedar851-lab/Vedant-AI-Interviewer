import base64
import binascii
import hashlib
import hmac
import secrets
import time
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.account import Account
from app.models.database import get_db
from app.schemas.auth import LoginCreate, SignupCreate

router = APIRouter(prefix="/auth", tags=["authentication"])

SESSION_COOKIE = "ai_interviewer_session"
DEMO_COOKIE = "ai_interviewer_demo"
SESSION_SECONDS = 60 * 60 * 24 * 7


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _valid_email(email: str) -> bool:
    if "@" not in email or email.startswith("@") or email.endswith("@"):
        return False
    local, domain = email.rsplit("@", 1)
    return bool(local and "." in domain)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("ascii"), 120_000)
    return f"pbkdf2_sha256$120000${salt}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt, expected = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("ascii"),
            int(rounds),
        )
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, UnicodeEncodeError):
        return False


def _sign_session(account_id: str) -> str:
    expires = int(time.time()) + SESSION_SECONDS
    payload = f"{account_id}.{expires}"
    encoded = base64.urlsafe_b64encode(payload.encode("ascii")).decode("ascii").rstrip("=")
    signature = hmac.new(
        settings.app_secret_key.encode("utf-8"),
        encoded.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{encoded}.{signature}"


def verify_session(value: str | None) -> str | None:
    if not value:
        return None
    try:
        encoded, signature = value.rsplit(".", 1)
        expected = hmac.new(
            settings.app_secret_key.encode("utf-8"),
            encoded.encode("ascii"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return None
        padding = "=" * (-len(encoded) % 4)
        payload = base64.urlsafe_b64decode(encoded + padding).decode("ascii")
        account_id, expires = payload.rsplit(".", 1)
        if int(expires) < int(time.time()) or not account_id:
            return None
        return account_id
    except (ValueError, UnicodeDecodeError, binascii.Error):
        return None


def set_session_cookie(response: JSONResponse | RedirectResponse, account_id: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        _sign_session(account_id),
        max_age=SESSION_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.app_env == "production",
    )


def clear_session_cookie(response: JSONResponse | RedirectResponse) -> None:
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="lax")


def is_authenticated(request: Request) -> bool:
    if request.cookies.get(DEMO_COOKIE) == "1":
        return True
    account_id = verify_session(request.cookies.get(SESSION_COOKIE))
    return bool(account_id)


@router.post("/signup")
def signup(payload: SignupCreate, db: Session = Depends(get_db)):
    name = payload.name.strip()
    email = _normalize_email(payload.email)
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Please enter your full name.")
    if not _valid_email(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    if db.query(Account).filter(Account.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    account = Account(
        id=str(uuid.uuid4()),
        name=name,
        email=email,
        password_hash=hash_password(payload.password),
        created_at=datetime.utcnow(),
    )
    db.add(account)
    db.commit()
    db.refresh(account)

    response = JSONResponse({"ok": True, "name": account.name, "redirect": "/dashboard"})
    set_session_cookie(response, account.id)
    return response


@router.post("/login")
def login(payload: LoginCreate, db: Session = Depends(get_db)):
    email = _normalize_email(payload.email)
    account = db.query(Account).filter(Account.email == email).first()
    if not account or not verify_password(payload.password, account.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")

    response = JSONResponse({"ok": True, "name": account.name, "redirect": "/dashboard"})
    set_session_cookie(response, account.id)
    return response


@router.post("/logout")
def logout():
    response = JSONResponse({"ok": True, "redirect": "/login"})
    clear_session_cookie(response)
    response.delete_cookie(DEMO_COOKIE, httponly=True, samesite="lax")
    return response
