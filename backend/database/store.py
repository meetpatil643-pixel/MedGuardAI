"""SQLite storage. Every row has an owner; bodies (including images) are encrypted at rest."""
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from cryptography.fernet import Fernet


def db_path() -> Path:
    return Path(os.getenv("MEDIGUARD_DB", str(Path(__file__).resolve().parent / "mediguard_v2.db")))


def _fernet() -> Fernet:
    if key := os.getenv("MEDIGUARD_KEY"):
        return Fernet(key)
    key_file = Path(f"{db_path()}.key")  # demo convenience; a key beside the data is weak protection
    try:
        fd = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return Fernet(key_file.read_bytes())
    key = Fernet.generate_key()
    with os.fdopen(fd, "wb") as handle:
        handle.write(key)
    return Fernet(key)


def _connect() -> sqlite3.Connection:
    con = sqlite3.connect(db_path(), timeout=10)
    con.execute("PRAGMA secure_delete=ON")
    con.execute("CREATE TABLE IF NOT EXISTS records (kind TEXT, id TEXT, owner TEXT NOT NULL, body BLOB NOT NULL,"
                " PRIMARY KEY (kind, id))")
    con.execute("CREATE TABLE IF NOT EXISTS patients (id TEXT PRIMARY KEY, token_hash TEXT UNIQUE NOT NULL)")
    return con


def add_patient(patient_id: str, token_hash: str) -> None:
    with closing(_connect()) as con, con:
        con.execute("INSERT INTO patients VALUES (?, ?)", (patient_id, token_hash))


def patient_for(token_hash: str) -> str | None:
    with closing(_connect()) as con:
        row = con.execute("SELECT id FROM patients WHERE token_hash=?", (token_hash,)).fetchone()
    return row[0] if row else None


def save(owner: str, rows: list[tuple[str, str, object]]) -> None:
    """rows: (kind, id, dict or bytes). Written in one transaction."""
    f = _fernet()
    packed = [(kind, rid, owner, f.encrypt(body if isinstance(body, bytes) else json.dumps(body).encode()))
              for kind, rid, body in rows]
    with closing(_connect()) as con, con:
        con.executemany("INSERT OR REPLACE INTO records VALUES (?, ?, ?, ?)", packed)


def get_bytes(owner: str, kind: str, record_id: str) -> bytes | None:
    with closing(_connect()) as con:
        row = con.execute("SELECT body FROM records WHERE kind=? AND id=? AND owner=?",
                          (kind, record_id, owner)).fetchone()
    return _fernet().decrypt(row[0]) if row else None


def get(owner: str, kind: str, record_id: str) -> dict | None:
    raw = get_bytes(owner, kind, record_id)
    return json.loads(raw) if raw is not None else None


def all_of(owner: str, kind: str) -> list[dict]:
    with closing(_connect()) as con:
        rows = con.execute("SELECT body FROM records WHERE kind=? AND owner=?", (kind, owner)).fetchall()
    f = _fernet()
    return [json.loads(f.decrypt(r[0])) for r in rows]


def delete(owner: str, keys: list[tuple[str, str]]) -> None:
    with closing(_connect()) as con, con:
        con.executemany("DELETE FROM records WHERE kind=? AND id=? AND owner=?", [(k, i, owner) for k, i in keys])


def delete_patient(owner: str) -> None:
    with closing(_connect()) as con, con:
        con.execute("DELETE FROM records WHERE owner=?", (owner,))
        con.execute("DELETE FROM patients WHERE id=?", (owner,))
