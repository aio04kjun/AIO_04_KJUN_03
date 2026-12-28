# 7교시 · 4교시 이미지 하나로 memo2와 memo3를 추가한다.
foreach ($number in 2, 3) {
    $name = "memo$number"
    $port = 18500 + $number
    $existing = docker ps -a --filter "name=^/$name$" --format '{{.Image}}'
    if ($LASTEXITCODE -ne 0) { throw "Docker Desktop을 확인하세요." }

    if (-not $existing) {
        docker run -d --name $name --hostname $name -p "127.0.0.1:${port}:8000" day53-memo:1
    } elseif ($existing -eq "day53-memo:1") {
        docker start $name
    } else {
        throw "$name 이름을 다른 이미지에서 사용하고 있습니다."
    }
    if ($LASTEXITCODE -ne 0) { throw "$name 시작 실패" }
}
docker ps --format "{{.Names}} {{.Ports}}"
