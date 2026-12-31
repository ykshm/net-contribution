"""過去の年の税と社会保険料の制度の表を、年ごとの値にまとめる。

使い方:
  python3 scripts/build_history.py           # data/raw/ のファイルから data/history.json と site/history.js を作る
  python3 scripts/build_history.py --fetch   # 賃金と物価の系列を統計ダッシュボード API から取り直してから作る

読むファイル:
  data/raw/history_research.json    過去の制度の表(公的な出典で調べたもの。項目ごとに table、source、status、note)
  data/raw/children_research.json   子どもに関する制度の表。items.child_allowance_history(児童手当の期間ごとの額、対象、所得制限)を使う
  data/raw/childcare_school_research.json  保育と高校の制度の表。items.high_school_support_history(高校の就学支援金の、改正ごとの額と所得制限)を使う
  data/raw/dashboard_history_*.json 賃金と消費者物価指数の系列(このスクリプトが取得して保存する)
  data/params/2026.json             2026年の制度。調べた表の最新の行と一致することを確かめる

作るファイル:
  data/history.json   年ごとの制度の値、賃金と物価の指数、児童手当の制度、高校の就学支援金の制度、出典、埋めた箇所、未確認の箇所
  site/history.js     計算ツールが読む形(1984〜2025年。2026年は data/params/2026.json を使う)。高校の就学支援金は、所得制限がある年度だけ

年の途中で変わる率と上限は、月数で按分して1年の値にする。
表に値がない期間と未確認の行は、期間が最も近い確認済みの行の値で埋め、fills に記録する。
"""
import datetime
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
API = "https://dashboard.e-stat.go.jp/api/1.0/Json/getData"
FIRST, LAST = 1984, 2026
START, END = FIRST * 12, LAST * 12 + 11  # 月の通し番号(年 × 12 + 月 − 1)
TOTAL_REMUNERATION = 2003 * 12 + 3       # 総報酬制の開始(2003年4月分)。賞与にも月給と同じ料率がかかる

# 統計ダッシュボードの系列。ファイル名: (系列コード, 説明)
SERIES = {
    "cpi_total": ("0703010601010090000", "消費者物価指数(総合)2025年基準"),
    "wage_male_to2019": ("0302120101000010010", "きまって支給する現金給与額(男)(～2019)"),
    "wage_male": ("0302120101000010011", "きまって支給する現金給与額(男)"),
    "wage_female_to2019": ("0302120201000010010", "きまって支給する現金給与額(女)(～2019)"),
    "wage_female": ("0302120201000010011", "きまって支給する現金給与額(女)"),
}

# 調べた表の note にだけ書かれている値を、行として足す
SUPPLEMENT = {
    "national_pension_premium": [
        {"from": "1983-04", "to": "1984-03", "monthly_amount": 5830, "status": "confirmed",
         "note": "表の note による。1983年度の月額"}],
    "care_insurance_rate": [
        {"from": "1984-01", "to": "2000-03", "rate": 0, "status": "confirmed", "nofill": True, "note": "制度の開始前"}],
}

fills = []  # 埋めた箇所の記録


def fetch_series():
    """賃金と物価の系列を取得して data/raw/ に保存する。全国の、暦年の値だけを残す。"""
    sys.dont_write_bytecode = True  # scripts/__pycache__ を作らない
    from fetch_dashboard import fetch_meta  # 系列名、単位、定義の取得は既存の関数を使う
    today = datetime.date.today().isoformat()
    for name, (code, _) in SERIES.items():
        url = API + "?" + urllib.parse.urlencode({"Lang": "JP", "IndicatorCode": code, "RegionCode": "00000"})
        with urllib.request.urlopen(url, timeout=120) as r:
            body = json.load(r)["GET_STATS"]
        if body["RESULT"]["status"] != "0":
            raise RuntimeError(f"{code}: {body['RESULT']['errorMsg']}")
        rows = [o["VALUE"] for o in body["STATISTICAL_DATA"]["DATA_INF"]["DATA_OBJ"]]
        values = sorted(({"time": v["@time"], "region": v["@regionCode"], "value": float(v["$"])} for v in rows
                         if v["@cycle"] == "3" and v.get("@isSeasonal", "1") == "1" and v["$"] not in ("", "-", None)),
                        key=lambda x: x["time"])
        meta = fetch_meta(code, "3")
        out = {"source": {"provider": "統計ダッシュボード(総務省統計局)", "indicator_code": code, "indicator_name": meta["name"],
                          "unit": meta["unit"], "stat_name": meta["stat_name"], "definition": meta["definition"],
                          "cycle": "暦年", "fetched": today, "url": url},
               "values": values}
        path = RAW / f"dashboard_history_{name}.json"
        path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{name}: {len(values)}件 {values[0]['time']}〜{values[-1]['time']} -> {path.name}")


def series(name):
    data = json.loads((RAW / f"dashboard_history_{name}.json").read_text(encoding="utf-8"))
    return {int(v["time"][:4]): v["value"] for v in data["values"]}, data["source"]


def ym(text, end=False):
    """"1984"、"1984-04"、"1984-04-01" を月の通し番号にする。年だけの場合、始まりは1月、終わりは12月。"""
    parts = str(text).split("-")
    month = int(parts[1]) if len(parts) > 1 else (12 if end else 1)
    return int(parts[0]) * 12 + month - 1


def label(m):
    return f"{m // 12}-{m % 12 + 1:02d}"


def timeline(item, rows, value, default_status, describe):
    """行の一覧を、月ごとの値にする(START〜END)。

    確認済みの行(status が confirmed か partly_confirmed で、値がある)はその値を使う。
    未確認の行と、行がない期間は、期間が最も近い確認済みの行の値で埋める。前後の行までの間隔が同じなら前の行を使う。
    """
    items = []
    for r in rows:
        a = ym(r["from"])
        b = ym(r["to"], end=True) if r.get("to") else 10 ** 9
        v = value(r)
        ok = r.get("status", default_status) in ("confirmed", "partly_confirmed") and v is not None
        items.append({"a": a, "b": b, "v": v, "ok": ok, "row": r})
    owner = {}
    for i, it in enumerate(items):  # 期間が重なる場合は、後に書かれた行を使う
        for m in range(max(it["a"], START), min(it["b"], END) + 1):
            owner[m] = i
    sources = [it for it in items if it["ok"] and not it["row"].get("nofill")]
    out, m = {}, START
    while m <= END:
        i = owner.get(m)
        if i is not None and items[i]["ok"]:
            out[m] = items[i]["v"]
            m += 1
            continue
        e = m  # 同じ未確認の行、または行がない期間が続く範囲
        while e + 1 <= END and owner.get(e + 1) == i:
            e += 1
        span = (items[i]["a"], items[i]["b"]) if i is not None else (m, e)
        def gap(c):
            return c["a"] - span[1] - 1 if c["a"] > span[1] else span[0] - c["b"] - 1 if c["b"] < span[0] else 0
        best = min(sources, key=lambda c: (gap(c), c["a"]))
        for k in range(m, e + 1):
            out[k] = best["v"]
        fills.append({"item": item, "period": f"{label(m)}〜{label(e)}",
                      "reason": "未確認の行(記憶による値など)" if i is not None else "表に行がない",
                      "used": f"{best['row']['from']}〜{best['row'].get('to') or ''} の行の値({describe(best['v'])})"})
        m = e + 1
    return out


