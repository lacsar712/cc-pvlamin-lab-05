# -*- coding: utf-8 -*-
"""真空 → 固化 → 隐裂（EL）依赖门闩 · 光伏层压台。

- 真空读点 mbar <= VACUUM_MBAR_LIMIT 方为达标；未达标时固化温区写口关闭。
- 甲案：低真空态整笔拒写 — 温区主边与真空达标血缘边同写零增。
- 乙案：开固化意图入旁路账册（只读归档），主温区席不动；真空合格后 EL 改读过关集合。
- 争用：同一批次并发开固化仅一笔成功（温区主边与血缘边同事务落账）。
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from db import audit, connect, now_iso
from services.policy import transition_note, validate_status

# 真空达标门槛：表压 mbar <= 该值视为达标（越低越好）。
VACUUM_MBAR_LIMIT = 5.0

LOW_VAC_MSG = "低真空未达标（mbar={mbar} > 门槛{limit}），固化温区写口关闭"
NO_VAC_MSG = "本批无真空读点，真空未达标，固化温区写口关闭"


def _latest_vacuum(conn, batch_no: str):
    return conn.execute(
        "SELECT * FROM vacuum_segment WHERE batch_no=? ORDER BY id DESC LIMIT 1",
        (batch_no,),
    ).fetchone()


def vacuum_evidence(batch_no: str, conn=None) -> dict[str, Any]:
    """读最新真空读点并判定是否达标；阻挡文案挂在真空读点详情。"""
    own = conn is None
    if own:
        conn = connect()
    try:
        row = _latest_vacuum(conn, batch_no)
    finally:
        if own:
            conn.close()
    if not row:
        return {
            "batch_no": batch_no,
            "vac_no": None,
            "mbar": None,
            "limit": VACUUM_MBAR_LIMIT,
            "qualified": False,
            "light": "red",
            "status": None,
            "block": NO_VAC_MSG.format(limit=VACUUM_MBAR_LIMIT),
            "detail": NO_VAC_MSG.format(limit=VACUUM_MBAR_LIMIT),
        }
    mbar = float(row["mbar"])
    qualified = mbar <= VACUUM_MBAR_LIMIT
    if qualified:
        block = ""
        detail = f"真空达标：mbar={mbar} <= 门槛{VACUUM_MBAR_LIMIT}"
    else:
        block = LOW_VAC_MSG.format(mbar=mbar, limit=VACUUM_MBAR_LIMIT)
        detail = block
    return {
        "batch_no": batch_no,
        "vac_no": row["vac_no"],
        "mbar": mbar,
        "limit": VACUUM_MBAR_LIMIT,
        "qualified": qualified,
        "light": "green" if qualified else "red",
        "status": row["status"],
        "block": block,
        "detail": detail,
    }


def readiness(batch_no: str) -> dict[str, Any]:
    """抽检水线 / 固化温区席 / EL 依赖候补 / 边框预排 一致性灯。"""
    ev = vacuum_evidence(batch_no)
    qualified = bool(ev["qualified"])
    green = "green" if qualified else "red"
    messages = [ev["block"]] if ev["block"] else []
    if not qualified:
        messages.append("真空指标未达标：固化温区席灰、隐裂检测席不可拉取、边框禁止预排")
    return {
        "batch_no": batch_no,
        "qualified": qualified,
        "blocked": not qualified,
        "block": ev["block"],
        "lights": {
            "vacuum": {"light": green, "detail": ev["detail"], "block": ev["block"]},
            "sampling": {"light": green, "detail": ev["detail"], "block": ev["block"]},
            "cure": {"light": green, "detail": ev["detail"], "block": ev["block"]},
            "el": {"light": green, "candidate": qualified, "block": ev["block"]},
            "frame": {"light": green, "allow_pre": qualified, "block": ev["block"]},
        },
        "messages": messages,
    }


def el_candidates() -> list[dict[str, Any]]:
    """EL 只读过关真空集合：固化已完成的批次且该批最新真空读点达标。"""
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM cure_zone WHERE status='已完成' ORDER BY id DESC"
        ).fetchall()
        out = []
        for r in rows:
            vac = _latest_vacuum(conn, r["batch_no"])
            mbar = float(vac["mbar"]) if vac else None
            ok = mbar is not None and mbar <= VACUUM_MBAR_LIMIT
            if ok:
                out.append({"batch_no": r["batch_no"], "zone_no": r["zone_no"], "mbar": mbar})
    return out


def _archive_intent(conn, batch_no: str, payload: dict[str, Any], actor: str, ev: dict[str, Any]) -> int:
    now = now_iso()
    cur = conn.execute(
        "INSERT INTO cure_intent_archive(zone_no,batch_no,hold_c,qualified,read_only,reason,block,mbar,limit_mbar,actor,payload,created_at)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            str(payload.get("zone_no") or ""),
            batch_no,
            float(payload.get("hold_c") or 0),
            1 if ev["qualified"] else 0,
            1,
            "真空未达标" if not ev["qualified"] else "开固化意图",
            ev["block"],
            ev["mbar"],
            VACUUM_MBAR_LIMIT,
            actor or "system",
            json.dumps(payload, ensure_ascii=False),
            now,
        ),
    )
    return int(cur.lastrowid)


def record_cure_intent(payload: dict[str, Any], actor: str) -> dict[str, Any]:
    """开固化意图：达标则写温区主边 + 血缘边（同事务、单笔胜出）；未达标入旁路账册。"""
    data = dict(payload or {})
    batch_no = str(data.get("batch_no") or "").strip()
    if not batch_no:
        raise ValueError("batch_no不能为空")
    zone_no = str(data.get("zone_no") or "").strip()
    if not zone_no:
        raise ValueError("zone_no不能为空")
    hold_c = float(data.get("hold_c") or 0)

    with connect() as conn:
        # 写锁串行化：同批并发开固化仅一笔成功。
        conn.execute("BEGIN IMMEDIATE")
        ev = vacuum_evidence(batch_no, conn)
        if not ev["qualified"]:
            try:
                arch_id = _archive_intent(conn, batch_no, data, actor, ev)
            except Exception:
                conn.rollback()
                raise ValueError("旁路账册归档失败，低真空开固化被拒")
            conn.commit()
            audit(
                "cure_intent_archive", arch_id, "archive",
                f"低真空开固化意图入只读归档: {ev['block']}", actor,
            )
            return {
                "ok": False,
                "accepted": False,
                "archived": True,
                "qualified": False,
                "archive_id": arch_id,
                "block": ev["block"],
                "mbar": ev["mbar"],
            }

        # 争用：同批已有温区主边则拒绝（应用层判定 + 库级唯一索引兜底）。
        status = str(data.get("status") or "升温中")
        validate_status("cure_zone", status)
        now = now_iso()
        try:
            cur = conn.execute(
                "INSERT INTO cure_zone(zone_no,batch_no,hold_c,status,note,actor,created_at,updated_at)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (zone_no, batch_no, hold_c, status, str(data.get("note") or ""),
                 actor or "system", now, now),
            )
            cure_id = int(cur.lastrowid)
            conn.execute(
                "INSERT INTO cure_vac_link(zone_no,batch_no,cure_id,vac_no,mbar,limit_mbar,actor,created_at)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (zone_no, batch_no, cure_id, ev["vac_no"], ev["mbar"], VACUUM_MBAR_LIMIT,
                 actor or "system", now),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            raise ValueError("该批次已开固化（争用），重复开固化被拒")
    audit("cure_zone", cure_id, "create", transition_note("cure_zone", "", status), actor)
    audit("cure_vac_link", cure_id, "create",
          f"真空达标血缘边: {ev['vac_no']} mbar={ev['mbar']} <= {VACUUM_MBAR_LIMIT}", actor)
    return {
        "ok": True,
        "accepted": True,
        "archived": False,
        "qualified": True,
        "cure_id": cure_id,
        "vac_no": ev["vac_no"],
        "mbar": ev["mbar"],
        "block": "",
    }


def lineage_for(batch_no: str) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM cure_vac_link WHERE batch_no=? ORDER BY id", (batch_no,)
        ).fetchall()
    return [dict(r) for r in rows]


def archived_intents() -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM cure_intent_archive ORDER BY id DESC"
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["read_only"] = bool(d.get("read_only"))
        d["qualified"] = bool(d.get("qualified"))
        out.append(d)
    return out


def reconcile() -> dict[str, Any]:
    """跨表双写联查：温区主边逐行须有达标真空血缘边，账实同源。"""
    with connect() as conn:
        zones = conn.execute("SELECT * FROM cure_zone ORDER BY id").fetchall()
        links = conn.execute("SELECT * FROM cure_vac_link ORDER BY id").fetchall()
        link_ids = {int(l["cure_id"]) for l in links}
        missing, mismatched = [], []
        for z in zones:
            zid = int(z["id"])
            if zid not in link_ids:
                missing.append(zid)
                continue
            for l in links:
                if int(l["cure_id"]) == zid:
                    if str(l["batch_no"]) != str(z["batch_no"]) or float(l["mbar"]) > VACUUM_MBAR_LIMIT:
                        mismatched.append(zid)
                    break
        orphan_links = [int(l["cure_id"]) for l in links if int(l["cure_id"]) not in {int(z["id"]) for z in zones}]
    ok = not missing and not mismatched and not orphan_links
    return {
        "ok": ok,
        "cure_rows": len(zones),
        "link_rows": len(links),
        "missing_link": missing,
        "mismatched": mismatched,
        "orphan_link": orphan_links,
        "detail": "账实同源" if ok else "跨表双写不一致",
    }


def promote_archived(archive_id: int) -> dict[str, Any]:
    """只读归档不可升格进主固化读轨。"""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM cure_intent_archive WHERE id=?", (archive_id,)
        ).fetchone()
    if not row:
        raise ValueError("归档记录不存在")
    raise ValueError("旁路账册为只读归档，不得升格进固化读轨；请在真空达标后重新开固化")
