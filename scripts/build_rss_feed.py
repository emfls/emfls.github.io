#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate valid RSS 2.0 /rss.xml for Naver Search Advisor & feed readers.
- Includes latest 100 active Korean articles (prioritizing 12/25~12/26 newly published W1~W9 & refreshed high-CPC guides).
- 100% excludes any noindex pages, hubs (index/archive/top50), and non-Korean/utility pages.
- Sorted strictly by pubDate descending with valid RFC-2822 timestamps.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as xml_escape

KST = timezone(timedelta(hours=9))
SITE = "https://emfls.github.io"

HIGH_CPC_CAT_BONUS = {
    "finance": 50,
    "gov": 45,
    "car": 38,
    "it": 35,
    "health": 28,
    "travel": 22,
    "column": 20,
    "report_root": 20,
}


def extract_meta(fp: Path, rel: str) -> dict | None:
    raw = fp.read_text(encoding="utf-8", errors="ignore")
    head = raw[:8192]
    if re.search(r'<meta[^>]+name=["\']robots["\'][^>]+noindex', head, re.I):
        return None
    if re.search(r'http-equiv=["\']refresh["\']', head, re.I):
        return None

    m_tit = re.search(r"<title>(.*?)</title>", head, re.S | re.I)
    if not m_tit:
        return None
    title = re.sub(r"\s+", " ", m_tit.group(1)).strip()

    m_desc = re.search(r'<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']', head, re.S | re.I)
    if not m_desc:
        m_desc = re.search(r'<meta\s+content=["\'](.*?)["\']\s+name=["\']description["\']', head, re.S | re.I)
    desc = re.sub(r"\s+", " ", m_desc.group(1)).strip() if m_desc else title

    dates = re.findall(r'"date(?:Modified|Published)"\s*:\s*"(\d{4}-\d{2}-\d{2})', raw[:16384])
    if not dates:
        m_vis = re.search(r"(?:발행·확인|최근 확인|업데이트)[:\s]*(\d{4}-\d{2}-\d{2})", raw[:16384])
        if m_vis:
            dates = [m_vis.group(1)]
    ymd = max(dates) if dates else "2026-12-01"

    parts = rel.split("/")
    if rel.startswith("kor/report/") and len(parts) >= 4:
        cat = parts[2]
    elif rel.startswith("kor/report/"):
        cat = "report_root"
    elif rel.startswith("kor/column/"):
        cat = "column"
    else:
        cat = "other"

    is_new_wave = 'class="agy-p1-v3-card"' in raw and ymd >= "2026-12-25"
    bonus = HIGH_CPC_CAT_BONUS.get(cat, 10) + (100 if is_new_wave else 0)

    return {
        "rel": rel,
        "url": f"{SITE}/{rel}",
        "title": title,
        "description": desc,
        "ymd": ymd,
        "cat": cat,
        "is_new": is_new_wave,
        "priority": bonus,
    }


