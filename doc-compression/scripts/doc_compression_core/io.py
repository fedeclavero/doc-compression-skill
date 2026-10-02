"""Strict text decoding and collision-safe local artifacts."""
from __future__ import annotations
import json
import os
import tempfile
from pathlib import Path

class ReadError(ValueError):
    pass

def decode(data: bytes, encoding: str | None = None) -> tuple[str, str]:
    choices = [encoding] if encoding else ['utf-16'] if data.startswith((b'\xff\xfe', b'\xfe\xff')) else ['utf-8-sig']
    for codec in choices:
        try:
            text = data.decode(codec)
        except (UnicodeDecodeError, LookupError) as exc:
            if encoding:
                raise ReadError(f'Cannot decode as {encoding}: {exc}') from exc
            continue
        if '\x00' in text or any(ord(c) < 32 and c not in '\n\r\t\f' for c in text):
            raise ReadError('Binary/control characters found. Extract this document before compression.')
        return text, codec
    raise ReadError('Unknown text encoding. Specify --encoding cp1252 or another verified encoding; no silent fallback.')

def read_text(path: str, encoding: str | None = None) -> tuple[str, str]:
    import sys
    try:
        data = sys.stdin.buffer.read() if path == '-' else Path(path).read_bytes()
    except OSError as exc:
        raise ReadError(f'Cannot read {path}: {exc}') from exc
    return decode(data, encoding)

def load_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ReadError(f'Cannot read JSON {path}: {exc}') from exc
    if not isinstance(value, dict):
        raise ReadError(f'Expected an object in {path}.')
    return value

def write_new(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='') as handle:
        handle.write(text)

def atomic_json(path: Path, value: dict) -> None:
    """Only for state owned by this run, never a user source/output path."""
    fd, name = tempfile.mkstemp(prefix='.state-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)

def json_text(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'
