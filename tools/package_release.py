"""Package only published Git objects; never read local env files or private captures."""

import argparse
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def package(reference: str, output: Path) -> tuple[Path, Path, Path]:
    commit = git("rev-parse", "--verify", reference + "^{commit}").decode().strip()
    paths = git("ls-tree", "-r", "--name-only", "-z", commit).decode().split("\0")
    roots = {
        "README.md",
        "LICENSE",
        "pyproject.toml",
        "requirements.lock",
        "requirements.lock.txt",
        "requirements.txt",
    }
    members = {}
    for name in sorted(filter(None, paths)):
        if name in roots or name.startswith(
            ("backend/", "evidence/", "docs/", "scripts/")
        ):
            if ".." in Path(name).parts or name.startswith("/"):
                raise ValueError("Unsafe archive path")
            members[name] = git("show", f"{commit}:{name}")
    manifest = {
        "reference": reference,
        "commit": commit,
        "scope": "Selected published source, synthetic evidence, graders and documentation. No local files, API keys, new model execution or new accuracy claim.",
        "files": [
            {
                "path": name,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
            for name, data in members.items()
        ],
    }
    output.mkdir(parents=True, exist_ok=True)
    stem = "agent-reliability-lab-" + reference.replace("/", "-") + "-evidence"
    archive = output / (stem + ".zip")
    manifest_path = output / (stem + "-manifest.json")
    manifest_data = (json.dumps(manifest, indent=2) + "\n").encode()
    manifest_path.write_bytes(manifest_data)
    members["BUNDLE-MANIFEST.json"] = manifest_data
    members["BUNDLE-README.txt"] = (
        "Recorded evidence from "
        + reference
        + " at "
        + commit
        + "\n\nExtract this archive, use Python 3.13, and install requirements.lock. Follow docs/reproduce-evidence.md. Replay commands use frozen synthetic captures and need no API key. This is an evidence subset of the release, not the web dashboard or a fresh benchmark. Source: https://github.com/kilicerdal/agent-reliability-lab/tree/"
        + commit
        + "\n"
    ).encode()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for name, data in sorted(members.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, data)
    # Verify every payload against the published-object digest after writing.
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        for item in manifest["files"]:
            assert (
                hashlib.sha256(bundle.read(item["path"])).hexdigest() == item["sha256"]
            )
    checksums = output / (stem + "-SHA256SUMS")
    checksums.write_text(
        "".join(
            hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name + "\n"
            for path in (archive, manifest_path)
        )
    )
    return archive, manifest_path, checksums


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="v4.2.0")
    parser.add_argument("--output", type=Path, default=Path("artifacts/release"))
    args = parser.parse_args()
    for path in package(args.ref, args.output):
        print(path)
