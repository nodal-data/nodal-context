"""Contested terms: validation, readiness, impact and every reader's output."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for entry in (ROOT, ROOT / ".ci", ROOT / "scripts"):
    sys.path.insert(0, str(entry))
from acf_fixtures import context, domain, metric, seed, write
from acf_runtime import load_context
from acf_runtime.governance import append_event, context_files, object_digests
from acf_runtime.impact import lineage_impact, path_impact
from acf_runtime.matching import match_registry
from acf_runtime.observed_review import documents
from acf_runtime.regression import seed_fingerprint
from acf_runtime.status import resolve_status
from eval_harness import client
from eval_harness.adapters.acf import build_ncr
import compile_skill
import governance_github
import suggest
import validate

TERMS = {"teams": {"stalls": "Stall holders", "accounts": "Accounts"},
         "terms": {"takings": {"choices": ["market.gross_takings", "market.net_takings"],
                               "default": "market.gross_takings", "by_team": {"accounts": "market.net_takings"},
                               "reason": "Accounts reports takings after refunds."},
                   "turnover": {"choices": ["market.gross_takings", "market.net_takings"]}}}
GROSS, NET = "metric:market.gross_takings", "metric:market.net_takings"


def fixture(root):
    context(root)
    domain(root, "market")
    write(root, "domains/market/metrics/gross_takings.yaml", metric("gross_takings"))
    write(root, "domains/market/metrics/net_takings.yaml", metric("net_takings",
          lineage=[{"source": "dbt", "models": ["refunds"]}]))
    write(root, "evals/seeds/takings.seed.yaml", seed(domain="market", ir={"metric": "gross_takings"}))


def codes(registry):
    return {d.code for d in registry.errors}


def errors(root, change):
    data = deepcopy(TERMS)
    change(data)
    write(root, "company/terms.yaml", data)
    return load_context(root)


def compiled(root, out, **kwargs):
    path, _ = compile_skill.compile_skill(root, out, "Fictional Market", kwargs.get("drafts", False))
    return (path / "SKILL.md").read_text()


def run():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "repo"
        root.mkdir()
        fixture(root)

        # --- missing file: no nodes, no text, nothing extra sent to the extractor ---
        plain = load_context(root)
        assert not plain.errors and plain.terms() == [] and not any(n.kind == "term" for n in plain.nodes.values())
        plain_skill = compiled(root, Path(td) / "plain")
        assert "Contested terms" not in plain_skill and compile_skill.HOW_TO_ANSWER in plain_skill
        plain_ncr = build_ncr(root)
        assert plain_ncr.terms == [] and "Contested terms" not in plain_ncr.context_for("market")
        plain_match = match_registry(plain, {"metric": "takings"}, "market")
        assert plain_match["relation"] == "unresolved" and "term" not in plain_match
        plain_files, plain_digests = context_files(root), object_digests(plain)
        fingerprint = seed_fingerprint(plain, plain.seeds[0])

        # --- valid file: normalized records with readiness --------------------------
        write(root, "company/terms.yaml", TERMS)
        r = load_context(root)
        assert not r.errors, [str(e) for e in r.errors]
        takings, turnover = r.terms()
        assert takings["default"] == {"metric": GROSS, "ready": True, "blockers": []}
        assert takings["by_team"] == {"accounts": {"metric": NET, "ready": True, "blockers": []}}
        assert [c["metric"] for c in takings["choices"]] == [GROSS, NET]
        assert turnover["default"] is None and turnover["by_team"] == {}
        assert r.teams == TERMS["teams"] and takings["approval_state"] == "proposed"
        assert r.lookup("Takings", "sales") == [GROSS, NET]

        # --- hashes, documents, dependency and impact -------------------------------
        assert set(context_files(root)) - set(plain_files) == {"company/terms.yaml"}
        assert "company/terms.yaml" in documents(root)
        assert r.nodes["term:takings"].dependencies == {GROSS, NET}
        assert object_digests(r)[GROSS] != plain_digests[GROSS]
        # Recorded results depend on the metric, not on what a word means.
        assert seed_fingerprint(r, r.seeds[0]) == fingerprint
        touched = {o["id"] for o in lineage_impact(r, {("dbt", "refunds")})["objects"]}
        assert {"term:takings", "term:turnover"} <= touched
        assert path_impact(root, ["company/terms.yaml"], base_root=root)["domains"] == ["market", "sales"]
        assert suggest.affected_files("see company/terms.yaml here") == ["company/terms.yaml"]

        # --- each validation error --------------------------------------------------
        def term(**changes):
            return lambda d: d["terms"]["takings"].update(changes)
        cases = [
            ("term.metric", term(choices=["market.gross_takings", "market.net_takings", "market.missing"])),
            ("term.team", term(by_team={"nobody": "market.net_takings"})),
            ("term.choice", term(default="sales.orders")),
            ("term.choice", term(by_team={"accounts": "sales.orders"})),
            ("term.duplicate", lambda d: d["terms"].update(TAKINGS=deepcopy(d["terms"]["turnover"]))),
            ("term.duplicate", lambda d: d["terms"]["turnover"].update(aliases=["Takings"])),
            ("term.duplicate", lambda d: d["terms"]["turnover"].update(aliases=["Turnover"])),
            ("term.metric_name", lambda d: d["terms"].update(Gross_Takings=d["terms"].pop("turnover"))),
            ("term.metric_name", lambda d: d["terms"]["turnover"].update(aliases=["net_takings"])),
            ("schema.invalid", term(owner="someone")),
            ("schema.invalid", lambda d: d.update(notes="x")),
            ("schema.invalid", term(choices=["market.gross_takings"])),
            ("schema.invalid", term(choices=["gross_takings", "net_takings"])),
            ("schema.invalid", lambda d: d["terms"]["takings"].pop("reason")),
            ("schema.invalid", lambda d: d["terms"]["turnover"].update(by_team={"accounts": "market.net_takings"})),
        ]
        for expected, change in cases:
            found = codes(errors(root, change))
            assert found == {expected}, (expected, found)
        # A metric alias is allowed only on the term's default, and the error says how to fix it.
        write(root, "domains/market/metrics/gross_takings.yaml", metric("gross_takings", aliases=["Takings"]))
        assert not errors(root, lambda d: None).errors
        r = errors(root, term(default="market.net_takings"))
        assert codes(r) == {"term.metric_alias"}
        assert "remove that alias from domains/market/metrics/gross_takings.yaml" in r.errors[0].message
        assert "make the metric this term's default" in r.errors[0].message
        # Even with that alias, a bare word in an IR has not had its team rule applied.
        r = errors(root, lambda d: None)
        assert match_registry(r, {"metric": "takings"}, "market")["relation"] == "ambiguous"
        write(root, "domains/market/metrics/gross_takings.yaml", metric("gross_takings"))
        write(root, "company/terms.yaml", TERMS)
        # New context with old support files fails clearly instead of crashing.
        old = Path(td) / "old-schemas"
        old.mkdir()
        for path in (ROOT / "schemas").glob("*.json"):
            if path.name != "terms.schema.json":
                (old / path.name).write_text(path.read_text())
        assert codes(load_context(root, schemas=old)) == {"schema.missing"}

        # --- a draft metric blocks only the rules that point to it ------------------
        draft = metric("net_takings", status="draft", lineage=[{"source": "dbt", "models": ["refunds"]}])
        write(root, "domains/market/metrics/net_takings.yaml", draft)
        r = load_context(root)
        takings = r.terms()[0]
        assert not r.errors and takings["default"]["ready"]
        assert not takings["by_team"]["accounts"]["ready"] and takings["by_team"]["accounts"]["blockers"] == ["authored_draft"]
        text = compiled(root, Path(td) / "draft")
        assert "- Accounts (`accounts`): `market.net_takings` (not ready); ask" in text
        assert "- Other or unknown team: `market.gross_takings`\n" in text
        assert "(not ready); ask" in build_ncr(root).context_for("market", "equivalent")
        write(root, "domains/market/metrics/net_takings.yaml", metric("net_takings"))
        # A block on the term itself disables all of its rules.
        r = load_context(root)
        r.nodes["term:takings"].local_blockers.add("stale:fictional")
        assert not r.terms()[0]["default"]["ready"] and r.terms()[1]["choices"][0]["ready"]
        # Drift on one choice cascades to the term; the other choice's rule stays ready.
        r = load_context(root)
        for key in (NET, "term:takings"):
            r.nodes[key].local_blockers.add("stale:cascade")
        resolve_status(r.nodes)
        assert r.terms()[0]["default"]["ready"] and not r.terms()[0]["by_team"]["accounts"]["ready"]
        # The same through the ledger: `roots` tells a revoked term from a cascaded one.
        def rules(targets, **extra):
            def authority(request):
                now = datetime.now(timezone.utc)
                times = {"checked_at": now.isoformat(), "expires_at": (now + timedelta(minutes=5)).isoformat()}
                bound = {"revision": request["revision"], "content_digest": request["content_digest"]}
                events = append_event([], "approve", **bound, branch="main", review=["r"], checks=["c"], protection="p")
                events = append_event(events, "block", targets=targets, reason="test", source_evidence={"s": 1}, **extra)
                return {"version": 1, "nonce": request["nonce"], "approval_branch": "main", **times, "events": events,
                        "freshness": {**bound, **times, "sources": {s: {"status": "checked", "revision": "1", "digest": "d"}
                                                                    for s in request["sources"]}}}
            with patch("acf_runtime.governance.revision", return_value="a" * 40):
                governed = load_context(root, branch_test=False, authority=authority)
            assert governed.governance["freshness_state"] == "stale", governed.governance
            term = governed.terms()[0]
            return term["default"]["ready"], term["by_team"]["accounts"]["ready"]
        both = [NET, "term:takings"]
        assert rules(both, roots=both) == (False, False)
        assert rules(both, roots=["term:takings"]) == (False, False)
        assert rules(both, roots=[NET]) == (True, False)
        assert rules(both) == (True, False)  # events written before `roots`
        assert rules(["term:takings"]) == (False, False)
        assert rules(["*"]) == (False, False)
        for bad in ([GROSS], "term:takings"):
            try:
                append_event([], "block", targets=both, roots=bad, reason="test", source_evidence={"s": 1})
            except ValueError:
                continue
            raise AssertionError("roots outside targets accepted")
        # The drift command records which targets changed and which only depend on them.
        write(root, "domains/market/metrics/net_takings.yaml", metric("net_takings",
              lineage=[{"source": "dbt", "models": ["refunds"]}]))
        report = Path(td) / "report.json"
        report.write_text(json.dumps({"impact": lineage_impact(load_context(root), {("dbt", "refunds")})}))
        state = {"approval_branch": "main", "events": [], "freshness": {}}
        with patch.object(governance_github, "repository", return_value="o/r"), \
                patch.object(governance_github, "revision", return_value="a" * 40), \
                patch.object(governance_github, "read_store", return_value=(state, "sha")), \
                patch.object(governance_github, "write_store") as store:
            assert governance_github.main(["drift", "--root", str(root), "--report", str(report)]) == 0
        event = store.call_args.args[1]["events"][-1]
        assert event["roots"] == [NET] and {NET, "term:takings"} <= set(event["targets"])
        write(root, "domains/market/metrics/net_takings.yaml", metric("net_takings"))
        # Without approval evidence nothing is ready, exactly like metrics.
        governed = load_context(root, branch_test=False, authority=lambda _: {})
        assert not governed.terms()[0]["default"]["ready"] and governed.terms()[0]["approval_state"] == "unavailable"

        # --- reader output ----------------------------------------------------------
        text = compiled(root, Path(td) / "skill")
        ncr = build_ncr(root)
        # Printed for every relation, including the one that skips orientation prose.
        for shown in (text, ncr.context_for("market", "equivalent"), ncr.context_for("sales", "equivalent")):
            for line in ("1. A measure named in the question wins.", "never from the question", "### takings",
                         "- Choices: `market.gross_takings`, `market.net_takings`",
                         "- Accounts (`accounts`): `market.net_takings`",
                         "- Other or unknown team: `market.gross_takings`",
                         "- Why: Accounts reports takings after refunds.",
                         "### turnover", "- No rule: always ask the user"):
                assert line in shown, line
        assert text.index("## Contested terms") < text.index("## Terminology")
        assert "1. Apply **Contested terms** (below) to every question" in text
        # Extraction sees the rules; matching never picks one of them on its own.
        sent = {}
        def call(system, content, schema, model):
            sent.update(system=system, payload=json.loads(content))
            return {"ir_json": "{}", "candidates": ["turnover"], "unresolved_reason": ""}
        with patch.object(client, "_structured_call", side_effect=call):
            client.extract_ir("q", "market", ncr.definitions, terms=ncr.terms)
            assert sent["payload"]["contested_terms"] == ncr.terms and "contested_terms" in sent["system"]
            client.extract_ir("q", "market", ncr.definitions)
            assert "contested_terms" not in sent["payload"] and "contested_terms" not in sent["system"]
        r = load_context(root)
        for ir, candidates in (({"metric": "turnover"}, None), ({}, ["turnover"])):
            match = match_registry(r, ir, "market", candidates=candidates)
            assert match["relation"] == "ambiguous" and match["candidates"] == [GROSS, NET]
        assert match_registry(r, {"metric": "gross_takings"}, "market")["relation"] == "equivalent"

        # --- prose defaults warn, explanations and pointers do not ------------------
        def warned(glossary, reference="gross_takings net_takings"):
            (root / "company/terminology.md").write_text("# Terminology\n\n" + glossary)
            (root / "domains/market/reference.md").write_text(reference)
            r = load_context(root)
            assert not r.errors
            return [d.path for d in r.diagnostics if d.code == "prose.term_default"]
        assert warned("- **Takings** means gross takings.") == ["company/terminology.md"]
        assert warned("## Takings\n\nBy default, use the gross figure.") == ["company/terminology.md"]
        assert warned("", "gross_takings net_takings\n\n- IF takings is unqualified, assume gross.") == ["domains/market/reference.md"]
        assert warned("- **Takings** differs because Accounts works after refunds.") == []
        assert warned("- **Takings**: the default is in `company/terms.yaml`.") == []
        assert warned("- **Footfall** means visitors through the gate.") == []
        assert not any(d.code == "prose.glossary_alias" for d in load_context(root).diagnostics)

    # --- the template is discovered as a template and never loaded as context -------
    kinds = {p.name: kind for p, kind in validate.discover_docs(ROOT / "template")}
    assert kinds["_terms-template.yaml"] == "terms" and "terms.yaml" not in kinds
    print("test_terms: OK")


if __name__ == "__main__":
    run()
