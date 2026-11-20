"""Contención nativa del helper y Tesseract; sin dependencias ni privilegios."""
import ctypes
from ctypes import wintypes as w
import os


def contain_current_process(memory_mb=512):
    if os.name != 'nt': raise RuntimeError('Contención verificada solo en Windows.')
    size = ctypes.c_size_t
    class Basic(ctypes.Structure):
        _fields_ = [('PerProcessUserTimeLimit',ctypes.c_int64),('PerJobUserTimeLimit',ctypes.c_int64),
                    ('LimitFlags',w.DWORD),('MinimumWorkingSetSize',size),('MaximumWorkingSetSize',size),
                    ('ActiveProcessLimit',w.DWORD),('Affinity',size),('PriorityClass',w.DWORD),('SchedulingClass',w.DWORD)]
    class IO(ctypes.Structure):
        _fields_ = [(n,ctypes.c_uint64) for n in ('ReadOperationCount','WriteOperationCount','OtherOperationCount',
                                                'ReadTransferCount','WriteTransferCount','OtherTransferCount')]
    class Extended(ctypes.Structure):
        _fields_ = [('BasicLimitInformation',Basic),('IoInfo',IO),('ProcessMemoryLimit',size),
                    ('JobMemoryLimit',size),('PeakProcessMemoryUsed',size),('PeakJobMemoryUsed',size)]
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p,w.LPCWSTR]
    kernel.CreateJobObjectW.restype = w.HANDLE
    kernel.SetInformationJobObject.argtypes = [w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD]
    kernel.SetInformationJobObject.restype = w.BOOL
    kernel.GetCurrentProcess.restype = w.HANDLE
    kernel.AssignProcessToJobObject.argtypes = [w.HANDLE,w.HANDLE]
    kernel.AssignProcessToJobObject.restype = w.BOOL
    kernel.CloseHandle.argtypes = [w.HANDLE]
    handle = kernel.CreateJobObjectW(None,None)
    if not handle: raise ctypes.WinError(ctypes.get_last_error())
    info = Extended()
    # ACTIVE_PROCESS + PROCESS_MEMORY + JOB_MEMORY + KILL_ON_JOB_CLOSE.
    info.BasicLimitInformation.LimitFlags = 0x8 | 0x100 | 0x200 | 0x2000
    info.BasicLimitInformation.ActiveProcessLimit = 2
    info.ProcessMemoryLimit = info.JobMemoryLimit = memory_mb*1024*1024
    if not kernel.SetInformationJobObject(handle,9,ctypes.byref(info),ctypes.sizeof(info)):
        kernel.CloseHandle(handle); raise ctypes.WinError(ctypes.get_last_error())
    if not kernel.AssignProcessToJobObject(handle,kernel.GetCurrentProcess()):
        kernel.CloseHandle(handle); raise ctypes.WinError(ctypes.get_last_error())
    # Mantener handle abierto hasta finalizar proceso: cerrar aquí lo terminaría.
    return handle
