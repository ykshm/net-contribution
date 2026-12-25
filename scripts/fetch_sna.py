"""内閣府の国民経済計算(年次推計)から「一般政府の部門別勘定(GFS)」を取得し、
data/raw/sna_gfs.json に保存する。

使い方: python3 scripts/fetch_sna.py

表の構成: 行が取引の種類(GFS の分類コード付き)、列が年度×部門
(中央政府、地方政府、社会保障基金、部門間調整、一般政府)。単位は10億円。
"""
import datetime
import io
import json
import pathlib
import re
import urllib.request

import openpyxl

EDITION = "2025"  # 年次推計の年度。新しい推計が出たらここを変える。
URL = (
    "https://www.esri.cao.go.jp/jp/sna/data/data_list/kakuhou/files/"
    f"{EDITION}/tables/{EDITION}s6_2_jp.xlsx"
)
SHEET = "経常・資本取引"
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw" / "sna_gfs.json"


def main():
    with urllib.request.urlopen(URL, timeout=120) as r:
        raw = r.read()
    ws = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)[SHEET]
    rows = list(ws.iter_rows(values_only=True))

    title = str(rows[0][0]).strip()
    unit = str(rows[1][0]).strip()
    year_row, sector_row = rows[2], rows[3]

    # 部門の見出しは「中央政府」から始まる5列で1年度分。年度の見出しはその5列の
    # どれか1列にだけ入っている(先頭の列とは限らない)ので、5列のまとまりごとに探す。
    columns = []  # (列番号, 年度, 部門)
    starts = [j for j, s in enumerate(sector_row) if j >= 1 and s and str(s).strip() == "中央政府"]
    for k, start in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(sector_row)
        labels = [year_row[j] for j in range(start, end) if j < len(year_row) and year_row[j]]
        if len(labels) != 1:
            raise RuntimeError(f"列{start}〜{end - 1}の年度の見出しが1つに決まらない: {labels}")
        year = int(re.search(r"（(\d{4})）", str(labels[0])).group(1))
        for j in range(start, end):
            if sector_row[j]:
                columns.append((j, year, str(sector_row[j]).strip()))
    years = sorted({y for _, y, _ in columns})
    sectors = []
    for _, _, s in columns:
        if s not in sectors:
            sectors.append(s)

    items, notes = [], []
    for r in rows[4:]:
        label = r[0]
        if label is None:
            continue
        label = str(label).replace("\u3000", " ").strip()
        if label.startswith("（注）") or re.match(r"^[０-９0-9]+．", label):
            notes.append(label)
            continue
        nums = {s: [None] * len(years) for s in sectors}
        has_value = False
        for j, y, s in columns:
            v = r[j] if j < len(r) else None
            if isinstance(v, (int, float)):
                nums[s][years.index(y)] = v
                has_value = True
        m = re.match(r"^(\d+)\s+(.*)$", label)
        code, name = (m.group(1), m.group(2)) if m else (None, label)
        if not has_value and code is None:
            continue  # 見出しだけの行
        items.append({"code": code, "label": name, "values": nums if has_value else None})

    out = {
        "source": {
            "provider": "内閣府 経済社会総合研究所",
            "statistic": f"{EDITION}年度国民経済計算(年次推計)",
            "table": title,
            "sheet": SHEET,
            "unit": unit,
            "fetched": datetime.date.today().isoformat(),
            "url": URL,
            "notes": notes,
        },
        "years": years,
        "sectors": sectors,
        "items": items,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{title} {unit}: {len(items)}項目 {years[0]}〜{years[-1]}年度 部門{sectors} -> {OUT.name}")


if __name__ == "__main__":
    main()
