"""Cross-session detached process spawner for Janadrishti launcher."""

import os
import subprocess
import sys


def main() -> int:
    # Args: cwd, log_file, pid_file, env_kv_json (optional), cmd...
    if len(sys.argv) < 5:
        return 1
    cwd = sys.argv[1]
    log_path = sys.argv[2]
    pid_path = sys.argv[3]
    cmd = sys.argv[4:]

    env = os.environ.copy()
    with open(log_path, "wb") as log_f:
        proc = subprocess.Popen(
            cmd,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log_f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            close_fds=True,
        )
    with open(pid_path, "w", encoding="utf-8") as pf:
        pf.write(str(proc.pid))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
