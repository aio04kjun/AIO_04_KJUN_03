"""09 · 같은 요청을 세 번씩 보내고, 이번 실험에만 붙는 표시를 남긴다."""
import sys
from datetime import datetime
from common import PORTS, CURRENT, OUT, get, current, read, save

choice = sys.argv[1] if len(sys.argv) > 1 else "memo2"
if choice == "fix":
    folder = current()
    target = read(folder / "before.json")["target"]
    stage = "after"
    if not (folder / "alert.json").exists():
        raise SystemExit("11교시 터미널에 ALERT가 뜬 뒤 복구하세요.")
    if (folder / "after.json").exists():
        raise SystemExit("이미 복구한 실험입니다. 10_evidence.py 를 실행하세요.")
elif choice in PORTS:
    folder = OUT / datetime.now().strftime("%H%M%S%f_%Y%m%d")
    folder.mkdir(parents=True)
    target, stage = choice, "before"
else:
    raise SystemExit("인수는 memo1, memo2, memo3, fix 중 하나입니다.")

tag = f"{folder.name}-{stage}"
paths = {name: "/" for name in PORTS}
if stage == "before":
    paths[target] = "/lost"  # 사용자가 받은 잘못된 링크

print("실험 표시", tag)
for name, path in paths.items():
    health = get(name, "/health")
    codes = [get(name, f"{path}?lab={tag}") for _ in range(3)]
    print(name, "health", health, "링크", path, codes)
    if health != 200 or 0 in codes:
        raise SystemExit("연결 또는 상태 점검 실패 · 오전 4·7교시 실행 후 다시 시도하세요.")

save(folder / f"{stage}.json", {"target": target, "tag": tag, "paths": paths})
CURRENT.write_text(folder.name, encoding="utf-8")
print("저장 위치", folder)