"""Store Gmail credentials with Windows current-user DPAPI protection."""
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

CONFIG = Path(__file__).resolve().with_name(".gmail.dpapi")
ENV = CONFIG.with_name(".env")


def read_settings():
    if not ENV.is_file():
        return {}
    values = {}
    for line in ENV.read_text(encoding="utf-8-sig").splitlines():
        key, _, value = line.partition("=")
        values[key.strip()] = value.strip().strip("\"'")
    return values


def read_setup():
    values = read_settings()
    password = values.get("GMAIL_APP_PASSWORD", "").replace(" ", "")
    if password:
        return values.get("GMAIL_ADDRESS", ""), password
    return None


def clear_setup_password():
    lines = ENV.read_text(encoding="utf-8-sig").splitlines()
    for index, line in enumerate(lines):
        if line.partition("=")[0].strip() == "GMAIL_APP_PASSWORD":
            lines[index] = "GMAIL_APP_PASSWORD="
    ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.c_void_p)]


def transform(data, *, encrypt):
    crypt = ctypes.windll.crypt32
    operation = crypt.CryptProtectData if encrypt else crypt.CryptUnprotectData
    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.addressof(buffer))
    result = Blob()
    # CRYPTPROTECT_UI_FORBIDDEN, scoped to the current Windows user.
    if not operation(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(result.data))


def save(sender, password):
    data = transform(json.dumps([sender, password]).encode(), encrypt=True)
    with NamedTemporaryFile(dir=CONFIG.parent, prefix=CONFIG.name, delete=False) as file:
        temp = Path(file.name)
        file.write(data)
    try:
        temp.replace(CONFIG)
    finally:
        temp.unlink(missing_ok=True)


def load():
    return json.loads(transform(CONFIG.read_bytes(), encrypt=False))
