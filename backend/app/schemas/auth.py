from datetime import datetime
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated, Optional

EmailAddress = Annotated[str, StringConstraints(strip_whitespace=True, max_length=254,
                                                pattern=r"^[^\s@<>;,]+@[^\s@<>;,]+\.[^\s@<>;,]+$")]


class UserCreate(BaseModel):
    email: EmailAddress
    password: str = Field(..., min_length=6)
    first_name: str = Field(..., min_length=1)
    last_name: str = Field(..., min_length=1)

class UserLogin(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: str

class GoogleLoginRequest(BaseModel):
    credential: str = Field(..., min_length=20, max_length=10000)

class UserOut(BaseModel):
    id: str
    email: str
    first_name: str
    last_name: str
    created_at: Optional[datetime] = None
    picture: Optional[str] = None
    auth_provider: Optional[str] = None

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserOut

class TokenData(BaseModel):
    email: Optional[str] = None
    user_id: Optional[str] = None

class ForgotPasswordRequest(BaseModel):
    email: EmailAddress

class ResetPasswordRequest(BaseModel):
    email: EmailAddress
    reset_code: str
    new_password: str = Field(..., min_length=6)
