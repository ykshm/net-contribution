"""統計ダッシュボード API から、全市区町村の歳出(目的別)と人口を取得し、
data/raw/dashboard_municipal.json に保存する。登録は不要。

使い方: python3 scripts/fetch_municipal.py

出典は総務省「地方財政状況調査」(社会・人口統計体系に収録された値)。
東京都の特別区は市区町村として値がある。政令指定都市の区には値がない。
"""
import datetime
import json
import pathlib
import urllib.parse
import urllib.request

API = "https://dashboard.e-stat.go.jp/api/1.0/Json/"
YEAR = 2022  # 市町村財政の最新年度(統計ダッシュボードに収録されている範囲)
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw" / "dashboard_municipal.json"

# 市町村財政の系列(単位は千円)
MUNICIPAL = {
    "total": "1302050202000010000",        # 歳出決算総額
    "general": "1302050202010010020",      # 総務費
    "welfare": "1302050202010010030",      # 民生費
    "livelihood": "1302050202010010034",   # 生活保護費
    "sanitation": "1302050202010010040",   # 衛生費
    "agriculture": "1302050202010010060",  # 農林水産業費
    "commerce": "1302050202010010070",     # 商工費
    "public_works": "1302050202010010080", # 土木費
    "roads": "1302050202010010081",        # 道路橋りょう費
    "fire": "1302050202010010100",         # 消防費
    "education": "1302050202010010110",    # 教育費
    "debt": "1302050202010010130",         # 公債費
}
POPULATION = "0201200000000010010"         # 住民基本台帳人口(総数、暦年)。国勢調査の総人口は5年ごとにしかない
PREF_TOTAL = "1302040202000010000"         # 歳出決算総額(都道府県財政)


def call(endpoint, **params):
    url = API + endpoint + "?" + urllib.parse.urlencode(dict(Lang="JP", **params))
    with urllib.request.urlopen(url, timeout=300) as r:
        return json.load(r), url


def values(code, rank, time):
    data, url = call("getData", IndicatorCode=code, RegionalRank=rank, Time=time)
    stats = data["GET_STATS"]
    if stats["RESULT"]["status"] != "0":
        raise RuntimeError(f"{code}: {stats['RESULT']['errorMsg']}")
    out = {}
    for o in stats["STATISTICAL_DATA"]["DATA_INF"]["DATA_OBJ"]:
        v = o["VALUE"]
        try:
            out[v["@regionCode"]] = float(v["$"])
        except ValueError:
            pass  # 「-」は値がないことを示す
    return out, url


def main():
    info, _ = call("getRegionInfo")
    names = {}
    for parent in info[list(info.keys())[0]]["METADATA_INF"]["CLASS_INF"]["CLASS_OBJ"]:
        for c in parent["CLASS"] if isinstance(parent["CLASS"], list) else [parent["CLASS"]]:
            if c["@toDate"] == "999912":
                names[c["@regionCode"]] = (c["@name"], parent["@parentRegionCode"], parent["@name"])

    urls, series = [], {}
    for key, code in MUNICIPAL.items():
        series[key], url = values(code, "4", f"{YEAR}FY00")
        urls.append(url)
    series["population"], url = values(POPULATION, "4", f"{YEAR}CY00")
    urls.append(url)
    pref_total, url = values(PREF_TOTAL, "3", f"{YEAR}FY00")
    urls.append(url)
    pref_population, url = values(POPULATION, "3", f"{YEAR}CY00")
    urls.append(url)

    regions = {}
    for code, total in sorted(series["total"].items()):
        if code not in names or code not in series["population"] or code == "13100":
            continue  # 13100 は特別区部の合計で、23区と重なる
        name, pref_code, pref_name = names[code]
        regions[code] = {"name": name, "pref": pref_code, "pref_name": pref_name,
                         **{k: series[k].get(code) for k in list(MUNICIPAL) + ["population"]}}
    out = {
        "source": {
            "provider": "統計ダッシュボード API(総務省統計局)",
            "statistic": "社会・人口統計体系(市町村財政は総務省「地方財政状況調査」)",
            "fiscal_year": YEAR, "unit": "千円(人口は人)",
            "indicators": dict(MUNICIPAL, population=POPULATION, pref_total=PREF_TOTAL),
            "fetched": datetime.date.today().isoformat(), "urls": urls,
        },
        "pref_total": pref_total, "pref_population": pref_population, "regions": regions,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{OUT.name}: {len(regions)}市区町村、{YEAR}年度")


if __name__ == "__main__":
    main()
