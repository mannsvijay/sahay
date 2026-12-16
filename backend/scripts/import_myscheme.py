#!/usr/bin/env python3
"""Build Sahay's tier-2 scheme catalog from myScheme (myscheme.gov.in).

Catalog schemes are NOT rule-checked. Sahay uses them for Q&A (RAG) and for a
"more schemes to look at" list. Eligibility is still decided only for tier-1 schemes.

  python scripts/import_myscheme.py crawl --limit 30          # live pages (playwright)
  python scripts/import_myscheme.py crawl --hindi --delay 2   # everything, English + Hindi
  python scripts/import_myscheme.py pdfs path/to/gov_myscheme # offline PDF snapshot
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TIER1_DIR = ROOT / "app" / "data" / "schemes"
OUT = ROOT / "app" / "data" / "catalog"
SKIP_LOG = ROOT / "catalog_skipped_as_tier1.txt"
BASE = "https://www.myscheme.gov.in"
UA = "SahayCatalogBot/1.0 (student project; contact: you@example.com)"  # put your email here
MAX_SECTION = 6000

HEADINGS = {
    "en": {"Details": "details", "Benefits": "benefits", "Eligibility": "eligibility",
           "Exclusions": "exclusions", "Application Process": "application_process",
           "Documents Required": "documents", "Frequently Asked Questions": "faq",
           "Sources And References": "references"},
    # Best guess: compare with one live /hi/ page; fix any heading whose section comes out empty.
    "hi": {"विवरण": "details", "लाभ": "benefits", "पात्रता": "eligibility",
           "बहिष्करण": "exclusions", "आवेदन प्रक्रिया": "application_process",
           "आवश्यक दस्तावेज़": "documents", "अक्सर पूछे जाने वाले प्रश्न": "faq",
           "स्रोत और संदर्भ": "references"},
}

STATES = ["Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar",
          "Chandigarh", "Chhattisgarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa",
          "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka",
          "Kerala", "Ladakh", "Lakshadweep", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
          "Mizoram", "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan", "Sikkim",
          "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal"]

CATEGORY_PATTERNS = {
    "agriculture": r"farmer|kisan|krishi|crop|agricultur|livestock|dairy|fisher|horticult|irrigat",
    "education": r"student|scholarship|school|college|education|tuition|hostel|coaching",
    "health": r"health|hospital|medical|treatment|disease|patient",
    "housing": r"housing|house|awas|shelter|dwelling",
    "business": r"entrepreneur|business|enterprise|msme|startup|self-employ|vendor",
    "employment": r"employment|skill|training|apprentice|\bjob|wage|labour|worker",
    "pension": r"pension|old age|senior citizen|elderly",
    "women_child": r"women|woman|girl|widow|mother|pregnan|maternity|\bchild",
    "disability": r"disab|divyang|handicap|blind|deaf",
    "social_welfare": r"scheduled caste|scheduled tribe|\bobc\b|minorit|below poverty|\bbpl\b",
    "finance_insurance": r"insurance|bank account|savings|deposit|credit|loan",
}
AMOUNT_RE = re.compile(r"(?:₹|\brs\.?|\binr)\s*([\d,]+(?:\.\d+)?)\s*(lakh|lac|crore)?", re.I)


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def scheme_id(slug: str) -> str:
    return "ms_" + re.sub(r"[^a-z0-9]+", "_", slug.lower()).strip("_")


def split_sections(text: str, lang: str = "en") -> tuple[str, dict]:
    heads = HEADINGS[lang]
    pattern = re.compile(r"^[ \t]*(" + "|".join(map(re.escape, heads)) + r")[ \t]*$", re.M | re.I)
    lookup = {h.lower(): k for h, k in heads.items()}
    parts = pattern.split(text)
    out: dict[str, str] = {}
    for name, body in zip(parts[1::2], parts[2::2]):
        key = lookup[name.strip().lower()]
        body = re.sub(r"\n{3,}", "\n\n", body).strip()
        if body and key not in out:
            out[key] = body[:MAX_SECTION]
    if not out and text.strip():
        out["details"] = text.strip()[:MAX_SECTION]
    return parts[0].strip(), out


def detect_state(head: str) -> str | None:
    m = re.search(r"Government of ([A-Za-z &]+)", head)
    if m:
        for s in STATES:
            if m.group(1).strip().lower().startswith(s.lower()):
                return s
    for s in sorted(STATES, key=len, reverse=True):
        if re.search(r"(?<!New )\b" + re.escape(s) + r"\b", head, re.I):
            return s
    return None


def classify(text: str) -> list[str]:
    text = text.lower()
    hits = {c: len(re.findall(p, text)) for c, p in CATEGORY_PATTERNS.items()}
    cats = sorted((c for c, n in hits.items() if n >= 2), key=lambda c: -hits[c])
    if not cats and any(hits.values()):
        cats = [max(hits, key=hits.get)]
    return cats[:4]


def amounts(text: str) -> list[int]:
    found = set()
    for num, unit in AMOUNT_RE.findall(text):
        try:
            v = float(num.replace(",", ""))
        except ValueError:
            continue
        v *= {"lakh": 1e5, "lac": 1e5, "crore": 1e7}.get((unit or "").lower(), 1)
        found.add(int(v))
    return sorted(found)


def tier1_index() -> tuple[set, set]:
    """Short strings (names/aliases) and myScheme slugs already in tier-1 files."""
    names, slugs = set(), set()
    for f in TIER1_DIR.rglob("*.json"):
        raw = f.read_text(encoding="utf-8")
        slugs.update(re.findall(r"myscheme\.gov\.in/(?:[a-z]{2}/)?schemes/([\w-]+)", raw))
        stack = [json.loads(raw)]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                stack.extend(x.values())
            elif isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, str) and 3 < len(x) <= 60:
                names.add(norm(x))
    return names, slugs


def looks_like_tier1(title: str, names: set) -> bool:
    t = norm(title)
    return t in names or any(len(n) >= 8 and (n in t or t in n) for n in names)


def log_skip(slug: str, title: str) -> None:
    with SKIP_LOG.open("a", encoding="utf-8") as f:
        f.write(f"{slug}\t{title}\n")


def build_record(slug: str, texts: dict, source: str, fetched: str | None) -> dict:
    title, body = texts["en"]
    head, sec = split_sections(body, "en")
    state = detect_state(head or body[:1500])
    rec = {
        "id": scheme_id(slug),
        "tier": "catalog",
        "name": {"en": title},
        "level": "state" if state else "central",
        "state": state,
        "categories": classify(" ".join(sec.values())),
        "sections": {"en": sec},
        "amounts_mentioned_inr": amounts(" ".join(sec.get(k, "") for k in ("benefits", "eligibility"))),
        "source_url": f"{BASE}/schemes/{slug}",
        "source": source,
        "fetched_on": fetched,
        "verified_by": None,
    }
    if "hi" in texts:
        title_hi, body_hi = texts["hi"]
        rec["name"]["hi"] = title_hi
        rec["sections"]["hi"] = split_sections(body_hi, "hi")[1]
    return rec


def save(rec: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{rec['id']}.json").write_text(
        json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
        return r.read()


def sitemap_slugs() -> list[str]:
    todo, seen, slugs = [f"{BASE}/sitemap.xml"], set(), set()
    while todo:
        url = todo.pop()
        if url in seen:
            continue
        seen.add(url)
        for el in ET.fromstring(fetch(url)).iter():
            if el.tag.endswith("loc") and el.text:
                loc = el.text.strip()
                if loc.endswith(".xml"):
                    todo.append(loc)
                elif m := re.search(r"myscheme\.gov\.in/schemes/([\w-]+)/?$", loc):
                    slugs.add(m.group(1))
    return sorted(slugs)


def crawl(args) -> None:
    from playwright.sync_api import sync_playwright

    robots = urllib.robotparser.RobotFileParser(f"{BASE}/robots.txt")
    robots.read()
    names, t1_slugs = tier1_index()
    slugs = sitemap_slugs()
    print(f"{len(slugs)} scheme pages in sitemap")
    if args.limit:
        slugs = slugs[: args.limit]
    today = dt.date.today().isoformat()
    langs = ["en", "hi"] if args.hindi else ["en"]
    done = skipped = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(user_agent=UA)
        for i, slug in enumerate(slugs, 1):
            if slug in t1_slugs or (not args.refresh and (OUT / f"{scheme_id(slug)}.json").exists()):
                skipped += 1
                continue
            texts = {}
            for lang in langs:
                url = f"{BASE}/{'hi/' if lang == 'hi' else ''}schemes/{slug}"
                if not robots.can_fetch(UA, url):
                    continue
                try:
                    page.goto(url, wait_until="networkidle", timeout=60_000)
                    title = page.locator("h1").first.inner_text(timeout=15_000).strip()
                    main = page.locator("main")
                    body = main.first.inner_text() if main.count() else page.inner_text("body")
                    texts[lang] = (title, body)
                except Exception as e:  # one bad page shouldn't stop the run
                    print(f"  ! {slug} [{lang}] {e.__class__.__name__}", file=sys.stderr)
                time.sleep(args.delay)
            if "en" in texts:
                rec = build_record(slug, texts, "myScheme (live page)", today)
                if looks_like_tier1(rec["name"]["en"], names):
                    log_skip(slug, rec["name"]["en"])
                    skipped += 1
                    continue
                save(rec)
                done += 1
            if i % 25 == 0:
                print(f"  {i}/{len(slugs)}  saved {done}  skipped {skipped}")
        browser.close()
    print(f"saved {done}, skipped {skipped} -> {OUT}")


def from_pdfs(args) -> None:
    from pypdf import PdfReader

    names, t1_slugs = tier1_index()
    done = 0
    for f in sorted(Path(args.folder).rglob("*.pdf")):
        slug = re.sub(r"\s*copy$", "", f.stem).strip()
        if slug in t1_slugs:
            continue
        text = "\n".join((pg.extract_text() or "") for pg in PdfReader(f).pages)
        lines = [l.strip() for l in text.splitlines() if len(l.strip()) > 6]
        title = lines[0] if lines else slug
        if looks_like_tier1(title, names):
            log_skip(slug, title)
            continue
        save(build_record(slug, {"en": (title, text)}, "gov_myscheme PDF snapshot (re-crawl to refresh)", None))
        done += 1
    print(f"saved {done} -> {OUT}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("crawl")
    c.add_argument("--limit", type=int, default=0)
    c.add_argument("--delay", type=float, default=2.0, help="seconds between page loads")
    c.add_argument("--hindi", action="store_true", help="also fetch the /hi/ page")
    c.add_argument("--refresh", action="store_true", help="re-fetch schemes already saved")
    c.set_defaults(func=crawl)
    p = sub.add_parser("pdfs")
    p.add_argument("folder")
    p.set_defaults(func=from_pdfs)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()