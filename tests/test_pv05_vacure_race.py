# -*- utf-8 -*-
"""pvlamin-05 争用：同批两操作员并发开固化，仅一笔成功。"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

RACE_BATCH = "BATCH-RACE-33"
RACE_VAC = "VAC-RACE-33"
LOW_BATCH = "BATCH-LOW-11"
LOW_VAC = "VAC-BELOW-11"


def _attempt(lab, i):
    try:
        res = lab.gate.record_cure_intent(
            {"zone_no": f"ZONE-RACE-{i}", "batch_no": RACE_BATCH, "hold_c": 150.0},
            f"op-{i}",
        )
        return ("ok", res)
    except ValueError as e:
        return ("err", str(e))


def test_double_concurrent_open_only_one_wins(lab):
    lab.add_vacuum(RACE_VAC, RACE_BATCH, 2.0, "已完成")

    with ThreadPoolExecutor(max_workers=2) as ex:
        results = list(ex.map(lambda i: _attempt(lab, i), [0, 1]))

    ok = [r for r in results if r[0] == "ok"]
    err = [r for r in results if r[0] == "err"]
    assert len(ok) == 1, f"并发开固化仅一笔成功，实得 {len(ok)}: {results}"
    assert len(err) == 1
    assert lab.count("cure_zone", "batch_no=?", (RACE_BATCH,)) == 1
    assert lab.count("cure_vac_link", "batch_no=?", (RACE_BATCH,)) == 1
    assert "已开" in err[0][1] or "争用" in err[0][1] or "重复" in err[0][1]


def test_concurrent_direct_cure_create_single_row(lab):
    lab.add_vacuum("VAC-RACE-44", "BATCH-RACE-44", 2.0, "已完成")

    def direct(i):
        try:
            lab.cures.create_item(
                {"zone_no": f"ZONE-D-{i}", "batch_no": "BATCH-RACE-44", "hold_c": 150.0},
                f"op-{i}",
            )
            return "ok"
        except ValueError:
            return "err"

    with ThreadPoolExecutor(max_workers=2) as ex:
        out = list(ex.map(direct, [0, 1]))
    assert out.count("ok") == 1, f"双并发落温区: {out}"
    assert lab.count("cure_zone", "batch_no=?", ("BATCH-RACE-44",)) == 1


def test_concurrent_low_vacuum_writes_land_zero(lab):
    lab.add_vacuum(LOW_VAC, LOW_BATCH, 20.0, "已完成")

    def direct(i):
        try:
            lab.cures.create_item(
                {"zone_no": f"ZONE-L-{i}", "batch_no": LOW_BATCH, "hold_c": 150.0},
                f"op-{i}",
            )
            return "ok"
        except ValueError:
            return "err"

    with ThreadPoolExecutor(max_workers=2) as ex:
        out = list(ex.map(direct, [0, 1]))
    assert out.count("ok") == 0, f"低真空并发不得落温区: {out}"
    assert lab.count("cure_zone", "batch_no=?", (LOW_BATCH,)) == 0
    assert lab.count("cure_vac_link", "batch_no=?", (LOW_BATCH,)) == 0
