import json
import time
from urllib.request import Request, urlopen

host = "http://127.0.0.1:8000"
base = "/api/v1/purchase-requests"


def request(path, expected, data=None):
    body = None if data is None else json.dumps(data).encode()
    headers = {
        "Content-Type": "application/json",
        "X-Role": "initiator",
        "X-Actor": "Smoke",
    }
    with urlopen(Request(host + path, body, headers), timeout=4) as response:
        result = json.load(response)
        print(path, response.status, result["status"])
        if response.status != expected:
            raise RuntimeError("Неожиданный код ответа")
        return result


if __name__ == "__main__":
    for attempt in range(40):
        try:
            if request("/health", 200) == {"status": "ok", "db": "ok"}:
                break
        except OSError:
            pass
        time.sleep(2)
    else:
        raise RuntimeError("Приложение не готово")

    item = request(
        base, 201, dict(product_name="Paper", quantity=2, unit_price=15, budget=30)
    )
    if item["status"] != "DRAFT":
        raise RuntimeError("Ожидался черновик")
    result = request(base + "/" + item["id"] + "/actions/submit", 200, {})
    if result["id"] != item["id"] or result["status"] != "ON_REVIEW":
        raise RuntimeError("Ошибка отправки")
    print("Smoke OK")
