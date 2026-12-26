"""e-Stat API から統計表の一覧、分類の定義、数値を取得する。

使い方: ESTAT_APP_ID=... python3 scripts/fetch_estat.py

アプリケーションIDは環境変数 ESTAT_APP_ID から読む。ファイルにも標準出力にも書かない。
保存するURLとエラーの文面からは、アプリケーションIDを必ず取り除く。

取得する内容は scripts/estat_jobs.json に書く。ジョブの種類:
  list  統計表の一覧を検索する        -> data/raw/estat/list_<name>.json
  meta  統計表の分類の定義を取得する  -> data/raw/estat/meta_<statsDataId>.json
  data  統計表の数値を取得する        -> data/raw/estat/<name>.json
"""
import datetime
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://api.e-stat.go.jp/rest/3.0/app/json/"
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "estat"
JOBS = ROOT / "scripts" / "estat_jobs.json"
TODAY = datetime.date.today().isoformat()


def as_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def text(x):
    """{"@code":..,"$":..} の形でも、文字列でも、表示用の文字列を返す。"""
    if isinstance(x, dict):
        return x.get("$", "")
    return "" if x is None else str(x)


def call(endpoint, params):
    """APIを呼ぶ。返り値は (アプリケーションIDを除いたURL, 応答のJSON)。"""
    app_id = os.environ.get("ESTAT_APP_ID", "").strip()
    if not app_id:
        sys.exit("環境変数 ESTAT_APP_ID が設定されていない")
    public_url = BASE + endpoint + "?" + urllib.parse.urlencode(params)
    url = BASE + endpoint + "?" + urllib.parse.urlencode({"appId": app_id, **params})
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                return public_url, json.load(r)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            # 例外の文面にURLが入ることがあるので、種類だけを残す
            last = type(e).__name__ + (f" {e.code}" if isinstance(e, urllib.error.HTTPError) else "")
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"取得に失敗した: {public_url} ({last})")


def check(result, public_url):
    if str(result.get("STATUS")) not in ("0", "1"):  # 1 は「該当データなし」
        raise RuntimeError(f"APIのエラー: {result.get('ERROR_MSG')} ({public_url})")
    return str(result.get("STATUS"))


def job_list(job):
    url, body = call("getStatsList", job["params"])
    root = body["GET_STATS_LIST"]
    status = check(root["RESULT"], url)
    tables = []
    if status == "0":
        for t in as_list(root["DATALIST_INF"].get("TABLE_INF")):
            spec = t.get("STATISTICS_NAME_SPEC", {}) or {}
            tables.append({
                "id": t.get("@id"),
                "stat": text(t.get("STAT_NAME")),
                "statistics_name": text(t.get("STATISTICS_NAME")),
                "category": " / ".join(
                    text(spec.get(k)) for k in
                    ("TABULATION_CATEGORY", "TABULATION_SUB_CATEGORY1", "TABULATION_SUB_CATEGORY2",
                     "TABULATION_SUB_CATEGORY3") if spec.get(k)),
                "title": text(t.get("TITLE")),
                "cycle": text(t.get("CYCLE")),
                "survey_date": text(t.get("SURVEY_DATE")),
                "open_date": text(t.get("OPEN_DATE")),
                "total": t.get("OVERALL_TOTAL_NUMBER"),
                "updated": text(t.get("UPDATED_DATE")),
            })
    out = {"source": {"provider": "e-Stat API getStatsList", "fetched": TODAY, "url": url},
           "count": len(tables), "tables": tables}
    path = OUT / f"list_{job['name']}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"list {job['name']}: {len(tables)}表 -> {path.name}")


def parse_classes(class_inf):
    classes = {}
    for obj in as_list(class_inf.get("CLASS_OBJ")):
        classes[obj["@id"]] = {
            "name": obj.get("@name"),
            "items": [{k.lstrip("@"): v for k, v in c.items()} for c in as_list(obj.get("CLASS"))],
        }
    return classes


def job_meta(job):
    sid = job["id"]
    url, body = call("getMetaInfo", {"statsDataId": sid})
    root = body["GET_META_INFO"]
    check(root["RESULT"], url)
    info = root["METADATA_INF"]
    t = info["TABLE_INF"]
    out = {
        "source": {"provider": "e-Stat API getMetaInfo", "fetched": TODAY, "url": url},
        "table": {"id": sid, "stat": text(t.get("STAT_NAME")), "statistics_name": text(t.get("STATISTICS_NAME")),
                  "title": text(t.get("TITLE")), "survey_date": text(t.get("SURVEY_DATE")),
                  "total": t.get("OVERALL_TOTAL_NUMBER"), "updated": text(t.get("UPDATED_DATE"))},
        "classes": parse_classes(info["CLASS_INF"]),
    }
    path = OUT / f"meta_{sid}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    sizes = {k: len(v["items"]) for k, v in out["classes"].items()}
    print(f"meta {sid}: {out['table']['title'][:40]} 分類{sizes} -> {path.name}")


def job_data(job):
    sid = job["id"]
    params = {"statsDataId": sid, "metaGetFlg": "Y", "cntGetFlg": "N", "limit": 100000, **job.get("params", {})}
    values, classes, table, first_url, columns = [], None, None, None, None
    start = None
    while True:
        p = dict(params)
        if start:
            p["startPosition"] = start
        url, body = call("getStatsData", p)
        first_url = first_url or url
        root = body["GET_STATS_DATA"]
        status = check(root["RESULT"], url)
        if status != "0":
            break
        sd = root["STATISTICAL_DATA"]
        if classes is None:
            classes = parse_classes(sd["CLASS_INF"])
            t = sd["TABLE_INF"]
            table = {"id": sid, "stat": text(t.get("STAT_NAME")), "statistics_name": text(t.get("STATISTICS_NAME")),
                     "title": text(t.get("TITLE")), "survey_date": text(t.get("SURVEY_DATE")),
                     "updated": text(t.get("UPDATED_DATE"))}
        for v in as_list(sd["DATA_INF"].get("VALUE")):
            if columns is None:
                columns = [k.lstrip("@") for k in v if k != "$"] + ["value"]
            row = [v.get("@" + c) for c in columns[:-1]] + [v.get("$")]
            values.append(row)
        start = sd["RESULT_INF"].get("NEXT_KEY")
        if not start:
            break
    # 数値は「列名の一覧」と「行の一覧」に分けて保存する(ファイルを小さくするため)
    out = {"source": {"provider": "e-Stat API getStatsData", "fetched": TODAY, "url": first_url},
           "table": table, "classes": classes, "columns": columns, "rows": values}
    path = OUT / f"{job['name']}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"data {job['name']}: {len(values)}件 -> {path.name}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = json.loads(JOBS.read_text(encoding="utf-8"))
    handlers = {"list": job_list, "meta": job_meta, "data": job_data}
    failed = 0
    for job in jobs:
        try:
            handlers[job["type"]](job)
        except Exception as e:  # 1件の失敗で残りを止めない
            failed += 1
            print(f"失敗 {job}: {e}")
    if failed:
        sys.exit(f"{failed}件のジョブが失敗した")


if __name__ == "__main__":
    main()
