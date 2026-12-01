import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from hashlib import sha256

from .dataset import load_dataset

from .seed import generate

SCHEMA = """
CREATE TABLE IF NOT EXISTS dataset_identity (digest TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS complaints (
 id TEXT PRIMARY KEY, text TEXT NOT NULL, service TEXT NOT NULL, department TEXT NOT NULL,
 district TEXT NOT NULL, location TEXT NOT NULL, created TEXT NOT NULL, closed TEXT,
 status TEXT NOT NULL, reopened INTEGER NOT NULL, severity INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS complaint_search ON complaints(service, district, created);
CREATE INDEX IF NOT EXISTS complaint_location ON complaints(location, created);
CREATE TABLE IF NOT EXISTS dependencies (
 id TEXT PRIMARY KEY, location TEXT NOT NULL, service TEXT NOT NULL, asset TEXT NOT NULL,
 kind TEXT NOT NULL, label TEXT NOT NULL, district TEXT
);
CREATE INDEX IF NOT EXISTS dependency_asset ON dependencies(service, asset);
CREATE TABLE IF NOT EXISTS decisions (
 scope TEXT NOT NULL, cluster TEXT NOT NULL, hypothesis TEXT NOT NULL,
 decision TEXT NOT NULL, feedback TEXT NOT NULL, PRIMARY KEY(scope,cluster,hypothesis)
);
CREATE TABLE IF NOT EXISTS interventions (
 id INTEGER PRIMARY KEY, scope TEXT NOT NULL, cluster TEXT NOT NULL, title TEXT NOT NULL,
 owner TEXT NOT NULL, deadline TEXT NOT NULL, status TEXT NOT NULL,
 completed TEXT, feedback TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS interventions_scope ON interventions(scope, id);
"""


class Database:
    def __init__(self, path: Path | None = None):
        self.path = path or Path(os.getenv("NIVAARAN_DB", "demo.sqlite3"))
        dataset = os.getenv("NIVAARAN_DATASET")
        self.dataset = Path(dataset) if dataset else None

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self):
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript(SCHEMA)
            if not any(
                row["name"] == "district"
                for row in connection.execute("PRAGMA table_info(dependencies)")
            ):
                connection.execute("ALTER TABLE dependencies ADD COLUMN district TEXT")
            identity = connection.execute(
                "SELECT digest FROM dataset_identity"
            ).fetchone()
            if self.dataset:
                data = load_dataset(self.dataset)
                digest = sha256(data.model_dump_json().encode()).hexdigest()
                if (identity and identity["digest"] != digest) or (
                    not identity
                    and connection.execute(
                        "SELECT 1 FROM complaints LIMIT 1"
                    ).fetchone()
                ):
                    raise ValueError(
                        "Use a fresh SQLite database for this synthetic dataset"
                    )
                if not identity:
                    connection.execute(
                        "INSERT INTO dataset_identity VALUES (?)", (digest,)
                    )
                complaints = [
                    (
                        row.id,
                        row.text,
                        row.service,
                        row.department,
                        row.district,
                        row.location,
                        row.created.isoformat(),
                        row.closed.isoformat() if row.closed else None,
                        row.status,
                        row.reopened,
                        row.severity,
                    )
                    for row in data.grievances
                ]
                records = [
                    (
                        row.id,
                        row.location,
                        row.service,
                        row.asset,
                        row.kind,
                        row.label,
                        row.district,
                    )
                    for row in data.dependencies
                ]
            else:
                if identity:
                    raise ValueError(
                        "Set NIVAARAN_DATASET to reopen this synthetic database"
                    )
                complaints, records = generate()
            connection.executemany(
                "INSERT OR IGNORE INTO complaints VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                complaints,
            )
            connection.executemany(
                "INSERT OR IGNORE INTO dependencies (id, location, service, asset, kind, label, district) VALUES (?,?,?,?,?,?,?)",
                records,
            )

            connection.executemany(
                "UPDATE dependencies SET district=? WHERE id=? AND district IS NULL",
                [(record[-1], record[0]) for record in records],
            )

    def records(self):
        with self.connect() as connection:
            return (
                [
                    dict(row)
                    for row in connection.execute(
                        "SELECT * FROM complaints ORDER BY created,id"
                    )
                ],
                [
                    dict(row)
                    for row in connection.execute(
                        "SELECT * FROM dependencies ORDER BY id"
                    )
                ],
            )

    def grievances(self, filters, page, size):
        conditions, values = [], []
        for field in ("service", "district", "status"):
            if filters[field]:
                conditions.append(f"{field} = ?")
                values.append(filters[field])
        if filters["q"]:
            conditions.append(
                "(instr(lower(text), lower(?)) OR instr(lower(location), lower(?)) OR instr(lower(id),lower(?)))"
            )
            values.extend([filters["q"]] * 3)
        where = " WHERE " + " AND ".join(conditions) if conditions else ""
        with self.connect() as connection:
            total = connection.execute(
                f"SELECT count(*) FROM complaints{where}", values
            ).fetchone()[0]
            rows = connection.execute(
                f"SELECT * FROM complaints{where} ORDER BY created DESC,id LIMIT ? OFFSET ?",
                [*values, size, (page - 1) * size],
            )
            return {
                "items": [dict(row) for row in rows],
                "total": total,
                "page": page,
                "size": size,
            }
