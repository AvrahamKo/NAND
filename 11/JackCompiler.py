"""
This file is part of nand2tetris, as taught in The Hebrew University, and
was written by Aviv Yaish. It is an extension to the specifications given
[here](https://www.nand2tetris.org) (Shimon Schocken and Noam Nisan, 2017),
as allowed by the Creative Common Attribution-NonCommercial-ShareAlike 3.0
Unported [License](https://creativecommons.org/licenses/by-nc-sa/3.0/).
"""
import io
import sys
from pathlib import Path
from typing import TextIO

from CompilationEngine import CompilationEngine
from JackTokenizer import JackTokenizer
from SymbolTable import SymbolTable
from VMWriter import VMWriter


def compile_file(input_file: TextIO, output_file: TextIO) -> None:
    """Compile one Jack class from an input stream into a VM stream."""
    engine = CompilationEngine(JackTokenizer(input_file), SymbolTable(), VMWriter(output_file))
    engine.compile_class()


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Usage: JackCompiler <file.jack or directory>")
    path = Path(sys.argv[1])
    candidates = sorted(path.iterdir()) if path.is_dir() else [path]
    sources = [file for file in candidates if file.is_file() and file.suffix.lower() == ".jack"]
    if not sources:
        sys.exit(f"No Jack files found at {path}")

    for source in sources:
        output = io.StringIO()
        try:
            with source.open(encoding="utf-8-sig") as input_file:
                compile_file(input_file, output)
            source.with_suffix(".vm").write_text(output.getvalue(), encoding="utf-8")
        except (OSError, UnicodeError, SyntaxError) as error:
            sys.exit(f"{source}: {error}")


if __name__ == "__main__":
    main()
