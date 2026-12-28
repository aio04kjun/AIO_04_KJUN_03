"""공연 티켓 예매 실습. py -3.13 ticket_ops.py 로 실행하고 Ctrl+C로 끝냅니다."""
import argparse
import collections
import concurrent.futures as futures
import http.client
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# 1. 컨테이너 안에서 실행할 예매 서버. 같은 코드를 40개가 나눠 쓴다.
WORKER = r'''
import json, os, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
name = os.environ["WORKER"]
mode = "ok"

class Ticket(BaseHTTPRequestHandler):
    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def do_POST(self):
        global mode
        if self.headers.get("X-Key") != os.environ["LAB_KEY"]:
            return self.reply(403, {})
        if self.path in ("/ok", "/error", "/slow"):
            mode = self.path[1:]
            print("MODE", mode, flush=True)
            return self.reply(200, {"mode":mode})
        if self.path != "/ticket":
            return self.reply(404, {})
        self.serve(True)

    def do_GET(self):
        if self.path != "/health":
            return self.reply(404, {})
        self.serve(False)

    def serve(self, booking):
        if mode == "slow":
            time.sleep(1.6)
        if mode == "error":
            return self.reply(503, {"server":name})
        body = {"server":name}
        if booking:
            body["ticket"] = uuid.uuid4().hex[:10].upper()
            print("TICKET", name, body["ticket"], flush=True)
        self.reply(200, body)

    def log_message(self, fmt, *args):
        if self.path != "/health" or mode != "ok":
            print(time.strftime("%H:%M:%S UTC"), fmt % args, flush=True)

ThreadingHTTPServer(("0.0.0.0",8000),Ticket).serve_forever()
'''

ZONES = [letter + str(i) for letter in "AB" for i in range(1,11)]
LABEL = "io.ticketops.day53=live-v1"
KEY = secrets.token_hex(18)
PORT = 18680
HOOK = os.getenv("TICKETOPS_WEBHOOK","")
stop = threading.Event()
lock = threading.RLock()
nodes, zones = {}, {}
events = collections.deque(maxlen=150)
samples = collections.deque(maxlen=90)
sequence = 0
total = failed = 0
rate = 2
ready = False
error = ""
monitor_time = 0
engine = "연결 중"
hook_state = "꺼짐" if not HOOK else "준비됨"
pool = futures.ThreadPoolExecutor(max_workers=32)
actions = futures.ThreadPoolExecutor(max_workers=6)

def docker(*args, timeout=40):
    p = subprocess.run(["docker",*args], capture_output=True, encoding="utf8",
                       errors="replace",timeout=timeout)
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[:300] or "Docker 명령 실패")
    return p.stdout.strip()

def clock():
    return time.strftime("%H:%M:%S")

