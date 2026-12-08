# -*- coding: utf-8 -*-
"""联读门闩 · 光伏层压台。"""
from __future__ import annotations
from typing import Any
from db import connect


def snapshot(ref: str = "") -> dict[str, Any]:
    with connect() as conn:
        packs = {
        "glasses": conn.execute("SELECT * FROM glass_inbound ORDER BY id DESC LIMIT 8").fetchall(),
        "strings": conn.execute("SELECT * FROM string_layout ORDER BY id DESC LIMIT 8").fetchall(),
        "batches": conn.execute("SELECT * FROM lamin_batch ORDER BY id DESC LIMIT 8").fetchall(),
        "vacuums": conn.execute("SELECT * FROM vacuum_segment ORDER BY id DESC LIMIT 8").fetchall(),
        "cures": conn.execute("SELECT * FROM cure_zone ORDER BY id DESC LIMIT 8").fetchall(),
        "els": conn.execute("SELECT * FROM el_inspect ORDER BY id DESC LIMIT 8").fetchall(),
        "frames": conn.execute("SELECT * FROM frame_pack ORDER BY id DESC LIMIT 8").fetchall(),
        "certs": conn.execute("SELECT * FROM lamin_cert ORDER BY id DESC LIMIT 8").fetchall(),
        }
    out = {k: [dict(r) for r in rows] for k, rows in packs.items()}
    checks = []
    for k, rows in out.items():
        ok = bool(rows)
        checks.append({
            "title": k,
            "ok": ok,
            "detail": ("已有记录" if ok else "尚无记录") + (f" · 引用={ref}" if ref else ""),
        })
    from services.rules import rules_bundle
    from services.vacure_gate import archived_intents, lineage_for, readiness as vacure_ready, reconcile
    vacure = vacure_ready(ref) if ref else None
    if vacure is not None:
        for name, light in vacure["lights"].items():
            ok = light.get("light") == "green"
            checks.append({
                "title": name,
                "scope": "vacure",
                "ok": ok,
                "detail": light.get("detail") or light.get("block") or "",
            })
    return {
        "ref": ref,
        "pages": out,
        "vacure": {
            "batch_no": ref,
            "qualified": bool(vacure["qualified"]) if vacure else None,
            "block": vacure["block"] if vacure else "",
            "lights": vacure["lights"] if vacure else {},
            "lineage": lineage_for(ref) if ref else [],
            "ledger": reconcile(),
            "archive": [a for a in archived_intents() if a["batch_no"] == ref] if ref else [],
        },
        "rules": rules_bundle(),
        "readiness": {
            "summary_zh": "联读齐套概览（真空门闩已接）",
            "checks": checks,
        },
    }


def triage() -> dict[str, Any]:
    items = []
    snap = snapshot()
    for c in snap["readiness"]["checks"]:
        if not c["ok"]:
            items.append({"kind": "缺册", "ref": c["title"], "text": c["detail"]})
    from services.vacure_gate import reconcile as _vacure_reconcile
    _led = _vacure_reconcile()
    if not _led["ok"]:
        items.append({"kind": "账实不符", "ref": "vacure", "text": _led["detail"]})
    from services.rules import all_rule_entries
    for e in all_rule_entries():
        if e.get("status") in {"草稿", "试硫", "试排", "试压", "试灰", "试酸", "失败"}:
            items.append({"kind": "规则提示", "ref": e["slug"], "text": e["hint"]})
    return {"count": len(items), "items": items}


def board() -> dict[str, Any]:
    t = triage()
    from services.rules import rules_bundle
    return {"title": '光伏层压台', "triage": t, "chain": '玻璃到料 → 串焊排版 → 层压批 → 抽真空段 → 固化温区 → EL 检测 → 边框封装 → 出厂层压签', "rules": rules_bundle()}
