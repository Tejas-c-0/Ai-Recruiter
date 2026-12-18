"""Dedicated worker only. No application secrets or files enter child containers."""

import json
import secrets
import subprocess
from threading import Thread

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
        output = bytearray()

        def capture(stream):
            # Drain the pipe so noisy submissions cannot grow a file on the host.
            with stream:
                while block := stream.read(4096):
                    output.extend(block[: 4097 - len(output)])

        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            reader = Thread(target=capture, args=(proc.stdout,), daemon=True)
            reader.start()
            try:
                proc.stdin.write(source.encode())
                proc.stdin.close()
                proc.wait(timeout=6)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                continue
            finally:
                reader.join(timeout=1)
            if proc.returncode in (125, 126, 127):
                raise RuntimeError("Runner unavailable")
            if proc.returncode or len(output) > 4096 or reader.is_alive():
                continue
            value = json.loads(output)
            passed += int(value == expected and type(value) is not bool)
        except (ValueError, RecursionError):
            pass
        finally:
            subprocess.run(
                ["docker", "rm", "-f", name],
                capture_output=True,
                timeout=10,
                check=False,
            )
    return passed
