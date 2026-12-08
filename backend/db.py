# -*- coding: utf-8 -*-
from __future__ import annotations
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(os.environ.get("PVLAMIN_DATA") or "/data")
DB_PATH = DATA / "pvlamin.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS glass_inbound(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  glass_lot TEXT NOT NULL,
  vendor TEXT NOT NULL,
  thick_mm REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS string_layout(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  layout_no TEXT NOT NULL,
  glass_lot TEXT NOT NULL,
  cell_count REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS lamin_batch(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  batch_no TEXT NOT NULL,
  layout_no TEXT NOT NULL,
  stack_pcs REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS vacuum_segment(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  vac_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  mbar REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS cure_zone(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  zone_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  hold_c REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS el_inspect(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  el_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  dark_pct REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS frame_pack(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  frame_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  seal_mm REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS lamin_cert(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  cert_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  power_w REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password TEXT NOT NULL,
  role TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  table_name TEXT, row_id INTEGER, action TEXT, detail TEXT, actor TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS cure_vac_link(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  zone_no TEXT NOT NULL,
  batch_no TEXT NOT NULL,
  cure_id INTEGER NOT NULL,
  vac_no TEXT,
  mbar REAL NOT NULL,
  limit_mbar REAL NOT NULL,
  actor TEXT,
  created_at TEXT
);
CREATE TABLE IF NOT EXISTS cure_intent_archive(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  zone_no TEXT,
  batch_no TEXT NOT NULL,
  hold_c REAL,
  qualified INTEGER NOT NULL DEFAULT 0,
  read_only INTEGER NOT NULL DEFAULT 1,
  reason TEXT,
  block TEXT,
  mbar REAL,
  limit_mbar REAL,
  actor TEXT,
  payload TEXT,
  created_at TEXT
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    DATA.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        # 同批仅一条固化主边：并发开固化的库级兜底。
        try:
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS ux_cure_zone_batch ON cure_zone(batch_no)"
            )
        except sqlite3.OperationalError:
            # 旧库已有同批多行，保留历史，靠应用层 BEGIN IMMEDIATE 判重。
            pass
        conn.commit()


def audit(table: str, row_id: int, action: str, detail: str, actor: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO audit_log(table_name, row_id, action, detail, actor, created_at) VALUES (?,?,?,?,?,?)",
            (table, row_id, action, detail, actor, now_iso()),
        )
        conn.commit()
