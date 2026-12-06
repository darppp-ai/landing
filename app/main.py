"""Главное приложение FastAPI для лендинга «Рядом» v1."""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from pathlib import Path
from pydantic import ValidationError

from app.database import init_db, get_db
from app.models import Application
from app.schemas import ApplicationCreate, ApplicationRead


BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Инициализация БД при старте."""
    init_db()
    yield


app = FastAPI(title="Рядом — Лендинг v1", lifespan=lifespan)


# --- Страницы ---

@app.get("/", response_class=HTMLResponse)
async def landing(request: Request):
    """Первый экран с обещанием и кнопкой перехода к форме."""
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/apply", response_class=HTMLResponse)
async def apply_form(request: Request):
    """Форма заявки."""
    return templates.TemplateResponse("apply.html", {"request": request})


@app.post("/apply")
async def submit_application(
    request: Request,
    child_age: str = Form(default=""),
    district_or_school: str = Form(default=""),
    preferred_time: str = Form(default=""),
    contact_method: str = Form(default=""),
    contact_value: str = Form(default=""),
    db: Session = Depends(get_db),
):
    """Приём данных формы, валидация через Pydantic, сохранение в БД, редирект на /thanks.
    Все поля формы опциональны в Form() — валидация полностью в Pydantic.
    При ошибке возвращаем HTML с русскими сообщениями об ошибках.
    """
    # Формируем данные для валидации
    form_data = {
        "child_age": child_age.strip(),
        "district_or_school": district_or_school.strip(),
        "preferred_time": preferred_time.strip(),
        "contact_method": contact_method.strip(),
        "contact_value": contact_value.strip(),
    }

    # Валидация через Pydantic (аналог Zod)
    try:
        data = ApplicationCreate(**form_data)
    except ValidationError as e:
        # Формируем понятные русские сообщения об ошибках
        errors = []
        for err in e.errors():
            loc = err["loc"][-1] if err["loc"] else "field"
            msg = err["msg"]
            # Переводим типовые сообщения на русский
            if "greater than or equal to 4" in msg:
                msg = "Возраст должен быть от 4 до 12"
            elif "less than or equal to 12" in msg:
                msg = "Возраст должен быть от 4 до 12"
            elif "Field required" in msg or "Input should be" in msg:
                msg = "Это поле обязательно"
            elif "Input should start with '@'" in msg:
                msg = "Telegram должен начинаться с @"
            elif "String should have at least" in msg:
                msg = "Значение слишком короткое"
            errors.append(f"{loc}: {msg}")
        error_msg = "; ".join(errors)

        # Возвращаем форму с ошибкой и сохранёнными данными
        return templates.TemplateResponse(
            "apply.html",
            {"request": request, "error": error_msg, "form_data": form_data},
            status_code=400,
        )

    # Сохранение в БД
    app_record = Application(
        child_age=data.child_age,
        district_or_school=data.district_or_school,
        preferred_time=data.preferred_time,
        contact_method=data.contact_method,
        contact_value=data.contact_value,
    )
    db.add(app_record)
    db.commit()
    db.refresh(app_record)

    # Редирект на страницу подтверждения
    return RedirectResponse(url="/thanks", status_code=303)


@app.get("/thanks", response_class=HTMLResponse)
async def thanks_page(request: Request):
    """Экран подтверждения после успешной отправки."""
    return templates.TemplateResponse("thanks.html", {"request": request})


# --- Админский эндпоинт (для проверки) ---

@app.get("/admin/applications", response_class=JSONResponse)
async def list_applications(db: Session = Depends(get_db)):
    """Список всех заявок (JSON) — для проверки менеджером."""
    apps = db.query(Application).order_by(Application.created_at.desc()).all()
    return [
        ApplicationRead(
            id=a.id,
            created_at=a.created_at.isoformat(),
            child_age=a.child_age,
            district_or_school=a.district_or_school,
            preferred_time=a.preferred_time,
            contact_method=a.contact_method,
            contact_value=a.contact_value,
        ).model_dump()
        for a in apps
    ]


# --- Health check ---

@app.get("/health")
async def health_check():
    return {"status": "ok"}