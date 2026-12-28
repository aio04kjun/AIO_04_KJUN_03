"""PC에서 실행하는 대시보드. 먼저 docker build -t day53-ticket:lab . 을 실행한다."""
import collections
import http.client
import json
import re
import secrets
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

IMAGE = "day53-ticket:lab"
HTML = Path(__file__).with_name("dashboard.html")
PORT = 18681
NAMES = {"main": "ticket40-main", "backup": "ticket40-backup"}
KOREAN = {"main": "주 서버", "backup": "백업 서버"}
SESSION = secrets.token_hex(6)
VOLUME = "ticket40-" + SESSION
KEY, TOKEN = secrets.token_hex(20), secrets.token_hex(20)
ids, ports = {}, {}
states = dict.fromkeys(NAMES, "created")
history = collections.deque(maxlen=80)
quit_lab = threading.Event()
operation = threading.Lock()
active = "main"
available = False
busy = ""
sold = []
alarm = 0
reason = ""
last_ms = None

def docker(*args, timeout=35):
    result = subprocess.run(["docker", *args], capture_output=True, encoding="utf-8",
                            errors="replace", timeout=timeout)
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[:300] or "Docker 명령 실패")
    return result.stdout.strip()

def log(text, level="info"):
    global alarm
    if level == "alarm":
        alarm += 1
    now = time.strftime("%H:%M:%S")
    history.appendleft([now, level, text])
    print(now, text, flush=True)

# 미리 만든 이미지만 사용한다. Python은 이미지를 빌드하거나 내려받지 않는다.
def check_setup():
    if not HTML.is_file():
        raise SystemExit("ticket.py와 같은 폴더에 dashboard.html이 있어야 합니다.")
    try:
        docker("version", "--format", "{{.Server.Version}}")
    except (OSError, subprocess.SubprocessError, RuntimeError):
        raise SystemExit("Docker Desktop을 켜고 docker version으로 연결을 확인하세요.")
    try:
        lesson = docker("image", "inspect", IMAGE, "--format",
                        '{{index .Config.Labels "ticket40.lesson"}}')
    except RuntimeError:
        lesson = ""
    if lesson != "manual-v2":
        raise SystemExit(f"예매 이미지가 없습니다. 먼저 TicketManual 폴더에서 실행하세요.\ndocker build -t {IMAGE} .")
    for name in NAMES.values():
        if docker("ps", "-aq", "--filter", f"name=^/{name}$"):
            raise SystemExit(f"{name} 컨테이너가 이미 있습니다. 이전 실습을 먼저 끝내세요.")

def prepare():
    docker("volume","create","--label","ticket40.lab="+SESSION,VOLUME)
    for role, name in NAMES.items():
        ids[role] = docker("create","--pull=never","--name",name,"--label","ticket40.lab="+SESSION,
            "-v",VOLUME+":/tickets","-p","127.0.0.1::8000",
            "-e","ROLE="+role,"-e","LAB_KEY="+KEY,IMAGE)

def cleanup():
    # 이번에 붙인 라벨로 실습용 컨테이너와 저장 공간만 찾는다.
    owned = docker("ps","-aq","--no-trunc","--filter","label=ticket40.lab="+SESSION).split()
    if owned:
        docker("rm","-f",*owned)
    volumes = docker("volume","ls","-q","--filter","label=ticket40.lab="+SESSION).split()
    if VOLUME in volumes:
        docker("volume","rm",VOLUME)
    print("실습을 마쳤습니다. 정리한 컨테이너",len(owned),flush=True)

def request(role, path="/health"):
    conn = http.client.HTTPConnection("127.0.0.1", ports[role], timeout=1.2)
    try:
        conn.request("GET" if path == "/health" else "POST", path, headers={"X-Key":KEY})
        reply = conn.getresponse()
        body = json.loads(reply.read())
        if reply.status == 400:
            return 400, {"message":"구역과 자리 번호를 확인하세요."}
        if body.get("role") != role:
            raise ValueError("서버 이름이 다릅니다.")
        return reply.status, body
    finally:
        conn.close()

def health(role):
    global last_ms, sold
    start = time.monotonic()
    code, data = request(role)
    if code != 200:
        raise RuntimeError("예매 내역을 읽을 수 없습니다.")
    sold = data["sold"]
    last_ms = round((time.monotonic()-start)*1000,1)

def start(role):
    docker("start",ids[role])
    states[role] = "running"
    ports[role] = int(docker("inspect","-f",
        '{{(index (index .NetworkSettings.Ports "8000/tcp") 0).HostPort}}', ids[role]))
    for _ in range(25):
        try:
            health(role)
            return
        except (OSError, http.client.HTTPException, ValueError, RuntimeError):
            time.sleep(.2)
    raise RuntimeError(KOREAN[role]+"가 예매 내역을 불러오지 못했습니다.")

def halt(role):
    docker("stop","-t","1",ids[role])
    states[role] = "exited"

def outage(message):
    global available, reason, last_ms
    if available or reason != message:
        log(message, "alarm")
    available, reason, last_ms = False, message, None

# 감시하는 쪽은 알림만 보낸다. 백업을 켜는 코드는 여기에 없다.
def watch():
    while not quit_lab.wait(1):
        with operation:
            if quit_lab.is_set():
                return
            try:
                rows = docker("ps","-a","--no-trunc","--filter","label=ticket40.lab="+SESSION,
                              "--format","{{.ID}} {{.State}}",timeout=6)
                actual = dict(line.split() for line in rows.splitlines())
                for role in NAMES:
                    states[role] = actual.get(ids[role],"missing")
            except Exception:
                states.update(dict.fromkeys(NAMES,"unknown"))
            if available:
                try:
                    if states[active] in ("exited","missing","dead"):
                        raise RuntimeError("stopped")
                    health(active)
                except Exception:
                    outage(KOREAN[active]+"가 응답하지 않습니다. 모든 구역에서 예매가 멈췄습니다.")

