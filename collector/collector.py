#!/usr/bin/env python3
"""
FEAS careers board collector (Uganda Martyrs University).

Jobs:    pulls engineering adverts from the sources in sources.json, keeps the ones that suit
         students and new graduates (internship, graduate trainee, entry level, up to 2 years),
         tags them by discipline / role / level / qualification, adds the hand-checked jobs in
         manual.json, drops expired and duplicate adverts, and writes jobs.json.
Funding: takes the hand-checked opportunities in funding-manual.json, adds open calls found in
         the funding RSS feeds in sources.json (keyword-filtered, labelled as automatic),
         drops what has closed for good, and writes funding.json.
Scholarships: the hand-checked list in scholarships-manual.json, plus master's scholarships (and
         PhD awards that accept a bachelor's degree) found in the same feeds, written to scholarships.json.

If a source fails or suddenly returns nothing, the adverts it gave last time are kept until they
expire, so one broken website never empties the board.

Usage:
    python collector/collector.py                         # live run, writes jobs.json and funding.json in the repo root
    python collector/collector.py --only funding          # just the funding list (or: jobs, scholarships)
    python collector/collector.py --fixtures collector/tests/fixtures --out-dir /tmp/test   # offline test

Environment variables:
    JOOBLE_KEY       free key from https://jooble.org/api/about (optional)
    COLLECTOR_TODAY  YYYY-MM-DD, pretend today is this date (tests only)
"""
import argparse, datetime as dt, hashlib, html, json, os, re, sys, time
import urllib.parse, urllib.request, urllib.robotparser
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
UA = "UMU-FEAS-CareersBoard/2.0 (student careers board of the Faculty of Engineering and Applied Sciences, Uganda Martyrs University)"
TODAY = dt.date.fromisoformat(os.environ["COLLECTOR_TODAY"]) if os.environ.get("COLLECTOR_TODAY") else dt.date.today()
COUNTRIES = ["Uganda", "Kenya", "Tanzania", "Rwanda", "DR Congo", "South Sudan"]
COUNTRY_WORDS = {
    "Uganda": ["uganda", "kampala", "entebbe", "jinja", "gulu", "mbarara", "fort portal", "arua", "hoima", "lira", "mbale", "masaka", "buliisa"],
    "Kenya": ["kenya", "nairobi", "mombasa", "kisumu", "nakuru", "kajiado", "eldoret"],
    "Tanzania": ["tanzania", "dar es salaam", "dodoma", "arusha", "mwanza", "geita", "mtwara", "tanga"],
    "Rwanda": ["rwanda", "kigali", "musanze", "huye", "bugesera"],
    "DR Congo": ["congo", "drc", "rdc", "kinshasa", "goma", "bukavu", "bunia", "lubumbashi"],
    "South Sudan": ["south sudan", "juba", "malakal", "wau", "bor", "renk"],
}
DISC_WORDS = {
    "Civil": ["civil", "structural", "construction", "building", "highway", "road", "bridge", "survey", "geotechnical", "quantity surveyor", "site engineer"],
    "Electrical": ["electrical", "electronic", "electrician", "power", "solar", "renewable", "energy", "instrumentation", "telecom", "scada", "automation", "control", "biomedical", "meter"],
    "Mechanical": ["mechanical", "mechatronic", "maintenance", "hvac", "refrigeration", "air conditioning", "plant", "production", "manufacturing", "automotive", "fabrication", "boiler"],
    "Water": ["water", "wash", "sanitation", "irrigation", "hydraul", "wastewater", "effluent", "borehole", "hydrolog"],
}
ROLE_WORDS = {
    "Project Management": ["project", "site supervisor", "planning", "coordinator"],
    "Engineering Education": ["lecturer", "tutor", "instructor", "teaching assistant", "graduate assistant", "lab technician", "laboratory"],
    "Technical Admin": ["officer", "records", "administrator", "estates", "facilities"],
    "Technical Sales": ["sales", "presales", "business development", "account manager"],
}
SENIOR = re.compile(r"\b(senior|sr\.?|manager|head|principal|lead|chief|director|superintendent|supervisor|team leader|specialist|expert|consultant)\b", re.I)
ENG = re.compile(r"engineer|engineering|technician|electrician|artisan|surveyor|draughts|wash|water|plant operator|mechanic|maintenance|trainee|intern", re.I)
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

