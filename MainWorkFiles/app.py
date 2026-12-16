import json
import logging
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


class my_data_base:
    def __init__(self, url):
        self.url = url
        with psycopg.connect(url) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS processed_numbers (
                    num NUMERIC PRIMARY KEY
                )
            """)

            conn.execute("ALTER TABLE processed_numbers DROP COLUMN IF EXISTS bank")

    def save_num(self, num):
        with psycopg.connect(self.url) as conn:
            conn.execute("LOCK TABLE processed_numbers IN SHARE ROW EXCLUSIVE MODE")
            rows = conn.execute(
                "SELECT num FROM processed_numbers WHERE num IN (%s, %s)", (num, num + 1)
            )
            stored = {row[0] for row in rows}
            if num in stored:
                return 409, "ОШИБКА! Число уже есть в базе данных!"
            if num + 1 in stored:
                return 409, "ОШИБКА! Увеличенное на 1 число уже есть в базе данных!"
            conn.execute("INSERT INTO processed_numbers (num) VALUES (%s)", (num,))
            return 200, num + 1


class my_apps_server:
    def __init__(self, db, minimum, maximum):
        self.database = db
        self.minimum = minimum
        self.maximum = maximum

    def num_handler(self, num):
        if isinstance(num, str):
            try:
                num = int(num)
            except ValueError:
                pass
        if type(num) is not int or not self.minimum <= num <= self.maximum:
            return 400, f"Ожидается целое число от {self.minimum} до {self.maximum}."
        return self.database.save_num(num)


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def reply(self, status, answer):
        if status >= 400:
            logging.warning("HTTP %s: %s", status, answer)
        body = f"{answer}\n".encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def process_number(self, num):
        try:
            status, answer = self.server.apps.num_handler(num)
        except psycopg.OperationalError:
            status, answer = 503, "База данных недоступна."
        self.reply(status, answer)

    def do_GET(self):
        self.process_number(self.path.strip("/"))

    def do_POST(self):
        if self.path != "/increment":
            self.reply(404, "Путь не найден.")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                raise ValueError
            payload = json.loads(self.rfile.read(length))
            num = payload["number"]
        except (ValueError, KeyError, TypeError, RecursionError):
            self.reply(400, 'Ожидается JSON вида {"number": 5}.')
            return
        self.process_number(num)


if __name__ == "__main__":
    minimum = int(os.getenv("MIN_NUMBER", "0"))
    maximum = int(os.getenv("MAX_NUMBER", "1000000"))
    if not 0 <= minimum <= maximum:
        raise SystemExit("Требуется 0 <= MIN_NUMBER <= MAX_NUMBER.")
    db = my_data_base(os.environ["DATABASE_URL"])
    address = (os.getenv("HOST", "0.0.0.0"), int(os.getenv("PORT", "8000")))
    with ThreadingHTTPServer(address, Handler) as server:
        server.apps = my_apps_server(db, minimum, maximum)
        server.serve_forever()
