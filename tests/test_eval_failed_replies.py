"""A failed or cut-off Claude reply skips one question; it never ends or fakes a run."""
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import io
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval_harness import client, run

GOOD = '{"passed": true, "reason": "", "outcome": "answer", "sql": "SELECT 1"}'
SECRET = "private reply text"


class ApiError(Exception):
    pass


def reply(stop="end_turn", text=GOOD):
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="text", text=text)])


def evaluate(respond):
    """Run two questions against a fake SDK; respond(kind, prompt) returns or raises."""
    def create(**kw):
        kind = "judge" if "strict reviewer" in kw["system"] else "generate"
        return respond(kind, str(kw["messages"]))
    sdk = SimpleNamespace(AnthropicError=ApiError, Anthropic=lambda: SimpleNamespace(
        messages=SimpleNamespace(create=create)))
    out, err = io.StringIO(), io.StringIO()
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "raw").mkdir()
        (td / "raw" / "finance.md").write_text("governed context")
        (td / "seeds").mkdir()
        for name in ("First", "Second"):
            (td / "seeds" / f"{name}.seed.yaml").write_text(
                f"question: {name} question?\ndomain: finance\nintent: t\n"
                "expected:\n  kind: sql_shape\n  must_include: [x]\n"
                "provenance: interview\nstatus: confirmed\n")
        client._client.cache_clear()
        try:
            with patch.dict(sys.modules, {"anthropic": sdk}), \
                    patch.object(client, "available", return_value=True), \
                    redirect_stdout(out), redirect_stderr(err):
                code = run.main(["--adapter", "raw", "--root", str(td / "raw"),
                                 "--seeds", str(td / "seeds")])
        finally:
            client._client.cache_clear()
    assert SECRET not in out.getvalue() + err.getvalue()
    return code, out.getvalue(), err.getvalue()


def bad(kind):
    if kind == "api":
        raise ApiError(SECRET)
    return {"cut": reply("max_tokens", '{"sql": "' + SECRET),
            "refusal": reply("refusal", ""),
            "invalid": reply(text=SECRET)}[kind]


def run_tests():
    code, text, _ = evaluate(lambda *_: reply())
    assert code == 0 and "Paired positive denominator: 2; 0" in text
    assert "Claude call failed" not in text

    # One bad answer skips that question, names the reason and keeps the other result.
    for kind, reason in (("cut", "stop_reason=max_tokens"), ("refusal", "stop_reason=refusal"),
                         ("invalid", "not valid JSON"), ("api", "ApiError")):
        code, text, _ = evaluate(lambda call, prompt: bad(kind)
                                 if call == "generate" and "First" in prompt else reply())
        assert code == 0, kind
        assert "Paired positive denominator: 1; 1" in text, text
        listed = text.split("Not fully graded because a Claude call failed:")[1]
        assert "First question?" in listed and reason in listed and "Second" not in listed

    # Nothing graded is a failure, whether the answers or the judge were lost.
    for lost in ("generate", "judge"):
        code, text, err = evaluate(lambda call, _: bad("cut") if call == lost else reply())
        assert code == 1 and "no questions could be graded" in err, (lost, err)
        assert text.count("stop_reason=max_tokens") == 2

    # A lost extraction reply skips the question instead of scoring it with blocked context.
    seed = SimpleNamespace(question="Q?", kind="sql_shape", ir={}, domain="d", path="p",
                           expected={"kind": "sql_shape", "must_include": ["x"]})
    ncr = SimpleNamespace(seeds=[seed], seeds_for=lambda *_: [seed], capabilities={"matching"},
                          terms={}, definitions={}, draft_count=lambda _: 0)
    with patch.object(client, "extract_ir", side_effect=client.ReplyError("cut")), \
            patch.object(client, "generate", side_effect=AssertionError("must not answer")):
        row, = run._eval_domain(ncr, "d", "confirmed", "m")["seeds"]
    assert row["on"] == "skipped" and row["error"] == "cut"
    print("test_eval_failed_replies: OK")


if __name__ == "__main__":
    run_tests()
