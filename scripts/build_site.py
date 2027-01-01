"""計算ツールが読む site/data.js を、data/ のファイルから作る。

使い方: python3 scripts/build_site.py

ブラウザから統計の API は呼ばない。必要な値だけをこのファイルにまとめる。
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "data"
# 年収を月給と賞与に分けるときの、賞与の月数(社会保険料の上限の計算に使う)。scripts/build_company.py も、この値を読む。
BONUS_MONTHS = 2.6


def load(name):
    return json.loads((D / name).read_text(encoding="utf-8"))


def main():
    public, labor, wage, medical, params, alloc, place, care = (load(n) for n in
        ("public.json", "labor_share.json", "wage_profile.json", "medical.json", "params/2026.json", "allocation.json", "place.json", "care.json"))
    fund = alloc["funding"]
    if fund["population"] != public["population"]["national"] or fund["fiscal_year"] != public["years"]["sna_fiscal_year"]:
        raise RuntimeError("財源の内訳の年度か人口が、data/public.json と違う")
    if fund["total_yen"] != public["direct_spending"]["general_government_yen"]:
        raise RuntimeError("財源の内訳の支出の合計が、data/public.json の一般政府の合計と違う")
    cpi = load("history.json")["index"]["cpi"]
    cpi_years = list(range(cpi["first"], cpi["latest"] + 1))
    data = {
        "year": 2026,
        "params": params,
        "assumptions": {
            "bonus_months": BONUS_MONTHS,
            "bonus_months_basis": "賃金構造基本統計調査(2023年、学歴計、年齢計)の年間賞与 ÷ きまって支給する現金給与額。賞与は年2回に等分して払われるとする",
        },
        "public": {
            "years": public["years"],
            "population": public["population"]["national"],
            "central_common_total": public["central"]["common_cost_total_yen"],
            "central_common_per_capita": public["central"]["common_cost_per_capita_yen"],
            "local_common_per_capita_national": public["local"]["common_cost_per_capita_national_yen"],
            "pref": {c: {"name": v["name"], "index": v["index"], "common": v["common_cost_per_capita_yen"]}
                     for c, v in public["local"]["by_pref"].items()},
            "school": {k: v["per_pupil_yen"] for k, v in public["school"].items()},
            "university": {k: public["university"][k]["per_student_yen"] for k in ("national", "private")},
            "consumption_propensity": public["consumption_propensity"]["value"],
            "consumption_propensity_year": public["consumption_propensity"]["year"],
        },
        "labor": {
            "years": labor["years"],
            "sizes": labor["sizes"],
            # 数字だけのキーは JavaScript で並び順が変わるので、表示する順を別に持つ
            "size_order": ["26", "25", "24", "21", "18", "16"],
            "industry_order": list(labor["industries"].keys()),
            "industries": {c: {"name": v["name"],
                               "by_size": {s: (x["share"] if x else None) for s, x in v["by_size"].items()}}
                           for c, v in labor["industries"].items()},
            "finance": labor["finance_insurance"]["share"],
        },
        "wage": {"year": wage["year"], "income": wage["annual_income_yen"]},
        "place": {
            "road_unit": place["road"]["unit_yen_per_m_year"], "road_year": place["road"]["spending_fiscal_year"],
            "road_national_m_per_person": place["road"]["national_m_per_person"],
            "national_unit": place["road_national"]["unit_yen_per_m_year"], "national_avg": place["road_national"]["average_yen_per_person"],
            "pref_unit": place["road_prefectural"]["unit_yen_per_m_year"], "pref_avg": place["road_prefectural"]["average_yen_per_person"],
            "sewer_unit": place["sewer_pipe"]["unit_yen_per_m_year"], "sewer_cost": place["sewer_pipe"]["renewal_yen_per_m"],
            "sewer_years": place["sewer_pipe"]["service_life_years"],
            "septic_cost": place["sewer_pipe"]["septic_tank"]["install_cost_yen"], "septic_public_share": place["sewer_pipe"]["septic_tank"]["public_share"],
            "pipe_unit": place["water_pipe"]["unit_yen_per_m_year"], "pipe_cost": place["water_pipe"]["renewal_yen_per_m"],
            "pipe_years": place["water_pipe"]["service_life_years"],
            # 配電線(架空線)の建設費の目安。年額ではなく建設費で、表示にだけ使う
            "power_unit": place["power_line"]["construction_yen_per_m"], "power_per_km": place["power_line"]["overhead_construction_yen_per_km"],
            "radius_m": place["rule"]["radius_m"], "step_m": place["rule"]["step_m"],
        },
        "allocation": {
            "functions_year": alloc["functions"]["fiscal_year"],
            "functions": [{k: f[k] for k in ("key", "label", "target", "future", "share", "shared_share")}
                          for f in sorted(alloc["functions"]["items"], key=lambda f: -f["total_yen"])],
            "common_all_share": round(sum(f["shared_share"] for f in alloc["functions"]["items"] if f["target"] == "全員"), 6),
            "work_income_per_capita": alloc["work_income"]["per_capita_yen"],
            "work_income_year": alloc["work_income"]["fiscal_year"],
            # 公的部門の支出の財源(docs/method.md の 11.5)。items は最新年度の区分ごとの額(円)。
            # by_year は年度ごとの区分の額(1億円の単位。keys の順)。受け取った額を、その年の年度の割合で分けるのに使う。割合は calc.js が額から出す。
            "funding": {
                "year": fund["fiscal_year"], "total_yen": fund["total_yen"], "population": fund["population"],
                "items": [{k: f[k] for k in ("key", "label", "yen")} for f in fund["items"]],
                "by_year": {
                    "first": fund["by_year"]["first_fiscal_year"], "last": fund["by_year"]["last_fiscal_year"], "keys": fund["by_year"]["keys"],
                    "oku_yen": [[y["oku_yen"][k] for k in fund["by_year"]["keys"]] for y in fund["by_year"]["years"]],
                },
            },
        },
        # 消費者物価指数(年平均)。values は first の年から1年ずつ。「その年の制度で計算する」場合に、
        # 受け取った額の各年の名目の額を、現在の物価に直すのに使う(docs/method.md の 8.7)。過去の制度の表(site/history.js)には1984年からの比しかない。
        "cpi": {"first": cpi["first"], "last": cpi["latest"], "name": cpi["name"], "values": [cpi["values"][str(y)] for y in cpi_years]},
        "medical": {"year": medical["fiscal_year"],
                    "by_age": {a: {"per_capita": v["per_capita_yen"], "share": v["insurance_share"],
                                   "benefit": v["benefit_per_capita_yen"]} for a, v in medical["by_age"].items()}},
        # 介護の給付: 年齢階級ごとの、人口1人当たりの保険給付額(年額)。to が null の階級は上限なし。min_age より下の年齢は0円
        "care": {"year": care["fiscal_year"], "min_age": care["min_age"],
                 "groups": [{"label": g["age"], "from": g["from_age"], "to": g["to_age"], "benefit": g["benefit_per_capita_yen"]}
                            for g in care["by_age"]]},
    }
    body = json.dumps(data, ensure_ascii=False, indent=1)
    text = ("// scripts/build_site.py が data/ から作る。手で編集しない。\n"
            "(function (root) {\n  root.NC_DATA = " + body.replace("\n", "\n  ") + ";\n"
            "})(typeof window !== 'undefined' ? window : globalThis);\n")
    out = ROOT / "site" / "data.js"
    out.parent.mkdir(exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"{out.relative_to(ROOT)}: {len(text)/1024:.0f} KB")


if __name__ == "__main__":
    main()
