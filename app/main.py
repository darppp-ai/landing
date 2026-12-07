"""Главное приложение FastAPI для лендинга «Рядом» v1+v2+v3."""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Form, Depends, HTTPException, status, Response, Query
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from pathlib import Path
from pydantic import ValidationError
from math import ceil
import urllib.parse

from app.database import init_db, get_db
from app.models import Application, User
from app.schemas import (
    ApplicationCreate, ApplicationRead, UserRead,
    PaginatedResponse,
)
from app.auth import (
    get_current_user, require_auth, require_parent, require_staff,
    authenticate_user, login_user, logout_user,
    get_current_user as get_current_user_opt,
)

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# Константа размера страницы для пагинации
PAGE_SIZE = 10


async def parse_utf8_form(request: Request) -> dict:
    """Парсит form-data с правильной UTF-8 кодировкой.

    Starlette FormParser использует latin-1 для декодирования, что ломает кириллицу.
    Эта функция читает тело запроса напрямую и парсит через urllib.parse с UTF-8.
    """
    body = await request.body()
    # Парсим application/x-www-form-urlencoded с UTF-8
    parsed = urllib.parse.parse_qs(body.decode('utf-8'), keep_blank_values=True)
    # Преобразуем списки в одиночные значения (берём первый)
    return {k: v[0] if v else '' for k, v in parsed.items()}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Инициализация БД при старте + сидирование тестовых аккаунтов."""
    init_db()
    # Сидирование тестовых аккаунтов
    from app.database import SessionLocal
    from app.auth import hash_password
    db = SessionLocal()
    try:
        # Родитель
        if not db.query(User).filter(User.email == "parent@ryadom.local").first():
            parent = User(
                email="parent@ryadom.local",
                hashed_password="$2b$12$FuvKD4c2sSBTJRL3vTCigOQEWsdkIhBKYRzMwavx3FyDPwsRoFqoy",  # Uchebny-roditel
                role="parent",
            )
            db.add(parent)
        # Сотрудник
        if not db.query(User).filter(User.email == "team@ryadom.local").first():
            staff = User(
                email="team@ryadom.local",
                hashed_password="$2b$12$HPV6WZ8.oP44KWz.zBd2zuzvGj1oxHfEgi48RNJU.LfjI0mV24t.O",  # Uchebny-sotrudnik
                role="staff",
            )
            db.add(staff)
        db.commit()
    finally:
        db.close()
    yield


app = FastAPI(title="Рядом — Лендинг v3", lifespan=lifespan)


# === Страницы (публичные) ===

@app.get("/", response_class=HTMLResponse)
async def landing(request: Request, user: User = Depends(get_current_user)):
    """Первый экран с обещанием и кнопкой перехода к форме."""
    return templates.TemplateResponse("index.html", {"request": request, "user": user})


@app.get("/apply", response_class=HTMLResponse)
async def apply_form(request: Request, user: User = Depends(get_current_user)):
    """Форма заявки."""
    return templates.TemplateResponse("apply.html", {"request": request, "user": user})


@app.post("/apply")
async def submit_application(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user_opt),  # может быть None
):
    """Приём данных формы, валидация через Pydantic, сохранение в БД, редирект на /thanks.
    Парсинг формы через parse_utf8_form для корректной работы с кириллицей.
    Если пользователь авторизован — owner_id = user.id, иначе NULL.
    """
    form_data_raw = await parse_utf8_form(request)
    
    form_data = {
        "child_age": form_data_raw.get("child_age", "").strip(),
        "district_or_school": form_data_raw.get("district_or_school", "").strip(),
        "preferred_time": form_data_raw.get("preferred_time", "").strip(),
        "contact_method": form_data_raw.get("contact_method", "").strip(),
        "contact_value": form_data_raw.get("contact_value", "").strip(),
    }

    try:
        data = ApplicationCreate(**form_data)
    except ValidationError as e:
        errors = []
        for err in e.errors():
            loc = err["loc"][-1] if err["loc"] else "field"
            msg = err["msg"]
            if "greater than or equal to 4" in msg or "less than or equal to 12" in msg:
                msg = "Возраст должен быть от 4 до 12"
            elif "Field required" in msg or "Input should be" in msg:
                msg = "Это поле обязательно"
            elif "Input should start with '@'" in msg:
                msg = "Telegram должен начинаться с @"
            elif "String should have at least" in msg:
                msg = "Значение слишком короткое"
            errors.append(f"{loc}: {msg}")
        error_msg = "; ".join(errors)

        return templates.TemplateResponse(
            "apply.html",
            {"request": request, "error": error_msg, "form_data": form_data, "user": None},
            status_code=400,
        )

    # Определяем владельца
    owner_id = user.id if user else None

    app_record = Application(
        child_age=data.child_age,
        district_or_school=data.district_or_school,
        preferred_time=data.preferred_time,
        contact_method=data.contact_method,
        contact_value=data.contact_value,
        owner_id=owner_id,
    )
    db.add(app_record)
    db.commit()
    db.refresh(app_record)

    return RedirectResponse(url="/thanks", status_code=303)


@app.get("/thanks", response_class=HTMLResponse)
async def thanks_page(request: Request, user: User = Depends(get_current_user)):
    """Экран подтверждения после успешной отправки."""
    return templates.TemplateResponse("thanks.html", {"request": request, "user": user})


# === Авторизация ===

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, user: User = Depends(get_current_user)):
    """Форма входа. Если уже авторизован — редирект по роли."""
    if user:
        return RedirectResponse(url="/my-applications" if user.role == "parent" else "/admin/applications")
    return templates.TemplateResponse("login.html", {"request": request, "user": None})


@app.post("/login")
async def login(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Вход через Better Auth (email + пароль). Устанавливает cookie сессии."""
    form_data_raw = await parse_utf8_form(request)
    email = form_data_raw.get("email", "").strip()
    password = form_data_raw.get("password", "").strip()

    user = db.query(User).filter(User.email == email).first()
    if not user or not user.is_active:
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "Неверный email или пароль", "user": None},
            status_code=400,
        )

    # Проверка пароля
    from app.auth import verify_password
    if not verify_password(password, user.hashed_password):
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "Неверный email или пароль", "user": None},
            status_code=400,
        )

    # Создаём токен и ставим cookie
    from app.auth import create_access_token, set_session_cookie
    token = create_access_token({"sub": user.id, "role": user.role.value, "email": user.email})
    from app.models import UserRole
    response = RedirectResponse(
        url="/my-applications" if user.role == UserRole.PARENT else "/admin/applications",
        status_code=303,
    )
    from app.auth import set_session_cookie
    set_session_cookie(response, token)
    return response


