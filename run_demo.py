from tempfile import TemporaryDirectory
from minidb import MiniDB
from minidb.cli import display

COMMANDS = [
    "CREATE TABLE students (id INT, name TEXT, marks INT, dept INT)",
    "CREATE TABLE departments (id INT, title TEXT)",
    "INSERT INTO departments VALUES (1, 'Engineering')",
    "INSERT INTO students VALUES (1, 'Rahul', 85, 1)",
    "INSERT INTO students VALUES (2, 'Ashutosh', 92, 1)",
    "CREATE INDEX student_id ON students(id)",
    "SELECT name FROM students WHERE id = 2",
    "UPDATE students SET marks = 95 WHERE id = 1",
    "SELECT name, title, marks FROM students JOIN departments ON students.dept = departments.id WHERE marks >= 90 ORDER BY marks DESC",
    "DELETE FROM students WHERE id = 1",
    "SELECT * FROM students",
]
if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        db = MiniDB(directory)
        for sql in COMMANDS:
            print("\n>", sql)
            display(db.execute(sql))
