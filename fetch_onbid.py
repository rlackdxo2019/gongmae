"""창과방패 - 온비드 공매물건 수집기 (매일 오후 9시 실행)
- 공공데이터포털 '온비드 부동산 물건목록 조회서비스'(OnbidRlstListSrvc2/getRlstCltrList2) 호출
- 키는 .env 의 ONBID_SERVICE_KEY 에서만 읽는다(출력/웹페이지에 넣지 않는다).
- 실패하면 기존 data/items.json 을 유지한다(부분 데이터로 덮어쓰지 않음).
"""
import json, os, sys, time, urllib.request, urllib.parse, datetime

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "site", "data")
URL = "http://apis.data.go.kr/B010003/OnbidRlstListSrvc2/getRlstCltrList2"
# 공매 재산유형: 압류재산, 국유재산, 수탁재산, 공유재산
KINDS = {"0007": "압류재산", "0010": "국유재산", "0008": "수탁재산", "0002": "공유재산"}
ROWS = 1000


def load_key():
    if os.environ.get("ONBID_SERVICE_KEY"):
        return os.environ["ONBID_SERVICE_KEY"].strip()
    for line in open(os.path.join(BASE, ".env"), encoding="utf8"):
        if line.startswith("ONBID_SERVICE_KEY="):
            return line.split("=", 1)[1].strip()
    sys.exit("ONBID_SERVICE_KEY 없음")


def call(key, kind, page):
    q = urllib.parse.urlencode({"serviceKey": key, "pageNo": page, "numOfRows": ROWS,
                                "resultType": "json", "prptDivCd": kind, "pvctTrgtYn": "N"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(URL + "?" + q, timeout=90) as r:
                d = json.load(r)
            if d.get("header", {}).get("resultCode") != "00":
                raise RuntimeError(str(d.get("header")))
            return d["body"]
        except Exception as e:
            err = type(e).__name__ + ": " + str(e).replace(key, "***")
            if attempt == 2:
                raise RuntimeError(err)
            time.sleep(5 * (attempt + 1))


def slim(i):
    # 열 순서는 웹페이지(index.html)와 일치해야 한다
    return [i["cltrMngNo"], i["prptDivNm"], i.get("cltrUsgLclsCtgrNm") or "", i.get("cltrUsgMclsCtgrNm") or "",
            i.get("cltrUsgSclsCtgrNm") or "", i["onbidCltrNm"], i.get("lctnSdnm") or "", i.get("lctnSggnm") or "",
            i.get("apslEvlAmt") or 0, i.get("lowstBidPrcIndctCont") or 0, i.get("usbdNft") or 0,
            i.get("cltrBidBgngDt") or "", i.get("cltrBidEndDt") or "", i.get("rqstOrgNm") or i.get("orgNm") or "",
            i.get("landSqms") or 0, i.get("bldSqms") or 0, i.get("dspsMthodNm") or "", i.get("pbctStatNm") or "",
            # 18~ 상세용
            i.get("onbidCltrno") or "", i.get("pbctCdtnNo") or "", i.get("onbidPbancNo") or "", i.get("bidMthodNm") or "",
            i.get("cptnMthodNm") or "", i.get("bidDivNm") or "", i.get("evcRsbyTrgtCont") or "", i.get("dtbtRqrEdtmCont") or "",
            i.get("frstBidPrc") or 0, i.get("mdfcnDt") or "", i.get("rentMthodNm") or "", i.get("rentPerdCont") or "",
            i.get("collbBidPsblYn") or "", i.get("subtBidPsblYn") or "", i.get("pvctTrgtYn") or "", i.get("totalamtUnpcDivNm") or "",
            i.get("lctnEmdNm") or "", i.get("orgNm") or ""]


def main():
    key = load_key()
    rows, counts = [], {}
    try:
        for code, nm in KINDS.items():
            page, got = 1, 0
            while True:
                b = call(key, code, page)
                items = (b.get("items") or {}).get("item") or []
                if isinstance(items, dict):
                    items = [items]
                rows += [slim(i) for i in items]
                got += len(items)
                if got >= b["totalCount"] or not items:
                    break
                page += 1
                time.sleep(0.5)
            counts[nm] = got
            print(nm, got)
    except Exception as e:
        print("수집 실패, 기존 데이터 유지:", e)
        sys.exit(1)

    # 같은 물건이 중복되면 제거
    seen, uniq = set(), []
    for r in rows:
        k = (r[0], r[11], r[12])
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    uniq.sort(key=lambda r: r[12])
    os.makedirs(OUT, exist_ok=True)
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    meta = {"updated": now.strftime("%Y-%m-%d %H:%M"), "total": len(uniq), "counts": counts}
    tmp = os.path.join(OUT, "items.json.tmp")
    json.dump({"meta": meta, "rows": uniq}, open(tmp, "w", encoding="utf8"), ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, os.path.join(OUT, "items.json"))
    print("saved", len(uniq), os.path.getsize(os.path.join(OUT, "items.json")), "bytes")


if __name__ == "__main__":
    main()
