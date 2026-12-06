"""Модели SQLAlchemy для лендинга «Рядом» v1+v2."""
from datetime import datetime
from enum import Enum as PyEnum
from typing import Optional
from sqlalchemy import Integer, String, DateTime, Text, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class UserRole(PyEnum):
    """Роли пользователей."""
    PARENT = "parent"
    STAFF = "staff"

    @classmethod
    def _missing_(cls, value):
        """Поддержка чтения из БД (lowercase)."""
        if isinstance(value, str):
            for member in cls:
                if member.value == value.lower():
                    return member
        return None


class User(Base):
    """Пользователь (родитель или сотрудник)."""
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(SQLEnum(UserRole, values_callable=lambda x: [e.value for e in UserRole]), default=UserRole.PARENT, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Связь с заявками
    applications: Mapped[list["Application"]] = relationship(
        "Application", back_populates="owner", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email={self.email}, role={self.role.value})>"


class Application(Base):
    """Заявка родителя на подбор кружков."""
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    child_age: Mapped[int] = mapped_column(Integer, nullable=False)
    district_or_school: Mapped[str] = mapped_column(String(255), nullable=False)
    preferred_time: Mapped[str] = mapped_column(String(255), nullable=False)
    contact_method: Mapped[str] = mapped_column(String(50), nullable=False)  # "phone" | "telegram"
    contact_value: Mapped[str] = mapped_column(String(255), nullable=False)  # номер или @username

    # Владелец заявки (NULL для анонимных заявок v1)
    owner_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)

    # Связь с владельцем
    owner: Mapped[Optional["User"]] = relationship("User", back_populates="applications")

    def __repr__(self) -> str:
        owner_info = f", owner_id={self.owner_id}" if self.owner_id else ", anonymous"
        return f"<Application(id={self.id}, age={self.child_age}{owner_info})>"