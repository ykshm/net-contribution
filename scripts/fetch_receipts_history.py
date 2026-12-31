"""受け取りの年ごとの系列(scripts/build_receipts_history.py)に使う元の値を取得し、data/raw/ に保存する。

使い方: python3 scripts/fetch_receipts_history.py

必要なもの: openpyxl(.xlsx)、xlrd(.xls。過去の国民経済計算の表は .xls しかない)

取得するもの:
  1. 統計ダッシュボード API(登録不要)。全国の値だけを保存する。
     - 国民医療費(総額)、一人当たりの医療費
     - 5歳階級別の人口(0〜4歳 … 95〜99歳、100歳以上)
     - 歳出決算総額(都道府県財政、市町村財政)。1993年度以前の延長の検算に使う
  2. 内閣府 国民経済計算の過去の版(1993年度以前の延長と、医療の給付の系列に使う)
     - 2009年度確報(2000年基準・1993SNA)付表6「一般政府の部門別勘定」1980〜2009年度
     - 1998年度確報(1990年基準・1968SNA)付表6「一般政府の部門別経常取引および資本取引」1970〜1998年度
     - 1998年度確報 主要系列表 制度部門別所得支出勘定と資本調達勘定の「一般政府」1955〜1998年度
     - 付表9「一般政府から家計への移転の明細表(社会保障関係)」の3つの版
       (2025年度年次推計 1994〜2025年度、2009年度確報 1980〜2009年度、1998年度確報 1970〜1998年度)

保存するファイル:
  data/raw/dashboard_rh_*.json           統計ダッシュボードの系列(fetch_dashboard.py と同じ形)
  data/raw/sna_gg_history.json           過去の版の一般政府の勘定(表をそのまま数値にしたもの)
  data/raw/sna_social_transfers.json     付表9の3つの版(表をそのまま数値にしたもの)
"""
import datetime
import io
import json
import pathlib
import re
import urllib.parse
import urllib.request

import openpyxl
import xlrd

API = "https://dashboard.e-stat.go.jp/api/1.0/Json/getData"
META = "https://dashboard.e-stat.go.jp/api/1.0/Json/getIndicatorInfo"
ESRI = "https://www.esri.cao.go.jp/jp/sna/data/data_list/kakuhou/files"
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"
TODAY = datetime.date.today().isoformat()

# ファイル名: (系列コード, 周期)。周期は 3=暦年、4=年度。
SERIES = {
    "nme_total": ("1505140000000010010", "4"),                       # 国民医療費(総額)
    "nme_per_capita": ("1505140001000010010", "4"),                  # 一人当たりの医療費
    "local_expenditure_prefectures": ("1302040202000010000", "4"),   # 歳出決算総額(都道府県財政)
    "local_expenditure_municipalities": ("1302050202000010000", "4"),  # 歳出決算総額(市町村財政)
}
# 5歳階級別の人口(暦年、10月1日現在)。1つのファイルにまとめて保存する。
AGE_GROUPS = [(f"{a}～{a + 4}歳", "020101002000001" + f"{(a // 5 + 1) * 10:04d}") for a in range(0, 100, 5)]
AGE_GROUPS.append(("100歳以上", "0201010030000011000"))


def get(url):
    with urllib.request.urlopen(url, timeout=180) as r:
        return r.read()


# --- 統計ダッシュボード -------------------------------------------------------

def fetch_series(code, cycle):
    """全国(地域階層2)の、指定した周期の値を返す。"""
    url = API + "?" + urllib.parse.urlencode({"Lang": "JP", "IndicatorCode": code, "RegionalRank": "2"})
    body = json.loads(get(url))["GET_STATS"]
    if body["RESULT"]["status"] != "0":
        raise RuntimeError(f"{code}: {body['RESULT']['errorMsg']}")
    rows = [o["VALUE"] for o in body["STATISTICAL_DATA"]["DATA_INF"]["DATA_OBJ"]]
    keep = [v for v in rows if v["@regionRank"] == "2" and v["@cycle"] == cycle]
    if not keep:
        raise RuntimeError(f"{code}: 指定の周期に値がない")
    values = sorted(
        ({"time": v["@time"], "region": v["@regionCode"], "value": float(v["$"])}
         for v in keep if v["$"] not in ("", "-", None)),
        key=lambda x: x["time"],
    )
    return url, values


