"""data/raw/ の値から、配り方の計算に使う data/allocation.json を作る。

使い方: python3 scripts/build_allocation.py

作る値(docs/method.md の11章と 3.6 に対応):
  - 公的部門(一般政府)の支出の、機能別の額と構成比。「渡した額の行き先」に使う。
  - そのうち個人への給付を除いた分の構成比。「個人に切り分けられない支出」の内訳の目安に使う。
  - 仕事の所得の、人口1人当たりの額。所得に比例して配る場合の分母に使う。
  - 公的部門(一般政府)の支出の合計と、その財源の区分ごとの額。「受け取った額の財源」に使う(docs/method.md の 11.5)。
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

COFOG_YEAR = 2024    # 機能別支出の年度
INCOME_YEAR = 2025   # 所得の発生勘定と人口の年度
FUNDING_YEAR = 2025  # 財源の内訳の最新年度。部門別勘定(GFS)の最新年度。build_public.py の SNA_YEAR と同じにする
OKU = 100_000_000    # 年度ごとの区分の額は、表の値(10億円、小数1桁)と同じ精度の1億円の単位で持つ
BILLION = 1_000_000_000

# 列の番号(0 は最終消費支出の計で、1 と 2 の和)
INDIVIDUAL = (1, 4)            # 個別消費支出、現物社会移転以外の社会給付(現金の給付)
SHARED = (2, 3, 5, 6, 7, 8)    # 集合消費支出、補助金、その他の経常移転、総固定資本形成、在庫変動、資本移転
ALL = INDIVIDUAL + SHARED
CASH = (4,)

# 表示する区分。codes は COFOG の小分類、cols は使う列。
# target: 誰のための支出か。future: 将来の生産につながるか。どちらも、このサイトで置いた仮の分類。
#   future の規則: 子ども、教育、研究開発は「つながる」。主に高齢者が受け取る給付は「つながらない」。
#   それ以外は「分けられない」。
CATEGORIES = [
    ("pension", "老齢(現金の給付。年金など)", ["10.2"], CASH, "特定の人", "つながらない"),
    ("old_age_service", "老齢(現物の給付など)", ["10.2"], tuple(c for c in ALL if c not in CASH), "特定の人", "つながらない"),
    ("medical_75", "医療(75歳以上)", ["7.1", "7.2", "7.3"], ALL, "特定の人", "つながらない"),
    ("medical_u75", "医療(75歳未満)", ["7.1", "7.2", "7.3"], ALL, "特定の人", "分けられない"),
    ("public_health", "公衆衛生など", ["7.4", "7.6"], ALL, "全員", "分けられない"),
    ("survivors", "遺族", ["10.3"], ALL, "特定の人", "分けられない"),
    ("disability", "傷病、障害", ["10.1"], ALL, "特定の人", "分けられない"),
    ("family", "家庭、児童", ["10.4"], ALL, "特定の人", "つながる"),
    ("unemployment", "失業", ["10.5"], ALL, "特定の人", "分けられない"),
    ("welfare", "生活保護など", ["10.6", "10.7"], ALL, "特定の人", "分けられない"),
    ("other_social", "その他の社会保護", ["10.9"], ALL, "特定の人", "分けられない"),
    ("school", "学校教育(就学前から高校まで)", ["9.1", "9.2", "9.3"], ALL, "特定の人", "つながる"),
    ("higher_education", "高等教育", ["9.4"], ALL, "特定の人", "つながる"),
    ("other_education", "その他の教育", ["9.5", "9.6", "9.8"], ALL, "特定の人", "つながる"),
    ("research", "研究開発", ["1.4", "1.5", "2.4", "3.5", "4.8", "5.5", "6.5", "7.5", "8.5", "9.7", "10.8"], ALL, "全員", "つながる"),
    ("defense", "防衛", ["2.1", "2.2", "2.3", "2.5"], ALL, "全員", "分けられない"),
    ("order", "警察、消防、裁判所、刑務所", ["3.1", "3.2", "3.3", "3.4", "3.6"], ALL, "全員", "分けられない"),
    ("transport", "運輸(道路など)", ["4.5"], ALL, "特定の地域や産業", "分けられない"),
    ("agriculture", "農林水産業", ["4.2"], ALL, "特定の地域や産業", "分けられない"),
    ("energy", "燃料、エネルギー", ["4.3"], ALL, "特定の地域や産業", "分けられない"),
    ("other_economy", "その他の産業と経済", ["4.1", "4.4", "4.6", "4.7", "4.9"], ALL, "特定の地域や産業", "分けられない"),
    ("environment", "廃棄物、下水、環境", ["5.1", "5.2", "5.3", "5.4", "5.6"], ALL, "特定の地域や産業", "分けられない"),
    ("housing", "住宅、地域開発、上水道", ["6.1", "6.2", "6.3", "6.4", "6.6"], ALL, "特定の地域や産業", "分けられない"),
    ("culture", "娯楽、文化", ["8.1", "8.2", "8.3", "8.4", "8.6"], ALL, "特定の人", "分けられない"),
    ("aid", "対外経済援助", ["1.2"], ALL, "国外", "分けられない"),
    ("administration", "一般行政など", ["1.1", "1.3", "1.6", "1.7", "1.8"], ALL, "全員", "分けられない"),
]


# 支出の財源の区分。codes は部門別勘定(GFS)の分類コードで、区分の額はコードの値の和。
# 借入だけは「支出(2) + 非金融資産の純取得(31) − 収入(1)」で出す(GFS の純借入)。
FUNDING = [
    ("individual", "個人が払う税と保険料", ["1111", "12", "114"]),
    ("corporate", "会社が払う税", ["1112"]),
    ("other_tax", "資産にかかる税、その他の税", ["112", "113", "1113", "115", "116"]),
    ("other_revenue", "税と保険料以外の収入", ["13", "14"]),
    ("borrowing", "借入", []),
]
FUNDING_TOTAL_CODES = ["2", "31"]  # 支出の合計 = 支出 + 非金融資産の純取得
FUNDING_REVENUE_CODE = "1"         # 収入


def funding(gfs, population):
    """一般政府の支出の合計と、その財源の区分ごとの額(円)。"""
    names = {i["code"]: i["label"] for i in gfs["items"] if i["code"]}
    values = {i["code"]: i["values"] for i in gfs["items"] if i["code"]}

    def value(code, year):
        # 値がない行(その取引がない)は0とする
        v = values[code] and values[code]["一般政府"][gfs["years"].index(year)]
        return v or 0

    def split(year):
        total = sum(value(c, year) for c in FUNDING_TOTAL_CODES)
        revenue = value(FUNDING_REVENUE_CODE, year)
        parts = [sum(value(c, year) for c in codes) for _, _, codes in FUNDING[:-1]]
        # 検算: 収入の区分の合計が、収入(コード1)と一致する(差は表の丸めの範囲)
        if abs(sum(parts) - revenue) > 0.5:
            raise RuntimeError(f"{year}年度: 収入の区分の合計が、収入と一致しない")
        parts.append(total - revenue)
        # 検算: 区分の合計が、支出の合計と一致する
        if abs(sum(parts) - total) > 0.5:
            raise RuntimeError(f"{year}年度: 財源の区分の合計が、支出の合計と一致しない")
        return total, parts

    if FUNDING_YEAR != max(gfs["years"]):
        raise RuntimeError("FUNDING_YEAR が、部門別勘定の最新年度と違う")
    total, parts = split(FUNDING_YEAR)
    items = []
    for (key, label, codes), amount in zip(FUNDING, parts):
        items.append({"key": key, "label": label, "gfs": codes, "yen": round(amount * BILLION),
                      "components": [{"gfs": c, "label": names[c], "yen": round(value(c, FUNDING_YEAR) * BILLION)} for c in codes]})
    total_yen = round(total * BILLION)
    if sum(f["yen"] for f in items) != total_yen:
        raise RuntimeError("財源の区分の合計(円)が、支出の合計と一致しない")
    for f in items:
        f["share"] = round(f["yen"] / total_yen, 6)
        f["per_capita_yen"] = round(f["yen"] / population)

    # 年度ごとの区分の額と割合。受け取った額を、その年の年度の割合で分けるのに使う(docs/method.md の 11.5)。
    # 割合は、区分の額 ÷ 5つの区分の額の合計。表の値の丸めのため、区分の合計は支出の合計と0.2(10億円)まで違う年度がある。
    by_year, sums = [], [0] * len(FUNDING)
    for year in gfs["years"]:
        t, ps = split(year)
        oku = [round(x * BILLION / OKU) for x in ps]
        by_year.append({"fiscal_year": year, "total_yen": round(t * BILLION),
                        "oku_yen": {key: v for (key, _, _), v in zip(FUNDING, oku)},
                        "shares": {key: round(v / sum(oku), 6) for (key, _, _), v in zip(FUNDING, oku)}})
        sums = [a + b for a, b in zip(sums, oku)]
    if [f["yen"] for f in items] != [v * OKU for v in by_year[-1]["oku_yen"].values()]:
        raise RuntimeError("最新年度の区分の額が、年度ごとの表の最後の年度と一致しない")
    return {
        "fiscal_year": FUNDING_YEAR,
        "definition": "一般政府(中央政府、地方政府、社会保障基金の合計)の支出の合計と、その財源。支出の合計は、部門別勘定(GFS)の"
                      "「支出(2) + 非金融資産の純取得(31)」。財源は、収入(1)を gfs のコードで区分に分けた額と、借入"
                      "(支出の合計 − 収入。GFS の純借入)。個人が払う税と保険料は、所得・利益・資本利得に課される税のうち個人からのもの(1111)、"
                      "社会負担(12。雇用者負担、雇主負担、帰属負担)、財貨・サービスに課される税(114)の和。",
        "total_codes": FUNDING_TOTAL_CODES, "revenue_code": FUNDING_REVENUE_CODE,
        "total_yen": total_yen, "revenue_yen": round(value(FUNDING_REVENUE_CODE, FUNDING_YEAR) * BILLION),
        "population": round(population), "per_capita_yen": round(total_yen / population),
        "items": items,
        "by_year": {
            "note": "年度ごとの区分の額(oku_yen、1億円の単位)と割合(shares = 区分の額 ÷ 5つの区分の額の合計)。"
                    "受け取った額を、その年の年度の割合で分けるのに使う。items は、このうち最新年度の値(円)。",
            "first_fiscal_year": gfs["years"][0], "last_fiscal_year": gfs["years"][-1],
            "keys": [key for key, _, _ in FUNDING],
            "years": by_year,
        },
        "all_years": {
            "note": "参考の値。計算には使わない。すべての年度の区分の額を足してから出した割合。",
            "shares": {key: round(x / sum(sums), 6) for (key, _, _), x in zip(FUNDING, sums)},
        },
    }


def load(name):
    return json.loads((RAW / name).read_text(encoding="utf-8"))


def main():
    cofog = load("sna_cofog.json")
    items = {i["code"]: i["values"][str(COFOG_YEAR)] for i in cofog["items"]}
    medical = json.loads((ROOT / "data" / "medical.json").read_text(encoding="utf-8"))
    share_75 = medical["totals_oku_yen"]["age_75_plus"] / medical["totals_oku_yen"]["all"]

    functions = []
    for key, label, codes, cols, target, future in CATEGORIES:
        factor = share_75 if key == "medical_75" else (1 - share_75) if key == "medical_u75" else 1
        total = sum(items[c][j] for c in codes for j in cols) * factor
        shared = sum(items[c][j] for c in codes for j in cols if j in SHARED) * factor
        functions.append({"key": key, "label": label, "cofog": codes, "target": target, "future": future,
                          "total_yen": round(total * BILLION), "shared_yen": round(shared * BILLION)})

    # 検算: 区分の合計が、表の合計(最終消費支出の計の列を除く)と一致する
    table_total = sum(items["total"][j] for j in ALL)
    if abs(sum(f["total_yen"] for f in functions) / BILLION - table_total) > 1:
        raise RuntimeError("区分の合計が機能別支出の合計と一致しない")
    table_shared = sum(items["total"][j] for j in SHARED)
    if abs(sum(f["shared_yen"] for f in functions) / BILLION - table_shared) > 1:
        raise RuntimeError("個人への給付を除いた分の合計が一致しない")

    # 利子の支払いは機能別支出の表に含まれないので、部門別勘定(GFS)の値を加える
    gfs = load("sna_gfs.json")
    interest = next(i for i in gfs["items"] if i["code"] == "24")["values"]["一般政府"][gfs["years"].index(COFOG_YEAR)]
    functions.append({"key": "interest", "label": "国債などの利子の支払い", "cofog": [], "target": "全員", "future": "分けられない",
                      "total_yen": round(interest * BILLION), "shared_yen": round(interest * BILLION)})

    total = sum(f["total_yen"] for f in functions)
    shared = sum(f["shared_yen"] for f in functions)
    for f in functions:
        f["share"] = round(f["total_yen"] / total, 6)
        f["shared_share"] = round(f["shared_yen"] / shared, 6)

    # 仕事の所得の、人口1人当たりの額
    income = load("sna_income.json")
    yi = income["years"].index(INCOME_YEAR)
    def item(label):
        return next(i for i in income["items"] if i["label"] == label)["values"][yi]
    wages, mixed = item("(1)賃金・俸給"), item("(2)混合所得(純)")
    pop = load("dashboard_population.json")
    population = next(v["value"] for v in pop["values"] if v["region"] == "00000" and v["time"] == f"{INCOME_YEAR}CY00")

    if FUNDING_YEAR != INCOME_YEAR:
        raise RuntimeError("財源の内訳の年度と、人口の年度が違う")
    fund = funding(gfs, population)

    out = {
        "note": "scripts/build_allocation.py が data/raw/ から作る。手で編集しない。",
        "functions": {
            "fiscal_year": COFOG_YEAR,
            "definition": "一般政府の機能別支出(COFOG)の小分類をまとめたもの。total は支出の全額、shared は個人への給付"
                          "(個別消費支出と、現物社会移転以外の社会給付)を除いた額。医療は国民医療費の75歳以上の割合で分けた。"
                          "利子の支払いは部門別勘定(GFS)の値。target と future はこのサイトで置いた仮の分類。",
            "medical_share_75_plus": round(share_75, 4),
            "medical_share_year": medical["fiscal_year"],
            "total_yen": total, "shared_total_yen": shared,
            "items": functions,
        },
        "work_income": {
            "fiscal_year": INCOME_YEAR,
            "definition": "(賃金・俸給 + 混合所得(純)) ÷ 総人口。所得に比例して配る場合の分母。",
            "wages_yen": round(wages * BILLION), "mixed_income_yen": round(mixed * BILLION),
            "population": population,
            "per_capita_yen": round((wages + mixed) * BILLION / population),
        },
        "funding": fund,
        "source": [cofog["source"], gfs["source"], income["source"], pop["source"]],
    }
    path = ROOT / "data" / "allocation.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{path.name}: 機能別支出 {total/1e12:.1f}兆円({COFOG_YEAR}年度)、うち個人への給付を除く {shared/1e12:.1f}兆円")
    for f in sorted(functions, key=lambda f: -f["total_yen"]):
        print(f"  {f['label']:<16} {f['total_yen']/1e12:6.1f}兆円 {f['share']*100:5.1f}%  除く給付 {f['shared_share']*100:5.1f}%  {f['target']} / {f['future']}")
    print(f"仕事の所得の1人当たり: {out['work_income']['per_capita_yen']:,}円({INCOME_YEAR}年度)")
    print(f"支出の合計 {fund['total_yen']/1e12:.1f}兆円({FUNDING_YEAR}年度)、人口1人当たり {fund['per_capita_yen']:,}円")
    for f in fund["items"]:
        print(f"  {f['label']:<14} {f['yen']/1e12:6.1f}兆円 {f['share']*100:5.1f}%  1人当たり {f['per_capita_yen']:,}円")


if __name__ == "__main__":
    main()
