"""住所から割り出す道路、水道管、配電線の費用に使う単価を作る。

使い方:
  python3 scripts/build_place.py           # data/raw/road_stats.json(道路統計年報から読んだ値)から data/place.json を作る
  python3 scripts/build_place.py --fetch   # 道路統計年報の Excel を取り直して data/raw/road_stats.json を作り直してから作る
出力: data/raw/road_stats.json(--fetch のとき)、data/place.json(単価)

道路の単価 = 市町村道の事業費の合計 ÷ 市町村道の実延長(国土交通省「道路統計年報」)
水道管の単価 = 更新の工事費 ÷ 耐用年数(国土交通省「水道事業の再構築に関する施設更新費用算定の手引き」)
配電線の単価 = 架空線の整備費の目安(1km当たり)÷ 1,000。調べた結果 data/raw/childcare_school_research.json の
              items.electricity_distribution から読む。年額ではなく建設費で、表示にだけ使う
"""
import datetime
import io
import json
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
EDITION = "2025"  # 道路統計年報の版。事業費は令和5年度
BASE = f"https://www.mlit.go.jp/road/ir/ir-data/tokei-nen/{EDITION}/xlsx/"


def sheet(name):
    import openpyxl  # Excel を取り直すときだけ使う
    with urllib.request.urlopen(BASE + name, timeout=120) as r:
        ws = openpyxl.load_workbook(io.BytesIO(r.read()), read_only=True, data_only=True).worksheets[0]
    return list(ws.iter_rows(values_only=True))


def fetch_road_stats():
    """道路統計年報の Excel から、事業費と実延長を読み、data/raw/road_stats.json に保存する。"""
    # 表91: 市町村道の事業費(千円)。「合計」の行の、負担区分の「計」の列
    rows = sheet("jigyouhi91.xlsx")
    title = str(rows[0][0])
    header = [str(c).replace("\u3000", "").replace(" ", "") if c is not None else "" for c in rows[3]]
    total_row = next(r for r in rows if r[0] is not None and str(r[0]).replace("\u3000", "").replace(" ", "") == "合計")
    cells = [c for c in total_row if isinstance(c, (int, float))]
    by_payer = dict(zip(["国", "都道府県", "市町村", "その他", "計"], cells[:5]))
    if abs(sum(cells[:4]) - cells[4]) > 1:
        raise RuntimeError("表91: 負担区分の和が計と一致しない")
    # 表2: 道路の現況。市町村道の実延長(m)
    rows2 = sheet("d_genkyou02.xlsx")
    road_row = next(r for r in rows2 if r[0] is not None and str(r[0]).strip() == "市町村道")
    length_m = road_row[9]
    # 表88〜90: 一般国道、主要地方道、一般都道府県道の事業費(千円)。表2: それぞれの実延長(m)
    def total_spending(name):
        row = next(r for r in sheet(name) if r[0] is not None and str(r[0]).replace("\u3000", "").replace(" ", "") == "合計")
        c = [x for x in row if isinstance(x, (int, float))]
        if abs(sum(c[:4]) - c[4]) > 1:
            raise RuntimeError(f"{name}: 負担区分の和が計と一致しない")
        return c[4]
    def lengths(label):
        return [r[9] for r in rows2 if r[0] is not None and str(r[0]).replace("\u3000", "").replace(" ", "") == label
                and isinstance(r[9], (int, float))]
    # 同じ見出しの行が複数ある。一般国道は、指定区間と指定区間外を合わせた最大の行が計。
    # 「都道府県道」の見出しは、一般都道府県道、都道府県道の計、国道と都道府県道の計の3行にある。
    # 都道府県道の計は、一般国道の計を足すと「国道と都道府県道の計」になる行。
    national_length = max(lengths("一般国道"))
    pref_candidates = lengths("都道府県道")
    pref_length = next(c for c in pref_candidates if any(abs(c + national_length - d) < 1 for d in pref_candidates))
    other = {
        "national": {"spending_thousand_yen": total_spending("jigyouhi88.xlsx"), "length_m": national_length},
        "prefectural": {"spending_thousand_yen": total_spending("jigyouhi89.xlsx") + total_spending("jigyouhi90.xlsx"),
                        "length_m": pref_length},
    }
    raw = {
        "other_roads": other,
        "source": {"provider": "国土交通省", "statistic": f"道路統計年報{EDITION}",
                   "tables": {"表91 市町村道の事業費": BASE + "jigyouhi91.xlsx", "表2 道路現況総括": BASE + "d_genkyou02.xlsx"},
                   "fetched": datetime.date.today().isoformat()},
        "municipal_road_spending": {"title": title, "unit": "千円", "by_payer": by_payer},
        "municipal_road_length_m": length_m,
    }
    (ROOT / "data/raw/road_stats.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")


