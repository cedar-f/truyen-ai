"""Keep service credentials in Windows Credential Manager."""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

from ..store import StoryError


class Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME), ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)), ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR),
    ]


def read_windows_credential(target: str) -> bytes:
    if os.name != "nt":
        return b""
    api = ctypes.WinDLL("Advapi32", use_last_error=True)
    pointer = ctypes.POINTER(Credential)()
    api.CredReadW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                             ctypes.POINTER(ctypes.POINTER(Credential)))
    api.CredReadW.restype = wintypes.BOOL
    api.CredFree.argtypes = (ctypes.c_void_p,)
    if not api.CredReadW(target, 1, 0, ctypes.byref(pointer)):
        return b""
    try:
        entry = pointer.contents
        return ctypes.string_at(entry.CredentialBlob, entry.CredentialBlobSize)
    finally:
        api.CredFree(pointer)


def write_windows_credential(target: str, data: bytes) -> None:
    if os.name != "nt":
        raise StoryError("Cần Windows Credential Manager để lưu kết nối.")
    if len(data) > 2560:
        raise StoryError("Cấu hình vượt quá dung lượng của Windows Credential Manager.")
    api = ctypes.WinDLL("Advapi32", use_last_error=True)
    api.CredWriteW.argtypes = (ctypes.POINTER(Credential), wintypes.DWORD)
    api.CredWriteW.restype = wintypes.BOOL
    blob = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    entry = Credential(Type=1, TargetName=target, CredentialBlobSize=len(data), CredentialBlob=blob,
                       Persist=2, UserName="TruyenAIStudio")
    if not api.CredWriteW(ctypes.byref(entry), 0):
        raise StoryError("Không lưu được kết nối trong Windows Credential Manager.")
