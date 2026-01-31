from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class UserPermissionBase(BaseModel):
    user_id: int
    menu_item: str
    can_access: bool


class UserPermissionCreate(UserPermissionBase):
    creusr: Optional[int] = None


class UserPermissionUpdate(BaseModel):
    can_access: bool
    updusr: Optional[int] = None


class UserPermission(UserPermissionBase):
    id: int
    creusr: Optional[int] = None
    credat: datetime
    updusr: Optional[int] = None
    upddat: Optional[datetime] = None

    class Config:
        from_attributes = True


class MenuItem(BaseModel):
    key: str
    label: str
    path: str
    icon: Optional[str] = None


class UserPermissionResponse(BaseModel):
    user_id: int
    permissions: list[UserPermission]
    available_menu_items: list[MenuItem]

    class Config:
        from_attributes = True
