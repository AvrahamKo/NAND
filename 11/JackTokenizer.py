"""
This file is part of nand2tetris, as taught in The Hebrew University, and
was written by Aviv Yaish. It is an extension to the specifications given
[here](https://www.nand2tetris.org) (Shimon Schocken and Noam Nisan, 2017),
as allowed by the Creative Common Attribution-NonCommercial-ShareAlike 3.0
Unported [License](https://creativecommons.org/licenses/by-nc-sa/3.0/).
"""

from __future__ import annotations

import re
from typing import TextIO

KEYWORDS = frozenset("""
    class constructor function method field static var int char boolean void
    true false null this let do if else while return
""".split())

TOKEN = re.compile(
    r"(?P<ignore>\s+|//[^\r\n]*|/\*[\s\S]*?\*/)"
    r'|(?P<STRING_CONST>"[^"\r\n]*")'
    r"|(?P<INT_CONST>[0-9]+)"
    r"|(?P<IDENTIFIER>[A-Za-z_][A-Za-z_0-9]*)"
    r"|(?P<SYMBOL>[{}()\[\].,;+\-*/&|<>=~^#])"
)


class JackTokenizer:
    """Splits Jack source into tokens while preserving comment text in strings."""

    def __init__(self, input_stream: TextIO) -> None:
        source = input_stream.read()
        self.tokens: list[tuple[str, str]] = []
        self.position = -1
        offset = 0
        while offset < len(source):
            match = TOKEN.match(source, offset)
            if match is None or (match.group() == "/" and source.startswith("/*", offset)):
                line = source.count("\n", 0, offset) + 1
                raise SyntaxError(f"Invalid Jack token at line {line}: {source[offset:offset + 16]!r}")
            kind, value = match.lastgroup, match.group()
            offset = match.end()
            if kind == "ignore":
                continue
            if kind == "IDENTIFIER" and value in KEYWORDS:
                kind = "KEYWORD"
            self.tokens.append((kind, value))

    def has_more_tokens(self) -> bool:
        return self.position + 1 < len(self.tokens)

    def advance(self) -> None:
        self.position += 1

    def current(self) -> tuple[str, str]:
        if self.position >= len(self.tokens):
            return "EOF", ""
        if self.position < 0:
            raise RuntimeError("Call advance() before reading tokens")
        return self.tokens[self.position]

    def token_type(self) -> str:
        return self.current()[0]

    def keyword(self) -> str:
        return self.current()[1].upper()

    def symbol(self) -> str:
        return self.current()[1]

    def identifier(self) -> str:
        return self.current()[1]

    def int_val(self) -> int:
        return int(self.current()[1])

    def string_val(self) -> str:
        return self.current()[1][1:-1]
