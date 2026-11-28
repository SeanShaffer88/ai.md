#!/usr/bin/env python3
"""Read-only search of the catalog shipped with ai.md."""
import argparse
import json
import re
import sys
from pathlib import Path

KINDS = ("mcp", "skill", "prompt", "prompt-pack", "guide")
RISKS = ("none", "files", "commands", "network", "api-key", "read-only")
PUBLIC_FIELDS = (
    "id", "name", "kind", "summary", "source_name", "source_url",
    "license", "clients", "risks", "starter", "verified",
)
SEARCH_FIELDS = ("name", "summary", "source_name", "license")
ENTRY_PATH = re.compile(r'^\s*include_str!\("\.\./catalog/([a-z0-9-]+\.json)"\),?\s*$', re.M)


def load_bundled(repo):
    # Read only the same catalog entries that Rust embeds for the desktop app.
    manifest = repo / "src" / "catalog_data.rs"
    if manifest.resolve() != repo.resolve() / "src" / "catalog_data.rs":
        raise ValueError("bundled catalog manifest must not link elsewhere")
    source = manifest.read_text(encoding="utf-8")
    names = ENTRY_PATH.findall(source)
    if not names or len(names) != len(set(names)):
        raise ValueError("bundled catalog manifest is missing entries or has duplicates")
    catalog = repo / "catalog"
    if catalog.resolve() != repo.resolve() / "catalog":
        raise ValueError("bundled catalog directory must not link elsewhere")
    for name in names:
        path = catalog / name
        if path.resolve().parent != catalog.resolve():
            raise ValueError("catalog entry links outside the bundled directory")
        item = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(item, dict) or item.get("id") != path.stem:
            raise ValueError(f"catalog entry ID does not match {name}")
        yield item


def matching(items, query, kind, risk, starters_only):
    # Match the desktop's case-insensitive all-words search and filter semantics.
    terms = query.strip()[:200].lower().split()
    for item in items:
        if kind and item.get("kind") != kind:
            continue
        if risk and risk not in (item.get("risks") or ["none"]):
            continue
        if starters_only and not item.get("starter", False):
            continue
        fields = [item.get(key, "") for key in SEARCH_FIELDS] + item.get("clients", [])
        haystack = " ".join(fields).lower()
        if all(term in haystack for term in terms):
            yield {key: item[key] for key in PUBLIC_FIELDS if key in item}


def main(argv=None, *, repo=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?", default="", help="Words to find in the bundled catalog")
    parser.add_argument("--kind", choices=KINDS)
    parser.add_argument("--risk", choices=RISKS)
    parser.add_argument("--starters-only", action="store_true")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=20)
    options = parser.parse_args(argv)
    if not 1 <= options.limit <= 100 or options.offset < 0:
        parser.error("--limit must be 1-100 and --offset must be non-negative")
    if repo is None:
        repo = Path(__file__).resolve().parent.parent
    try:
        entries = list(matching(load_bundled(repo), options.query, options.kind, options.risk, options.starters_only))
    except (OSError, ValueError, TypeError) as exc:
        print(f"Unable to read bundled catalog: {exc}", file=sys.stderr)
        return 1
    results = entries[options.offset:options.offset + options.limit]
    end = options.offset + len(results)
    print(json.dumps({
        "schemaVersion": 1, "total": len(entries), "offset": options.offset,
        "nextOffset": end if end < len(entries) else None, "results": results,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
