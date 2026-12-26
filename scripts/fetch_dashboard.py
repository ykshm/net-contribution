"""統計ダッシュボード API(登録不要)から系列を取得し、data/raw/ に保存する。

使い方: python3 scripts/fetch_dashboard.py

保存する形式(1系列1ファイル):
  source  取得元、系列コード、系列名、単位、定義の説明、取得日、取得に使った URL
  values  [{time, region, value}]  全国(00000)と都道府県のみ。市区町村は保存しない。
"""
import datetime
import json
import pathlib
import urllib.parse
import urllib.request

API = "https://dashboard.e-stat.go.jp/api/1.0/Json/getData"
META = "https://dashboard.e-stat.go.jp/api/1.0/Json/getIndicatorInfo"
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"

# ファイル名: (系列コード, 周期)。周期は 3=暦年、4=年度。
SERIES = {
    "pref_expenditure_per_capita": ("1302060202000110000", "4"),  # 人口1人当たり歳出決算総額(県・市町村財政合計)
    "population": ("0201010000000010000", "3"),                   # 総人口
    "school_cost_elementary": ("1201400103000010010", "4"),       # 在学者1人当たり学校教育費(小学校)
    "school_cost_junior_high": ("1201400104000010010", "4"),      # 同(中学校)
    "school_cost_high_fulltime": ("1201400105000010010", "4"),    # 同(高等学校・全日制)
    "pupils_elementary_public": ("1201050300020010010", "3"),     # 小学校児童数(公立)
    "pupils_junior_high_public": ("1201050400020010010", "3"),    # 中学校生徒数(公立)
    "pupils_high_public": ("1201050500020010010", "3"),           # 高等学校生徒数(公立)
    "welfare_cost_prefectures": ("1302040202010010034", "4"),     # 生活保護費(都道府県財政)
    "welfare_cost_municipalities": ("1302050202010010034", "4"),  # 生活保護費(市町村財政)
    "university_students_national": ("1201051000010010010", "3"),    # 大学学生数(国立)
    "university_students_private": ("1201051000030010010", "3"),     # 大学学生数(私立)
    "junior_college_students": ("1201050900000010000", "3"),         # 短期大学学生数
    "consumption_propensity_workers": ("0704010230000020010", "3"),  # 二人以上の世帯のうち勤労者世帯 平均消費性向
}


def fetch(code):
    url = API + "?" + urllib.parse.urlencode({"Lang": "JP", "IndicatorCode": code})
    with urllib.request.urlopen(url, timeout=120) as r:
        body = json.load(r)["GET_STATS"]
    if body["RESULT"]["status"] != "0":
        raise RuntimeError(f"{code}: {body['RESULT']['errorMsg']}")
    return url, body["STATISTICAL_DATA"]


def fetch_meta(code, cycle):
    """系列名、単位、定義の説明を取得する。"""
    url = META + "?" + urllib.parse.urlencode({"Lang": "JP", "IndicatorCode": code})
    with urllib.request.urlopen(url, timeout=120) as r:
        obj = json.load(r)["GET_META_INDICATOR_INF"]["METADATA_INF"]["CLASS_INF"]["CLASS_OBJ"]
    obj = obj[0] if isinstance(obj, list) else obj
    classes = obj["CLASS"] if isinstance(obj["CLASS"], list) else [obj["CLASS"]]
    units = sorted({c["@unit"] for c in classes if c["cycle"]["@code"] == cycle})
    detail = obj.get("details", {}).get("detail", [])
    detail = detail if isinstance(detail, list) else [detail]
    return {
        "name": obj["@name"],
        "unit": units,
        "stat_name": sorted({c["@statName"] for c in classes}),
        "definition": [d.get("$", "") for d in detail if d.get("$")],
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    today = datetime.date.today().isoformat()
    for name, (code, cycle) in SERIES.items():
        url, data = fetch(code)
        rows = [o["VALUE"] for o in data["DATA_INF"]["DATA_OBJ"]]
        # 全国(地域階層2)と都道府県(3)の、指定した周期の値だけを残す
        keep = [v for v in rows if v["@regionRank"] in ("2", "3") and v["@cycle"] == cycle]
        if not keep:
            cycles = sorted({(v["@regionRank"], v["@cycle"]) for v in rows})
            raise RuntimeError(f"{name}: 指定の周期に値がない。存在する(階層, 周期): {cycles}")
        values = sorted(
            ({"time": v["@time"], "region": v["@regionCode"], "value": float(v["$"])}
             for v in keep if v["$"] not in ("", "-", None)),
            key=lambda x: (x["time"], x["region"]),
        )
        meta = fetch_meta(code, cycle)
        out = {
            "source": {
                "provider": "統計ダッシュボード(総務省統計局)",
                "indicator_code": code,
                "indicator_name": meta["name"],
                "unit": meta["unit"],
                "stat_name": meta["stat_name"],
                "definition": meta["definition"],
                "cycle": {"3": "暦年", "4": "年度"}[cycle],
                "fetched": today,
                "url": url,
            },
            "values": values,
        }
        path = OUT / f"dashboard_{name}.json"
        path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        times = sorted({v["time"] for v in values})
        print(f"{name}: {len(values)}件 {times[0]}〜{times[-1]} 単位{meta['unit']} -> {path.name}")


if __name__ == "__main__":
    main()
