#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lightweight fast QA for changed/added HTML files:
JS syntax (Node vm.Script batch + node --check for modules), broken internal links, JSON-LD, and .innerHTML guard.
Supports full changed set (default) or --files / --sample-limit.
"""
from __future__ import annotations

import argparse
import json
import posixpath
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit
from lxml import html

ORIGIN = "https://emfls.github.io"
DRAFT = "util/ca-2026-cra-tax-rrsp-tfsa-real-estate-calculators/index.html"


def strict_json(text: str):
    def unique(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key: {k}")
            out[k] = v
        return out

    return json.loads(text, object_pairs_hook=unique)


def public_url(path: str) -> str:
    if path.endswith("/index.html"):
        return ORIGIN + "/" + quote(path[:-len("index.html")], safe="/")
    return ORIGIN + "/" + quote(path if path != "index.html" else "", safe="/")


def resolve_link(base: str, href: str, files: set[str], dirs: set[str]):
    try:
        target = urlsplit(urljoin(base, href))
    except ValueError:
        return None
    if target.scheme not in {"http", "https"} or target.netloc != "emfls.github.io":
        return None
    path = unicodedata.normalize("NFC", "/" + posixpath.normpath(unquote(target.path or "/")).lstrip("/"))
    relative = path.lstrip("/")
    directory_index = relative + ("/" if relative else "") + "index.html"
    if target.path.endswith("/") or relative in dirs:
        relative = directory_index
    elif relative not in files and directory_index in files:
        relative = directory_index
    return relative, unquote(target.fragment), path


def find_added_innerhtml_files(root: Path, base: str, target_set: set[str]) -> list[str]:
    diff_proc = subprocess.run(
        ["git", "-c", "core.quotepath=false", "-C", str(root), "diff", "-U0", base],
        capture_output=True,
        text=True,
        check=True,
    )
    flagged = set()
    cur_file = None
    for line in diff_proc.stdout.splitlines():
        if line.startswith("+++ b/"):
            cur_file = unicodedata.normalize("NFC", line[6:].strip())
        elif line.startswith("+") and not line.startswith("+++") and cur_file in target_set:
            if cur_file.endswith(".html") and cur_file != DRAFT and ".innerHTML" in line:
                flagged.add(cur_file)
    # Also check untracked new HTML files directly
    untracked = {
        unicodedata.normalize("NFC", f)
        for f in subprocess.check_output(
            ["git", "-c", "core.quotepath=false", "-C", str(root), "ls-files", "--others", "--exclude-standard"],
            text=True,
        ).splitlines()
    }
    for rel in (untracked & target_set):
        if rel.endswith(".html") and rel != DRAFT and (root / rel).exists():
            if ".innerHTML" in (root / rel).read_text(encoding="utf-8", errors="ignore"):
                flagged.add(rel)
    return sorted(flagged)


def check_files(root: Path, targets: list[str], node_bin: str, base: str = "HEAD") -> dict:
    tracked = {
        unicodedata.normalize("NFC", f)
        for f in subprocess.check_output(
            ["git", "-c", "core.quotepath=false", "-C", str(root), "ls-files"], text=True
        ).splitlines()
    }
    untracked = {
        unicodedata.normalize("NFC", f)
        for f in subprocess.check_output(
            ["git", "-c", "core.quotepath=false", "-C", str(root), "ls-files", "--others", "--exclude-standard"],
            text=True,
        ).splitlines()
    }
    files = tracked | untracked
    dirs = {f.rsplit("/", 1)[0] for f in files if "/" in f}

    target_set = set(targets)
    innerhtml_errors = find_added_innerhtml_files(root, base, target_set)
    js_errors, link_errors, jsonld_errors = [], [], []
    classic_js_unique: dict[str, tuple[str, int]] = {}
    module_js_unique: dict[str, tuple[str, int]] = {}
    total_js_blocks = 0

    for rel in targets:
        p = root / rel
        if not p.exists() or not rel.endswith(".html") or rel == DRAFT or rel.startswith("scripts/templates/"):
            continue
        raw = p.read_text(encoding="utf-8")
        doc = html.document_fromstring(raw)
        base_url = public_url(rel)
        for href in doc.xpath("//a[@href]/@href|//area[@href]/@href"):
            hit = resolve_link(base_url, href.strip(), files, dirs)
            if not hit:
                continue
            target, _, url_path = hit
            if target != DRAFT and target not in files:
                link_errors.append({"source": rel, "href": href, "resolved": url_path})
        for s_idx, sc in enumerate(doc.xpath("//script"), 1):
            stype = (sc.get("type") or "").strip().lower()
            if stype == "application/ld+json":
                try:
                    strict_json(sc.text or "")
                except Exception as e:
                    jsonld_errors.append({"source": rel, "script": s_idx, "error": str(e)})
            elif not sc.get("src") and stype in {"", "text/javascript", "application/javascript", "module"}:
                code = (sc.text or "").strip()
                if code:
                    total_js_blocks += 1
                    if stype == "module":
                        module_js_unique.setdefault(code, (rel, s_idx))
                    else:
                        classic_js_unique.setdefault(code, (rel, s_idx))

    with tempfile.TemporaryDirectory(prefix="emfls-jsqa-") as td:
        td_p = Path(td)
        if classic_js_unique:
            items = [{"source": rel, "script": s_idx, "code": code} for code, (rel, s_idx) in classic_js_unique.items()]
            payload_f = td_p / "batch.json"
            payload_f.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
            runner = (
                "const fs=require('fs'),vm=require('vm');"
                "const items=JSON.parse(fs.readFileSync(process.argv[1],'utf8'));"
                "const errs=[];"
                "for(const it of items){try{new vm.Script(it.code);}catch(e){errs.push({source:it.source,script:it.script,error:String(e.message||e).slice(0,240)});}}"
                "process.stdout.write(JSON.stringify(errs));"
            )
            proc = subprocess.run([node_bin, "-e", runner, str(payload_f)], capture_output=True, text=True, check=True)
            js_errors.extend(json.loads(proc.stdout or "[]"))

        for m_i, (code, (rel, s_idx)) in enumerate(module_js_unique.items()):
            mf = td_p / f"mod_{m_i}.mjs"
            mf.write_text(code, encoding="utf-8")
            proc = subprocess.run([node_bin, "--check", str(mf)], capture_output=True, text=True)
            if proc.returncode != 0:
                js_errors.append({"source": rel, "script": s_idx, "error": proc.stderr.strip()[:240]})

    return {
        "checked_html": len(targets),
        "checked_js_blocks": total_js_blocks,
        "unique_js_checked": len(classic_js_unique) + len(module_js_unique),
        "js_errors": js_errors,
        "link_errors": link_errors,
        "jsonld_errors": jsonld_errors,
        "innerhtml_errors": innerhtml_errors,
        "ok": not (js_errors or link_errors or jsonld_errors or innerhtml_errors),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--base", default="HEAD")
    ap.add_argument("--files", nargs="*", help="Optional explicit relative HTML paths to check")
    ap.add_argument("--sample-limit", type=int, default=0, help="Optional max modified files to check (always includes untracked/new)")
    args = ap.parse_args()
    root = args.root.resolve()

    if args.files:
        targets = sorted({unicodedata.normalize("NFC", f) for f in args.files if f.endswith(".html")})
    else:
        diff = subprocess.check_output(
            ["git", "-c", "core.quotepath=false", "-C", str(root), "diff", "--name-only", "--diff-filter=AM", args.base],
            text=True,
        ).splitlines()
        untracked = subprocess.check_output(
            ["git", "-c", "core.quotepath=false", "-C", str(root), "ls-files", "--others", "--exclude-standard"],
            text=True,
        ).splitlines()
        new_html = sorted({unicodedata.normalize("NFC", f) for f in untracked if f.endswith(".html")})
        mod_html = sorted({unicodedata.normalize("NFC", f) for f in diff if f.endswith(".html")} - set(new_html))
        if args.sample_limit and args.sample_limit > 0 and len(mod_html) > args.sample_limit:
            step = max(1, len(mod_html) // args.sample_limit)
            mod_html = mod_html[::step][: args.sample_limit]
        targets = sorted(set(new_html) | set(mod_html))

    node_bin = shutil.which("node") or "/Users/whitesmile/.nvm/versions/node/v24.16.0/bin/node"
    res = check_files(root, targets, node_bin, base=args.base)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    raise SystemExit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
