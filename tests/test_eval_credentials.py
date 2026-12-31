"""Eval harness credentials: API key or Workload Identity Federation, one client per run."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval_harness import client

RULE = {"ANTHROPIC_FEDERATION_RULE_ID": "fdrl_x", "ANTHROPIC_ORGANIZATION_ID": "org"}


def available(**env):
    with patch.dict(os.environ, env, clear=True):
        return client.available()


def run():
    assert not available()
    assert available(ANTHROPIC_API_KEY="k")
    assert not available(ANTHROPIC_API_KEY="")
    assert available(**RULE, ANTHROPIC_IDENTITY_TOKEN_FILE="/tmp/jwt")
    assert available(**RULE, ANTHROPIC_IDENTITY_TOKEN="jwt")
    assert not available(**RULE)
    for missing in RULE:
        partial = {k: v for k, v in RULE.items() if k != missing}
        assert not available(**partial, ANTHROPIC_IDENTITY_TOKEN="jwt"), missing

    # A second client would exchange the same single-use identity token again.
    created = []

    class Anthropic:
        def __init__(self):
            created.append(self)
            reply = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text='{"ok": true}')])
            self.messages = SimpleNamespace(create=lambda **_: reply)

    client._client.cache_clear()
    try:
        with patch.dict(sys.modules, {"anthropic": SimpleNamespace(Anthropic=Anthropic)}):
            for _ in range(3):
                assert client._structured_call("s", "q", {}, client.MODEL) == {"ok": True}
    finally:
        client._client.cache_clear()
    assert len(created) == 1
    print("test_eval_credentials: OK")


if __name__ == "__main__":
    run()
