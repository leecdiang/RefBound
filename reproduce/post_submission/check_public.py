#!/usr/bin/env python3
"""Audit distribution coverage and the public reader's offline entry points.

This is an additional release check, not a substitute for reviewing field-level
exports. It reads only this checkout and never contacts a private source.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
HERE = Path(__file__).resolve().parent


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit("FAIL: " + message)


def verify_manifest(path: Path, base: Path) -> int:
    rows = json.loads(path.read_text(encoding="utf-8"))["files"]
    names = [row["path"] for row in rows]
    require(len(names) == len(set(names)), f"duplicate manifest paths in {path.name}")
    for row in rows:
        target = (base / row["path"]).resolve()
        require(target.is_relative_to(base.resolve()), "manifest path escapes its component")
        require(target.is_file(), f"missing manifest member: {row['path']}")
        data = target.read_bytes()
        require(len(data) == row["bytes"], f"byte count: {row['path']}")
        require(hashlib.sha256(data).hexdigest() == row["sha256"],
                f"SHA-256: {row['path']}")
    return len(rows)


def public_inventory() -> set[str]:
    try:
        output = subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=REPO, stderr=subprocess.DEVNULL,
        )
        return {p for p in output.decode().split("\0") if p}
    except (OSError, subprocess.CalledProcessError):
        # An extracted source archive remains usable without Git.
        return {
            p.relative_to(REPO).as_posix()
            for p in REPO.rglob("*") if p.is_file()
            and not {".git", ".venv", "__pycache__"}.intersection(p.relative_to(REPO).parts)
            and not p.relative_to(REPO).as_posix().startswith("reproduce/results/")
        }


def anchors(path: Path) -> set[str]:
    found: set[str] = set()
    duplicates: dict[str, int] = {}
    for heading in re.findall(r"^#{1,6}\s+(.+?)\s*#*\s*$", path.read_text(encoding="utf-8"), re.M):
        heading = re.sub(r"<[^>]+>", "", heading)
        heading = re.sub(r"\[([^]]+)\]\([^)]*\)", r"\1", heading)
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        count = duplicates.get(slug, 0)
        duplicates[slug] = count + 1
        found.add(slug if count == 0 else f"{slug}-{count}")
    return found


def main() -> dict:
    top = REPO / "RELEASE_MANIFEST.json"
    root_rows = json.loads(top.read_text(encoding="utf-8"))["files"]
    inventory = public_inventory()
    listed = {r["path"] for r in root_rows}
    require(inventory - {"RELEASE_MANIFEST.json"} == listed,
            "root manifest coverage differs: " + json.dumps({
                "unlisted": sorted(inventory - listed - {"RELEASE_MANIFEST.json"}),
                "missing": sorted(listed - inventory),
            }))
    counts = {
        "release": verify_manifest(top, REPO),
        "statistics": verify_manifest(ROOT / "MANIFEST.json", ROOT),
        "post_submission": verify_manifest(HERE / "MANIFEST.json", HERE),
    }
    component_inventory = {
        p.relative_to(HERE).as_posix() for p in HERE.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    component_listed = {
        r["path"] for r in json.loads((HERE / "MANIFEST.json").read_text())["files"]
    }
    require(component_inventory - {"MANIFEST.json"} == component_listed,
            "post-submission manifest does not cover the entire component")

    documents = [REPO / "README.md", REPO / "CONTRIBUTING.md"]
    documents += sorted((REPO / "docs").glob("*.md"))
    documents += sorted(ROOT.glob("*.md")) + sorted(HERE.rglob("*.md"))
    relative_links = 0
    external: set[str] = set()
    for source in documents:
        text = source.read_text(encoding="utf-8")
        for target in re.findall(r"!?\[[^\]\n]+\]\(([^\s)]+)(?:\s+\"[^\"]*\")?\)", text):
            parsed = urlsplit(target)
            if parsed.scheme:
                require(parsed.scheme in {"https", "http", "mailto"}, "unexpected URL scheme")
                if parsed.scheme != "mailto":
                    external.add(target)
                continue
            require(not target.startswith("/"), f"absolute local link in {source.name}")
            destination = (source.parent / unquote(parsed.path)).resolve() if parsed.path else source
            require(destination.is_relative_to(REPO), f"link escapes checkout: {target}")
            require(destination.exists(), f"broken link in {source.relative_to(REPO)}: {target}")
            if parsed.fragment and destination.is_file() and destination.suffix == ".md":
                require(unquote(parsed.fragment) in anchors(destination),
                        f"broken heading link in {source.relative_to(REPO)}: {target}")
            relative_links += 1

    # Full raw payloads and archives have no role in this derivative component.
    allowed_suffixes = {".py", ".md", ".csv", ".json", ".jsonl", ".txt", ".patch", ".inc", ".ps1"}
    forbidden = [
        re.compile(rb"https?://[^\s\"<>]*" + b"Hetero" + b"Spec", re.I),
        re.compile(rb"(?:/" + b"home/|/" + b"Users/|/" + b"workspace/)[A-Za-z0-9_]"),
        re.compile(rb"[A-Za-z]:" + rb"\\(?:Users|work|data)\\", re.I),
        re.compile(rb"GPU-[a-f0-9]{8}-[a-f0-9-]{27,}", re.I),
    ]
    for path in sorted(HERE.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        require(path.suffix in allowed_suffixes, f"unreviewed payload type: {path.name}")
        raw = path.read_bytes()
        require(b"\0" not in raw, f"binary payload: {path.name}")
        raw.decode("utf-8")
        require(not any(pattern.search(raw) for pattern in forbidden),
                f"private-source URL or machine identifier in {path.relative_to(HERE)}")
        external.update(url.decode("utf-8") for url in
                        re.findall(rb'https?://[^\s\"\'<>\\)]+', raw))
    for url in external:
        require(("Hetero" + "Spec").lower() not in url.lower(), "private repository link")

    result = {
        "status": "PASS", "manifest_entries": counts,
        "covered_files_including_root_manifest": len(inventory),
        "relative_document_links": relative_links,
        "external_document_urls": sorted(external),
        "external_url_check": "URLs inventoried; live reachability is recorded separately",
        "boundary_check": "all new files are UTF-8 source, documentation or field-selected derivatives; no archives",
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    main()
