#!/usr/bin/env python3
"""Ta'am HaDaf — build the per-page "feel" data for a tractate.

Fetches every amud from Sefaria (text + cross-references), measures what is
actually on the page, and writes data/<tractate>.js for index.html.

    python3 build.py                 # Berakhot, cache in ./cache
    python3 build.py --cache DIR     # reuse an existing download

Everything the app draws comes from these measurements; nothing is random.
"""
import argparse, collections, json, math, os, re, sys, urllib.request

TRACTATES = {
    "Berakhot": {
        "he": "ברכות", "first": 2, "last": "64a",
        "chapters": [  # (first amud, Hebrew name, English gloss)
            ("2a", "מאימתי", "From when"), ("13a", "היה קורא", "One who was reading"),
            ("17b", "מי שמתו", "One whose dead"), ("26a", "תפילת השחר", "The morning prayer"),
            ("30b", "אין עומדין", "One may not stand"), ("35a", "כיצד מברכין", "How does one bless"),
            ("45a", "שלשה שאכלו", "Three who ate"), ("51b", "אלו דברים", "These are the matters"),
            ("54a", "הרואה", "One who sees"),
        ],
    },
}

# ---------------------------------------------------------------- motifs
# Matched against the literal (bold) words of the English translation.
MOTIFS = {
    "night":   r"night|midnight|evening|darkness|dark|watch(?:es)?|stars?|moon|sleep\w*|bed",
    "dawn":    r"dawn|morning|sunrise|sun|daylight|daytime|light|shines?|day breaks?",
    "shema":   r"shema|yoke|ritual fringes|phylacteries|mezuza|unify\w*|\bone\b god",
    "prayer":  r"pray\w*|amida|supplicat\w*|synagogue|quorum|bow\w*|prayer leader|eighteen",
    "bread":   r"bread|loaf|loaves|wheat|barley|grain|flour|dough|porridge|cooked|eats?|ate|eaten|meals?|food|satiat\w*|hunger|hungry",
    "wine":    r"wine|cups?|drinks?|drank|vine\w*|grapes?|kiddush|havdala|oil|intoxicat\w*|drunk",
    "growth":  r"fruits?|trees?|ground|vegetables?|herbs?|dates?|olives?|figs?|pomegranates?|gourd|field|garden|grow\w*|seeds?|fragran\w*|spices?|myrtle|balsam",
    "water":   r"waters?|rain\w*|sea|rivers?|well|immers\w*|ritual bath|wash\w*|dew|clouds?|ship",
    "fire":    r"fire|flames?|thunder|lightning|earthquakes?|comets?|storms?|wind|miracles?|wonders?|candle|lamp|burn\w*",
    "death":   r"dead|death|die[sd]?|dying|grave\w*|cemeter\w*|corpse|mourn\w*|bur(?:y|ied|ial)|eulog\w*|coffin|bier|deceased|killed|slain",
    "dream":   r"dream\w*|interpret\w*|vision",
    "temple":  r"temple|priests?|altar|offerings?|sacrific\w*|teruma|incense|levites?|sanctuary|jerusalem|ritually (?:im)?pure|impurity|purity",
    "torah":   r"torah|stud(?:y|ies|ied|ying)|scholars?|study hall|wisdom|disciples?|students?|scroll|yeshiva",
    "body":    r"bathroom|defecat\w*|urin\w*|naked\w*|excrement|seminal|emission|flesh|bathhouse|bod(?:y|ies)|intercourse|menstruat\w*|privy",
    "pain":    r"suffer\w*|afflict\w*|pain\w*|sick\w*|ill|illness|heal\w*|cr(?:y|ied|ies)|wept|weep\w*|tears|troubles?|anger|angry|wrath|sin(?:s|ned|ner|ners)?|punish\w*",
    "crown":   r"kings?|kingdom|david|queen|throne|rulers?|nasi|caesar|emperor|honor\w*|glory|crown",
    "heaven":  r"angels?|demons?|spirits?|heavens?|divine presence|world-to-come|world to come|souls?|eden|gehenna|satan|messiah|prophe\w*",
    "home":    r"wi(?:fe|ves)|wom[ae]n|husband|daughters?|child(?:ren)?|mother|household|bride\w*|groom|wedding|slaves?|servants?|maidservant|bab(?:y|ies)|barren|pregnan\w*",
}
MOTIF_RX = {k: re.compile(r"\b(?:" + v + r")\b", re.I) for k, v in MOTIFS.items()}

