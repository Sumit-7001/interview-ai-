import secrets
import hashlib
import ssl
import smtplib
from email.message import EmailMessage
from fastapi import BackgroundTasks
from fastapi.concurrency import run_in_threadpool
from pymongo.errors import DuplicateKeyError
from app.config import settings
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from app.database import get_database
from app.schemas.auth import (
    UserCreate,
    UserLogin,
    UserOut,
    Token,
    ForgotPasswordRequest,
    ResetPasswordRequest
)
from app.services.auth_service import (
    get_password_hash,
    verify_password,
    create_access_token,
    get_current_user
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate):
    db = get_database()
    if not user_data.first_name.strip() or not user_data.last_name.strip():
        raise HTTPException(status_code=422, detail="Enter your first and last name.")
    _validate_password(user_data.password)
    email = user_data.email.lower()
    # Concurrent registrations must not create multiple accounts for one address.
    await db["users"].create_index("email", unique=True)
    try:
        result = await db["users"].insert_one({
            "email": email,
            "first_name": user_data.first_name.strip(),
            "last_name": user_data.last_name.strip(),
            "hashed_password": await run_in_threadpool(get_password_hash, user_data.password),
            "created_at": datetime.utcnow(),
        })
    except DuplicateKeyError:
        raise HTTPException(status_code=409, detail="A user with this email already exists.")

    # Retrieve created user
    created_user = await db["users"].find_one({"_id": result.inserted_id})
    created_user["id"] = str(created_user["_id"])
    return created_user

@router.post("/login", response_model=Token)
async def login(credentials: UserLogin):
    """Standard JSON-body login endpoint for frontend client calls."""
    db = get_database()
    user = await db["users"].find_one({"email": credentials.email.strip().lower()})
    if not user or not await run_in_threadpool(verify_password, credentials.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Generate token
    access_token = create_access_token(
        data={"sub": user["email"], "user_id": str(user["_id"]), "version": user.get("token_version", 0)}
    )
    await db["login_events"].insert_one({"user_id": user["_id"], "at": datetime.utcnow()})
    return {
        "access_token": access_token, "token_type": "bearer",
        "user": UserOut(id=str(user["_id"]), email=user["email"],
                        first_name=user["first_name"], last_name=user["last_name"],
                        created_at=user.get("created_at")),
    }

@router.post("/login-swagger", response_model=Token, include_in_schema=False)
async def login_swagger(form_data: OAuth2PasswordRequestForm = Depends()):
    """OAuth2 form-body login endpoint enabling Swagger docs authentication."""
    return await login(UserLogin(email=form_data.username, password=form_data.password))

@router.get("/me", response_model=UserOut)
async def get_me(current_user: dict = Depends(get_current_user)):
    if "created_at" not in current_user or current_user["created_at"] is None:
        current_user["created_at"] = datetime.utcnow()
    return current_user

def _validate_password(password):
    if not password.strip() or len(password.encode("utf-8")) > 72:
        raise HTTPException(status_code=422, detail="Use a nonblank password of at most 72 UTF-8 bytes.")


def _send_code(address, code):
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = address
    message["Subject"] = "Your InterviewAI password reset code"
    message.set_content(f"Use {code} to reset your password within 15 minutes. If you did not request this, ignore this email.")
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=12) as server:
        server.starttls(context=ssl.create_default_context())
        if settings.SMTP_USERNAME:
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        server.send_message(message)


def _digest(code):
    return hashlib.sha256(code.encode()).hexdigest()


@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest, background: BackgroundTasks):
    if not settings.SMTP_HOST or not settings.SMTP_FROM:
        raise HTTPException(status_code=503, detail="Password recovery email is not configured.")
    users = get_database()["users"]
    email = payload.email.lower()
    now = datetime.utcnow()
    code = secrets.token_urlsafe(24)
    updated = await users.update_one(
        {"email": email, "$or": [{"reset_sent": {"$exists": False}},
                                 {"reset_sent": {"$lte": now - timedelta(minutes=1)}}]},
        {"$set": {"reset_digest": _digest(code), "reset_sent": now,
                  "reset_code_expires": now + timedelta(minutes=15)},
         "$unset": {"reset_code": ""}},
    )
    if updated.matched_count:
        background.add_task(_send_code, email, code)
    return {"message": "If the account exists, a verification code will be sent by email."}


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest):
    _validate_password(payload.new_password)
    users = get_database()["users"]
    query = {"email": payload.email.lower(), "reset_digest": _digest(payload.reset_code.strip()),
             "reset_code_expires": {"$gt": datetime.utcnow()}}
    invalid = HTTPException(status_code=400, detail="Invalid or expired code.")
    if not await users.find_one(query, {"_id": 1}):
        raise invalid
    hashed = await run_in_threadpool(get_password_hash, payload.new_password)
    query["reset_code_expires"] = {"$gt": datetime.utcnow()}
    result = await users.update_one(query, {
        "$set": {"hashed_password": hashed},
        "$inc": {"token_version": 1},
        "$unset": {"reset_code": "", "reset_digest": "", "reset_sent": "", "reset_code_expires": ""},
    })
    if not result.matched_count:
        raise invalid
    return {"message": "Password updated. Log in with your new password."}
