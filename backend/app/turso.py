"""Small synchronous adapter for the SQL subset used by the application."""
from base64 import b64decode, b64encode
from urllib.parse import urlsplit
import sqlite3

import httpx


def _encode(value):
    if value is None:
        return {"type": "null"}
    if isinstance(value, int):
        return {"type": "integer", "value": str(value)}
    if isinstance(value, bytes):
        return {"type": "blob", "base64": b64encode(value).decode()}
    if isinstance(value, str):
        return {"type": "text", "value": value}
    raise TypeError("Unsupported SQL parameter")


def _decode(cell):
    kind = cell["type"]
    if kind == "integer":
        return int(cell["value"])
    if kind == "blob":
        return b64decode(cell["base64"] + "===")
    return cell.get("value")


class Rows:
    def __init__(self, result):
        names = [col["name"] for col in result["cols"]]
        self.rows = iter(dict(zip(names, map(_decode, row), strict=True)) for row in result["rows"])

    def fetchone(self):
        return next(self.rows, None)

    def fetchall(self):
        return list(self.rows)


class Turso:
    def __init__(self, url, token):
        parsed = urlsplit(url)
        if not (parsed.scheme in ("https", "libsql") and parsed.hostname
                and parsed.hostname.endswith(".turso.io") and token):
            raise RuntimeError("Missing or invalid Turso configuration")
        self.url = "https://" + parsed.hostname + "/v2/pipeline"
        self.client = httpx.Client(headers={"Authorization": "Bearer " + token}, timeout=8)
        self.baton = None

    @property
    def in_transaction(self):
        return self.baton is not None

    def execute(self, sql, args=()):
        statement = {"sql": sql, "args": [_encode(x) for x in args]}
        commands = [{"type": "execute", "stmt": statement}]
        keep = (self.in_transaction or sql in ("BEGIN", "BEGIN IMMEDIATE")) and sql not in ("COMMIT", "ROLLBACK")
        if not keep:
            commands.append({"type": "close"})
        body = {"requests": commands}
        if self.baton:
            body["baton"] = self.baton
        result = self.client.post(self.url, json=body).raise_for_status().json()
        self.baton = result.get("baton")
        item = result["results"][0]
        if item["type"] != "ok":
            code = item["error"].get("code", "")
            if (code or "").startswith("SQLITE_CONSTRAINT"):
                raise sqlite3.IntegrityError("Database constraint failed")
            raise sqlite3.OperationalError("Remote SQL failed")
        if keep and not self.baton:
            raise sqlite3.OperationalError("Remote transaction lost")
        return Rows(item["response"]["result"])

    def commit(self):
        if not self.in_transaction:
            raise sqlite3.OperationalError("No active transaction")
        self.execute("COMMIT")

    def rollback(self):
        if self.in_transaction:
            self.execute("ROLLBACK")

    def close(self):
        self.client.close()
