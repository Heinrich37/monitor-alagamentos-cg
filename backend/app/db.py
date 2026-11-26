"""Camada SQLite (biblioteca padrão, sem ORM).

Horário: o backend registra `received_at` (UTC, ISO-8601) e `received_epoch`
(segundos desde 1970, com fração) no momento em que a leitura chega. O ESP32
NÃO tem relógio sincronizado; ele envia apenas `uptime_ms` (tempo desde o
boot) e `seq`. Para ordenar leituras usa-se:
    ORDER BY received_epoch, boot_session, seq
`received_epoch` dá a ordem cronológica no relógio do notebook; dentro da
mesma sessão de boot, `seq` desempata e permite detectar lacunas (seq
pulando) e duplicatas (mesmo device/boot_session/seq => UNIQUE).
"""
from __future__ import annotations

import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS trials (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    scenario    TEXT NOT NULL DEFAULT '',
    source      TEXT NOT NULL CHECK (source IN ('real','simulated')),
    notes       TEXT NOT NULL DEFAULT '',
    started_at  TEXT NOT NULL,
    started_epoch REAL NOT NULL,
    ended_at    TEXT,
    ended_epoch REAL
);
CREATE TABLE IF NOT EXISTS readings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id       TEXT NOT NULL,
    boot_session    TEXT NOT NULL,
    trial_id        TEXT REFERENCES trials(id),
    seq             INTEGER NOT NULL,
    uptime_ms       INTEGER NOT NULL,
    distance_mm     INTEGER,
    level_cm        REAL,
    rate_cm_min     REAL,              -- informada pelo dispositivo
    quality         TEXT NOT NULL,
    device_state    TEXT NOT NULL,     -- estado informado pelo dispositivo
    source          TEXT NOT NULL CHECK (source IN ('real','simulated')),
    firmware        TEXT,
    ref_distance_mm INTEGER,
    attention_cm    REAL,
    alert_cm        REAL,
    frames_ok       INTEGER,
    frames_bad      INTEGER,
    rssi            INTEGER,
    received_at     TEXT NOT NULL,     -- UTC ISO-8601 (relógio do servidor)
    received_epoch  REAL NOT NULL,
    server_state    TEXT NOT NULL,     -- classificação calculada no servidor
    server_rate_cm_min REAL,           -- velocidade calculada no servidor
    device_prob     REAL,              -- previsão feita no ESP32 (0-1)
    prealert        INTEGER,           -- pré-alerta indicado pelo ESP32
    eta_s           REAL,              -- tempo até o alerta pela tendência (ESP32)
    server_prob     REAL,              -- previsão recalculada no servidor (0-1)
    server_rule     INTEGER,           -- regra de tendência (não é IA) no servidor
    server_eta_s    REAL,              -- tempo até o alerta pela tendência (servidor)
    pings           TEXT,              -- medidas brutas do sensor (JSON, mm; 0 = sem eco)
    via             TEXT,              -- "usb" (ponte serial) ou "wifi"
    UNIQUE (device_id, boot_session, seq)
);
CREATE INDEX IF NOT EXISTS idx_readings_order ON readings (received_epoch, boot_session, seq);
CREATE INDEX IF NOT EXISTS idx_readings_device ON readings (device_id, received_epoch);
CREATE INDEX IF NOT EXISTS idx_readings_trial ON readings (trial_id);
"""

READING_COLUMNS = [
    "id", "device_id", "boot_session", "trial_id", "seq", "uptime_ms", "distance_mm",
    "level_cm", "rate_cm_min", "quality", "device_state", "source", "firmware",
    "ref_distance_mm", "attention_cm", "alert_cm", "frames_ok", "frames_bad", "rssi",
    "received_at", "received_epoch", "server_state", "server_rate_cm_min",
    "device_prob", "prealert", "eta_s", "server_prob", "server_rule", "server_eta_s",
    "pings", "via",
]

# Colunas acrescentadas depois da 1ª versão: bancos antigos são migrados
# automaticamente (ALTER TABLE ... ADD COLUMN), sem perder leituras.
_ADDED_COLUMNS = {"device_prob": "REAL", "prealert": "INTEGER", "eta_s": "REAL",
                  "server_prob": "REAL", "server_rule": "INTEGER", "server_eta_s": "REAL",
                  "pings": "TEXT", "via": "TEXT"}


def utc_now() -> tuple[str, float]:
    t = time.time()
    iso = datetime.fromtimestamp(t, tz=timezone.utc).isoformat(timespec="milliseconds")
    return iso, t


class Database:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.executescript(SCHEMA)
        have = {r["name"] for r in self._conn.execute("PRAGMA table_info(readings)")}
        for col, typ in _ADDED_COLUMNS.items():
            if col not in have:
                self._conn.execute(f"ALTER TABLE readings ADD COLUMN {col} {typ}")
        self._conn.commit()
        self.path = path

    def close(self):
        self._conn.close()

    # ---------------------------------------------------------------- trials
    def create_trial(self, name: str, scenario: str, source: str, notes: str) -> dict:
        tid = uuid.uuid4().hex[:12]
        iso, epoch = utc_now()
        with self._lock:
            # Só um ensaio aberto por origem: encerra o anterior da mesma origem.
            self._conn.execute(
                "UPDATE trials SET ended_at=?, ended_epoch=? WHERE source=? AND ended_at IS NULL",
                (iso, epoch, source))
            self._conn.execute(
                "INSERT INTO trials (id,name,scenario,source,notes,started_at,started_epoch) "
                "VALUES (?,?,?,?,?,?,?)", (tid, name, scenario, source, notes, iso, epoch))
            self._conn.commit()
        return self.get_trial(tid)

    def end_trial(self, tid: str) -> Optional[dict]:
        iso, epoch = utc_now()
        with self._lock:
            cur = self._conn.execute(
                "UPDATE trials SET ended_at=?, ended_epoch=? WHERE id=? AND ended_at IS NULL",
                (iso, epoch, tid))
            self._conn.commit()
            if cur.rowcount == 0:
                return None
        return self.get_trial(tid)

    def get_trial(self, tid: str) -> Optional[dict]:
        row = self._conn.execute(
            "SELECT t.*, (SELECT COUNT(*) FROM readings r WHERE r.trial_id=t.id) AS readings "
            "FROM trials t WHERE id=?", (tid,)).fetchone()
        return dict(row) if row else None

    def active_trial(self, source: str) -> Optional[dict]:
        row = self._conn.execute(
            "SELECT t.*, (SELECT COUNT(*) FROM readings r WHERE r.trial_id=t.id) AS readings "
            "FROM trials t WHERE source=? AND ended_at IS NULL ORDER BY started_epoch DESC LIMIT 1",
            (source,)).fetchone()
        return dict(row) if row else None

    def list_trials(self, limit: int = 200) -> list[dict]:
        rows = self._conn.execute(
            "SELECT t.*, (SELECT COUNT(*) FROM readings r WHERE r.trial_id=t.id) AS readings "
            "FROM trials t ORDER BY started_epoch DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    # -------------------------------------------------------------- readings
    def last_valid_reading(self, device_id: str, boot_session: str) -> Optional[dict]:
        row = self._conn.execute(
            "SELECT * FROM readings WHERE device_id=? AND boot_session=? AND quality='ok' "
            "ORDER BY received_epoch DESC, seq DESC LIMIT 1", (device_id, boot_session)).fetchone()
        return dict(row) if row else None

    def insert_reading(self, data: dict) -> tuple[Optional[int], bool]:
        """Insere a leitura. Retorna (id, inserted). inserted=False => duplicata."""
        cols = [c for c in READING_COLUMNS if c != "id"]
        placeholders = ",".join("?" for _ in cols)
        values = [int(v) if isinstance(v, bool) else v for v in (data.get(c) for c in cols)]
        with self._lock:
            try:
                cur = self._conn.execute(
                    f"INSERT INTO readings ({','.join(cols)}) VALUES ({placeholders})", values)
                self._conn.commit()
                return cur.lastrowid, True
            except sqlite3.IntegrityError:
                self._conn.rollback()
                return None, False

    def query_readings(self, device_id: Optional[str] = None, trial_id: Optional[str] = None,
                       source: Optional[str] = None, since_id: Optional[int] = None,
                       limit: int = 500, newest_first: bool = False) -> list[dict]:
        where, params = self._filters(device_id, trial_id, source)
        if since_id is not None:
            where.append("id > ?"); params.append(since_id)
        sql = "SELECT * FROM readings"
        if where:
            sql += " WHERE " + " AND ".join(where)
        if newest_first:
            sql += " ORDER BY received_epoch DESC, boot_session DESC, seq DESC LIMIT ?"
            params.append(limit)
            rows = self._conn.execute(sql, params).fetchall()
            return [dict(r) for r in reversed(rows)]
        sql += " ORDER BY received_epoch, boot_session, seq LIMIT ?"
        params.append(limit)
        return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def iter_readings(self, device_id=None, trial_id=None, source=None) -> Iterable[dict]:
        where, params = self._filters(device_id, trial_id, source)
        sql = "SELECT * FROM readings"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY received_epoch, boot_session, seq"
        for row in self._conn.execute(sql, params):
            yield dict(row)

    def latest_per_device(self) -> list[dict]:
        rows = self._conn.execute(
            "SELECT r.* FROM readings r JOIN ("
            "  SELECT device_id, MAX(id) AS mid FROM readings GROUP BY device_id"
            ") m ON m.mid = r.id ORDER BY r.device_id").fetchall()
        return [dict(r) for r in rows]

    def recent_window(self, device_id: str, since_epoch: float) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM readings WHERE device_id=? AND received_epoch>=? "
            "ORDER BY received_epoch, boot_session, seq", (device_id, since_epoch)).fetchall()
        return [dict(r) for r in rows]

    def trial_readings(self, trial_id: str) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM readings WHERE trial_id=? ORDER BY received_epoch, boot_session, seq",
            (trial_id,)).fetchall()
        return [dict(r) for r in rows]

    def counts(self) -> dict:
        row = self._conn.execute(
            "SELECT COUNT(*) AS total, "
            "SUM(CASE WHEN source='real' THEN 1 ELSE 0 END) AS real_n, "
            "SUM(CASE WHEN source='simulated' THEN 1 ELSE 0 END) AS sim_n FROM readings").fetchone()
        return {"total": row["total"] or 0, "real": row["real_n"] or 0, "simulated": row["sim_n"] or 0}

    @staticmethod
    def _filters(device_id, trial_id, source) -> tuple[list[str], list[Any]]:
        where, params = [], []
        if device_id:
            where.append("device_id = ?"); params.append(device_id)
        if trial_id:
            where.append("trial_id = ?"); params.append(trial_id)
        if source:
            where.append("source = ?"); params.append(source)
        return where, params
