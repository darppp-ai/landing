"""Better Auth-подобная аутентификация для лендинга «Рядом» v2.
Реализует: хеширование паролей (bcrypt), JWT-токены доступа, сессии в cookie,
роли пользователей (parent/staff), зависимость FastAPI для текущего пользователя.
"""
from datetime import datetime, timedelta
from typing import Optional
from jose import jwt, JWTError
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from fastapi import Request, Response, HTTPException, Depends, status
from fastapi.responses import RedirectResponse

from app.database import get_db
from app.models import User

# === Настройки ===
SECRET_KEY = "ryadom-dev-secret-key-change-in-production"  # В продакшене — из .env
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 дней
COOKIE_NAME = "ryadom_session"

# === Хеширование паролей (bcrypt) ===
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Хеширует пароль (bcrypt)."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Проверяет пароль против хеша."""
    return pwd_context.verify(plain_password, hashed_password)


# === JWT токены ===
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Создаёт JWT access token."""
    to_encode = data.copy()
    # sub должен быть строкой по стандарту JWT
    if "sub" in to_encode:
        to_encode["sub"] = str(to_encode["sub"])
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    """Декодирует и валидирует JWT токен. Возвращает payload или None."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


# === Работа с cookie сессией ===
def set_session_cookie(response: Response, token: str) -> None:
    """Устанавливает HttpOnly cookie с JWT токеном."""
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=False,  # True в продакшене (HTTPS)
        samesite="lax",
        max_age=60 * 60 * 24 * 7,  # 7 дней
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    """Удаляет cookie сессии."""
    response.delete_cookie(key=COOKIE_NAME, path="/", httponly=True, samesite="lax")


def get_token_from_cookie(request: Request) -> Optional[str]:
    """Извлекает токен из cookie."""
    return request.cookies.get(COOKIE_NAME)


# === Зависимости FastAPI для авторизации ===
async def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Возвращает текущего пользователя из cookie или None."""
    token = get_token_from_cookie(request)
    if not token:
        return None
    payload = decode_token(token)
    if not payload:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    user = db.query(User).filter(User.id == user_id).first()
    return user


async def require_auth(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """Требует авторизацию. Если пользователь не авторизован — 302 на /login."""
    user = await get_current_user(request, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_302_FOUND,
            headers={"Location": "/login"},
        )
    return user


async def require_parent(
    user: User = Depends(require_auth),
) -> User:
    """Требует роль parent."""
    from app.models import UserRole
    if user.role != UserRole.PARENT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Требуется роль родителя",
        )
    return user


async def require_staff(
    user: User = Depends(require_auth),
) -> User:
    """Требует роль staff."""
    from app.models import UserRole
    if user.role != UserRole.STAFF:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Требуется роль сотрудника",
        )
    return user


# === Утилиты для входа/выхода ===
def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    """Проверяет email/пароль, возвращает User или None."""
    user = db.query(User).filter(User.email == email).first()
    if not user:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def login_user(response: Response, user: User) -> str:
    """Создаёт токен и ставит cookie. Возвращает токен."""
    token = create_access_token({"sub": user.id, "role": user.role, "email": user.email})
    set_session_cookie(response, token)
    return token


def logout_user(response: Response) -> None:
    """Удаляет cookie сессии."""
    clear_session_cookie(response)