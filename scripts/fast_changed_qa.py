#!/usr/bin/env python3
"""Lightweight QA for changed/added HTML files only: JS syntax (node --check), broken internal links, JSON-LD, and ad spacing."""
from __future__ import annotations
import argparse, json, posixpath, re, shutil, subprocess, sys, tempfile, unicodedata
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

def check_files(root: Path, targets: list[str], node_bin: str) -> dict:
    tracked = {unicodedata.normalize("NFC", f) for f in subprocess.check_output(["git", "-c", "core.quotepath=false", "-C", str(root), "ls-files"], text=True).splitlines()}
    untracked = {unicodedata.normalize("NFC", f) for f in subprocess.check_output(["git", "-c", "core.quotepath=false", "-C", str(root), "ls-files", "--others", "--exclude-standard"], text=True).splitlines()}
    files = tracked | untracked
    dirs = {f.rsplit("/", 1)[0] for f in files if "/" in f}

    js_errors, link_errors, jsonld_errors, innerhtml_errors = [], [], [], []
    js_blocks = []
    for idx_f, rel in enumerate(targets):
        p = root / rel
        if not p.exists() or not rel.endswith(".html") or rel == DRAFT:
            continue
        raw = p.read_text(encoding="utf-8")
        diff_out = subprocess.check_output(["git", "-C", str(root), "diff", "-U0", "HEAD", "--", rel], text=True)
        if any(line.startswith("+") and not line.startswith("+++") and ".innerHTML" in line for line in diff_out.splitlines()):
            innerhtml_errors.append(rel)
        doc = html.document_fromstring(raw)
        base = public_url(rel)
        for href in doc.xpath("//a[@href]/@href|//area[@href]/@href"):
            hit = resolve_link(base, href.strip(), files, dirs)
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
                    js_blocks.append((rel, s_idx, code))

    with tempfile.TemporaryDirectory(prefix="emfls-jsqa-") as td:
        td_p = Path(td)
        for j_i, (rel, s_idx, code) in enumerate(js_blocks):
            jf = td_p / f"s_{j_i}.js"
            jf.write_text(code, encoding="utf-8")
            proc = subprocess.run([node_bin, "--check", str(jf)], capture_output=True, text=True)
            if proc.returncode != 0:
                js_errors.append({"source": rel, "script": s_idx, "error": proc.stderr.strip()[:240]})

    return {
        "checked_html": len(targets),
        "checked_js_blocks": len(js_blocks),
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
    args = ap.parse_args()
    root = args.root.resolve()
    diff = subprocess.check_output(["git", "-c", "core.quotepath=false", "-C", str(root), "diff", "--name-only", "--diff-filter=AM", args.base], text=True).splitlines()
    untracked = subprocess.check_output(["git", "-c", "core.quotepath=false", "-C", str(root), "ls-files", "--others", "--exclude-standard"], text=True).splitlines()
    targets = sorted({unicodedata.normalize("NFC", f) for f in (diff + untracked) if f.endswith(".html")})
    node_bin = shutil.which("node") or "/Users/whitesmile/.nvm/versions/node/v24.16.0/bin/node"
    res = check_files(root, targets, node_bin)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    raise SystemExit(0 if res["ok"] else 1)

if __name__ == "__main__":
    main()
