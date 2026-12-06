"""Pydantic-схемы для валидации данных (аналог Zod на Python)."""
from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator, ConfigDict


class ApplicationCreate(BaseModel):
    """Входные данные формы заявки."""
    child_age: int = Field(..., ge=4, le=12, description="Возраст ребёнка (4–12)")
    district_or_school: str = Field(..., min_length=2, max_length=255, description="Район или школа")
    preferred_time: str = Field(..., min_length=2, max_length=255, description="Удобное время")
    contact_method: Literal["phone", "telegram"] = Field(..., description="Способ связи")
    contact_value: str = Field(..., min_length=3, max_length=255, description="Телефон или @username")

    @field_validator("contact_value")
    @classmethod
    def validate_contact(cls, v: str, info) -> str:
        method = info.data.get("contact_method")
        if method == "phone":
            digits = "".join(ch for ch in v if ch.isdigit())
            if len(digits) < 10:
                raise ValueError("Номер телефона слишком короткий")
        elif method == "telegram":
            if not v.startswith("@"):
                raise ValueError("Telegram должен начинаться с @")
            if len(v) < 2:
                raise ValueError("Telegram username слишком короткий")
        return v


class ApplicationRead(ApplicationCreate):
    """Выходная схема (с ID и датой)."""
    id: int
    created_at: str  # ISO формат
    owner_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)


# === User схемы ===

class UserRole(str):
    PARENT = "parent"
    STAFF = "staff"


class UserBase(BaseModel):
    email: str = Field(..., max_length=255)
    role: Literal["parent", "staff"] = "parent"


class UserCreate(UserBase):
    password: str = Field(..., min_length=6, max_length=100)


class UserRead(UserBase):
    id: int
    created_at: datetime
    is_active: bool = True

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginForm(BaseModel):
    email: str
    password: str