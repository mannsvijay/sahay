"""Deterministic, pattern-based profile extractor for Hindi, English and Hinglish.

Used (a) as the whole intake step when MOCK_LLM=true or the LLM is unavailable,
and (b) to fill fields the LLM left null. It only sets a field when the text
states it explicitly — it never guesses.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from app.models.schemas import STATES

DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
NEG = r"(?:nahi|nahin|nahee|nai|na|no|not|never|without|don'?t|doesn'?t|nhi|नहीं|नही|ना|न|मत)"

WORD_NUM = {
    "ek": 1, "do": 2, "teen": 3, "tin": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "che": 6,
    "saat": 7, "aath": 8, "nau": 9, "das": 10, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5,
    "छह": 6, "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "a": 1, "an": 1,
}
NUM = r"(\d+(?:\.\d+)?|ek|do|teen|tin|char|chaar|paanch|panch|chhe|saat|aath|nau|das|one|two|three|four|five|six|seven|eight|nine|ten|एक|दो|तीन|चार|पांच|पाँच|छह|सात|आठ|नौ|दस)"


@lru_cache
def _units() -> dict[str, Any]:
    p = Path(__file__).resolve().parent.parent / "data" / "units.json"
    return json.loads(p.read_text(encoding="utf-8"))


def to_number(tok: str) -> Optional[float]:
    tok = tok.strip().lower()
    if tok in WORD_NUM:
        return float(WORD_NUM[tok])
    try:
        return float(tok.replace(",", ""))
    except ValueError:
        return None


def normalise(text: str) -> str:
    t = text.translate(DEV_DIGITS)
    t = t.replace("₹", " rs ").replace("‍", "").replace("‌", "")
    t = re.sub(r"(\d),(\d)", r"\1\2", t)  # 1,50,000 -> 150000
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def _has(pattern: str, text: str) -> Optional[re.Match]:
    return re.search(pattern, text, flags=re.IGNORECASE)


def _negated(text: str, m: re.Match, before: int = 14, after: int = 22) -> bool:
    """True if a negation word appears just before or after the match."""
    pre = text[max(0, m.start() - before):m.start()]
    post = text[m.end():m.end() + after]
    return bool(re.search(r"(?<![\wऀ-ॿ])" + NEG + r"(?![\wऀ-ॿ])", pre + " | " + post, flags=re.IGNORECASE))


def _bool_cue(text: str, pattern: str) -> Optional[bool]:
    m = _has(pattern, text)
    if not m:
        return None
    return not _negated(text, m)


# ------------------------------------------------------------------ individual fields
def find_age(t: str) -> Optional[int]:
    pats = [
        r"(\d{1,3})\s*(?:-|\s)?\s*(?:saal|sal|saal ki|saal ka|years?|yrs?|yr|varsh|वर्ष|साल|बरस|baras)\b",
        r"(?:age|umar|umr|aayu|उम्र|आयु|उमर)\s*(?:is|hai|है|:|=)?\s*(\d{1,3})",
        r"(\d{1,3})\s*(?:साल|वर्ष)",
        r"\baged\s+(\d{1,3})",
        r"(?:\bi am|\bi'm|\bmain|\bmai|मैं)\s+(\d{1,3})(?=\s*(?:,|\.|$|and|aur|और|\s+(?:a|an|ek|year|years|saal|sal|साल|वर्ष|ka|ki|का|की)\b))",
    ]
    for p in pats:
        for m in re.finditer(p, t, flags=re.IGNORECASE):
            ctx = t[max(0, m.start() - 25):m.end() + 25].lower()
            # skip children's / daughter's ages and durations
            if re.search(r"(beti|beta|bachch|bachh|daughter|son|child|बेटी|बेटा|बच्च|पुत्री)", ctx) and not re.search(r"\b(main|mai|i am|i'm|meri umar|मैं|मेरी)\b", t[max(0, m.start() - 25):m.start()].lower()):
                continue
            if re.search(r"(se|since|for|pehle|पहले|से)\s*$", t[max(0, m.start() - 6):m.start()].lower()):
                continue
            v = int(m.group(1))
            if 1 <= v <= 120:
                return v
    return None


def find_gender(t: str) -> Optional[str]:
    tl = t.lower()
    if _has(r"\b(transgender|kinnar|hijra)\b|किन्नर|ट्रांसजेंडर", t):
        return "transgender"
    female = r"\b(woman|women|female|lady|girl|mahila|aurat|widow|vidhwa|vidhva|housewife|homemaker|grihini|pregnant|garbhvati|mother of|mataji|ladki)\b|महिला|औरत|विधवा|गृहिणी|गर्भवती|लड़की"
    male = r"\b(man|male|gentleman|purush|widower|vidhur|aadmi|ladka)\b|पुरुष|विधुर|आदमी|लड़का"
    if _has(female, tl):
        return "female"
    if _has(male, tl):
        return "male"
    # adjective agreement: "main 45 saal ka/ki ..." / "मैं 45 साल का/की"
    m = re.search(r"\b(main|mai|mein)\s+\d{1,3}\s*(saal|sal|varsh)\s+(ka|ki)\b", tl)
    if m:
        return "male" if m.group(3) == "ka" else "female"
    m = re.search(r"मैं\s*\d{1,3}\s*(साल|वर्ष)\s*(का|की)", t)
    if m:
        return "male" if m.group(2) == "का" else "female"
    # "darzi hoon, 50 saal ka" (not about a child, not "saal ka income")
    for m in re.finditer(r"(\d{1,3})\s*(saal|sal)\s+(ka|ki)\b(?!\s*(kamai|aay|aamdani|income|beta|beti|bachch))", tl):
        if not re.search(r"(beta|beti|bachch|bachh|son|daughter|child)", tl[max(0, m.start() - 20):m.start()]):
            return "male" if m.group(3) == "ka" else "female"
    m = re.search(r"मैं.{0,30}?\s(का|की)\s+\S+\s*(हूँ|हूं)", t)
    if m:
        return "male" if m.group(1) == "का" else "female"
    m = re.search(r"\b(main|mai)\b.{0,30}?\s(ka|ki)\s+\w+\s+(hoon|hu|hun)\b", tl)
    if m:
        return "male" if m.group(2) == "ka" else "female"
    if re.search(r"\S+ता\s*(हूँ|हूं)", t):
        return "male"
    if re.search(r"\S+ती\s*(हूँ|हूं)", t):
        return "female"
    if re.search(r"\b\w+ta\s+(hoon|hu|hun)\b", tl):
        return "male"
    if re.search(r"\b\w+ti\s+(hoon|hu|hun)\b", tl):
        return "female"
    # Hindi/Hinglish verb agreement with first person ("main ... karti hoon")
    if re.search(r"\b(main|mai|mein)\b.*\b\w+(ti|ri|i)\s+(hoon|hu|hun)\b", tl) and re.search(r"\b(karti|rehti|rahti|chalati|bechti|padhti|sambhalti|ki|thi|gayi|hui|bimaar|akeli)\s+(hoon|hu|hun)\b", tl):
        return "female"
    if re.search(r"(करती|रहती|पढ़ती|बेचती|संभालती|की)\s*(हूँ|हूं|हू)", t):
        return "female"
    if re.search(r"\b(karta|rehta|rahta|chalata|bechta|padhta|ka|tha|gaya)\s+(hoon|hu|hun)\b", tl):
        return "male"
    if re.search(r"(करता|रहता|पढ़ता|बेचता|का)\s*(हूँ|हूं|हू)", t):
        return "male"
    return None


def find_state(t: str) -> Optional[str]:
    # explicit codes/abbreviations
    if re.search(r"\bU\.?P\.?\b", t) or re.search(r"\bup\s+(se|mein|me|ka|ki|ke)\b", t, flags=re.IGNORECASE):
        return "UP"
    if re.search(r"\bM\.?P\.?\b", t):
        return "MP"
    tl = t.lower()
    best: Optional[tuple[int, str]] = None
    for code, (en, hi, aliases) in STATES.items():
        for name in (en.lower(), hi, *aliases):
            if not name:
                continue
            pat = re.escape(name.lower()) if re.match(r"[a-z]", name) else re.escape(name)
            m = re.search(r"(?<![a-z])" + pat + r"(?![a-z])", tl)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), code)
    return best[1] if best else None


def find_residence(t: str) -> Optional[str]:
    if _has(r"\b(gaon|gaanv|gaav|gao|gav|village|rural|gramin|dehat|dehaat)\b|गाँव|गांव|ग्रामीण|देहात", t):
        return "rural"
    if _has(r"\b(shahar|sheher|shehar|city|town|urban|nagar|metro)\b|शहर|शहरी|नगर", t):
        return "urban"
    return None


_MONEY = r"(?:rs\.?|rupees?|rupaye|rupay|रुपये|रुपए|रु\.?)?\s*(\d+(?:\.\d+)?)\s*(lakh|lac|lakhs|लाख|hazar|hajar|hazaar|हज़ार|हजार|thousand|k|crore|करोड़)?\s*(?:rs\.?|rupees?|rupaye|rupay|रुपये|रुपए)?"


def _money_value(num: str, unit: Optional[str]) -> int:
    v = float(num)
    u = (unit or "").lower()
    if u in ("lakh", "lac", "lakhs", "लाख"):
        v *= 100_000
    elif u in ("hazar", "hajar", "hazaar", "हज़ार", "हजार", "thousand", "k"):
        v *= 1_000
    elif u in ("crore", "करोड़"):
        v *= 10_000_000
    return int(round(v))


def find_income(t: str, expecting: bool = False) -> Optional[int]:
    tl = t.lower()
    cue = r"(income|kamai|kamaai|kamaee|aamdani|amdani|aay|salary|tankhwah|tankha|earn|earning|earns|कमाई|आमदनी|आय|तनख्वाह|वेतन|kamata|kamati|कमाता|कमाती)"
    monthly = r"(month|monthly|mahina|mahine|mahinay|per month|/month|pm\b|महीना|महीने|मासिक|maheena)"
    yearly = r"(year|yearly|annual|annually|saal|sal|saalana|varshik|वार्षिक|साल|सालाना|p\.a\.)"
    candidates = []
    for m in re.finditer(_MONEY, tl):
        if not m.group(1):
            continue
        val = _money_value(m.group(1), m.group(2))
        window = tl[max(0, m.start() - 45):m.end() + 35]
        has_unit = bool(m.group(2)) or bool(re.search(r"(rs|rupee|rupay|रुप|रु)", tl[max(0, m.start() - 8):m.end() + 10]))
        near_cue = re.search(cue, window)
        if not (near_cue or (expecting and (has_unit or val >= 1000))):
            continue
        # avoid confusing land / age / children counts
        after = tl[m.end():m.end() + 12]
        if not m.group(2) and re.search(r"^\s*(acre|bigha|hectare|एकड़|बीघा|saal|sal|years?|साल|वर्ष|bachch|बच्च|%)", after):
            continue
        if not has_unit and val < 1000 and not expecting:
            continue
        if re.search(monthly, window) and not re.search(r"saal ki|saalana|annual|yearly|सालाना|वार्षिक", window):
            val *= 12
        candidates.append(val)
    if candidates:
        return candidates[0]
    if re.search(r"(no income|koi kamai nahi|kamai nahi|koi aay nahi|आय नहीं|कोई कमाई नहीं|income zero|zero income)", tl):
        return 0
    return None


OCC_PATTERNS: list[tuple[str, str]] = [
    ("street_vendor", r"\b(street vendor|sell vegetables|sell fruits?|sell \w+ on a cart|on a cart|cart|hawker|rehdi|rehri|redi|thela|thele|thelewala|patri|pheriwala|pheri|sabzi bech|sabji bech|phal bech|fruit seller|vegetable seller|vendor)\b|रेहड़ी|ठेला|ठेले|फेरी|पटरी"),
    ("artisan", r"\b(artisan|craftsman|craftsperson|karigar|carpenter|badhai|barhai|lohar|blacksmith|kumhar|potter|darzi|tailor|mochi|cobbler|weaver|bunkar|sunar|goldsmith|nai|barber|mistri|raj mistri|mason|dhobi|washerman|malakar|garland|toy maker|basket|chatai|locksmith|sculptor|boat maker)\b|कारीगर|बढ़ई|लोहार|कुम्हार|दर्ज़ी|दर्जी|मोची|बुनकर|सुनार|नाई|राजमिस्त्री|धोबी"),
    ("farmer", r"\b(farmer|kisan|kisaan|kheti|krishi|khet|agricultur\w*|cultivat\w*|sharecropper|bataidar)\b|किसान|खेती|कृषि|बटाईदार"),
    ("daily_wage", r"\b(daily wage|daily-wage|labou?r(er)?|mazdoor|majdoor|mazdur|majdur|mazdoori|majdoori|dihadi|dihaadi|construction worker|helper|coolie|beldar)\b|मज़दूर|मजदूर|मज़दूरी|मजदूरी|दिहाड़ी"),
    ("student", r"\b(student|studying|padhai kar|padh raha|padh rahi|padhta|padhti|chhatra|chatra|college mein|school mein|pursuing|b\.?a\.? kar|b\.?sc|b\.?com|b\.?tech|mbbs)\b|छात्र|छात्रा|पढ़ाई कर|पढ़ रहा|पढ़ रही|पढ़ता|पढ़ती"),
    ("homemaker", r"\b(housewife|homemaker|home maker|grihini|grahini|ghar sambhal\w*|ghar ka kaam|house wife)\b|गृहिणी|घर संभाल|घर का काम"),
    ("retired", r"\b(retired|retire|sevanivrit\w*|pensioner)\b|सेवानिवृत्त|रिटायर"),
    ("salaried", r"\b(salaried|job karta|job karti|naukri|naukari|employee|private job|office|company mein|sarkari naukri|government job|govt job|teacher|clerk|peon|nurse|driver at)\b|नौकरी|कर्मचारी"),
    ("self_employed", r"\b(business|dukaan|dukan|shop|vyapar|vyapaar|self[- ]employed|own work|apna kaam|kirana|dhandha|dhanda|trader|auto driver|e-rickshaw|rickshaw)\b|दुकान|व्यापार|धंधा|अपना काम"),
    ("unemployed", r"\b(unemployed|berozgar|berojgar|jobless|no job|koi kaam nahi|kaam nahi|naukri nahi mil|looking for (a )?job)\b|बेरोज़गार|बेरोजगार|कोई काम नहीं"),
]


def find_occupation(t: str) -> Optional[str]:
    hits = []
    for occ, pat in OCC_PATTERNS:
        m = _has(pat, t)
        if m:
            if occ in ("salaried",) and _negated(t, m, before=24, after=10):
                continue
            hits.append((m.start(), occ))
    if not hits:
        return None
    # "unemployed" wins over a job mention that is negated ("naukri nahi hai")
    occs = {o for _, o in hits}
    if "unemployed" in occs:
        return "unemployed"
    hits.sort()
    return hits[0][1]


def find_land(t: str, state: Optional[str]) -> tuple[Optional[float], Optional[str]]:
    """Return (acres, raw text) — converting bigha/hectare etc. using units.json."""
    tl = t.lower()
    if re.search(r"(landless|no land|zameen nahi|jameen nahi|zamin nahi|khet nahi|bhoomihin|bhumihin|apni zameen nahi|ज़मीन नहीं|जमीन नहीं|भूमिहीन)", tl):
        return 0.0, None
    units = _units()
    m = re.search(NUM + r"\s*(acre|acres|ekad|ekar|ekr|एकड़|bigha|bighe|beegha|बीघा|बीघे|hectare|hectares|हेक्टेयर|biswa|बिस्वा|kanal|guntha|cent|decimal|dismil)", tl)
    if not m:
        return None, None
    n = to_number(m.group(1))
    if n is None:
        return None, None
    unit = m.group(2)
    raw = m.group(0)
    if unit.startswith(("acre", "ekad", "ekar", "ekr")) or unit == "एकड़":
        return round(n, 3), None
    if unit.startswith(("hectare",)) or unit == "हेक्टेयर":
        return round(n * units["fixed"]["hectare"]["acres"], 3), None
    if unit.startswith(("bigh", "beegha")) or unit in ("बीघा", "बीघे"):
        f = units["bigha_by_state"].get(state or "", units["bigha_by_state"]["_default"])["acres"]
        return round(n * f, 3), raw
    if unit.startswith("biswa") or unit == "बिस्वा":
        f = units["bigha_by_state"].get(state or "", units["bigha_by_state"]["_default"])["acres"]
        return round(n * f / units["biswa_per_bigha"], 3), raw
    key = {"dismil": "decimal"}.get(unit, unit)
    if key in units["fixed"]:
        return round(n * units["fixed"][key]["acres"], 3), None
    return None, None


def find_category(t: str) -> Optional[str]:
    if _has(r"\b(scheduled tribe|adivasi|aadivasi|tribal|janjati)\b|अनुसूचित जनजाति|आदिवासी|जनजाति", t) or re.search(r"\bST\b", t):
        return "st"
    if _has(r"\b(scheduled caste|dalit|harijan)\b|अनुसूचित जाति|दलित", t) or re.search(r"\bSC\b", t) or re.search(r"\bsc (category|caste|varg|se)\b", t, re.I):
        return "sc"
    if _has(r"\bobc\b|other backward|pichda varg|pichhda|backward class|पिछड़ा|ओबीसी", t):
        return "obc"
    if _has(r"\bews\b|economically weaker|आर्थिक रूप से कमज़ोर", t):
        return "ews"
    if _has(r"\b(general category|general caste|samanya varg|samanya|unreserved)\b|सामान्य वर्ग|सामान्य", t) or re.search(r"\bgeneral\b", t, re.I):
        return "general"
    if re.search(r"\b(st|sc)\b", t, re.I) and re.search(r"(category|caste|varg|वर्ग|jati|जाति)", t, re.I):
        return "st" if re.search(r"\bst\b", t, re.I) else "sc"
    return None


def find_minority(t: str) -> Optional[bool]:
    m = _has(r"\b(muslim|musalman|musalmaan|christian|isai|sikh|buddhist|baudh|jain|parsi|minority|alpsankhyak)\b|मुस्लिम|मुसलमान|ईसाई|सिख|बौद्ध|जैन|पारसी|अल्पसंख्यक", t)
    if not m:
        if _has(r"\b(hindu)\b|हिंदू|हिन्दू", t):
            return False
        return None
    return not _negated(t, m)


def find_marital(t: str) -> Optional[str]:
    if _has(r"\b(widow|widowed|widower|vidhwa|vidhva|vidhur)\b|विधवा|विधुर|(pati|husband|patni|wife)\s+(ki\s+)?(maut|death|guzar|nahi rahe|nahi rahi|expired|passed away|died)|(पति|पत्नी)\s*(की)?\s*(मृत्यु|मौत|गुज़र|नहीं रहे)", t):
        return "widowed"
    if _has(r"\b(divorced|divorcee|talaq|talak|talaakshuda|talakshuda|separated)\b|तलाक", t):
        return "divorced"
    if _has(r"\b(unmarried|single|avivahit|kunwara|kunwari|not married|shaadi nahi hui|shadi nahi hui)\b|अविवाहित|कुंवारा|कुंवारी|शादी नहीं", t):
        return "single"
    if _has(r"\b(married|shaadishuda|shadishuda|shaadi ho gayi|my wife|my husband|meri patni|mere pati|biwi|patni|pati)\b|विवाहित|शादीशुदा|मेरी पत्नी|मेरे पति", t):
        return "married"
    return None


def find_income_tax(t: str) -> Optional[bool]:
    m = _has(r"(income ?tax|incometax|aaykar|aykar|आयकर|इनकम टैक्स|tax payer|taxpayer|itr)", t)
    if not m:
        return None
    return not _negated(t, m, before=18, after=28)


def find_govt_employee(t: str) -> Optional[bool]:
    m = _has(r"(sarkari naukri|sarkari karmchari|government (job|employee|service)|govt\.? (job|employee|service)|सरकारी नौकरी|सरकारी कर्मचारी|state govt employee|central govt employee)", t)
    if not m:
        return None
    return not _negated(t, m, before=18, after=24)


def find_bpl(t: str) -> Optional[bool]:
    m = _has(r"(bpl|b\.p\.l|garibi rekha|gareebi rekha|antyodaya|antyoday|ration card|rashan card|राशन कार्ड|बीपीएल|गरीबी रेखा|अंत्योदय|pila card|लाल कार्ड|lal card)", t)
    if not m:
        return None
    return not _negated(t, m, before=16, after=22)


def find_disability(t: str) -> tuple[Optional[bool], Optional[int]]:
    m = _has(r"(disabled|disability|handicap\w*|viklang|vikalang|divyang|apahij|blind|andha|deaf|behra|lame|langda|polio|wheelchair|विकलांग|दिव्यांग|अपाहिज|अंधा|नेत्रहीन|बहरा)", t)
    pct = None
    pm = re.search(r"(\d{1,3})\s*(%|percent|pratishat|प्रतिशत|फीसदी)", t, flags=re.IGNORECASE)
    if pm:
        ctx = t[max(0, pm.start() - 40):pm.end() + 40].lower()
        if re.search(r"(disab|handicap|viklang|divyang|विकलांग|दिव्यांग|certificate|praman)", ctx):
            v = int(pm.group(1))
            if 0 <= v <= 100:
                pct = v
    if not m:
        return (True if pct else None), pct
    if _negated(t, m):
        return False, 0
    return True, pct


EDU_PASS = [
    ("postgraduate", r"\b(post ?graduate|post-graduation|pg|m\.a\.?|m\.sc|msc|m\.com|mcom|mba|m\.tech|mtech|phd|masters?)\b|स्नातकोत्तर|एम\.?ए"),
    ("graduate", r"\b(graduate|graduation|graduated|b\.a\.?|ba pass|b\.sc|bsc|b\.com|bcom|b\.tech|btech|bca|bba|degree)\b|स्नातक|ग्रेजुएट"),
    ("higher_secondary", r"\b(12th|12vi|12 ?pass|twelfth|intermediate|inter pass|inter|class 12|xii|barahvi|barhvi)\b|बारहवीं|12वीं|इंटर"),
    ("secondary", r"\b(10th|10vi|10 ?pass|tenth|matric|high ?school|class 10|dasvi|dasvin)\b|दसवीं|10वीं|हाईस्कूल|मैट्रिक"),
    ("primary", r"\b(8th|8vi|8 ?pass|5th|5vi|5 ?pass|class 8|class 5|aathvi|primary|middle school)\b|आठवीं|8वीं|5वीं|प्राइमरी"),
    ("none", r"\b(illiterate|anpadh|unpadh|never (went|been) to school|no schooling|padha likha nahi|padhai nahi ki)\b|अनपढ़|निरक्षर"),
]


def find_education(t: str, student: Optional[bool]) -> Optional[str]:
    tl = t.lower()
    # currently studying in class N -> highest completed level
    m = re.search(r"(?:class|kaksha|कक्षा|std|standard)?\s*(\d{1,2})\s*(?:th|vi|vin|वीं|st|nd|rd)?\s*(?:class|kaksha|कक्षा)?\s*(?:mein|me|में|in)\s*(?:padh|study|पढ़)", tl)
    if not m:
        m = re.search(r"(?:studying in|padh (?:raha|rahi) (?:hoon|hu|hun)?\s*(?:class)?)\s*(?:class)?\s*(\d{1,2})", tl)
    if m:
        n = int(m.group(1))
        if 1 <= n <= 10:
            return "primary"
        if n in (11, 12):
            return "secondary"
    if re.search(r"(m\.?a\.?|m\.?sc|mba|m\.?com|m\.?tech|phd)\s*(kar|kr|me|mein|में|कर)", tl):
        return "graduate"
    if re.search(r"(college|graduation|b\.?a\.?|b\.?sc|b\.?com|b\.?tech|bca|bba|mbbs|first year|second year|third year|final year|diploma|iti|polytechnic)\s*(kar|kr|me|mein|में|कर|student)", tl) or re.search(r"(college|कॉलेज)\s*(mein|me|में)\s*(padh|पढ़)", tl):
        return "higher_secondary"
    for level, pat in EDU_PASS:
        mm = _has(pat, tl)
        if mm:
            if level in ("primary", "secondary") and student and not re.search(r"pass|पास", tl):
                continue
            return level
    return None


def find_student(t: str) -> Optional[bool]:
    m = _has(r"\b(student|studying|padhai kar|padh raha|padh rahi|padhta|padhti|chhatra|chatra|college mein|school mein)\b|छात्र|छात्रा|पढ़ाई कर|पढ़ रहा|पढ़ रही|पढ़ता|पढ़ती", t)
    if not m:
        return None
    return not _negated(t, m, before=8, after=10)


def find_pregnant(t: str) -> Optional[bool]:
    m = _has(r"\b(pregnant|pregnancy|garbhvati|garbhwati|pet se|expecting|baby hone wala|bachcha hone wala|lactating|breastfeeding|doodh pila\w*|newborn|navjat)\b|गर्भवती|गर्भ|स्तनपान|नवजात|बच्चा होने", t)
    if not m:
        return None
    return not _negated(t, m, before=10, after=14)


def find_children(t: str) -> tuple[Optional[int], Optional[bool]]:
    """Return (num_children, has_girl_child_under_10)."""
    tl = t.lower()
    num = None
    if re.search(r"(no children|no kids|koi bachcha nahi|koi bachche nahi|bachche nahi|koi santan nahi|कोई बच्चा नहीं|बच्चे नहीं|निःसंतान)", tl):
        return 0, False
    m = re.search(NUM + r"\s*(bachche|bachcha|bacche|bachhe|baccha|bachchon|children|child|kids|kid|santan|बच्चे|बच्चा|संतान)", tl)
    if m:
        n = to_number(m.group(1))
        if n is not None and n <= 20:
            num = int(n)
    betis = re.search(NUM + r"\s*(betiyan|betiyaan|beti|daughters?|बेटियाँ|बेटियां|बेटी)", tl)
    betas = re.search(NUM + r"\s*(bete|beta|sons?|बेटे|बेटा)", tl)
    if num is None and (betis or betas):
        total = 0
        for mm in (betis, betas):
            if mm:
                total += int(to_number(mm.group(1)) or 0)
        num = total or None
    girl = None
    for gm in re.finditer(r"(beti|daughter|ladki|बेटी|पुत्री|बिटिया|bitiya)", tl):
        ctx = tl[max(0, gm.start() - 30):gm.end() + 30]
        am = re.search(r"(\d{1,2})\s*(saal|sal|years?|yrs?|साल|वर्ष|mahine|months?|महीने)", ctx)
        if am:
            v = int(am.group(1))
            months = bool(re.search(r"mahine|month|महीने", am.group(2)))
            g = months or v < 10
            girl = True if g else (girl if girl else False)
        elif re.search(r"(choti|chhoti|chhotti|small|little|baby|newborn|nanhi|छोटी|नन्ही|नवजात)", ctx):
            girl = True
    return num, girl


def find_house(t: str) -> Optional[bool]:
    tl = t.lower()
    if re.search(r"(kachcha house|kutcha house|kaccha house|mud house|kachcha ghar|kaccha ghar|kachha ghar|kacha ghar|kachcha makan|kaccha makaan|jhopdi|jhonpdi|jhuggi|no house|homeless|ghar nahi|makaan nahi|makan nahi|kiraye|kiraya|rent par|on rent|rented|कच्चा घर|कच्चा मकान|झोपड़ी|घर नहीं|किराये)", tl):
        return False
    m = re.search(r"(pakka ghar|pucca house|pukka house|pakka makan|pakka makaan|apna ghar|own house|own a house|my own home|पक्का घर|पक्का मकान|अपना घर)", tl)
    if m:
        return not _negated(tl, m, before=6, after=12)
    return None


def find_bank(t: str) -> Optional[bool]:
    m = _has(r"(bank account|bank khata|bank mein khata|bank me khata|savings account|jan dhan|बैंक खाता|खाता)", t)
    if not m:
        return None
    return not _negated(t, m, before=18, after=16)


_END = r"(?=$|[\s,.!?।])"
YES = r"^\s*(yes|y|haan|haa|ha|han|hanji|haanji|ji haan|ji ha|ji|hmm|sahi|bilkul|हाँ|हां|जी|जी हाँ|बिल्कुल)" + _END
NO = r"^\s*(no|n|nahi|nahin|nai|na|nope|ji nahi|bilkul nahi|नहीं|नही|ना|जी नहीं)" + _END


def parse_yes_no(t: str) -> Optional[bool]:
    if re.search(NO, t, flags=re.IGNORECASE):
        return False
    if re.search(YES, t, flags=re.IGNORECASE):
        return True
    return None


def parse_for_field(field: str, text: str, state: Optional[str]) -> dict[str, Any]:
    """Interpret a short answer to a specific follow-up question (e.g. chip taps)."""
    from app.models.schemas import BOOL_FIELDS
    t = normalise(text)
    raw = t.strip().lower()
    out: dict[str, Any] = {}
    if field in BOOL_FIELDS:
        yn = parse_yes_no(t)
        if yn is not None:
            out[field] = yn
            return out
    if field in ("age", "num_children", "disability_percent"):
        m = re.search(r"\b(\d{1,3})\b", t) or re.search(NUM, raw)
        if m:
            n = to_number(m.group(1))
            if n is not None:
                out[field] = int(n)
                return out
    if field == "annual_income":
        v = find_income(t, expecting=True)
        if v is None:
            m = re.fullmatch(r"\s*(\d{4,8})\s*", t)
            if m:
                v = int(m.group(1))
        if v is not None:
            out[field] = v
            return out
    if field == "land_owned_acres":
        if raw in ("0", "no", "nahi", "none"):
            out[field] = 0.0
            return out
        acres, _ = find_land(t, state)
        if acres is None:
            m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*", t)
            if m:
                acres = float(m.group(1))
        if acres is not None:
            out[field] = acres
            return out
    # enum chips send the raw enum value
    from app.models.schemas import UserProfile
    enum_fields = {"gender", "residence", "category", "marital_status", "occupation", "education_level"}
    if field in enum_fields:
        ann = UserProfile.model_fields[field].annotation
        allowed = set(getattr(ann, "__args__", [None])[0].__args__) if hasattr(ann, "__args__") else set()
        if raw in allowed:
            out[field] = raw
            return out
    if field == "state" and raw.upper() in STATES:
        out["state"] = raw.upper()
        return out
    return out


def extract(text: str, current: Optional[dict[str, Any]] = None, expected_field: Optional[str] = None) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Extract profile fields from free text.

    Returns (fields, notes) where notes describe unit conversions that the user should confirm.
    """
    current = current or {}
    t = normalise(text)
    out: dict[str, Any] = {}
    notes: list[dict[str, str]] = []

    state = find_state(t) or current.get("state")
    if expected_field:
        out.update(parse_for_field(expected_field, text, state))

    student = find_student(t)
    finders = {
        "age": lambda: find_age(t),
        "gender": lambda: find_gender(t),
        "state": lambda: find_state(t),
        "residence": lambda: find_residence(t),
        "annual_income": lambda: find_income(t, expecting=expected_field == "annual_income"),
        "occupation": lambda: find_occupation(t),
        "category": lambda: find_category(t),
        "is_minority": lambda: find_minority(t),
        "marital_status": lambda: find_marital(t),
        "is_income_tax_payer": lambda: find_income_tax(t),
        "is_govt_employee": lambda: find_govt_employee(t),
        "has_bpl_card": lambda: find_bpl(t),
        "is_student": lambda: student,
        "is_pregnant_or_lactating": lambda: find_pregnant(t),
        "owns_pucca_house": lambda: find_house(t),
        "has_bank_account": lambda: find_bank(t),
    }
    for f, fn in finders.items():
        if f in out:
            continue
        v = fn()
        if v is not None:
            out[f] = v

    acres, raw = find_land(t, state)
    if acres is not None and "land_owned_acres" not in out:
        out["land_owned_acres"] = acres
        if raw:
            notes.append({"type": "land", "raw": raw, "acres": f"{acres:g}", "state": state or "RJ"})

    dis, pct = find_disability(t)
    if dis is not None and "has_disability" not in out:
        out["has_disability"] = dis
    if pct is not None and "disability_percent" not in out:
        out["disability_percent"] = pct

    edu = find_education(t, student)
    if edu and "education_level" not in out:
        out["education_level"] = edu

    num, girl = find_children(t)
    if num is not None and "num_children" not in out:
        out["num_children"] = num
    if girl is not None and "has_girl_child_under_10" not in out:
        out["has_girl_child_under_10"] = girl

    # logical consequences of explicit statements
    if out.get("occupation") == "student" and "is_student" not in out:
        out["is_student"] = True
    if out.get("marital_status") == "widowed" and "gender" not in out and _has(r"\b(widow|vidhwa|vidhva)\b|विधवा", t):
        out["gender"] = "female"
    if _has(r"(sarkari naukri|government (job|employee)|govt\.? (job|employee)|सरकारी नौकरी)", t) and out.get("is_govt_employee") is True and "occupation" not in out:
        out["occupation"] = "salaried"
    return out, notes
