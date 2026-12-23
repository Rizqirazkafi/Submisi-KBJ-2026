"""Command metadata used by ``presaka commands`` and the CLI help text."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CommandSpec:
    name: str
    group: str
    short: str
    long: str
    example: str


SPECS: list[CommandSpec] = []


def add(name: str, group: str, short: str, long: str, example: str) -> CommandSpec:
    spec = CommandSpec(name, group, short, long, example)
    SPECS.append(spec)
    return spec


def help_text(spec: CommandSpec) -> str:
    return f"{spec.long}\n\nContoh:\n  {spec.example}"
