#!/usr/bin/env python3
"""生命表から、これからの年の計算に使う生存の割合を作る。

入力: data/raw/life_table.json(厚生労働省「令和7年簡易生命表」。男と女)
出力: data/lifetime.json、site/lifetime.js(NC_LIFE)

生存数 lx は、出生10万人当たり、x歳の誕生日に生きている人の数。
x歳の人が y歳(y > x)の誕生日に生きている割合は lx[y] ÷ lx[x]。
性別を指定しない場合の値は、男と女の生存数の平均(出生の男女の比は使わない)。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    raw = json.loads((ROOT / "data/raw/life_table.json").read_text())
    m, f = raw["male"], raw["female"]
    assert m["age"] == f["age"] == list(range(len(m["age"])))
    last = m["age"][-1]
    both = [round((a + b) / 2, 1) for a, b in zip(m["lx"], f["lx"])]
    # 平均余命の検算: ex = Tx ÷ lx
    for s in (m, f):
        for x in (0, 40, 65, 90):
            assert abs(s["Tx"][x] / s["lx"][x] - s["ex"][x]) < 0.01, (x, s["Tx"][x] / s["lx"][x], s["ex"][x])
    out = {
        "description": "これからの年の計算に使う、年齢ごとの生存数(出生10万人当たり)。"
                       "x歳の人がy歳の誕生日に生きている割合は lx[y] ÷ lx[x]。"
                       "both は男と女の生存数の平均で、性別を指定しない場合に使う。",
        "year": 2025,
        "table": "令和7年簡易生命表",
        "source": raw["source"],
        "last_age": last,
        "last_age_note": "最後の年齢(105歳)は「105歳以上」。計算は105歳の年までとする。",
        "lx": {"male": m["lx"], "female": f["lx"], "both": both},
        "ex": {"male": m["ex"], "female": f["ex"],
               "both": [round((a + b) / 2, 2) for a, b in zip(m["ex"], f["ex"])]},
        "both_note": "both の平均余命は、男と女の平均余命の平均。生存数の平均から出した値とは少し違う。表示だけに使う。",
    }
    (ROOT / "data/lifetime.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    js = {"year": out["year"], "table": out["table"], "last": last, "lx": out["lx"], "ex": out["ex"]}
    (ROOT / "site/lifetime.js").write_text(
        "// scripts/build_lifetime.py が作る。手で編集しない。\n(function (root) {\n  root.NC_LIFE = "
        + json.dumps(js, ensure_ascii=False, separators=(",", ":"))
        + ";\n})(typeof window !== 'undefined' ? window : globalThis);\n")
    print("0歳の平均余命 男", m["ex"][0], "女", f["ex"][0], " 65歳 男", m["ex"][65], "女", f["ex"][65])
    print("41歳の人が65、80、90歳に生きている割合(性別なし):",
          [round(both[y] / both[41], 3) for y in (65, 80, 90)])


if __name__ == "__main__":
    main()