def push(text):
    global hook_state
    try:
        req = urllib.request.Request(HOOK, json.dumps({"text":text}).encode(),
                                     {"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=4) as r:
            hook_state = f"전송 완료 · {r.status}"
    except Exception:
        hook_state = "전송 실패 · 주소를 확인하세요"

def note(kind, zone, text):
    global sequence
    with lock:
        sequence += 1
        events.appendleft(dict(id=sequence, time=clock(), zone=zone, kind=kind, text=text))
    print(clock(),zone,text,flush=True)
    if HOOK and kind in ("alarm","switch","safe") and not stop.is_set():
        pool.submit(push, f"[TicketOps] {zone} {text}")

# 2. 이름과 라벨이 모두 맞는 실습용 컨테이너만 찾는다. 다른 앱은 건드리지 않는다.
def owned():
    lines = docker("ps","-a","--no-trunc","--filter","label="+LABEL,
                   "--format","{{.ID}} {{.Names}} {{.State}}")
    found = {}
    for line in lines.splitlines():
        cid,name,state = line.split()
        if re.fullmatch(r"tix53-[ab](10|[1-9])-(main|spare)",name):
            found[cid]=(name,state)
    return found

def remove(ids):
    live = set(ids) & set(owned())
    if live:
        docker("rm","-f",*sorted(live),timeout=120)
    print("정리한 실습 컨테이너",len(live),flush=True)

def start_node(n):
    docker("start",n["id"])
    port = docker("inspect","-f",'{{(index (index .NetworkSettings.Ports "8000/tcp") 0).HostPort}}',n["id"])
    n.update(port=int(port),state="running",health="확인 중")

def create(item):
    zone,role = item
    name = f"tix53-{zone.lower()}-{role}"
    cid = docker("create","--pull=never","--label",LABEL,"--name",name,
                 "--memory","80m","--cpus","0.35","--pids-limit","64",
                 "--log-opt","max-size=2m","--log-opt","max-file=2",
                 "-p","127.0.0.1::8000","-e","WORKER="+name,"-e","LAB_KEY="+KEY,
                 IMAGE,"python","-u","-c",WORKER)
    n = dict(id=cid,name=name,port=None,state="created",health="대기",ms=None,cpu="—",mem="—")
    with lock:
        nodes[name]=n
        zones[zone][role]=n
    if role=="main" and not stop.is_set():
        start_node(n)

def call(n,path,timeout=0.8):
    if not n["port"] or n["state"] in ("exited","missing","dead"):
        return "연결 끊김",{},None
    c = http.client.HTTPConnection("127.0.0.1",n["port"],timeout=timeout)
    begin = time.monotonic()
    try:
        c.request("GET" if path=="/health" else "POST",path,headers={"X-Key":KEY})
        r=c.getresponse()
        data=json.loads(r.read())
        ms=round((time.monotonic()-begin)*1000,1)
        if path in ("/health","/ticket") and data.get("server") != n["name"]:
            return "다른 서버",{},ms
        return str(r.status),data,ms
    except TimeoutError:
        return "시간 초과",{},None
    except (OSError,http.client.HTTPException,ValueError):
        return "연결 끊김",{},None
    finally:
        c.close()

def probe(n):
    if n["state"] in ("exited","missing","dead"):
        n.update(health="연결 끊김",ms=None)
        return False
    status,_,ms=call(n,"/health")
    n.update(health=status,ms=ms)
    return status=="200"

def wait_for(n):
    for _ in range(22):
        if stop.wait(.25):
            return False
        if probe(n):
            return True
    return False

# 3. 구역마다 두 번 확인한다. 백업이 200을 돌려줘야 예매를 넘긴다.
def take_over(k,z):
    n=z["spare"]
    try:
        start_node(n)
        if not wait_for(n):
            raise RuntimeError("백업 서버가 응답하지 않습니다.")
        z.update(route="spare",phase="backup",miss=0)
        note("switch",k,"이제 백업 서버에서 예매할 수 있어요.")
    except Exception as exc:
        z.update(route=None,phase="down")
        note("alarm",k,"백업을 켜지 못했어요. "+str(exc))
    finally:
        z["busy"]=False

def monitor():
    global monitor_time
    while not stop.is_set():
        begin=time.monotonic()
        jobs=[]
        for k,z in zones.items():
            role=z["route"]
            if role=="spare" and not z["busy"]:
                pool.submit(probe,z["main"])
            if role and not z["busy"]:
                jobs.append((k,z,role,z["generation"],pool.submit(probe,z[role])))
        for k,z,role,gen,f in jobs:
            ok=f.result()
            with lock:
                if stop.is_set() or z["busy"] or z["generation"]!=gen or z["route"]!=role:
                    continue
                z["miss"]=0 if ok else z["miss"]+1
                if z["miss"]<2:
                    continue
                reason=z[role]["health"]
                if z[role]["state"]=="exited":
                    reason="서버 꺼짐"
                z.update(route=None,phase="switching" if role=="main" else "down")
                if role=="main":
                    z["busy"]=True
                    note("alarm",k,f"주 서버에 문제가 생겼어요 ({reason}). 백업 서버를 켜고 있어요.")
                    actions.submit(take_over,k,z)
                else:
                    note("alarm",k,f"백업도 응답하지 않아요 ({reason}). 주 서버를 복구하세요.")
        monitor_time=time.time()
        stop.wait(max(.1,1.5-(time.monotonic()-begin)))

def operate(k,op):
    z=zones[k]
    main=z["main"]
    try:
        if op=="restore":
            # 백업으로 받는 동안 주 서버를 검증한다. 두 번 통과한 뒤에만 경로를 바꾼다.
            start_node(main)
            for _ in range(12):
                if call(main,"/ok")[0]=="200":
                    break
                time.sleep(.3)
            if not wait_for(main) or stop.wait(.6) or not probe(main):
                raise RuntimeError("주 서버의 응답을 다시 확인하세요.")
            z.update(route="main",phase="normal",miss=0)
            spare=z["spare"]
            if spare["port"]:
                docker("stop","-t","1",spare["id"])
                spare.update(port=None,state="exited",health="대기",ms=None,cpu="—",mem="—")
            note("safe",k,"이제 주 서버에서 다시 예매할 수 있어요.")
        else:
            n=z[z["route"]]
            if op=="stop":
                docker("stop","-t","1",n["id"])
                n.update(state="exited",health="연결 끊김",ms=None,cpu="—",mem="—")
            elif call(n,"/"+op)[0]!="200":
                raise RuntimeError("서버에 명령이 닿지 않았어요.")
            note("test",k,{"stop":"서버를 껐습니다.","error":"503 오류를 냅니다.","slow":"응답을 1.6초 늦춥니다."}[op])
    except Exception as exc:
        note("alarm",k,"요청을 마치지 못했어요. "+str(exc))
    finally:
        z["busy"]=False

def inventory():
    global engine
    while not stop.is_set():
        try:
            state=owned()
            for n in list(nodes.values()):
                n["state"]=state.get(n["id"],("","missing"))[1]
            engine="연결됨"
        except Exception:
            if engine!="연결 끊김":
                note("alarm","전체","Docker 연결이 끊겼어요. Docker Desktop을 확인하세요.")
            engine="연결 끊김"
        stop.wait(3)

def stats():
    while not stop.is_set():
        try:
            ids=[n["id"] for n in nodes.values() if n["state"]=="running"]
            if ids:
                rows=docker("stats","--no-stream","--format","{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}",*ids,timeout=25)
                for row in rows.splitlines():
                    name,cpu,mem=row.split("|")
                    if name in nodes and nodes[name]["state"]=="running":
                        nodes[name].update(cpu=cpu,mem=mem.split("/")[0].strip())
        except Exception:
            for n in nodes.values():
                n.update(cpu="—",mem="—")
        stop.wait(8)

# 4. 실습용 예매 요청. 백업도 같은 주소로 들어온 요청을 실제로 처리한다.
def book(k):
    global total,failed
    z=zones[k]
    role=z["route"]
    result={}
    if role:
        status,result,_=call(z[role],"/ticket")
    else:
        status="전환 중" if z["phase"]=="switching" else "중단"
    ok=status=="200" and bool(result.get("ticket"))
    with lock:
        total+=1
        failed+=int(not ok)
        z["booked" if ok else "lost"]+=1
    return dict(ok=ok,status=status,zone=k,ticket=result.get("ticket"),server=result.get("server"))

def traffic():
    i=0
    while not stop.is_set():
        if rate:
            pool.submit(book,ZONES[i%len(ZONES)])
            i+=1
        stop.wait(1/(rate or 5))

def chart():
    a,b=0,0
    while not stop.wait(1):
        with lock:
            samples.append([clock(),total-a,failed-b])
            a,b=total,failed

def snapshot():
    with lock:
        return json.dumps(dict(ready=ready,error=error,count=len(nodes),engine=engine,
             zones=zones if ready else {},events=list(events),samples=list(samples),
             total=total,failed=failed,rate=rate,hook=hook_state,clock=clock(),
             stale=bool(ready and time.time()-monitor_time>6))).encode()

def runloop(task):
    threading.Thread(target=task,daemon=True).start()

def setup():
    global ready,error,monitor_time
    try:
        if owned():
            raise RuntimeError("이전 실습이 남아 있어요. Ctrl+C로 끝내고 --clean을 실행하세요.")
        try:
            docker("image","inspect",IMAGE)
        except RuntimeError:
            raise RuntimeError(f"{IMAGE} 이미지가 없어요. 이론 파일의 준비 단계를 확인하세요.")
        for k in ZONES:
            zones[k]=dict(route="main",phase="normal",miss=0,busy=False,generation=0,booked=0,lost=0)
        with futures.ThreadPoolExecutor(max_workers=5) as group:
            tasks=[group.submit(create,(k,r)) for k in ZONES for r in ("main","spare")]
            for task in tasks:
                task.result()
                if stop.is_set():
                    return
        if not all(pool.map(wait_for,[z["main"] for z in zones.values()])):
            raise RuntimeError("일부 주 서버가 응답하지 않아요. Docker 자원을 확인하세요.")
        monitor_time=time.time()
        ready=True
        note("safe","전체","20개 구역에서 예매를 시작합니다.")
        for task in (monitor,inventory,stats,traffic,chart):
            runloop(task)
    except Exception as exc:
        error=str(exc)
        print(error,flush=True)

PAGE = r'''<!doctype html>
<html lang="ko">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>TicketOps | 공연 예매</title>
<style>
*{box-sizing:border-box}
:root{--ink:#142844;--sub:#536784;--line:#dde5ef;--blue:#2f55ce;--mint:#087963;--red:#ba2a42;--navy:#102441}
body{margin:0;background:#f1f5fa;color:var(--ink);font:15px/1.5 'Segoe UI','Malgun Gothic',sans-serif;letter-spacing:-.25px}
button,select{font:inherit;font-weight:600;cursor:pointer;border:1px solid #ccd7e6;background:white;color:inherit;padding:8px 13px;border-radius:7px}
button:hover,select:hover{background:#eef3ff;border-color:#94abdb}
button:disabled{opacity:.5;cursor:default}
:focus-visible{outline:3px solid #f59e0b;outline-offset:2px}
header{background:#fff;border-bottom:1px solid var(--line)}
.wrap{max-width:1450px;margin:auto;padding:0 3%}
.row,header .wrap,.tools,nav,.brand{display:flex;align-items:center;gap:12px}
.row,header .wrap{justify-content:space-between}
header .wrap{min-height:70px;gap:26px}
#finish{color:var(--sub);font-size:13px;border:0;padding:6px}.brand{font-size:23px;font-weight:760;letter-spacing:-1px;gap:9px}
nav{margin-right:auto;gap:4px}
nav button{border:none;background:none;padding:10px 15px;color:var(--sub)}
nav .chosen,.chosen{color:#2448bf;background:#e7eeff}
#sound{font-size:14px}
#pulse{color:var(--mint);font-size:14px;font-weight:600}
small,.muted{font-size:13px;color:var(--sub)}
h1,h2,p,h3{margin:0}
h1{font-size:25px;letter-spacing:-1px}
h2{font-size:18px;letter-spacing:-.65px}
h3{font-size:15px}
.intro{margin:22px 0 18px;flex-wrap:wrap}
.grid{display:grid;grid-template-columns:1.38fr 1fr;gap:18px;align-items:stretch}
.panel{background:white;border:1px solid var(--line);border-radius:13px;min-width:0;padding:20px}
.map{background:var(--navy);color:white;display:flex;flex-direction:column;justify-content:space-between;position:relative;overflow:hidden;border:0}
.map small{color:#bfd0ea}
#map{display:block;width:100%;margin:auto;max-height:371px}
#map g[role]{cursor:pointer;outline:none}
#map g[role]:hover path,#map g[role]:focus-visible path{stroke:#fff;stroke-width:3}
.legend{display:flex;gap:14px;justify-content:center;flex-wrap:wrap;font-size:13px;color:#dce7f8}
.legend i{display:inline-block;width:9px;height:9px;border-radius:3px;margin-right:5px}
.tag{font-size:13px;font-weight:700;color:var(--mint);background:#e3f6ef;border-radius:5px;padding:4px 9px}
.tag.backup{color:#8d4f04;background:#fff0ce}
.tag.down,.tag.switching,.bad{color:var(--red);background:#fff0f2}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}
.unit{border:1px solid var(--line);padding:12px;border-radius:9px;min-width:0}
.unit.on{border:1px solid #91a9ed;background:#f5f8ff}
.unit small{font:12px/1.6 Consolas,monospace;display:block;overflow-wrap:anywhere;margin:3px 0 9px}
.unit strong{color:#2954c9;font-size:12px}
.unit .row{font-size:13px;gap:4px;margin-top:3px}
.unit .row span:first-child{color:var(--sub)}
.unit button{border:0;background:transparent;padding:6px 0 0;color:var(--blue);font-size:13px}
#machine h2{font-size:21px}
#receipt{font-size:13px;overflow-wrap:anywhere;margin:9px 0 0;min-height:21px}
.book{display:flex;align-items:center;gap:12px;margin-top:14px;justify-content:space-between}
.primary{color:white;background:var(--blue);border-color:var(--blue)}
.primary:hover{background:#2345b5}
.light{color:var(--blue);background:#eef3ff;border-color:#cedafb}
.actions{padding-top:12px;margin-top:13px;border-top:1px solid var(--line)}
.actions .tools{margin-top:9px;gap:6px;flex-wrap:wrap}
.actions button{font-size:14px;flex:1;white-space:nowrap;padding:8px}
.danger{color:var(--red);border-color:#efcbcf}
.danger:hover{background:#fff1f2}
.bottom{margin:18px 0 30px}
#plot{width:100%;display:block;margin-top:8px}
#feed{max-height:195px;overflow:auto;margin-top:10px}
.event{width:100%;display:grid;grid-template-columns:67px 55px 1fr;text-align:left;border:none;border-top:1px solid var(--line);border-radius:0;align-items:baseline;padding:12px 0;font-weight:500;font-size:14px;gap:4px}
.event time{font:13px Consolas,monospace;color:var(--sub)}
.event b{color:var(--mint)}.event.alarm b,.alarmText{color:var(--red)}.event.switch b{color:#a96009}.event.test b{color:var(--blue)}
#warning{background:#ffe4e8;color:#902538;padding:12px;border-radius:8px;margin:14px 0}
#toast{position:fixed;right:22px;bottom:22px;max-width:min(450px,90vw);box-shadow:0 8px 30px #10244133;padding:16px;background:white;border:2px solid #d85265;border-radius:9px;z-index:5}
#toast p{margin:6px 0 10px}
table{width:100%;border-collapse:collapse;margin-top:14px;text-align:left;white-space:nowrap;font-size:14px}
th,td{border-bottom:1px solid var(--line);padding:9px}
th{color:var(--sub);background:#f4f7fb}
td button{font-size:14px;padding:4px 8px;color:var(--blue)}
#list{overflow:auto}
dialog{width:min(720px,96vw);border:0;border-radius:14px;padding:22px;color:var(--ink)}
dialog::backdrop{background:#0c1d39aa}
pre{background:var(--navy);color:#cdf3eb;overflow:auto;padding:16px;font:14px/1.7 Consolas,monospace;border-radius:8px;max-height:60vh}
[hidden]{display:none!important}
#boot{padding:48px 24px;text-align:center;margin-top:40px}
progress{width:min(500px,90%);accent-color:var(--blue);margin:16px}
#bell{color:var(--red)}
@media(max-width:1030px){.grid{grid-template-columns:1fr 1fr}.wrap{padding:0 2%}.panel{padding:15px}header .wrap{gap:9px}nav button{padding:8px}.legend{gap:8px}.actions button{font-size:13px}.book{flex-wrap:wrap}#pulse{display:none}}
@media(max-width:930px){.grid{grid-template-columns:1fr}header .wrap{flex-wrap:wrap;padding:11px 3%}nav{order:3;width:100%}.wrap{padding:0 3%}.intro{gap:10px;margin:16px 0}.tools{flex-wrap:wrap}h1{font-size:22px}#map{max-height:320px}.bottom{margin-top:14px}.map .row{flex-wrap:wrap}.unit{padding:9px}.unit .row{font-size:12px}.legend{font-size:12px}.panel{padding:13px}.actions button{min-width:42%}.row{gap:6px}.unit small{font-size:11px}}
@media(max-width:440px){.brand{font-size:18px}.brand svg{width:26px}#sound,#finish{font-size:12px;padding:6px}header .tools{gap:4px}nav button{font-size:13px;padding:6px}.map .row small{font-size:11px}.map h2{font-size:16px}}
</style>
<header><div class="wrap">
<div class="brand"><svg width="35" height="35" viewBox="0 0 36 36" aria-hidden="true"><rect width="36" height="36" rx="10" fill="#3156cf"/><path d="M6 11H30V16Q25 18 30 20V25H6V20Q11 18 6 16Z" fill="white"/><path d="M21 11V25" fill="none" stroke="#3156cf" stroke-dasharray="3 2" stroke-width="2"/></svg>TicketOps</div>
<nav><button onclick="view(0)" class="chosen">공연장</button><button onclick="view(1)">컨테이너 40개</button><button onclick="view(2)">관리자 알림 <span id="bell"></span></button></nav>
<div class="tools"><span id="pulse">연결 중</span><button id="sound" onclick="ring()">소리 켜기</button><button id="finish" onclick="$('end').showModal()">실습 끝내기</button></div>
</div></header>
<main class="wrap">
<div id="warning" role="alert" hidden></div>
<section class="panel" id="boot"><h1>예매 서버를 준비하고 있어요</h1><progress id="progress" max="40"></progress><p id="prep"></p></section>
<div id="content" hidden>
<div class="row intro"><h1 id="title">공연 티켓 예매 현황</h1><div class="tools">
<label for="speed">연습용 예매</label><select id="speed" onchange="changeRate()"><option value="0">멈춤</option><option selected value="2">평소 · 초당 2건</option><option value="15">예매 시작 · 초당 15건</option></select>
</div></div>
<section id="home">
<div class="grid">
<div class="panel map">
<div class="row"><h2>공연장 좌석표</h2><small id="counts"></small></div>
<svg id="map" viewBox="0 0 640 355" aria-label="구역을 고르면 해당 서버의 상태를 볼 수 있습니다"></svg>
<div class="legend"><span><i style="background:#57d6bd"></i>주 서버</span><span><i style="background:#ffcd70"></i>백업 사용</span><span><i style="background:#ff8396"></i>오류</span><span><i style="border:2px solid white"></i>선택한 구역</span></div>
</div>
<div id="machine" class="panel">
<div class="row"><h2 id="zone"></h2><span class="tag" id="status"></span></div>
<div class="cols" id="units"></div>
<div class="book"><span id="score"></span><button class="primary" id="buy" onclick="buy()">한 장 예매하기</button></div>
<p id="receipt" class="muted" aria-live="polite">예매하면 어느 서버가 처리했는지 여기에 나옵니다.</p>
<div class="actions"><div class="row"><h3 id="testTitle">장애 실험</h3><small>이 구역만 바뀝니다</small></div>
<div class="tools"><button onclick="act('error')" title="서버는 켜 둔 채 HTTP 503을 돌려줍니다.">503 오류</button><button onclick="act('slow')">응답 늦추기</button><button onclick="act('stop')" class="danger">서버 끄기</button><button onclick="act('restore')" class="light">주 서버 복구</button></div></div>
</div></div>
<div class="grid bottom">
<div class="panel"><div class="row"><h2>실시간 예매</h2><small id="totals"></small></div>
<svg id="plot" viewBox="0 0 610 146" role="img" aria-label="최근 60초간 예매 시도와 실패 건수"></svg>
<div class="row"><small>최근 60초 · 초당 건수</small><small><b style="color:#335bd7">● 시도</b>　<b class="alarmText">● 실패</b></small></div></div>
<div class="panel"><div class="row"><h2>관리자 알림</h2><button class="light" onclick="view(2)">모두 보기</button></div><div id="feed"></div></div>
</div>
</section>
<section class="panel" id="inventory" hidden><div class="row"><h2>서버별 상태</h2><select id="filter" onchange="paint()"><option value="">40개 모두</option><option value="active">예매 받는 서버</option><option value="issue">확인이 필요한 서버</option><option value="spare">백업 서버</option></select></div><div id="list"></div></section>
<section class="panel" id="alerts" hidden><div class="row"><h2>최근 알림</h2><small id="hook"></small></div><div id="history"></div></section>
</div></main>
<aside id="toast" hidden role="alert"><b id="alarmTitle"></b><p id="alarmMsg"></p><div class="row"><button class="light" onclick="goAlert()">서버 보기</button><button onclick="hideAlert()">확인</button></div></aside>
<dialog id="end" style="max-width:440px"><h2>예매 실습을 끝낼까요?</h2><p style="margin:16px 0">이 실습에서 만든 컨테이너 40개와 예매 기록이 사라집니다. 오전 수업에서 쓴 컨테이너는 그대로 둡니다.</p><div class="row"><button onclick="$('end').close()">계속하기</button><button class="danger" onclick="finishLab()">끝내기</button></div></dialog>
<dialog id="logs"><div class="row"><h2 id="logTitle"></h2><button onclick="$('logs').close()">닫기</button></div><pre id="lines"></pre><small>최근 35줄 · 3초마다 갱신 · 컨테이너 시각은 UTC</small></dialog>
<script>
const TOKEN="__TOKEN__";
const $=id=>document.getElementById(id), esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
let data,selected="A5",page=0,seen=0,alarmZone,ctx,sound=false,lastRead=0,activeLog='',logTimer;
const phases={normal:"주 서버 사용 중",backup:"백업 서버 사용 중",switching:"백업 켜는 중",down:"예매 중단"};
const roles={main:"주 서버",spare:"백업 서버"};
function seatMap(){
 let svg='<rect x="207" y="12" width="226" height="37" rx="6" fill="#304967"/><path d="M214 50H426" stroke="#95b7ef" stroke-width="3"/><text x="320" y="37" font-size="17" fill="#e2eafa" font-weight="700">무대</text>';
 const point=(r,a)=>[320-r*Math.cos(a),46+r*.965*Math.sin(a)];
 for(let j=0;j<2;j++)for(let i=0;i<10;i++){
   let k="AB"[j]+(i+1),a=Math.PI*i/10+.014,b=Math.PI*(i+1)/10-.014;
   let r=150+80*j,R=r+71,mid=(a+b)/2,[x,y]=point((r+R)/2,mid);
   let d='M'+point(R,a)+' A'+R+' '+(R*.965)+' 0 0 0 '+point(R,b)+' L'+point(r,b)+' A'+r+' '+(r*.965)+' 0 0 1 '+point(r,a)+' Z';
   svg+='<g id="s'+k+'" role="button" tabindex="0" onclick="pick(\''+k+'\')" onkeydown="keyPick(event,\''+k+'\')"><path d="'+d+'" stroke-linejoin="round" /><text x="'+x+'" y="'+(y+6)+'" font-weight="750" font-size="18" fill="#102441">'+k+'</text>';
   for(let delta of [-.065,0,.065]){
      let [u,v]=point(R-10,mid+delta);
      svg+='<circle cx="'+u+'" cy="'+v+'" r="2.1" fill="#0b2946" opacity=".36"/>';
   }
   svg+='</g>';
 }
 $('map').innerHTML='<g text-anchor="middle">'+svg+'<text x="320" y="92" fill="#bfd3ef" font-size="16">예매 가능한 구역</text><text id="live" x="320" y="144" fill="white" font-size="46" font-weight="700"></text><text id="mapSub" x="320" y="174" fill="#b1c8eb" font-size="15"></text></g>';
}
function keyPick(e,k){if(['Enter',' '].includes(e.key)){e.preventDefault();pick(k)}}
function pick(k){
 if(!data.zones[k])return;
 selected=k;$('receipt').textContent='예매하면 어느 서버가 처리했는지 여기에 나옵니다.';
 view(0);
 if(innerWidth<=880)$('machine').scrollIntoView({block:'nearest'});
}
function view(p){
 page=p;['home','inventory','alerts'].forEach((id,i)=>$(id).hidden=i!==p);
 document.querySelectorAll('nav button').forEach((b,i)=>b.classList.toggle('chosen',i===p));
 $('title').textContent=['공연 티켓 예매 현황','컨테이너 목록','관리자 알림'][p];
 if(p===2)lastRead=seen;
 paint();
}
function warning(msg){$('warning').textContent=msg;$('warning').hidden=!msg}
function unit(n,role,on){
 const details=[['Docker',n.state],['응답',n.health+(n.ms==null?'':' · '+n.ms+' ms')],['CPU',n.cpu],['메모리',n.mem]];
 return '<div class="unit '+(on?'on':'')+'"><div class="row"><h3>'+roles[role]+'</h3><strong>'+(on?'예매 담당':'')+'</strong></div><small>'+n.name+'</small>'+
 details.map(([key,val])=>'<div class="row"><span>'+key+'</span><span>'+esc(val)+'</span></div>').join('')+
 '<button onclick="openLog(\''+role+'\')">로그 보기 ↗</button></div>';
}
function eventsHtml(arr){
 return arr.map(e=>'<button class="event '+e.kind+'" onclick="pick(\''+e.zone+'\')"><time>'+e.time+'</time><b>'+e.zone+'</b><span>'+esc(e.text)+'</span></button>').join('');
}
function plot(){
 let a=data.samples.slice(-60),max=Math.max(4,...a.map(s=>s[1]));max=Math.ceil(max/4)*4;
 let out='<defs><linearGradient id="water" x2="0" y2="1"><stop stop-color="#9cb9ff" stop-opacity=".6"/><stop offset="100%" stop-color="#eef5ff" stop-opacity=".2"/></linearGradient></defs>';
 for(let i=0;i<=4;i++){
  let y=12+28*i;
  out+='<path d="M30 '+y+'H606" stroke="#dae4f0" stroke-dasharray="3 4"/><text x="20" text-anchor="end" y="'+(y+5)+'" fill="#6d809e" font-size="13">'+max*(4-i)/4+'</text>';
 }
 if(a.length){
  const pts=j=>a.map((s,i)=>(605-(a.length-1-i)*9.7)+','+(124-s[j]*112/max)).join(' ');
  out+='<polygon fill="url(#water)" points="'+(605-(a.length-1)*9.7)+',124 '+pts(1)+' 605,124"/>';
  [1,2].forEach(j=>out+='<polyline fill="none" stroke="'+(j===1?'#365bd5':'#df4058')+'" stroke-linejoin="round" stroke-width="2.6" points="'+pts(j)+'"/>');
 }
 $('plot').innerHTML=out;
}
function inventory(){
 let rows='',filter=$('filter').value;
 for(const [k,z] of Object.entries(data.zones))for(const r of ['main','spare']){
  const n=z[r],on=z.route===r;
  const issue=n.state==='missing'||(n.health!=='200'&&(r==='main'||on||z.phase==='down'));
  if(filter==='active'&&!on||filter==='issue'&&!issue||filter==='spare'&&r!=='spare')continue;
  rows+='<tr><td><button onclick="pick(\''+k+'\')">'+k+'구역</button></td><td>'+n.name+'</td><td>'+roles[r]+(on?' · 예매 중':'')+'</td><td>'+n.state+'</td><td class="'+(issue?'alarmText':'')+'">'+n.health+'</td><td>'+(n.ms??'—')+'</td><td>'+esc(n.cpu)+'</td><td>'+esc(n.mem)+'</td><td>'+(n.state==='running'?n.port:'—')+'</td></tr>';
 }
 $('list').innerHTML='<table><thead><tr>'+['구역','이름','역할','Docker','응답','걸린 시간(ms)','CPU','메모리','포트'].map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+rows+'</tbody></table>'+(rows?'':'<p>해당하는 서버가 없습니다.</p>');
}
function paint(){
 if(!data?.ready)return;
 if(page===2)lastRead=seen;
 let cnt=data.events.filter(e=>e.id>lastRead&&e.kind==='alarm').length;
 $('bell').textContent=cnt||'';
 if(page===1)return inventory();
 if(page===2){$('history').innerHTML=eventsHtml(data.events);$('hook').textContent='외부 알림 · '+data.hook;return}
 const all=Object.values(data.zones);
 let live=all.filter(z=>z.route&&z[z.route].health==='200').length;
 $('live').textContent=live+' / 20';
 let backups=all.filter(z=>z.route==='spare').length;
 $('mapSub').textContent=backups?'백업 서버 사용 · '+backups+'곳':live===20?'모든 구역 정상':'서버 확인 중';
 let running=all.flatMap(z=>[z.main,z.spare]).filter(n=>n.state==='running').length;
 $('counts').textContent='컨테이너 40개 중 '+running+'개 실행 중';
 for(const [k,z] of Object.entries(data.zones)){
  let g=$('s'+k),shape=g.querySelector('path');
  shape.setAttribute('fill',!z.route||z.miss?'#ff8396':z.route==='spare'?'#ffcd70':'#57d6bd');
  shape.setAttribute('stroke',selected===k?'white':'none');shape.setAttribute('stroke-width','4');
  g.setAttribute('aria-label',k+'구역 '+(z.miss&&z.route?'응답 확인 중':phases[z.phase]));
  g.setAttribute('aria-pressed',selected===k);
 }
 let z=data.zones[selected];
 $('zone').textContent=selected+'구역';
 $('status').textContent=z.busy&&z.phase!=='switching'?'작업 중':z.miss&&z.route?'다시 확인 중':phases[z.phase];
 $('status').className='tag '+(z.miss&&z.route?'switching':z.phase);
 let focus=document.activeElement,idx=[...$('units').querySelectorAll('button')].indexOf(focus);
 $('units').innerHTML=unit(z.main,'main',z.route==='main')+unit(z.spare,'spare',z.route==='spare');
 if(idx>=0)$('units').querySelectorAll('button')[idx].focus({preventScroll:true});
 $('score').textContent='성공 '+z.booked+'건 · 실패 '+z.lost+'건';
 $('testTitle').textContent=(roles[z.route]||'서버')+' 장애 실험';
 document.querySelectorAll('.actions button').forEach((b,i)=>b.disabled=z.busy||i<3&&!z.route);
 $('totals').textContent='누적 '+data.total.toLocaleString()+'건 · 실패 '+data.failed.toLocaleString()+'건';
 $('feed').innerHTML=eventsHtml(data.events.slice(0,15));plot();
}
function ring(){
 sound=!sound;
 if(sound){
   try{ctx??=new AudioContext();ctx.resume();beep()}catch{sound=false;warning('이 브라우저는 알림 소리를 지원하지 않습니다.')}
 }
 $('sound').textContent=sound?'소리 끄기':'소리 켜기';
 $('sound').classList.toggle('chosen',sound);
}
function beep(){
 if(!ctx||!sound)return;
 for(let i=0;i<2;i++){
   let o=ctx.createOscillator(),g=ctx.createGain(),t=ctx.currentTime+i*.2;
   o.frequency.value=800;o.connect(g);g.connect(ctx.destination);
   g.gain.setValueAtTime(.08,t);g.gain.exponentialRampToValueAtTime(.001,t+.14);o.start(t);o.stop(t+.15);
 }
}
function notify(e){
 $('toast').hidden=false;alarmZone=e.zone;
 $('alarmTitle').textContent=e.zone+(e.zone==='전체'?'':'구역')+' · '+e.time;
 $('alarmMsg').textContent=e.text;beep();
}
function goAlert(){hideAlert();if(data.zones[alarmZone])pick(alarmZone);else view(2)}
function hideAlert(){$('toast').hidden=true;lastRead=seen}
async function post(path){
 const r=await fetch('/'+path,{method:'POST',headers:{'X-Lab':TOKEN}});
 const d=await r.json();
 if(!r.ok&&!d.status)throw Error(d.message||'요청을 보내지 못했어요.');
 return d;
}
async function buy(){
 const k=selected;
 $('buy').disabled=true;
 try{
  const b=await post('book/'+k);
  if(selected===k)$('receipt').textContent=b.ok?'예매 번호 '+b.ticket+' · 발급 서버 '+b.server:'예매 실패 · '+b.status;
 }catch(e){$('receipt').textContent=e.message}finally{$('buy').disabled=false}
}
async function act(op){
 const k=selected;
 document.querySelectorAll('.actions button').forEach(b=>b.disabled=true);
 try{await post(op+'/'+k);if(selected===k)$('receipt').textContent='아래 관리자 알림에서 결과를 확인하세요.'}catch(e){$('receipt').textContent=e.message}
}
async function changeRate(){
 try{await post('rate/'+$('speed').value)}catch(e){warning(e.message)}
}
async function refreshLog(){
 const path=activeLog;
 try{
  const d=await (await fetch(path)).json();
  if(path===activeLog){$('lines').textContent=d.logs;$('lines').scrollTop=$('lines').scrollHeight}
 }catch{$('lines').textContent='서버 연결을 확인하세요.'}
}
function openLog(r){
 activeLog='/logs/'+selected+'/'+r;
 $('logTitle').textContent=data.zones[selected][r].name;
 $('lines').textContent='로그를 읽고 있어요.';$('logs').showModal();refreshLog();
 logTimer=setInterval(refreshLog,3000);
}
$('logs').onclose=()=>{clearInterval(logTimer);activeLog=''};
let ending=false;
async function finishLab(){
 try{
  await post('finish');
  ending=true;
  $('end').close();
  document.querySelector('header').hidden=true;
  $('toast').hidden=true;
  $('content').hidden=true;
  $('boot').hidden=false;
  $('boot').innerHTML='<h1>예매 실습을 마쳤습니다.</h1><p>실습용 컨테이너를 정리하고 있어요. 이 탭은 닫아도 됩니다.</p>';
 }catch(e){$('end').close();warning(e.message)}
}
async function poll(){
 if(ending)return;
 try{
   const d=await(await fetch('/state',{cache:'no-store',signal:AbortSignal.timeout(4500)})).json();
   if(ending)return;data=d;$('boot').hidden=d.ready;$('content').hidden=!d.ready;
   $('progress').value=d.count;$('prep').textContent=d.count+' / 40개 준비 중';
   $('pulse').textContent='● '+d.clock;
   warning(d.error||(d.stale?'점검이 늦어지고 있어요.':d.engine==='연결 끊김'?'Docker 연결을 확인하세요.':''));
   if(d.ready){
     if(document.activeElement!==$('speed'))$('speed').value=d.rate;
     let alarm=d.events.find(e=>e.id>seen&&e.kind==='alarm'&&(seen||d.zones[e.zone]?.phase!=='normal'));
     if(alarm)notify(alarm);
     seen=d.events[0]?.id||0;paint();
   }
 }catch(e){if(ending)return;$('pulse').textContent='연결 끊김';warning('대시보드가 멈췄어요. 터미널에서 서버가 실행 중인지 확인하세요.')}
 setTimeout(poll,1000);
}
seatMap();poll();
</script></html>'''

# 5. 이 PC의 브라우저에서만 대시보드와 실험 버튼을 사용한다.
class Dashboard(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send(self,data,status=200,mime="application/json"):
        if not isinstance(data,bytes):
            data=json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def allowed(self):
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}",f"localhost:{PORT}")

    def do_GET(self):
        if not self.allowed():
            return self.send({},403)
        if self.path=="/":
            return self.send(PAGE.replace("__TOKEN__",TOKEN).encode(),mime="text/html")
        if self.path=="/state":
            return self.send(snapshot())
        parts=self.path.strip("/").split("/")
        if ready and len(parts)==3 and parts[0]=="logs" and parts[1] in zones and parts[2] in ("main","spare"):
            n=zones[parts[1]][parts[2]]
            try:
                p=subprocess.run(["docker","logs","--tail","35",n["id"]],stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT,timeout=6,encoding="utf8",errors="replace")
                return self.send({"logs":p.stdout or "아직 로그가 없어요."})
            except Exception:
                return self.send({"logs":"기록을 가져올 수 없어요."},503)
        return self.send({},404)

    def do_POST(self):
        global rate
        if not self.allowed() or self.headers.get("X-Lab")!=TOKEN:
            return self.send({},403)
        if not ready or stop.is_set():
            return self.send({},503)
        if self.path=="/finish":
            self.send({"ok":True})
            stop.set()
            runloop(self.server.shutdown)
            return
        parts=self.path.strip("/").split("/")
        if len(parts)!=2:
            return self.send({},404)
        op,k=parts
        if op=="rate" and k in ("0","2","15"):
            rate=int(k)
            return self.send({"ok":True})
        if k not in zones:
            return self.send({},404)
        if op=="book":
            result=book(k)
            return self.send(result,200 if result["ok"] else 503)
        if op not in ("error","slow","stop","restore"):
            return self.send({},404)
        with lock:
            z=zones[k]
            if z["busy"] or (not z["route"] and op!="restore"):
                return self.send({"message":"진행 중인 작업이 끝나면 다시 시도하세요."},409)
            z["busy"]=True
            z["generation"]+=1
            actions.submit(operate,k,op)
        self.send({"ok":True},202)

if __name__=="__main__":
    cli=argparse.ArgumentParser(description="TicketOps · 공연 예매 실습")
    cli.add_argument("--image",default="day53-memo:1")
    cli.add_argument("--clean",action="store_true")
    args=cli.parse_args()
    IMAGE=args.image
    TOKEN=secrets.token_hex(18)
    try:
        server=ThreadingHTTPServer(("127.0.0.1",PORT),Dashboard)
    except OSError:
        sys.exit("18680 포트를 이미 쓰고 있어요. 먼저 실행한 실습 창을 확인하세요.")
    if args.clean:
        remove(owned())
        server.server_close()
        sys.exit(0)
    print(f"http://127.0.0.1:{PORT}/  (Ctrl+C로 종료)",flush=True)
    init=threading.Thread(target=setup)
    init.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
        print("실습 컨테이너를 정리하고 있어요. 잠시 기다리세요.",flush=True)
        init.join()
        actions.shutdown(wait=True)
        pool.shutdown(wait=True)
        try:
            remove([n["id"] for n in nodes.values()])
        except Exception as exc:
            print("정리 실패. Docker가 켜지면 --clean을 실행하세요.",exc)