def year_mean(months, year, pick=lambda v: v):
    return sum(pick(months[year * 12 + k]) for k in range(12)) / 12


def by_year(rows, year, missing_ok=False):
    """暦年または年度の表から、その年の行を返す。"""
    for r in rows:
        if int(str(r["from"])[:4]) <= year and (r.get("to") is None or year <= int(str(r["to"])[:4])):
            return r
    if missing_ok:  # 減税の表は、減税がない年に行がない
        return None
    raise KeyError(year)


def quick_table(steps):
    """[{up_to, rate}] の超過累進の表を、速算表 [上限, 率, 控除額] にする。"""
    out, sub, prev = [], 0.0, None
    for s in steps:
        if prev is not None:
            sub += (s["rate"] - prev["rate"]) * prev["up_to"]
        out.append([s["up_to"], s["rate"], round(sub, 2)])
        prev = s
    return out


def pct(x):
    return f"{x * 100:.4g}%"


# --- 児童手当(docs/method.md の 9.6) ---
# 支給対象の書き方: (第何子から, 対象の満年齢の上限)。年度の区切りは使わず、その年に達する満年齢で近似する。
ELIGIBLE = [
    ("第2子以降、義務教育就学前", 2, 6), ("第1子から、3歳未満", 1, 2), ("義務教育就学前まで", 1, 6),
    ("小学校第3学年修了前まで", 1, 9), ("小学校第6学年修了前まで", 1, 12), ("小学校修了前まで", 1, 12),
    ("中学校修了まで", 1, 15), ("高校生年代まで", 1, 18)]
# 月額の表の、年齢の区分のキーと、その区分の満年齢の上限
AGE_BANDS = [("under_3", 2), ("age_3_to_elementary", 12), ("junior_high", 15), ("age_3_to_high_school_age", 18)]


def allowance_bands(monthly, max_age):
    """月額の表を [[満年齢の上限, [第1子の額, 第2子の額, 第3子以降の額]], ...] にする。"""
    def ranks(v):
        if isinstance(v, dict):
            both = v.get("first_and_second_child")
            return [both or 0, both if both is not None else v.get("second_child", 0), v["third_child_and_later"]]
        return [v, v, v]
    third = monthly.get("third_child_and_later")
    out = []
    for key, top in AGE_BANDS:
        if key in monthly:
            a = ranks(monthly[key])
            if third is not None:  # 現行の制度: 第3子以降は年齢によらず同じ額
                a[2] = third
            out.append([top, a])
    if not out:
        out = [[max_age, ranks(monthly["all"] if "all" in monthly else monthly)]]
    assert out[-1][0] == max_age, (monthly, max_age)
    return out


