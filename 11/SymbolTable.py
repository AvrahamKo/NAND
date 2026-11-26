"""
This file is part of nand2tetris, as taught in The Hebrew University, and
was written by Aviv Yaish. It is an extension to the specifications given
[here](https://www.nand2tetris.org) (Shimon Schocken and Noam Nisan, 2017),
as allowed by the Creative Common Attribution-NonCommercial-ShareAlike 3.0
Unported [License](https://creativecommons.org/licenses/by-nc-sa/3.0/).
"""

from __future__ import annotations

from typing import NamedTuple


class Symbol(NamedTuple):
    data_type: str
    kind: str
    index: int


class SymbolTable:
    """Stores class-scope and subroutine-scope variable declarations."""

    def __init__(self) -> None:
        self.class_scope: dict[str, Symbol] = {}
        self.subroutine_scope: dict[str, Symbol] = {}
        self.counts = dict.fromkeys(("STATIC", "FIELD", "ARG", "VAR"), 0)

    def start_subroutine(self) -> None:
        self.subroutine_scope.clear()
        self.counts["ARG"] = 0
        self.counts["VAR"] = 0

    def define(self, name: str, type: str, kind: str) -> None:
        scope = self.class_scope if kind in {"STATIC", "FIELD"} else self.subroutine_scope
        if name in scope:
            raise SyntaxError(f"Duplicate variable {name!r}")
        scope[name] = Symbol(type, kind, self.counts[kind])
        self.counts[kind] += 1

    def var_count(self, kind: str) -> int:
        return self.counts[kind]

    def _lookup(self, name: str) -> Symbol | None:
        return self.subroutine_scope.get(name) or self.class_scope.get(name)

    def kind_of(self, name: str) -> str | None:
        symbol = self._lookup(name)
        return symbol.kind if symbol is not None else None

    def type_of(self, name: str) -> str | None:
        symbol = self._lookup(name)
        return symbol.data_type if symbol is not None else None

    def index_of(self, name: str) -> int | None:
        symbol = self._lookup(name)
        return symbol.index if symbol is not None else None
