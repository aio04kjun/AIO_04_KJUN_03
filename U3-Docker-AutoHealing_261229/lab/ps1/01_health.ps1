# 1교시. API를 그대로 두고 PostgreSQL만 잠시 멈춘다.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$url = 'http://127.0.0.1:18701'
$api = docker compose ps -q api
if (-not $api) { throw '먼저 docker compose up -d --wait 를 실행하세요.' }

function Wait-ApiHealth([string]$goal) {
    for ($i = 0; $i -lt 45; $i++) {
        $status = docker inspect -f '{{.State.Health.Status}}' $api
        if ($LASTEXITCODE -ne 0) { throw 'Docker 연결을 확인하세요.' }
        if ($status -eq $goal) { return }
        Start-Sleep -Seconds 1
    }
    throw "기다린 상태에 도달하지 못했습니다. 목표 $goal, 현재 $status"
}

Wait-ApiHealth healthy
$before = Invoke-RestMethod "$url/health" -TimeoutSec 5
$restarts = docker inspect -f '{{.RestartCount}}' $api
Write-Host "시작 전    healthy  실행 번호 $($before.boot)  재시작 $restarts"
try {
    docker compose stop db
    if ($LASTEXITCODE -ne 0) { throw 'DB 중지 실패' }
    Wait-ApiHealth unhealthy
    $live = Invoke-RestMethod "$url/live" -TimeoutSec 5
    $code = 200
    try { Invoke-RestMethod "$url/health" -TimeoutSec 5 | Out-Null }
    catch { $code = [int]$_.Exception.Response.StatusCode }
    $state = docker inspect -f '{{.State.Status}} {{.State.Health.Status}}' $api
    Write-Host "DB 중단    $state  /live 200  /health $code  실행 번호 $($live.boot)"
    if ($code -ne 503 -or $live.boot -ne $before.boot -or $state -ne 'running unhealthy') {
        throw '예상한 결과와 다릅니다. API 로그를 확인하세요.'
    }
    Write-Host '지금 브라우저를 보세요. 12초 뒤에 이 스크립트가 DB를 다시 켭니다.'
    Start-Sleep -Seconds 12
}
finally {
    docker compose start db
    if ($LASTEXITCODE -ne 0) { throw 'DB를 다시 켜지 못했습니다. docker compose start db 를 실행하세요.' }
}

Wait-ApiHealth healthy
$after = Invoke-RestMethod "$url/health" -TimeoutSec 5
$now = docker inspect -f '{{.RestartCount}}' $api
Write-Host "DB 복구    healthy  실행 번호 $($after.boot)  재시작 $now"
if ($after.boot -ne $before.boot -or $restarts -ne $now -or $before.count -ne $after.count) {
    throw '앱 실행 번호, 재시작 횟수 또는 수령 건수가 바뀌었습니다.'
}
Write-Host "PASS 01   앱 재시작 없이 DB가 다시 연결됐습니다. 수령 $($after.count)건"
