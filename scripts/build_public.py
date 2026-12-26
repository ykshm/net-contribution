"""data/raw/ の値から、計算ツールが読む data/public.json を作る。

使い方: python3 scripts/build_public.py

作る値(docs/method.md の 3.4、3.5、5.2、6.2 に対応):
  - 国(中央政府)が直接支払った額と、その人口1人当たりの額
  - 自治体(地方政府)が直接支払った額。そこから公立学校の経費と生活保護費を
    引いた「個人に切り分けられない分」の、都道府県別の人口1人当たりの額
  - 公立の小学校、中学校、高校の在学者1人当たりの経費
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

SNA_YEAR = 2025      # 国民経済計算の年度(直接支払った額の水準)
LOCAL_YEAR = 2022    # 都道府県別の歳出、学校の経費、生活保護費の年度(統計ダッシュボードの最新)

PREFS = ["北海道", "青森県", "岩手県", "宮城県", "秋田県", "山形県", "福島県", "茨城県", "栃木県", "群馬県",
         "埼玉県", "千葉県", "東京都", "神奈川県", "新潟県", "富山県", "石川県", "福井県", "山梨県", "長野県",
         "岐阜県", "静岡県", "愛知県", "三重県", "滋賀県", "京都府", "大阪府", "兵庫県", "奈良県", "和歌山県",
         "鳥取県", "島根県", "岡山県", "広島県", "山口県", "徳島県", "香川県", "愛媛県", "高知県", "福岡県",
         "佐賀県", "長崎県", "熊本県", "大分県", "宮崎県", "鹿児島県", "沖縄県"]
PREF_CODES = [f"{i:02d}000" for i in range(1, 48)]
NATIONAL = "00000"


def load(name):
    return json.loads((RAW / name).read_text(encoding="utf-8"))


def series(name, time):
    """統計ダッシュボードの系列から、指定した時点の {地域コード: 値} を返す。"""
    d = load(f"dashboard_{name}.json")
    out = {v["region"]: v["value"] for v in d["values"] if v["time"] == time}
    if not out:
        raise RuntimeError(f"{name}: {time} の値がない")
    return out, d["source"]


def unit_factor(source, expected):
    """単位が想定どおりか確かめ、円への換算係数を返す。"""
    if source["unit"] != [expected]:
        raise RuntimeError(f"{source['indicator_name']}: 単位が {source['unit']}(想定は {expected})")
    return {"円": 1, "千円": 1_000, "人": 1}[expected]


def main():
    sources = []

    # --- 国民経済計算: 部門別の直接支払った額 ---------------------------------
    sna = load("sna_gfs.json")
    items = {i["code"]: i for i in sna["items"] if i["code"]}
    yi = sna["years"].index(SNA_YEAR)

    def gfs(code, sector):
        return items[code]["values"][sector][yi]

    def direct(sector):
        # 支出(2) + 非金融資産の純取得(31) − その他の一般政府に対する交付金(263)
        return gfs("2", sector) + gfs("31", sector) - gfs("263", sector)

    billion = 1_000_000_000  # 表の単位は10億円
    d_central, d_local, d_ssf = (direct(s) for s in ("中央政府", "地方政府", "社会保障基金"))
    total_gg = gfs("2", "一般政府") + gfs("31", "一般政府")
    if abs(d_central + d_local + d_ssf - total_gg) > 0.5:
        raise RuntimeError("3部門の直接支払った額の合計が、一般政府の合計と一致しない")
    sources.append(sna["source"])

    # --- 人口 -------------------------------------------------------------------
    pop_now, src = series("population", f"{SNA_YEAR}CY00")
    unit_factor(src, "人")
    pop_local_year, _ = series("population", f"{LOCAL_YEAR}CY00")
    sources.append(src)

    # --- 公立学校の経費 ---------------------------------------------------------
    school = {}
    school_total = 0.0
    for key, cost_name, pupils_name in [
        ("elementary", "school_cost_elementary", "pupils_elementary_public"),
        ("junior_high", "school_cost_junior_high", "pupils_junior_high_public"),
        ("high", "school_cost_high_fulltime", "pupils_high_public"),
    ]:
        cost, s1 = series(cost_name, f"{LOCAL_YEAR}FY00")
        pupils, s2 = series(pupils_name, f"{LOCAL_YEAR}CY00")
        f = unit_factor(s1, "円")
        unit_factor(s2, "人")
        school[key] = {
            "per_pupil_yen": round(cost[NATIONAL] * f),
            "public_pupils": round(pupils[NATIONAL]),
            "total_yen": round(cost[NATIONAL] * f * pupils[NATIONAL]),
        }
        school_total += cost[NATIONAL] * f * pupils[NATIONAL]
        sources += [s1, s2]

    # --- 生活保護費 -------------------------------------------------------------
    w1, s1 = series("welfare_cost_prefectures", f"{LOCAL_YEAR}FY00")
    w2, s2 = series("welfare_cost_municipalities", f"{LOCAL_YEAR}FY00")
    welfare_total = w1[NATIONAL] * unit_factor(s1, "千円") + w2[NATIONAL] * unit_factor(s2, "千円")
    sources += [s1, s2]

    # --- 都道府県別の指数 -------------------------------------------------------
    exp, src = series("pref_expenditure_per_capita", f"{LOCAL_YEAR}FY00")
    unit_factor(src, "千円")
    sources.append(src)
    # 全国平均は、都道府県の値を人口で加重平均して求める
    weighted = sum(exp[c] * pop_local_year[c] for c in PREF_CODES) / sum(pop_local_year[c] for c in PREF_CODES)

    local_pool = d_local * billion - school_total - welfare_total
    local_pool_pc = local_pool / pop_now[NATIONAL]
    by_pref = {}
    for code, name in zip(PREF_CODES, PREFS):
        index = exp[code] / weighted
        by_pref[code] = {
            "name": name,
            "index": round(index, 4),
            "common_cost_per_capita_yen": round(local_pool_pc * index),
        }

    # --- 大学 -------------------------------------------------------------------
    # 国の予算額を学生数で割る。国立大学は運営費交付金、私立大学は経常費補助。
    params = json.loads((ROOT / "data" / "params" / "2026.json").read_text(encoding="utf-8"))["education"]
    UNIV_YEAR = 2024
    nat, s1 = series("university_students_national", f"{UNIV_YEAR}CY00")
    prv, s2 = series("university_students_private", f"{UNIV_YEAR}CY00")
    jc, s3 = series("junior_college_students", f"{UNIV_YEAR}CY00")
    for s_ in (s1, s2, s3):
        unit_factor(s_, "人")
    sources += [s1, s2, s3]
    national_students = nat[NATIONAL]
    private_students = prv[NATIONAL] + jc[NATIONAL]  # 経常費補助は短期大学も対象。短期大学はほぼ私立
    university = {
        "students_year": UNIV_YEAR,
        "national": {
            "grant_yen": params["national_university_grant_yen"],
            "students": round(national_students),
            "per_student_yen": round(params["national_university_grant_yen"] / national_students),
        },
        "private": {
            "subsidy_yen": params["private_university_subsidy_yen"],
            "students": round(private_students),
            "per_student_yen": round(params["private_university_subsidy_yen"] / private_students),
        },
    }
    central_attributed = params["national_university_grant_yen"] + params["private_university_subsidy_yen"]
    central_pool = d_central * billion - central_attributed

    # --- 消費の割合 -------------------------------------------------------------
    cp = load("dashboard_consumption_propensity_workers.json")
    cp_latest = max(cp["values"], key=lambda v: v["time"])
    sources.append(cp["source"])

    out = {
        "note": "scripts/build_public.py が data/raw/ と data/params/ から作る。手で編集しない。",
        "years": {
            "sna_fiscal_year": SNA_YEAR,
            "local_detail_fiscal_year": LOCAL_YEAR,
            "population_year": SNA_YEAR,
        },
        "population": {"national": round(pop_now[NATIONAL])},
        "direct_spending": {
            "definition": "支出(2) + 非金融資産の純取得(31) − その他の一般政府に対する交付金(263)。GFS の分類コード。",
            "central_yen": round(d_central * billion),
            "local_yen": round(d_local * billion),
            "social_security_funds_yen": round(d_ssf * billion),
            "general_government_yen": round(total_gg * billion),
        },
        "central": {
            "direct_spending_yen": round(d_central * billion),
            "university_total_yen": round(central_attributed),
            "common_cost_total_yen": round(central_pool),
            "common_cost_per_capita_yen": round(central_pool / pop_now[NATIONAL]),
        },
        "local": {
            "direct_spending_yen": round(d_local * billion),
            "school_total_yen": round(school_total),
            "welfare_total_yen": round(welfare_total),
            "common_cost_total_yen": round(local_pool),
            "common_cost_per_capita_national_yen": round(local_pool_pc),
            "pref_index_definition": "人口1人当たり歳出決算総額(県・市町村財政合計)を、人口で加重した全国平均で割った値。",
            "by_pref": by_pref,
        },
        "school": school,
        "university": university,
        "consumption_propensity": {
            "year": int(cp_latest["time"][:4]),
            "value": round(cp_latest["value"] / 100, 4),
            "basis": "二人以上の世帯のうち勤労者世帯の平均消費性向(消費支出 ÷ 可処分所得)",
        },
        "social_security_funds": {
            "direct_spending_per_capita_yen": round(d_ssf * billion / pop_now[NATIONAL]),
            "use": "検算用。社会保険の受け取りは年齢別の給付から計算する。",
        },
        "sources": sources,
    }
    path = ROOT / "data" / "public.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    man = 10_000
    print(f"人口({SNA_YEAR}年): {pop_now[NATIONAL]:,.0f}人")
    print(f"直接支払った額({SNA_YEAR}年度): 国 {d_central/1000:.1f}兆円、自治体 {d_local/1000:.1f}兆円、社会保険 {d_ssf/1000:.1f}兆円")
    print(f"国 個人に切り分けられない分 1人当たり: {out['central']['common_cost_per_capita_yen']/man:.1f}万円")
    print(f"大学 学生1人当たり: 国立 {university['national']['per_student_yen']/man:.1f}万円({university['national']['students']:,}人)、"
          f"私立 {university['private']['per_student_yen']/man:.1f}万円({university['private']['students']:,}人)")
    print(f"平均消費性向({out['consumption_propensity']['year']}年): {out['consumption_propensity']['value']}")
    for k, v in school.items():
        print(f"学校 {k}: 1人当たり {v['per_pupil_yen']/man:.1f}万円 × {v['public_pupils']:,}人 = {v['total_yen']/1e12:.2f}兆円")
    print(f"生活保護費({LOCAL_YEAR}年度): {welfare_total/1e12:.2f}兆円")
    print(f"自治体 個人に切り分けられない分: {local_pool/1e12:.1f}兆円、全国平均 1人当たり {local_pool_pc/man:.1f}万円")
    ranked = sorted(by_pref.values(), key=lambda x: x["index"])
    print("都道府県別(低い順に3つ):", [(p["name"], p["index"], round(p["common_cost_per_capita_yen"]/man, 1)) for p in ranked[:3]])
    print("都道府県別(高い順に3つ):", [(p["name"], p["index"], round(p["common_cost_per_capita_yen"]/man, 1)) for p in ranked[-3:][::-1]])
    print(f"社会保険 1人当たり(検算用): {out['social_security_funds']['direct_spending_per_capita_yen']/man:.1f}万円")


if __name__ == "__main__":
    main()
