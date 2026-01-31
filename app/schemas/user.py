from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .user_permission import UserPermission


class UserBase(BaseModel):
    email: EmailStr
    is_active: bool = True
    role: str = "user"  # 'user' ou 'admin'

    model_config = {
        "from_attributes": True
    }


class UserCreate(UserBase):
    password: str


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None
    role: Optional[str] = None


class UserRead(UserBase):
    id: int
    credat: datetime
    creusr: Optional[int] = None
    upddat: Optional[datetime] = None
    updusr: Optional[int] = None
    creator_email: Optional[str] = None
    updater_email: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # en secondes


class TokenData(BaseModel):
    sub: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # en secondes pour l'access token
    refresh_expires_in: int  # en secondes pour le refresh token
