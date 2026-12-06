"""Модели SQLAlchemy для лендинга «Рядом» v1."""
from datetime import datetime
from sqlalchemy import Integer, String, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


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

    def __repr__(self) -> str:
        return f"<Application(id={self.id}, age={self.child_age}, district={self.district_or_school})>"