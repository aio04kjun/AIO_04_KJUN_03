# 6교시 · 새 로그를 보다가 Ctrl+C로 종료한다. -Save는 최근 20줄을 저장한다.
param([switch]$Save)

if ($Save) {
    $lines = docker logs --tail 20 memo1 2>&1
    if ($LASTEXITCODE -ne 0) { throw "memo1 로그 조회 실패" }
    $lines | Set-Content -Encoding utf8 -LiteralPath "$PSScriptRoot/memo1.log"
    Get-Content -LiteralPath "$PSScriptRoot/memo1.log" -Tail 5
} else {
    docker logs --tail 0 -f memo1
}
