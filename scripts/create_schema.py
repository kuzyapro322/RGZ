# Импорты
from app import models
from app.database import engine

# ==============================
# Раздел III — Создание таблиц БД
# ==============================


def main():
    models.Base.metadata.create_all(bind=engine)
    print("Таблицы базы данных успешно созданы")


if __name__ == "__main__":
    main()
