"""data/raw/dashboard_school_municipal.json から、市区町村ごとの
「公立小学校の児童1人当たり経費」「公立中学校の生徒1人当たり経費」を作る。
単年度だと校舎の建設の年に値が極端になるので、2018〜2022年度の5年度分を合算する。

使い方: python3 scripts/build_school_municipal.py
出力: data/school_municipal.json(説明つき)と site/school.js(計算ツールが読む)

計算(小学校の場合。中学校も同じ)。まず年ごとに次を作る:
  公立の児童数(推計) = 市区町村の小学生 × 公立の割合 + 義務教育学校前期課程の児童数
    市区町村の小学生は国公私立の合計しかない。都道府県の「合計 − 公立」(国立と私立の児童数)を、
    県内の市と区に小学生の数に比例して配って引く。町と村には国立・私立の学校がないものとして、そのまま使う。
  公立の教員数(推計) = 市区町村の小学校教員数 × 同じ公立の割合 + 義務教育学校の教員数のうち前期課程の分(学級数で分ける)
  市区町村が払う分 = 市区町村の小学校費
  都道府県が払う分 = 都道府県の小学校費 ÷ 県内の公立の教員数(政令指定都市を除く) × その市区町村の公立の教員数
    政令指定都市は教職員の給与を市が払っている(2017年度から)ので、都道府県の分を配らない。
次に年をまたいで合計する:
  調整前の1人当たり経費 = (市区町村が払う分の合計 + 都道府県が払う分の合計) ÷ 公立の児童数の合計
  指数 = 調整前の1人当たり経費 ÷ その全国の加重平均(重みは公立の児童数の合計)
  1人当たり経費 = data/public.json の全国平均(地方教育費調査の在学者1人当たり学校教育費) × 指数
  公立の児童数の合計が0、または市区町村の小学校費の合計が0の市区町村は、都道府県内の平均の指数を入れる。
年がそろわない場合:
  ある年に、市区町村の小学校費か児童数の値がない市区町村は、その年を除いて合計する(2018年10月に市になった那珂川市)。
  義務教育学校の系列は2018年がない。義務教育学校が2019年にある市区町村は、2018年を除いて合計する。
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
STAGES = [("elementary", "es", "first", "小学校"), ("junior_high", "jh", "second", "中学校")]
CHECK = [("37387", "香川県綾川町"), ("37341", "香川県三木町"), ("13112", "東京都世田谷区"),
         ("07364", "福島県檜枝岐村"), ("36208", "徳島県三好市")]
K = 1000  # 千円 -> 円


def main():
    raw = json.loads((ROOT / "data/raw/dashboard_school_municipal.json").read_text(encoding="utf-8"))
    M, P = raw["municipal"], raw["prefectural"]
    regions = json.loads((ROOT / "data/raw/dashboard_municipal.json").read_text(encoding="utf-8"))["regions"]
    public = json.loads((ROOT / "data/public.json").read_text(encoding="utf-8"))["school"]
    years = [str(y) for y in raw["source"]["fiscal_years"]]
    last = years[-1]
    name = {c: r["name"] for c, r in regions.items()}  # 13100(特別区部の合計)と政令指定都市の区は入っていない
    codes = sorted(name)
    pref_of = lambda c: c[:2] + "000"  # 親の地域が都道府県でないものがあるので、コードから決める
    prefs = sorted({pref_of(c) for c in codes})
    by_pref = {p: [c for c in codes if pref_of(c) == p] for p in prefs}

    # 政令指定都市: 児童数の系列に区のコード(市のコード+1〜29)があり、その区が財政の地域一覧にない市
    wards_of = lambda c: [w for i in range(1, 30) if (w := f"{int(c) + i:05d}") in M["es_pupils"][last] and w not in name]
    designated = [c for c in codes if wards_of(c)]
    if len(designated) != 20:
        raise RuntimeError(f"政令指定都市が20市にならない: {[name[c] for c in designated]}")
    skip = {"13100"} | {w for c in designated for w in wards_of(c)}  # 特別区部の合計と、政令指定都市の区
    # 町と村。今の地域一覧にない古いコード(2018年の那珂川町 40305)は、下3桁が300以上なら町村
    is_town = lambda c: name[c][-1] in "町村" if c in name else int(c[2:]) >= 300

    # 義務教育学校の系列がない年(2018年)は、系列がある最初の年に義務教育学校がある市区町村を除く
    gk_years = [y for y in years if all(y in M[k] for k in ("gk_teachers", "gk_pupils_first", "gk_pupils_second"))]
    has_gk = {c for c in codes if any(M[k][gk_years[0]].get(c, 0) > 0 for k in ("gk_teachers", "gk_pupils_first", "gk_pupils_second"))}

    result = {c: {"name": name[c], "pref": pref_of(c)} for c in codes}
    site, summary, national = {c: [] for c in codes}, {}, {}
    for stage, s, half, label in STAGES:
        pupils_sum, teachers_sum = dict.fromkeys(codes, 0.0), dict.fromkeys(codes, 0.0)
        muni_sum, pref_sum = dict.fromkeys(codes, 0.0), dict.fromkeys(codes, 0.0)
        used = {c: [] for c in codes}
        for y in years:
            T, Kt, cost = M[f"{s}_pupils"][y], M[f"{s}_teachers"][y], M[f"{s}_cost"][y]
            gk = y in gk_years
            g = lambda key, c: M[key][y].get(c, 0.0) if gk else 0.0
            units = [c for c in T if c not in skip]  # その年の市区町村(古いコードを含む)
            pupils, teachers = {}, {}
            for p in prefs:
                mine = [c for c in units if pref_of(c) == p]
                other = sum(T[c] for c in mine) - P[f"{s}_pupils_public"][y][p]  # 国立と私立の児童生徒数
                city = sum(T[c] for c in mine if not is_town(c))
                if other < 0 or other >= city:
                    raise RuntimeError(f"{y} {p} {label}: 公立の児童生徒数が市区町村の合計と合わない")
                for c in mine:
                    f = 1.0 if is_town(c) else 1 - other / city  # 県内の市と区の、公立の割合
                    # 義務教育学校の教員数を、前期課程と後期課程の学級数(なければ児童生徒数)で分ける
                    a, b = g("gk_classes_first", c), g("gk_classes_second", c)
                    if a + b == 0:
                        a, b = g("gk_pupils_first", c), g("gk_pupils_second", c)
                    part = (a if half == "first" else b) / (a + b) if a + b else 0.0
                    pupils[c] = T[c] * f + g(f"gk_pupils_{half}", c)
                    teachers[c] = Kt.get(c, 0.0) * f + g("gk_teachers", c) * part
                # 検算: 取得した値から作った県の1人当たり経費が、統計ダッシュボードの系列と一致する
                v = (P[f"{s}_cost"][y][p] + P[f"{s}_cost_municipal"][y][p]) / P[f"{s}_pupils_public"][y][p]
                if abs(v - P[f"{s}_cost_per_pupil"][y][p]) > 0.06:
                    raise RuntimeError(f"{y} {p} {label}: 1人当たり経費が統計ダッシュボードの値と合わない")
                # 都道府県が払う分(教職員の給与が主)を、政令指定都市を除く市区町村に公立の教員数で配る
                rate = P[f"{s}_cost"][y][p] / sum(teachers[c] for c in mine if c not in designated)
                for c in mine:
                    if c not in name or c not in cost or (not gk and c in has_gk):
                        continue  # その年は合計に入れない
                    used[c].append(int(y))
                    pupils_sum[c] += pupils[c]
                    teachers_sum[c] += teachers[c]
                    muni_sum[c] += cost[c] * K
                    pref_sum[c] += 0.0 if c in designated else rate * teachers[c] * K

        before = {c: (muni_sum[c] + pref_sum[c]) / pupils_sum[c] for c in codes if pupils_sum[c] > 0 and muni_sum[c] > 0}
        weight = sum(pupils_sum[c] for c in before)
        mean = sum(before[c] * pupils_sum[c] for c in before) / weight
        target = public[stage]["per_pupil_yen"]
        index = {c: v / mean for c, v in before.items()}
        pref_index = {}
        for p in prefs:
            ok = [c for c in by_pref[p] if c in index]
            pref_index[p] = sum(index[c] * pupils_sum[c] for c in ok) / sum(pupils_sum[c] for c in ok)
        filled = [c for c in codes if c not in index]
        yen = {c: round(target * index.get(c, pref_index[pref_of(c)])) for c in codes}

        check = sum(yen[c] * pupils_sum[c] for c in before) / weight
        if abs(check - target) > 1:
            raise RuntimeError(f"{label}: 加重平均 {check:.1f} が全国平均 {target} と一致しない")
        national[stage] = target
        for c in codes:
            result[c][stage] = {
                "per_pupil_yen": yen[c], "index": round(yen[c] / target, 4), "filled_with_pref_average": c in filled,
                "years": used[c], "public_pupils_sum": round(pupils_sum[c], 1), "public_teachers_sum": round(teachers_sum[c], 1),
                "municipal_yen_sum": round(muni_sum[c]), "prefectural_yen_sum": round(pref_sum[c]),
                "schools": int(M[f"{s}_schools"][last].get(c, 0)), "compulsory_schools": int(M["gk_schools"][last].get(c, 0)),
            }
            site[c].append(yen[c])
        partial = {c: used[c] for c in codes if len(used[c]) != len(years)}
        summary[stage] = {
            "national_per_pupil_yen": target, "weighted_mean_yen": round(check, 2), "public_pupils_sum": round(weight),
            "before_adjustment_mean_yen": round(mean), "adjustment": round(target / mean, 4),
            "filled_with_pref_average": {c: name[c] for c in filled},
            "not_all_years": {c: {"name": name[c], "years": v} for c, v in partial.items()},
        }

        # 検算の出力
        order = sorted(index, key=index.get)
        n = len(order)
        median = (index[order[(n - 1) // 2]] + index[order[n // 2]]) / 2
        show = lambda c: f"{name[c]}({c}) {index[c]:.2f}倍 {yen[c]:,}円 児童生徒{pupils_sum[c] / len(used[c]):.0f}人/年"
        print(f"■ {label}  全国平均 {target:,}円、加重平均 {check:,.2f}円(差 {check - target:+.2f}円)、公立の児童生徒数の合計 {weight:,.0f}人・年")
        print(f"  調整前の加重平均 {mean:,.0f}円、かけた倍率 {target / mean:.4f}、値のある市区町村 {n}、県の平均を入れた市区町村 {len(filled)}、"
              f"{len(years)}年そろわない市区町村 {len(partial)}")
        print(f"  指数: 最小 {index[order[0]]:.3f}、中央値 {median:.3f}、最大 {index[order[-1]]:.3f}")
        print("  上位5: " + " / ".join(show(c) for c in order[:-6:-1]))
        print("  下位5: " + " / ".join(show(c) for c in order[:5]))
        print("  県の平均を入れた市区町村: " + "、".join(name[c] for c in filled))
        for c, full in CHECK:
            r = result[c][stage]
            print(f"  {full}({c}): {r['per_pupil_yen']:,}円、指数 {r['index']:.3f}、使った年 {r['years'][0]}〜{r['years'][-1]}({len(r['years'])}年)、"
                  f"公立の児童生徒 {pupils_sum[c] / len(used[c]):.0f}人/年、教員 {teachers_sum[c] / len(used[c]):.0f}人/年、"
                  f"市区町村 {muni_sum[c] / pupils_sum[c]:,.0f}円/人 + 都道府県 {pref_sum[c] / pupils_sum[c]:,.0f}円/人(調整前)")

    period = f"{years[0]}-{years[-1]}"
    out = {
        "note": "scripts/build_school_municipal.py が作る。手で編集しない。",
        "fiscal_years": period,
        "definition": {
            "per_pupil_yen": "data/public.json の全国平均(地方教育費調査の在学者1人当たり学校教育費)× index。",
            "index": "調整前の1人当たり経費 ÷ その全国の加重平均(重みは public_pupils_sum)。"
                     "調整前の1人当たり経費 = (municipal_yen_sum + prefectural_yen_sum) ÷ public_pupils_sum。",
            "years": "合計に入れた年度。市区町村の学校費か児童生徒数の値がない年と、義務教育学校の系列がない年(2018年)に"
                     "義務教育学校がある(2019年の値で判断)市区町村のその年は、入れていない。",
            "public_pupils_sum": "公立の児童生徒数の推計の、years の合計。市区町村の値は国公私立の合計しかないので、年ごとに、都道府県の「合計 − 公立」を"
                                 "県内の市と区に児童生徒数に比例して配って引いた(町と村には国立・私立の学校がないものとした)。"
                                 "義務教育学校は前期課程を小学校、後期課程を中学校に入れ、すべて公立として数えた。",
            "public_teachers_sum": "市区町村の教員数(国公私立の合計)に同じ公立の割合をかけた値の、years の合計。義務教育学校の教員は学級数で前期と後期に分けた。",
            "municipal_yen_sum": "市区町村の普通会計の小学校費・中学校費(建設費を含む)の、years の合計。"
                                 "一部事務組合や広域連合が学校を運営している場合、その経費は構成市区町村の値に負担金の分しか入らない。",
            "prefectural_yen_sum": "年ごとに、都道府県の小学校費・中学校費を、政令指定都市を除く県内の市区町村に公立の教員数に比例して配った額の、years の合計。"
                                   "政令指定都市は教職員の給与を市が払っているので 0。",
            "filled_with_pref_average": "public_pupils_sum が0、または municipal_yen_sum が0の市区町村。都道府県内の平均の指数(重みは public_pupils_sum)を入れた。",
            "schools": f"{last}年の学校数(国公私立の合計)。compulsory_schools は義務教育学校の数。",
        },
        "designated_cities": {c: name[c] for c in designated},
        "summary": summary, "regions": result, "source": raw["source"],
    }
    (ROOT / "data/school_municipal.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    js = {"year": period, "national": national, "muni": site}
    text = ("// scripts/build_school_municipal.py が作る。手で編集しない。\n(function (root) {\n  root.NC_SCHOOL = "
            + json.dumps(js, ensure_ascii=False, separators=(",", ":")) + ";\n})(typeof window !== 'undefined' ? window : globalThis);\n")
    (ROOT / "site/school.js").write_text(text, encoding="utf-8")
    print(f"{len(codes)}市区町村、{period}年度、site/school.js {len(text) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
