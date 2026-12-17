import re
from typing import NamedTuple
from .errors import ParseError


class Token(NamedTuple):
    kind: str
    text: str
    pos: int


PATTERN = re.compile(
    r"""(?P<skip>\s+|--[^\n]*)|(?P<string>'(?:''|[^'])*')|(?P<number>[+-]?\d+(?:\.\d+)?)|(?P<word>[A-Za-z_]\w*)|(?P<op><=|>=|<>|!=|[=<>])|(?P<symbol>[(),.*;])|(?P<invalid>.)""",
    re.ASCII,
)


def tokenize(sql):
    tokens = []
    for match in PATTERN.finditer(sql):
        kind = match.lastgroup
        if kind == "invalid":
            raise ParseError(f"Unexpected character {match[0]!r} at {match.start()}")
        if kind != "skip":
            tokens.append(Token(kind, match[0], match.start()))
    return tokens + [Token("end", "", len(sql))]
