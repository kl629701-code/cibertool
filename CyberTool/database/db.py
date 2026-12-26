"""SQLite: una conexión por operación, seguro entre hilos."""
import json
import sqlite3
from contextlib import closing


class Database:
    def __init__(self, path="cybertool.db"):
        self.path = str(path)
        self._run("CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY, kind TEXT, "
                  "name TEXT, data TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)")

    def _run(self, sql, args=()):
        with closing(sqlite3.connect(self.path)) as con, con:
            return con.execute(sql, args).fetchall()

    def add(self, kind, name, data):
        self._run("INSERT INTO items(kind,name,data) VALUES(?,?,?)",
                  (kind, name, json.dumps(data, ensure_ascii=False)))

    def items(self, limit=-1):
        rows = self._run("SELECT kind,name,data,created FROM items ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(kind=k, name=n, data=json.loads(d), created=c) for k, n, d, c in rows]

    def export_json(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.items(), f, ensure_ascii=False, indent=2)

    def import_json(self, path):
        with open(path, encoding="utf-8") as f:
            for i in reversed(json.load(f)):
                self.add(i["kind"], i["name"], i["data"])

    def backup(self, path):
        with closing(sqlite3.connect(self.path)) as src, closing(sqlite3.connect(str(path))) as dst:
            src.backup(dst)