def fetch_meta(code, cycle):
    url = META + "?" + urllib.parse.urlencode({"Lang": "JP", "IndicatorCode": code})
    obj = json.loads(get(url))["GET_META_INDICATOR_INF"]["METADATA_INF"]["CLASS_INF"]["CLASS_OBJ"]
    obj = obj[0] if isinstance(obj, list) else obj
    classes = obj["CLASS"] if isinstance(obj["CLASS"], list) else [obj["CLASS"]]
    detail = obj.get("details", {}).get("detail", [])
    detail = detail if isinstance(detail, list) else [detail]
    return {
        "name": obj["@name"],
        "unit": sorted({c["@unit"] for c in classes if c["cycle"]["@code"] == cycle}),
        "stat_name": sorted({c["@statName"] for c in classes}),
        "definition": [d.get("$", "") for d in detail if d.get("$")],
    }


def source(code, cycle, url, meta):
    return {
        "provider": "統計ダッシュボード(総務省統計局)",
        "indicator_code": code,
        "indicator_name": meta["name"],
        "unit": meta["unit"],
        "stat_name": meta["stat_name"],
        "definition": meta["definition"],
        "cycle": {"3": "暦年", "4": "年度"}[cycle],
        "region": "全国だけを保存",
        "fetched": TODAY,
        "url": url,
    }


