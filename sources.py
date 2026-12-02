"""Các adapter lấy comps meta từ từng trang. Mỗi adapter trả về list comp theo schema chung:
{name, tier, units[], carry[], items{unit:[...]}, stars{unit:n}, augments[], traits[], tags[], source}
Thêm trang mới = thêm 1 hàm + đăng ký vào ADAPTERS.
"""
import re, json, html, time, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (tft-tool)"}


def get(url, timeout=40, retries=3):
    err = None
    for _ in range(retries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read().decode("utf8", "ignore")
        except Exception as e:
            err = e
            time.sleep(1)
    raise RuntimeError(f"{url}: {err}")


def clean(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


# ---------- doihinhtft.vn (WordPress, HTML render sẵn trên server) ----------
def doihinhtft(set_no=19):
    page = get(f"https://doihinhtft.vn/doi-hinh-tft-mua-{set_no}/")
    parts = re.split(r'<div class="tcm-card"', page)[1:]
    comps = []
    for p in parts:
        head = re.match(r"([^>]*)>", p, re.S).group(1)
        attr = dict(re.findall(r'data-([\w\-]+)="([^"]*)"', head))
        name = clean((re.search(r'tcm-card-name-text">(.*?)</span>', p, re.S) or [None, ""])[1])
        badges = [clean(b) for b in re.findall(r'class="tcm-badge[^"]*">(.*?)</span>', p, re.S)]
        units, carry, items, stars, icons = [], [], {}, {}, {}
        for u in re.split(r'<div class="tcm-u"', p)[1:]:
            h = re.match(r"([^>]*)>", u, re.S).group(1)
            ua = dict(re.findall(r'data-([\w\-]+)="([^"]*)"', h))
            nm = html.unescape(ua.get("champion", ""))
            if not nm or nm in units:
                continue
            units.append(nm)
            if ua.get("carry") == "1":
                carry.append(nm)
            s = re.search(r"tcm-u-stars-(\d)", u)
            if s:
                stars[nm] = int(s.group(1))
            its = [html.unescape(i) for i in re.findall(r'data-item-name="([^"]*)"', u)]
            for tag in re.findall(r'<img[^>]*data-item-name="[^"]*"[^>]*>', u):
                n_ = re.search(r'data-item-name="([^"]*)"', tag).group(1)
                s_ = re.search(r'src="([^"]+)"', tag)
                if s_:
                    icons[html.unescape(n_)] = s_.group(1).replace("//wp-content", "/wp-content")
            if its:
                items[nm] = its
        if not units:
            continue
        cm = re.search(r'class="[^"]*tcm-copy-code-btn[^"]*"[^>]*data-code="([^"]+)"', p)
        code = html.unescape(cm.group(1)).strip() if cm else ""
        tags = badges + (["reroll"] if attr.get("reroll") == "1" else []) + (["fast9"] if attr.get("fast9") == "1" else [])
        comps.append({"name": name or "?", "tier": attr.get("tier", "B"), "units": units, "carry": carry,
                      "items": items, "item_icons": icons, "stars": stars, "augments": [], "traits": [], "tags": tags,
                      "code": code, "source": "doihinhtft.vn", "id": attr.get("comp-id")})
    return comps


# ---------- tftplus.org (Next.js + REST API công khai) ----------
def tftplus(set_name="TFTSet19", lang="vi"):
    raw = json.loads(get(f"https://tftplus.org/api/v1/build-contents/meta/{set_name}/{lang}"))
    def nice(a):
        a = re.sub(r"^(DA_|TFT\d*_)", "", a)
        a = re.sub(r"^\d+_", "", a)
        return re.sub(r"\d+$", "", a).replace("_", "")
    comps = []
    for c in raw:
        ch = c.get("champions") or []
        units = [nice(x["apiName"]) for x in ch]
        if not units:
            continue
        carry = [nice(x["apiName"]) for x in ch if x.get("items")][:3]
        comps.append({"name": c.get("title"), "tier": c.get("tier", "B"), "units": units, "carry": carry,
                      "items": {nice(x["apiName"]): x["items"] for x in ch if x.get("items")},
                      "stars": {nice(x["apiName"]): x.get("star", 1) for x in ch},
                      "augments": [a.get("name", a) if isinstance(a, dict) else a for a in c.get("priority_augments", [])],
                      "traits": [], "tags": [], "source": "tftplus.org", "id": c.get("slug")})
    return comps


def post(url, data, timeout=60):
    req = urllib.request.Request(url, data=data.encode(), headers=UA)
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf8", "ignore")


def norm(s):
    return re.sub(r"[^0-9a-zà-ỹ]", "", (s or "").lower())


def setdata_doihinhtft(set_no=19):
    """Tướng (cost, tộc hệ), tộc hệ (mốc), lõi nâng cấp từ doihinhtft.vn."""
    base = "https://doihinhtft.vn/"
    # --- tướng ---
    page = get(f"{base}tuong-tft-mua-{set_no}/")
    champs = []
    for m in re.finditer(r'<article class="tup-card[^"]*" data-cost="(\d+)"[^>]*data-traits="([^"]*)"', page):
        seg = page[m.end():m.end() + 1800]
        nm = re.search(r'alt="([^"]+)"', seg)
        role = re.search(r'tup19-role"[^>]*>(.*?)</div>', seg, re.S)
        ic = re.search(r'src="([^"]+)"', seg)
        ul = re.search(r'class="tup19-lock"[^>]*title="([^"]+)"', seg)
        champs.append({"id": norm(nm.group(1)) if nm else "", "name": html.unescape(nm.group(1)) if nm else "?",
                       "cost": int(m.group(1)), "traits": json.loads(html.unescape(m.group(2))),
                       "role": clean(role.group(1)) if role else "", "icon": ic.group(1) if ic else "",
                       "unlock": html.unescape(ul.group(1)).strip() if ul else ""})
    # --- tộc hệ ---
    page = get(f"{base}toc-he-mua-{set_no}/")
    traits = []
    for blk in re.split(r'<div class="ttp-card ', page)[1:]:
        nm = re.search(r'class="ttp-name-link"[^>]*>(.*?)</a>', blk, re.S)
        if not nm:
            continue
        typ = re.search(r'data-type="(\w+)"', blk)
        bps = [int(x) for x in re.findall(r'class="ttp-tier-number"[^>]*>(\d+)<', blk)]
        desc = re.search(r'class="ttp-desc-main">(.*?)</p>', blk, re.S)
        traits.append({"id": norm(clean(nm.group(1))), "name": clean(nm.group(1)), "type": typ.group(1) if typ else "",
                       "breakpoints": sorted(set(bps)), "desc": clean(re.sub(r"<br\s*/?>", " ", desc.group(1))) if desc else ""})
    # --- lõi ---
    augs = []
    try:
        j = json.loads(post(base + "wp-admin/admin-ajax.php", f"action=tap_get_augments&set={set_no}"))
        for a in j["data"]["augments"]:
            augs.append({"id": a["apiName"], "name": a["name"], "tier": a.get("tier"), "desc": a.get("desc", "")})
    except Exception:
        pass
    # --- trang bị (mảnh, thường, tạo tác, ánh sáng, ấn) ---
    items = []
    try:
        j = json.loads(post(base + "wp-admin/admin-ajax.php", f"action=tip_get_items&set={set_no}"))
        for it in (j.get("data") or {}).get("items") or []:
            cat = it.get("category") or it.get("type") or ""
            st_cls = [s.get("class", "") for s in (it.get("stats") or []) if isinstance(s, dict)]
            st_txt = ", ".join(s.get("display", "") for s in (it.get("stats") or []) if isinstance(s, dict) and s.get("display"))
            desc = clean(it.get("desc", ""))
            fits = classify_item(st_cls, desc, it.get("name", ""))
            ic = (it.get("icon") or "").replace("//wp-content", "/wp-content")
            items.append({"id": it.get("apiName", ""), "name": it.get("name", ""), "cat": cat,
                          "icon": ic, "desc": desc, "stats": st_txt, "fits": fits,
                          "comp": it.get("composition") or []})
    except Exception:
        pass
    return {"set": str(set_no), "setName": f"Mùa {set_no}", "champions": champs, "traits": traits,
            "augments": augs, "items": items, "emblems": [i for i in items if i["cat"] == "emblem"]}


def classify_item(st_cls, desc, name):
    """Phân loại vai trò tướng hợp với món đồ (đặc biệt cho Đồ Tạo Tác): ad, ap, tank, fighter."""
    s = set(st_cls)
    dl = (desc + " " + name).lower()
    fits = []
    is_tank = bool(s & {"s-armor", "s-mr", "s-dr"}) or ("giáp" in dl and "máu" in dl) or ("chống chịu" in dl) or ("khiên" in dl and "s-hp" in s)
    is_ad = bool(s & {"s-ad", "s-as", "s-crit"}) or any(k in dl for k in ["tầm đánh", "tốc độ đánh", "sức mạnh công kích", "chí mạng", "đòn đánh"])
    is_ap = bool(s & {"s-ap", "s-mana", "s-manaregen"}) or any(k in dl for k in ["sức mạnh phép thuật", "năng lượng", "kỹ năng", "phép"])
    is_f = bool(s & {"s-vamp"}) or ("hút máu" in dl) or (bool(s & {"s-hp"}) and (is_ad or is_ap))
    if is_tank:
        fits.append("tank")
    if is_ad:
        fits.append("ad")
    if is_ap:
        fits.append("ap")
    if is_f:
        fits.append("fighter")
    return fits or ["ad", "ap", "tank"]


def canon_units(comps, champs):
    """Đưa tên tướng trong comps về đúng tên trong danh sách tướng (vd 'Akali (K/DA)' -> 'Akali')."""
    names = {norm(c["name"]): c["name"] for c in champs}
    def fix(n):
        k = norm(n)
        if k in names:
            return names[k]
        for kk, v in sorted(names.items(), key=lambda x: -len(x[0])):
            if k.startswith(kk) or kk.startswith(k):
                return v
        return n
    for c in comps:
        c["units"] = [fix(u) for u in c["units"]]
        c["carry"] = [fix(u) for u in c.get("carry", [])]
        c["items"] = {fix(k): v for k, v in c.get("items", {}).items()}
        c["stars"] = {fix(k): v for k, v in c.get("stars", {}).items()}
    return comps


def fill_planner_codes(comps, champs, set_no=19):
    """Trích bảng hex Team Planner từ các mã sẵn có, gắn planner_id vào champs và tự sinh mã cho mọi comp."""
    mp = {c["name"]: c["planner_id"] for c in champs if c.get("planner_id")}
    for c in comps:
        code = c.get("code") or ""
        if not code.startswith("02") or len(code) < 32:
            continue
        slots = [code[2 + i * 3:5 + i * 3] for i in range(10) if code[2 + i * 3:5 + i * 3] != "000"]
        if len(slots) == len(c.get("units", [])):
            for u, s in zip(c["units"], slots):
                mp[u] = s
    for c in champs:
        if c["name"] in mp:
            c["planner_id"] = mp[c["name"]]
    suffix = f"TFTSet{set_no}"
    for c in comps:
        if c.get("code"):
            continue
        slots = [mp[u] for u in c.get("units", []) if u in mp][:10]
        if len(slots) >= 4:
            c["code"] = "02" + "".join(slots) + "000" * (10 - len(slots)) + suffix
    return mp


# ---------- coachingtft.vn (API công khai) ----------
def coachingtft(set_no=19):
    raw = json.loads(get("https://api.coachingtft.vn/api/public/tft/comps", timeout=60))
    prefix = f"{set_no}."
    matched = [c for c in raw if str(c.get("patch", "")) == str(set_no) or str(c.get("patch", "")).startswith(prefix)]
    if not matched:
        return []
    # lấy bản patch mới nhất trong set_no
    def pkey(p):
        return tuple(int(x) for x in re.findall(r"\d+", str(p)))
    latest = max((c.get("patch", "") for c in matched), key=pkey)
    comps = []
    for c in matched:
        if c.get("patch") != latest:
            continue
        units, items, stars, carry = [], {}, {}, []
        for row in c.get("board") or []:
            for cell in row or []:
                if not isinstance(cell, dict) or not cell.get("name"):
                    continue
                nm = cell["name"]
                if nm not in units:
                    units.append(nm)
                if cell.get("starLevel"):
                    stars[nm] = int(cell["starLevel"])
                its = [i["name"] for i in (cell.get("items") or []) if isinstance(i, dict) and i.get("name")]
                if its:
                    items[nm] = its
        if not units:
            units = list(c.get("champions") or [])
        if not units:
            continue
        for ip in c.get("itemPriorities") or []:
            role = (ip.get("role") or "").lower()
            ch = ip.get("champion") or ""
            ch = re.sub(r"^TFT\d+_", "", ch)
            if "chủ" in role or "carry" in role:
                if ch and ch not in carry:
                    carry.append(ch)
        if not carry:
            carry = list(items.keys())[:2]
        augs = [a["name"] for a in (c.get("augments") or []) if isinstance(a, dict) and a.get("name")]
        tags = [x for x in [c.get("levelPlan"), c.get("difficulty"), c.get("mainCategory")] if x]
        comps.append({"name": c.get("name") or "?", "tier": c.get("tier") or "B", "units": units, "carry": carry,
                      "items": items, "stars": stars, "augments": augs, "traits": [], "tags": tags,
                      "condition": c.get("conditions") or "", "note": c.get("style") or "",
                      "source": f"coachingtft.vn ({latest})", "id": str(c.get("id", ""))})
    return comps


# ---------- tftflex.com (Strapi CMS + SSR) ----------
def tftflex(set_no=19):
    from concurrent.futures import ThreadPoolExecutor
    u = f"https://cms-api.tftflex.com/api/team-sets?filters[patch][version][$startsWith]={set_no}.&pagination[pageSize]=100&populate[patch]=true&populate[post_link]=true"
    data = json.loads(get(u, timeout=30)).get("data") or []
    if not data:
        return []
    def nice_champ(k):
        k = re.sub(r"^(DA_|TFT\d*_)", "", k)
        k = re.sub(r"^\d+_", "", k)
        return re.sub(r"\d+$", "", k).replace("_", " ").strip()
    def nice_item(k):
        k = re.sub(r"^(DA_|TFT\d*_|TFT_Item_)", "", k)
        k = re.sub(r"\d+_Emblem$", " Emblem", k)
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", k).replace("_", " ").strip()

    def fetch_one(x):
        pl = x.get("post_link") or {}
        slug = pl.get("slug")
        if not slug:
            return None
        ver = (x.get("patch") or {}).get("version", str(set_no))
        try:
            h = get(f"https://tftflex.com/vi/meta/set-{set_no}/{slug}", timeout=25, retries=2)
        except Exception:
            return None
        # tách từng block champion trong payload SSR ($R[...])
        units, items, carry = [], {}, []
        pat = re.compile(r'type:"champion",entity_key:"([^"]+)"[^}]*?attachments:[^\[]*\[(.*?)\]', re.S)
        # một bài có thể có nhiều bàn (early/mid/late) -> gom theo cụm position tăng dần hoặc lấy bộ tướng lớn nhất
        boards = [[]]
        last_pos = -1
        for m in re.finditer(r'type:"champion",entity_key:"([^"]+)",position:(\d+),level:(\d+),second_entity_key:[^,]+,attachments:[^\[]*\[([^\]]*)\]', h):
            nm = nice_champ(m.group(1))
            pos = int(m.group(2))
            lvl = int(m.group(3))
            its = [nice_item(i) for i in re.findall(r'type:"item",code:"([^"]+)"', m.group(4)) if i]
            if pos <= last_pos and len(boards[-1]) >= 4:
                boards.append([])
            last_pos = pos
            boards[-1].append((nm, lvl, its))
        if not boards or not any(boards):
            return None
        # chọn bàn nhiều tướng nhất (thường là form hoàn thiện lv8/9)
        best = max(boards, key=len)
        stars = {}
        for nm, lvl, its in best:
            if nm not in units:
                units.append(nm)
            if lvl >= 2:
                stars[nm] = lvl
            if its:
                items[nm] = its
                if len(its) >= 2 and nm not in carry:
                    carry.append(nm)
        if not carry:
            carry = list(items.keys())[:2] or units[:1]
        tags = list(x.get("tags") or [])
        return {"name": x.get("name") or pl.get("title") or slug, "tier": "A", "units": units, "carry": carry[:3],
                "items": items, "stars": stars, "augments": [], "traits": [], "tags": tags,
                "source": f"tftflex.com ({ver})", "id": slug}

    with ThreadPoolExecutor(max_workers=6) as ex:
        res = [r for r in ex.map(fetch_one, data) if r]
    return res


ADAPTERS = {
    "doihinhtft.vn": lambda set_no: doihinhtft(set_no),
    "tftflex.com": lambda set_no: tftflex(set_no),
    "tftplus.org": lambda set_no: tftplus(f"TFTSet{set_no}"),
    "coachingtft.vn": lambda set_no: coachingtft(set_no),
}


def update_all(set_no=19):
    all_comps, report = [], {}
    for name, fn in ADAPTERS.items():
        try:
            c = fn(set_no)
            report[name] = f"{len(c)} comps"
            all_comps += c
        except Exception as e:
            report[name] = f"lỗi: {e}"
    return all_comps, report