def child_allowance(P):
    """児童手当の制度を、月ごとに決め、年ごとの [制度の番号, 月数] の一覧にする。

    制度が変わる月が表に年しか書かれていない場合は、前の行の終わりの翌月、それも分からなければその年の1月から当てる。
    所得制限の限度額は、会社員と公務員には収入の目安(salary)、自営業には所得の額(income)を使う。
    1997年度から2000年度までは、年度ごとに確認した額を、6月分から翌年5月分までに当てる。2001年の改正の後の額は2001年6月分から。
    1997年5月分までは、額を確認していないので、最も近い1997年度の額で埋める。
    2010年3月までの会社員と公務員は、特例給付(児童手当と同額)の限度額で判定する。
    """
    item = json.loads((RAW / "children_research.json").read_text(encoding="utf-8"))["items"]["child_allowance_history"]
    V = item["values"]
    man = lambda x: round(x * 10000)

    def parse(text):  # "1992-01"、"2000(平成12年)"、"2012-06分から" → (年, 月または None)
        m = re.match(r"(\d{4})(?:-(\d{2}))?", str(text))
        return int(m.group(1)), int(m.group(2)) if m.group(2) else None

    # 期間の始まりの月
    periods, assumed = [], []
    for i, r in enumerate(V["periods"]):
        assert r["status"].startswith("confirmed"), r
        y, mo = parse(r["from"])
        if mo is None and i and parse(V["periods"][i - 1]["to"])[1] is not None:
            py, pm = parse(V["periods"][i - 1]["to"])
            start = py * 12 + pm  # 前の行の終わりの翌月
            assert start // 12 == y, r
        else:
            start = y * 12 + (mo or 1) - 1
            if mo is None:
                assumed.append(y)
        text = r["eligible"]
        min_rank, max_age = next((a, b) for t, a, b in ELIGIBLE if text.startswith(t) and (text == t or text[len(t)] == "("))
        bands = allowance_bands(r["monthly_yen"], max_age)
        assert all(b[1][k] == 0 for b in bands for k in range(min_rank - 1)) and all(b[1][min_rank - 1] > 0 for b in bands), r
        periods.append({"start": start, "name": r.get("name", "児童手当"), "eligible": text, "min_rank": min_rank,
                        "max_age": max_age, "bands": bands, "income_limit": r["income_limit"], "row": r})
    for i, p in enumerate(periods):
        p["end"] = periods[i + 1]["start"] - 1 if i + 1 < len(periods) else END
        ty, tm = parse(p["row"]["to"]) if p["row"].get("to") else (None, None)
        assert tm is None or ty * 12 + tm - 1 == p["end"], p["row"]  # 月まで書かれた終わりは、次の行の始まりの前月と一致する
    first = periods[0]
    if first["start"] > START:  # 表より前の期間は、最も近い行(最初の行)で埋める
        fills.append({"item": "児童手当の額と対象", "period": f"{label(START)}〜{label(first['start'] - 1)}", "reason": "表に行がない",
                      "used": f"{label(first['start'])}〜{label(first['end'])} の行の値({first['eligible']})"})

    # 所得制限の限度額。[始まりの月, 終わりの月, 限度額]
    sal, inc = V["income_limit_model_household_annual_income_man_yen"], V["income_limit_model_household_income_base_man_yen"]
    t12, tup = V["income_limit_table_2012_06_to_2024_09_man_yen"], V["upper_limit_table_2022_10_to_2024_09_man_yen"]
    last_old = next(p for p in periods if p["row"].get("name") == "子ども手当")["start"] - 1  # 子ども手当の前月(2010年3月)
    p12 = next(p for p in periods if "income_limit_applies_from" in p["row"])
    y, mo = parse(p12["row"]["income_limit_applies_from"]); from12 = y * 12 + mo - 1
    y, mo = parse(p12["row"]["special_benefit_upper_limit_from"]); from_upper = y * 12 + mo - 1
    special = V["special_benefit"]["from_2012_06"]["monthly_yen"]
    assert special == p12["row"]["monthly_yen"]["special_benefit_above_income_limit"]
    assert sal["fy2009"] == {"non_employee": sal["from_2006_reform"]["allowance"], "employee": sal["from_2006_reform"]["special_benefit_employees"]}
    assert t12["3"] == {"income": inc["from_2012_06"]["income_limit"], "annual_income_guide": sal["from_2012_06"]["income_limit"]}
    assert tup["3"]["annual_income_guide"] == sal["from_2022_10_payment"]["upper_limit_for_special_benefit"]
    assert t12["per_additional_dependent"] == tup["per_additional_dependent"]

    def model(key):  # 夫婦と児童2人の世帯の額だけが分かる期間。子の数によらず同じ額を使う
        return {"salary": [man(sal[key]["special_benefit_employees"])], "income": [man(inc[key]["allowance"])], "step": 0,
                "over": 0, "upper": None, "basis": "夫婦と児童2人の世帯の額。会社員と公務員は特例給付の限度額(収入の目安)、自営業は児童手当の限度額(所得)"}

    def table(t):  # 扶養親族等の数(0〜5人)ごとの額
        return {"salary": [man(t[str(n)]["annual_income_guide"]) for n in range(6)], "income": [man(t[str(n)]["income"]) for n in range(6)]}
    step = man(t12["per_additional_dependent"])
    basis12 = "扶養親族等の数ごとの額。会社員と公務員は収入の目安、自営業は所得の額"

    # 1997〜2000年度は、年度ごとに確認した額(夫婦と児童2人の世帯。6月分から翌年5月分)
    fy = V["income_limit_model_household_by_fiscal_year_man_yen"]
    span = lambda key: (ym(fy[key]["from"]), ym(fy[key]["to"]))

    def fiscal(key, note=""):
        r = fy[key]
        assert r["status"] == "confirmed", r
        return dict(model("until_2001_reform"), salary=[man(r["annual_income"]["special_benefit"])], income=[man(r["income"]["allowance"])],
                    basis=f"{key[2:]}年度の、夫婦と児童2人の世帯の額。会社員と公務員は特例給付の限度額(収入の目安)、自営業は児童手当の限度額(所得){note}")
    (a97, b97), (a98, b98), (a99, b99), (a00, b00) = span("fy1997"), span("fy1998"), span("fy1999"), span("fy2000")
    from01 = ym(fy["fy2001_applied_from"])  # 2001年の改正の後の額は、2001年6月分から
    assert (b97 + 1, b98 + 1, b99 + 1, b00 + 1) == (a98, a99, a00, from01)
    # 1999年度と2000年度の収入の目安は「2001年の改正の直前の額」と同じ。所得の額は、表では2000年度(改正の直前)の額だけ
    before01 = {"allowance": sal["until_2001_reform"]["allowance"], "special_benefit": sal["until_2001_reform"]["special_benefit_employees"]}
    assert fy["fy1999"]["annual_income"] == before01 == fy["fy2000"]["annual_income"] and fy["fy1999"]["income"] is None and fy["fy2000"]["income"] is None
    limits = [
        [START, a97 - 1, fiscal("fy1997", "。1997年5月分までは額を確認していないので、この額で埋めた")],
        [a97, b97, fiscal("fy1997")],
        [a98, b98, fiscal("fy1998")],
        [a99, from01 - 1, model("until_2001_reform")],
        [from01, 2006 * 12 - 1, model("from_2001_reform")],
        [2006 * 12, last_old, model("from_2006_reform")],
        [from12, from_upper - 1, dict(table(t12), step=step, over=special, upper=None, basis=basis12)],
        [from_upper, p12["end"], dict(table(t12), step=step, over=special, upper=table(tup), basis=basis12)],
    ]
    fills.append({"item": "児童手当の所得制限の限度額", "period": f"{label(START)}〜{label(a97 - 1)}", "reason": "未確認(1996年度以前の各年度の額)",
                  "used": f"1997年度({label(a97)}〜{label(b97)})の額(収入の目安{limits[0][2]['salary'][0]:,}円、所得{limits[0][2]['income'][0]:,}円)"})
    fills.append({"item": "児童手当の所得制限の限度額(自営業に使う所得の額)", "period": f"{label(a99)}〜{label(b99)}",
                  "reason": "未確認(1999年度の、夫婦と児童2人の世帯の所得の額。確認できたのは夫婦と児童3人の世帯の額だけ)",
                  "used": f"2001年の改正の直前の額(所得{limits[3][2]['income'][0]:,}円)"})

    # 月ごとの制度をまとめ、同じ内容のものに番号を付ける
    rules, keys, years = [], {}, {}
    for yr in range(FIRST, LAST + 1):
        segs = []
        for m in range(yr * 12, yr * 12 + 12):
            p = next(x for x in periods if x["start"] <= m <= x["end"]) if m >= first["start"] else first
            lim = next((x[2] for x in limits if x[0] <= m <= x[1]), None)
            assert (lim is not None) == bool(p["income_limit"]) or (p is p12 and m < from12), (label(m), p["row"])
            rule = {"name": p["name"], "min_rank": p["min_rank"], "max_age": p["max_age"], "bands": p["bands"],
                    "limit": {k: v for k, v in lim.items() if k != "basis"} if lim else None}
            key = json.dumps(rule, ensure_ascii=False, sort_keys=True)
            if key not in keys:
                keys[key] = len(rules)
                rules.append(rule)
            if segs and segs[-1][0] == keys[key]:
                segs[-1][1] += 1
            else:
                segs.append([keys[key], 1])
        years[str(yr)] = segs

    # 2026年の制度が data/params/2026.json と一致することを確かめる
    now, A = rules[years[str(LAST)][0][0]], P["children"]["allowance"]
    m = A["monthly_yen"]
    assert years[str(LAST)] == [[years[str(LAST)][0][0], 12]] and now["limit"] is None and now["max_age"] == A["max_age"] and now["bands"] == [
        [2, [m["under_3"], m["under_3"], m["third_child_and_later"]]],
        [A["max_age"], [m["age_3_and_over"], m["age_3_and_over"], m["third_child_and_later"]]]], "児童手当の表と data/params/2026.json が一致しない"

    missing = fy["not_found_fiscal_years"]  # 額を載せた資料が見つかっていない年度
    assert missing == list(range(missing[0], missing[-1] + 1)) and missing[-1] + 1 == a97 // 12
    unconfirmed = [
        f"児童手当の所得制限の限度額({START // 12}年{START % 12 + 1}月〜{(a97 - 1) // 12}年{(a97 - 1) % 12 + 1}月): 1996年度以前の各年度の額を確認していない"
        f"({missing[0]}〜{missing[-1]}年度は資料が見つかっていない)。1997年度の額で埋めた",
        "児童手当の所得制限の限度額(1998年度、1999年度): 前年1月の会議資料の「(案)」の値。1998年度の夫婦と児童2人の世帯の額は、翌年の資料では直接は照合できていない",
        "児童手当の所得制限の限度額(1999年度): 夫婦と児童2人の世帯の所得の額を確認していない(夫婦と児童3人の世帯の額だけ)。2001年の改正の直前の額で埋めた。"
        "収入の目安は、2000年度が据え置きであることから、2000年度と同じと読んだ額",
        f"児童手当の改正の月({'、'.join(str(y) for y in assumed)}年)と、所得制限の限度額の改定の月(2006年): 確認していない。表の年の1月から当てた",
        "児童手当の1992年1月から1994年1月までの経過措置: 段階ごとの対象の年齢を確認していない。1992年1月から新しい対象(第1子から、3歳未満)を当てた",
        "児童手当の2000年と2004年の改正の後の月額: 白書に変更の記載がないので、前の期間と同じと読んだ額",
        "児童手当の第何子かの数え方(2024年9月まで): 確認していない。現在の数え方(22歳までの年上のきょうだいを数える)を全期間に使う",
        "特例給付の上限(表では2022年10月支給分から): 2022年10月分から当てた。10月の支給が6〜9月分を指すなら、実際の開始は4か月早い",
        "児童手当の1984年、1985年の額と対象: 表に行がない。1986年からの行の値で埋めた",
    ]
    approximations = [
        "児童手当の対象の年齢は、年度の区切りを使わず、その年に達する満年齢で決める(3歳未満は2歳まで、義務教育就学前は6歳まで、小学校第3学年修了前は9歳まで、小学校修了前は12歳まで、中学校修了までは15歳まで、高校生年代までは18歳まで)",
        "児童手当は、年の途中で制度が変わった年に、月ごとの制度の額を足す",
        "児童手当の所得制限は、本人(受給者とみなす)のその年の名目の年収で判定する。本来は前年の所得で、6月分から翌年5月分までを判定する",
        "児童手当の所得制限で比べる額: 会社員と公務員は年収と収入の目安、自営業は名目の付加価値と所得の限度額。限度額以上を超えた扱いにする",
        "2010年3月までの会社員と公務員は、特例給付(児童手当と同額)の限度額で判定する。特例給付は児童手当として計上する",
        "2010年3月までの限度額は、夫婦と児童2人の世帯の額を、子の数によらず使う"
        f"(1998年度は、扶養親族等1人につき所得の額で{man(fy['fy1998']['per_dependent_step_income']):,}円の差があることを確認したが、使っていない)",
        "2012年6月からの限度額の表の扶養親族等の数は、その年に児童手当の対象の年齢にある子の数とする。配偶者は数えない。6人以上は1人につき38万円を足す(収入の目安にも同じ額を足す)",
    ]
    doc = {
        "note": "data/raw/children_research.json の items.child_allowance_history から作る。years は年ごとの [rules の番号, 月数]",
        "periods": [{"from": label(p["start"]), "to": label(p["end"]) if p["end"] < END else None,
                     "name": p["name"], "eligible": p["eligible"], "min_rank": p["min_rank"], "max_age": p["max_age"],
                     "bands": p["bands"], "status": p["row"]["status"]} for p in periods],
        "limits": [{"from": label(a), "to": label(b), **lim} for a, b, lim in limits],
        "rules": rules, "years": years, "source": item["source"], "status": item["status"],
    }
    return doc, {"rules": rules, "years": {y: v for y, v in years.items() if int(y) < LAST}}, unconfirmed, approximations