# Funding feeds: what counts as an opportunity for our innovators
F_WANT = re.compile(r"innovat|start-?up|entrepreneur|hardware|engineer|prize|challenge|competition|accelerat|incubat|seed fund|grant", re.I)
F_SKIP = re.compile(r"scholarship|master'?s|\bmsc\b|\bphd\b|doctoral|postdoc|internship|\bjobs?\b|vacanc|essay|writing|poetry|photo|film|music|journalis|conference|summit|course|webinar|volunteer|exchange programme", re.I)
F_WHERE = re.compile(r"africa|uganda|kenya|tanzania|rwanda|congo|sudan|worldwide|global|international|developing countries|low- and middle-income|emerging markets", re.I)


def warn(msg):
    """Shows in the GitHub Actions run summary as well as in the log."""
    print(("::warning::" if os.environ.get("GITHUB_ACTIONS") else "WARNING: ") + msg, file=sys.stderr)


# ---------------------------------------------------------------- helpers
_robots = {}
def allowed(url):
    """Respect robots.txt for every page we read."""
    p = urllib.parse.urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser(base + "/robots.txt")
        try:
            rp.read()
        except Exception:
            rp = None
        _robots[base] = rp
    rp = _robots[base]
    return True if rp is None else rp.can_fetch(UA, url)

_cache = {}
def get(url, data=None, headers=None, fixtures=None):
    key = (url, data, fixtures)
    if data is None and key in _cache:
        return _cache[key]
    body = _get(url, data, headers, fixtures)
    if data is None:
        _cache[key] = body
    return body

def _get(url, data=None, headers=None, fixtures=None):
    if fixtures:
        name = hashlib.md5(url.encode()).hexdigest()[:10]
        for f in Path(fixtures).glob(f"{name}*"):
            return f.read_text(encoding="utf-8")
        return ""
    if data is None and not allowed(url):
        print(f"  robots.txt disallows {url}; skipped", file=sys.stderr)
        return ""
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read(5_000_000).decode("utf-8", "replace")
    time.sleep(1.5)  # be polite
    return body

def text(s):
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", s or "", flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()

def parse_date(s):
    """Accepts '2027-01-14', '14 January 2027', 'Monday, January 4 2027', 'Jan 4, 2027'."""
    if not s:
        return None
    if isinstance(s, dt.date):
        return s
    s = str(s).strip()
    try:
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
        if m:
            return dt.date(*map(int, m.groups()))
        m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,})\.?,?\s+(\d{4})", s)
        if m and m.group(2)[:3].lower() in MONTHS:
            return dt.date(int(m.group(3)), MONTHS[m.group(2)[:3].lower()], int(m.group(1)))
        m = re.search(r"([A-Za-z]{3,})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", s)
        if m and m.group(1)[:3].lower() in MONTHS:
            return dt.date(int(m.group(3)), MONTHS[m.group(1)[:3].lower()], int(m.group(2)))
    except ValueError:  # e.g. 31 February
        return None
    return None

