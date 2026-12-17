from dataclasses import dataclass, field
from math import isfinite
from .errors import DataTypeError

TYPES = {"INT": int, "FLOAT": float, "BOOL": bool, "TEXT": str}


def validate(name, dtype, value):
    if dtype == "FLOAT" and type(value) in (float, int):
        try:
            if isfinite(value):
                return float(value)
        except OverflowError:
            pass
    elif type(value) is TYPES[dtype]:
        return value
    raise DataTypeError(f"{name} expects {dtype}, got {value!r}")


@dataclass
class QueryResult:
    columns: list[str] = field(default_factory=list)
    rows: list[list] = field(default_factory=list)
    message: str = ""
    rowcount: int = 0
    used_index: bool = False
