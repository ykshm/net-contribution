"""data/raw/estat/ の値から、計算ツールが読むファイルを作る。

使い方: python3 scripts/build_estat.py

作るファイル(docs/method.md の 4.1、3.3、7.2 に対応):
  data/labor_share.json   業種・規模別の労働分配率
  data/wage_profile.json  学歴・年齢階級別の平均年収
  data/medical.json       年齢階級別の1人当たり医療費と、保険が給付した割合
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "estat"
NOTE = "scripts/build_estat.py が data/raw/estat/ から作る。手で編集しない。"


def load(name):
    d = json.loads((RAW / f"{name}.json").read_text(encoding="utf-8"))
    ix = {c: i for i, c in enumerate(d["columns"])}
    names = {k: {i["code"]: i["name"] for i in v["items"]} for k, v in d["classes"].items()}
    return d, ix, names


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None  # 「-」「…」などの記号


def write(name, obj):
    path = ROOT / "data" / name
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


# --- 労働分配率 -----------------------------------------------------------------
LABOR_ITEMS = ["065", "057", "066", "235", "067"]  # 役員給与、役員賞与、従業員給与、従業員賞与、福利厚生費
VALUE_ADDED, RENT = "073", "069"                    # 付加価値、動産・不動産賃借料
SHARE_YEARS = ["20210", "20220", "20230", "20240", "20250"]  # 2021〜2025年度
SIZES = ["26", "25", "24", "21", "18", "16"]
OBSOLETE = {"163", "111", "162", "102"}  # 平成20年度までの業種区分


def build_labor_share():
    d, ix, names = load("corporate_value_added")
    cell = {(r[ix["cat01"]], r[ix["cat02"]], r[ix["cat03"]], r[ix["time"]]): num(r[ix["value"]]) for r in d["rows"]}
    industries = [i["code"] for i in d["classes"]["cat02"]["items"] if i["code"] not in OBSOLETE]
    out = {}
    for ind in industries:
        row = {}
        for size in SIZES:
            labor = va = rent = 0.0
            complete = True
            for t in SHARE_YEARS:
                parts = [cell.get((c, ind, size, t)) for c in LABOR_ITEMS]
                v, r = cell.get((VALUE_ADDED, ind, size, t)), cell.get((RENT, ind, size, t))
                if v is None or r is None or any(p is None for p in parts):
                    complete = False
                    break
                labor += sum(parts)
                va += v
                rent += r
            if not complete or labor <= 0 or va - rent <= 0:
                row[size] = None  # 値が欠けている、または付加価値が0以下
                continue
            row[size] = {
                "share": round(labor / (va - rent), 4),            # この計算で使う値(賃借料を除く)
                "share_mof_definition": round(labor / va, 4),      # 財務省の定義(賃借料を含む)
                "labor_cost_million_yen": round(labor),
                "value_added_million_yen": round(va),
                "rent_million_yen": round(rent),
            }
        out[ind] = {"name": names["cat02"][ind], "by_size": row}
    # 金融業、保険業は法人企業統計のこの統計表の対象外なので、国民経済計算から求める
    sna = json.loads((ROOT / "data" / "raw" / "sna_industry.json").read_text(encoding="utf-8"))
    col = {n: i for i, n in enumerate(sna["columns"])}
    sna_years = [t[:4] for t in SHARE_YEARS]  # 暦年
    def sna_share(name):
        comp = sum(sna["years"][y][name][col["compensation_of_employees"]] for y in sna_years)
        income = sum(sna["years"][y][name][col["factor_income"]] for y in sna_years)
        return comp / income
    finance = {
        "name": "金融業、保険業",
        "share": round(sna_share("金融・保険業"), 4),
        "definition": "雇用者報酬 ÷ 国内要素所得(雇用者報酬 + 営業余剰・混合所得)。2021〜2025暦年の合算。規模別の値はない。",
        "source": sna["source"],
    }
    crosscheck = {
        "sna_market_producers": round(sna_share("市場生産者"), 4),
        "corporate_statistics_all": out["104"]["by_size"]["26"]["share"],
        "note": "国民経済計算の市場生産者全体の値と、法人企業統計の全産業・全規模の値の比較。定義は違うが近い値になる。",
    }
    obj = {
        "note": NOTE,
        "finance_insurance": finance,
        "crosscheck": crosscheck,
        "definition": "労働分配率 = 人件費 ÷ (付加価値 − 動産・不動産賃借料)。"
                      "人件費は役員給与、役員賞与、従業員給与、従業員賞与、福利厚生費の合計。"
                      "2021〜2025年度の5年分を合算して比を取る。",
        "years": [int(t[:4]) for t in SHARE_YEARS],
        "sizes": {s: names["cat03"][s] for s in SIZES},
        "size_basis": "資本金",
        "industries": out,
        "source": {**d["source"], "table": d["table"]},
    }
    write("labor_share.json", obj)
    return obj


# --- 年齢別の平均年収 -----------------------------------------------------------
WAGE_YEAR = "2023000000"


def build_wage_profile():
    d, ix, names = load("wage_by_age")
    cell = {(r[ix["tab"]], r[ix["cat01"]], r[ix["cat03"]], r[ix["cat04"]], r[ix["cat05"]], r[ix["time"]]): num(r[ix["value"]])
            for r in d["rows"]}
    units = {r[ix["tab"]]: r[ix["unit"]] for r in d["rows"]}
    if units["40"] != "千円" or units["44"] != "千円":
        raise RuntimeError(f"賃金の単位が想定と違う: {units}")
    ages = [c for c in names["cat04"] if c != "01"]
    out = {}
    for edu, edu_name in names["cat05"].items():
        if edu_name == "不明":
            continue
        row = {}
        for a in ages:
            monthly = cell.get(("40", "01", "01", a, edu, WAGE_YEAR))  # きまって支給する現金給与額(6月分)
            bonus = cell.get(("44", "01", "01", a, edu, WAGE_YEAR))    # 年間賞与その他特別給与額
            if monthly is None or bonus is None:
                row[names["cat04"][a]] = None
                continue
            row[names["cat04"][a]] = round((monthly * 12 + bonus) * 1000)
        out[edu_name] = row
    obj = {
        "note": NOTE,
        "definition": "年収 = きまって支給する現金給与額 × 12 + 年間賞与その他特別給与額。"
                      "一般労働者、民営事業所、産業計、企業規模計(10人以上)、男女計。単位は円。",
        "year": int(WAGE_YEAR[:4]),
        "annual_income_yen": out,
        "source": {**d["source"], "table": d["table"]},
    }
    write("wage_profile.json", obj)
    return obj


# --- 医療費 ---------------------------------------------------------------------
MED_YEAR = "2023100000"
AGE_75_PLUS = {"260", "270", "282", "284"}        # 75〜79、80〜84、85〜89、90歳以上
AGE_SKIP = {"100", "280"}                          # 総数、85歳以上(85〜89と90歳以上の合計)


def build_medical():
    d, ix, names = load("medical_by_age")
    per_capita, total = {}, {}
    for r in d["rows"]:
        if r[ix["time"]] != MED_YEAR or r[ix["cat03"]] in AGE_SKIP:
            continue
        v = num(r[ix["value"]])
        if r[ix["tab"]] == "180":
            if r[ix["unit"]] != "千円":
                raise RuntimeError("1人当たり医療費の単位が千円でない")
            per_capita[r[ix["cat03"]]] = v * 1000
        elif r[ix["tab"]] == "100":
            if r[ix["unit"]] != "億円":
                raise RuntimeError("医療費の単位が億円でない")
            total[r[ix["cat03"]]] = v
    all_ages = next(num(r[ix["value"]]) for r in d["rows"]
                    if r[ix["time"]] == MED_YEAR and r[ix["tab"]] == "100" and r[ix["cat03"]] == "100")
    if abs(sum(total.values()) - all_ages) > 5:
        raise RuntimeError(f"年齢階級別の合計 {sum(total.values())} が総数 {all_ages} と一致しない")

    s, sx, sn = load("medical_by_scheme")
    scheme = {r[sx["cat01"]]: num(r[sx["value"]]) for r in s["rows"] if r[sx["time"]] == MED_YEAR}
    insurance, late_elderly, public_aid, patient = scheme["230"], scheme["470"], scheme["110"], scheme["480"]
    if abs(scheme["100"] - all_ages) > 1:
        raise RuntimeError("制度区分別の総数が年齢階級別の総数と一致しない")
    total_75 = sum(v for k, v in total.items() if k in AGE_75_PLUS)
    total_under = sum(v for k, v in total.items() if k not in AGE_75_PLUS)
    share_under, share_75 = insurance / total_under, late_elderly / total_75

    by_age = {}
    for code, pc in per_capita.items():
        share = share_75 if code in AGE_75_PLUS else share_under
        by_age[names["cat03"][code]] = {
            "per_capita_yen": round(pc),
            "insurance_share": round(share, 4),
            "benefit_per_capita_yen": round(pc * share),
        }
    obj = {
        "note": NOTE,
        "definition": "保険が給付した額 = 1人当たり国民医療費 × 保険が給付した割合。"
                      "割合は、75歳未満が「医療保険等給付分 ÷ 75歳未満の国民医療費」、"
                      "75歳以上が「後期高齢者医療給付分 ÷ 75歳以上の国民医療費」。"
                      "公費負担医療給付分(生活保護の医療扶助など)と患者負担は含めない。",
        "fiscal_year": int(MED_YEAR[:4]),
        "totals_oku_yen": {
            "all": all_ages, "under_75": total_under, "age_75_plus": total_75,
            "insurance_benefit": insurance, "late_elderly_benefit": late_elderly,
            "public_aid": public_aid, "patient": patient,
        },
        "by_age": by_age,
        "source": [{**d["source"], "table": d["table"]}, {**s["source"], "table": s["table"]}],
    }
    write("medical.json", obj)
    return obj


def main():
    ls = build_labor_share()
    ind = ls["industries"]
    filled = sum(1 for i in ind.values() for v in i["by_size"].values() if v)
    print(f"労働分配率: {len(ind)}業種 × {len(SIZES)}規模のうち {filled}区分に値がある")
    for code in ["104", "108", "123", "128", "142", "139", "152"]:
        row = ind[code]["by_size"]
        print("  ", ind[code]["name"][:14], {ls["sizes"][s][:9]: (row[s]["share"] if row[s] else None) for s in SIZES})
    print("  金融業、保険業(国民経済計算):", ls["finance_insurance"]["share"], " 検算:", ls["crosscheck"])
    over = [(i["name"], ls["sizes"][s], v["share"]) for i in ind.values() for s, v in i["by_size"].items() if v and v["share"] >= 1]
    print(f"  分配率が100%以上の区分: {len(over)}", over[:6])

    wp = build_wage_profile()
    for edu in ["学歴計", "高校", "大学", "大学院"]:
        row = wp["annual_income_yen"][edu]
        print("年収(万円)", edu, {a: (round(v / 1e4) if v else None) for a, v in row.items()})

    md = build_medical()
    t = md["totals_oku_yen"]
    print(f"医療費 {md['fiscal_year']}年度: 75歳未満 {t['under_75']/1e4:.1f}兆円、75歳以上 {t['age_75_plus']/1e4:.1f}兆円")
    print("  保険が給付した割合:", {a: v["insurance_share"] for a, v in md["by_age"].items() if a in ("40～44歳", "80～84歳")})
    print("  給付(万円):", {a: round(v["benefit_per_capita_yen"] / 1e4, 1) for a, v in md["by_age"].items()})


if __name__ == "__main__":
    main()
