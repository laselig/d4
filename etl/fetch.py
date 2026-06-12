"""Fetch pinned d4data files into the local cache.

Two access patterns:
- ``listing(subtree)``: filenames in one repo directory (one git-trees API
  call per directory, cached; never the recursive root tree).
- ``fetch(subtree, filename)`` / ``fetch_many``: raw file content via
  raw.githubusercontent.com pinned to the commit SHA, cached on disk.

transform.py reads only through this module, so the pipeline is idempotent
and offline once the cache is warm.
"""

import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from .config import (
    D4DATA_COMMIT,
    D4DATA_REPO,
    META_PREFIX,
    RAW_URL,
    STRINGLIST_PREFIX,
    SUBTREES,
)

CACHE = Path(__file__).resolve().parent.parent / "cache" / "d4data" / D4DATA_COMMIT
LISTING_DIR = CACHE / "_listings"

CONCURRENCY = 8
RETRIES = 3


def repo_path(subtree: str, filename: str) -> str:
    prefix = STRINGLIST_PREFIX if subtree == "StringList" else f"{META_PREFIX}/{subtree}"
    return f"{prefix}/{filename}"


def listing(subtree: str) -> list[str]:
    """Filenames in one d4data directory, via cached git-trees call."""
    path = LISTING_DIR / f"{subtree}.json"
    if not path.exists():
        LISTING_DIR.mkdir(parents=True, exist_ok=True)
        out = subprocess.run(
            ["gh", "api", f"repos/{D4DATA_REPO}/git/trees/{SUBTREES[subtree]}"],
            capture_output=True, text=True, check=True,
        ).stdout
        tree = json.loads(out)
        if tree.get("truncated"):
            raise RuntimeError(f"git-trees listing for {subtree} was truncated")
        path.write_text(json.dumps(
            {"truncated": False, "n": len(tree["tree"]), "files": [e["path"] for e in tree["tree"]]}
        ))
    return json.loads(path.read_text())["files"]


def _cache_file(subtree: str, filename: str) -> Path:
    return CACHE / repo_path(subtree, filename)


def fetch(subtree: str, filename: str, client: httpx.Client | None = None) -> dict:
    """One parsed JSON file, from cache or the pinned raw URL."""
    cached = _cache_file(subtree, filename)
    if cached.exists():
        return json.loads(cached.read_text())
    url = f"{RAW_URL}/{repo_path(subtree, filename)}"
    own_client = client is None
    client = client or httpx.Client(timeout=30)
    try:
        for attempt in range(RETRIES):
            resp = client.get(url)
            if resp.status_code == 200:
                cached.parent.mkdir(parents=True, exist_ok=True)
                cached.write_text(resp.text)
                return resp.json()
            if resp.status_code == 404:
                raise FileNotFoundError(repo_path(subtree, filename))
            time.sleep(2**attempt)
        raise RuntimeError(f"failed after {RETRIES} tries: {url} ({resp.status_code})")
    finally:
        if own_client:
            client.close()


def fetch_many(pairs: list[tuple[str, str]]) -> dict[tuple[str, str], dict | None]:
    """Fetch (subtree, filename) pairs concurrently; None for 404s."""
    results: dict[tuple[str, str], dict | None] = {}
    with httpx.Client(timeout=30) as client:
        def one(pair):
            try:
                return pair, fetch(*pair, client=client)
            except FileNotFoundError:
                return pair, None
        with ThreadPoolExecutor(max_workers=CONCURRENCY) as pool:
            for pair, data in pool.map(one, pairs):
                results[pair] = data
    return results


def item_name(stem: str) -> str | None:
    """Display name for an Item stem from its stringlist, or None."""
    try:
        stl = fetch("StringList", f"Item_{stem}.stl.json")
    except FileNotFoundError:
        return None
    for entry in stl.get("arStrings", []):
        if entry.get("szLabel") == "Name":
            return entry.get("szText")
    return None
