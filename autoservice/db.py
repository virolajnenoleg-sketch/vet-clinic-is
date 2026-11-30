"""Работа с базой данных SQLite: соединение, инициализация схемы."""
import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(path: str) -> sqlite3.Connection:
    """Открывает соединение с БД.

    :param path: путь к файлу БД или ``:memory:``
    :return: соединение с включёнными внешними ключами и доступом к столбцам по имени
    """
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initSchema(conn: sqlite3.Connection) -> None:
    """Создаёт таблицы и индексы, если они ещё не существуют."""
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()
