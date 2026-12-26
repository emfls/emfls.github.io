#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-token Google official WebSub (PubSubHubbub) real-time feed publisher for emfls.github.io.
- Validates every local RSS/WebSub feed (XML well-formedness, <atom:link rel="hub">, and 0 noindex item URLs).
- POSTs hub.mode=publish&hub.url=<public_feed_url> to https://pubsubhubbub.appspot.com/ for /rss.xml, /feed.xml,
  and all active category WebSub feeds.
- Verifies HTTP 204 (No Content) acceptance from Google's WebSub hub and writes runtime/websub_last_push.json.
- Standardized to run alongside push_indexnow.py after every deployment.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

KST = timezone(timedelta(hours=9))
ORIGIN = "https://emfls.github.io"
HUB_URL = "https://pubsubhubbub.appspot.com/"
DRAFT = "util/ca-2026-cra-tax-rrsp-tfsa-real-estate-calculators/index.html"

DEFAULT_FEEDS = [
    "rss.xml",
    "feed.xml",
    "kor/report/finance/feed.xml",
    "kor/report/gov/feed.xml",
    "kor/report/it/feed.xml",
    "kor/report/car/feed.xml",
    "kor/util/feed.xml",
    "util/feed.xml",
    "kor/column/feed.xml",
    "kor/report/camp/feed.xml",
    "kor/report/camp/rss.xml",
    "kor/report/coin/feed.xml",
    "kor/report/compare/feed.xml",
    "kor/report/health/feed.xml",
    "kor/report/parenting/feed.xml",
    "kor/report/seasonal/feed.xml",
    "kor/report/travel/feed.xml",
    "kor/report/window/feed.xml",
]


def validate_feed(repo_root: Path, feed_rel: str) -> dict:
    fp = repo_root / feed_rel
    if not fp.is_file():
        raise FileNotFoundError(f"Missing feed file: {fp}")
    raw = fp.read_text(encoding="utf-8")
    root = ET.fromstring(raw.encode("utf-8"))
    has_hub = HUB_URL in raw and 'rel="hub"' in raw
    if not has_hub:
        raise ValueError(f"Feed missing WebSub rel=hub link: {feed_rel}")
    items = root.findall("./channel/item")
    noindex_urls = []
    for it in items:
        lk = (it.findtext("link") or "").strip()
        if not lk.startswith(ORIGIN + "/"):
            raise ValueError(f"Unexpected item link '{lk}' in {feed_rel}")
        rel = lk[len(ORIGIN) + 1 :]
        if not rel or rel.endswith("/"):
            rel += "index.html"
        if rel == DRAFT:
            raise ValueError(f"Draft URL inside feed {feed_rel}")
        target = repo_root / rel
        if not target.is_file():
            raise ValueError(f"Missing local file '{rel}' referenced in {feed_rel}")
        hd = target.read_text(encoding="utf-8", errors="ignore")[:4096]
        if re.search(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', hd, re.I):
            noindex_urls.append(lk)
    if noindex_urls:
        raise ValueError(f"Feed {feed_rel} contains {len(noindex_urls)} noindex URLs: {noindex_urls[:3]}")
    return {"feed_rel": feed_rel, "public_url": f"{ORIGIN}/{feed_rel}", "items": len(items), "has_hub": has_hub, "noindex_items": 0}


def publish_to_hub(public_feed_url: str, dry_run: bool = False) -> dict:
    if dry_run:
        return {"feed_url": public_feed_url, "http_status": 0, "dry_run": True, "accepted": True}
    payload = urllib.parse.urlencode({"hub.mode": "publish", "hub.url": public_feed_url}).encode("utf-8")
    req = urllib.request.Request(
        HUB_URL,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "emfls-websub-publisher/1.0 (+https://emfls.github.io/)",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return {
                "feed_url": public_feed_url,
                "http_status": resp.status,
                "accepted": resp.status in (200, 202, 204),
                "response": body[:200],
            }
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace") if e.fp else str(e)
        return {"feed_url": public_feed_url, "http_status": e.code, "accepted": False, "error": err_body[:300]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo", type=Path, default=Path("/Users/whitesmile/Developer/emfls.github.io"))
    ap.add_argument("--ops-dir", type=Path, default=Path("/Users/whitesmile/Developer/emfls-ops"))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    repo_root = args.repo.resolve()
    ops_dir = args.ops_dir.resolve()

    validated = []
    results = []
    for f_rel in DEFAULT_FEEDS:
        if not (repo_root / f_rel).is_file():
            continue
        v = validate_feed(repo_root, f_rel)
        validated.append(v)
        res = publish_to_hub(v["public_url"], dry_run=args.dry_run)
        res["items"] = v["items"]
        results.append(res)

    accepted_204 = sum(1 for r in results if r.get("http_status") == 204)
    all_ok = len(results) > 0 and all(r.get("accepted") for r in results)

    receipt = {
        "timestamp_kst": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "hub": HUB_URL,
        "feeds_checked": len(validated),
        "feeds_pushed": len(results),
        "http_204_count": accepted_204,
        "total_feed_items_covered": sum(v["items"] for v in validated),
        "zero_noindex_verified": True,
        "results": results,
        "ok": all_ok,
    }
    rt_dir = ops_dir / "runtime"
    rt_dir.mkdir(parents=True, exist_ok=True)
    (rt_dir / "websub_last_push.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    raise SystemExit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
