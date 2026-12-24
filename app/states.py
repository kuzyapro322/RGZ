from fastapi import HTTPException


def require(condition, message):
    if not condition:
        raise HTTPException(422, message)


def reset_checks(item):
    item.finance_result = item.purchase_result = "PENDING"


class State:
    roles = {}

    def available(self, role):
        return [name for name, owner in self.roles.items() if owner == role]

    def execute(self, item, action, role, fields):
        if action not in self.roles:
            raise HTTPException(409, "Действие недоступно в текущем состоянии")
        if action not in self.available(role):
            raise HTTPException(403, "Недостаточно прав")
        if action not in ("submit", "check_purchase"):
            require(not fields, "Допускается только комментарий")
        # Вызываем только метод из списка разрешённых действий.
        getattr(self, action)(item, fields)

    def revise(self, item, fields):
        reset_checks(item)
        item.status = "DRAFT"


class DraftState(State):
    roles = {"submit": "initiator"}

    def submit(self, item, fields):
        require("purchase_result" not in fields, "Результат задаёт отдел закупок")
        for key, value in fields.items():
            setattr(item, key, value)
        item.total_amount = item.quantity * item.unit_price
        reset_checks(item)
        item.status = "ON_REVIEW"


class OnReviewState(State):
    roles = {
        "approve": "manager",
        "reject": "manager",
        "revise": "manager",
        "expire": "system",
    }

    def approve(self, item, fields):
        item.status = "CHECKING"

    def reject(self, item, fields):
        item.status = "REJECTED"

    def expire(self, item, fields):
        # Имитация события BPMN через три календарных дня.
        item.status = "EXPIRED"


class CheckingState(State):
    roles = {
        "check_finance": "finance",
        "check_purchase": "procurement",
        "finalize_checks": "system",
    }

    def check_finance(self, item, fields):
        require(item.finance_result == "PENDING", "Бюджет уже проверен")
        item.finance_result = "PASS" if item.total_amount <= item.budget else "FAIL"

    def check_purchase(self, item, fields):
        require(item.purchase_result == "PENDING", "Возможность закупки уже проверена")
        require(set(fields) == {"purchase_result"}, "Нужен только purchase_result")
        item.purchase_result = fields["purchase_result"]

    def finalize_checks(self, item, fields):
        results = (item.finance_result, item.purchase_result)
        require("PENDING" not in results, "Дождитесь ответов обоих отделов")
        item.status = "REJECTED" if "FAIL" in results else "APPROVED"


class ApprovedState(State):
    roles = {"revise": "procurement", "complete": "procurement"}

    def complete(self, item, fields):
        item.status = "COMPLETED"


class CompletedState(State):
    pass


class RejectedState(State):
    pass


class ExpiredState(State):
    pass


STATES = {
    "DRAFT": DraftState(),
    "ON_REVIEW": OnReviewState(),
    "CHECKING": CheckingState(),
    "APPROVED": ApprovedState(),
    "COMPLETED": CompletedState(),
    "REJECTED": RejectedState(),
    "EXPIRED": ExpiredState(),
}
