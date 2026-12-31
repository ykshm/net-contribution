"""統計ダッシュボード API から、市区町村ごとの小学校費・中学校費、児童生徒数、教員数、学校数と、
都道府県の小学校費・中学校費、公立の児童生徒数を、2018〜2022年度の5年分取得し、
data/raw/dashboard_school_municipal.json に保存する。登録は不要。

使い方: python3 scripts/fetch_school_municipal.py

出典は社会・人口統計体系(財政は総務省「地方財政状況調査」、児童生徒数などは文部科学省「学校基本調査」)。
市区町村の児童生徒数、教員数、学校数は国立・公立・私立の合計しかない(公立だけの系列は都道府県まで)。
政令指定都市の区は、児童生徒数などには値があり、財政には値がない。13100 は特別区部の合計。
ある年の値がない系列(義務教育学校の系列は2018年がない)は、その年を飛ばし、取得できた年を years_used に書く。
取得した値はそのまま保存し、どの地域を使うかは scripts/build_school_municipal.py が決める。
"""
import datetime
import json
import pathlib
import time
import urllib.parse
import urllib.request

API = "https://dashboard.e-stat.go.jp/api/1.0/Json/"
YEARS = [2018, 2019, 2020, 2021, 2022]  # 5年度分を合算する(単年度だと校舎の建設の年に値が極端になる)
LATEST = YEARS[-1:]
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw" / "dashboard_school_municipal.json"

# 市区町村(RegionalRank=4)の系列: 名前 -> (系列コード, 系列名, FY=年度/CY=暦年, 取得する年)
MUNICIPAL = {
    "es_cost": ("1302050202010010111", "小学校費(市町村財政)", "FY", YEARS),            # 千円
    "jh_cost": ("1302050202010010112", "中学校費(市町村財政)", "FY", YEARS),            # 千円
    "es_pupils": ("1201050300000010000", "小学生(国公私立の合計)", "CY", YEARS),
    "jh_pupils": ("1201050400000010000", "中学生(国公私立の合計)", "CY", YEARS),
    "es_teachers": ("1201040300000010000", "小学校教員数(国公私立の合計)", "CY", YEARS),
    "jh_teachers": ("1201040400000010000", "中学校教員数(国公私立の合計)", "CY", YEARS),
    "gk_teachers": ("1201041500000010000", "義務教育学校教員数", "CY", YEARS),
    "gk_pupils_first": ("1201051500000010010", "義務教育学校前期課程児童数", "CY", YEARS),
    "gk_pupils_second": ("1201051500000010020", "義務教育学校後期課程生徒数", "CY", YEARS),
    "gk_classes_first": ("1201031500000010010", "義務教育学校前期課程学級数", "CY", YEARS),
    "gk_classes_second": ("1201031500000010020", "義務教育学校後期課程学級数", "CY", YEARS),
    # 学校数は計算に使わない(説明用)。最新の年だけ取得する
    "es_schools": ("1201010300000010000", "小学校数(国公私立の合計)", "CY", LATEST),
    "jh_schools": ("1201010400000010000", "中学校数(国公私立の合計)", "CY", LATEST),
    "gk_schools": ("1201011500000010000", "義務教育学校数", "CY", LATEST),
}
# 都道府県(RegionalRank=3)の系列
PREFECTURAL = {
    "es_cost": ("1302040202010010111", "小学校費(都道府県財政)", "FY", YEARS),          # 千円
    "jh_cost": ("1302040202010010112", "中学校費(都道府県財政)", "FY", YEARS),          # 千円
    "es_pupils_public": ("1201050300020010010", "小学校児童数(公立)", "CY", YEARS),
    "jh_pupils_public": ("1201050400020010010", "中学校生徒数(公立)", "CY", YEARS),
    # 以下は検算用
    "es_cost_municipal": ("1302050202010010111", "小学校費(市町村財政)の都道府県計", "FY", YEARS),
    "jh_cost_municipal": ("1302050202010010112", "中学校費(市町村財政)の都道府県計", "FY", YEARS),
    "es_cost_per_pupil": ("1302060202010110111", "児童1人当たり公立小学校費(県・市町村財政合計)", "FY", YEARS),  # 千円
    "jh_cost_per_pupil": ("1302060202010110112", "生徒1人当たり公立中学校費(県・市町村財政合計)", "FY", YEARS),  # 千円
}


