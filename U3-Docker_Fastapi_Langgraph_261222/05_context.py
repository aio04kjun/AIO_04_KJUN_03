from pathlib import Path

root = Path(__file__).resolve().parent
rules = (root / ".dockerignore").read_text(encoding="utf-8").splitlines()
assert rules[0] == "**"
allowed = sorted(line[1:] for line in rules if line.startswith("!"))
assert allowed == [".dockerignore", "Dockerfile", "api.py", "requirements.txt", "review_graph.py"]
assert all((root / name).is_file() for name in allowed)
print("빌드 입력", ", ".join(allowed))
for line in (root / "requirements.txt").read_text(encoding="utf-8").splitlines():
    print("의존성", line)