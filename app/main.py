from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, Depends, Header, Query, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as HTTPError
from sqlalchemy import select, func, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import service, schemas as s
from app.database import SessionLocal
from app.models import PurchaseRequest as Purchase, PurchaseHistory
from app.states import STATES

codes = {
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "invalid_action",
    422: "validation_error",
    503: "db_unavailable",
}
app = FastAPI(
    title="Согласование закупок", responses={n: {"model": s.Error} for n in codes}
)
base = "/api/v1/purchase-requests"


def session():
    with SessionLocal() as db:
        yield db


DB = Annotated[Session, Depends(session)]
Role = Annotated[s.Role, Header(alias="X-Role")]
Actor = Annotated[str, Header(alias="X-Actor", pattern=r"\S", max_length=255)]


@app.exception_handler(HTTPError)
def http_error(request, exc):
    return JSONResponse(
        {"error": codes.get(exc.status_code, "error"), "detail": str(exc.detail)},
        exc.status_code,
    )


@app.exception_handler(RequestValidationError)
def validation(request, exc):
    first = exc.errors()[0]
    return http_error(
        request, HTTPException(422, f"{first['loc'][-1]} — {first['msg']}")
    )


@app.exception_handler(SQLAlchemyError)
def database_error(request, exc):
    return http_error(request, HTTPException(503, "Ошибка обращения к БД"))


@app.get("/health", response_model=s.Health)
def health(db: DB):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "db": "ok"}


@app.post(base, status_code=201, response_model=s.Item)
def create(data: s.Create, db: DB, role: Role, actor: Actor):
    return service.create(db, data, role, actor)


@app.get(base, response_model=s.Page)
def listing(
    db: DB,
    status: list[s.Status] = Query(default=[]),
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    product_name: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    filters = []
    if status:
        filters.append(Purchase.status.in_(status))
    if created_from:
        filters.append(Purchase.created_at >= created_from)
    if created_to:
        filters.append(Purchase.created_at <= created_to)
    if product_name:
        filters.append(Purchase.product_name == product_name)
    total = db.scalar(select(func.count()).select_from(Purchase).where(*filters))
    query = (
        select(Purchase)
        .where(*filters)
        .order_by(Purchase.created_at.desc(), Purchase.id)
        .limit(limit)
        .offset(offset)
    )
    return {"total": total, "items": db.scalars(query).all()}


@app.get(base + "/{id}", response_model=s.Item)
def read(id: UUID, db: DB):
    return service.get_item(db, id)


@app.get(base + "/{id}/actions", response_model=list[str])
def actions(id: UUID, db: DB, role: Role):
    item = service.get_item(db, id)
    return STATES[item.status].available(role)


@app.post(base + "/{id}/actions/{action}", response_model=s.Item)
def perform(
    id: UUID, action: str, db: DB, role: Role, actor: Actor, data: s.Action = s.Action()
):
    return service.execute(db, id, action, data, role, actor)


@app.get(base + "/{id}/history", response_model=list[s.Event])
def history(id: UUID, db: DB):
    service.get_item(db, id)
    query = select(PurchaseHistory).where(PurchaseHistory.purchase_request_id == id)
    return db.scalars(query.order_by(PurchaseHistory.id)).all()
