import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
 id INTEGER PRIMARY KEY, company TEXT NOT NULL, url TEXT NOT NULL,
 title TEXT NOT NULL, discovered_at TEXT NOT NULL, discovery TEXT NOT NULL,
 checked_at TEXT, changed_at TEXT, failures INTEGER DEFAULT 0,
 disabled INTEGER DEFAULT 0, error TEXT, current_document_id INTEGER, UNIQUE(company, url)
);
CREATE TABLE IF NOT EXISTS documents (
 id INTEGER PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES sources(id),
 hash TEXT NOT NULL, fetched_at TEXT NOT NULL, snapshot TEXT NOT NULL,
 extracted INTEGER DEFAULT 0, UNIQUE(source_id, hash)
);
CREATE TABLE IF NOT EXISTS claims (
 id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id),
 identity TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL,
 UNIQUE(document_id, identity)
);
CREATE TABLE IF NOT EXISTS runs (
 id INTEGER PRIMARY KEY, company TEXT NOT NULL, started_at TEXT NOT NULL,
 finished_at TEXT, status TEXT NOT NULL, details TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS primers (
 id INTEGER PRIMARY KEY, company TEXT NOT NULL, created_at TEXT NOT NULL,
 fingerprint TEXT NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS claim_reviews (
 claim_id INTEGER PRIMARY KEY REFERENCES claims(id), reviewed_at TEXT NOT NULL,
 accepted INTEGER NOT NULL, reviewer TEXT NOT NULL, detail TEXT NOT NULL
);
"""


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "snapshots").mkdir(exist_ok=True)
        self.db = sqlite3.connect(str(self.root / "evidence.sqlite"))
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def rows(self, sql, params=()):
        return [dict(row) for row in self.db.execute(sql, params)]

    def execute(self, sql, params=()):
        cursor = self.db.execute(sql, params)
        self.db.commit()
        return cursor.lastrowid

    def source(self, company, url, title, discovery):
        self.execute("INSERT OR IGNORE INTO sources(company,url,title,discovered_at,discovery) VALUES(?,?,?,?,?)",
                     (company, url, title, now(), discovery))
        return self.rows("SELECT * FROM sources WHERE company=? AND url=?", (company, url))[0]

    def sources(self, company):
        return self.rows("SELECT * FROM sources WHERE company=? ORDER BY disabled,failures,id DESC", (company,))

    def document(self, source_id, text, raw=None):
        content_hash = digest(text)
        snapshot = "snapshots/" + content_hash + ".json"
        if not (self.root / snapshot).exists():
            write_json(self.root / snapshot, {"text": text, "raw": raw if raw is not None else text})
        self.execute("INSERT OR IGNORE INTO documents(source_id,hash,fetched_at,snapshot) VALUES(?,?,?,?)",
                     (source_id, content_hash, now(), snapshot))
        doc = self.rows("SELECT * FROM documents WHERE source_id=? AND hash=?", (source_id, content_hash))[0]
        self.execute("""UPDATE sources SET checked_at=?, failures=0, error=NULL,
                     changed_at=CASE WHEN current_document_id IS NULL OR current_document_id != ? THEN ? ELSE changed_at END,
                     current_document_id=? WHERE id=?""", (now(), doc["id"], now(), doc["id"], source_id))
        return doc

    def fail_source(self, source_id, error):
        self.execute("UPDATE sources SET checked_at=?,failures=failures+1,error=? WHERE id=?",
                     (now(), error, source_id))

    def add_claim(self, document_id, claim):
        identity = digest(json.dumps([claim[k] for k in ("metric", "period", "unit", "scope", "statement")]))
        return self.execute("INSERT OR IGNORE INTO claims(document_id,identity,body,created_at) VALUES(?,?,?,?)",
                            (document_id, identity, json.dumps(claim), now()))

    def evidence(self, company):
        rows = self.rows("""SELECT c.*, d.fetched_at, d.source_id, s.url, s.title, s.disabled,s.checked_at,
            s.failures, s.error, d.id AS doc_id,
            s.current_document_id AS latest_doc
            FROM claims c JOIN documents d ON d.id=c.document_id JOIN sources s ON s.id=d.source_id
            WHERE s.company=? ORDER BY c.id""", (company,))
        result = []
        for row in rows:
            item = json.loads(row.pop("body"))
            item.update(row)
            item["superseded"] = item["doc_id"] != item["latest_doc"]
            item["state"] = "unavailable" if item["disabled"] or item["failures"] else "available"
            if item["superseded"]:
                item["state"] = "superseded"
            elif item["state"] == "available" and (datetime.now(timezone.utc) - datetime.fromisoformat(item["checked_at"] or item["fetched_at"])).days > 7:
                item["state"] = "stale"
            review = self.rows('SELECT * FROM claim_reviews WHERE claim_id=?', (item['id'],))
            if review:
                item['semantic_review'] = review[0]
                if not review[0]['accepted']:
                    item['state'] = 'quarantined'
            result.append(item)
        return result

    def latest(self, company):
        rows = self.rows("SELECT * FROM primers WHERE company=? ORDER BY id DESC LIMIT 1", (company,))
        return json.loads(rows[0]["body"]) if rows else None

    def backup(self):
        destination = self.root / "backup.sqlite"
        with sqlite3.connect(str(destination)) as target:
            self.db.backup(target)
        tables = {}
        for table in ("sources", "documents", "claims", "runs", "primers", "claim_reviews"):
            tables[table] = self.rows("SELECT * FROM " + table + " ORDER BY " + ('claim_id' if table == 'claim_reviews' else 'id'))
        write_json(self.root / "export.json", {"schema_version": 1, "tables": tables})
        return destination

    def verify_restore(self):
        """Restore a logical export into a disposable database, never destroy the live DB."""
        self.backup()
        export = json.loads((self.root / "export.json").read_text())
        target = sqlite3.connect(":memory:")
        try:
            target.row_factory = sqlite3.Row
            target.execute("PRAGMA foreign_keys=ON")
            target.executescript(SCHEMA)
            counts = {}
            for table, rows in export["tables"].items():
                for row in rows:
                    cols = list(row)
                    target.execute("INSERT INTO " + table + " (" + ",".join(cols) + ") VALUES (" +
                                   ",".join("?" for _ in cols) + ")", list(row.values()))
                actual = [dict(r) for r in target.execute("SELECT * FROM " + table + " ORDER BY " + ('claim_id' if table == 'claim_reviews' else 'id'))]
                if actual != rows:
                    raise ValueError("Restore mismatch in " + table)
                counts[table] = len(rows)
            for doc in export["tables"]["documents"]:
                snapshot = json.loads((self.root / doc["snapshot"]).read_text())
                if digest(snapshot["text"]) != doc["hash"]:
                    raise ValueError("Snapshot checksum mismatch")
            if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Restored database failed integrity check")
            return {"status": "passed", "tables": counts, "snapshot_checksums": "passed"}
        finally:
            target.close()