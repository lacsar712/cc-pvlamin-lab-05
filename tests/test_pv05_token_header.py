# -*- utf-8 -*-
"""pvlamin-05：前端头令牌认证回归（falcon 把头名规范成大写）。"""
from __future__ import annotations


class _H:
    def __init__(self, mapping):
        self._m = mapping

    def get(self, k, d=None):
        return self._m.get(k, d)

    def items(self):
        return self._m.items()


class _Req:
    def __init__(self, headers):
        self.cookies = {}
        self.headers = _H(headers)


def test_uppercase_header_token_resolves(lab):
    import auth
    from session_util import current_user
    token = auth.login("dispatcher", "pvlamin")
    for key in ("X-Pvlamin-Token", "x-pvlamin-token", "X-PVLAMIN-TOKEN"):
        u = current_user(_Req({key: token}))
        assert u and u["username"] == "dispatcher", key


def test_missing_token_is_anonymous(lab):
    from session_util import current_user
    assert current_user(_Req({})) is None