def years_required(t):
    """Smallest number of years an advert asks for, or None."""
    t = t.lower()
    vals = [int(x) for x in re.findall(r"(?:at least|minimum(?: of)?|min\.?)?\s*(\d{1,2})\s*(?:\+|-\s*\d+)?\s*(?:years?|yrs?)\b(?:'|’)?\s*(?:of\s+)?(?:relevant|working|work|practical|post|hands-on|experience)", t)]
    m = re.search(r"(\d{2,3})\s*months", t)
    if m:
        vals.append(int(m.group(1)) // 12)
    return min(vals) if vals else None

def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()

def previous(path, key):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8")).get(key, [])
    except Exception:
        return []

def write(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(path)  # never leave a half-written file for the page to read


# ---------------------------------------------------------------- jobs: classify
def classify(job, trusted=False):
    """Fill in country, level, disciplines, roles, qualification. Untrusted (collected) adverts
    are also filtered; hand-checked ones from manual.json are kept as they are."""
    blob = " ".join([job["title"], job.get("employer", ""), job.get("location", ""), job.get("_body", "")]).lower()
    title = job["title"].lower()

    if not job.get("country"):
        # the advert's own location wins, then its text, then the search location
        for hay in (job.get("location", "").lower(), blob):
            hit = next((c for c, words in COUNTRY_WORDS.items() if any(w in hay for w in words)), None)
            if hit:
                job["country"] = hit
                break
        else:
            job["country"] = job.get("_qloc")
    job.pop("_qloc", None)
    if job.get("country") not in COUNTRIES:
        return None
    yrs = years_required(blob)
    if not trusted:
        if not ENG.search(blob) or SENIOR.search(job["title"]):
            return None
        if yrs is not None and yrs >= 3:
            return None

    if re.search(r"\bintern(ship)?\b|industrial training|attachment", title):
        level = "Internship"
    elif re.search(r"graduate|trainee|apprentice", title):
        level = "Graduate Trainee"
    elif yrs in (1, 2):
        level = "1–2 Years"
    else:
        level = "Entry Level"

    disc = [d for d, words in DISC_WORDS.items() if any(w in blob for w in words)] or ["Civil", "Electrical", "Mechanical"]
    roles = ["Engineering"] + [r for r, words in ROLE_WORDS.items() if any(w in title for w in words)]

    if re.search(r"master'?s|msc|m\.sc", blob):
        qual = "Master's"
    elif re.search(r"diploma|certificate|craft|ubteb|dit grade|technician|artisan", blob) and not re.search(r"bachelor'?s? degree (is )?required", blob):
        qual = "Diploma"
    else:
        qual = "Bachelor's"

    job.update(disciplines=job.get("disciplines") or disc[:3], roles=job.get("roles") or roles, level=job.get("level") or level,
               qualification=job.get("qualification") or qual)
    if not job.get("experience"):
        job["experience"] = f"About {yrs} year{'s' if yrs != 1 else ''}" if yrs else "Not stated in the advert"
    if not job.get("requirements"):
        job["requirements"] = pick_requirements(job.get("_body", ""))
    return job

def pick_requirements(body, n=4):
    parts = re.split(r"(?:\s[•·▪●-]\s|\n|;)", body)
    keep = [p.strip(" .") for p in parts if 20 < len(p.strip()) < 140 and re.search(r"degree|diploma|experience|knowledge|skill|ability|licen|registr|autocad|proficien|must|required", p, re.I)]
    return keep[:n] or ["See the full advert for requirements"]


# ---------------------------------------------------------------- jobs: sources
def src_jooble(cfg, fx):
    key = os.environ.get("JOOBLE_KEY")
    if not key and not fx:
        print("  JOOBLE_KEY not set; Jooble skipped", file=sys.stderr)
        return None  # not configured: not a failure
    out = []
    for kw in cfg["keywords"]:
        for loc in cfg["locations"]:
            body = get(f"https://jooble.org/api/{key or 'KEY'}", data=json.dumps({"keywords": kw, "location": loc}).encode(),
                       headers={"Content-Type": "application/json"}, fixtures=fx)
            if not body:
                continue
            for j in json.loads(body).get("jobs", []):
                out.append(dict(title=text(j.get("title")), employer=text(j.get("company")) or "Employer not named",
                                location=text(j.get("location")), salary=text(j.get("salary")) or None,
                                url=j.get("link", ""), source="Jooble", _body=text(j.get("snippet")),
                                _qloc=loc if loc in COUNTRIES else None))
    return out

def src_rss(cfg, fx):
    out = []
    for feed in cfg["feeds"]:
        body = get(feed["url"], fixtures=fx)
        if not body:
            continue
        root = ET.fromstring(body)
        for it in root.iter("item"):
            title = text(it.findtext("title"))
            desc = text(it.findtext("description"))
            emp = ""
            m = re.match(r"(.+?)\s+(?:job )?at\s+(.+)$", title)
            if m:
                title, emp = m.group(1), m.group(2)
            dl = re.search(r"deadline[^:]*:\s*([^|<\n]{6,40})", desc, re.I)
            out.append(dict(title=title, employer=emp or feed.get("employer", "See advert"), location=feed.get("country", ""),
                            url=(it.findtext("link") or "").strip(), source=feed["name"], _body=desc,
                            deadline=parse_date(dl.group(1)) if dl else None, country=feed.get("country")))
    return out

def src_listing_pages(cfg, fx):
    """Category pages on Great Uganda/Tanzania/Rwanda Jobs-style boards.
    Heuristic: each advert is a link to /job-detail/ followed by a 'Deadline of this Job:' line.
    If a board changes its layout, adjust the two regexes below."""
    out = []
    link_re = re.compile(r'<a[^>]+href="([^"]*job-detail[^"]+)"[^>]*>(.*?)</a>', re.S | re.I)
    for page in cfg["pages"]:
        body = get(page["url"], fixtures=fx)
        seen = set()
        for m in link_re.finditer(body):
            href, label = urllib.parse.urljoin(page["url"], html.unescape(m.group(1))), text(m.group(2))
            if href in seen or " at " not in label:
                continue
            seen.add(href)
            t, emp = re.split(r"\s+(?:job|tender)?\s*at\s+", label, maxsplit=1) if re.search(r"\sat\s", label) else (label, "")
            after = text(body[m.end(): m.end() + 1500])
            dl = re.search(r"Deadline of this Job:\s*([A-Za-z]+,?\s+[A-Za-z]+\s+\d{1,2},?\s+\d{4})", after)
            out.append(dict(title=t.strip(), employer=emp.strip() or "See advert", country=page["country"], location=page["country"],
                            url=href, source=page["name"], deadline=parse_date(dl.group(1)) if dl else None, _body=after[:600]))
    if cfg.get("fetch_details"):
        for j in out[: cfg.get("max_details", 40)]:
            if j.get("deadline") and j["deadline"] < TODAY:
                continue  # no need to open adverts that have already closed
            try:
                d = text(get(j["url"], fixtures=fx))
            except Exception as e:
                print(f"  could not open {j['url']} ({e})", file=sys.stderr)
                continue
            if d:
                j["_body"] = d[:6000]
                loc = re.search(r"Duty Station:\s*([^|]{3,60})", d)
                if loc:
                    j["location"] = loc.group(1).strip()
    return out

SOURCES = {"jooble": src_jooble, "rss": src_rss, "listing_pages": src_listing_pages}

def source_names(scfg):
    if scfg["type"] == "jooble":
        return ["Jooble"]
    return sorted({p["name"] for p in scfg.get("pages", []) + scfg.get("feeds", [])})


# ---------------------------------------------------------------- jobs: run
def run_jobs(out_path, cfg, fixtures=None):
    prev_list = previous(out_path, "jobs")
    prev = {j["id"]: j for j in prev_list if j.get("id")}
    by_src = {}
    for j in prev_list:
        by_src.setdefault(j.get("collected_by"), []).append(j)

    raw, read = [], {c: set() for c in COUNTRIES}
    for name, scfg in cfg["sources"].items():
        if not scfg.get("enabled", True):
            continue
        try:
            got = SOURCES[scfg["type"]](scfg, fixtures)
        except Exception as e:  # one broken source must not stop the run
            got = []
            warn(f"jobs source '{name}' failed: {e}")
        if got is None:
            continue
        for j in got:
            j["collected_by"] = name
        print(f"{name}: {len(got)} adverts")
        if not got and by_src.get(name):
            warn(f"jobs source '{name}' returned nothing; keeping its {len(by_src[name])} adverts from last time until they expire")
            got = [dict(j, _carried=True) for j in by_src[name]]
        raw += got
        for c in COUNTRIES:
            if scfg["type"] == "jooble" and c in scfg.get("locations", []):
                read[c].add("Jooble")
            for p in scfg.get("pages", []) + scfg.get("feeds", []):
                if p.get("country") == c:
                    read[c].add(p["name"])

    manual = json.loads((HERE / "manual.json").read_text(encoding="utf-8")) if (HERE / "manual.json").exists() else []
    jobs, keys = [], set()
    for j in [dict(m, collected_by="manual", _trusted=True) for m in manual] + raw:
        j = dict(j)
        trusted = j.pop("_trusted", False) or j.pop("_carried", False)
        j["deadline"] = parse_date(j.get("deadline"))
        if j["deadline"] and j["deadline"] < TODAY:
            continue
        if not j.get("title") or not str(j.get("url", "")).startswith("https://"):
            continue
        j = classify(j, trusted=trusted)
        if not j:
            continue
        k = (norm(j["title"]), norm(j.get("employer"))[:25])
        if k in keys:
            continue
        keys.add(k)
        j["id"] = j.get("id") or hashlib.md5("|".join(k).encode()).hexdigest()[:12]
        j["first_seen"] = prev.get(j["id"], {}).get("first_seen") or j.get("first_seen") or TODAY.isoformat()
        # undated adverts expire after max_age_days
        if not j["deadline"] and (TODAY - dt.date.fromisoformat(j["first_seen"])).days > cfg.get("max_age_days", 45):
            continue
        j["deadline"] = j["deadline"].isoformat() if j["deadline"] else None
        j.pop("_body", None)
        jobs.append(j)

    def cover(c):
        n = sum(1 for j in jobs if j["country"] == c)
        names = sorted(read[c])
        src = ("Read " + ", ".join(names) + ", plus adverts sent to the Faculty.") if names else "Adverts sent to the Faculty only; no job board for this country is set up yet."
        return f"{src} {n} matching advert{'s' if n != 1 else ''} in this update."

    data = {
        "updated": TODAY.isoformat(),
        "note": "Collected automatically from public job boards and checked against our course and level filters, plus adverts checked by hand. Always confirm details on the original advert before applying.",
        "coverage": {c: cover(c) for c in COUNTRIES},
        "jobs": jobs,
    }
    write(out_path, data)
    print(f"wrote {len(jobs)} jobs to {out_path}")
    return data


# ---------------------------------------------------------------- funding
def funding_status(f):
    o, d = parse_date(f.get("opens")), parse_date(f.get("deadline"))
    if o and o > TODAY:
        return "soon"
    if not d:
        return "watch" if f.get("cycle") else "open"
    if d >= TODAY:
        return "open"
    return "watch" if f.get("cycle") else "closed"

def guess(t, table, default=None):
    hit = [k for k, rx in table if re.search(rx, t, re.I)]
    return hit or ([] if default is None else [default])

F_TYPES = [("Prize or competition", r"prize|award|challenge|competition|contest|pitch"), ("Accelerator", r"accelerat|incubat|bootcamp|venture builder"),
           ("Grant", r"grant|fund|seed capital|financing"), ("Training and mentoring", r"mentor|training|fellowship|programme|program")]
F_WHO = [("Students", r"student|undergraduate|universit"), ("Registered startups", r"start-?ups?|compan|enterprise|smes?\b|business"),
         ("Graduates and individuals", r"young|youth|graduate|individual|innovators?|entrepreneurs?")]
F_FOCUS = [("Hardware", r"hardware|engineering|manufactur|robot|\biot\b|device|prototype"), ("Agriculture and food", r"agri|food|farm"),
           ("Climate and energy", r"climate|energy|solar|renewable|clean ?tech"), ("Environment", r"environment|waste|plastic|recycl|circular"),
           ("Health", r"health|medical|medtech"), ("Software and AI", r"\bai\b|artificial intelligence|software|digital|fintech")]

def feed_items(feed, fx):
    """Every item of an RSS feed with a usable https link and a deadline within the next 400 days."""
    body = get(feed["url"], fixtures=fx)
    if not body:
        return []
    root = ET.fromstring(body)
    ns = {"content": "http://purl.org/rss/1.0/modules/content/"}
    out = []
    for it in root.iter("item"):
        title = text(it.findtext("title"))
        desc = text(it.findtext("description"))
        full = text(it.findtext("content:encoded", default="", namespaces=ns)) or desc
        cats = " ".join(text(c.text) for c in it.findall("category"))
        blob = " ".join([title, desc, full[:3000], cats])
        m = re.search(r"(?:application\s+)?deadline\s*(?:date)?\s*[:\-–]\s*([^|<\n]{6,48})", blob, re.I)
        deadline = parse_date(m.group(1)) if m else None
        if not deadline or deadline < TODAY or deadline > TODAY + dt.timedelta(days=400):
            continue  # undated or far-off calls aren't shown automatically
        url = (it.findtext("link") or "").strip()
        if not url.startswith("https://"):
            continue
        summary = re.sub(r"\s*(The post|Read more|Continue reading).*$", "", desc)[:260].rstrip()
        out.append(dict(title=title, desc=desc, cats=cats, blob=blob, deadline=deadline, url=url,
                        summary=summary + ("…" if len(desc) > 260 else "")))
    return out

def src_funding_feed(feed, fx):
    out = []
    for i in feed_items(feed, fx):
        title, blob, deadline, url, summary = i["title"], i["blob"], i["deadline"], i["url"], i["summary"]
        if not F_WANT.search(title + " " + i["cats"]) or F_SKIP.search(title) or not F_WHERE.search(blob):
            continue
        out.append(dict(
            id="auto-" + hashlib.md5(norm(title).encode()).hexdigest()[:10], title=title[:160], funder="", auto=True,
            type=(guess(blob, F_TYPES) or ["Grant"])[0], amount=None, opens=None, deadline=deadline.isoformat(), deadline_confirmed=True,
            who=guess(blob, F_WHO), stage=[], focus=guess(blob, F_FOCUS)[:3], region="Check the eligibility on the funder's page",
            summary=summary, eligibility=[], benefits=[], source=feed["name"], url=url,
            collected_by=feed["name"]))
    return out

def run_funding(out_path, cfg, fixtures=None):
    prev_auto = [f for f in previous(out_path, "items") if f.get("auto")]
    manual = json.loads((HERE / "funding-manual.json").read_text(encoding="utf-8"))
    items, titles = [], set()
    for f in manual:
        s = funding_status(f)
        if s == "closed":
            print(f"  funding: '{f['title']}' has closed and has no next round; dropped (remove it from funding-manual.json)")
            continue
        items.append(f)
        titles.add(norm(f["title"])[:30])

    fcfg = cfg.get("funding_feeds", {})
    auto = []
    if fcfg.get("enabled", False):
        for feed in fcfg.get("feeds", []):
            try:
                got = src_funding_feed(feed, fixtures)
            except Exception as e:
                got = []
                warn(f"funding feed '{feed['name']}' failed: {e}")
            print(f"{feed['name']}: {len(got)} open calls")
            if not got:
                kept = [f for f in prev_auto if f.get("collected_by") == feed["name"] and funding_status(f) == "open"]
                if kept:
                    warn(f"funding feed '{feed['name']}' gave nothing; keeping its {len(kept)} calls from last time until they close")
                got = kept
            auto += got
    seen = set(titles)
    for f in sorted(auto, key=lambda f: f["deadline"]):
        k = norm(f["title"])[:30]
        if k in seen or any(t and t in norm(f["title"]) for t in titles):
            continue  # already in the hand-checked list
        seen.add(k)
        items.append(f)

    data = {
        "updated": TODAY.isoformat(),
        "note": "Hand-checked by the Faculty, plus open calls picked up automatically from opportunity websites. Always confirm the details on the funder's own page before applying.",
        "items": items,
    }
    write(out_path, data)
    print(f"wrote {len(items)} funding opportunities to {out_path} ({sum(1 for f in items if f.get('auto'))} found automatically)")
    return data


# ---------------------------------------------------------------- scholarships
S_WANT = re.compile(r"scholarship|fellowship|bursar|studentship|graduate award|stipend", re.I)
S_LEVEL = re.compile(r"master|\bmsc\b|\bm\.sc|postgraduate|graduate|\bphd\b|doctora", re.I)
S_SKIP = re.compile(r"undergraduate only|short course|summer school|winter school|exchange|conference|online course|postdoc|"
                    r"journalis|internship|\bjobs?\b|vacanc|essay|writing|poetry|photo|film|music|art prize|leadership programme", re.I)
S_NEED_MASTERS = re.compile(r"(hold|have|possess|completed|obtained|require[sd]?)\s+(a|an|the)?\s*(relevant\s+)?master'?s?\s+degree|"
                            r"master'?s?\s+degree\s+(is\s+)?(required|mandatory)", re.I)
S_BACHELOR_OK = re.compile(r"bachelor'?s?\s+(degree\s+)?(holders?|graduates?)|(with|holding)\s+a\s+bachelor|"
                           r"directly\s+(after|from)\s+(a|your|their)\s+bachelor|straight\s+from\s+(a\s+)?bachelor", re.I)
S_REGIONS = [("Europe", r"europe|\buk\b|united kingdom|britain|england|scotland|germany|france|netherlands|belgium|sweden|norway|denmark|finland|"
              r"italy|spain|portugal|hungary|poland|austria|switzerland|ireland|czech|türkiye|turkey|erasmus"),
             ("Asia", r"china|japan|korea|singapore|taiwan|malaysia|india|thailand|hong kong|indonesia"),
             ("Middle East", r"saudi|qatar|emirates|\buae\b|lebanon|israel|kuwait|oman|jordan"),
             ("Americas", r"\busa\b|united states|america|canada|mexico|brazil|chile"),
             ("Oceania", r"australia|new zealand"),
             ("Africa", r"south africa|kenya|uganda|tanzania|rwanda|ghana|nigeria|egypt|morocco|ethiopia|algeria|senegal|botswana|mauritius")]
S_FIELD = [("Engineering programmes", r"engineer"), ("Science and engineering", r"\bstem\b|science|technolog")]

def src_scholarship_feed(feed, fx):
    out = []
    for i in feed_items(feed, fx):
        title, blob = i["title"], i["blob"]
        if not S_WANT.search(title) or not S_LEVEL.search(title + " " + i["desc"]) or S_SKIP.search(title) or not F_WHERE.search(blob):
            continue
        if re.search(r"undergraduate|bachelor", title, re.I) and not re.search(r"master|postgraduate|graduate|phd", title, re.I):
            continue  # first-degree scholarships are not for our graduates
        phd = bool(re.search(r"\bphd\b|doctora", title, re.I))
        # a master's scholarship says so in its title; the description only counts when the title doesn't name a PhD
        # (otherwise "applicants must hold a master's degree" would read as a master's scholarship)
        masters = bool(re.search(r"master|\bmsc\b|\bm\.sc|postgraduate", title, re.I)) or \
                  (not phd and bool(re.search(r"master'?s (scholarship|programme|program|study|studies)|\bmsc\b|postgraduate", i["desc"], re.I)))
        levels = []
        if masters:
            levels.append("Master's")
        if phd and S_BACHELOR_OK.search(blob) and not S_NEED_MASTERS.search(blob):
            levels.append("PhD (bachelor's accepted)")
        if not levels:
            continue  # a PhD award that needs a master's
        region = next((r for r, rx in S_REGIONS if re.search(rx, title, re.I)), None) or \
                 next((r for r, rx in S_REGIONS if re.search(rx, blob[:600], re.I)), "Check the details")
        out.append(dict(
            id="auto-" + hashlib.md5(norm(title).encode()).hexdigest()[:10], title=title[:160], provider="", auto=True,
            level=levels, coverage="Full" if re.search(r"fully[ -]funded|full scholarship|full funding", blob, re.I) else "Check the details",
            award=None, host="", region=region, field=(guess(blob, S_FIELD) or ["Any field"])[0],
            opens=None, deadline=i["deadline"].isoformat(), deadline_confirmed=True, summary=i["summary"],
            eligibility=[], benefits=[], source=feed["name"], url=i["url"], collected_by=feed["name"]))
    return out

def run_scholarships(out_path, cfg, fixtures=None):
    prev_auto = [s for s in previous(out_path, "items") if s.get("auto")]
    manual = json.loads((HERE / "scholarships-manual.json").read_text(encoding="utf-8"))
    items, titles = [], set()
    for s in manual:
        if funding_status(s) == "closed":
            print(f"  scholarships: '{s['title']}' has closed and has no next round; dropped (remove it from scholarships-manual.json)")
            continue
        items.append(s)
        titles.add(norm(s["title"])[:30])

    scfg = cfg.get("scholarship_feeds", {})
    auto = []
    if scfg.get("enabled", False):
        for feed in scfg.get("feeds", []):
            try:
                got = src_scholarship_feed(feed, fixtures)
            except Exception as e:
                got = []
                warn(f"scholarship feed '{feed['name']}' failed: {e}")
            print(f"{feed['name']}: {len(got)} open scholarships")
            if not got:
                kept = [s for s in prev_auto if s.get("collected_by") == feed["name"] and funding_status(s) == "open"]
                if kept:
                    warn(f"scholarship feed '{feed['name']}' gave nothing; keeping its {len(kept)} scholarships from last time until they close")
                got = kept
            auto += got
    seen = set(titles)
    for s in sorted(auto, key=lambda s: s["deadline"]):
        k = norm(s["title"])[:30]
        if k in seen or any(t and t in norm(s["title"]) for t in titles):
            continue
        seen.add(k)
        items.append(s)

    data = {
        "updated": TODAY.isoformat(),
        "note": "Hand-checked by the Faculty, plus scholarships picked up automatically from opportunity websites. Always confirm the details on the provider's own page before applying.",
        "items": items,
    }
    write(out_path, data)
    print(f"wrote {len(items)} scholarships to {out_path} ({sum(1 for s in items if s.get('auto'))} found automatically)")
    return data


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=str(ROOT), help="folder for jobs.json and funding.json (default: the repository root)")
    ap.add_argument("--only", choices=["jobs", "funding", "scholarships"])
    ap.add_argument("--fixtures")
    a = ap.parse_args()
    cfg = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    out = Path(a.out_dir)
    if a.only in (None, "jobs"):
        run_jobs(out / "jobs.json", cfg, a.fixtures)
    if a.only in (None, "funding"):
        run_funding(out / "funding.json", cfg, a.fixtures)
    if a.only in (None, "scholarships"):
        run_scholarships(out / "scholarships.json", cfg, a.fixtures)
