# -*- coding: utf-8 -*-
"""pvlamin-05 甲案：低真空态整笔拒写温区主边 + 真空血缘边同写零增。"""
from __future__ import annotations

import pytest

LOW_BATCH = "BATCH-LOW-11"
LOW_VAC = "VAC-BELOW-11"
OK_BATCH = "BATCH-OK-22"
OK_VAC = "VAC-OK-22"


def _lights(lab, batch_no):
    return lab.gate.readiness(batch_no)["lights"]


def test_vac_below_11_reproduced_and_blocks(lab):
    """夹具 VAC-BELOW-11：低真空读点先挂红，并禁止预排。"""
    lab.add_vacuum(LOW_VAC, LOW_BATCH, 20.0, "已完成")
    ev = lab.gate.vacuum_evidence(LOW_BATCH)
    assert ev["qualified"] is False, "低真空不得判达标"
    assert ev["light"] == "red"
    assert ev["block"], "阻挡文案必须挂在真空读点详情"
    assert "低真空" in ev["block"] and "mbar" in ev["block"]

    ready = lab.gate.readiness(LOW_BATCH)
    assert ready["qualified"] is False and ready["blocked"] is True
    assert ready["messages"], "联读须给出阻挡文案"

    # 抽检水线 / 固化温区席 / EL 依赖候补 / 边框预排一并不给绿灯
    light = _lights(lab, LOW_BATCH)
    assert light["vacuum"]["light"] == "red"
    assert light["sampling"]["light"] == "red"
    assert light["cure"]["light"] == "red"
    assert light["el"]["light"] == "red" and light["el"]["candidate"] is False
    assert light["frame"]["light"] == "red" and light["frame"]["allow_pre"] is False


def test_below_vacuum_rejects_whole_cure_write(lab):
    """甲案：温区主边与真空达标血缘边同写零增；低真空态不被误抬。"""
    lab.add_vacuum(LOW_VAC, LOW_BATCH, 20.0, "已完成")
    cure_before = lab.count("cure_zone", "batch_no=?", (LOW_BATCH,))
    link_before = lab.count("cure_vac_link", "batch_no=?", (LOW_BATCH,))

    with pytest.raises(ValueError) as ei:
        lab.cures.create_item(
            {"zone_no": "ZONE-LOW-11", "batch_no": LOW_BATCH, "hold_c": 150.0},
            "op-a",
        )
    assert "低真空" in str(ei.value) or "真空未达标" in str(ei.value)

    assert lab.count("cure_zone", "batch_no=?", (LOW_BATCH,)) == cure_before == 0
    assert lab.count("cure_vac_link", "batch_no=?", (LOW_BATCH,)) == link_before == 0

    # 拒写后真空读点原样，不得被抬成达标
    ev = lab.gate.vacuum_evidence(LOW_BATCH)
    assert ev["qualified"] is False
    assert ev["mbar"] == 20.0
    assert ev["status"] == "已完成"

    # 正式表无新行：工序汇总与联读口径一致
    assert lab.cures.summarize()["total"] == 0
    snap = lab.lamin.snapshot(LOW_BATCH)
    assert snap["vacure"]["qualified"] is False
    vacure_checks = [c for c in snap["readiness"]["checks"] if c.get("scope") == "vacure"]
    assert vacure_checks and all(not c["ok"] for c in vacure_checks)


def test_qualified_vacuum_accepts_and_writes_lineage(lab):
    """达标真空：温区主边与血缘边同写，一条真空段对应一条温区。"""
    lab.add_vacuum(OK_VAC, OK_BATCH, 2.0, "已完成")
    ev = lab.gate.vacuum_evidence(OK_BATCH)
    assert ev["qualified"] is True and ev["light"] == "green"
    assert ev["block"] == ""

    item = lab.cures.create_item(
        {"zone_no": "ZONE-OK-22", "batch_no": OK_BATCH, "hold_c": 150.0}, "op-a"
    )
    assert item["batch_no"] == OK_BATCH
    assert lab.count("cure_zone", "batch_no=?", (OK_BATCH,)) == 1
    links = [r for r in lab.gate.lineage_for(OK_BATCH)]
    assert len(links) == 1
    assert links[0]["batch_no"] == OK_BATCH and links[0]["mbar"] == 2.0
    assert links[0]["limit_mbar"] == lab.gate.VACUUM_MBAR_LIMIT


def test_policy_top_bar_exposes_vacuum_threshold(lab):
    """固化策略顶栏要能读到真空门槛与关闭语。"""
    bundle = lab.policy.policy_bundle()
    gate = bundle.get("vacure_gate") or {}
    assert gate.get("mbar_limit") == lab.gate.VACUUM_MBAR_LIMIT
    assert "禁止" in str(gate.get("rule") or "")

def test_low_vacuum_readpoint_detail_carries_block(lab):
    """阻挡文案挂在真空读点详情：低真空读点自身即带关闭语。"""
    from services import vacuums_svc
    vi = vacuums_svc.create_item(
        {"vac_no": "VAC-BELOW-11", "batch_no": LOW_BATCH, "mbar": 20.0, "status": "已完成"},
        "op-a",
    )
    assert "低真空" in vi["note"] and "mbar" in vi["note"]
    ev = lab.gate.vacuum_evidence(LOW_BATCH)
    assert ev["block"] in vi["note"]


def test_els_and_frames_write_guards(lab):
    """隐裂检测席拉不到集合、边框禁止预排，写口一致拒绝。"""
    from services import els_svc, frames_svc
    lab.add_vacuum(LOW_VAC, LOW_BATCH, 20.0, "已完成")
    with pytest.raises(ValueError) as ei:
        els_svc.create_item(
            {"el_no": "EL-LOW-11", "batch_no": LOW_BATCH, "dark_pct": 1.0, "status": "待测"},
            "op-a",
        )
    assert "真空" in str(ei.value)
    with pytest.raises(ValueError) as ef:
        frames_svc.create_item(
            {"frame_no": "FR-LOW-11", "batch_no": LOW_BATCH, "seal_mm": 1.0, "status": "未封"},
            "op-a",
        )
    assert "预排" in str(ef.value)

