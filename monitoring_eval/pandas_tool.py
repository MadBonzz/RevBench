"""Run agent analysis in a disposable Linux mount namespace with a private work directory."""

import os
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

WORKER = Path(__file__).with_name("worker.py")


def run_python(code, workspace, work):
    if len(code.encode()) > 120_000:
        return {"error": "Analysis program exceeds 120 KB."}
    base = Path(sys.base_prefix).resolve()
    executable = Path(sys.executable).resolve()
    cmd = [
        "bwrap",
        "--die-with-parent",
        "--new-session",
        "--unshare-user",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--cap-drop",
        "ALL",
        "--clearenv",
    ]
    for dest in ("/lib", "/lib64"):
        if os.path.islink(dest):
            cmd += ["--symlink", os.readlink(dest), dest]
        elif os.path.exists(dest):
            cmd += ["--ro-bind", dest, dest]
    runtime_dirs = {
        Path("/usr/lib"),
        Path("/usr/lib64"),
        Path("/usr/share/zoneinfo"),
        base / "lib",
    }
    for directory in sorted(runtime_dirs):
        if directory.is_dir():
            cmd += ["--ro-bind", str(directory), str(directory)]
    cmd += ["--ro-bind", str(executable), str(executable)]
    packages = Path(sysconfig.get_path("purelib")).resolve()
    if not packages.is_relative_to(base):
        cmd += ["--ro-bind", str(packages), "/analysis-packages"]
    cmd += [
        "--dev",
        "/dev",
        "--size",
        "33554432",
        "--tmpfs",
        "/tmp",
        "--ro-bind",
        str(WORKER),
        "/worker.py",
        "--ro-bind",
        str(workspace),
        "/workspace",
        "--bind",
        str(work),
        "/work",
        "--chdir",
        "/workspace",
        "--setenv",
        "OPENBLAS_NUM_THREADS",
        "1",
        "--setenv",
        "OMP_NUM_THREADS",
        "1",
        "--setenv",
        "HOME",
        "/tmp",
        "--setenv",
        "TZ",
        "UTC",
        str(executable),
        "-I",
        "-B",
        "/worker.py",
    ]
    if not shutil.which("bwrap"):
        raise RuntimeError(
            "The pandas runtime requires Linux, bubblewrap and libseccomp."
        )
    with tempfile.TemporaryFile() as output:
        try:
            proc = subprocess.run(
                cmd,
                input=code.encode(),
                stdout=output,
                stderr=subprocess.STDOUT,
                timeout=25,
            )
        except subprocess.TimeoutExpired:
            return {"error": "Analysis timed out after 25 seconds."}
        output.seek(0)
        raw = output.read(24_001)
    message = raw[:24_000].decode(errors="replace")
    if proc.returncode and "WORKER_READY\n" not in message:
        raise RuntimeError(
            "Could not start the isolated pandas runtime: " + message[:500]
        )
    return {
        "status": proc.returncode,
        "output": message.removeprefix("WORKER_READY\n"),
        "truncated": len(raw) > 24_000,
    }
