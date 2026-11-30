"""Точка входа: запуск веб-сервера. При первом запуске база заполняется демонстрационными данными.

Использование::

    python run.py            # запуск на http://127.0.0.1:5000
    python run.py --reset    # пересоздать базу с демонстрационными данными
"""
import os
import sys
from pathlib import Path

from autoservice import createApp
from autoservice.db import connect
from autoservice.seed import seedDemo


def main() -> None:
    """Создаёт приложение, при необходимости наполняет базу и запускает сервер."""
    app = createApp()
    dbPath = Path(app.config["DATABASE"])
    if "--reset" in sys.argv and dbPath.exists():
        dbPath.unlink()
        app = createApp()
    conn = connect(app.config["DATABASE"])
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        summary = seedDemo(conn, app.config["UPLOAD_DIR"])
        print("База заполнена демонстрационными данными:", summary)
    conn.close()
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)), debug=False)


if __name__ == "__main__":
    main()
