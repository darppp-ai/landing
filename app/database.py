"""Настройка базы данных SQLite для лендинга «Рядом» v1."""
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# Путь к файлу БД (относительно корня проекта)
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "db.sqlite"
DATABASE_URL = f"sqlite:///{DB_PATH}"

# Движок SQLite (check_same_thread=False нужен для FastAPI + SQLite)
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

# Фабрика сессий
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Базовый класс для моделей SQLAlchemy."""
    pass


def init_db() -> None:
    """Создаёт таблицы при старте приложения (если не существуют)."""
    # Импорт моделей важен для регистрации в метадате
    from app import models  # noqa: F401
    Base.metadata.create_all(bind=engine)


def get_db():
    """Dependency для FastAPI: выдаёт сессию БД и гарантирует закрытие."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()