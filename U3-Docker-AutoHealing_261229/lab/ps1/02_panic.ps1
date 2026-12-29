# 2교시. 실습용 API의 메인 프로세스가 종료 코드 42로 끝나게 한다.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$url = 'http://127.0.0.1:18701'
$api = docker compose ps -q api
if (-not $api) { throw '먼저 docker compose up -d --wait 를 실행하세요.' }

$info = (docker inspect $api | ConvertFrom-Json)[0]
if ($info.Config.Image -ne 'day54-merch:1' -or $info.State.Health.Status -ne 'healthy') {
    throw '실습용 API가 healthy인지 확인하세요.'
}
$policy = $info.HostConfig.RestartPolicy
if ($policy.Name -ne 'on-failure' -or $policy.MaximumRetryCount -ne 3) {
    throw 'compose.yaml의 restart 설정과 현재 컨테이너가 다릅니다.'
}

$before = Invoke-RestMethod "$url/health" -TimeoutSec 5
$old = [int]$info.RestartCount
Write-Host "시작 전   실행 번호 $($before.boot)  재시작 $old  수령 $($before.count)건"
Write-Host '앱이 충분히 실행되도록 11초 기다립니다. 브라우저의 실행 번호를 적으세요.'
Start-Sleep -Seconds 11

# app.py의 panic 함수가 받는 신호. 이 명령은 API 컨테이너 안에서만 실행된다.
docker exec $api python -c "import os, signal; os.kill(1, signal.SIGUSR1)"
# 메인 프로세스와 함께 exec도 끝날 수 있으므로 실제 복구 여부는 Docker에서 확인한다.
for ($i = 0; $i -lt 45; $i++) {
    $line = docker inspect -f '{{.RestartCount}} {{.State.Status}} {{.State.Health.Status}}' $api
    if ($LASTEXITCODE -ne 0) { throw '대상 컨테이너가 사라졌습니다.' }
    Write-Host $line
    if ($line -eq "$($old + 1) running healthy") { break }
    Start-Sleep -Seconds 1
}

if ($line -ne "$($old + 1) running healthy") { throw '자동 재시작 결과를 확인하지 못했습니다. docker compose logs api 를 확인하세요.' }
$after = Invoke-RestMethod "$url/health" -TimeoutSec 5
$proof = docker logs --tail 80 $api | Select-String 'PANIC|START'
$proof | ForEach-Object { Write-Host $_.Line }
if ($after.boot -eq $before.boot -or $after.count -ne $before.count -or
    -not ($proof -match "PANIC $($before.boot) exit=42") -or
    -not ($proof -match "START $($after.boot) pid 1")) {
    throw '시작 로그, 실행 번호 또는 수령 건수가 예상과 다릅니다.'
}
Write-Host "PASS 02   실행 번호 $($after.boot)  재시작 $($old + 1)  수령 $($after.count)건"
