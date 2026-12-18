"""Small Valve KeyValues (VDF) reader/writer for Steam config files."""
from __future__ import annotations
import re
from typing import Any

_TOKEN_RE = re.compile(r'''\s*(?:(//[^\n]*|/\*.*?\*/)|("(?:\\.|[^"\\])*")|([{}])|([^\s{}"]+))''', re.S)


def _decode_quoted(token: str) -> str:
    body = token[1:-1]
    # Valve escapes backslash and quote; preserve other backslash sequences.
    return re.sub(r'\\([\\"])', r'\1', body)


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    pos = 0
    while pos < len(text):
        m = _TOKEN_RE.match(text, pos)
        if not m:
            if text[pos:].strip() == "":
                break
            raise ValueError(f"Invalid VDF syntax near: {text[pos:pos+50]!r}")
        pos = m.end()
        comment, quoted, brace, bare = m.groups()
        if comment:
            continue
        if quoted is not None:
            tokens.append(_decode_quoted(quoted))
        elif brace:
            tokens.append(brace)
        elif bare:
            tokens.append(bare)
    return tokens


def loads(text: str) -> dict[str, Any]:
    tokens = _tokenize(text)
    i = 0

    def parse_object(expect_close: bool = False) -> dict[str, Any]:
        nonlocal i
        result: dict[str, Any] = {}
        while i < len(tokens):
            if tokens[i] == "}":
                if not expect_close:
                    raise ValueError("Unexpected closing brace in VDF")
                i += 1
                return result
            key = tokens[i]
            i += 1
            if i >= len(tokens):
                raise ValueError(f"Missing value for VDF key {key!r}")
            if tokens[i] == "{":
                i += 1
                value: Any = parse_object(True)
            else:
                value = tokens[i]
                if value in ("{", "}"):
                    raise ValueError(f"Invalid value for VDF key {key!r}")
                i += 1
            # Steam VDF keys are effectively case-insensitive in common config use,
            # but preserve original spelling and last value if a duplicate occurs.
            result[key] = value
        if expect_close:
            raise ValueError("Unclosed VDF object")
        return result

    parsed = parse_object(False)
    if i != len(tokens):
        raise ValueError("Unexpected trailing VDF tokens")
    return parsed


def _quote(value: Any) -> str:
    s = str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{s}"'


def dumps(data: dict[str, Any], indent: int = 0) -> str:
    lines: list[str] = []
    pad = "\t" * indent
    for key, value in data.items():
        if isinstance(value, dict):
            lines.append(f"{pad}{_quote(key)}")
            lines.append(f"{pad}{{")
            nested = dumps(value, indent + 1)
            if nested:
                lines.extend(nested.splitlines())
            lines.append(f"{pad}}}")
        else:
            lines.append(f"{pad}{_quote(key)}\t\t{_quote(value)}")
    return "\n".join(lines)


def get_path(data: dict[str, Any], *keys: str, default=None):
    current: Any = data
    for key in keys:
        if not isinstance(current, dict):
            return default
        found = None
        for actual, value in current.items():
            if actual.lower() == key.lower():
                found = value
                break
        current = found
        if current is None:
            return default
    return current


def ensure_path(data: dict[str, Any], *keys: str) -> dict[str, Any]:
    current = data
    for key in keys:
        found_key = next((k for k in current if k.lower() == key.lower()), None)
        if found_key is None:
            current[key] = {}
            found_key = key
        if not isinstance(current[found_key], dict):
            current[found_key] = {}
        current = current[found_key]
    return current
