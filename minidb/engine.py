from .storage import Storage
from .executor import Executor
from .parser import Parser
from .types import QueryResult
from .errors import ParseError


class MiniDB:
    """One active instance per data directory."""

    def __init__(self, data_dir="data"):
        self.storage = Storage(data_dir)
        self.executor = Executor(self.storage)

    def execute(self, sql: str) -> QueryResult:
        try:
            statement = Parser(sql).parse()
        except RecursionError:
            raise ParseError("Expression nested too deeply") from None
        return self.executor.execute(statement)
