class HashIndex:
    """Keep every row for a key, in insertion order."""

    def __init__(self, rows, column):
        self.buckets = {}
        for row in rows:
            self.buckets.setdefault(row[column], []).append(row)

    def lookup(self, key):
        return self.buckets.get(key, ())
