from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Diagnostic:
    level: str
    message: str


def error(message: str) -> Diagnostic:
    return Diagnostic("error", message)


def warning(message: str) -> Diagnostic:
    return Diagnostic("warning", message)