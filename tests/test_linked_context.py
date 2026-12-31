"""A question that resolves outside its domain still gets the target's full context."""
import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from acf_fixtures import METHOD_BODY, context, domain, method, metric, seed, write
from eval_harness import run as harness
from eval_harness.adapters.acf import build_ncr
from eval_harness.ncr import NCR
from test_adversarial_review import append_event, approval, authority, git, save

GROSS, NET, REPEAT = "metric:market.gross_takings", "metric:market.net_takings", "method:repeat"


def heading(key):
    return f"# {key} (approval:"


def fixture(root):
    """sales is asked; market owns the target, which depends on a metric in ledger."""
    context(root)
    for name in ("market", "ledger"):
        domain(root, name)
        (root / f"domains/{name}/reference.md").write_text(f"{name} reference prose")
        (root / f"domains/{name}/context.md").write_text(f"{name} reasoning prose")
    write(root, "domains/sales/metrics/orders.yaml", metric())
    write(root, "domains/ledger/metrics/refunds.yaml", metric("refunds"))
    write(root, "domains/market/metrics/gross_takings.yaml", metric("gross_takings"))
    write(root, "domains/market/metrics/net_takings.yaml", metric("net_takings",
          expression={"measure": "metric(gross_takings) - metric(ledger.refunds)",
                      "allowed_dimensions": ["channel", "date"]}))
    write(root, "company/terms.yaml", {"terms": {"takings": {
        "choices": ["market.gross_takings", "market.net_takings"], "default": "market.net_takings",
        "reason": "Fictional: takings are counted after refunds."}}})
    write(root, "evals/seeds/takings.seed.yaml", seed(question="Takings by channel last month?"))


def run_seed(ncr, ir):
    """The context the harness really injects for one extracted IR."""
    contexts = []
    client = SimpleNamespace(judge=lambda *a: None, MAX_CONTEXT_CHARS=10**9, extract_ir=lambda *a, **k: {"ir": ir},
                             generate=lambda q, text, model: contexts.append(text) or "answer")
    with patch.object(harness, "client", client), contextlib.redirect_stdout(io.StringIO()):
        harness._eval_domain(ncr, "sales", "confirmed", "model")
    return next(c for c in contexts if c)


def run():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "repo"
        root.mkdir()
        fixture(root)
        for domains in (None, ["sales"]):   # all domains, then a restricted load
            ncr = build_ncr(root, domains, branch_test=True)
            base = ncr.context_for("sales", "related_only")
            assert "### takings" in base and heading(NET) not in base
            text = ncr.context_for("sales", "related_only", NET)
            for piece in (heading(NET), heading(GROSS), heading("metric:ledger.refunds"), "mandatory_filters",
                          "market reference prose", "ledger reference prose",
                          "market reasoning prose", "ledger reasoning prose"):
                assert text.count(piece) >= 1, piece
            assert text.count(heading(NET)) == 1
            # The target leads, so truncation cannot drop it before other definitions.
            assert text.index(heading(NET)) < text.index(heading("metric:sales.orders"))
            # Relations that skip reasoning still skip it.
            assert "market reasoning prose" not in ncr.context_for("sales", "equivalent", NET)
            # Only the needed target is added, and shared pieces are never repeated.
            assert heading(NET) not in ncr.context_for("sales", "related_only", GROSS)
            both = ncr.context_for("sales", "related_only", [GROSS, NET])
            assert both.count(heading(GROSS)) == 1 and both.count("market reference prose") == 1
            # In-domain, missing and unknown targets change nothing.
            for target in ("metric:sales.orders", "metric:none.such", None, []):
                assert ncr.context_for("sales", "related_only", target) == base

            # The real run path: named or term-selected metric, compound question, bare word.
            assert heading(NET) in run_seed(ncr, {"metric": "market.net_takings"})
            compound = run_seed(ncr, {"parts": [{"metric": "orders"}, {"metric": "market.gross_takings"}]})
            assert heading(GROSS) in compound
            bare = run_seed(ncr, {"metric": "takings"})
            assert "ambiguous" in bare and heading(NET) not in bare

        # A method in another domain brings its procedure as well as its metric.
        write(root, "methods/repeat.md", method(), METHOD_BODY)
        ncr = build_ncr(root, ["market"], branch_test=True)
        text = ncr.context_for("market", "equivalent", REPEAT)
        assert heading(REPEAT) in text and "Count canonical identities" in text and heading("metric:sales.orders") in text
        assert "Count canonical identities" not in ncr.context_for("market", "equivalent")

        # Branch tests label a blocked target instead of hiding it.
        write(root, "domains/market/metrics/gross_takings.yaml", metric("gross_takings", status="draft"))
        assert "Blocked: " in build_ncr(root, branch_test=True).context_for("sales", "equivalent", GROSS)

    # --- governed: blocked definitions, their prose and ineligible domains stay hidden
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "repo"
        root.mkdir()
        fixture(root)
        write(root, "domains/market/metrics/net_takings.yaml", metric("net_takings", status="draft"))
        domain(root, "paused")
        write(root, "domains/paused/metrics/visits.yaml", metric("visits"))
        path = root / "domains/paused/domain.yaml"
        path.write_text(path.read_text().replace("status: confirmed", "status: draft"))
        git(root, "init", "-q")
        events = append_event([], "approve", **approval(root, save(root)))
        with patch.dict(os.environ, {"ACF_BRANCH_TEST": "0"}), \
                patch("acf_runtime.governance.read_authority", side_effect=authority(events)):
            ncr = build_ncr(root)
            assert "paused" not in ncr.domains() and "sales" in ncr.domains()
            base = ncr.context_for("sales", "related_only")
            for hidden in (NET, "metric:paused.visits"):
                assert ncr.context_for("sales", "related_only", hidden) == base, hidden
            text = ncr.context_for("sales", "related_only", GROSS)
            assert heading(GROSS) in text and heading(NET) not in text
            assert "market reference prose" not in text and "market reasoning prose" not in text

    # Adapters that supply no linked context behave exactly as before.
    plain = NCR(context_components={"a": {"definitions": "D", "reference": "R"}})
    assert plain.context_for("a", "related_only", "metric:b.c") == "D\n\nR"
    print("test_linked_context: OK")


if __name__ == "__main__":
    run()
