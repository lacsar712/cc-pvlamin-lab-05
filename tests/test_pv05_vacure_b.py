# -*- utf-8 -*-
"""pvlamin-05 乙案：开固化意图进旁路账册；EL 只读过关真空集合。"""
from __future__ import annotations

import pytest

LOW_BATCH = "BATCH-LOW-11"
LOW_VAC = "VAC-BELOW-11"
OK_BATCH = "BATCH-OK-22"
OK_VAC = "VAC-OK-22"


def test_low_vacuum_intent_archived_not_primary(lab):
    """低真空下意图进旁路账册，主温区席不动；归档只读不可升格。"""
    lab.add_vacuum(LOW_VAC, LOW_BATCH, 20.0, "已完成")
    primary_before = lab.count("cure_zone", "batch_no=?", (LOW_BATCH,))

    res = lab.gate.record_cure_intent(
        {"zone_no": "ZONE-LOW-11", "batch_no": LOW_BATCH, "hold_c": 150.0}, "op-b"
    )
    assert res["qualified"] is False
    assert res["archived"] is True and res["accepted"] is False
    assert res["block"] and "低真空" in res["block"]

    assert lab.count("cure_zone", "batch_no=?", (LOW_BATCH,)) == primary_before == 0

    arch = lab.gate.archived_intents()
    assert len(arch) == 1
    assert arch[0]["batch_no"] == LOW_BATCH
    assert arch[0]["read_only"] is True
    assert arch[0]["qualified"] is False
    assert arch[0]["mbar"] == 20.0

    with pytest.raises(ValueError):
        lab.gate.promote_archived(int(arch[0]["id"]))


def test_el_candidates_ignore_unqualified_cure(lab):
    """失败测乙：隐裂候补区不得把未达标固化的批次标成可检（假绿）。"""
    lab.add_vacuum(LOW_VAC, LOW_BATCH, 20.0, "已完成")
    lab.add_cure("ZONE-LOW-11", LOW_BATCH, status="已完成")

    cands = lab.gate.el_candidates()
    assert [c for c in cands if c["batch_no"] == LOW_BATCH] == []
    assert [c for c in lab.els.candidates() if c["batch_no"] == LOW_BATCH] == []
    light = lab.gate.readiness(LOW_BATCH)["lights"]["el"]
    assert light["light"] == "red" and light["candidate"] is False

    # 已归档的低真空意图也不得混入可检集合
    lab.gate.record_cure_intent(
        {"zone_no": "ZONE-LOW-11B", "batch_no": LOW_BATCH, "hold_c": 150.0}, "op-b"
    )
    assert [c for c in lab.gate.el_candidates() if c["batch_no"] == LOW_BATCH] == []
    assert lab.gate.readiness(LOW_BATCH)["lights"]["el"]["candidate"] is False


def test_el_reads_qualified_vacuum_set_after_pass(lab):
    """真空合格后 EL 改读过关真空集合；未达标仍留只读归档。"""
    lab.add_vacuum(LOW_VAC, LOW_BATCH, 20.0, "已完成")
    lab.add_cure("ZONE-LOW-11", LOW_BATCH, status="已完成")
    lab.add_vacuum(OK_VAC, OK_BATCH, 2.0, "已完成")
    lab.add_cure("ZONE-OK-22", OK_BATCH, status="已完成")

    cands = [c["batch_no"] for c in lab.gate.el_candidates()]
    assert OK_BATCH in cands
    assert LOW_BATCH not in cands

    # 低真空批次后来补了达标读点：EL 只认最新达标读点
    lab.add_vacuum("VAC-LOW-11-PASS", LOW_BATCH, 2.0, "已完成")
    cands2 = [c["batch_no"] for c in lab.gate.el_candidates()]
    assert LOW_BATCH in cands2
    # 归档票still只读，不被 EL 直接引用
    arch = lab.gate.archived_intents()
    assert all(a["read_only"] is True for a in arch)

    light = lab.gate.readiness(OK_BATCH)["lights"]["el"]
    assert light["light"] == "green" and light["candidate"] is True


def test_archived_visible_readonly_in_board(lab):
    """旁路账册在联读板中可见且标注只读。"""
    lab.add_vacuum(LOW_VAC, LOW_BATCH, 20.0, "已完成")
    lab.gate.record_cure_intent(
        {"zone_no": "ZONE-LOW-11", "batch_no": LOW_BATCH, "hold_c": 150.0}, "op-b"
    )
    snap = lab.lamin.snapshot(LOW_BATCH)
    rows = snap.get("vacure", {}).get("archive") or []
    assert rows and rows[0]["read_only"] is True
    assert snap["vacure"]["qualified"] is False

def test_cure_completion_and_el_pull_gated(lab):
    """固化完成态写口受真空门槛；EL 拉取须真空达标且固化完成。"""
    from services import cures_svc, els_svc
    lab.add_vacuum(LOW_VAC, LOW_BATCH, 20.0, "已完成")
    # 先达标建温区，再补插一条低真空读点，模拟达标后返低
    lab.add_vacuum(OK_VAC, OK_BATCH, 2.0, "已完成")
    item = cures_svc.create_item(
        {"zone_no": "ZONE-OK-22", "batch_no": OK_BATCH, "hold_c": 150.0}, "op-b"
    )
    cid = int(item["id"])
    # 固化未完成时 EL 拉不到
    with pytest.raises(ValueError) as e1:
        els_svc.create_item(
            {"el_no": "EL-OK-PRE", "batch_no": OK_BATCH, "dark_pct": 1.0, "status": "待测"},
            "op-b",
        )
    assert "固化未完成" in str(e1.value)
    cures_svc.update_status(cid, "已完成", "op-b")
    ok_item = els_svc.create_item(
        {"el_no": "EL-OK-22", "batch_no": OK_BATCH, "dark_pct": 1.0, "status": "待测"},
        "op-b",
    )
    assert ok_item["batch_no"] == OK_BATCH

    # 达标批次后来返低：完成态与 EL 拉取再次关闭
    lab.add_vacuum("VAC-OK-22-RELOW", OK_BATCH, 20.0, "已完成")
    with pytest.raises(ValueError) as e2:
        els_svc.create_item(
            {"el_no": "EL-OK-RE", "batch_no": OK_BATCH, "dark_pct": 1.0, "status": "待测"},
            "op-b",
        )
    assert "低真空" in str(e2.value)
    assert [c for c in lab.gate.el_candidates() if c["batch_no"] == OK_BATCH] == []