def power_line():
    """配電線(架空線)の建設費の目安。調べた結果のうち、確認済みの値だけを使う。"""
    item = json.loads((ROOT / "data/raw/childcare_school_research.json").read_text(encoding="utf-8"))["items"]["electricity_distribution"]
    assert item["status"] == "confirmed", item["status"]
    V = item["values"]
    c = V["construction_cost_per_km"]
    per_km = round(c["overhead_line_100m_yen_per_km"] * 1e8)  # 億円 → 円
    assert "見つからなかった" in V["annual_maintenance_cost_per_km"]  # 年間の維持費は未確認。値を作らない
    return {
        "overhead_construction_yen_per_km": per_km, "construction_yen_per_m": round(per_km / 1000),
        "definition": "電力の架空線(電柱と電線)の整備費の目安(1km当たり約0.2億円、国土交通省調べ)÷ 1,000。年額ではなく建設費。表示にだけ使い、収支には入れない",
        "paid_by": V["who_pays"]["distribution_lines_and_poles"],
        "island_supply": V["island_supply"]["mechanism"],
        "annual_maintenance": "未確認。" + V["annual_maintenance_cost_per_km"],
        "reference_100m_yen_per_km": {"単独地中化(電力、直接埋設)": c["underground_by_utility_alone_100m_yen_per_km"],
                                      "電線共同溝(合計)": c["common_duct_total_100m_yen_per_km"],
                                      "電線共同溝のうち道路管理者の負担(公費)": c["common_duct_road_administrator_share_100m_yen_per_km"]},
        "effective": item["effective"],
        "source": [dict(x, status="調査担当が2026-12-31に出典で確認(data/raw/childcare_school_research.json の status が confirmed)")
                   for x in item["source"][:2]],
    }


def main():
    if "--fetch" in sys.argv or not (ROOT / "data/raw/road_stats.json").exists():
        fetch_road_stats()
    raw = json.loads((ROOT / "data/raw/road_stats.json").read_text(encoding="utf-8"))
    by_payer, length_m, other = raw["municipal_road_spending"]["by_payer"], raw["municipal_road_length_m"], raw["other_roads"]

    muni = json.loads((ROOT / "data/municipal.json").read_text(encoding="utf-8"))
    population = sum(r["population"] for r in muni["regions"].values())
    spending = by_payer["計"] * 1000
    pipe_cost, pipe_years = 43000, 40
    out = {
        "note": "scripts/build_place.py が作る。手で編集しない。",
        "road": {
            "spending_yen": spending, "spending_fiscal_year": 2023, "length_m": length_m,
            "unit_yen_per_m_year": round(spending / length_m, 1),
            "national_m_per_person": round(length_m / population, 2), "population": population,
            "definition": "市町村道の事業費の合計(維持、修繕、改良、橋の整備などを含む。国と都道府県の負担分も含む) ÷ 市町村道の実延長",
        },
        **{f"road_{k}": {"spending_yen": v["spending_thousand_yen"] * 1000, "length_m": v["length_m"],
                         "unit_yen_per_m_year": round(v["spending_thousand_yen"] * 1000 / v["length_m"], 1),
                         "average_yen_per_person": round(v["spending_thousand_yen"] * 1000 / population)}
           for k, v in other.items()},
        "water_pipe": {
            "renewal_yen_per_m": pipe_cost, "service_life_years": pipe_years,
            "unit_yen_per_m_year": round(pipe_cost / pipe_years, 1),
            "definition": "ポリエチレン管(口径50mm、舗装のない場所、昼間の開削工事)の更新の工事費 ÷ 耐用年数",
            "source": [{"title": "水道事業の再構築に関する施設更新費用算定の手引き(令和7年3月、国土交通省)。令和5年価格",
                        "url": "https://www.mlit.go.jp/common/830005748.pdf", "status": "工事費は2026-12-31に出典で確認"},
                       {"title": "耐用年数40年(総務省が示す公共施設等の更新費用の試算で上水道管に使われている年数)",
                        "status": "この試算の単価表を載せた自治体の計画で確認"}],
        },
        "sewer_pipe": {
            "renewal_yen_per_m": 61000, "service_life_years": 50, "unit_yen_per_m_year": round(61000 / 50, 1),
            "definition": "下水道管(管径250mm以下)の更新の単価 ÷ 標準耐用年数",
            "septic_tank": {"install_cost_yen": 837000, "public_share": 0.4,
                            "definition": "下水道がない地域で使う合併処理浄化槽(5人槽)の標準的な設置費用と、個人が設置する場合の公費の割合"},
            "source": [{"title": "公共施設等更新費用試算ソフトの下水道管の単価(自治体の公共施設等総合管理計画に載っている表)",
                        "url": "https://www.city.fukushima.fukushima.jp/material/files/group/18/keihi.pdf", "status": "2026-12-31に出典で確認"},
                       {"title": "下水道管の標準耐用年数50年(国土交通省)",
                        "url": "https://www.mlit.go.jp/mizukokudo/sewerage/crd_sewerage_tk_000135.html", "status": "2026-12-31に出典で確認"},
                       {"title": "浄化槽の標準的な設置費用と費用負担(環境省)",
                        "url": "https://www.env.go.jp/recycle/jokaso/grant/pdf/yosanseido.pdf", "status": "2026-12-31に出典で確認"}],
        },
        "power_line": power_line(),
        "rule": {"radius_m": 2000, "step_m": 10, "mesh": "2020年国勢調査の4次メッシュ(約500m四方)",
                 "road_category": "国土地理院の道路中心線の「市区町村道等」"},
        "source": [raw["source"]],
    }
    (ROOT / "data/place.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"市町村道: 事業費 {spending/1e12:.3f}兆円、実延長 {length_m/1000:,.0f}km、1m当たり {out['road']['unit_yen_per_m_year']:,}円/年、"
          f"1人当たり {out['road']['national_m_per_person']}m。水道管 {out['water_pipe']['unit_yen_per_m_year']:,}円/m/年。"
          f"配電線(架空線)の建設費 {out['power_line']['construction_yen_per_m']:,}円/m")


if __name__ == "__main__":
    main()
