# 4교시 · 이미지 준비와 첫 번째 웹 실행
Set-Location -LiteralPath $PSScriptRoot
$image = docker image ls -q day53-memo:1
if ($LASTEXITCODE -ne 0) { throw "Docker Desktop을 확인하세요." }

if (-not $image) {
    docker build -t day53-memo:1 .
    if ($LASTEXITCODE -ne 0) { throw "이미지 빌드 실패" }
}

# 같은 이름이 있으면 새로 만들지 않는다.
$existing = docker ps -a --filter 'name=^/memo1$' --format '{{.Image}}'
if ($LASTEXITCODE -ne 0) { throw "컨테이너 조회 실패" }
if (-not $existing) {
    docker run -d --name memo1 --hostname memo1 -p 127.0.0.1:18501:8000 day53-memo:1
} elseif ($existing -eq "day53-memo:1") {
    docker start memo1
} else {
    throw "memo1 이름을 다른 이미지에서 사용하고 있습니다."
}
if ($LASTEXITCODE -ne 0) { throw "memo1 시작 실패" }
docker port memo1
Write-Output "http://127.0.0.1:18501/"
