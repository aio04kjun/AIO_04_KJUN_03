import subprocess
import sys

def docker(*args):
    return subprocess.check_output(["docker", *args],  text=True, encoding="utf-8").strip()

if __name__=="__main__":
    print("Python", sys.version.split()[0])
    print("context", docker("context", "show"))
    print("client / server", docker("version", "--format",
                                    "{{.Client.Version}} / {{.Server.Version}}"))
    print("engine", docker("info", "--format", "{{.OSType}} / {{.Architecture}}"))