# 5교시 · 기본은 내부 점검, -Shell을 붙이면 직접 셸에 들어간다.
param([switch]$Shell)

if ($Shell) {
    docker exec -it memo1 sh
} else {
    docker exec memo1 sh -c 'pwd; hostname; ls -l; cat /proc/1/comm'
    docker exec memo1 python -c "import sqlite3; print(sqlite3.connect('memo.db').execute('SELECT * FROM memos').fetchall())"
    docker exec memo1 python -c "from urllib.request import urlopen; print(urlopen('http://127.0.0.1:8000/health').read().decode())"
}
if ($LASTEXITCODE -ne 0) { throw "4교시의 memo1 실행 상태를 확인하세요." }
docker inspect --format '{{.State.Status}}' memo1
