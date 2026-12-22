import subprocess

subprocess.run(["docker", "pull", "python:3.13-slim"], check=True)
subprocess.run(["docker", "image", "inspect", "python:3.13-slim", "--format",
                "{{.Os}}/{{.Architecture}}"], check=True)
# 컨테이너 실행
subprocess.run([
    "docker", "run", "-d", "--name", "python_container", "python:3.13-slim", "sleep", "infinity"
], check=True)

# 컨테이너 실행후 파이썬 버전 출력 후 바로 삭제
subprocess.run(["docker", "run", "--rm", "--network", "none",
                "python:3.13-slim", "python", "--version"], check=True)