# --- 高校の就学支援金(docs/method.md の 9.7) ---
SCHOOL_SUPPORT_FIRST = 2010  # 公立高校の授業料の不徴収と、就学支援金が始まった年度


def high_school_support(P):
    """高校の就学支援金の制度を、年度ごとの行にする(2010年度から)。

    調べた表は、制度が変わった年度(2010、2014、2020、2025、2026年度)ごとの記述である。年度 y には、y 以前で最も新しい記述を使う。
    所得制限の年収の目安は、表にある「両親の一方が働き、高校生1人と中学生1人」の世帯の額(万円)を使い、
    各年度の記述の文にその額が書かれていることを確かめる。
    2009年度以前の公立高校の授業料は、全国の標準額を国の資料で確認できていないので、行を作らない。
    """
    item = json.loads((RAW / "childcare_school_research.json").read_text(encoding="utf-8"))["items"]["high_school_support_history"]
    assert item["status"] == "confirmed", item["status"]
    V = item["values"]
    tuition = V["public_high_school_tuition"]
    guide_man = V["fy2020"]["income_guide_by_household"]["one_earner_high_school_and_junior_high"][0]
    guide = f"約{guide_man}万円"

    def tiers(rows):  # 私立の額。所得の区分ごとの [条件, 額]
        return [{"condition": r["condition"], "yen": r["amount"]} for r in rows]

    def private(rows):
        return {"min_yen": min(r["yen"] for r in rows), "max_yen": max(r["yen"] for r in rows), "tiers": rows}

    # 2010年度: 公立は授業料を徴収しない。私立は118,800円と、低所得の世帯への加算。所得制限なし
    f10 = V["fy2010"]
    assert f10["income_limit"] == "なし" and f10["public"] == "授業料不徴収" and tuition["fy2010_to_fy2013"]["annual_yen_charged"] == 0
    r2010 = {"public": {"scheme": "授業料不徴収", "tuition_yen": 0, "support_yen": None},
             "private": private([{"condition": "基準額", "yen": f10["private_base"]}] + tiers(f10["private_addon"])),
             "income_limit": None}
    # 2014年度: 公立にも就学支援金。所得制限あり。2014年4月以降の入学者から(学年進行)
    f14 = V["fy2014"]
    assert guide + "以上" in f14["income_limit"] and "2014年4月以降の入学者から" in f14["effective"]
    assert f14["amount_public"] == tuition["fy2014_onward"]["annual_yen"]
    limit = {"guide_yen": guide_man * 10000, "above_limit_public_yen": 0, "entrants_from": 2014}
    r2014 = {"public": {"scheme": "就学支援金", "tuition_yen": tuition["fy2014_onward"]["annual_yen"], "support_yen": f14["amount_public"]},
             "private": private(tiers(f14["amounts_private"])), "income_limit": limit}
    # 2020年度: 私立の額の引き上げ。所得制限は同じ
    f20 = V["fy2020"]
    assert f20["income_limit"] == f"年収{guide}以上は対象外" and f20["amount_public"] == f14["amount_public"]
    r2020 = {"public": r2014["public"], "private": private(tiers(f20["amounts_private"])), "income_limit": limit}
    # 2025年度: 年収の目安以上の世帯にも、高校生等臨時支援金として公立の額と同じ額を支給
    f25 = V["fy2025"]
    assert f"年収{guide}以上の世帯にも" in f25["change"] and f"年{f25['amount_public']:,}円" in f25["change"]
    assert f25["amount_public"] == f14["amount_public"]
    r2025 = {"public": r2014["public"], "private": private(tiers(f25["amounts_private"])),
             "income_limit": dict(limit, above_limit_public_yen=f25["amount_public"], above_limit_name="高校生等臨時支援金")}
    # 2026年度: 所得制限なし。data/params/2026.json の私立の上限額と一致することを確かめる
    f26 = V["fy2026"]
    assert f26["income_limit"] == "なし" and f26["amount_public"] == f14["amount_public"]
    assert f26["amount_private_full_time"] == P["education"]["high_school_tuition_support_cap_yen"], \
        "就学支援金の私立の上限額が、調べた表と data/params/2026.json で一致しない"
    r2026 = {"public": r2014["public"],
             "private": private([{"condition": "私立全日制の上限", "yen": f26["amount_private_full_time"]}]), "income_limit": None}

    starts = [(2010, "fy2010", r2010), (2014, "fy2014", r2014), (2020, "fy2020", r2020), (2025, "fy2025", r2025), (2026, "fy2026", r2026)]
    assert [k for _, k, _ in starts] == sorted(k for k in V if re.fullmatch(r"fy\d{4}", k)), "調べた表の年度の記述が増減した"
    years = {}
    for y in range(SCHOOL_SUPPORT_FIRST, LAST + 1):
        fy, key, row = max((s for s in starts if s[0] <= y), key=lambda s: s[0])
        lim = row["income_limit"]
        # 所得制限で受けられなかった額(公立): 就学支援金の額 − 年収の目安以上の世帯に支給された額。所得制限がない年度は0
        lost = row["public"]["support_yen"] - lim["above_limit_public_yen"] if lim else 0
        years[str(y)] = dict(row, basis=key, lost_public_yen=lost)
    doc = {
        "note": "data/raw/childcare_school_research.json の items.high_school_support_history から作る。years は年度ごとの制度(全日制、年額、円)",
        "first_fiscal_year": SCHOOL_SUPPORT_FIRST,
        "income_guide_household": "両親の一方が働き、高校生1人(16歳以上)と中学生1人の4人世帯の、給与収入の目安",
        "fields": "public.scheme は公立高校の授業料の扱い、public.tuition_yen は授業料、public.support_yen は就学支援金の額。private は私立の就学支援金の額(所得の区分ごと)。"
                  "income_limit.guide_yen は所得制限の年収の目安、above_limit_public_yen は目安以上の世帯に支給された額、entrants_from はこの年度以降の入学者に所得制限を当てる。"
                  "lost_public_yen は、公立に通う子について、年収の目安以上の世帯が受けられなかった額",
        "years": years, "source": item["source"], "status": item["status"],
    }
    # 計算ツールが読む形: 所得制限がある年度だけ。{年度: {limit: 年収の目安, lost: 受けられなかった額(公立), from: 所得制限を当てる入学の年度}}
    site = {"first": SCHOOL_SUPPORT_FIRST,
            "years": {y: {"limit": v["income_limit"]["guide_yen"], "lost": v["lost_public_yen"], "from": v["income_limit"]["entrants_from"]}
                      for y, v in years.items() if int(y) < LAST and v["income_limit"]}}
    unconfirmed = [
        f"公立高校の授業料({SCHOOL_SUPPORT_FIRST - 1}年度以前): 全国の標準額を国の資料で確認していない"
        f"(島根県の予算資料では、2007年度の新入生から年{tuition['until_fy2009']['annual_yen']:,}円)。計算に入れていない",
        "高校の就学支援金の、2014年度の非課税世帯の年収の目安: 資料により250万円未満と約270万円未満の2通りある。計算には使っていない",
    ]
    approximations = [
        "高校の就学支援金は、年度の区切りを使わず、暦年をその年度とみなす。子どもが15歳、16歳、17歳の年を高校の1年、2年、3年とし、15歳の年を入学の年度とする",
        f"高校の就学支援金の所得制限は、本人(保護者とみなす)のその年の名目の年収(自営業は名目の付加価値)を、年収の目安({guide})と比べる。目安以上を対象外とする。"
        "本来は、保護者の住民税の所得割額など(両親の合算)で判定する",
        "2014年度と2015年度は、2014年度以降に入学した子にだけ所得制限を当てる(それより前に入学した子は、授業料を徴収しない制度のまま)",
        "2025年度は、年収の目安以上の世帯にも高校生等臨時支援金(公立の就学支援金と同じ額)が支給されたので、所得制限で受けられなかった額は0",
    ]
    return doc, site, unconfirmed, approximations


