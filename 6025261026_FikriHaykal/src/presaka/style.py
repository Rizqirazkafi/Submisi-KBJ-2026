"""Terminal styling. ANSI is a no-op when stdout is not a TTY."""

from __future__ import annotations

import json
import sys

from presaka import state

_USE_COLOR = sys.stdout.isatty()


def _c(code: str, text: str) -> str:
    if not _USE_COLOR:
        return text
    return f"\033[{code}m{text}\033[0m"


def bold(text: str) -> str:
    return _c("1", text)


def dim(text: str) -> str:
    return _c("2", text)


def green(text: str) -> str:
    return _c("32", text)


def yellow(text: str) -> str:
    return _c("33", text)


def cyan(text: str) -> str:
    return _c("36", text)


def red(text: str) -> str:
    return _c("31", text)


def banner(title: str) -> None:
    print()
    print(bold(cyan(f"── {title} " + "─" * max(1, 50 - len(title)))))


def step(msg: str) -> None:
    print(f"  {dim('›')} {msg}")


def ok(msg: str) -> None:
    print(f"  {green('✓')} {msg}")


def warn(msg: str) -> None:
    print(f"  {yellow('!')} {msg}")


def fail(message: str, hint: str | None = None) -> None:
    print(f"  {red('✗')} {message}", file=sys.stderr)
    if hint:
        print(f"  {yellow('!')} {hint}", file=sys.stderr)


def kv(key: str, value: object, width: int = 22) -> None:
    label = f"{key}:".ljust(width)
    print(f"  {dim(label)} {value}")


def table(headers: list[str], rows: list[list[object]]) -> None:
    cells = [[str(cell) for cell in row] for row in rows]
    widths = [len(header) for header in headers]
    for row in cells:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))

    def line(cols: list[str]) -> str:
        return "  " + "  ".join(col.ljust(widths[index]) for index, col in enumerate(cols))

    print(dim(line(headers)))
    print(dim("  " + "  ".join("─" * width for width in widths)))
    for row in cells:
        print(line(row))


def done(path_hint: str | None = None) -> None:
    print()
    msg = "done" if not path_hint else f"done → {path_hint}"
    print(green(bold(f"  {msg}")))
    print()


def emit_json(payload: object) -> None:
    print(json.dumps(payload, default=str, ensure_ascii=False, indent=2))


def show(title: str, payload: dict) -> None:
    """Human key/value block, or JSON when ``--json`` is set."""
    if state.state.json:
        emit_json(payload)
        return
    if state.state.quiet:
        return
    banner(title)
    for key, value in payload.items():
        kv(str(key), value)
