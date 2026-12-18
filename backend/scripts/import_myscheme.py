#!/usr/bin/env python3
"""Build Sahay's tier-2 scheme catalog from myScheme (myscheme.gov.in).

Catalog schemes are NOT rule-checked. Sahay uses them for Q&A (RAG) and for a
"more schemes to look at" list. Eligibility is still decided only for tier-1 schemes.

  python scripts/import_myscheme.py crawl                     # everything (resumable)
  python scripts/import_myscheme.py crawl --limit 30          # small test run
  python scripts/import_myscheme.py crawl --slugs t.txt --no-hf --no-search   # only the schemes in t.txt
  python scripts/import_myscheme.py pdfs path/to/gov_myscheme # offline PDF snapshot

A stopped crawl can be resumed by running the same command again: schemes
already saved are skipped (use --refresh to fetch them again). The crawl stops
by itself if myScheme starts refusing or returning blank pages.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.robotparser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TIER1_DIR = ROOT / "app" / "data" / "schemes"
OUT = ROOT / "app" / "data" / "catalog"
DEBUG_DIR = ROOT / "catalog_debug"
SKIP_LOG = ROOT / "catalog_skipped_as_tier1.txt"
BASE = "https://www.myscheme.gov.in"
HF_DATASET = "shrijayan/gov_myscheme"
UA = "SahayCatalogBot/1.0 (student project; contact: you@example.com)"  # put your email here
MAX_SECTION = 6000
MIN_MATCH = 8          # names shorter than this never count as duplicates
MIN_OVERLAP = 0.5      # a matching name must cover at least half of the other name
MIN_HINDI = 0.3        # share of Devanagari letters needed to keep text as Hindi
MIN_BODY = 200         # a page with less text than this counts as a failed (blank) load
RETRY_WAIT = 60        # seconds to wait before retrying a failed page
MAX_FAILS_IN_ROW = 8   # stop the crawl after this many failed schemes in a row
RECYCLE_EVERY = 100    # restart the browser every N schemes
BLOCK_CODES = {403, 429, 503}
SLUG_RE = re.compile(r"[A-Za-z0-9][\w-]*")

# Links that are part of myScheme's own page frame, not the scheme's official sources.
FRAME_HOSTS = {"myscheme.gov.in", "digitalindia.gov.in", "dic.gov.in", "digilocker.gov.in",
               "umang.gov.in", "india.gov.in", "mygov.in", "data.gov.in", "igod.gov.in"}
SOCIAL_HOSTS = ("facebook.com", "twitter.com", "x.com", "linkedin.com", "instagram.com",
                "youtube.com", "whatsapp.com", "t.me")

HEADINGS = {
    "en": {"Details": "details", "Benefits": "benefits", "Eligibility": "eligibility",
           "Exclusions": "exclusions", "Application Process": "application_process",
           "Documents Required": "documents", "Frequently Asked Questions": "faq",
           "Sources And References": "references"},
    # From a live /hi/ page, plus common alternative spellings.
    "hi": {"विवरण": "details", "लाभ": "benefits", "पात्रता": "eligibility",
           "अपवाद": "exclusions", "बहिष्करण": "exclusions",
           "आवेदन प्रक्रिया": "application_process",
           "आवश्यक दस्तावेज़": "documents", "आवश्यक दस्तावेज": "documents",
           "अधिकतर पूछे जाने वाले सवाल": "faq", "अक्सर पूछे जाने वाले प्रश्न": "faq",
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
FOOTER_RE = re.compile(r"^[ \t]*(Was this helpful\?|क्या यह मददगार था\?|क्या यह उपयोगी था\?)", re.M)


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _canon(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("&", " and ")).strip().lower()


STATE_BY_CANON = {_canon(s): s for s in STATES}


def clean(s: str) -> str:
    s = s.replace("\ufeff", "").replace("\u200b", "").replace("\xa0", " ")
    s = re.sub(r"[ \t]+\n", "\n", s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def mostly_hindi(s: str) -> bool:
    letters = re.findall(r"[A-Za-z\u0900-\u097F]", s or "")
    if not letters:
        return False
    deva = sum(1 for c in letters if "\u0900" <= c <= "\u097F")
    return deva / len(letters) >= MIN_HINDI


def scheme_id(slug: str) -> str:
    return "ms_" + re.sub(r"[^a-z0-9]+", "_", slug.lower()).strip("_")


def split_sections(text: str, lang: str = "en") -> tuple[str, dict]:
    """Split page text into sections. Returns (header text, {section: text}).

    myScheme pages start with a menu that repeats every section name. The real
    content starts at the LAST "Details" heading; the text just before it is the
    header (scheme name, state or ministry, tags). The page footer is cut off.
    """
    text = FOOTER_RE.split(clean(text), maxsplit=1)[0]
    heads = HEADINGS[lang]
    pattern = re.compile(r"^[ \t]*(" + "|".join(map(re.escape, heads)) + r")[ \t]*$", re.M | re.I)
    lookup = {h.lower(): k for h, k in heads.items()}
    parts = pattern.split(text)
    keys = [lookup[n.strip().lower()] for n in parts[1::2]]
    bodies = parts[2::2]
    start = max((i for i, k in enumerate(keys) if k == "details"), default=0)
    head = parts[0] + ("\n" + bodies[start - 1] if start > 0 else "")
    out: dict[str, str] = {}
    for key, body in zip(keys[start:], bodies[start:]):
        body = clean(body)
        if body and key not in out:
            out[key] = body[:MAX_SECTION]
    faq = out.get("faq")
    if faq and all(l.strip().endswith("?") for l in faq.splitlines() if l.strip()):
        del out["faq"]  # only the questions were captured; answers are folded shut on the page
    if not out and text.strip():
        out["details"] = clean(text)[:MAX_SECTION]
    return clean(head), out


def detect_state(head: str) -> str | None:
    lines = [l.strip() for l in head.splitlines() if l.strip()]
    for l in lines:  # myScheme puts the state name on its own line
        if s := STATE_BY_CANON.get(_canon(l)):
            return s
    if any(re.match(r"ministry of\b", l, re.I) for l in lines):
        return None  # central scheme
    m = re.search(r"Government of ([A-Za-z &]+)", head)
    if m:
        g = _canon(m.group(1))
        for c, s in STATE_BY_CANON.items():
            if g.startswith(c):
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


def _strings(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)
    elif isinstance(x, str):
        yield x


def tier1_index() -> tuple[set, set]:
    """Scheme names/aliases and myScheme slugs already in tier-1 files.

    Only top-level fields whose key contains "name" or "alias" count, so
    categories, document names and step text can't cause false duplicates.
    """
    names, slugs = set(), set()
    for f in TIER1_DIR.rglob("*.json"):
        raw = f.read_text(encoding="utf-8")
        slugs.update(re.findall(r"myscheme\.gov\.in/(?:[a-z]{2}/)?schemes/([\w-]+)", raw))
        data = json.loads(raw)
        if not isinstance(data, dict):
            continue
        for key, value in data.items():
            if "name" in key.lower() or "alias" in key.lower():
                for s in _strings(value):
                    if 3 < len(s) <= 120:
                        names.add(norm(s))
    if not names:
        print("  warning: no name/alias fields found in tier-1 files; duplicate check uses slugs only")
    return names, slugs


def looks_like_tier1(title: str, names: set) -> bool:
    t = norm(title)
    if len(t) < MIN_MATCH:
        return False
    if t in names:
        return True
    for n in names:
        if len(n) < MIN_MATCH:
            continue
        if n in t and len(n) >= MIN_OVERLAP * len(t):
            return True
        if t in n and len(t) >= MIN_OVERLAP * len(n):
            return True
    return False


def log_skip(slug: str, title: str) -> None:
    with SKIP_LOG.open("a", encoding="utf-8") as f:
        f.write(f"{slug}\t{title}\n")


def write_debug(slug: str, title: str, body: str) -> None:
    DEBUG_DIR.mkdir(exist_ok=True)
    (DEBUG_DIR / f"{slug}.txt").write_text(f"TITLE: {title}\n\n{body}", encoding="utf-8")


def page_title(page, slug: str) -> str:
    """First non-empty <h1>, else the browser tab title, else the slug."""
    try:
        page.wait_for_selector("h1", timeout=15_000)
    except Exception:
        pass
    for h in page.locator("h1").all_inner_texts():
        h = " ".join(clean(h).split())
        if len(h) > 3:
            return h
    t = re.sub(r"\s*[|\-–]\s*myScheme.*$", "", page.title() or "", flags=re.I).strip()
    return t if len(t) > 3 else slug


def official_links(pairs: list) -> list[dict]:
    """Keep the scheme's own links (guidelines, official website); drop myScheme's frame and social links."""
    out, seen = [], set()
    for text, href in pairs:
        if not isinstance(href, str) or not href.startswith("http"):
            continue
        host = re.sub(r"^https?://", "", href).split("/")[0].split(":")[0].lower()
        host = host[4:] if host.startswith("www.") else host
        if host in FRAME_HOSTS or any(host == s or host.endswith("." + s) for s in SOCIAL_HOSTS):
            continue
        if href in seen:
            continue
        seen.add(href)
        label = " ".join(clean(text or "").split())[:80] or host
        out.append({"text": label, "url": href})
    return out[:10]


def page_links(page) -> list[dict]:
    scope = "main a[href]" if page.locator("main").count() else "a[href]"
    try:
        pairs = page.eval_on_selector_all(scope, "els => els.map(e => [e.innerText, e.href])")
    except Exception:
        return []
    return official_links(pairs)


def build_record(slug: str, texts: dict, source: str, fetched: str | None,
                 links: list | None = None) -> dict:
    title, body = texts["en"]
    head, sec = split_sections(body, "en")
    state = detect_state(head)
    rec = {
        "id": scheme_id(slug),
        "tier": "catalog",
        "name": {"en": title},
        "level": "state" if state else "central",
        "state": state,
        "categories": classify(" ".join(sec.values())),
        "sections": {"en": sec},
        "amounts_mentioned_inr": amounts(" ".join(sec.get(k, "") for k in ("benefits", "eligibility"))),
        "official_links": links or [],
        "source_url": f"{BASE}/schemes/{slug}",
        "source": source,
        "fetched_on": fetched,
        "verified_by": None,
    }
    if "hi" in texts:
        # myScheme's Hindi pages often keep the scheme text in English; keep only real Hindi.
        title_hi, body_hi = texts["hi"]
        hi_secs = {k: v for k, v in split_sections(body_hi, "hi")[1].items() if mostly_hindi(v)}
        if mostly_hindi(title_hi):
            rec["name"]["hi"] = title_hi
        if hi_secs:
            rec["sections"]["hi"] = hi_secs
    return rec


def save(rec: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{rec['id']}.json").write_text(
        json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------- where the list of scheme names comes from ----------

def file_slugs(path: str) -> set[str]:
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    return {l.strip() for l in lines if SLUG_RE.fullmatch(l.strip())}


def hf_slugs() -> set[str]:
    """Scheme names from the gov_myscheme dataset's file list (only the list is read, no download)."""
    try:
        from huggingface_hub import HfApi
        files = HfApi().list_repo_files(HF_DATASET, repo_type="dataset")
    except Exception as e:
        print(f"  could not read the dataset file list ({e.__class__.__name__})")
        return set()
    out = set()
    for f in files:
        if f.lower().endswith(".pdf"):
            slug = re.sub(r"\s*copy$", "", Path(f).stem).strip()
            if SLUG_RE.fullmatch(slug):
                out.add(slug)
    return out