def fetch_dashboard():
    for name, (code, cycle) in SERIES.items():
        url, values = fetch_series(code, cycle)
        meta = fetch_meta(code, cycle)
        path = OUT / f"dashboard_rh_{name}.json"
        path.write_text(json.dumps({"source": source(code, cycle, url, meta), "values": values},
                                   ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{name}: {len(values)}件 {values[0]['time']}〜{values[-1]['time']} 単位{meta['unit']} -> {path.name}")

    groups = []
    for label, code in AGE_GROUPS:
        url, values = fetch_series(code, "3")
        meta = fetch_meta(code, "3")
        if meta["unit"] != ["人"]:
            raise RuntimeError(f"{label}: 単位が {meta['unit']}")
        groups.append({
            "label": label,
            "source": source(code, "3", url, meta),
            "values": {v["time"][:4]: v["value"] for v in values},
        })
        print(f"人口 {label}({meta['name']}): {len(values)}件 {values[0]['time']}〜{values[-1]['time']}")
    path = OUT / "dashboard_rh_population_age.json"
    path.write_text(json.dumps({
        "note": "5歳階級別の人口(全国、暦年、10月1日現在)。values は {西暦: 人}。",
        "groups": groups,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"-> {path.name}")


# --- 内閣府 国民経済計算の過去の版 --------------------------------------------

def clean(s):
    return re.sub(r"\s+", " ", str(s).replace("\u3000", " ")).strip()


def num(v):
    """数値はそのまま、'-' や空欄は None にする。"""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    return None


def sheet_rows(url, sheet):
    """Excel の表を、行ごとの値のリストにして返す(.xls と .xlsx の両方)。"""
    raw = get(url)
    if url.endswith(".xlsx"):
        ws = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)[sheet]
        return [list(r) for r in ws.iter_rows(values_only=True)]
    ws = xlrd.open_workbook(file_contents=raw).sheet_by_name(sheet)
    return [[None if c == "" else c for c in ws.row_values(i)] for i in range(ws.nrows)]


def year_of(label):
    m = re.search(r"[（(](\d{4})", str(label))
    return int(m.group(1)) if m else None


def parse_blocks(rows, year_row, head_rows, first_data_row, label_col=0):
    """年度ごとに数列のまとまりが並ぶ表を読む。

    year_row の行に「昭和55年度(1980)」のような見出しが、まとまりの中のどれか1列にある
    (先頭の列とは限らない)。head_rows の行(複数可)をつないだものを列の見出しにする。
    返す値: years、columns(1年度分の列の見出し)、rows [{row, label, values: {列の見出し: [年度ごとの値]}}]、
    corrections(年度の見出しの誤記を直した記録)
    """
    labels = [(j, year_of(c)) for j, c in enumerate(rows[year_row]) if c is not None and year_of(c)]
    if len(labels) < 2:
        raise RuntimeError("年度の見出しが見つからない")
    width = labels[1][0] - labels[0][0]
    first_col = min(j for h in head_rows for j, c in enumerate(rows[h]) if j > label_col and c is not None)
    starts = [first_col + k * width for k in range(len(labels))]
    for (j, _), s in zip(labels, starts):
        if not s <= j < s + width:
            raise RuntimeError(f"年度の見出しの列 {j} が、まとまり {s}〜{s + width - 1} の外にある")
    # 年度は最初の見出しから1ずつ増える。見出しの西暦が合わない場合は、誤記として記録する
    # (2009年度確報の付表9は、昭和63年度の西暦が 1998 と書かれている)。
    years = [labels[0][1] + k for k in range(len(labels))]
    corrections = [f"{clean(rows[year_row][j])} を {y} 年度として読んだ"
                   for (j, got), y in zip(labels, years) if got != y]
    if len(corrections) > 1:
        raise RuntimeError(f"年度の見出しが連続していない: {[y for _, y in labels]}")

    def cell(h, j):
        return clean(rows[h][j]) if j < len(rows[h]) and rows[h][j] is not None else ""

    # 列の見出しは、最初の年度のまとまりから取る。1行目が空の列は、左の列の1行目を引き継ぐ(結合セル)。
    columns, top = [], ""
    for k in range(width):
        j = starts[0] + k
        top = cell(head_rows[0], j) or top
        columns.append(top + "".join(cell(h, j) for h in head_rows[1:]))
    if len(set(columns)) != len(columns):
        raise RuntimeError(f"列の見出しが重複している: {columns}")

    out = []
    for i in range(first_data_row, len(rows)):
        r = rows[i]
        if r[label_col] is None:
            continue
        label = clean(r[label_col])
        if not label or label.startswith("（注") or label.startswith("(注"):
            break
        values = {c: [num(r[s + k]) if s + k < len(r) else None for s in starts] for k, c in enumerate(columns)}
        if all(v is None for vs in values.values() for v in vs):
            continue
        out.append({"row": i + 1, "label": label, "values": values})
    return years, columns, out, corrections


def parse_wide(rows, year_row, first_data_row, label_col=0):
    """1列が1年度の表を読む。year_row の行に西暦の数値が並ぶ。"""
    cols = [(j, int(c)) for j, c in enumerate(rows[year_row]) if isinstance(c, (int, float)) and 1900 < c < 2100]
    years = [y for _, y in cols]
    if years != list(range(years[0], years[0] + len(years))):
        raise RuntimeError(f"年度が連続していない: {years}")
    out = []
    for i in range(first_data_row, len(rows)):
        r = rows[i]
        if r[label_col] is None:
            continue
        label = clean(r[label_col])
        if not label or label.startswith("（注") or label.startswith("(注"):
            break
        values = [num(r[j]) if j < len(r) else None for j, _ in cols]
        if all(v is None for v in values):
            continue
        out.append({"row": i + 1, "label": label, "values": values})
    return years, out


def notes_of(rows, label_col=0):
    out, on = [], False
    for r in rows:
        c = r[label_col] if label_col < len(r) else None
        if c is None:
            continue
        s = clean(c)
        if s.startswith("（注") or s.startswith("(注"):
            on = True
        if on:
            out.append(s)
    return out


def table_source(edition, table, sheet, url, rows):
    return {
        "provider": "内閣府 経済社会総合研究所",
        "statistic": edition,
        "table": table,
        "title": clean(rows[0][0]),
        "sheet": sheet,
        "unit": "10億円",
        "fetched": TODAY,
        "url": url,
    }


def fetch_sna():
    unit_cell = "（単位：１０億円）"

    def check_unit(rows):
        if not any(c is not None and clean(c) == unit_cell for r in rows[:6] for c in r):
            raise RuntimeError("単位が10億円でない")

    # --- 一般政府の部門別の勘定 ---
    gg = {}
    url = f"{ESRI}/h21/tables/21s6_jp.xls"
    rows = sheet_rows(url, "経常・資本取引")
    check_unit(rows)
    years, cols, items, fixes = parse_blocks(rows, 4, [5], 7)
    gg["sector_2000base"] = {
        "source": table_source("2009(平成21)年度国民経済計算確報(2000年基準・1993SNA)", "付表6 一般政府の部門別勘定",
                               "経常・資本取引", url, rows),
        "years": years, "columns": cols, "rows": items, "notes": notes_of(rows),
        "year_label_corrections": fixes,
    }
    print(f"一般政府の部門別勘定(2000年基準): {years[0]}〜{years[-1]}年度 {cols} {len(items)}行")

    url = f"{ESRI}/h10/tables/70s6.xls"
    rows = sheet_rows(url, "経常・資本取引")
    check_unit(rows)
    years, cols, items, fixes = parse_blocks(rows, 4, [5], 7)
    gg["sector_68sna"] = {
        "source": table_source("1998(平成10)年度国民経済計算確報(1990年基準・1968SNA)",
                               "付表6 一般政府の部門別経常取引および資本取引", "経常・資本取引", url, rows),
        "years": years, "columns": cols, "rows": items, "notes": notes_of(rows),
        "year_label_corrections": fixes,
    }
    print(f"一般政府の部門別経常取引および資本取引(1968SNA): {years[0]}〜{years[-1]}年度 {cols} {len(items)}行")

    url = f"{ESRI}/h10/tables/55i3.xls"
    rows = sheet_rows(url, "年度")
    check_unit(rows)
    years, items = parse_wide(rows, 6, 7)
    gg["total_68sna_income"] = {
        "source": table_source("1998(平成10)年度国民経済計算確報(1990年基準・1968SNA)",
                               "制度部門別所得支出勘定 3.一般政府", "年度", url, rows),
        "years": years, "rows": items,
    }
    print(f"一般政府の所得支出勘定(1968SNA): {years[0]}〜{years[-1]}年度 {len(items)}行")

    url = f"{ESRI}/h10/tables/55c3.xls"
    rows = sheet_rows(url, "年度（１）実物")
    check_unit(rows)
    years, items = parse_wide(rows, 6, 7)
    gg["total_68sna_capital"] = {
        "source": table_source("1998(平成10)年度国民経済計算確報(1990年基準・1968SNA)",
                               "制度部門別資本調達勘定 3.一般政府 (1)実物取引", "年度（１）実物", url, rows),
        "years": years, "rows": items,
    }
    print(f"一般政府の資本調達勘定(1968SNA): {years[0]}〜{years[-1]}年度 {len(items)}行")

    path = OUT / "sna_gg_history.json"
    path.write_text(json.dumps({
        "note": "scripts/fetch_receipts_history.py が保存した、国民経済計算の過去の版の一般政府の勘定。"
                "rows の row は元の表の行番号(1始まり)、values は年度の順の値(10億円)。",
        "tables": gg,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"-> {path.name}")

    # --- 一般政府から家計への移転の明細表(社会保障関係) ---
    tr = {}
    url = f"{ESRI}/2025/tables/2025s9_jp.xlsx"
    rows = sheet_rows(url, "明細表")
    check_unit(rows)
    years, cols, items, fixes = parse_blocks(rows, 4, [5, 6], 8)
    tr["2020base"] = {
        "source": table_source("2025年度国民経済計算(年次推計)(2020年基準・2008SNA)",
                               "付表9 一般政府から家計への移転の明細表(社会保障関係)", "明細表", url, rows),
        "years": years, "columns": cols, "rows": items, "notes": notes_of(rows),
        "year_label_corrections": fixes,
    }
    print(f"移転の明細表(2020年基準): {years[0]}〜{years[-1]}年度 {cols} {len(items)}行")

    url = f"{ESRI}/h21/tables/21s9_jp.xls"
    rows = sheet_rows(url, "明細表")
    check_unit(rows)
    years, cols, items, fixes = parse_blocks(rows, 4, [5, 6, 7], 8)
    tr["2000base"] = {
        "source": table_source("2009(平成21)年度国民経済計算確報(2000年基準・1993SNA)",
                               "付表9 一般政府から家計への移転の明細表(社会保障関係)", "明細表", url, rows),
        "years": years, "columns": cols, "rows": items, "notes": notes_of(rows),
        "year_label_corrections": fixes,
    }
    print(f"移転の明細表(2000年基準): {years[0]}〜{years[-1]}年度 {cols} {len(items)}行")

    url = f"{ESRI}/h10/tables/70s9.xls"
    rows = sheet_rows(url, "明細表")
    check_unit(rows)
    years, items = parse_wide(rows, 6, 7)
    tr["68sna"] = {
        "source": table_source("1998(平成10)年度国民経済計算確報(1990年基準・1968SNA)",
                               "付表9 一般政府から家計への移転の明細表(社会保障関係)", "明細表", url, rows),
        "years": years, "rows": items, "notes": notes_of(rows),
    }
    print(f"移転の明細表(1968SNA): {years[0]}〜{years[-1]}年度 {len(items)}行")

    path = OUT / "sna_social_transfers.json"
    path.write_text(json.dumps({
        "note": "scripts/fetch_receipts_history.py が保存した、付表9「一般政府から家計への移転の明細表(社会保障関係)」の3つの版。"
                "rows の row は元の表の行番号(1始まり)、values は年度の順の値(10億円)。",
        "tables": tr,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"-> {path.name}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fetch_dashboard()
    fetch_sna()


if __name__ == "__main__":
    main()
