import subprocess
from pathlib import Path

IMAGE = "day50-review:1.0"
root = Path(__file__).resolve().parent
subprocess.run(["docker", "build", "-t", IMAGE, "."], cwd=root, check=True)
subprocess.run(["docker", "image", "inspect", IMAGE, "--format",
                "{{index .RepoTags 0}} | {{.Os}}/{{.Architecture}} | {{.Config.WorkingDir}} | {{.Config.User}}"],
               check=True)