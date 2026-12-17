class MiniDBError(Exception):
    """Base error for SQL and storage failures."""


class ParseError(MiniDBError):
    pass


class TableNotFoundError(MiniDBError):
    pass


class TableExistsError(MiniDBError):
    pass


class ColumnNotFoundError(MiniDBError):
    pass


class DataTypeError(MiniDBError):
    pass


class ConstraintError(MiniDBError):
    pass


class StorageError(MiniDBError):
    pass