def harvest_slugs(page, robots, max_pages: int, delay: float) -> set[str]:
    """Collect scheme links from myScheme's search page (links on the page + data it loads)."""
    found: set[str] = set()
    url = f"{BASE}/search"
    if not robots.can_fetch(UA, url):
        print("  robots.txt does not allow the search page; skipping it")
        return found

    def on_response(resp):
        if "json" not in (resp.headers.get("content-type") or ""):
            return
        try:
            data = resp.json()
        except Exception:
            return
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                s = x.get("slug")
                if isinstance(s, str) and SLUG_RE.fullmatch(s):
                    found.add(s)
                stack.extend(x.values())
            elif isinstance(x, list):
                stack.extend(x)

    page.on("response", on_response)
    try:
        page.goto(url, wait_until="networkidle", timeout=90_000)
        stalls = 0
        for _ in range(max_pages):
            hrefs = page.eval_on_selector_all("a[href*='/schemes/']", "els => els.map(e => e.getAttribute('href'))")
            for h in hrefs:
                if m := re.search(r"/schemes/([\w-]+)/?$", h or ""):
                    found.add(m.group(1))
            before = len(found)
            nxt = page.locator("button[aria-label*='next' i], a[aria-label*='next' i], "
                               "button:has-text('Next'), a:has-text('Next')")
            if not nxt.count():
                break
            try:
                nxt.first.click(timeout=10_000)
                page.wait_for_load_state("networkidle", timeout=60_000)
            except Exception:
                break
            time.sleep(delay)
            stalls = stalls + 1 if len(found) == before else 0
            if stalls >= 2:
                break
    except Exception as e:
        print(f"  search page problem ({e.__class__.__name__}); using what was found")
    finally:
        page.remove_listener("response", on_response)
    return found


