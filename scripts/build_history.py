"""過去の年の税と社会保険料の制度の表を、年ごとの値にまとめる。

使い方:
  python3 scripts/build_history.py           # data/raw/ のファイルから data/history.json と site/history.js を作る
  python3 scripts/build_history.py --fetch   # 賃金と物価の系列を統計ダッシュボード API から取り直してから作る

読むファイル:
  data/raw/history_research.json    過去の制度の表(公的な出典で調べたもの。項目ごとに table、source、status、note)
  data/raw/dashboard_history_*.json 賃金と消費者物価指数の系列(このスクリプトが取得して保存する)
  data/params/2026.json             2026年の制度。調べた表の最新の行と一致することを確かめる

作るファイル:
  data/history.json   年ごとの制度の値、賃金と物価の指数、出典、埋めた箇所、未確認の箇所
  site/history.js     計算ツールが読む形(1984〜2025年。2026年は data/params/2026.json を使う)

年の途中で変わる率と上限は、月数で按分して1年の値にする。
表に値がない期間と未確認の行は、期間が最も近い確認済みの行の値で埋め、fills に記録する。
"""
import datetime
import json
import pathlib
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
    "child_allowance_contribution_rate": [
        {"from": "2007-03", "to": "2007-03", "rate": 0.0009, "status": "confirmed",
         "note": "表の note による。2007年4月の改定の直前の値として確認された率"}],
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
        for r in rows("income_tax_fixed_rate_reduction"):  # 確認済みの行だけを使う。未確認の特別減税は入れない
            if r["status"] == "confirmed" and r.get("rate") and int(r["from"]) <= y <= int(r["to"] or 9999):
                credit = {"rate": r["rate"], "cap": r["cap"], "kind": r["kind"]}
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

    # --- 未確認の箇所と近似(docs/method.md の 13.9 と同じ内容) ---
    unconfirmed = [
        "所得税の特別減税(1994〜1996年、1998年): 率と上限を公的な出典で確認できていない。計算に入れていない",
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
        "介護保険の料率(2000年4月〜2008年2月): 未確認。2008年3月からの値で埋めた",
        "雇用保険の料率(2001年3月まで、2005〜2008年度、2024年度): 未確認。最も近い確認済みの行の値で埋めた",
        "児童手当拠出金の率(2007年3月まで): 2007年3月分の0.09%だけを確認した。それより前の期間にも同じ率を当てた",
        "児童手当拠出金の率(2012〜2014年度、2016年度): 前後の資料から決めた値で、その年度の値を直接は確認していない",
        "雇用保険の料率(2019年度): 合計だけを確認し、内訳は前後の年度と同じとした",
    ]
    approximations = [
        "年の途中で変わる率と上限は、月数で按分した1年の値を使う",
        "住民税は、y年度分の税率表、均等割、基礎控除、減税を、y年の所得に当てる(本来は前年の所得にかかる)",
        "住民税の均等割(2003年度まで)は、人口5万人以上50万人未満の市の額を使う",
        "住民税の特別減税(1998年度の定額)は、本人の分だけを引く",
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
        "note": "scripts/build_history.py が data/raw/history_research.json と統計ダッシュボードの系列から作る。手で編集しない。",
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
        "fills": fills,
        "unconfirmed": unconfirmed,
        "approximations": approximations,
        "sources": {names[k]: {"status": v["status"], "basis": v["basis"], "source": v["source"]} for k, v in R.items() if k != "_meta"},
        "research": {"file": "data/raw/history_research.json", "researched_on": R["_meta"]["researched_on"]},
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
                      for y, v in years.items() if int(y) < LAST}}
    text = ("// scripts/build_history.py が作る。手で編集しない。\n"
            "(function (root) {\n  root.NC_HISTORY = " + json.dumps(site, ensure_ascii=False, separators=(",", ":")) + ";\n"
            "})(typeof window !== 'undefined' ? window : globalThis);\n")
    (ROOT / "site" / "history.js").write_text(text, encoding="utf-8")
    print(f"data/history.json: {FIRST}〜{LAST}年、埋めた箇所{len(fills)}件。site/history.js: {len(text) / 1024:.0f} KB")
    print(f"賃金の指数 {min(wage)}〜{wage_latest}年、消費者物価指数 {min(cpi)}〜{cpi_latest}年")


if __name__ == "__main__":
    main()
