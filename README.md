# Согласование закупок

[![Purchase CI](https://github.com/kuzyapro322/RGZ/actions/workflows/pipeline.yml/badge.svg?branch=main)](https://github.com/kuzyapro322/RGZ/actions/workflows/pipeline.yml)

РГЗ, вариант 1. Инициатор подаёт заявку, руководитель принимает решение, финансовый отдел проверяет бюджет, а отдел закупок подтверждает возможность покупки. Система сопоставляет результаты.

## Запуск (PowerShell, Git и Docker Compose v2)

```powershell
git clone https://github.com/kuzyapro322/RGZ.git
Set-Location RGZ
"POSTGRES_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content -Encoding ascii .env
docker compose up -d --build
docker compose ps -a
```

Создайте .env один раз. Существующий том хранит исходный пароль. Для остановки выполните `docker compose down`. Сервис migrate завершается с кодом 0. Откройте [Swagger](http://localhost:8000/docs) и [проверку БД](http://localhost:8000/health). Используйте только доверенную учебную среду. Заголовки не удостоверяют личность.

## Пример

POST /api/v1/purchase-requests с X-Role равным initiator и X-Actor равным Student

```json
{"product_name":"Монитор","quantity":2,"unit_price":"100.50","budget":"201.00"}
```

Подставьте полученный id в POST /api/v1/purchase-requests/{id}/actions/{action}. Передавайте имя исполнителя в X-Actor и роль в X-Role. Для пустого тела подходит {}.

| Действие | Роль | Данные |
|---|---|---|
| submit | initiator | При повторной отправке укажите исправленные поля |
| approve, revise или reject | manager | Необязательный comment |
| expire | system | Имитация истечения трёх дней |
| check_finance | finance | Сумма вычисляется автоматически |
| check_purchase | procurement | {"purchase_result":"PASS"} или FAIL |
| finalize_checks | system | После ответов обоих отделов |
| complete или revise | procurement | Для согласованной заявки |

GET по тому же id возвращает карточку, суффикс /history даёт историю, /actions требует X-Role. Список поддерживает повторяемый status, created_from и created_to в ISO 8601, точное product_name, limit до 100 и offset.

## Локальные тесты (Python 3.13)

В отдельном окне PowerShell из корня проекта выполните команды ниже. Тесты очищают таблицы выделенной БД purchase_test. Используйте пустой контейнер.

```powershell
py -3.13 -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
$env:POSTGRES_PASSWORD=[guid]::NewGuid().ToString('N')
$env:POSTGRES_DB='purchase_test'
$env:POSTGRES_PORT='55439'
docker run -d --name purchase-tests -p 127.0.0.1:55439:5432 -e POSTGRES_PASSWORD -e POSTGRES_USER=purchase -e POSTGRES_DB postgres:16-alpine
do { Start-Sleep 1; docker exec purchase-tests pg_isready -U purchase -d purchase_test } until ($LASTEXITCODE -eq 0)
.venv/Scripts/python -m scripts.create_schema
.venv/Scripts/python -m pytest -q
.venv/Scripts/ruff check
docker stop purchase-tests
docker rm purchase-tests
```

Для подключения без Compose обязательна POSTGRES_PASSWORD. Значения по умолчанию для POSTGRES_USER, POSTGRES_DB, POSTGRES_HOST и POSTGRES_PORT равны purchase, purchase, 127.0.0.1 и 5432. Compose использует хост db.

## Как устроен проект

- app/main.py и schemas.py принимают запросы FastAPI и проверяют данные через Pydantic.
- app/service.py блокирует строку, вызывает класс из app/states.py и записывает историю в той же транзакции.
- app/models.py и database.py связывают SQLAlchemy 2 с PostgreSQL 16 через Psycopg.
- scripts/create_schema.py создаёт таблицы, scripts/smoke.py проверяет HTTP. tests/test_api.py содержит сценарии pytest.
- docs содержит диаграммы и таблицу переходов. Dockerfile собирает образ, compose.yaml запускает db, migrate и app.

## GitHub Actions

Добавьте секрет репозитория POSTGRES_PASSWORD. В .github/workflows/pipeline.yml на PR в main и push в main одновременно запускаются Ruff, pytest с отдельным PostgreSQL и сборка образа. Кэш pip сохраняет скачанные пакеты. После успешных проверок push в main запускает временный Compose на GitHub Runner. Smoke проверяет /health, создание и отправку. Затем выводятся логи и удаляется тестовое окружение.
