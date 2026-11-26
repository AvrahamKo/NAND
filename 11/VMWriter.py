"""
This file is part of nand2tetris, as taught in The Hebrew University, and
was written by Aviv Yaish. It is an extension to the specifications given
[here](https://www.nand2tetris.org) (Shimon Schocken and Noam Nisan, 2017),
as allowed by the Creative Common Attribution-NonCommercial-ShareAlike 3.0
Unported [License](https://creativecommons.org/licenses/by-nc-sa/3.0/).
"""
from typing import TextIO


class VMWriter:
    """Writes VM commands, one per line."""

    SEGMENTS = {"CONST": "constant", "ARG": "argument"}

    def __init__(self, output_stream: TextIO) -> None:
        self.output = output_stream

    def _write(self, command: str) -> None:
        self.output.write(command + "\n")

    def write_push(self, segment: str, index: int) -> None:
        self._write(f"push {self.SEGMENTS.get(segment, segment.lower())} {index}")

    def write_pop(self, segment: str, index: int) -> None:
        self._write(f"pop {self.SEGMENTS.get(segment, segment.lower())} {index}")

    def write_arithmetic(self, command: str) -> None:
        self._write(command.lower())

    def write_label(self, label: str) -> None:
        self._write(f"label {label}")

    def write_goto(self, label: str) -> None:
        self._write(f"goto {label}")

    def write_if(self, label: str) -> None:
        self._write(f"if-goto {label}")

    def write_call(self, name: str, n_args: int) -> None:
        self._write(f"call {name} {n_args}")

    def write_function(self, name: str, n_locals: int) -> None:
        self._write(f"function {name} {n_locals}")

    def write_return(self) -> None:
        self._write("return")
