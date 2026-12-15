"""창과방패 - 실거래가 비교 수집기 (fetch_onbid.py 다음에 실행)
- 국토교통부 실거래가 공개시스템 API(아파트 매매 상세 / 오피스텔 매매)를 호출해
  온비드 매각 아파트·오피스텔 물건과 단지·전용면적으로 맞춰 본 결과를 site/data/prices.json 에 저장한다.
- 키는 환경변수 MOLIT_SERVICE_KEY 또는 .env.molit 에서만 읽는다(출력·파일·웹페이지에 넣지 않는다).
- 어떤 경우에도 배포를 막지 않는다: 항상 종료코드 0. 실패하면 직전에 배포된 prices.json 을 그대로 가져오고,
  그것도 없으면 파일을 만들지 않는다(화면은 아무것도 표시하지 않는다).
- 확신이 없으면 맞추지 않는다(정확도 우선).
"""
import json, os, re, sys, time, datetime, urllib.request, urllib.parse
import xml.etree.ElementTree as ET

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "site", "data")
CACHE = os.path.join(BASE, ".price_cache")
LIVE = "https://rlackdxo2019.github.io/gongmae/data/prices.json"
EP = {
    "아파트": ("https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev", "aptNm"),
    "오피스텔": ("https://apis.data.go.kr/1613000/RTMSDataSvcOffiTrade/getRTMSDataSvcOffiTrade", "offiNm"),
}
MONTHS = 12
AREA_TOL = 1.5
STATS = {"calls": 0, "cache_hits": 0, "fail": 0}


def load_key():
    k = os.environ.get("MOLIT_SERVICE_KEY", "").strip()
    if k:
        return k
    for p in (os.path.join(BASE, ".env.molit"), os.path.join(BASE, "..", ".env.molit")):
        if os.path.exists(p):
            for line in open(p, encoding="utf8"):
                if line.startswith("MOLIT_SERVICE_KEY="):
                    return line.split("=", 1)[1].strip()
    return ""


