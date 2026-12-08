# -*- coding: utf-8 -*-
"""pvlamin-05 真空→固化→EL 门闩验收夹具。"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


class Lab:
    def __init__(self, db, cures, els, gate, lamin, policy):
        self.db = db
        self.cures = cures
        self.els = els
        self.gate = gate
        self.lamin = lamin
        self.policy = policy

    # ---- 造数 ----
    def add_vacuum(self, vac_no, batch_no, mbar, status="已完成"):
        now = self.db.now_iso()
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO vacuum_segment(vac_no,batch_no,mbar,status,note,actor,created_at,updated_at)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (vac_no, batch_no, float(mbar), status, "", "fixture", now, now),
            )
            conn.commit()

    def add_cure(self, zone_no, batch_no, hold_c=150.0, status="已完成"):
        now = self.db.now_iso()
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO cure_zone(zone_no,batch_no,hold_c,status,note,actor,created_at,updated_at)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (zone_no, batch_no, float(hold_c), status, "", "fixture", now, now),
            )
            conn.commit()

    def count(self, table, where="", params=()):
        q = f"SELECT COUNT(*) AS c FROM {table}"
        if where:
            q += " WHERE " + where
        with self.db.connect() as conn:
            return int(conn.execute(q, params).fetchone()["c"])


@pytest.fixture()
def lab(tmp_path, monkeypatch):
    monkeypatch.setenv("PVLAMIN_DATA", str(tmp_path))
    monkeypatch.setenv("LAB_FRONTEND", str(FRONTEND))
    if str(BACKEND) not in sys.path:
        sys.path.insert(0, str(BACKEND))

    import db
    import auth
    import seed

    importlib.reload(db)
    importlib.reload(auth)
    importlib.reload(seed)
    db.ensure_db()
    auth.ensure_users()

    import services
    import services.policy as policy
    import services.vacure_gate as gate
    import services.cures_svc as cures
    import services.els_svc as els
    import services.lamin_gate as lamin

    importlib.reload(services)
    for mod in (policy, gate, cures, els, lamin):
        importlib.reload(mod)

    return Lab(db, cures, els, gate, lamin, policy)
