from uuid import uuid4
from fastapi import HTTPException
from app.models import PurchaseRequest, PurchaseHistory
from app.states import STATES


def get_item(db, id, lock=False):
    item = db.get(PurchaseRequest, id, with_for_update=lock)
    if item is None:
        raise HTTPException(404, "Заявка не найдена")
    return item


def record(db, item, action, previous, role, actor, comment):
    db.add(
        PurchaseHistory(
            purchase_request_id=item.id,
            action=action,
            from_status=previous,
            to_status=item.status,
            actor_role=role,
            actor=actor,
            comment=comment,
        )
    )


def create(db, data, role, actor):
    if role != "initiator":
        raise HTTPException(403, "Создать заявку может только инициатор")
    with db.begin():
        item = PurchaseRequest(
            **data.model_dump(),
            number="Z-" + uuid4().hex[:16].upper(),
            total_amount=data.quantity * data.unit_price,
        )
        db.add(item)
        db.flush()
        record(db, item, "create", None, role, actor, None)
    return item


def execute(db, id, action, data, role, actor):
    with db.begin():
        # Второй отдел дождётся фиксации результата первого.
        item = get_item(db, id, lock=True)
        previous = item.status
        fields = data.model_dump(exclude={"comment"}, exclude_unset=True)
        STATES[previous].execute(item, action, role, fields)
        record(db, item, action, previous, role, actor, data.comment)
    return item
