"""Dedicated worker only. No application secrets or files enter child containers."""

import json
import secrets
import subprocess
import tempfile

from .exam import tasks


def run_cases(task, source):
    passed = 0
    for x, expected in tasks[task][1]:
        name = "relay-" + secrets.token_hex(12)
        cmd = [
            "docker",
            "run",
            "--name",
            name,
            "--rm",
            "-i",
            "--network=none",
            "--read-only",
            "--user=65534:65534",
            "--pids-limit=12",
            "--memory=96m",
            "--cpus=0.5",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--log-driver=none",
            "python:3.12-alpine",
            "python",
            "-I",
            "-B",
            "-c",
            "import json,sys; exec(sys.stdin.read()); print(json.dumps(solve("
            + repr(x)
            + ")))",
        ]
        with tempfile.TemporaryFile() as out:
            try:
                proc = subprocess.Popen(
                    cmd, stdin=subprocess.PIPE, stdout=out, stderr=subprocess.DEVNULL
                )
                try:
                    proc.communicate(source.encode(), timeout=6)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    continue
                if proc.returncode in (125, 126, 127):
                    raise RuntimeError("Runner unavailable")
                if proc.returncode:
                    continue
                out.seek(0)
                value = json.loads(out.read(4097))
                passed += int(value == expected and type(value) is not bool)
            except (ValueError, RecursionError):
                pass
            finally:
                subprocess.run(
                    ["docker", "rm", "-f", name], capture_output=True, timeout=10
                )
    return passed
