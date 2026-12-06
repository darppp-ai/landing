# Plan.md — План разработки и проверки (Версии 1 и 2)

> **Цель:** Создать рабочий лендинг с формой заявки, SQLite-хранилищем, авторизацией через Better Auth и RBAC.

---

## 1. Последовательность разработки

### Версия 1 (уже готова)
| Шаг | Задача | Ожидаемый результат | Способ проверки |
|-----|--------|---------------------|-----------------|
| 1 | Инициализация проекта: `pyproject.toml`, структура папок, виртуальное окружение | Запускается `uvicorn app.main:app --reload` без ошибок | `curl http://localhost:8000/health` → `{"status":"ok"}` |
| 2 | Модель БД и миграция: таблица `applications` в SQLite | Файл `db.sqlite` создаётся автоматически при старте | `sqlite3 db.sqlite ".schema applications"` показывает 7 колонок |
| 3 | Эндпоинт `GET /` — отдаёт лендинг (HTML) | В браузере виден заголовок, подзаголовок, кнопка | Открыть `http://localhost:8000/` — текст совпадает с `spec.md` |
| 4 | Эндпоинт `POST /apply` — принимает форму, пишет в БД, возвращает экран подтверждения | После сабмита формы — редирект на `/thanks` с текстом подтверждения | Заполнить форму → отправить → увидеть «Заявка принята...» |
| 5 | Эндпоинт `GET /thanks` — статический экран подтверждения | Текст совпадает с `spec.md` (пункт 4) | Проверить визуально |
| 6 | Эндпоинт `GET /admin/applications` — JSON-список всех заявок (для менеджера) | Возвращает массив объектов с полями таблицы | `curl http://localhost:8000/admin/applications` |
| 7 | Валидация формы на фронтенде (required, age 4–12) + на бэкенде | Пустые поля / возраст вне диапазона → ошибка без 500 | Попробовать отправить пустую форму / возраст 20 |
| 8 | Базовый CSS: читаемо на мобильном, кнопка заметна, форма не уезжает за экран | Нет горизонтального скролла, поля удобно нажимаются пальцем | Открыть в DevTools device toolbar (iPhone SE) |
| 9 | smoke-тест всего сценария «открыть → заполнить → получить подтверждение → проверить в БД» | Все шаги проходят без ошибок | Запустить чек-лист из `spec.md` п.7 |

### Версия 2 (новая)
| Шаг | Задача | Ожидаемый результат | Способ проверки |
|-----|--------|---------------------|-----------------|
| 10 | Установить и настроить Better Auth: таблицы `users`, `sessions`, `accounts`, роли `parent`/`staff` | Таблицы создаются автоматически, есть методы регистрации/входа/получения текущего пользователя | `sqlite3 db.sqlite ".schema"` показывает таблицы users/sessions/accounts |
| 11 | Создать две учебные учётные записи через Better Auth: `parent@ryadom.local` (parent) и `team@ryadom.local` (staff) | Учётные записи существуют в БД, пароли захешированы | Попытка входа с этими данными — успех |
| 12 | Добавить поле `owner_id` (FK → users.id) в таблицу `applications` | Миграция применена, существующие заявки имеют `owner_id = NULL` | `sqlite3 db.sqlite ".schema applications"` показывает owner_id |
| 13 | Эндпоинт `GET /login` — форма входа (email + пароль) через Better Auth | Страница с полями email/password, кнопка «Войти» | Открыть `http://localhost:8000/login` |
| 14 | Эндпоинт `POST /login` — вход через Better Auth, установка сессионной cookie | Успех → редирект: parent → `/my-applications`, staff → `/admin/applications` | Войти parent@... → редирект на `/my-applications` |
| 15 | Эндпоинт `POST /logout` — выход, очистка сессии | Редирект на `/` | Нажать «Выйти» → на главной |
| 16 | Эндпоинт `GET /my-applications` — список заявок текущего родителя (RBAC: только свои) | Только заявки с `owner_id = current_user.id` | Войти parent → открыть `/my-applications` → видеть только свои |
| 17 | Эндпоинт `GET /admin/applications` — список всех заявок (RBAC: только staff) | Массив всех заявок, доступно только role=staff | Войти staff → открыть `/admin/applications` |
| 18 | Защита эндпоинтов: неавторизованный доступ к `/my-applications` и `/admin/applications` → 302 на `/login` | Проверка middleware/auth dependency | `curl /my-applications` без куки → 302 `/login` |
| 19 | При отправке заявки авторизованным родителем — `owner_id = current_user.id` | Заявка в БД с заполненным owner_id | Войти parent → отправить форму → проверить owner_id в БД |
| 20 | Сохранение v1 сценария: отправка заявки без авторизации → `owner_id = NULL` | Форма доступна на `/apply` без логина, заявка создаётся без владельца | Открыть `/apply` в инкогнито → отправить → owner_id = NULL |
| 21 | UI: ссылки «Войти», «Выйти», «Мои заявки» в шапке/подвале для авторизованных | Навигация меняется в зависимости от роли | Проверить визуально в браузере |
| 22 | smoke-тест всех сценариев v1 + v2 | Все шаги проходят без ошибок | Запустить полный чек-лист |

