"""Shared CLI flags. Commands read this after the Typer callback."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class State:
    json: bool = False
    verbose: bool = False
    quiet: bool = False


state = State()
