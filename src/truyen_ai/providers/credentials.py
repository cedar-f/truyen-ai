"""Read the operator's existing Vast credential without copying it into project data."""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

from ..store import StoryError

VAST_TARGET = "TruyenAIStudio.Vast"


class Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD), ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR), ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME), ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)), ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR),
    ]


def vast_key() -> str:
    if key := os.environ.get("VAST_API_KEY", "").strip():
        return key
    if os.name == "nt":
        api = ctypes.WinDLL("Advapi32", use_last_error=True)
        pointer = ctypes.POINTER(Credential)()
        api.CredReadW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                 ctypes.POINTER(ctypes.POINTER(Credential)))
        api.CredReadW.restype = wintypes.BOOL
        api.CredFree.argtypes = (ctypes.c_void_p,)
        if api.CredReadW(VAST_TARGET, 1, 0, ctypes.byref(pointer)):
            try:
                entry = pointer.contents
                data = ctypes.string_at(entry.CredentialBlob, entry.CredentialBlobSize)
                encoding = "utf-16-le" if b"\x00" in data else "utf-8"
                return data.decode(encoding).strip("\x00 \r\n")
            finally:
                api.CredFree(pointer)
    raise StoryError(f"Chưa có khóa Vast.ai trong Windows Credential Manager ({VAST_TARGET}) hoặc VAST_API_KEY.")