---

## 2. Порядок коммитов (история изменений)

1. `feat: init project structure + dependencies` (v1)
2. `feat: add SQLite model + auto-migration on startup` (v1)
3. `feat: add landing page (GET /) with promise from spec` (v1)
4. `feat: add application form (POST /apply) + validation` (v1)
5. `feat: add thanks page (GET /thanks) with confirmation text` (v1)
6. `feat: add admin endpoint (GET /admin/applications)` (v1)
7. `fix: client + server validation, mobile CSS` (v1)
8. `test: smoke test full scenario passes` (v1)
9. `fix: validation errors return HTML with Russian messages instead of JSON 422` (v1 fix)
10. `feat: add Better Auth integration (users, sessions, accounts tables)` (v2)
11. `feat: add RBAC middleware + login/logout endpoints` (v2)
12. `feat: add owner_id to applications + RBAC endpoints (/my-applications, /admin/applications)` (v2)
13. `feat: seed test accounts (parent, staff) via Better Auth` (v2)
14. `fix: preserve v1 anonymous submission (owner_id=NULL) + authenticated submission (owner_id=user.id)` (v2)
15. `test: smoke test all v1+v2 scenarios pass` (v2)
16. `feat: add pagination to /admin/applications and /my-applications` (v3)
17. `feat: add pagination controls to admin_applications.html and my_applications.html` (v3)
18. `fix: validate page parameter, handle edge cases` (v3)
19. `test: smoke test all v1+v2+v3 scenarios pass` (v3)

---

## 3. Критерии приёмки версии 2 (Definition of Done v2)

- [ ] Проект запускается одной командой (`uvicorn app.main:app --reload`)
- [ ] Лендинг отдаёт HTML с обещанием из `spec.md`
- [ ] Форма заявки работает (v1 сценарий сохранён)
- [ ] Better Auth подключён: таблицы users/sessions/accounts созданы
- [ ] Две учебные учётные записи созданы: parent@... (parent), team@... (staff)
- [ ] Вход/выход работают через Better Auth (cookie-сессия)
- [ ] Заявка имеет `owner_id` (FK → users.id)
- [ ] `/my-applications` показывает только свои заявки (parent)
- [ ] `/admin/applications` показывает все заявки (staff only)
- [ ] Неавторизованный доступ к защищённым эндпоинтам → 302 `/login`
- [ ] Анонимная отправка заявки сохраняется с `owner_id = NULL` (v1 сценарий)
- [ ] Авторизованная отправка заявки → `owner_id = current_user.id`
- [ ] Нет хранения паролей в открытом виде, нет своего механизма сессий/токенов
- [ ] Нет статусов заявок, воронки, карточки родителя (это v3)

## 4. Критерии приёмки версии 3 (Definition of Done v3)

- [ ] Эндпоинт `/admin/applications?page=N` возвращает по 10 заявок на страницу (JSON с метаданными пагинации)
- [ ] Эндпоинт `/my-applications?page=N` возвращает по 10 заявок на страницу (HTML с пагинацией)
- [ ] Шаблон `admin_applications.html` показывает навигацию: «Предыдущая», номера страниц, «Следующая»
- [ ] Шаблон `my_applications.html` показывает навигацию: «Предыдущая», номера страниц, «Следующая»
- [ ] Параметр `page` валидируется: только целые ≥ 1, при превышении total_pages — показывается последняя страница
- [ ] Все сценарии v1+v2 продолжают работать
- [ ] Обновлён ADR.md с записью ADR-008 о пагинации