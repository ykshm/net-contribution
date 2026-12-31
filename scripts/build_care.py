"""年齢階級別の、人口1人当たりの介護の給付額(data/care.json)を作る。

使い方: python3 scripts/build_care.py

入力は data/raw/elderly_research.json の items.care_benefit_by_age(調査担当が出典で確認した値の写し)。
年齢階級別の人口1人当たりの給付額の表は公表されていないので、介護給付費等実態統計の年齢階級別の保険給付額(年度の累計)を、
人口推計の年齢階級別の総人口で割る。割り算はこのスクリプトでもやり直し、調べた表の値と一致することを確かめる。
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "elderly_research.json"
NOTE = "scripts/build_care.py が data/raw/elderly_research.json から作る。手で編集しない。"
# 計算に使う年齢階級。調べた表には、これらを足し上げた「90歳以上」「65歳以上」の行もあるが、使わない。
GROUPS = ["40～64歳", "65～69歳", "70～74歳", "75～79歳", "80～84歳", "85～89歳", "90～94歳", "95歳以上"]


def age_range(label):
    """「40～64歳」→ (40, 64)、「95歳以上」→ (95, None)"""
    m = re.fullmatch(r"(\d+)～(\d+)歳", label)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.fullmatch(r"(\d+)歳以上", label)
    return int(m.group(1)), None


def main():
    item = json.loads(RAW.read_text(encoding="utf-8"))["items"]["care_benefit_by_age"]
    if item["status"] != "confirmed":
        raise SystemExit("care_benefit_by_age が確認済みでない")
    v = item["values"]
    rows = {r["age"]: r for r in v["by_age"]}
    by_age, prev_to = [], None
    for label in GROUPS:
        r = rows[label]
        lo, hi = age_range(label)
        if prev_to is not None and lo != prev_to + 1:
            raise SystemExit(f"年齢階級がつながっていない: {label}")
        prev_to = hi
        # 保険給付額(百万円)÷ 総人口(千人)。円に直して四捨五入する
        per_capita = round(r["insurance_benefit_million_yen"] * 1e6 / (r["population_thousand"] * 1e3))
        if abs(per_capita - r["benefit_per_capita_annual_yen"]) > 1:
            raise SystemExit(f"{label}: 割り算の結果 {per_capita} が調べた表の値 {r['benefit_per_capita_annual_yen']} と違う")
        by_age.append({
            "age": label, "from_age": lo, "to_age": hi,
            "benefit_per_capita_yen": per_capita,
            "insurance_benefit_million_yen": r["insurance_benefit_million_yen"],
            "population_thousand": r["population_thousand"],
            # 参考(計算には使わない): 受給者の割合と、高額介護サービス費などを含む総額に合わせた場合の額
            "recipient_share_of_population": r["recipient_share_of_population"],
            "benefit_per_capita_scaled_to_total_yen": r["benefit_per_capita_annual_yen_scaled_to_total"],
        })
    # 足し上げの行との照合: 90～94歳 + 95歳以上 = 90歳以上、65歳以上の各階級の和 = 65歳以上
    def total(labels, key):
        return sum(rows[l][key] for l in labels)
    for whole, parts in (("90歳以上", ["90～94歳", "95歳以上"]), ("65歳以上", GROUPS[1:])):
        for key, tol in (("insurance_benefit_million_yen", 1), ("population_thousand", 2)):  # 人口は千人に丸めた値の和なので、差を2まで許す
            if abs(total(parts, key) - rows[whole][key]) > tol:
                raise SystemExit(f"{whole}の{key}が、内訳の和と違う")
    year = int(re.search(r"\((\d{4})\)年度", v["fiscal_year"]).group(1))
    out = {
        "note": NOTE,
        "definition": ("人口1人当たりの介護の給付額 = 介護給付費等実態統計の年齢階級別の保険給付額(介護予防サービスと介護サービスの合計、年度の累計)"
                       " ÷ 人口推計のその年齢階級の総人口。介護を受けていない人も分母に入れた、1人当たりの年額。"
                       "40歳未満は介護保険の被保険者でないので0円とする。"),
        "fiscal_year": year,
        "fiscal_year_note": v["fiscal_year"],
        "min_age": by_age[0]["from_age"],
        "by_age": by_age,
        "by_age_format": ("benefit_per_capita_yen が計算に使う額(円、年額)。insurance_benefit_million_yen は保険給付額(百万円)、population_thousand は総人口(千人)。"
                          "recipient_share_of_population(月平均の受給者数 ÷ 人口)と benefit_per_capita_scaled_to_total_yen は参考の値で、計算に使わない"),
        "not_included": ("利用者負担額。公費負担額(生活保護の介護扶助など)。高額介護サービス費、高額医療合算介護サービス費、特定入所者介護サービス費(補足給付)、"
                         "償還払いの分(福祉用具の購入費、住宅改修費など)。介護予防・日常生活支援総合事業の事業費(保険給付ではなく地域支援事業)。"
                         f"これらのうち高額介護サービス費などを含む給付費の総額は、保険給付額の約{v['totals']['scale_to_total_benefit']}倍である"
                         "(benefit_per_capita_scaled_to_total_yen は、その倍率をどの年齢階級にも同じにかけた額)。"),
        "age_40_64_note": v["definitions"]["age_40_64"],
        "totals": {k: v["totals"][k] for k in ("insurance_benefit_fy2025_million_yen", "scale_to_total_benefit", "scale_note")},
        "population_source": v["population_source"],
        "status": "調査担当が2026-12-31に出典で確認した値(元の数字は公表値で、割り算だけを行った)",
        "research_note": item["note"],
        "source": item["source"],
        "estat_tables": [t for t in v["estat"] if t["table"].startswith(("第11表 ", "第12表 ", "人口推計"))],
    }
    path = ROOT / "data" / "care.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{path.relative_to(ROOT)}: {len(by_age)} 階級、{year}年度。"
          + "、".join(f"{g['age']} {g['benefit_per_capita_yen']:,}円" for g in by_age))


if __name__ == "__main__":
    main()