# 화면에서 버튼을 눌러야만 담당 서버가 바뀐다.
def switch(action):
    global active, busy, available, reason
    try:
        if action == "stop":
            halt("main")
            outage("주 서버가 꺼졌습니다. 40개 구역 모두 예매가 멈췄습니다.")
            return
        target = "backup" if action == "backup" else "main"
        if target != active and states[active] not in ("exited","created","missing","dead"):
            halt(active)
        available = False
        start(target)  # 새 서버가 이전 예매 내역을 읽을 수 있어야 예매를 다시 받는다.
        active, available, reason = target, True, ""
        log(f"{KOREAN[target]}에서 예매를 받습니다. 팔린 표 {len(sold)}장.", "ok")
    except Exception as exc:
        outage("서버를 바꾸지 못했습니다. Docker 상태를 확인하세요.")
        print(exc, flush=True)
    finally:
        busy = ""
        operation.release()

def book(path):
    if not operation.acquire(timeout=.8):
        return 503, {"message":"작업 중입니다. 잠시 뒤 다시 눌러 주세요."}
    try:
        if not available or busy:
            return 503, {"message":"예매가 멈췄습니다. 관리자가 서버를 켜야 합니다."}
        code, data = request(active, path)
        if code == 201:
            zone, seat = path.split("/")[2:]
            sold.append([zone,int(seat),data["id"],active])
            log(f'{zone}구역 {seat}번 · 예매 번호 {data["id"]} · {KOREAN[active]}')
        elif code == 409:
            data["message"] = "이미 팔린 자리입니다."
        return code, data
    except Exception:
        outage("예매 결과를 확인하지 못했습니다. 서버를 켠 뒤 예매 내역부터 확인하세요.")
        return 503, {"message":reason}
    finally:
        operation.release()

def snapshot():
    return dict(active=active, available=available, busy=busy, sold=sold, alarm=alarm,
                reason=reason, events=list(history), states=states, ms=last_ms, now=time.strftime("%H:%M:%S"))

# 학생 PC의 웹 화면. 모든 예매는 같은 주소를 거친다.
class Screen(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, payload):
        html = isinstance(payload, str)
        data = (payload if html else json.dumps(payload)).encode()
        self.send_response(code)
        self.send_header("Content-Type", ("text/html" if html else "application/json")+"; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Frame-Options","DENY")
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def local(self):
        return self.headers.get("Host") in (f"localhost:{PORT}",f"127.0.0.1:{PORT}")

    def do_GET(self):
        if not self.local():
            return self.send(403,{})
        if self.path == "/":
            return self.send(200, HTML.read_text(encoding="utf-8").replace("__TOKEN__", TOKEN))
        if self.path == "/state":
            return self.send(200, snapshot())
        if self.path in ("/logs/main","/logs/backup"):
            role = self.path.split("/")[-1]
            try:
                lines = docker("logs","--tail","30",ids[role],timeout=5)
                return self.send(200,{"lines":lines or "아직 예매한 표가 없습니다."})
            except Exception:
                return self.send(503,{"lines":"Docker 로그를 불러올 수 없습니다."})
        self.send(404,{})

    def do_POST(self):
        global busy
        if not self.local() or self.headers.get("X-Lab") != TOKEN:
            return self.send(403,{})
        if self.path.startswith("/book/"):
            if not re.fullmatch(r"/book/[A-D](?:[1-9]|10)/(?:[1-9]|10)", self.path):
                return self.send(400,{"message":"구역과 자리 번호를 확인하세요."})
            return self.send(*book(self.path))
        action = self.path.strip("/")
        if action not in ("stop","backup","restore","finish"):
            return self.send(404,{})
        if not operation.acquire(timeout=1):
            return self.send(409,{"message":"서버가 작업 중입니다."})
        if action == "finish":
            quit_lab.set()
            self.send(200,{})
            operation.release()
            self.server.shutdown()
            return
        allowed = {"stop":available and active=="main",
                   "backup":not available and active=="main",
                   "restore":active=="backup" or not available}
        if not allowed[action] or quit_lab.is_set():
            operation.release()
            return self.send(409,{"message":"서버 상태가 바뀌었습니다. 화면을 다시 확인하세요."})
        busy = {"stop":"주 서버를 끄고 있습니다.", "backup":"백업 서버에서 예매 내역을 읽고 있습니다.",
                "restore":"주 서버로 돌아가고 있습니다."}[action]
        threading.Thread(target=switch,args=(action,)).start()
        self.send(202,{})

if __name__=="__main__":
    try:
        web = ThreadingHTTPServer(("127.0.0.1", PORT), Screen)
    except OSError:
        raise SystemExit("18681 포트가 열려 있습니다. 먼저 실행한 창을 확인하세요.")
    check_setup()
    try:
        prepare()
        start("main")
        available = True
        log("주 서버에서 40개 구역의 예매를 받습니다.", "ok")
        print(f"http://127.0.0.1:{PORT}/", flush=True)
        threading.Thread(target=watch,daemon=True).start()
        web.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        quit_lab.set()
        web.server_close()
        with operation:
            cleanup()