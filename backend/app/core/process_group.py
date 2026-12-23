"""Makes Windows end every child process when this one ends, even if it is killed."""

import ctypes
import os
import sys
from ctypes import wintypes

KILL_ON_CLOSE = 0x2000
EXTENDED_LIMITS = 9


class _Basic(ctypes.Structure):
    _fields_ = [("ProcessTime", ctypes.c_int64), ("JobTime", ctypes.c_int64), ("LimitFlags", wintypes.DWORD),
                ("MinWorkingSet", ctypes.c_size_t), ("MaxWorkingSet", ctypes.c_size_t),
                ("ActiveProcesses", wintypes.DWORD), ("Affinity", ctypes.c_size_t),
                ("Priority", wintypes.DWORD), ("Scheduling", wintypes.DWORD)]


class _Extended(ctypes.Structure):
    _fields_ = [("Basic", _Basic), ("Io", ctypes.c_uint64 * 6), ("ProcessMemory", ctypes.c_size_t),
                ("JobMemory", ctypes.c_size_t), ("PeakProcess", ctypes.c_size_t), ("PeakJob", ctypes.c_size_t)]


_job = None  # Windows closes this handle when the process ends, which ends the children


def end_children_with_this_process() -> None:
    global _job
    if sys.platform != "win32" or _job:
        return
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    limits = _Extended()
    limits.Basic.LimitFlags = KILL_ON_CLOSE
    job = kernel.CreateJobObjectW(None, None)
    kernel.SetInformationJobObject(job, EXTENDED_LIMITS, ctypes.byref(limits), ctypes.sizeof(limits))
    process = kernel.OpenProcess(0x0101, False, os.getpid())  # PROCESS_SET_QUOTA | PROCESS_TERMINATE
    if not kernel.AssignProcessToJobObject(job, process):
        raise ctypes.WinError(ctypes.get_last_error())
    kernel.CloseHandle(process)
    _job = job