def build_rss(root: Path, ops_dir: Path | None = None, limit: int = 100) -> dict:
    w21_slugs, w20_slugs, w19_slugs, w18_slugs, w17_slugs, w16_slugs, w15_slugs, w14_slugs, w12_slugs, w11_slugs, w10_slugs, w9_slugs, w8_slugs, w7_slugs = (
        set(), set(), set(), set(), set(), set(), set(), set(), set(), set(), set(), set(), set(), set()
    )
    refresh_naver300_rels, refresh_naver250_rels, refresh_naver200_rels, refresh_naver150_rels, refresh50_rels = set(), set(), set(), set(), set()
    if ops_dir and ops_dir.is_dir():
        for folder, bag in (
            ("staging_claude_20261226_w21/kor", w21_slugs),
            ("staging_claude_20261226_w20", w20_slugs),
            ("staging_claude_20261226_w19", w19_slugs),
            ("staging_claude_20261226_w18", w18_slugs),
            ("staging_claude_20261226_w17", w17_slugs),
            ("staging_claude_20261226_w16", w16_slugs),
            ("staging_claude_20261226_w15", w15_slugs),
            ("staging_claude_20261226_w14", w14_slugs),
            ("staging_claude_20261226_w12", w12_slugs),
            ("staging_claude_20261226_w11", w11_slugs),
            ("staging_claude_20261226_w10", w10_slugs),
            ("staging_claude_20261226_w9", w9_slugs),
            ("staging_claude_20261226_w8", w8_slugs),
            ("staging_claude_20261225_w7", w7_slugs),
        ):
            d = ops_dir / folder
            if d.is_dir():
                bag.update(p.name for p in d.glob("*.html"))
        n300_txt = ops_dir / "wave16_codex_naver300_visa18_gsc_ctr/indexnow_naver_300.txt"
        if n300_txt.is_file():
            for ln in n300_txt.read_text(encoding="utf-8").splitlines():
                s = ln.strip().replace(SITE + "/", "")
                if s:
                    refresh_naver300_rels.add(s)
        n250_txt = ops_dir / "naver_w4_and_visa7_20261226/indexnow_naver_250.txt"
        if n250_txt.is_file():
            for ln in n250_txt.read_text(encoding="utf-8").splitlines():
                s = ln.strip().replace(SITE + "/", "")
                if s:
                    refresh_naver250_rels.add(s)
        n200_txt = ops_dir / "naver_w3_and_phase2_enutil_20261226/indexnow_naver_200.txt"
        if n200_txt.is_file():
            for ln in n200_txt.read_text(encoding="utf-8").splitlines():
                s = ln.strip().replace(SITE + "/", "")
                if s:
                    refresh_naver200_rels.add(s)
        n150 = ops_dir / "naver_winners_refresh_w2_20261226/naver_150_manifest.json"
        if n150.is_file():
            data = json.loads(n150.read_text(encoding="utf-8"))
            refresh_naver150_rels = {r["path"] for r in data.get("pages", [])}
        r50 = ops_dir / "yearend_existing_refresh_20261226/refresh_manifest.json"
        if r50.is_file():
            data = json.loads(r50.read_text(encoding="utf-8"))
            refresh50_rels = {r["path"] for r in data.get("pages", [])}

    items: list[dict] = []
    for sub in ("kor/report", "kor/column"):
        base = root / sub
        if not base.is_dir():
            continue
        for fp in sorted(base.rglob("*.html")):
            if fp.name in ("index.html", "archive.html", "top50.html"):
                continue
            rel = str(fp.relative_to(root)).replace("\\", "/")
            meta = extract_meta(fp, rel)
            if not meta:
                continue
            if fp.name in w21_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 17
                dt_base = datetime(2026, 12, 26, 21, 42, 0, tzinfo=KST)
            elif fp.name in w20_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 16
                dt_base = datetime(2026, 12, 26, 21, 15, 0, tzinfo=KST)
            elif fp.name in w19_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 15
                dt_base = datetime(2026, 12, 26, 20, 52, 0, tzinfo=KST)
            elif fp.name in w18_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 14
                dt_base = datetime(2026, 12, 26, 20, 18, 0, tzinfo=KST)
            elif fp.name in w17_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 13
                dt_base = datetime(2026, 12, 26, 20, 16, 0, tzinfo=KST)
            elif fp.name in w16_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 12
                dt_base = datetime(2026, 12, 26, 19, 25, 0, tzinfo=KST)
            elif fp.name in w15_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 11
                dt_base = datetime(2026, 12, 26, 13, 50, 0, tzinfo=KST)
            elif fp.name in w14_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 10
                dt_base = datetime(2026, 12, 26, 11, 45, 0, tzinfo=KST)
            elif fp.name in w12_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 9
                dt_base = datetime(2026, 12, 26, 11, 25, 0, tzinfo=KST)
            elif fp.name in w11_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 8
                dt_base = datetime(2026, 12, 26, 10, 54, 0, tzinfo=KST)
            elif fp.name in w10_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 7
                dt_base = datetime(2026, 12, 26, 10, 30, 0, tzinfo=KST)
            elif fp.name in w9_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 6
                dt_base = datetime(2026, 12, 26, 9, 52, 0, tzinfo=KST)
            elif fp.name in w8_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 5
                dt_base = datetime(2026, 12, 26, 8, 40, 0, tzinfo=KST)
            elif fp.name in w7_slugs:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 4
                dt_base = datetime(2026, 12, 26, 7, 10, 0, tzinfo=KST)
            elif rel in refresh_naver300_rels or rel in refresh_naver250_rels or rel in refresh_naver200_rels or rel in refresh_naver150_rels:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 3
                dt_base = datetime(2026, 12, 26, 10, 15, 0, tzinfo=KST)
            elif rel in refresh50_rels:
                meta["ymd"] = "2026-12-26"
                meta["tier"] = 2
                dt_base = datetime(2026, 12, 26, 6, 30, 0, tzinfo=KST)
            else:
                meta["tier"] = 1
                try:
                    y, m, d = (int(x) for x in meta["ymd"].split("-"))
                    hh = 22 if meta["ymd"] == "2026-12-25" and meta["is_new"] else 12
                    dt_base = datetime(y, m, d, hh, 0, 0, tzinfo=KST)
                except ValueError:
                    dt_base = datetime(2026, 12, 1, 12, 0, 0, tzinfo=KST)
            meta["dt_base"] = dt_base
            items.append(meta)

    items.sort(key=lambda x: (x["ymd"], x["tier"], x["priority"], x["rel"]), reverse=True)
    selected = items[:limit]

    now_kst = datetime(2026, 12, 26, 21, 45, 0, tzinfo=KST)
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "  <channel>",
        "    <title>emfls 한국어 금융·세무·생활정보 최신 가이드</title>",
        f"    <link>{SITE}/kor/</link>",
        "    <description>2026·2027 개정세법, 연말정산, 정부지원금, 금융·대출 계산기와 자동차·IT·생활 문제 해결 최신 가이드</description>",
        "    <language>ko-KR</language>",
        f"    <lastBuildDate>{format_datetime(now_kst)}</lastBuildDate>",
        '    <atom:link href="https://pubsubhubbub.appspot.com/" rel="hub" />',
        f'    <atom:link href="{SITE}/rss.xml" rel="self" type="application/rss+xml" />',
    ]

    for idx, it in enumerate(selected):
        pub_dt = now_kst - timedelta(seconds=idx * 15)
        lines.extend([
            "    <item>",
            f"      <title>{xml_escape(it['title'])}</title>",
            f"      <link>{xml_escape(it['url'])}</link>",
            f'      <guid isPermaLink="true">{xml_escape(it["url"])}</guid>',
            f"      <category>{xml_escape(it['cat'])}</category>",
            f"      <pubDate>{format_datetime(pub_dt)}</pubDate>",
            f"      <description>{xml_escape(it['description'])}</description>",
            "    </item>",
        ])

    lines.extend(["  channel_end", "</rss>", ""])
    lines[-3] = "  </channel>"
    xml_text = "\n".join(lines)

    root_el = ET.fromstring(xml_text.encode("utf-8"))
    parsed_items = root_el.findall("./channel/item")
    assert len(parsed_items) == len(selected), f"Expected {len(selected)} RSS items, got {len(parsed_items)}"

    out_path = root / "rss.xml"
    out_path.write_text(xml_text, encoding="utf-8")
    return {
        "rss_path": str(out_path),
        "total_active_candidates": len(items),
        "rss_items_written": len(selected),
        "w21_in_rss": sum(1 for x in selected if x["tier"] == 17),
        "w20_in_rss": sum(1 for x in selected if x["tier"] == 16),
        "w19_in_rss": sum(1 for x in selected if x["tier"] == 15),
        "w18_in_rss": sum(1 for x in selected if x["tier"] == 14),
        "w17_in_rss": sum(1 for x in selected if x["tier"] == 13),
        "w16_in_rss": sum(1 for x in selected if x["tier"] == 12),
        "w15_in_rss": sum(1 for x in selected if x["tier"] == 11),
        "w14_in_rss": sum(1 for x in selected if x["tier"] == 10),
        "w12_in_rss": sum(1 for x in selected if x["tier"] == 9),
        "w11_in_rss": sum(1 for x in selected if x["tier"] == 8),
        "w10_in_rss": sum(1 for x in selected if x["tier"] == 7),
        "w9_in_rss": sum(1 for x in selected if x["tier"] == 6),
        "w8_in_rss": sum(1 for x in selected if x["tier"] == 5),
        "w7_in_rss": sum(1 for x in selected if x["tier"] == 4),
        "naver150_in_rss": sum(1 for x in selected if x["tier"] == 3),
        "refresh50_in_rss": sum(1 for x in selected if x["tier"] == 2),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("/Users/whitesmile/Developer/emfls.github.io"))
    ap.add_argument("--ops-dir", type=Path, default=Path("/Users/whitesmile/Developer/emfls-ops"))
    ap.add_argument("--limit", type=int, default=100)
    args = ap.parse_args()
    res = build_rss(args.root.resolve(), args.ops_dir.resolve() if args.ops_dir else None, args.limit)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
