"""内閣府の国民経済計算(年次推計)から、次の2つの表を取得して data/raw/ に保存する。

  1. 一般政府の機能別支出(COFOG)        -> data/raw/sna_cofog.json
  2. 一国経済の所得の発生勘定            -> data/raw/sna_income.json

使い方: python3 scripts/fetch_sna_extra.py

機能別支出は、年次推計の本体より遅れて公表される。2026年12月31日の時点で
2025年度年次推計の分は未公表なので、2024年度年次推計の表を使う。
"""
import datetime
import io
import json
import pathlib
import re
import unicodedata
import urllib.request

import openpyxl

BASE = "https://www.esri.cao.go.jp/jp/sna/data/data_list/kakuhou/files"
COFOG_EDITION = "2024"   # 機能別支出が公表されている最新の年次推計
INCOME_EDITION = "2025"  # 所得の発生勘定
RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"


def workbook(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return openpyxl.load_workbook(io.BytesIO(r.read()), read_only=True, data_only=True)


def clean(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(s))).strip()


def fetch_cofog():
    url = f"{BASE}/{COFOG_EDITION}/tables/{COFOG_EDITION}s7_jp.xlsx"
    wb = workbook(url)
    years, items, columns, title, unit = [], {}, None, None, None
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        title = clean(rows[0][0])
        unit = clean(rows[3][0])
        year = int(re.search(r"\((\d{4})\)", clean(rows[3][1])).group(1))
        # 見出しは3行に分かれている。列ごとに上から順につなぐ。
        head = []
        for j in range(1, 10):
            head.append("".join(clean(rows[i][j]) for i in (4, 5, 6) if rows[i][j] is not None))
        if columns is None:
            columns = head
        elif head != columns:
            raise RuntimeError(f"{year}年度の列の見出しが他の年度と違う: {head}")
        years.append(year)
        for r in rows[8:]:
            if r[0] is None or not isinstance(r[1], (int, float)):
                continue
            label = clean(r[0])
            m = re.match(r"^(\d+)\.(\d+)\s*(.*)$", label) or re.match(r"^(\d+)\.()(\D.*)$", label)
            if m:
                code = m.group(1) + ("." + m.group(2) if m.group(2) else "")
                name = m.group(3).replace(" ", "")
            elif label.replace(" ", "") == "合計":
                code, name = "total", "合計"
            else:
                continue
            item = items.setdefault(code, {"code": code, "label": name, "values": {}})
            item["values"][str(year)] = [r[j] for j in range(1, 10)]
    out = {
        "source": {
            "provider": "内閣府 経済社会総合研究所",
            "statistic": f"{COFOG_EDITION}年度国民経済計算(年次推計)",
            "table": title, "unit": unit, "url": url,
            "fetched": datetime.date.today().isoformat(),
            "note": "一般政府(中央政府、地方政府、社会保障基金を合わせたもの)の支出。利子の支払いは含まれない。",
        },
        "years": sorted(years), "columns": columns, "items": list(items.values()),
    }
    path = RAW / "sna_cofog.json"
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{title} {unit}: {len(items)}項目 {min(years)}〜{max(years)}年度 列{columns} -> {path.name}")


def fetch_income():
    url = f"{BASE}/{INCOME_EDITION}/tables/{INCOME_EDITION}i11_jp.xlsx"
    ws = workbook(url)["年度"]
    rows = list(ws.iter_rows(values_only=True))
    title = clean(rows[0][0]) + " " + clean(rows[1][0])
    unit = clean(rows[3][0])
    year_row = rows[6]
    cols = [(j, int(v)) for j, v in enumerate(year_row) if v is not None and re.fullmatch(r"\d{4}", str(v))]
    items = []
    for r in rows[7:]:
        if r[0] is None:
            continue
        values = [r[j] for j, _ in cols]
        if not any(isinstance(v, (int, float)) for v in values):
            continue
        items.append({"label": clean(r[0]), "values": [float(v) if v is not None else None for v in values]})
    out = {
        "source": {
            "provider": "内閣府 経済社会総合研究所",
            "statistic": f"{INCOME_EDITION}年度国民経済計算(年次推計)",
            "table": title, "sheet": "年度", "unit": unit, "url": url,
            "fetched": datetime.date.today().isoformat(),
        },
        "years": [y for _, y in cols], "items": items,
    }
    path = RAW / "sna_income.json"
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{title} {unit}: {len(items)}項目 {cols[0][1]}〜{cols[-1][1]}年度 -> {path.name}")


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    fetch_cofog()
    fetch_income()