def collect_slugs(args, page, robots) -> list[str]:
    slugs: set[str] = set()
    if args.slugs:
        s = file_slugs(args.slugs)
        print(f"  {len(s)} from {args.slugs}")
        slugs |= s
    if not args.no_hf:
        s = hf_slugs()
        print(f"  {len(s)} from the gov_myscheme dataset file list")
        slugs |= s
    if not args.no_search:
        pages = 3 if args.limit else args.search_pages
        s = harvest_slugs(page, robots, pages, args.delay)
        print(f"  {len(s)} from myScheme search pages")
        slugs |= s
    return sorted(slugs)


# ---------- commands ----------

class Blocked(Exception):
    pass


class Browser:
    """One browser, with a fresh tab/context that can be restarted when it gets stuck."""

    def __init__(self, playwright):
        self.browser = playwright.chromium.launch()
        self.context = None
        self.page = None
        self.restart()

    def restart(self):
        if self.context:
            try:
                self.context.close()
            except Exception:
                pass
        self.context = self.browser.new_context(user_agent=UA)
        self.page = self.context.new_page()

    def close(self):
        try:
            self.context.close()
        finally:
            self.browser.close()


def fetch_page(b: Browser, url: str, slug: str) -> tuple[str, str, list]:
    """Load one page. Raises Blocked on 403/429/503 and RuntimeError on a blank page."""
    resp = b.page.goto(url, wait_until="networkidle", timeout=60_000)
    status = resp.status if resp else 0
    if status in BLOCK_CODES:
        raise Blocked(f"HTTP {status}")
    title = page_title(b.page, slug)
    main = b.page.locator("main")
    body = main.first.inner_text() if main.count() else b.page.inner_text("body")
    if len(body.strip()) < MIN_BODY:
        raise RuntimeError(f"blank page (HTTP {status})")
    return title, body, page_links(b.page)