# ---------------------------------------------------------------- texture
# Matched against the Hebrew/Aramaic with vowels stripped.
ARGUE = r"מאי|אמאי|מנא|מנלן|קשיא|מיתיבי|תיובתא|איתיביה|ורמינהו|והתניא|והתנן|והא|אלא|תא שמע|איבעיא|היכי דמי|תיקו|בשלמא|לימא|ודלמא|אדרבה|מתקיף|פריך|לא קשיא|הכא במאי עסקינן|מאי טעמא|אי הכי"
STORY = r"מעשה|ההוא|ההיא|אזל|אתא|אתו|אזלו|יומא חד|פעם אחת|אמר ליה|אמרה ליה|אמרו ליה|אמרו לו|אמר לו|אמר להם|חזא|חזי|אשכח|שלח|בכה|קם|נפק|על לגביה|הוה קא"
LAW = r"חייב|חייבין|פטור|פטורין|אסור|מותר|יצא|יצאו|הלכה|הלכתא|מברך|מברכין|טמא|טהור|כשר|פסול|לכתחלה|דיעבד|יוצא|ידי חובתו|צריך|רשאי|שיעור|זמן"
LORE = r"הקדוש ברוך הוא|שנאמר|דכתיב|דרש|כל ה|עתיד|עולם הבא|שכינה|מלאכי|ישראל|אמר רבי .{2,12} משום|משל|לעולם"
RX = {k: re.compile(r"(?<![א-ת])(?:" + v + r")(?![א-ת])") for k, v in
      {"argue": ARGUE, "story": STORY, "law": LAW, "lore": LORE}.items()}

WEST = re.compile(r"(?<![א-ת])ו?ד?(?:רבי|רבן|ריש לקיש|בר קפרא|בן עזאי|בן זומא|הלל|שמאי)(?![א-ת])")
EAST = re.compile(r"(?<![א-ת])ו?ד?(?:רב|רבא|רבה|אביי|שמואל|רבינא|מר|עולא|זעירי|לוי)(?![א-ת])")
SAGE_EN = re.compile(r"\b((?:Rabbi|Rav|Rabban|Rabba|Rava|Abaye|Shmuel|Ravina|Ulla|Reish Lakish|Hillel|Shammai|Mar|Ben)"
                     r"(?: (?:bar|ben|b\.|[A-ZḤ][\w’'ḥ]+)){0,4})")
TORAH = {"Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy"}
WRIT = {"Psalms", "Proverbs", "Job", "Song of Songs", "Ruth", "Lamentations", "Ecclesiastes", "Esther",
        "Daniel", "Ezra", "Nehemiah", "I Chronicles", "II Chronicles"}
STOP = set("""the a an and or of to in on for is it that this with as by he she his her him they them their
was were be been are not from at one who which what when where there then said says say does did do
but if so no yes also only even all any both each had has have will would shall should may might can
could its than into upon after before until while because rather however therefore since about did
gemara mishna rabbi rav stated states teaches taught baraita verse written derived according opinion
holds case cases explained explains asked asks answers answered say said him them you your yours we
our us i me my mine these those such other another same up out over under again once own""".split())


def strip_nikud(s):
    return re.sub(r"[֑-ׇ]", "", s)


def strip_html(s):
    return re.sub(r"<[^>]+>", " ", s)


def fetch(url, path):
    if not os.path.exists(path) or os.path.getsize(path) < 200:
        req = urllib.request.Request(url, headers={"User-Agent": "taam-hadaf-build"})
        with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as f:
            f.write(r.read())
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def amudim(cfg):
    out, d = [], cfg["first"]
    while True:
        for s in "ab":
            out.append(f"{d}{s}")
            if out[-1] == cfg["last"]:
                return out
        d += 1


