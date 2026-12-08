# -*- coding: utf-8 -*-
"""pvlamin-05 · 真空→固化→EL 依赖门闩回归。

- test_pv05_vacure_a.py  甲案：低真空整笔拒写；温区主边与真空血缘边同写零增。
- test_pv05_vacure_b.py  乙案：开固化意图入只读旁路账册；EL 只读过关真空集合。
- test_pv05_vacure_race.py 争用：同批并发开固化仅一笔成功。

夹具 VAC-BELOW-11（mbar=20 > 门槛 5）必须复现低真空偷固化挂红；
门闩模块 backend/services/vacure_gate.py 为唯一门槛源。
"""
