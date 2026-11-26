"""
This file is part of nand2tetris, as taught in The Hebrew University, and
was written by Aviv Yaish. It is an extension to the specifications given
[here](https://www.nand2tetris.org) (Shimon Schocken and Noam Nisan, 2017),
as allowed by the Creative Common Attribution-NonCommercial-ShareAlike 3.0
Unported [License](https://creativecommons.org/licenses/by-nc-sa/3.0/).
"""

from __future__ import annotations

from JackTokenizer import JackTokenizer
from SymbolTable import SymbolTable
from VMWriter import VMWriter


class CompilationEngine:
    """Parses a Jack class and writes stack-based VM code as it goes."""

    SUBROUTINE_KINDS = {"constructor", "function", "method"}
    SEGMENTS = {"STATIC": "STATIC", "FIELD": "THIS", "ARG": "ARG", "VAR": "LOCAL"}
    BINARY_OPS = {
        "+": "ADD", "-": "SUB", "&": "AND", "|": "OR", "<": "LT", ">": "GT", "=": "EQ",
    }
    MATH_CALLS = {"*": "Math.multiply", "/": "Math.divide"}
    UNARY_OPS = {"-": "NEG", "~": "NOT", "^": "SHIFTLEFT", "#": "SHIFTRIGHT"}

    def __init__(self, tokenizer: JackTokenizer, symbols: SymbolTable, writer: VMWriter) -> None:
        self.tokens = tokenizer
        self.symbols = symbols
        self.vm = writer
        self.class_name = ""
        self.label_count = 0

        # Record class-level signatures to distinguish forward method calls from functions.
        self.subroutines: dict[str, str] = {}
        depth = 0
        for index, (kind, value) in enumerate(tokenizer.tokens):
            if kind == "SYMBOL" and value == "{":
                depth += 1
            elif kind == "SYMBOL" and value == "}":
                depth -= 1
            elif depth == 1 and kind == "KEYWORD" and value in self.SUBROUTINE_KINDS:
                if index + 2 < len(tokenizer.tokens):
                    self.subroutines[tokenizer.tokens[index + 2][1]] = value
        self.tokens.advance()

    def _take(self, value: str | None = None, kind: str | None = None) -> str:
        actual_kind, actual_value = self.tokens.current()
        if actual_kind == "EOF" or (value is not None and value != actual_value) or (
                kind is not None and kind != actual_kind):
            expected = repr(value) if value is not None else kind or "a Jack token"
            raise SyntaxError(f"Expected {expected}, found {actual_value!r} ({actual_kind})")
        self.tokens.advance()
        return actual_value

    def _at(self, value: str) -> bool:
        return self.tokens.current()[1] == value

    def _accept(self, value: str) -> bool:
        if self._at(value):
            self._take(value)
            return True
        return False

    def _type(self, allow_void: bool = False) -> str:
        kind, value = self.tokens.current()
        if kind == "IDENTIFIER" or value in {"int", "char", "boolean"} or (
                allow_void and value == "void"):
            return self._take()
        raise SyntaxError(f"Expected a type, found {value!r}")

    def _label(self, prefix: str) -> str:
        self.label_count += 1
        return f"{prefix}.{self.label_count}"

    def _location(self, name: str) -> tuple[str, int]:
        kind = self.symbols.kind_of(name)
        if kind is None:
            raise SyntaxError(f"Undefined variable {name!r}")
        return self.SEGMENTS[kind], self.symbols.index_of(name)

    def compile_class(self) -> None:
        self._take("class")
        self.class_name = self._take(kind="IDENTIFIER")
        self._take("{")
        while self.tokens.current()[1] in {"static", "field"}:
            self.compile_class_var_dec()
        while self.tokens.current()[1] in self.SUBROUTINE_KINDS:
            self.compile_subroutine()
        self._take("}")
        if self.tokens.token_type() != "EOF":
            raise SyntaxError("Expected end of file after class")

    def _define_variables(self, kind: str) -> None:
        var_type = self._type()
        self.symbols.define(self._take(kind="IDENTIFIER"), var_type, kind)
        while self._accept(","):
            self.symbols.define(self._take(kind="IDENTIFIER"), var_type, kind)
        self._take(";")

    def compile_class_var_dec(self) -> None:
        self._define_variables(self._take().upper())

    def compile_subroutine(self) -> None:
        kind = self._take()
        self._type(allow_void=True)
        name = self._take(kind="IDENTIFIER")
        self.symbols.start_subroutine()
        if kind == "method":
            self.symbols.define("this", self.class_name, "ARG")
        self._take("(")
        self.compile_parameter_list()
        self._take(")")
        self._take("{")
        while self._at("var"):
            self.compile_var_dec()

        self.vm.write_function(f"{self.class_name}.{name}", self.symbols.var_count("VAR"))
        if kind == "constructor":
            self.vm.write_push("CONST", max(1, self.symbols.var_count("FIELD")))
            self.vm.write_call("Memory.alloc", 1)
            # Memory.alloc can return -1 when the Jack OS has no fitting block.
            allocated = self._label("ALLOCATED")
            self.vm.write_pop("TEMP", 0)
            self.vm.write_push("TEMP", 0)
            self.vm.write_push("CONST", 1)
            self.vm.write_arithmetic("ADD")
            self.vm.write_if(allocated)
            self.vm.write_push("CONST", 6)
            self.vm.write_call("Sys.error", 1)
            self.vm.write_pop("TEMP", 0)
            self.vm.write_label(allocated)
            self.vm.write_push("TEMP", 0)
            self.vm.write_pop("POINTER", 0)
        elif kind == "method":
            self.vm.write_push("ARG", 0)
            self.vm.write_pop("POINTER", 0)
        self.compile_statements()
        self._take("}")

    def compile_parameter_list(self) -> None:
        if self._at(")"):
            return
        while True:
            var_type = self._type()
            self.symbols.define(self._take(kind="IDENTIFIER"), var_type, "ARG")
            if not self._accept(","):
                return

    def compile_var_dec(self) -> None:
        self._take("var")
        self._define_variables("VAR")

    def compile_statements(self) -> None:
        handlers = {
            "let": self.compile_let, "if": self.compile_if, "while": self.compile_while,
            "do": self.compile_do, "return": self.compile_return,
        }
        while self.tokens.current()[1] in handlers:
            handlers[self.tokens.current()[1]]()

    def _array_address(self, name: str) -> None:
        self.vm.write_push(*self._location(name))
        self._take("[")
        self.compile_expression()
        self._take("]")
        self.vm.write_arithmetic("ADD")

    def compile_let(self) -> None:
        self._take("let")
        name = self._take(kind="IDENTIFIER")
        is_array = self._at("[")
        if is_array:
            self._array_address(name)
        self._take("=")
        self.compile_expression()
        self._take(";")
        if is_array:
            # The right-hand expression can use THAT, so set it after evaluating the value.
            self.vm.write_pop("TEMP", 0)
            self.vm.write_pop("POINTER", 1)
            self.vm.write_push("TEMP", 0)
            self.vm.write_pop("THAT", 0)
        else:
            self.vm.write_pop(*self._location(name))

    def compile_if(self) -> None:
        self._take("if")
        on_true = self._label("IF_TRUE")
        on_false = self._label("IF_FALSE")
        self._take("(")
        self.compile_expression()
        self._take(")")
        self.vm.write_if(on_true)
        self.vm.write_goto(on_false)
        self.vm.write_label(on_true)
        self._take("{")
        self.compile_statements()
        self._take("}")
        if self._accept("else"):
            end = self._label("IF_END")
            self.vm.write_goto(end)
            self.vm.write_label(on_false)
            self._take("{")
            self.compile_statements()
            self._take("}")
            self.vm.write_label(end)
        else:
            self.vm.write_label(on_false)

    def compile_while(self) -> None:
        self._take("while")
        start = self._label("WHILE_TEST")
        body = self._label("WHILE_BODY")
        end = self._label("WHILE_END")
        self.vm.write_label(start)
        self._take("(")
        self.compile_expression()
        self._take(")")
        self.vm.write_if(body)
        self.vm.write_goto(end)
        self.vm.write_label(body)
        self._take("{")
        self.compile_statements()
        self._take("}")
        self.vm.write_goto(start)
        self.vm.write_label(end)

    def compile_do(self) -> None:
        self._take("do")
        self._subroutine_call(self._take(kind="IDENTIFIER"))
        self._take(";")
        self.vm.write_pop("TEMP", 0)

    def compile_return(self) -> None:
        self._take("return")
        if self._at(";"):
            self.vm.write_push("CONST", 0)
        else:
            self.compile_expression()
        self._take(";")
        self.vm.write_return()

    def compile_expression(self) -> None:
        self.compile_term()
        kind, operator = self.tokens.current()
        while kind == "SYMBOL" and (operator in self.BINARY_OPS or operator in self.MATH_CALLS):
            self._take()
            self.compile_term()
            if operator in self.MATH_CALLS:
                self.vm.write_call(self.MATH_CALLS[operator], 2)
            else:
                self.vm.write_arithmetic(self.BINARY_OPS[operator])
            kind, operator = self.tokens.current()

    def compile_term(self) -> None:
        kind, value = self.tokens.current()
        if kind == "INT_CONST":
            number = self.tokens.int_val()
            if number > 32767:
                raise SyntaxError(f"Integer constant out of range: {number}")
            self.vm.write_push("CONST", number)
            self._take()
        elif kind == "STRING_CONST":
            self._compile_string(self.tokens.string_val())
            self._take()
        elif kind == "KEYWORD" and value in {"true", "false", "null", "this"}:
            self._take()
            if value == "this":
                self.vm.write_push("POINTER", 0)
            else:
                self.vm.write_push("CONST", 0)
                if value == "true":
                    self.vm.write_arithmetic("NOT")
        elif self._accept("("):
            self.compile_expression()
            self._take(")")
        elif kind == "SYMBOL" and value in self.UNARY_OPS:
            self._take()
            self.compile_term()
            self.vm.write_arithmetic(self.UNARY_OPS[value])
        elif kind == "IDENTIFIER":
            self._take()
            if self._at("["):
                self._array_address(value)
                self.vm.write_pop("POINTER", 1)
                self.vm.write_push("THAT", 0)
            elif self._at("(") or self._at("."):
                self._subroutine_call(value)
            else:
                self.vm.write_push(*self._location(value))
        else:
            raise SyntaxError(f"Expected a term, found {value!r}")

    def _compile_string(self, value: str) -> None:
        # Each VM character holds one 16-bit code unit.
        encoded = value.encode("utf-16-be")
        length = len(encoded) // 2
        if length > 32767:
            raise SyntaxError("String constant exceeds 32767 characters")
        self.vm.write_push("CONST", length)
        self.vm.write_call("String.new", 1)
        for index in range(0, len(encoded), 2):
            code = int.from_bytes(encoded[index:index + 2], "big")
            if code <= 32767:
                self.vm.write_push("CONST", code)
            else:
                self.vm.write_push("CONST", 65535 - code)
                self.vm.write_arithmetic("NOT")
            self.vm.write_call("String.appendChar", 2)

    def _subroutine_call(self, name: str) -> None:
        receiver_count = 0
        if self._accept("."):
            owner = name
            name = self._take(kind="IDENTIFIER")
            if self.symbols.kind_of(owner) is not None:
                self.vm.write_push(*self._location(owner))
                owner = self.symbols.type_of(owner)
                receiver_count = 1
        else:
            owner = self.class_name
            if name not in self.subroutines:
                raise SyntaxError(f"Undefined subroutine {owner}.{name}")
            if self.subroutines[name] == "method":
                self.vm.write_push("POINTER", 0)
                receiver_count = 1
        self._take("(")
        n_args = self.compile_expression_list()
        self._take(")")
        self.vm.write_call(f"{owner}.{name}", receiver_count + n_args)

    def compile_expression_list(self) -> int:
        if self._at(")"):
            return 0
        self.compile_expression()
        count = 1
        while self._accept(","):
            self.compile_expression()
            count += 1
        return count