def main():
    if "--fetch" in sys.argv or not all((RAW / f"dashboard_history_{n}.json").exists() for n in SERIES):
        fetch_series()
    R = json.loads((RAW / "history_research.json").read_text(encoding="utf-8"))
    P = json.loads((ROOT / "data/params/2026.json").read_text(encoding="utf-8"))

    def rows(key, sub=None):
        t = R[key][sub]["table"] if sub else R[key]["table"]
        return t + (SUPPLEMENT.get(key, []) if sub is None else [])

    def status(key, sub=None):
        return (R[key][sub].get("status") if sub else None) or R[key]["status"]

    # --- 賃金と物価の指数 ---
    cpi, cpi_src = series("cpi_total")
    wage_parts = {n: series(n) for n in ("wage_male_to2019", "wage_male", "wage_female_to2019", "wage_female")}
    male = dict(wage_parts["wage_male_to2019"][0]); male.update(wage_parts["wage_male"][0])
    female = dict(wage_parts["wage_female_to2019"][0]); female.update(wage_parts["wage_female"][0])
    wage = {y: round((male[y] + female[y]) / 2, 2) for y in sorted(male) if y in female}
    wage_latest, cpi_latest = max(wage), max(cpi)
    assert min(wage) <= FIRST and min(cpi) <= FIRST

    def wage_at(y):   # 最新年より後は、最新年の値で固定する
        return wage[min(y, wage_latest)]

    def cpi_at(y):
        return cpi[min(y, cpi_latest)]

    # --- 月ごとの表 ---
    pension = timeline("厚生年金の料率", rows("employees_pension_rate"), lambda r: r["rate"], status("employees_pension_rate"), pct)
    pension_cap = timeline("厚生年金の標準報酬月額の上限", rows("employees_pension_rate", "monthly_remuneration_cap"),
                           lambda r: r["cap"], status("employees_pension_rate", "monthly_remuneration_cap"), lambda v: f"{v:,}円")
    special = R["employees_pension_rate"]["bonus_special_premium"]["table"][0]
    sp_a, sp_b = ym(special["from"]), ym(special["to"], end=True)
    health = timeline("健康保険の料率", rows("health_insurance_rate"), lambda r: r["rate"], status("health_insurance_rate"), pct)
    health_cap = timeline("健康保険の標準報酬月額の上限", rows("health_insurance_rate", "monthly_remuneration_cap"),
                          lambda r: r["cap"], status("health_insurance_rate", "monthly_remuneration_cap"), lambda v: f"{v:,}円")
    care = timeline("介護保険の料率", rows("care_insurance_rate"), lambda r: r["rate"], status("care_insurance_rate"), pct)
    employment = timeline("雇用保険の料率", rows("employment_insurance_rate"), lambda r: (r["employee"], r["employer"]),
                          status("employment_insurance_rate"), lambda v: f"労働者{pct(v[0])}、事業主{pct(v[1])}")
    child = timeline("児童手当拠出金(子ども・子育て拠出金)の率", rows("child_allowance_contribution_rate"), lambda r: r["rate"],
                     status("child_allowance_contribution_rate"), pct)
    national_pension = timeline("国民年金の月額", rows("national_pension_premium"), lambda r: r["monthly_amount"],
                                status("national_pension_premium"), lambda v: f"{v:,}円")
    consumption = timeline("消費税の率", rows("consumption_tax"), lambda r: r, status("consumption_tax"), lambda v: pct(v["rate"]))

    # 健康保険の賞与の上限: 確認済みなのは2016年4月からの年度の累計573万円だけ
    bonus_rows = R["health_insurance_rate"]["bonus"]["table"]
    health_bonus_cap = next(r["cap_per_fiscal_year"] for r in bonus_rows if r.get("status") == "confirmed")
    fills.append({"item": "健康保険の賞与の上限", "period": "2003-04〜2016-03", "reason": "未確認の行(記憶による値)",
                  "used": f"2016-04〜 の行の値(年度の累計{health_bonus_cap:,}円)"})

    def after(m):  # 総報酬制の月か
        return m >= TOTAL_REMUNERATION

    years = {}
    for y in range(FIRST, LAST + 1):
        months = [y * 12 + k for k in range(12)]
        mean = lambda f: round(sum(f(m) for m in months) / 12, 10)
        # 所得税
        br = by_year(rows("income_tax_brackets"), y)["brackets"]
        for prev, cur in zip(br, br[1:]):  # 速算表の控除額が、区分と税率から出る値と一致することを確かめる
            assert abs(cur["deduction"] - (prev["deduction"] + (cur["rate"] - prev["rate"]) * prev["up_to"])) < 0.5, (y, cur)
        ed = by_year(rows("employment_income_deduction"), y)
        formula = ed["formula"]
        if isinstance(formula, str):  # 「1995〜2012年と同じ」
            formula = by_year(rows("employment_income_deduction"), 1995)["formula"]
        ed_table = [[f["up_to"], 0, f["fixed"]] if "fixed" in f else [f["up_to"], f["rate"], f["add"]] for f in formula]
        bd = by_year(rows("income_tax_basic_deduction"), y)
        basic = [[b["up_to"], b["amount"]] for b in bd["by_total_income"]] if "by_total_income" in bd else [[None, bd["amount"]]]
        credit = None
        for r in rows("income_tax_fixed_rate_reduction"):  # 確認済みの行だけを使う。定額の特別減税(1998年)は、本人の分だけ
            if r["status"] == "confirmed" and int(r["from"]) <= y <= int(r["to"] or 9999):
                if r.get("rate"):
                    credit = {"rate": r["rate"], "cap": r["cap"], "kind": r["kind"]}
                elif r.get("amount_self"):
                    credit = {"amount": r["amount_self"], "kind": r["kind"]}
        surtax = next((r["rate"] for r in rows("reconstruction_special_income_tax") if int(r["from"]) <= y <= int(r["to"])), 0)
        income_tax = {"brackets": [[b["up_to"], b["rate"], b["deduction"]] for b in br], "reconstruction_surtax_rate": surtax,
                      "employment_income_deduction": {"min": ed["minimum"], "table": ed_table, "cap": ed.get("cap")},
                      "basic_deduction": basic, "credit": credit}
        # 住民税(y年度分の表を、y年の所得に当てる)
        rt = R["resident_tax"]
        pc = by_year(rt["per_capita_levy"]["table"], y)
        municipal = pc["municipal"] if "municipal" in pc else pc["municipal_by_population"]["50000_to_499999"]
        rc = by_year(rt["tax_credit_reductions"]["table"], y, missing_ok=True)
        resident_credit = None
        if rc and rc.get("rate"):
            resident_credit = {"rate": rc["rate"], "cap": rc["cap"], "kind": rc["kind"]}
        elif rc and rc.get("amount_self"):
            resident_credit = {"amount": rc["amount_self"], "kind": rc["kind"]}
        resident_tax = {"brackets": quick_table(by_year(rt["income_levy_rate"]["table"], y)["combined"]),
                        "per_capita_yen": pc["prefectural"] + municipal,
                        "forest_environment_tax_yen": pc.get("forest_environment_tax_national", 0),
                        "basic_deduction": by_year(rt["basic_deduction"]["table"], y)["amount"], "credit": resident_credit}
        # 消費税。軽減税率がない月は、軽減税率の対象の支出にも標準の率がかかる
        def reduced(m, k):
            c = consumption[m]
            return c["reduced"][{"total": "rate"}.get(k, k)] if "reduced" in c else c[{"total": "rate"}.get(k, k)]
        consumption_tax = {
            "standard": {k: mean(lambda m: consumption[m][{"total": "rate"}.get(k, k)]) for k in ("total", "national", "local")},
            "reduced": {k: mean(lambda m: reduced(m, k)) for k in ("total", "national", "local")}}
        # 社会保険
        social = {
            "pension": {"rate": mean(lambda m: pension[m]),
                        "bonus_rate": mean(lambda m: pension[m] if after(m) else special["rate"] if sp_a <= m <= sp_b else 0),
                        "monthly_cap": round(mean(lambda m: pension_cap[m]), 2),
                        "bonus_cap_per_payment": (R["employees_pension_rate"]["bonus_cap"]["table"][0]["cap_per_payment"]
                                                  if any(after(m) for m in months) else None)},
            "health": {"rate": mean(lambda m: health[m]), "bonus_rate": mean(lambda m: health[m] if after(m) else 0),
                       "monthly_cap": round(mean(lambda m: health_cap[m]), 2),
                       "annual_bonus_cap": health_bonus_cap if any(after(m) for m in months) else None},
            "care": {"rate": mean(lambda m: care[m]), "bonus_rate": mean(lambda m: care[m] if after(m) else 0), "ages": [40, 64]},
            "child_support": {"rate": 0},
            "employment": {"employee_rate": mean(lambda m: employment[m][0]), "employer_rate": mean(lambda m: employment[m][1])},
            "child_contribution": {"employer_rate": mean(lambda m: child[m]), "bonus_rate": mean(lambda m: child[m] if after(m) else 0)},
        }
        years[str(y)] = {
            "wage_index": wage_at(y), "cpi": cpi_at(y),
            "nominal_factor": round(wage_at(y) / wage_at(LAST), 8), "real_factor": round(cpi_at(LAST) / cpi_at(y), 8),
            "income_tax": income_tax, "resident_tax": resident_tax, "consumption_tax": consumption_tax,
            "employee_social_insurance": social,
            "national_pension": {"monthly_yen": round(mean(lambda m: national_pension[m]), 4), "ages": [20, 59]},
        }

    # --- 2026年: 計算では data/params/2026.json を使う。調べた表の最新の行(12月)と一致することを確かめる ---
    dec, s = LAST * 12 + 11, P["employee_social_insurance"]
    y26 = years[str(LAST)]
    checks = [
        (pension[dec], s["pension"]["rate"]), (pension_cap[dec], s["pension"]["monthly_cap"]),
        (health[dec], s["health"]["rate"]), (health_cap[dec], s["health"]["monthly_cap"]),
        (health_bonus_cap, s["health"]["annual_bonus_cap"]), (care[dec], s["care"]["rate"]),
        (employment[dec], (s["employment"]["employee_rate"], s["employment"]["employer_rate"])),
        (child[dec], s["child_contribution"]["employer_rate"]),
        (R["health_insurance_rate"]["child_support_levy"]["table"][0]["rate"], s["child_support"]["rate"]),
        (national_pension[dec], P["national_pension"]["monthly_yen"]),
        (consumption[dec]["national"], P["consumption_tax"]["standard"]["national"]),
        (consumption[dec]["reduced"]["local"], P["consumption_tax"]["reduced"]["local"]),
        (y26["income_tax"]["brackets"], P["income_tax"]["brackets"]),
        (y26["income_tax"]["basic_deduction"], P["income_tax"]["basic_deduction"]),
        (y26["income_tax"]["employment_income_deduction"]["min"], P["income_tax"]["employment_income_deduction"]["min"]),
        (y26["income_tax"]["reconstruction_surtax_rate"], P["income_tax"]["reconstruction_surtax_rate"]),
        (y26["resident_tax"]["brackets"], [[None, P["resident_tax"]["income_rate"], 0.0]]),
        (y26["resident_tax"]["per_capita_yen"], P["resident_tax"]["per_capita_yen"]),
        (y26["resident_tax"]["basic_deduction"], P["resident_tax"]["basic_deduction"]),
    ]
    for got, want in checks:
        assert got == want, f"調べた表と data/params/2026.json が一致しない: {got} / {want}"
    years[str(LAST)] = {"wage_index": y26["wage_index"], "cpi": y26["cpi"], "nominal_factor": 1, "real_factor": 1,
                        "same_as": "data/params/2026.json"}

    # --- 児童手当(docs/method.md の 9.6) ---
    allowance_doc, allowance_site, allowance_unconfirmed, allowance_approximations = child_allowance(P)

    # --- 高校の就学支援金(docs/method.md の 9.7) ---
    school_doc, school_site, school_unconfirmed, school_approximations = high_school_support(P)

    # --- 未確認の箇所と近似(docs/method.md の15章と同じ内容) ---
    unconfirmed = [
        "所得税の速算表の控除額(2006年以前): 区分と税率から計算した値。公的な速算表とは照合していない",
        "所得税の1984年分: 初年度の特例の税率表があったかどうかを確認していない",
        "所得税の基礎控除(1984〜1994年): 税制調査会の資料の読み取りで、画面での照合をしていない",
        "住民税の道府県民税の最高税率(1997、1998年度): 3%と4%のどちらかが未確定。合計の最高税率15%は財務省の資料と一致する",
        "住民税の基礎控除(2021年度から): 合計所得金額2,400万円超の逓減の額を確認していない。逓減を入れていない",
        "厚生年金の特別保険料(賞与の1%): 1995年4月の開始は確認済み。終了の月(2003年3月)を直接書いた出典は確認していない",
        "健康保険の料率(2003年3月まで): 資料の月が納付月の表記とみられ、改定の月が1か月ずれている可能性がある",
        "健康保険の標準報酬月額の上限(47万円、71万円、98万円): 改定の月を確認していない。表の年の1月から当てた",
        "健康保険の特別保険料(2003年3月までの賞与): 率を確認できていない。計算に入れていない",
        "健康保険の賞与の上限(2003年4月〜2016年3月): 未確認。2016年4月からの値で埋めた",
        "介護保険の料率(2001〜2006年度)の適用の月: 確認していない。各年度の率を、4月分から翌年3月分まで(2006年度は2007年2月分まで)に当てた。"
        "確認済みの月は、2000年4月、2001年1月、2007年3月の開始",
        "雇用保険の料率の改定の月(1986年度、1988年度): 推移の表の年度の始まり(4月)での変更と読んだ。施行の月は確認していない",
        "児童手当拠出金の率(2012〜2014年度、2016年度): 前後の資料から決めた値で、その年度の値を直接は確認していない",
        "雇用保険の料率(2019年度): 合計だけを確認し、内訳は前後の年度と同じとした",
    ]
    it98 = by_year(rows("income_tax_fixed_rate_reduction"), 1998)                    # 1998年の定額の特別減税(所得税)
    rt98 = by_year(R["resident_tax"]["tax_credit_reductions"]["table"], 1998)        # 同(住民税)
    approximations = [
        "年の途中で変わる率と上限は、月数で按分した1年の値を使う",
        "住民税は、y年度分の税率表、均等割、基礎控除、減税を、y年の所得に当てる(本来は前年の所得にかかる)",
        "住民税の均等割(2003年度まで)は、人口5万人以上50万人未満の市の額を使う",
        f"所得税と住民税の特別減税(1998年の定額)は、本人の分だけを引く(所得税{it98['amount_self']:,}円、住民税{rt98['amount_self']:,}円)。"
        f"配偶者と扶養親族の分(1人につき所得税{it98['amount_per_dependent']:,}円、住民税{rt98['amount_per_dependent']:,}円)は入れていない",
        "消費税は、年の途中で率が変わった年に、月数で按分した率を1年分の消費にかける。支出の割合と消費の割合は現在の値",
        "賞与は年収の 2.6 ÷ 14.6 で、年2回に等分して払われるとする(現在の値を全期間に使う)",
        "2003年は、賞与にかかる料率を月数で按分する(1〜3月は特別保険料、4〜12月は月給と同じ料率)。賞与の上限は1年分に当てる",
        "介護保険料と児童手当拠出金は、2003年3月までは賞与にかけない",
        "厚生年金と健康保険に入る年齢の上限(70歳未満、75歳未満)は現在の規則を使う",
        "厚生年金の料率は一般の被保険者(第1種、男子)の率。1993年までの女子の率と、厚生年金基金の加入者の率は使っていない",
        "健康保険の料率は政府管掌健康保険(2008年10月から協会けんぽ)の率。2009年9月からは都道府県別の率の全国平均",
        "国民健康保険、個人事業税、労災保険は、名目の所得に現在の料率、上限、控除を当てる",
        "2026年は、年の途中の改定を按分せず、data/params/2026.json の値を1年分に使う",
        f"賃金の指数は{wage_latest}年まで、消費者物価指数は{cpi_latest}年まで。それより後の年は最新年の値で固定する",
        f"{FIRST - 1}年以前の年は、{FIRST}年の制度、賃金の指数、消費者物価指数で計算する",
        "賃金の指数は男と女の額の単純平均。2020年に統計の推計方法が変わっているが、そのままつないだ",
    ]
    names = {"consumption_tax": "消費税", "income_tax_brackets": "所得税の税率表", "income_tax_fixed_rate_reduction": "所得税の定率減税",
             "reconstruction_special_income_tax": "復興特別所得税", "income_tax_basic_deduction": "所得税の基礎控除",
             "employment_income_deduction": "給与所得控除", "resident_tax": "住民税", "employees_pension_rate": "厚生年金",
             "health_insurance_rate": "健康保険", "care_insurance_rate": "介護保険", "employment_insurance_rate": "雇用保険",
             "child_allowance_contribution_rate": "児童手当拠出金(子ども・子育て拠出金)", "national_pension_premium": "国民年金"}
    out = {
        "note": "scripts/build_history.py が data/raw/history_research.json、data/raw/children_research.json、data/raw/childcare_school_research.json と統計ダッシュボードの系列から作る。手で編集しない。",
        "period": [FIRST, LAST],
        "index": {
            "wage": {"name": "賃金構造基本統計調査 きまって支給する現金給与額(一般労働者、6月分、千円)。男と女の額の単純平均",
                     "series": {n: {"code": SERIES[n][0], "name": wage_parts[n][1]["indicator_name"], "url": wage_parts[n][1]["url"],
                                    "fetched": wage_parts[n][1]["fetched"]} for n in wage_parts},
                     "first": min(wage), "latest": wage_latest, "values": {str(y): v for y, v in wage.items()}},
            "cpi": {"name": cpi_src["indicator_name"], "code": cpi_src["indicator_code"], "url": cpi_src["url"], "fetched": cpi_src["fetched"],
                    "first": min(cpi), "latest": cpi_latest, "values": {str(y): v for y, v in sorted(cpi.items())}},
            "formula": "名目の年収 = 今の水準の年収 × nominal_factor。現在の物価に直した額 = 名目の額 × real_factor",
        },
        "years": years,
        "child_allowance": allowance_doc,
        "high_school_support": school_doc,
        "fills": fills,
        "unconfirmed": unconfirmed + allowance_unconfirmed + school_unconfirmed,
        "approximations": approximations + allowance_approximations + school_approximations,
        "sources": {names[k]: {"status": v["status"], "basis": v["basis"], "source": v["source"]} for k, v in R.items() if k != "_meta"},
        "research": {"file": "data/raw/history_research.json", "researched_on": R["_meta"]["researched_on"],
                     "children_file": "data/raw/children_research.json", "school_file": "data/raw/childcare_school_research.json"},
    }
    path = ROOT / "data" / "history.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    # --- サイトが読む形: 1984〜2025年の制度と係数。2026年は NC_DATA.params を使う ---
    def strip(obj):  # 表示用の kind を落とす
        if isinstance(obj, dict):
            return {k: strip(v) for k, v in obj.items() if k != "kind"}
        return obj
    site = {"first": FIRST, "last": LAST - 1, "wage_latest": wage_latest, "cpi_latest": cpi_latest,
            "years": {y: {"nf": v["nominal_factor"], "rf": v["real_factor"],
                          "p": strip({k: v[k] for k in ("income_tax", "resident_tax", "consumption_tax",
                                                        "employee_social_insurance", "national_pension")})}
                      for y, v in years.items() if int(y) < LAST},
            "child_allowance": allowance_site, "high_school_support": school_site}
    text = ("// scripts/build_history.py が作る。手で編集しない。\n"
            "(function (root) {\n  root.NC_HISTORY = " + json.dumps(site, ensure_ascii=False, separators=(",", ":")) + ";\n"
            "})(typeof window !== 'undefined' ? window : globalThis);\n")
    (ROOT / "site" / "history.js").write_text(text, encoding="utf-8")
    print(f"data/history.json: {FIRST}〜{LAST}年、埋めた箇所{len(fills)}件。site/history.js: {len(text) / 1024:.0f} KB")
    print(f"賃金の指数 {min(wage)}〜{wage_latest}年、消費者物価指数 {min(cpi)}〜{cpi_latest}年")


if __name__ == "__main__":
    main()