def months_back(n):
    t = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    y, m = t.year, t.month
    out = []
    for _ in range(n):
        out.append("%04d%02d" % (y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return out


def http(key, ep, code, ym, page):
    q = urllib.parse.urlencode({"serviceKey": key, "LAWD_CD": code, "DEAL_YMD": ym, "numOfRows": 1000, "pageNo": page})
    last = None
    for attempt in range(3):
        try:
            STATS["calls"] += 1
            with urllib.request.urlopen(ep + "?" + q, timeout=40) as r:
                root = ET.fromstring(r.read())
            rc = (root.findtext("header/resultCode") or "").strip()
            if rc not in ("00", "000"):
                raise RuntimeError("resultCode " + rc)
            return root
        except Exception as e:
            last = type(e).__name__ + ": " + str(e).replace(key, "***")
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(last)


def deals_for(key, kind, code, ym, fresh):
    """한 시군구·한 달의 (취소 제외) 거래 목록. 지난달 이전은 캐시를 믿는다."""
    ep, namef = EP[kind]
    cp = os.path.join(CACHE, "%s_%s_%s.json" % (kind, code, ym))
    if not fresh and os.path.exists(cp):
        STATS["cache_hits"] += 1
        return json.load(open(cp, encoding="utf8"))
    out, page = [], 1
    while True:
        root = http(key, ep, code, ym, page)
        items = root.findall("body/items/item")
        for it in items:
            g = lambda t: (it.findtext(t) or "").strip()
            if g("cdealType"):  # 해제(취소)된 거래
                continue
            try:
                out.append([g("umdNm"), g(namef), g("jibun"), float(g("excluUseAr")),
                            int(g("dealAmount").replace(",", "")),
                            int(g("dealYear")) * 10000 + int(g("dealMonth")) * 100 + int(g("dealDay"))])
            except ValueError:
                continue
        total = int(root.findtext("body/totalCount") or 0)
        if page * 1000 >= total or not items:
            break
        page += 1
        time.sleep(0.1)
    os.makedirs(CACHE, exist_ok=True)
    json.dump(out, open(cp, "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    time.sleep(0.1)
    return out


def norm(s):
    s = re.sub(r"\(.*?\)|（.*?）", "", s or "")
    s = re.sub(r"(아파트|오피스텔|주상복합)$", "", s.strip())
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s).lower()


def norm_full(s):
    """괄호 안 글자(1차·2차·블록 구분)까지 남긴 이름 - 괄호만 다른 다른 단지를 같은 단지로 보지 않으려고."""
    s = re.sub(r"(아파트|오피스텔|주상복합)$", "", (s or "").strip())
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s).lower()


JIBUN = re.compile(r"^산?\d+(-\d+)?(번지)?$")
UNIT = re.compile(r"^(제?\d+동|제?\d+층|제?\d+호|제?[A-Za-z]\d*동|지하\d*층?|제.*)$")


def parse_name(nm):
    """온비드 물건명 -> (법정동 토큰들, 지번, 단지명). 못 읽으면 지번 None.
    형식 1: '시 구 동 지번 [외 N필지] 단지명 제N동 제N층 제N호'  형식 2: '시 구 동 지번번지 101동 212호 단지명 (동, 단지명)'"""
    t = nm.split()
    ji = None
    for i, w in enumerate(t):
        if JIBUN.match(w) and i >= 3:
            ji = i
            break
    if ji is None:
        return [], None, ""
    place = t[:ji]
    rest = [w for w in t[ji + 1:] if not (w.startswith("(") and w.endswith(")"))]
    if rest[:1] == ["외"]:  # "외 2필지"
        rest = rest[2:]
    name = []
    for w in rest:
        if UNIT.match(w):
            if name:
                break
            continue
        name.append(w)
    return place, t[ji].replace("번지", ""), " ".join(name)


def dong_key(place):
    """API 의 umdNm 은 읍·면 아래 리는 '읍면 리' 로 온다."""
    if len(place) >= 2 and place[-1].endswith("리") and place[-2].endswith(("읍", "면")):
        return place[-2] + " " + place[-1]
    return place[-1]


def lawd(codes, sido, sgg):
    if sido == "전남광주통합특별시":
        c = {codes.get("광주광역시 " + sgg), codes.get("전라남도 " + sgg)} - {None}
        return c.pop() if len(c) == 1 else None
    return codes.get("%s %s" % (sido, sgg))


def build(items, codes, key):
    targets = [r for r in items if r[16] == "매각" and r[4] in EP and r[15]]
    per = {}  # 관리번호 -> 대표 행 (한 물건의 여러 회차는 같은 단지·면적)
    for r in targets:
        per.setdefault(r[0], r)
    need, unmapped = {}, 0
    for r in per.values():
        c = lawd(codes, r[6], r[7])
        if not c:
            unmapped += 1
            continue
        need.setdefault((r[4], c), []).append(r)
    ms = months_back(MONTHS)
    pool = {}
    for (kind, c), rs in need.items():
        allv, failed = [], False
        for i, ym in enumerate(ms):
            try:
                allv += [d + [ym] for d in deals_for(key, kind, c, ym, fresh=(i < 2))]
            except Exception as e:
                failed = True
                STATS["fail"] += 1
                print("실패", kind, c, ym, str(e)[:120])
        pool[(kind, c)] = (allv, failed)
    res, st = {}, {"대상": len(per), "코드없음": unmapped, "조회실패": 0, "이름": 0, "지번": 0, "미매칭": 0, "모호": 0}
    for (kind, c), rs in need.items():
        allv, failed = pool[(kind, c)]
        if failed and not allv:
            st["조회실패"] += len(rs)
            continue
        for r in rs:
            place, jb, nm = parse_name(r[5])
            if jb is None or not place:
                st["미매칭"] += 1
                continue
            area = r[15]
            umd = dong_key(place)
            nn = norm(nm)
            if len(nn) < 2:
                nn = ""
            nf = norm_full(nm)
            cand = {}
            for d in allv:
                if d[0] != umd:
                    continue
                da = abs(d[3] - area)
                if da > AREA_TOL:
                    continue
                dn = norm(d[1])
                same_j = d[2] == jb
                loose = bool(nn) and bool(dn) and (dn == nn or (min(len(dn), len(nn)) >= 3 and (dn in nn or nn in dn)))
                exact = bool(nf) and norm_full(d[1]) == nf
                if nn:
                    # 이름이 있으면: (같은 지번 + 이름이 같거나 포함) 또는 (이름이 괄호까지 완전히 같음)
                    ok, basis = (same_j and loose) or exact, 1
                else:
                    # 이름이 없으면: 같은 법정동·같은 지번이고 면적이 0.5㎡ 안(사실상 같은 호실 면적)일 때만
                    ok, basis = same_j and da <= 0.5, 2
                if ok:
                    cand.setdefault((d[0], d[1], d[2]), []).append((d, basis))
            if not cand:
                st["미매칭"] += 1
                continue
            if len(cand) > 1:
                st["모호"] += 1
                continue
            (k, v), = cand.items()
            basis = v[0][1]
            v = [(d, None) for d, _ in v]
            amts = [d[4] for d, _ in v]
            res[r[0]] = [round(sum(amts) / len(amts)), len(amts), min(amts), max(amts), max(d[5] for d, _ in v), basis]
            st["이름" if basis == 1 else "지번"] += 1
    return res, st


def fallback_live():
    try:
        with urllib.request.urlopen(LIVE, timeout=30) as r:
            d = json.load(r)
        if isinstance(d, dict) and d.get("p"):
            return d
    except Exception as e:
        print("직전 배포본 없음:", type(e).__name__)
    return None


def main():
    try:
        key = load_key()
        ip = os.path.join(OUT, "items.json")
        if not key or not os.path.exists(ip):
            raise RuntimeError("키 또는 items.json 없음")
        items = json.load(open(ip, encoding="utf8"))["rows"]
        codes = json.load(open(os.path.join(BASE, "lawd_codes.json"), encoding="utf8"))
        res, st = build(items, codes, key)
        print("통계", json.dumps(st, ensure_ascii=False), "호출", STATS)
        # 호출이 절반 넘게 실패했으면 부분 데이터로 덮지 않는다
        if not res or STATS["fail"] > 0.5 * max(1, STATS["calls"] // 1):
            raise RuntimeError("결과 없음 또는 조회 실패 과다")
        now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
        doc = {"meta": {"updated": now.strftime("%Y-%m-%d %H:%M"), "months": MONTHS, "n": len(res)}, "p": res}
    except Exception as e:
        print("실거래가 수집 건너뜀:", str(e).replace(load_key() or "\0", "***")[:200])
        doc = fallback_live()
        if doc:
            print("직전 배포본 유지:", len(doc["p"]))
    if doc:
        os.makedirs(OUT, exist_ok=True)
        tmp = os.path.join(OUT, "prices.json.tmp")
        json.dump(doc, open(tmp, "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, os.path.join(OUT, "prices.json"))
        print("saved prices", len(doc["p"]))


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # 배포를 막지 않는다
        print("예외 무시:", type(e).__name__)
    sys.exit(0)