def crawl(args) -> None:
    from playwright.sync_api import sync_playwright

    robots = urllib.robotparser.RobotFileParser(f"{BASE}/robots.txt")
    robots.read()
    names, t1_slugs = tier1_index()
    today = dt.date.today().isoformat()
    langs = ["en", "hi"] if args.hindi else ["en"]
    done = skipped = not_scheme = failed = 0
    fails_in_row = fetched = 0
    stop_reason = ""
    with sync_playwright() as p:
        b = Browser(p)
        print("Finding scheme names...")
        slugs = collect_slugs(args, b.page, robots)
        print(f"{len(slugs)} scheme names in total")
        if args.limit:
            slugs = slugs[: args.limit]
        for i, slug in enumerate(slugs, 1):
            if slug in t1_slugs or (not args.refresh and (OUT / f"{scheme_id(slug)}.json").exists()):
                skipped += 1
                continue
            if fetched and fetched % RECYCLE_EVERY == 0:
                b.restart()
            fetched += 1
            texts, links = {}, []
            try:
                for lang in langs:
                    url = f"{BASE}/{'hi/' if lang == 'hi' else ''}schemes/{slug}"
                    if not robots.can_fetch(UA, url):
                        continue
                    for attempt in (1, 2):
                        try:
                            title, body, page_links_ = fetch_page(b, url, slug)
                            texts[lang] = (title, body)
                            if lang == "en":
                                links = page_links_
                            break
                        except Blocked:
                            raise
                        except Exception as e:
                            if attempt == 1:
                                print(f"  ! {slug} [{lang}] {e}; retrying in {RETRY_WAIT}s", file=sys.stderr)
                                time.sleep(RETRY_WAIT)
                                b.restart()
                            else:
                                print(f"  ! {slug} [{lang}] failed again: {e}", file=sys.stderr)
                    time.sleep(args.delay)
            except Blocked as e:
                stop_reason = f"myScheme refused the request ({e})."
                break

            if "en" not in texts:
                failed += 1
                fails_in_row += 1
                if fails_in_row >= MAX_FAILS_IN_ROW:
                    stop_reason = f"{MAX_FAILS_IN_ROW} schemes in a row failed to load."
                    break
                continue
            fails_in_row = 0

            rec = build_record(slug, texts, "myScheme (live page)", today, links)
            is_scheme = bool({"benefits", "eligibility"} & rec["sections"]["en"].keys())
            if args.debug or not is_scheme:
                write_debug(slug, *texts["en"])
                if "hi" in texts:
                    write_debug(slug + ".hi", *texts["hi"])
            if not is_scheme:
                print(f"  - {slug}: not a scheme page (text saved in catalog_debug)", file=sys.stderr)
                not_scheme += 1
                continue
            if looks_like_tier1(rec["name"]["en"], names):
                log_skip(slug, rec["name"]["en"])
                skipped += 1
                continue
            save(rec)
            done += 1
            if i % 25 == 0:
                print(f"  {i}/{len(slugs)}  saved {done}  skipped {skipped}  "
                      f"not-scheme {not_scheme}  failed {failed}")
        b.close()
    print(f"saved {done}, skipped {skipped}, not-scheme {not_scheme}, failed {failed} -> {OUT}")
    if stop_reason:
        print(f"\nSTOPPED EARLY: {stop_reason}\n"
              "myScheme may be limiting requests. Wait a few hours, then run the same command again;\n"
              "it continues where it stopped. Consider a longer --delay (e.g. --delay 6).")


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
    c.add_argument("--limit", type=int, default=0, help="only fetch this many schemes (for testing)")
    c.add_argument("--delay", type=float, default=4.0, help="seconds between page loads")
    c.add_argument("--hindi", action="store_true", help="also fetch the /hi/ page")
    c.add_argument("--refresh", action="store_true", help="re-fetch schemes already saved")
    c.add_argument("--slugs", help="text file with one myScheme scheme name per line")
    c.add_argument("--no-hf", action="store_true", help="don't use the gov_myscheme dataset's list")
    c.add_argument("--no-search", action="store_true", help="don't read myScheme's search page")
    c.add_argument("--search-pages", type=int, default=300, help="max search result pages to read")
    c.add_argument("--debug", action="store_true", help="save every page's text in catalog_debug/")
    c.set_defaults(func=crawl)
    p = sub.add_parser("pdfs")
    p.add_argument("folder")
    p.set_defaults(func=from_pdfs)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()