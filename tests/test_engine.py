import unittest
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from minidb import MiniDB, MiniDBError
from minidb.errors import ConstraintError, StorageError, ParseError, DataTypeError


class EngineTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.sql = MiniDB(self.path).execute
        self.sql("CREATE TABLE t(id INT, name TEXT, score FLOAT, ok BOOL)")
        for values in ["1,'O''Neil',2.5,true", "2,'B',-1,false", "3,'C',2.5,false"]:
            self.sql(f"INSERT INTO t VALUES ({values})")

    def test_projection(self):
        result = self.sql("select NAME,id from T where score >= 0 order by id DESC;")
        self.assertEqual(result.columns, ["name", "id"])
        self.assertEqual(result.rows, [["C", 3], ["O'Neil", 1]])

    def test_boolean_precedence(self):
        for expr, ids in [
            ("id=1 OR id=2 AND ok=false", [[1], [2]]),
            ("(id=1 OR id=2) AND ok=false", [[2]]),
        ]:
            self.assertEqual(self.sql("SELECT id FROM t WHERE " + expr).rows, ids)

    def test_comparisons(self):
        for op, count in [
            ("=", 1),
            ("!=", 2),
            ("<>", 2),
            ("<", 1),
            (">", 1),
            ("<=", 2),
            (">=", 2),
        ]:
            self.assertEqual(
                self.sql(f"SELECT * FROM t WHERE id {op} 2").rowcount, count
            )

    def test_reordered_insert(self):
        self.sql("INSERT INTO t(name,id,ok,score) VALUES ('x; --',4,true,5)")
        self.assertEqual(
            self.sql("SELECT * FROM t WHERE id=4").rows, [[4, "x; --", 5.0, True]]
        )

    def test_persistent_index(self):
        query = "SELECT id FROM t WHERE score=2.5"
        self.assertFalse(self.sql(query).used_index)
        self.sql("CREATE INDEX ix ON t(score)")
        self.assertEqual(self.sql(query).rows, [[1], [3]])
        self.sql("UPDATE t SET score=0, name='A' WHERE id=1")
        self.sql("INSERT INTO t VALUES(4,'D',2.5,true)")
        self.assertEqual(self.sql(query).rows, [[3], [4]])
        self.sql("DELETE FROM t WHERE id=3")
        self.assertEqual(self.sql(query).rows, [[4]])
        reopened = MiniDB(self.path).execute(query)
        self.assertTrue(reopened.used_index)
        self.assertEqual(reopened.rows, [[4]])

    def test_index_filters(self):
        self.sql("CREATE INDEX ON t(id)")
        r = self.sql("SELECT * FROM t WHERE id=1 AND ok=false")
        self.assertTrue(r.used_index)
        self.assertEqual(r.rows, [])
        self.assertEqual(
            self.sql("SELECT id FROM t WHERE id=1 OR id=3").rows, [[1], [3]]
        )

    def test_join(self):
        self.sql("CREATE TABLE b(id INT, label TEXT)")
        for label in ["Z", "X"]:
            self.sql(f"INSERT INTO b VALUES (1,'{label}')")
        join = " FROM t INNER JOIN b ON b.id=t.id"
        self.assertEqual(
            self.sql(
                "SELECT t.id,label" + join + " WHERE ok=true ORDER BY label ASC"
            ).rows,
            [[1, "X"], [1, "Z"]],
        )
        with self.assertRaises(ConstraintError):
            self.sql("SELECT id" + join)

    def test_validate_before_execution(self):
        for sql in [
            "CREATE TABLE t(a INT)",
            "CREATE TABLE u(a INT,a TEXT)",
            "UPDATE t SET id=1,id=2",
            "INSERT INTO t VALUES(1)",
            "SELECT * FROM missing",
            "SELECT x FROM t WHERE id=9",
            "SELECT * FROM t WHERE id=1 OR x=2",
            "SELECT * FROM t ORDER BY x",
        ]:
            with self.subTest(sql=sql), self.assertRaises(MiniDBError):
                self.sql(sql)

    def test_types(self):
        for sql in [
            "UPDATE t SET id=true",
            "UPDATE t SET ok=0",
            "UPDATE t SET name=1",
            "UPDATE t SET score='x'",
            "SELECT * FROM t WHERE id='1'",
        ]:
            with self.assertRaises(DataTypeError):
                self.sql(sql)
        self.assertEqual(self.sql("SELECT id FROM t").rows, [[1], [2], [3]])

    def test_parse_before_mutation(self):
        for sql in [
            "DELETE FROM t; DELETE FROM t",
            "DELETE FROM t WHERE id=1 @",
            "UPDATE t SET name='oops",
            "CREATE TABLE u(x DATE)",
            "DELETE FROM t WHERE (id=2",
            "",
        ]:
            with self.assertRaises(ParseError):
                self.sql(sql)
        self.assertEqual(self.sql("SELECT * FROM t").rowcount, 3)

    def test_failed_save(self):
        with patch.object(
            Path, "replace", side_effect=OSError("disk full")
        ), self.assertRaises(StorageError):
            self.sql("DELETE FROM t")
        for execute in (self.sql, MiniDB(self.path).execute):
            self.assertEqual(execute("SELECT * FROM t").rowcount, 3)

    def test_invalid_json(self):
        path = self.path / "t.table.json"
        path.write_text("{")
        with self.assertRaises(StorageError):
            MiniDB(self.path).execute("DELETE FROM t")
        self.assertEqual(path.read_text(), "{")

    def test_cli(self):
        run = subprocess.run(
            [sys.executable, "-m", "minidb", "--data-dir", str(self.path)],
            input=".tables\nSELECT name\nFROM t WHERE id=1;\n.exit\n",
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertIn("O'Neil", run.stdout)