def build(name, cache):
    cfg = TRACTATES[name]
    os.makedirs(cache, exist_ok=True)
    pages = amudim(cfg)
    segs_all, sides = [], {}
    for p in pages:
        t = fetch(f"https://www.sefaria.org/api/texts/{name}.{p}?context=0&commentary=0", f"{cache}/t_{p}.json")
        l = fetch(f"https://www.sefaria.org/api/links/{name}.{p}?with_text=0", f"{cache}/l_{p}.json")
        verses = collections.defaultdict(list)
        for x in l:
            if x.get("category") == "Tanakh":
                book = x.get("index_title") or re.sub(r" \d.*", "", x["ref"])
                m = re.search(r":(\d+)", x.get("anchorRef", ""))
                kind = "T" if book in TORAH else "K" if book in WRIT else "N"
                verses[int(m.group(1)) if m else 1].append((kind, x["ref"]))
        in_mishna = False
        segs = []
        for i, (he, en) in enumerate(zip(t["he"], t["text"]), 1):
            if "MISHNA" in en and "<strong>" in en:
                in_mishna = True
            if "GEMARA" in en and "<strong>" in en:
                in_mishna = False
            heb = strip_nikud(strip_html(he))
            # a chapter's opening word is set <big><strong> with no MISHNA label
            if re.match(r"\s*<big><strong>", he) and "גמ" not in strip_nikud(he)[:40] and "MISHNA" not in en and "GEMARA" not in en:
                in_mishna = True
            lit = " ".join(re.findall(r"<b>(.*?)</b>", en)) or strip_html(en)
            lit = strip_html(lit)
            words = len(heb.split())
            tex = {k: len(r.findall(heb)) for k, r in RX.items()}
            tex["argue"] += lit.count("?") * 0.5
            seen = set()
            vs = [v for v in verses.get(i, []) if not (v[1] in seen or seen.add(v[1]))]
            if in_mishna:
                kind = "M"
            else:
                sc = {"Q": tex["argue"] * 1.0, "S": tex["story"] * 0.9, "L": tex["law"] * 0.8,
                      "A": tex["lore"] * 0.9 + len(vs) * 0.8}
                kind = max(sc, key=sc.get) if max(sc.values()) > 0 else "L"
            mot = {k: len(r.findall(lit)) for k, r in MOTIF_RX.items()}
            voc = [re.sub(r"[^\u0591-\u05C7\u05D0-\u05EA]", "", x) for x in strip_html(he).replace("־", " ").split()]
            segs.append({"p": p, "i": i, "w": words, "k": kind, "v": vs, "tex": tex, "mot": mot, "voc": [x for x in voc if x],
                         "west": len(WEST.findall(heb)), "east": len(EAST.findall(heb)),
                         "lit": lit, "heb": heb,
                         "sages": [re.sub(r"\s+", " ", s).strip() for s in SAGE_EN.findall(strip_html(en))]})
        sides[p] = segs
        segs_all += segs

    # tractate-wide motif rates (per word), for "what is unusual about this page"
    W = sum(s["w"] for s in segs_all)
    base = {k: sum(s["mot"][k] for s in segs_all) / W for k in MOTIFS}

    # document frequency for distinctive words
    def toks(s):
        return [w for w in re.findall(r"[a-zḥ’'-]{4,}", s.lower()) if w not in STOP]
    dafs = collections.OrderedDict()
    for p in pages:
        dafs.setdefault(int(p[:-1]), []).extend(sides[p])
    df = collections.Counter()
    tfs = {}
    for d, ss in dafs.items():
        tf = collections.Counter(w for s in ss for w in toks(s["lit"]))
        tfs[d] = tf
        df.update(tf.keys())
    N = len(dafs)

    # signature Hebrew/Aramaic words: light prefix-stripping, sage names removed, tf-idf across pages
    vocab = collections.Counter(strip_nikud(x) for s in segs_all for x in s["voc"])
    after_title, total = collections.Counter(), collections.Counter()
    for s in segs_all:
        tk = [strip_nikud(x) for x in s["voc"]]
        for a_, b_ in zip(tk, tk[1:]):
            total[b_] += 1
            if a_.lstrip("וד") in ("רבי", "רב", "בר", "בן", "רבן", "מר", "אמר", "ורבי", "דרבי", "לרבי", "כרבי"):
                after_title[b_] += 1
    names = {t for t in total if after_title[t] / total[t] > 0.45}
    HSTOP = set("אמר אמרו אומר אלא אינו אין הוא היא הכי הני האי מאי כדי כמה שנאמר דכתיב דאמר תניא תנו רבנן ליה להו לאו הוה הכא התם נמי אבל אלו כאן עליו שהוא משום רבי יהודה מאיר יוסי שמעון אליעזר יהושע יוחנן אביי רבא שמואל הונא חסדא נחמן פפא אשי יוסף זירא אמרי קמיה איכא ליכא בעי".split())
    def stem(t):
        for _ in range(2):
            if len(t) > 3 and t[0] in "והבלשדכמ" and vocab.get(t[1:], 0) >= 2:
                t = t[1:]
        return t
    hdf, htf, hform = collections.Counter(), {}, {}
    for d, ss in dafs.items():
        tf = collections.Counter()
        for s in ss:
            for x in s["voc"]:
                t = strip_nikud(x)
                if len(t) < 3 or t in names or t in HSTOP:
                    continue
                st = stem(t)
                if st in names or st in HSTOP or len(st) < 3:
                    continue
                tf[st] += 1
                if t == st:
                    hform.setdefault(st, collections.Counter())[x] += 1
        htf[d] = tf
        hdf.update(tf.keys())

    def pct(vals):
        order = sorted(vals)
        return [round(order.index(v) / max(1, len(vals) - 1), 3) for v in vals]

    out = []
    for d, ss in dafs.items():
        w = sum(s["w"] for s in ss) or 1
        mot = {k: sum(s["mot"][k] for s in ss) for k in MOTIFS}
        # lift: how much more of this motif than the tractate as a whole, damped by raw presence
        score = {}
        for k, c in mot.items():
            if c < 3:
                continue
            lift = (c / w) / base[k]
            score[k] = math.log(1 + c) * math.log2(1 + lift)
        top = sorted(score, key=score.get, reverse=True)[:4]
        tot = sum(score[k] for k in top) or 1
        palette = [[k, round(score[k] / tot, 3), mot[k]] for k in top]
        kinds = collections.Counter()
        for s in ss:
            kinds[s["k"]] += s["w"]
        mix = {k: round(kinds[k] / w, 3) for k in "MQSLA"}
        west, east = sum(s["west"] for s in ss), sum(s["east"] for s in ss)
        sages = collections.Counter(x for s in ss for x in s["sages"] if " " in x or x in ("Abaye", "Rava", "Shmuel", "Ravina", "Ulla", "Rabba", "Hillel", "Shammai"))
        words = sorted(tfs[d], key=lambda t: tfs[d][t] * math.log(N / df[t]) * (tfs[d][t] >= 3), reverse=True)[:6]
        chap = max(i for i, c in enumerate(cfg["chapters"])
                   if (int(c[0][:-1]), c[0][-1]) <= (d, "b")) if True else 0
        segs = []
        for s in ss:
            # colour each passage by whichever of the page's own themes it speaks most
            m = max(top, key=lambda k: s["mot"][k] / base[k]) if top else ""
            if m and s["mot"][m] < 1:
                m = ""
            segs.append([s["p"][-1], s["w"], s["k"], m, "".join(v[0] for v in s["v"])])
        first = " ".join(ss[0]["heb"].split()[:7])
        hw = sorted(htf[d], key=lambda t: (htf[d][t] >= 3) * htf[d][t] * math.log(N / hdf[t]) ** 1.5, reverse=True)[:3]
        hw = [hform[t].most_common(1)[0][0] if t in hform else t for t in hw]
        out.append({
            "d": d, "w": w, "pal": palette, "mix": mix, "west": west, "east": east,
            "q": round(sum(s["tex"]["argue"] for s in ss) / w * 100, 2),
            "verses": [v[1] for s in ss for v in s["v"]],
            "sages": [k for k, _ in sages.most_common(5)], "nsages": len(sages),
            "words": words, "hw": hw, "chap": chap, "open": first, "segs": segs,
        })
    # rank each page against the tractate so the picture uses its whole range
    for key, vals in (("ag", [x["q"] for x in out]), ("lum", [len(x["verses"]) / x["w"] for x in out]),
                      ("grain", [x["w"] / len(x["segs"]) for x in out])):
        for x, v in zip(out, pct(vals)):
            x[key] = v
    return {"name": name, "he": cfg["he"], "chapters": cfg["chapters"], "dafs": out}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("tractate", nargs="?", default="Berakhot")
    ap.add_argument("--cache", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache"))
    a = ap.parse_args()
    data = build(a.tractate, a.cache)
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(here, "data"), exist_ok=True)
    path = os.path.join(here, "data", a.tractate.lower() + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {path} ({os.path.getsize(path)//1024} KB, {len(data['dafs'])} dapim)")
    for x in data["dafs"]:
        print(x["d"], x["pal"][0][0], x["pal"][1][0], "|", " ".join(x["hw"]), "|", ",".join(x["words"][:3]), "| ag", x["ag"], "lum", x["lum"], "grain", x["grain"])
