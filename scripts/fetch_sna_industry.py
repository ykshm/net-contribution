"""内閣府の国民経済計算(年次推計)から「経済活動別の国内総生産・要素所得(名目)」を取得し、
data/raw/sna_industry.json に保存する。

使い方: python3 scripts/fetch_sna_industry.py

表の構成: 1シートが1暦年。行が経済活動(業種)、列が産出額、中間投入、国内総生産、
固定資本減耗、国内純生産、生産・輸入品に課される税(控除)補助金、国内要素所得、
雇用者報酬、営業余剰・混合所得。単位は10億円。
"""
import datetime
import io
import json
import pathlib
import re
import urllib.request

import openpyxl

EDITION = "2025"
URL = (
    "https://www.esri.cao.go.jp/jp/sna/data/data_list/kakuhou/files/"
    f"{EDITION}/tables/{EDITION}s2n_jp.xlsx"
)
COLUMNS = ["output", "intermediate_input", "gdp", "capital_consumption", "net_domestic_product",
           "taxes_less_subsidies", "factor_income", "compensation_of_employees", "operating_surplus_mixed_income"]
OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw" / "sna_industry.json"


def main():
    with urllib.request.urlopen(URL, timeout=120) as r:
        wb = openpyxl.load_workbook(io.BytesIO(r.read()), read_only=True, data_only=True)
    years = {}
    title = None
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        title = title or str(rows[0][0]).strip()
        year = int(re.search(r"\((\d{4})\)", str(rows[3][1])).group(1))
        # 見出しの並びが想定どおりか確かめる
        if "雇用者報酬" not in str(rows[4][8]) or "営業余剰" not in str(rows[4][9]):
            raise RuntimeError(f"{ws.title}: 列の並びが想定と違う")
        table = {}
        for r in rows[7:]:
            label = r[0]
            if not label or not isinstance(r[1], (int, float)):
                continue
            name = re.sub(r"[\s\u3000]", "", str(label))
            name = re.sub(r"^[０-９0-9]+．|^（[０-９0-9]+）", "", name)
            table[name] = [v if isinstance(v, (int, float)) else None for v in r[1:10]]
        years[year] = table
    out = {
        "source": {
            "provider": "内閣府 経済社会総合研究所",
            "statistic": f"{EDITION}年度国民経済計算(年次推計)",
            "table": title + "(名目、暦年)",
            "unit": "10億円",
            "fetched": datetime.date.today().isoformat(),
            "url": URL,
        },
        "columns": COLUMNS,
        "years": {str(y): years[y] for y in sorted(years)},
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{title}: {min(years)}〜{max(years)}年、{len(years[max(years)])}行 -> {OUT.name}")


if __name__ == "__main__":
    main()
