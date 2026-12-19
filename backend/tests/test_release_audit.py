import json
import subprocess
from types import SimpleNamespace

from backend.reliability import release_audit


def fixtures(monkeypatch, tmp_path):
    name = "example"
    spec = {"command": "python -m backend.reliability.verify"}
    published = "evidence/published.json"
    manifest = release_audit.MANIFEST.relative_to(release_audit.ROOT)
    monkeypatch.setattr(release_audit, "COMPARISONS", {name: spec})
    monkeypatch.setattr(release_audit, "PUBLISHED_OUTPUTS", {name: published})
    monkeypatch.setattr(release_audit, "verify", lambda *_: None)
    (tmp_path / manifest).parent.mkdir()
    (tmp_path / manifest).write_text(
        json.dumps({"comparisons": {name: {"sha256": {published: "fixture-digest"}}}})
    )
    (tmp_path / published).write_text('{"passed": 2, "runs": 3}')


def test_release_audit_reports_result_drift(monkeypatch, tmp_path):
    fixtures(monkeypatch, tmp_path)
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    monkeypatch.setenv("PYTHONOPTIMIZE", "1")

    def run(args, *, env, **kwargs):
        assert args[1:] == ["-m", "backend.reliability.verify"]
        assert "OPENAI_API_KEY" not in env
        assert "PYTHONOPTIMIZE" not in env
        return SimpleNamespace(
            returncode=0, stdout='{"runs": 3, "passed": 1}', stderr=""
        )

    monkeypatch.setattr(release_audit.subprocess, "run", run)
    result = release_audit.audit(tmp_path)
    assert not result["passed"]
    assert (
        result["checks"][0]["error"]
        == "Reproduced JSON differs from the published result."
    )


def test_release_audit_blocks_unverified_manifest(monkeypatch, tmp_path):
    fixtures(monkeypatch, tmp_path)

    def reject(*_):
        raise ValueError("digest mismatch")

    def must_not_run(*_, **__):
        raise AssertionError("Started a comparison before manifest verification")

    monkeypatch.setattr(release_audit, "verify", reject)
    monkeypatch.setattr(release_audit.subprocess, "run", must_not_run)
    result = release_audit.audit(tmp_path)
    assert not result["passed"] and not result["checks"]
    assert result["integrity_error"] == "digest mismatch"


def test_release_audit_reports_timeout_and_continues(monkeypatch, tmp_path):
    fixtures(monkeypatch, tmp_path)
    release_audit.COMPARISONS["second"] = release_audit.COMPARISONS["example"]
    outputs = iter(
        [
            subprocess.TimeoutExpired("fixture", 2),
            SimpleNamespace(returncode=0, stdout="", stderr=""),
        ]
    )

    def run(*_, **__):
        result = next(outputs)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(release_audit.subprocess, "run", run)
    result = release_audit.audit(tmp_path, timeout=2)
    assert not result["passed"]
    assert (
        result["checks"][0]["error"]
        == "Verification command timed out after 2 seconds."
    )
    assert result["checks"][1]["passed"]