@app.post("/logout")
async def logout(response: Response):
    """Выход — удаление cookie сессии."""
    from app.auth import clear_session_cookie
    response = RedirectResponse(url="/", status_code=303)
    from app.auth import clear_session_cookie
    clear_session_cookie(response)
    return response


# === Регистрация ===

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request, user: User = Depends(get_current_user)):
    """Форма регистрации. Если уже авторизован — редирект по роли."""
    if user:
        return RedirectResponse(url="/my-applications" if user.role == "parent" else "/admin/applications")
    return templates.TemplateResponse("register.html", {"request": request, "user": None, "form_data": None, "error": None})


@app.post("/register")
async def register(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Регистрация нового пользователя."""
    form_data_raw = await parse_utf8_form(request)
    email = form_data_raw.get("email", "").strip()
    password = form_data_raw.get("password", "").strip()
    password_confirm = form_data_raw.get("password_confirm", "").strip()
    role = form_data_raw.get("role", "").strip()
    
    # Валидация
    errors = []
    
    if not email or "@" not in email:
        errors.append("email: Некорректный email")
    
    if len(password) < 6:
        errors.append("password: Пароль должен быть не короче 6 символов")
    
    if password != password_confirm:
        errors.append("password_confirm: Пароли не совпадают")
    
    if role not in ["parent", "staff"]:
        errors.append("role: Некорректная роль")
    
    # Проверка уникальности email
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        errors.append("email: Этот email уже зарегистрирован")
    
    if errors:
        error_msg = "; ".join(errors)
        form_data = {"email": email, "role": role}
        return templates.TemplateResponse(
            "register.html",
            {"request": Request(scope={"type": "http"}), "error": error_msg, "form_data": form_data, "user": None},
            status_code=400,
        )
    
    # Создаём пользователя
    from app.auth import hash_password
    hashed = hash_password(password)
    user = User(
        email=email,
        hashed_password=hashed,
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # Логиним сразу после регистрации
    from app.auth import create_access_token, set_session_cookie
    token = create_access_token({"sub": user.id, "role": user.role.value, "email": user.email})
    response = RedirectResponse(
        url="/my-applications" if user.role == "parent" else "/admin/applications",
        status_code=303,
    )
    from app.auth import set_session_cookie
    set_session_cookie(response, token)
    return response


# === Вспомогательная функция для пагинации ===

def get_pagination_data(query, page: int, page_size: int = PAGE_SIZE):
    """
    Возвращает данные для пагинации: элементы текущей страницы и метаданные.
    
    Args:
        query: SQLAlchemy query объект
        page: Номер страницы (1-based)
        page_size: Размер страницы
    
    Returns:
        tuple: (items, total_items, total_pages, current_page)
    """
    total_items = query.count()
    total_pages = max(1, ceil(total_items / page_size)) if total_items > 0 else 1
    
    # Нормализуем номер страницы
    current_page = max(1, min(page, total_pages))
    
    offset = (current_page - 1) * page_size
    items = query.offset(offset).limit(page_size).all()
    
    return items, total_items, total_pages, current_page


# === Защищённые эндпоинты (RBAC) ===

@app.get("/my-applications", response_class=HTMLResponse)
async def my_applications(
    request: Request,
    page: int = Query(1, ge=1, description="Номер страницы"),
    user: User = Depends(require_parent),  # требует роль parent
    db: Session = Depends(get_db),
):
    """Список своих заявок с пагинацией (только для родителей)."""
    query = db.query(Application).filter(Application.owner_id == user.id).order_by(Application.created_at.desc())
    applications, total_items, total_pages, current_page = get_pagination_data(query, page)
    
    return templates.TemplateResponse(
        "my_applications.html",
        {
            "request": request,
            "user": user,
            "applications": applications,
            "pagination": {
                "page": current_page,
                "page_size": PAGE_SIZE,
                "total_items": total_items,
                "total_pages": total_pages,
                "has_prev": current_page > 1,
                "has_next": current_page < total_pages,
            },
        },
    )


@app.get("/admin/applications", response_class=HTMLResponse, name="admin_applications")
async def admin_applications_html(
    request: Request,
    page: int = Query(1, ge=1, description="Номер страницы"),
    user: User = Depends(require_staff),  # требует роль staff
    db: Session = Depends(get_db),
):
    """HTML-страница со всеми заявками (для сотрудников)."""
    query = db.query(Application).order_by(Application.created_at.desc())
    applications, total_items, total_pages, current_page = get_pagination_data(query, page)
    
    return templates.TemplateResponse(
        "admin_applications.html",
        {
            "request": request,
            "user": user,
            "applications": applications,
            "pagination": {
                "page": current_page,
                "page_size": PAGE_SIZE,
                "total_items": total_items,
                "total_pages": total_pages,
                "has_prev": current_page > 1,
                "has_next": current_page < total_pages,
            },
        },
    )


@app.get("/admin/applications.json", response_class=JSONResponse)
async def admin_applications_json(
    user: User = Depends(require_staff),  # требует роль staff
    db: Session = Depends(get_db),
    page: int = Query(1, ge=1, description="Номер страницы"),
):
    """JSON API со всеми заявками (для интеграций)."""
    query = db.query(Application).order_by(Application.created_at.desc())
    applications, total_items, total_pages, current_page = get_pagination_data(query, page)
    
    items = [
        ApplicationRead(
            id=a.id,
            created_at=a.created_at.isoformat(),
            child_age=a.child_age,
            district_or_school=a.district_or_school,
            preferred_time=a.preferred_time,
            contact_method=a.contact_method,
            contact_value=a.contact_value,
            owner_id=a.owner_id,
        )
        for a in applications
    ]
    
    response = PaginatedResponse[ApplicationRead](
        items=items,
        page=current_page,
        page_size=PAGE_SIZE,
        total_items=total_items,
        total_pages=total_pages,
    )
    
    return response.model_dump()


# === Health check ===

@app.get("/health")
async def health_check():
    return {"status": "ok"}