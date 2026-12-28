"""Docker 안에서 실행하는 예매 서버. Dockerfile의 CMD가 이 파일을 실행한다."""
import json
import os
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB = "/tickets/seats.db"
NAME = os.environ["ROLE"]
SEATS = [str(n) for n in range(1, 11)]
ZONES = [f"{letter}{number}" for letter in "ABCD" for number in range(1, 11)]
with closing(sqlite3.connect(DB)) as db:
    db.execute("""CREATE TABLE IF NOT EXISTS tickets(
        id INTEGER PRIMARY KEY, zone TEXT, seat INTEGER, seller TEXT,
        UNIQUE(zone, seat))""")
    db.commit()

class Ticket(BaseHTTPRequestHandler):
    def send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass  # 상태 확인이 반복되어도 예매 로그는 읽을 수 있게 한다.

    def do_GET(self):
        if self.path != "/health":
            return self.send(404, {})
        with closing(sqlite3.connect(DB)) as db:
            rows = db.execute("SELECT zone,seat,id,seller FROM tickets ORDER BY id").fetchall()
        self.send(200, {"role": NAME, "sold": rows})

    def do_POST(self):
        if self.headers.get("X-Key") != os.environ["LAB_KEY"]:
            return self.send(403, {})
        parts = self.path.split("/")
        if len(parts) != 4 or parts[1] != "book" or parts[2] not in ZONES or parts[3] not in SEATS:
            return self.send(400, {})
        zone, seat = parts[2], int(parts[3])
        try:
            with closing(sqlite3.connect(DB)) as db:
                cur = db.execute("INSERT INTO tickets(zone,seat,seller) VALUES (?,?,?)", (zone,seat,NAME))
                db.commit()
                number = cur.lastrowid
            print("SOLD", NAME, zone, seat, "ticket", number, flush=True)
            self.send(201, {"id": number, "role": NAME})
        except sqlite3.IntegrityError:
            print("ALREADY SOLD", zone, seat, flush=True)
            self.send(409, {"role": NAME})

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Ticket).serve_forever()