from dataclasses import dataclass
from .lexer import tokenize
from .errors import ParseError
from .types import TYPES


@dataclass(frozen=True)
class Statement:
    action: str
    table: str
    args: tuple = ()
    where: tuple | None = None
    join: tuple | None = None
    order: tuple | None = None


class Parser:
    """Recursive descent parser. OR binds more loosely than AND."""

    def __init__(self, sql):
        self.tokens = iter(tokenize(sql))
        self.current = next(self.tokens)

    def fail(self, expected):
        raise ParseError(
            f"Expected {expected} at {self.current.pos}, got {self.current.text!r}"
        )

    def take(self):
        token = self.current
        self.current = next(self.tokens)
        return token.text

    def accept(self, s):
        if self.current.text.upper() == s:
            self.take()
            return True
        return False

    def need(self, s):
        if not self.accept(s):
            self.fail(s)

    def name(self):
        if self.current.kind != "word":
            self.fail("identifier")
        return self.take().lower()

    def column(self):
        name = self.name()
        return name + "." + self.name() if self.accept(".") else name

    def literal(self):
        kind = self.current.kind
        if kind == "string":
            return self.take()[1:-1].replace("''", "'")
        if kind == "number":
            s = self.take()
            try:
                return float(s) if "." in s else int(s)
            except ValueError:
                raise ParseError("Invalid number") from None
        if self.accept("TRUE"):
            return True
        if self.accept("FALSE"):
            return False
        self.fail("literal")

    def csv(self, read):
        items = [read()]
        while self.accept(","):
            items.append(read())
        return tuple(items)

    def definition(self):
        name = self.name()
        if self.current.text.upper() not in TYPES:
            self.fail("INT, FLOAT, TEXT or BOOL")
        return name, self.take().upper()

    def assignment(self):
        name = self.name()
        self.need("=")
        return name, self.literal()

    def atom(self):
        if self.accept("("):
            expr = self.expr()
            self.need(")")
            return expr
        col = self.column()
        if self.current.kind != "op":
            self.fail("comparison")
        return self.take(), col, self.literal()

    def expr(self, level=0):
        if level == 2:
            return self.atom()
        op = ("OR", "AND")[level]
        parts = [self.expr(level + 1)]
        while self.accept(op):
            parts.append(self.expr(level + 1))
        return (op, *parts) if len(parts) > 1 else parts[0]

    def where(self):
        return self.expr() if self.accept("WHERE") else None

    def parse(self):
        stmt = self.statement()
        self.accept(";")
        if self.current.kind != "end":
            self.fail("end of statement")
        return stmt

    def statement(self):
        if self.accept("CREATE"):
            if self.accept("TABLE"):
                table = self.name()
                self.need("(")
                fields = self.csv(self.definition)
                self.need(")")
                return Statement("create", table, fields)
            self.need("INDEX")
            name = None if self.current.text.upper() == "ON" else self.name()
            self.need("ON")
            table = self.name()
            self.need("(")
            col = self.name()
            self.need(")")
            return Statement("index", table, (name, col))
        if self.accept("INSERT"):
            self.need("INTO")
            table = self.name()
            cols = ()
            if self.accept("("):
                cols = self.csv(self.name)
                self.need(")")
            self.need("VALUES")
            self.need("(")
            values = self.csv(self.literal)
            self.need(")")
            return Statement("insert", table, (cols, values))
        if self.accept("UPDATE"):
            table = self.name()
            self.need("SET")
            return Statement("update", table, self.csv(self.assignment), self.where())
        if self.accept("DELETE"):
            self.need("FROM")
            return Statement("delete", self.name(), where=self.where())
        if self.accept("SELECT"):
            cols = ("*",) if self.accept("*") else self.csv(self.column)
            self.need("FROM")
            table = self.name()
            join = order = None
            if self.current.text.upper() in ("INNER", "JOIN"):
                self.accept("INNER")
                self.need("JOIN")
                other = self.name()
                self.need("ON")
                left = self.column()
                self.need("=")
                join = (other, left, self.column())
            where = self.where()
            if self.accept("ORDER"):
                self.need("BY")
                col = self.column()
                desc = self.accept("DESC")
                if not desc:
                    self.accept("ASC")
                order = (col, desc)
            return Statement("select", table, cols, where, join, order)
        self.fail("CREATE, INSERT, SELECT, UPDATE or DELETE")
