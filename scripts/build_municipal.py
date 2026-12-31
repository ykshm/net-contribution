"""data/raw/dashboard_municipal.json から、市区町村ごとの指数と目的別の1人当たり歳出を作る。

使い方: python3 scripts/build_municipal.py
出力: data/municipal.json(説明つき)と site/muni.js(計算ツールが読む)

指数 = (都道府県の1人当たり歳出 + 市区町村の1人当たり歳出) ÷ 全国の平均
全国の平均 = (全都道府県の歳出 + 全市区町村の歳出) ÷ 人口
自治体の「個人に切り分けられない支出」の全国平均の1人当たりの額に、この指数をかけて使う。
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
PURPOSES = [("roads", "道路橋りょう費"), ("public_works", "土木費"), ("agriculture", "農林水産業費"), ("fire", "消防費"),
            ("general", "総務費"), ("sanitation", "衛生費"), ("welfare", "民生費"), ("education", "教育費"), ("debt", "公債費")]


def main():
    raw = json.loads((ROOT / "data/raw/dashboard_municipal.json").read_text(encoding="utf-8"))
    R = raw["regions"]
    for code, r in R.items():
        r["pref"] = code[:2] + "000"  # 親の地域が都道府県でないもの(北海道の振興局など)があるので、コードから決める
    K = 1000  # 千円 -> 円
    pop = sum(r["population"] for r in R.values())
    pref_pop = {}
    for r in R.values():
        pref_pop[r["pref"]] = pref_pop.get(r["pref"], 0) + r["population"]
    pref_total = {c: v for c, v in raw["pref_total"].items() if c in pref_pop}
    if len(pref_total) != 47:
        raise RuntimeError("都道府県の歳出が47件そろっていない")
    national = (sum(pref_total.values()) + sum(r["total"] for r in R.values())) * K / pop
    national_purpose = {k: round(sum(r[k] for r in R.values()) * K / pop) for k, _ in PURPOSES}
    national_purpose["total"] = round(sum(r["total"] for r in R.values()) * K / pop)

    regions, by_pref = {}, {}
    weighted = 0
    for code, r in R.items():
        pref_pc = pref_total[r["pref"]] * K / pref_pop[r["pref"]]
        muni_pc = r["total"] * K / r["population"]
        index = (pref_pc + muni_pc) / national
        weighted += index * r["population"]
        regions[code] = {"name": r["name"], "pref": r["pref"], "population": int(r["population"]), "index": round(index, 4),
                         "per_capita_yen": {"total": round(muni_pc), **{k: round(r[k] * K / r["population"]) for k, _ in PURPOSES}}}
        by_pref.setdefault(r["pref"], []).append(code)
    if abs(weighted / pop - 1) > 1e-9:
        raise RuntimeError("指数の人口加重平均が1にならない")

    out = {
        "note": "scripts/build_municipal.py が作る。手で編集しない。",
        "fiscal_year": raw["source"]["fiscal_year"],
        "definition": "index = (都道府県の1人当たり歳出 + 市区町村の1人当たり歳出) ÷ 全国の平均。人口は住民基本台帳人口。"
                      "per_capita_yen は市区町村の普通会計の目的別歳出 ÷ 人口(都道府県の分は含まない)。",
        "national_per_capita_yen": round(national), "national_municipal_per_capita_yen": national_purpose,
        "purposes": dict(PURPOSES), "regions": regions, "source": raw["source"],
    }
    (ROOT / "data/municipal.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # 計算ツール用: 都道府県ごとに [コード, 名前, 指数, 人口, 合計, 目的別…] の配列
    keys = ["total"] + [k for k, _ in PURPOSES]
    site = {"year": out["fiscal_year"], "keys": keys, "labels": dict(PURPOSES, total="歳出の合計"),
            "national": national_purpose,
            "pref": {p: [[c, regions[c]["name"], regions[c]["index"], regions[c]["population"]]
                         + [regions[c]["per_capita_yen"][k] for k in keys] for c in sorted(codes)]
                     for p, codes in sorted(by_pref.items())}}
    text = ("// scripts/build_municipal.py が作る。手で編集しない。\n(function (root) {\n  root.NC_MUNI = "
            + json.dumps(site, ensure_ascii=False, separators=(",", ":")) + ";\n})(typeof window !== 'undefined' ? window : globalThis);\n")
    (ROOT / "site/muni.js").write_text(text, encoding="utf-8")
    print(f"{len(regions)}市区町村、全国の平均 {national:,.0f}円/人、site/muni.js {len(text)/1024:.0f} KB")
    top = sorted(regions.items(), key=lambda x: -x[1]["index"])
    for c, r in top[:4] + top[-4:]:
        print(f"  {r['name']:<8} 人口{r['population']:>9,} 指数{r['index']:.2f} 道路橋りょう費 {r['per_capita_yen']['roads']:>9,}円/人")
    print("  全国平均の道路橋りょう費", f"{national_purpose['roads']:,}円/人")


if __name__ == "__main__":
    main()
