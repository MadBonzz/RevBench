"""Trusted bootstrap inside the isolated mount namespace; read program only after confinement."""

import ctypes
import resource
import sys

sys.path.insert(0, "/analysis-packages")

import numpy as np
import pandas as pd

resource.setrlimit(resource.RLIMIT_CPU, (18, 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (8_388_608, 8_388_608))
resource.setrlimit(resource.RLIMIT_AS, (1_610_612_736, 1_610_612_736))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

# Default-deny system calls. Only local file analysis and Python memory management are needed.
# No sockets, process creation, exec, namespace changes, tracing or filesystem mounts.
lib = ctypes.CDLL("libseccomp.so.2")
lib.seccomp_init.argtypes = [ctypes.c_uint32]
lib.seccomp_init.restype = ctypes.c_void_p
lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
lib.seccomp_rule_add.argtypes = [
    ctypes.c_void_p,
    ctypes.c_uint32,
    ctypes.c_int,
    ctypes.c_uint,
]
lib.seccomp_load.argtypes = [ctypes.c_void_p]
ctx = lib.seccomp_init(0x00050001)  # SCMP_ACT_ERRNO(EPERM)
if not ctx:
    raise RuntimeError("seccomp initialization failed")
calls = """read write readv writev close fstat newfstatat stat lstat statx lseek pread64 pwrite64
open openat access faccessat faccessat2 getdents64 readlink readlinkat getcwd chdir fchdir
mmap mremap mprotect munmap brk madvise futex futex_waitv set_tid_address getpid getppid
gettid getuid getgid geteuid getegid getrusage getrlimit sysinfo uname sched_getaffinity
sched_yield fcntl ioctl dup dup2 dup3 rt_sigaction rt_sigprocmask rt_sigreturn sigaltstack
clock_gettime gettimeofday time nanosleep clock_nanosleep getrandom poll ppoll select pselect6
mkdir mkdirat unlink unlinkat rename renameat renameat2 ftruncate truncate fsync fdatasync
flock umask statfs fstatfs utimensat exit exit_group"""
for name in calls.split():
    nr = lib.seccomp_syscall_resolve_name(name.encode())
    if nr >= 0 and lib.seccomp_rule_add(ctx, 0x7FFF0000, nr, 0) != 0:
        raise RuntimeError("seccomp rule installation failed")
if lib.seccomp_load(ctx) != 0:
    raise RuntimeError("seccomp enforcement unavailable")
print("WORKER_READY", flush=True)
exec(
    compile(sys.stdin.read(), "<workspace analysis>", "exec"),
    {"__name__": "__main__", "pd": pd, "np": np},
)
