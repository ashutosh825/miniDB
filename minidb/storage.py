import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from .errors import ConstraintError, StorageError, TableExistsError, TableNotFoundError
from .types import TYPES, validate
from .index import HashIndex


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf8"))
    except (ValueError, OSError) as error:
        raise StorageError(f"Cannot read {path}: {error}") from error


def write(path, data):
    # Replace only after the complete JSON document has been written.
    temp = None
    try:
        with NamedTemporaryFile(
            "w", dir=path.parent, encoding="utf8", delete=False
        ) as file:
            temp = Path(file.name)
            json.dump(data, file, indent=2, allow_nan=False)
            file.flush()
            os.fsync(file.fileno())
        temp.replace(path)
    except (ValueError, OSError) as error:
        if temp:
            temp.unlink(missing_ok=True)
        raise StorageError(f"Cannot write {path}: {error}") from error


class Storage:
    def __init__(self, directory):
        self.root = Path(directory)
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise StorageError(str(error)) from error
        self.path = self.root / "catalog.json"
        self.catalog = read(self.path) if self.path.exists() else {}
        self.cache = {}
        self.indexes = {}
        if not isinstance(self.catalog, dict):
            raise StorageError("Invalid catalog")
        for table, meta in self.catalog.items():
            try:
                cols = meta["columns"]
                schema = {c["name"]: c["dtype"] for c in cols}
                indexes = meta["indexes"]
                if (
                    not re.fullmatch("[a-z_][a-z_0-9]*", table)
                    or not schema
                    or len(schema) != len(cols)
                    or not all(t in TYPES for t in schema.values())
                    or not isinstance(indexes, dict)
                    or not all(col in schema for col in indexes.values())
                ):
                    raise ValueError
            except (KeyError, TypeError, ValueError) as error:
                raise StorageError(f"Invalid catalog entry: {table}") from error

    def file(self, table):
        return self.root / f"{table}.table.json"

    def schema(self, table):
        if table not in self.catalog:
            raise TableNotFoundError(table)
        return {c["name"]: c["dtype"] for c in self.catalog[table]["columns"]}

    def create(self, table, fields):
        if table in self.catalog or self.file(table).exists():
            raise TableExistsError(table)
        entry = {
            "name": table,
            "columns": [dict(name=k, dtype=v) for k, v in fields],
            "indexes": {},
        }
        catalog = {**self.catalog, table: entry}
        write(self.file(table), [])
        try:
            write(self.path, catalog)
        except StorageError:
            self.file(table).unlink(missing_ok=True)
            raise
        self.catalog = catalog

    def create_index(self, table, name, column):
        name = name or f"{table}_{column}_idx"
        entry = self.catalog[table]
        if (
            any(name in meta["indexes"] for meta in self.catalog.values())
            or column in entry["indexes"].values()
        ):
            raise ConstraintError("Index already exists")
        index = HashIndex(self.rows(table), column)
        catalog = {
            **self.catalog,
            table: {**entry, "indexes": {**entry["indexes"], name: column}},
        }
        write(self.path, catalog)
        self.catalog = catalog
        self.indexes[table, column] = index

    def remember(self, table, rows):
        self.cache[table] = rows
        for col in self.catalog[table]["indexes"].values():
            self.indexes[table, col] = HashIndex(rows, col)

    def rows(self, table):
        if table not in self.cache:
            schema = self.schema(table)
            rows = read(self.file(table))
            if not isinstance(rows, list):
                raise StorageError(f"Invalid table: {table}")
            for row in rows:
                if not isinstance(row, dict) or row.keys() != schema.keys():
                    raise StorageError(f"Invalid row in {table}")
                for key, dtype in schema.items():
                    row[key] = validate(key, dtype, row[key])
            self.remember(table, rows)
        return self.cache[table]

    def save(self, table, rows):
        write(self.file(table), rows)
        self.remember(table, rows)
