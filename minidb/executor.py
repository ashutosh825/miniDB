import operator
from .errors import ColumnNotFoundError, ConstraintError, DataTypeError
from .types import QueryResult, validate

OPS = {
    "=": operator.eq,
    "!=": operator.ne,
    "<>": operator.ne,
    "<": operator.lt,
    ">": operator.gt,
    "<=": operator.le,
    ">=": operator.ge,
}


def resolve(schema, name):
    if name in schema:
        return name
    matches = [key for key in schema if key.endswith("." + name)]
    if len(matches) > 1:
        raise ConstraintError(f"Ambiguous column: {name}")
    if not matches:
        raise ColumnNotFoundError(name)
    return matches[0]


def bind(schema, expr):
    # Resolve even branches that short-circuit or see no rows.
    if expr is None:
        return None
    op = expr[0]
    if op in ("AND", "OR"):
        return (op, *(bind(schema, e) for e in expr[1:]))
    key = resolve(schema, expr[1])
    return op, key, validate(key, schema[key], expr[2])


def matches(row, expr):
    if not expr:
        return True
    op = expr[0]
    if op == "AND":
        return all(matches(row, e) for e in expr[1:])
    if op == "OR":
        return any(matches(row, e) for e in expr[1:])
    return OPS[op](row[expr[1]], expr[2])


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ConstraintError("Duplicate column")
    return dict(pairs)


def qualified(table, row):
    return {f"{table}.{key}": value for key, value in row.items()}


def nested_join(rows, table, rhs, left, right):
    for row in rows:
        lhs = qualified(table, row)
        for other in rhs:
            merged = lhs | other
            if merged[left] == merged[right]:
                yield merged


class Executor:
    def __init__(self, storage):
        self.db = storage

    def execute(self, s):
        t = s.table
        if s.action == "create":
            unique(s.args)
            self.db.create(t, s.args)
            return QueryResult(message=f"Created table {t}")
        schema = self.db.schema(t)
        if s.action == "index":
            resolve(schema, s.args[1])
            self.db.create_index(t, *s.args)
            return QueryResult(message=f"Indexed {t}.{s.args[1]}")
        if s.action == "select":
            return self.select(s, schema)
        rows = self.db.rows(t)
        if s.action == "insert":
            cols, values = s.args
            cols = cols or tuple(schema)
            if (
                len(cols) != len(values)
                or set(cols) != set(schema)
                or len(cols) != len(schema)
            ):
                raise ConstraintError("Supply one value for every column")
            row = {k: validate(k, schema[k], v) for k, v in zip(cols, values)}
            self.db.save(t, rows + [row])
            return QueryResult(message="Inserted 1 row", rowcount=1)
        where = bind(qualified(t, schema), s.where)
        changes = {}
        for key, value in unique(s.args).items():
            resolve(schema, key)
            changes[key] = validate(key, schema[key], value)
        result = []
        count = 0
        for row in rows:
            if matches(qualified(t, row), where):
                count += 1
                if s.action == "update":
                    result.append({**row, **changes})
            else:
                result.append(row)
        if count:
            self.db.save(t, result)
        return QueryResult(
            message=f"{s.action.title()}d {count} row(s)", rowcount=count
        )

    def select(self, s, fields):
        t = s.table
        schema = qualified(t, fields)
        if s.join:
            other, left, right = s.join
            if other == t:
                raise ConstraintError("Self joins need aliases, which are unsupported")
            schema.update(qualified(other, self.db.schema(other)))
            left, right = resolve(schema, left), resolve(schema, right)
            if left.split(".")[0] == right.split(".")[0]:
                raise ConstraintError("JOIN needs one column from each table")
            if schema[left] != schema[right] and {schema[left], schema[right]} != {
                "INT",
                "FLOAT",
            }:
                raise DataTypeError("Incompatible join columns")
        labels = (
            list(schema if s.join else fields) if s.args == ("*",) else list(s.args)
        )
        keys = [resolve(schema, k) for k in labels]
        where = bind(schema, s.where)
        sort = resolve(schema, s.order[0]) if s.order else None
        source = self.db.rows(t)
        used = False
        if s.join:
            rhs = [qualified(other, r) for r in self.db.rows(other)]
            candidates = nested_join(source, t, rhs, left, right)
        else:
            # Only conjuncts are safe to use to narrow the candidate set.
            terms = where[1:] if where and where[0] == "AND" else [where]
            for term in terms:
                if term and term[0] == "=":
                    index = self.db.indexes.get((t, term[1].split(".")[1]))
                    if index:
                        source = index.lookup(term[2])
                        used = True
                        break
            candidates = (qualified(t, r) for r in source)
        selected = [r for r in candidates if matches(r, where)]
        if sort:
            selected.sort(key=operator.itemgetter(sort), reverse=s.order[1])
        rows = [[r[k] for k in keys] for r in selected]
        return QueryResult(labels, rows, rowcount=len(rows), used_index=used)