def call(endpoint, **params):
    url = API + endpoint + "?" + urllib.parse.urlencode(dict(Lang="JP", **params))
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=300) as r:
                return json.load(r), url
        except OSError:
            if attempt == 2:
                raise
            time.sleep(5)


def values(code, rank, when):
    """1系列、1時点の全地域の値。その時点の値がなければ None を返す。"""
    data, url = call("getData", IndicatorCode=code, RegionalRank=rank, Time=when)
    stats = data["GET_STATS"]
    if stats["RESULT"]["status"] == "1":  # 正常に終了したが、該当データがない
        return None, url
    if stats["RESULT"]["status"] != "0":
        raise RuntimeError(f"{code} {when}: {stats['RESULT']['errorMsg']}")
    objs = stats["STATISTICAL_DATA"]["DATA_INF"]["DATA_OBJ"]
    out = {}
    for o in objs if isinstance(objs, list) else [objs]:
        v = o["VALUE"]
        try:
            x = float(v["$"])
        except ValueError:
            continue  # 「-」は値がないことを示す
        out[v["@regionCode"]] = int(x) if x.is_integer() else x
    return out, url


def fetch(series, rank, urls):
    out, used = {}, {}
    for key, (code, _, cycle, years) in series.items():
        out[key], used[key] = {}, []
        for year in years:
            got, url = values(code, rank, f"{year}{cycle}00")
            if got is None:
                continue
            if rank == "3" and len(got) != 47:
                raise RuntimeError(f"{key} {year}: 都道府県の値が47件そろっていない")
            out[key][str(year)] = got
            used[key].append(year)
            urls.append(url)
    return out, used


def main():
    urls = []
    municipal, used_m = fetch(MUNICIPAL, "4", urls)
    prefectural, used_p = fetch(PREFECTURAL, "3", urls)
    out = {
        "source": {
            "provider": "統計ダッシュボード API(総務省統計局)",
            "statistic": "社会・人口統計体系(財政は総務省「地方財政状況調査」、児童生徒数・教員数・学校数は文部科学省「学校基本調査」)",
            "fiscal_years": YEARS,
            "unit": "費用は千円。児童生徒数と教員数は人、学校数は校、学級数は学級(各年の5月1日現在)",
            "note": "municipal と prefectural は 系列 -> 年 -> 地域コード -> 値。"
                    "市区町村の児童生徒数、教員数、学校数は国立・公立・私立の合計。公立だけの系列は都道府県までしかない。"
                    "政令指定都市の区と特別区部の合計(13100)も、返ってきたまま入っている。「-」(値なし)は入れていない。"
                    "値がなかった年は飛ばした(years_used が取得できた年)。",
            "indicators": {
                "municipal": {k: {"code": c, "name": n, "cycle": y} for k, (c, n, y, _) in MUNICIPAL.items()},
                "prefectural": {k: {"code": c, "name": n, "cycle": y} for k, (c, n, y, _) in PREFECTURAL.items()},
            },
            "years_used": {"municipal": used_m, "prefectural": used_p},
            "fetched": datetime.date.today().isoformat(), "urls": urls,
        },
        "municipal": municipal, "prefectural": prefectural,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{OUT.name}: {YEARS[0]}〜{YEARS[-1]}年度")
    for label, series, used in (("市区町村", MUNICIPAL, used_m), ("都道府県", PREFECTURAL, used_p)):
        for key, years in used.items():
            skipped = [y for y in series[key][3] if y not in years]
            print(f"  {label} {series[key][1]}: {years}" + (f"  値がなかった年 {skipped}" if skipped else ""))


if __name__ == "__main__":
    main()
