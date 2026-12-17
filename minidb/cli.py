import argparse
import sys
from . import MiniDB, MiniDBError


def display(result):
    if result.columns:
        rows = [result.columns] + [[str(v) for v in row] for row in result.rows]
        widths = [max(map(len, col)) for col in zip(*rows)]
        for i, row in enumerate(rows):
            print(" | ".join(v.ljust(w) for v, w in zip(row, widths)))
            if i == 0:
                print("-+-".join("-" * w for w in widths))
        print(
            f"{result.rowcount} row(s)"
            + (" via hash index" if result.used_index else "")
        )
    else:
        print(result.message)


def main():
    parser = argparse.ArgumentParser(description="MiniDB v2")
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("-c", "--command")
    args = parser.parse_args()
    try:
        db = MiniDB(args.data_dir)
        if args.command is not None:
            display(db.execute(args.command))
            return 0
    except MiniDBError as error:
        print(error, file=sys.stderr)
        return 1
    print("MiniDB v2 | .help for commands | End SQL with ;")
    sql = ""
    while True:
        try:
            line = input("... " if sql else "miniDB> ").strip()
            if line in (".quit", ".exit", "exit", "quit"):
                return 0
            if line == ".clear":
                sql = ""
                continue
            if line == ".help":
                print(".tables  .schema TABLE  .clear  .exit")
                continue
            if line == ".tables":
                print(" ".join(sorted(db.storage.catalog)))
                continue
            if line.startswith(".schema "):
                print(
                    ", ".join(
                        f"{k} {v}"
                        for k, v in db.storage.schema(line.split()[1].lower()).items()
                    )
                )
                continue
            if not line or line.startswith("--"):
                continue
            sql += line + "\n"
            if line.endswith(";"):
                command, sql = sql, ""
                display(db.execute(command))
        except (KeyboardInterrupt, EOFError):
            return 0
        except MiniDBError as error:
            print(f"Error: {error}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
