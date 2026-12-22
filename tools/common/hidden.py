"""Run a program on a separate, invisible Windows desktop, so its windows never take the focus
from the user's screen (BizHawk activates its window at every launch, even started minimized).

usage: python hidden.py [--cwd DIR] [--timeout SECONDS] program [args...]
Waits for the program and returns its exit code (124 on timeout, after killing it).
The desktop ("RetroGameHacksHeadless") is created on first use and reused.
"""
import ctypes as C
import ctypes.wintypes as W
import subprocess
import sys

DESKTOP = 'RetroGameHacksHeadless'
GENERIC_ALL = 0x10000000

u32 = C.WinDLL('user32', use_last_error=True)
k32 = C.WinDLL('kernel32', use_last_error=True)
u32.CreateDesktopW.restype = W.HANDLE
u32.CreateDesktopW.argtypes = [W.LPCWSTR, W.LPCWSTR, C.c_void_p, W.DWORD, W.DWORD, C.c_void_p]


class STARTUPINFO(C.Structure):
    _fields_ = [('cb', W.DWORD), ('lpReserved', W.LPWSTR), ('lpDesktop', W.LPWSTR), ('lpTitle', W.LPWSTR),
                ('dwX', W.DWORD), ('dwY', W.DWORD), ('dwXSize', W.DWORD), ('dwYSize', W.DWORD),
                ('dwXCountChars', W.DWORD), ('dwYCountChars', W.DWORD), ('dwFillAttribute', W.DWORD),
                ('dwFlags', W.DWORD), ('wShowWindow', W.WORD), ('cbReserved2', W.WORD),
                ('lpReserved2', C.c_void_p), ('hStdInput', W.HANDLE), ('hStdOutput', W.HANDLE),
                ('hStdError', W.HANDLE)]


class PROCINFO(C.Structure):
    _fields_ = [('hProcess', W.HANDLE), ('hThread', W.HANDLE), ('dwProcessId', W.DWORD), ('dwThreadId', W.DWORD)]


def run(argv, cwd=None, timeout=None):
    if not u32.CreateDesktopW(DESKTOP, None, None, 0, GENERIC_ALL, None):
        raise OSError(C.get_last_error(), 'CreateDesktopW failed')
    si = STARTUPINFO()
    si.cb = C.sizeof(si)
    si.lpDesktop = DESKTOP
    pi = PROCINFO()
    cmd = C.create_unicode_buffer(subprocess.list2cmdline(argv))
    if not k32.CreateProcessW(None, cmd, None, None, False, 0, None, cwd, C.byref(si), C.byref(pi)):
        raise OSError(C.get_last_error(), 'CreateProcessW failed: ' + argv[0])
    ms = 0xFFFFFFFF if timeout is None else int(timeout * 1000)
    code = 124
    if k32.WaitForSingleObject(pi.hProcess, ms) != 0:
        k32.TerminateProcess(pi.hProcess, 124)
        k32.WaitForSingleObject(pi.hProcess, 5000)
    else:
        c = W.DWORD()
        k32.GetExitCodeProcess(pi.hProcess, C.byref(c))
        code = c.value
    k32.CloseHandle(pi.hThread)
    k32.CloseHandle(pi.hProcess)
    return code


def main():
    a = sys.argv[1:]
    cwd = timeout = None
    while a and a[0].startswith('--'):
        if a[0] == '--cwd':
            cwd = a[1]
        elif a[0] == '--timeout':
            timeout = float(a[1])
        a = a[2:]
    sys.exit(run(a, cwd, timeout))


if __name__ == '__main__':
    main()
