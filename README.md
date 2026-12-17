# MiniDB v2

A small relational database written in Python. Follow a SQL statement from the tokenizer to the JSON files, or compare a table scan with a hash lookup. MiniDB uses only the Python standard library and implements its own SQL engine.

## Quick start

Run these commands from the repository root with Python 3.10 or newer.

```sh
python run_demo.py
python -m unittest discover -v
python -m minidb
```

The demo and tests use temporary directories. The shell saves tables under `data/` by default. Use `python -m minidb --data-dir school` for a separate database.

## Try a query

Start with an empty directory. End each interactive statement with a semicolon on its own final line or at the end of the SQL line.

```sql
CREATE TABLE students (id INT, name TEXT, marks INT, dept INT);
CREATE TABLE departments (id INT, title TEXT);
INSERT INTO departments VALUES (1, 'Engineering');
INSERT INTO students VALUES (1, 'Rahul', 85, 1);
INSERT INTO students VALUES (2, 'Ashutosh', 92, 1);

SELECT name FROM students WHERE id = 2;
CREATE INDEX student_id ON students(id);
SELECT name FROM students WHERE id = 2;

UPDATE students SET marks = 95 WHERE id = 1;
SELECT name, title, marks
FROM students JOIN departments ON students.dept = departments.id
WHERE marks >= 90 AND (dept = 1 OR dept = 2)
ORDER BY marks DESC;

DELETE FROM students WHERE id = 1;
```

Both lookups return Ashutosh. The second reports `via hash index`. The join returns Rahul (95) followed by Ashutosh (92), both in Engineering. After the delete, exit with `.exit` and check what persisted.

```sh
python -m minidb -c "SELECT * FROM students"
```

Use `.tables` to list tables, `.schema students` to inspect columns, and `.clear` to cancel unfinished input.

## Python API

```python
from minidb import MiniDB, MiniDBError

db = MiniDB("data")
try:
    result = db.execute("SELECT name FROM students WHERE id = 2")
    print(result.columns, result.rows, result.used_index)
except MiniDBError as error:
    print(error)
```

Run the SQL example first. Each call accepts one statement. Results also expose `rowcount` and `message`.

## SQL reference

- Identifiers are case-insensitive. Use letters, digits and underscores, starting with a letter or underscore. Text comparisons are case-sensitive. Escape apostrophes by doubling them, as in `'O''Neil'`.
- Declare columns as `INT`, `FLOAT`, `TEXT` or `BOOL`. FLOAT accepts integers. Boolean literals are TRUE and FALSE. Every insert supplies all fields, optionally in a specified order with `INSERT INTO t (b, a) VALUES (2, 1)`.
- Select all columns with `*` or list them explicitly. One optional inner join compares columns from two tables for equality. Qualify ambiguous names with the table name.
- Compare a column to a literal using `=`, `!=`, `<>`, `<`, `<=`, `>` or `>=`. AND binds before OR. Parentheses override precedence. Sort by one column with ORDER BY, optionally ASC or DESC.
- UPDATE accepts comma-separated assignments. **UPDATE and DELETE without WHERE affect every row.**
- CREATE INDEX accepts an optional index name. Duplicate values share a bucket. A single-table equality predicate can narrow a scan, including a direct term in an AND expression. OR and range queries alone scan the table.

## Project layout

| Path | Responsibility |
| --- | --- |
| `minidb/__init__.py`, `engine.py` | Public API and query coordination |
| `minidb/__main__.py`, `cli.py` | Shell and result formatting |
| `minidb/lexer.py`, `parser.py` | Regex tokenizer and recursive descent parser |
| `minidb/executor.py` | Column resolution, validation, filtering, joins, sorting and mutations |
| `minidb/types.py`, `errors.py` | Type checks, query results and exceptions |
| `minidb/storage.py`, `index.py` | JSON persistence, row cache and hash buckets |
| `data/` | Generated catalog.json and one &lt;name&gt;.table.json per table, ignored by Git |
| `tests/test_engine.py` | Engine, persistence and CLI regression tests |
| `run_demo.py` | Isolated example session |
| `requirements.txt` | Runtime requirements |
| `.github/workflows/tests.yml` | Python 3.10 and 3.13 CI |

## Performance and limits

The first access loads the whole table and rebuilds indexes from catalog definitions. A warm hash lookup averages O(1) to locate a bucket plus O(k) to process k matches. A scan takes O(n), sorting takes O(n log n), and the nested-loop join takes O(n × m) comparisons. Writes rewrite the table and rebuild its indexes. Each file is replaced after the new JSON has been written.

Use **one active MiniDB instance per directory**. Cached rows can become stale with concurrent writers. This educational engine has no locking, multi-file transactions, crash recovery, NULLs, aggregates, aliases or subqueries. Use small datasets that fit in memory.
