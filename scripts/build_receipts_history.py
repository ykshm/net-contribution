"""受け取りの側の、年ごとの系列を作る。

使い方: python3 scripts/build_receipts_history.py
        (元の値がなければ、先に python3 scripts/fetch_receipts_history.py)

作るもの:
  data/receipts_history.json   説明、出典、年度ごとの値、欠けている年の扱い、検算
  site/receipts_history.js     計算ツールが読む小さい形(root.NC_RECEIPTS)

額はすべて名目(その年度の額)。物価の調整はしていない。年度の値を、同じ西暦の年の値として並べる。

系列(定義は scripts/build_public.py と docs/method.md の 3.5、3.6、6.4、6.5、7.2 に合わせる):
  1. 国の「個人に切り分けられない支出」の人口1人当たりの額
  2. 自治体の「個人に切り分けられない支出」の人口1人当たりの全国平均
  3. 都道府県の指数(全国平均に対する比)
  4. 公立の小学校、中学校、高校(全日制)の在学者1人当たりの経費
  5. 大学の学生1人当たりの公費(年ごとの値は取れないので作らない。記録だけ)
  6. 医療の給付の水準の比(2023年度 = 1)
  7. 1993年度以前の延長(国民経済計算の過去の版の比でつなぐ)
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"

SNA_FIRST, SNA_LAST = 1994, 2025     # 一般政府の部門別勘定(GFS)がある年度
LOCAL_FIRST, LOCAL_LAST = 1975, 2022  # 統計ダッシュボードの学校の経費、生活保護費、都道府県別の歳出がある年度
LINK_2000, LINK_68, LINK_GG = 1994, 1980, 1970  # 過去の版につなぐ年度
EXT_FIRST = 1955                     # 延長できる最初の年度
MEDICAL_BASE = 2023                  # 年齢階級別の医療費がある年度(data/medical.json)
BILLION = 1_000_000_000              # 国民経済計算の表の単位は10億円

PREFS = ["北海道", "青森県", "岩手県", "宮城県", "秋田県", "山形県", "福島県", "茨城県", "栃木県", "群馬県",
         "埼玉県", "千葉県", "東京都", "神奈川県", "新潟県", "富山県", "石川県", "福井県", "山梨県", "長野県",
         "岐阜県", "静岡県", "愛知県", "三重県", "滋賀県", "京都府", "大阪府", "兵庫県", "奈良県", "和歌山県",
         "鳥取県", "島根県", "岡山県", "広島県", "山口県", "徳島県", "香川県", "愛媛県", "高知県", "福岡県",
         "佐賀県", "長崎県", "熊本県", "大分県", "宮崎県", "鹿児島県", "沖縄県"]
PREF_CODES = [f"{i:02d}000" for i in range(1, 48)]
NATIONAL = "00000"
SECTORS = {"central": "中央政府", "local": "地方政府"}


def load(name):
    return json.loads((RAW / name).read_text(encoding="utf-8"))


def dashboard(name, expected_unit):
    """統計ダッシュボードの系列を {西暦: {地域コード: 値}} にして返す。単位を確かめる。"""
    d = load(f"dashboard_{name}.json")
    if d["source"]["unit"] != [expected_unit]:
        raise RuntimeError(f"{name}: 単位が {d['source']['unit']}(想定は {expected_unit})")
    out = {}
    for v in d["values"]:
        out.setdefault(int(v["time"][:4]), {})[v["region"]] = v["value"]
    return out, d["source"]


def national(series):
    return {y: v[NATIONAL] for y, v in series.items() if NATIONAL in v}


def pick(table, label, row=None):
    """表の行を、見出し(と行番号)で1つに決めて返す。"""
    hits = [r for r in table["rows"] if r["label"] == label and (row is None or r["row"] == row)]
    if len(hits) != 1:
        raise RuntimeError(f"{table['source']['table']}: 「{label}」の行が {len(hits)} 個ある")
    return hits[0]["values"]


def zero(v):
    return 0.0 if v is None else v


# --- 直接支払った額(3.5) -----------------------------------------------------

def direct_gfs(sna):
    """GFS(2020年基準): 支出(2) + 非金融資産の純取得(31) − その他の一般政府に対する交付金(263)。10億円。"""
    items = {i["code"]: i for i in sna["items"] if i["code"]}
    out = {}
    for key, sector in SECTORS.items():
        out[key] = {y: items["2"]["values"][sector][k] + items["31"]["values"][sector][k]
                    - items["263"]["values"][sector][k] for k, y in enumerate(sna["years"])}
    other_capital = dict(zip(sna["years"], items["2822"]["values"]["中央政府"]))
    return out, other_capital


def direct_2000base(t):
    """2000年基準・1993SNA の部門別勘定で、直接支払った額に当たる額を組み立てる。10億円。

    補助金 + 財産所得(支払) + 現物社会移転以外の社会給付 + その他の経常移転(支払) − 一般政府内の経常移転
    + 最終消費支出 − 固定資本減耗 + 総固定資本形成 + 在庫品増加 + 土地の購入(純)
    + 資本移転(支払) − 他の一般政府部門に対する資本移転
    """
    plus = [pick(t, "２．（控除）補助金（支払）"), pick(t, "５．財産所得（支払）"),
            pick(t, "１２．現物社会移転以外の社会給付（支払）(注２)"), pick(t, "１３．その他の経常移転（支払）"),
            pick(t, "１７．最終消費支出"), pick(t, "２２．総固定資本形成"), pick(t, "２４．在庫品増加"),
            pick(t, "２５．土地の購入（純）"), pick(t, "２０．（控除）資本移転（支払）")]
    minus = [pick(t, "（２）一般政府内の経常移転", row=50), pick(t, "２３．（控除）固定資本減耗"),
             pick(t, "（１）他の一般政府部門に対するもの")]
    return {key: {y: sum(p[s][k] for p in plus) - sum(m[s][k] for m in minus) for k, y in enumerate(t["years"])}
            for key, s in SECTORS.items()}


def direct_68sna(t):
    """1968SNA の部門別の表で、直接支払った額に当たる額を組み立てる。10億円。

    経常支払 − 他の一般政府部門への経常移転 − 固定資本減耗 + 総固定資本形成 + 土地の購入(純)
    − その他の資本移転(純)。資本移転は受取と支払の差額しかないので、差額を使う。
    """
    cur, intra, cfc = pick(t, "22. 経常支払"), pick(t, "19. 他の一般政府部門への経常移転"), pick(t, "24. 固定資本減耗")
    gfcf, land, cap = pick(t, "28. 総固定資本形成"), pick(t, "29. 土地の購入（純）"), pick(t, "26. その他の資本移転（純）")
    out = {key: {y: cur[s][k] - intra[s][k] - cfc[s][k] + gfcf[s][k] + land[s][k] - cap[s][k]
                 for k, y in enumerate(t["years"])} for key, s in list(SECTORS.items()) + [("total", "合計")]}
    return out


def direct_gg_total(inc, cap):
    """1968SNA の一般政府全体(部門の別なし)。10億円。2つの額を返す。

    全体: 支払の合計 − 貯蓄 − 固定資本減耗 + 総固定資本形成 + 土地の購入(純) − 資本移転(純)
    社会保障給付を除く額: 全体 − 社会保障給付。社会保障給付は社会保障基金が払うので、これを引くと、
    国と自治体の直接支払った額の合計に近い額になる。
    """
    if inc["years"] != cap["years"]:
        raise RuntimeError("所得支出勘定と資本調達勘定の年度が合わない")
    pay, saving, ss = pick(inc, "支 払"), pick(inc, "10. 貯 蓄"), pick(inc, "5. 社会保障給付")
    gfcf, land = pick(cap, "1. 総固定資本形成"), pick(cap, "2. 土地の購入（純）")
    cfc, tr = pick(cap, "5. 固定資本減耗"), pick(cap, "6. 資本移転（純）")
    total = {y: pay[k] - saving[k] - cfc[k] + gfcf[k] + land[k] - tr[k] for k, y in enumerate(inc["years"])}
    return total, {y: total[y] - ss[k] for k, y in enumerate(inc["years"])}


def extend(level, b2000, c68, gg):
    """1994年度の額に、過去の版の比を順にかけて、1955年度まで延ばす。返す値: {年度: (額, 方法)}。"""
    out = {y: (level[y], "gfs") for y in range(SNA_FIRST, SNA_LAST + 1)}
    for y in range(LINK_68, LINK_2000):
        out[y] = (level[LINK_2000] * b2000[y] / b2000[LINK_2000], "sna2000")
    for y in range(LINK_GG, LINK_68):
        out[y] = (out[LINK_68][0] * c68[y] / c68[LINK_68], "sna1968")
    for y in range(EXT_FIRST, LINK_GG):
        out[y] = (out[LINK_GG][0] * gg[y] / gg[LINK_GG], "sna1968_total")
    return out


# --- 医療 ---------------------------------------------------------------------

MEDICAL_ROWS_NEW = ["（ａ）健康保険", "（ａ）疾病給付", "（２）国民健康保険", "（３）後期高齢者医療",
                    "（５）組合管掌健康保険", "(６) 全国健康保険協会"]
MEDICAL_ROWS_NEW_SHORT = [26, 29, 32]   # 共済組合の短期経理(国家公務員、地方公務員、その他)
MEDICAL_ROWS_68 = ["ａ 健康・日雇健康保険", "ａ 疾病給付", "(2) 国民健康保険", "(3) 老人保健医療", "(5) 組合管掌健康保険"]
MEDICAL_ROWS_68_SHORT = [29, 32, 36, 39]  # 共済組合の短期(国家公務員、地方公務員、旧公共企業体、その他)


def medical_in_kind(t, columns):
    """付表9から、医療保険の現物の給付(10億円)を年度ごとに合計する。労災、介護、子ども・子育て、基金は入れない。"""
    rows = [pick(t, label) for label in MEDICAL_ROWS_NEW] + [pick(t, "（ａ）短期経理", row=r) for r in MEDICAL_ROWS_NEW_SHORT]
    return {y: sum(zero(r[c][k]) for r in rows for c in columns) for k, y in enumerate(t["years"])}


def medical_68sna(t):
    """1968SNA の付表9は現物と現金の別がないので、医療保険の制度の給付の合計(10億円)を使う。"""
    rows = [pick(t, label) for label in MEDICAL_ROWS_68] + [pick(t, "ａ 短期", row=r) for r in MEDICAL_ROWS_68_SHORT]
    return {y: sum(zero(r[k]) for r in rows) for k, y in enumerate(t["years"])}


def expected_per_capita(age_file, pop, profile):
    """各年の年齢構成に、2023年度の年齢階級別の1人当たり国民医療費を当てたときの、人口1人当たりの額。

    0〜79歳は5歳階級の人口(1980年から毎年、それより前は国勢調査の年)。80歳以上は、国勢調査の年だけ
    5歳階級がある。その間の年は、80歳以上の人口(総人口 − 0〜79歳の人口)を、前後の国勢調査の年の
    構成比(80〜84歳、85〜89歳、90歳以上)を直線でつないだ比で分ける。
    返す値: {年: 額}、方法の記録 {年: "census" | "split80"}
    """
    groups = {g["label"]: {int(y): v for y, v in g["values"].items()} for g in age_file["groups"]}
    young = [f"{a}～{a + 4}歳" for a in range(0, 80, 5)]
    old = {"80～84歳": ["80～84歳"], "85～89歳": ["85～89歳"], "90歳以上": ["90～94歳", "95～99歳", "100歳以上"]}
    for label in young + list(old):
        if label not in profile:
            raise RuntimeError(f"data/medical.json に {label} がない")

    census = sorted(y for y in groups["80～84歳"] if all(y in groups[g] for g in young))
    share = {}
    for y in census:
        tot = {k: sum(groups[g][y] for g in gs) for k, gs in old.items()}
        s = sum(tot.values())
        share[y] = {k: v / s for k, v in tot.items()}

    out, how = {}, {}
    for y in sorted(pop):
        if not all(y in groups[g] for g in young):
            continue
        base = sum(groups[g][y] * profile[g] for g in young)
        n_young = sum(groups[g][y] for g in young)
        if y in share:
            n_old = {k: sum(groups[g][y] for g in gs) for k, gs in old.items()}
            n = n_young + sum(n_old.values())   # 年齢不詳を除いた人口で割る
            how[y] = "census"
        else:
            lo = max((c for c in census if c < y), default=None)
            hi = min((c for c in census if c > y), default=None)
            if lo is None or hi is None:
                continue
            w = (y - lo) / (hi - lo)
            n80 = pop[y] - n_young
            n_old = {k: n80 * ((1 - w) * share[lo][k] + w * share[hi][k]) for k in old}
            n = pop[y]
            how[y] = "split80"
        out[y] = (base + sum(n_old[k] * profile[k] for k in old)) / n
    return out, how


def interpolate(known, years):
    """known にない年を、前後の年の値を直線でつないで埋める。外側は埋めない。"""
    out, ks = {}, sorted(known)
    for y in years:
        if y in known:
            out[y] = known[y]
            continue
        lo = max((k for k in ks if k < y), default=None)
        hi = min((k for k in ks if k > y), default=None)
        if lo is not None and hi is not None:
            out[y] = known[lo] + (known[hi] - known[lo]) * (y - lo) / (hi - lo)
    return out


def yoy_flags(name, series, limit=0.30):
    """前年比が ±30% を超える年を一覧にする。"""
    out = []
    for y in sorted(series):
        if y - 1 in series and series[y - 1]:
            r = series[y] / series[y - 1] - 1
            if abs(r) > limit:
                out.append({"series": name, "year": y, "change": round(r, 4)})
    return out


def spans(pairs):
    """[(年, 方法)] を、方法が同じ連続した年の範囲にまとめる。"""
    out = []
    for y, m in sorted(pairs):
        if out and out[-1][2] == m and out[-1][1] == y - 1:
            out[-1][1] = y
        else:
            out.append([y, y, m])
    return out


def main():
    sources, missing, checks = [], [], {}
    public = json.loads((ROOT / "data" / "public.json").read_text(encoding="utf-8"))
    params = json.loads((ROOT / "data" / "params" / "2026.json").read_text(encoding="utf-8"))["education"]

    # --- 人口 -----------------------------------------------------------------
    pop_all, src = dashboard("population", "人")
    pop = national(pop_all)
    sources.append(src)

    # --- 直接支払った額 -------------------------------------------------------
    sna = load("sna_gfs.json")
    if sna["years"] != list(range(SNA_FIRST, SNA_LAST + 1)):
        raise RuntimeError(f"GFS の年度が想定と違う: {sna['years'][0]}〜{sna['years'][-1]}")
    gfs, other_capital = direct_gfs(sna)
    old = load("sna_gg_history.json")["tables"]
    b2000 = direct_2000base(old["sector_2000base"])
    c68 = direct_68sna(old["sector_68sna"])
    gg_all, gg = direct_gg_total(old["total_68sna_income"], old["total_68sna_capital"])
    sources += [sna["source"]] + [old[k]["source"] for k in
                                  ("sector_2000base", "sector_68sna", "total_68sna_income", "total_68sna_capital")]
    # 1968SNA の部門の合計と、一般政府全体の勘定から組み立てた額は一致するはず
    gap = max(abs(c68["total"][y] - gg_all[y]) for y in c68["total"])
    if gap > 1.0:
        raise RuntimeError(f"1968SNA の部門の合計と一般政府全体の額が {gap} 合わない")
    direct = {k: extend(gfs[k], b2000[k], c68[k], gg) for k in SECTORS}

    # 版の重なる年度で、過去の版の額 ÷ 新しい版の額 がどのくらい安定しているか
    checks["overlap_ratio"] = {
        "note": "過去の版から組み立てた額 ÷ つなぐ先の版の額。比が年によらず一定に近ければ、比でつなぐ方法が使える。",
        "sna2000_over_gfs": {k: {str(y): round(b2000[k][y] / gfs[k][y], 4) for y in range(1994, 2010)} for k in SECTORS},
        "sna1968_over_sna2000": {k: {str(y): round(c68[k][y] / b2000[k][y], 4) for y in range(1980, 1999)} for k in SECTORS},
        "sna1968_total_minus_sector_sum_max_billion_yen": round(gap, 2),
        "sna1968_central_plus_local_over_total_excl_social_security": {
            str(y): round((c68["central"][y] + c68["local"][y]) / gg[y], 4) for y in range(1970, 1999)},
    }

    # --- 国(3.6): 大学の分を、最新年度の割合で引く ---------------------------
    university_total = params["national_university_grant_yen"] + params["private_university_subsidy_yen"]
    university_share = university_total / (gfs["central"][SNA_LAST] * BILLION)
    central = {}
    for y in range(EXT_FIRST, SNA_LAST + 1):
        d, method = direct["central"][y]
        d *= BILLION
        pool = d * (1 - university_share)
        central[y] = {
            "direct_spending_yen": round(d),
            "university_deduction_yen": round(d * university_share),
            "common_cost_total_yen": round(pool),
            "population": round(pop[y]),
            "per_capita_yen": round(pool / pop[y]),
            "method": method,
        }

    # --- 学校の経費、生活保護費 ----------------------------------------------
    school_keys = [("elementary", "school_cost_elementary", "pupils_elementary_public"),
                   ("junior_high", "school_cost_junior_high", "pupils_junior_high_public"),
                   ("high", "school_cost_high_fulltime", "pupils_high_public")]
    school, school_total = {}, {}
    for key, cost_name, pupils_name in school_keys:
        cost, s1 = dashboard(cost_name, "円")
        pupils, s2 = dashboard(pupils_name, "人")
        sources += [s1, s2]
        cost, pupils = national(cost), national(pupils)
        years = sorted(cost)
        if years != list(range(LOCAL_FIRST, LOCAL_LAST + 1)):
            raise RuntimeError(f"{cost_name}: 年度が {years[0]}〜{years[-1]}({len(years)}件)")
        for y in years:
            school.setdefault(y, {})[key] = {"per_pupil_yen": round(cost[y]), "public_pupils": round(pupils[y])}
            school_total[y] = school_total.get(y, 0.0) + cost[y] * pupils[y]
    w1, s1 = dashboard("welfare_cost_prefectures", "千円")
    w2, s2 = dashboard("welfare_cost_municipalities", "千円")
    sources += [s1, s2]
    w1, w2 = national(w1), national(w2)
    welfare_total = {y: (w1[y] + w2[y]) * 1000 for y in range(LOCAL_FIRST, LOCAL_LAST + 1)}

    # --- 自治体(3.6) ----------------------------------------------------------
    local = {}
    first_share = None
    for y in range(LOCAL_FIRST, SNA_LAST + 1):
        d, method = direct["local"][y]
        d *= BILLION
        yy = min(y, LOCAL_LAST)   # 2023年度からは、2022年度の学校の経費と生活保護費(名目の額)を引く(build_public.py と同じ)
        s, w = school_total[yy], welfare_total[yy]
        if y == LOCAL_FIRST:
            first_share = (s + w) / d
        pool = d - s - w
        local[y] = {
            "direct_spending_yen": round(d), "school_total_yen": round(s), "welfare_total_yen": round(w),
            "deduction_year": yy, "common_cost_total_yen": round(pool), "population": round(pop[y]),
            "per_capita_yen": round(pool / pop[y]), "method": method + ("" if y == yy else "+deduct2022"),
        }
    for y in range(EXT_FIRST, LOCAL_FIRST):
        # 1974年度以前は学校の経費と生活保護費の系列がないので、1975年度の割合で引く
        d, method = direct["local"][y]
        d *= BILLION
        pool = d * (1 - first_share)
        local[y] = {
            "direct_spending_yen": round(d), "school_total_yen": None, "welfare_total_yen": None,
            "deduction_year": None, "deduction_share": round(first_share, 6),
            "common_cost_total_yen": round(pool), "population": round(pop[y]),
            "per_capita_yen": round(pool / pop[y]), "method": method + "+share1975",
        }
    local = dict(sorted(local.items()))

    # 検算: 自治体の延長を、統計ダッシュボードの歳出決算総額(都道府県 + 市町村)の伸びと比べる
    e1, s1 = dashboard("rh_local_expenditure_prefectures", "千円")
    e2, s2 = dashboard("rh_local_expenditure_municipalities", "千円")
    sources += [s1, s2]
    e1, e2 = national(e1), national(e2)
    settle = {y: e1[y] + e2[y] for y in e1 if y in e2}
    checks["local_extension_vs_settlement"] = {
        "note": "1994年度 = 1 としたときの、延長した自治体の直接支払った額と、歳出決算総額(都道府県財政 + 市町村財政。"
                "両者の間の移転の重複を含む)の比較。",
        "years": {str(y): {"extended": round(direct["local"][y][0] / direct["local"][1994][0], 4),
                           "settlement": round(settle[y] / settle[1994], 4)} for y in range(1975, 1994)},
    }

    # --- 都道府県の指数(6.4) --------------------------------------------------
    exp, src = dashboard("pref_expenditure_per_capita", "千円")
    sources.append(src)
    pref_years = sorted(exp)
    if pref_years != list(range(LOCAL_FIRST, LOCAL_LAST + 1)):
        raise RuntimeError(f"都道府県別の歳出: 年度が {pref_years[0]}〜{pref_years[-1]}")
    pref_index = {}
    for y in pref_years:
        weighted = sum(exp[y][c] * pop_all[y][c] for c in PREF_CODES) / sum(pop_all[y][c] for c in PREF_CODES)
        pref_index[y] = [round(exp[y][c] / weighted, 4) for c in PREF_CODES]

    # --- 医療(7.2) ------------------------------------------------------------
    medical_json = json.loads((ROOT / "data" / "medical.json").read_text(encoding="utf-8"))
    if medical_json["fiscal_year"] != MEDICAL_BASE:
        raise RuntimeError("data/medical.json の年度が想定と違う")
    nme, src_nme = dashboard("rh_nme_total", "億円")
    nme_pc_published, src_pc = dashboard("rh_nme_per_capita", "千円")
    sources += [src_nme, src_pc]
    nme = {y: v * 1e8 for y, v in national(nme).items()}
    nme[MEDICAL_BASE] = medical_json["totals_oku_yen"]["all"] * 1e8   # 2023年度は年齢階級別の表の総額
    nme_pc = {y: v / pop[y] for y, v in nme.items()}
    # 公表されている1人当たりの額(千円単位)と合うか。公表の額は公表の時点の人口で割ってあり、ここでは
    # 国勢調査の後に改定された人口(統計ダッシュボードの総人口)で割るので、少しずれる。
    diffs = {y: nme_pc[y] / 1000 - v for y, v in national(nme_pc_published).items()}
    worst = max(abs(d) / (nme_pc[y] / 1000) for y, d in diffs.items())
    if worst > 0.006:
        raise RuntimeError(f"国民医療費 ÷ 総人口 が、公表の1人当たりの額と {worst:.2%} ずれている")
    checks["nme_per_capita_vs_published"] = {
        "note": "国民医療費(総額)÷ 総人口 − 統計ダッシュボードの「一人当たりの医療費」(千円)。ずれは人口の改定による。",
        "max_relative_diff": round(worst, 5),
        "diff_thousand_yen": {str(y): round(d, 2) for y, d in sorted(diffs.items())},
    }

    tr = load("sna_social_transfers.json")["tables"]
    sources += [tr[k]["source"] for k in ("2020base", "2000base", "68sna")]
    m_new = medical_in_kind(tr["2020base"], ["現物社会移転 （市場産出の購入）"])
    m_2000 = medical_in_kind(tr["2000base"], ["現物社会移転払い戻しによる社会保障給付", "現物社会移転その他の現物社会保障給付"])
    m_68 = medical_68sna(tr["68sna"])
    benefit, benefit_method = {}, {}
    for y in range(SNA_FIRST, SNA_LAST + 1):
        benefit[y], benefit_method[y] = m_new[y], "sna2020"
    for y in range(LINK_68, LINK_2000):
        benefit[y], benefit_method[y] = benefit[LINK_2000] * m_2000[y] / m_2000[LINK_2000], "sna2000"
    for y in range(LINK_GG, LINK_68):
        benefit[y], benefit_method[y] = benefit[LINK_68] * m_68[y] / m_68[LINK_68], "sna1968"
    benefit_pc = {y: v * BILLION / pop[y] for y, v in benefit.items()}
    med_years = sorted(benefit)

    ratio_nme = {y: nme_pc[y] / nme_pc[MEDICAL_BASE] for y in nme_pc}            # 観測値がある年度だけ
    ratio_benefit = {y: benefit_pc[y] / benefit_pc[MEDICAL_BASE] for y in med_years}
    # 国民医療費の値がない年度は、保険の給付の比に、(国民医療費の比 ÷ 保険の給付の比)をかけて埋める。
    # この係数は、値がある年度の間は直線でつなぎ、最初の年度より前と最後の年度より後は端の値で固定する。
    factor_known = {y: ratio_nme[y] / ratio_benefit[y] for y in ratio_nme}
    factor = interpolate(factor_known, med_years)
    first_obs, last_obs = min(factor_known), max(factor_known)
    ratio, ratio_method = {}, {}
    for y in med_years:
        if y in ratio_nme:
            ratio[y], ratio_method[y] = ratio_nme[y], "nme"
        else:
            f = factor.get(y, factor_known[first_obs] if y < first_obs else factor_known[last_obs])
            ratio[y] = ratio_benefit[y] * f
            ratio_method[y] = "benefit*factor" if first_obs < y < last_obs else "benefit*edge_factor"

    profile = {k: v["per_capita_yen"] for k, v in medical_json["by_age"].items()}
    age_file = load("dashboard_rh_population_age.json")
    sources += [{"provider": "統計ダッシュボード(総務省統計局)", "indicator_name": "5歳階級別の人口(21系列)",
                 "indicator_code": [g["source"]["indicator_code"] for g in age_file["groups"]],
                 "unit": ["人"], "fetched": age_file["groups"][0]["source"]["fetched"]}]
    expected, expected_method = expected_per_capita(age_file, pop, profile)
    expected_all = interpolate(expected, med_years)   # 1971〜74、1976〜79年は、前後の年を直線でつなぐ
    for y in med_years:
        if y not in expected:
            expected_method[y] = "interpolated"
    age_adj = {y: ratio[y] * expected_all[MEDICAL_BASE] / expected_all[y] for y in med_years}
    benefit_adj = {y: ratio_benefit[y] * expected_all[MEDICAL_BASE] / expected_all[y] for y in med_years}
    checks["medical"] = {
        "nme_per_capita_2023_yen": round(nme_pc[MEDICAL_BASE]),
        "expected_per_capita_2023_yen": round(expected_all[MEDICAL_BASE]),
        "expected_note": "年齢階級別の1人当たり国民医療費(2023年度)× 年齢階級別の人口 ÷ 人口。上の額とほぼ一致すれば、年齢構成の当て方が正しい。",
        "sna_medical_in_kind_2023_yen": round(benefit[MEDICAL_BASE] * BILLION),
        "nme_insurance_benefit_2023_yen": round((medical_json["totals_oku_yen"]["insurance_benefit"]
                                                + medical_json["totals_oku_yen"]["late_elderly_benefit"]) * 1e8),
        "factor_observed": {str(y): round(v, 4) for y, v in sorted(factor_known.items())},
    }

    # --- 大学(5.6): 年ごとの値は作らない ---------------------------------------
    missing.append({
        "series": "university",
        "status": "作っていない",
        "reason": "国立大学法人運営費交付金と私立大学等経常費補助の年ごとの予算額は、統計ダッシュボードにも内閣府の国民経済計算にもない。"
                  "学生数の系列(大学学生数(国立)1201051000010010010、大学学生数(私立)1201051000030010010、"
                  "短期大学学生数 1201050900000010000。1975年から)はあるが、額がないので学生1人当たりの公費は出せない。",
        "fallback": "計算の側で、現在の額(data/public.json の university)を使い続ける。",
    })

    # --- 欠けている年の記録 ---------------------------------------------------
    missing += [
        {"series": "central、local", "years": f"{EXT_FIRST - 1}年度以前",
         "status": "取れなかった",
         "reason": "一般政府の勘定は、内閣府が公開している最も古い版(1998年度確報、1968SNA)でも1955年度からしかない。統計ダッシュボードには、"
                   "国の一般会計の歳出は2013年度から、地方の歳出決算総額は1975年度から、国内総生産は1980年度からしかない。",
         "fallback": f"計算の側で、{EXT_FIRST}年度の額を物価だけで直した額(実質で固定)を使う。"},
        {"series": "すべて", "years": f"{SNA_LAST + 1}年度", "status": "系列がない",
         "reason": f"国民経済計算の年次推計は{SNA_LAST}年度が最新。",
         "fallback": f"計算の側で、現在の値(data/public.json。国と自治体の1人当たりの額は{SNA_LAST}年度の値と同じ)を使う。"},
        {"series": "central、local", "years": f"{EXT_FIRST}〜{SNA_FIRST - 1}年度",
         "status": "比で延ばした値(GFS の値ではない)",
         "reason": "GFS(2020年基準)は1994年度から。1980〜1993年度は2000年基準・1993SNAの部門別勘定、1970〜1979年度は1968SNAの部門別の表、"
                   "1955〜1969年度は1968SNAの一般政府全体から社会保障給付を除いた額(国と自治体に同じ比)から、直接支払った額に当たる額を組み立て、つなぐ年度"
                   f"({LINK_2000}、{LINK_68}、{LINK_GG}年度)の比で1994年度の額につないだ。"},
        {"series": "central", "years": "全年度", "status": "近似",
         "reason": "大学の分(国立大学法人運営費交付金 + 私立大学等経常費補助)の年ごとの額がないので、"
                   f"最新年度の割合({university_share:.6f} = 大学の分 ÷ 2025年度の国が直接支払った額)を各年度に当てて引いた。"},
        {"series": "local", "years": f"{LOCAL_LAST + 1}〜{SNA_LAST}年度", "status": "近似",
         "reason": f"学校の経費と生活保護費は{LOCAL_LAST}年度が最新。{LOCAL_LAST}年度の名目の額をそのまま引いた(data/public.json と同じ扱い)。"},
        {"series": "local", "years": f"{EXT_FIRST}〜{LOCAL_FIRST - 1}年度", "status": "近似",
         "reason": f"学校の経費と生活保護費の系列は{LOCAL_FIRST}年度から。{LOCAL_FIRST}年度の割合"
                   f"((学校の経費 + 生活保護費)÷ 直接支払った額 = {first_share:.6f})を当てて引いた。"},
        {"series": "pref_index", "years": f"{LOCAL_FIRST - 1}年度以前、{LOCAL_LAST + 1}年度以後", "status": "取れなかった",
         "reason": f"人口1人当たり歳出決算総額(県・市町村財政合計)は{LOCAL_FIRST}〜{LOCAL_LAST}年度だけ。",
         "fallback": f"計算の側で、{LOCAL_FIRST}年度より前は{LOCAL_FIRST}年度の指数、{LOCAL_LAST}年度より後は{LOCAL_LAST}年度の指数を使う。"},
        {"series": "school", "years": f"{LOCAL_FIRST - 1}年度以前、{LOCAL_LAST + 1}年度以後", "status": "取れなかった",
         "reason": f"在学者1人当たり学校教育費は{LOCAL_FIRST}〜{LOCAL_LAST}年度だけ。",
         "fallback": f"計算の側で、{LOCAL_LAST}年度より後は{LOCAL_LAST}年度の額(名目)を使う(data/public.json と同じ)。"
                     f"{LOCAL_FIRST}年度より前は、{LOCAL_FIRST}年度の額を物価だけで直した額を使う。"},
        {"series": "medical", "years": "1999〜2022年度のうち国民医療費の値がない年度、1998年度以前、2024〜2025年度",
         "status": "保険の給付の系列で埋めた値",
         "reason": "統計ダッシュボードの国民医療費(総額)は1999、2002、2005、2008、2011、2014〜2022年度だけ。"
                   "ない年度は、国民経済計算の付表9の医療保険の現物の給付(人口1人当たり)の比で埋めた。"},
        {"series": "medical", "years": f"{LINK_GG - 1}年度以前", "status": "取れなかった",
         "reason": "付表9は1970年度からしかない。",
         "fallback": f"計算の側で、{LINK_GG}年度の比を使う(物価の調整は別)。国民皆保険は1961年度からなので、それより前の年には当てはまらない。"},
    ]

    # --- 検算 -----------------------------------------------------------------
    latest = {
        "central_per_capita_yen": [central[SNA_LAST]["per_capita_yen"], public["central"]["common_cost_per_capita_yen"]],
        "central_common_cost_total_yen": [central[SNA_LAST]["common_cost_total_yen"], public["central"]["common_cost_total_yen"]],
        "local_per_capita_yen": [local[SNA_LAST]["per_capita_yen"], public["local"]["common_cost_per_capita_national_yen"]],
        "local_common_cost_total_yen": [local[SNA_LAST]["common_cost_total_yen"], public["local"]["common_cost_total_yen"]],
        "school_total_yen": [local[SNA_LAST]["school_total_yen"], public["local"]["school_total_yen"]],
        "welfare_total_yen": [local[SNA_LAST]["welfare_total_yen"], public["local"]["welfare_total_yen"]],
    }
    for key, _, _ in school_keys:
        latest[f"school_{key}_per_pupil_yen"] = [school[LOCAL_LAST][key]["per_pupil_yen"], public["school"][key]["per_pupil_yen"]]
    pref_diff = [c for c, v in zip(PREF_CODES, pref_index[LOCAL_LAST]) if v != public["local"]["by_pref"][c]["index"]]
    bad = [k for k, (a, b) in latest.items() if a != b]
    if bad or pref_diff:
        raise RuntimeError(f"data/public.json と一致しない: {bad} {pref_diff}")
    if public["years"]["local_detail_fiscal_year"] != LOCAL_LAST or public["years"]["sna_fiscal_year"] != SNA_LAST:
        raise RuntimeError("data/public.json の年度が想定と違う")
    checks["latest_vs_public_json"] = {
        "result": "すべて一致",
        "values": {k: {"this": a, "public_json": b} for k, (a, b) in latest.items()},
        "pref_index": f"{LOCAL_LAST}年度の47都道府県の指数がすべて一致",
    }

    flags = []
    flags += yoy_flags("central.per_capita_yen", {y: v["per_capita_yen"] for y, v in central.items()})
    flags += yoy_flags("local.per_capita_yen", {y: v["per_capita_yen"] for y, v in local.items()})
    for key, _, _ in school_keys:
        flags += yoy_flags(f"school.{key}", {y: v[key]["per_pupil_yen"] for y, v in school.items()})
    flags += yoy_flags("medical.ratio", ratio)
    flags += yoy_flags("medical.ratio_age_adjusted", age_adj)
    for i, (code, name) in enumerate(zip(PREF_CODES, PREFS)):
        flags += yoy_flags(f"pref_index.{code}({name})", {y: v[i] for y, v in pref_index.items()})
    cpi = national(dashboard("history_cpi_total", "")[0])
    items = {i["code"]: i for i in sna["items"] if i["code"]}

    def gfs_item(code, sector, y):
        return items[code]["values"][sector][sna["years"].index(y)] / 1000   # 兆円

    covid = ("「2821 他に分類されない経常移転」({s})が2019年度 {a:.1f}兆円から2020年度 {b:.1f}兆円に増えた。"
             "新型コロナウイルス感染症への対策の給付金の時期に当たる(内訳は確かめていない)。")
    inflation = (f"消費者物価指数(総合)は1973年から1974年に{cpi[1974] / cpi[1973] - 1:.1%}上がった。"
                 "名目の額なので、物価と賃金の上昇がそのまま出る。")
    causes = {
        ("central.per_capita_yen", 1974): inflation,
        ("central.per_capita_yen", 1998): "日本国有鉄道清算事業団と国有林野事業特別会計の債務を一般会計が承継した額(約27兆円)が、"
                                          "資本移転(支払)に入っている(2009年度確報 付表6の注5)。GFS の「2822 他に分類されない資本移転」(中央政府)は"
                                          f"1997年度 {other_capital[1997] / 1000:.1f}兆円、1998年度 {other_capital[1998] / 1000:.1f}兆円、"
                                          f"1999年度 {other_capital[1999] / 1000:.1f}兆円。",
        ("central.per_capita_yen", 1999): "前年度(1998年度)の債務承継の反動。",
        ("central.per_capita_yen", 2020): covid.format(s="中央政府", a=gfs_item("2821", "中央政府", 2019), b=gfs_item("2821", "中央政府", 2020)),
        ("local.per_capita_yen", 2020): covid.format(s="地方政府", a=gfs_item("2821", "地方政府", 2019), b=gfs_item("2821", "地方政府", 2020))
                                        + "特別定額給付金(1人10万円)の実施主体は市区町村だった(この表での計上先は確かめていない)。",
        ("medical.ratio", 1974): inflation + "診療報酬の改定など、制度の側の原因は確かめていない。",
        ("medical.ratio_age_adjusted", 1974): inflation + "診療報酬の改定など、制度の側の原因は確かめていない。",
    }
    for f in flags:
        key = (f["series"], f["year"])
        if key in causes:
            f["cause"] = causes[key]
        elif f["series"].startswith("pref_index.") and f["year"] == 2011:
            f["cause"] = "東日本大震災(2011年3月)の後の年度に当たる。元の系列の値をそのまま使っている(原因は出典では確かめていない)。"
        elif f["series"].startswith("pref_index.") and f["year"] == 1995:
            f["cause"] = "阪神・淡路大震災(1995年1月)の後の年度に当たる。元の系列の値をそのまま使っている(原因は出典では確かめていない)。"
        else:
            f["cause"] = "原因は確かめていない。"
    checks["year_on_year_over_30_percent"] = flags
    checks["examples_per_capita_yen_nominal"] = {
        str(y): {"central": central[y]["per_capita_yen"], "local": local[y]["per_capita_yen"]}
        for y in (1994, 2000, 2010, 2020, 2025)}

    # 欠けている年がないこと
    for name, series, first, last in [("central", central, EXT_FIRST, SNA_LAST), ("local", local, EXT_FIRST, SNA_LAST),
                                      ("school", school, LOCAL_FIRST, LOCAL_LAST), ("pref_index", pref_index, LOCAL_FIRST, LOCAL_LAST),
                                      ("medical", ratio, LINK_GG, SNA_LAST)]:
        if sorted(series) != list(range(first, last + 1)):
            raise RuntimeError(f"{name}: 年度に欠けがある")
        for y, v in series.items():
            vals = [v] if isinstance(v, float) else (v if isinstance(v, list) else
                                                      [v.get("per_capita_yen")] if "per_capita_yen" in v else
                                                      [x["per_pupil_yen"] for x in v.values()])
            if any(x is None or not x > 0 for x in vals):
                raise RuntimeError(f"{name} {y}: 値が正でない")

    method_names = {
        "gfs": "一般政府の部門別勘定(GFS、2020年基準)の値",
        "gfs+deduct2022": "GFS の値。学校の経費と生活保護費は2022年度の額を引いた",
        "sna2000": "2000年基準・1993SNAの部門別勘定の比で、1994年度の額から延ばした",
        "sna1968": "1968SNAの部門別の表の比で、1980年度の額から延ばした",
        "sna1968+share1975": "1968SNAの部門別の表の比で延ばし、学校の経費と生活保護費は1975年度の割合で引いた",
        "sna1968_total": "1968SNAの一般政府全体から社会保障給付を除いた額の比(国と自治体に同じ比)で、1970年度の額から延ばした",
        "sna1968_total+share1975": "1968SNAの一般政府全体から社会保障給付を除いた額の比で延ばし、学校の経費と生活保護費は1975年度の割合で引いた",
    }

    out = {
        "note": "scripts/build_receipts_history.py が data/raw/、data/public.json、data/medical.json、data/params/2026.json から作る。手で編集しない。",
        "description": "受け取りの側の、年ごとの系列。額はすべて名目(その年度の額)で、物価の調整はしていない。"
                       "年度の値を、同じ西暦の年の値として使う。",
        "ranges": {
            "central": [EXT_FIRST, SNA_LAST], "local": [EXT_FIRST, SNA_LAST], "gfs": [SNA_FIRST, SNA_LAST],
            "pref_index": [LOCAL_FIRST, LOCAL_LAST], "school": [LOCAL_FIRST, LOCAL_LAST],
            "medical": [LINK_GG, SNA_LAST], "university": None,
        },
        "direct_spending_definition": {
            "gfs": "支出(2) + 非金融資産の純取得(31) − その他の一般政府に対する交付金(263)。GFS の分類コード(data/public.json と同じ)。",
            "sna2000": " ".join(s.strip() for s in direct_2000base.__doc__.strip().split("\n\n")[1].splitlines()),
            "sna1968": " ".join(s.strip() for s in direct_68sna.__doc__.strip().split("\n\n")[1].splitlines()),
            "sna1968_total": "支払の合計 − 貯蓄 − 固定資本減耗 + 総固定資本形成 + 土地の購入(純) − 資本移転(純) − 社会保障給付。"
                             "一般政府全体の勘定から社会保障給付を除いた額で、国と自治体の別はない(国と自治体に同じ比を当てる)。",
            "link_years": {"sna2000": LINK_2000, "sna1968": LINK_68, "sna1968_total": LINK_GG},
        },
        "methods": method_names,
        "central": {
            "definition": "(国が直接支払った額 − 大学の分)÷ 総人口。大学の分は、最新年度の割合を各年度に当てる。",
            "university_share": round(university_share, 8),
            "university_share_basis": f"{university_total} 円(data/params/2026.json の運営費交付金と経常費補助の合計)÷ 2025年度の国が直接支払った額",
            "years": {str(y): v for y, v in central.items()},
        },
        "local": {
            "definition": "(自治体が直接支払った額 − 公立学校の経費の総額 − 生活保護費)÷ 総人口。全国平均。",
            "school_total_definition": "小学校、中学校、高校(全日制)の在学者1人当たり学校教育費 × 公立の在学者数の合計",
            "welfare_definition": "生活保護費(都道府県財政)+ 生活保護費(市町村財政)",
            "years": {str(y): v for y, v in local.items()},
        },
        "pref_index": {
            "definition": "人口1人当たり歳出決算総額(県・市町村財政合計)を、その年の人口で加重した全国平均で割った値(data/public.json と同じ)。",
            "codes": PREF_CODES, "names": PREFS,
            "years": {str(y): v for y, v in pref_index.items()},
            "municipal": "市区町村ごとの年ごとの値は作っていない。",
        },
        "school": {
            "definition": "在学者1人当たり学校教育費(地方教育費調査)。全国の値。高校は全日制。public_pupils は公立の在学者数。",
            "years": {str(y): v for y, v in school.items()},
        },
        "university": None,
        "medical": {
            "definition": "年齢階級別の1人当たり国民医療費(2023年度)に、年度ごとにかける比。2023年度 = 1。",
            "series": {
                "ratio": "その年度の人口1人当たり国民医療費 ÷ 2023年度の人口1人当たり国民医療費。国民医療費の値がない年度は、"
                         "benefit_ratio に係数(値がある年度の ratio ÷ benefit_ratio。間は直線でつなぎ、外側は端の値)をかけて埋めた。",
                "ratio_age_adjusted": "ratio を、年齢構成の変化の分だけ直した比。ratio × expected(2023) ÷ expected(その年)。"
                                      "expected は、その年の年齢階級別の人口に、2023年度の年齢階級別の1人当たり国民医療費を当てたときの人口1人当たりの額。"
                                      "年齢階級別の額(2023年度)にこの比をかけて、その年の人口で合計すると、その年の国民医療費の総額になる。",
                "benefit_ratio": "医療保険の現物の給付(国民経済計算 付表9。健康保険、船員保険の疾病給付、国民健康保険、後期高齢者医療(老人保健)、"
                                 "共済組合の短期経理、組合管掌健康保険、全国健康保険協会)の人口1人当たりの額 ÷ 2023年度の同じ額。"
                                 "1980〜1993年度は2000年基準の表、1970〜1979年度は1968SNAの表(現物と現金の別がないので制度の給付の合計)の比でつないだ。",
                "benefit_ratio_age_adjusted": "benefit_ratio を、同じ方法で年齢構成の変化の分だけ直した比。",
            },
            "caution": "ratio と benefit_ratio は、人口全体の1人当たりの額の比なので、高齢化による増加を含む。"
                       "年齢階級別の額にかけるときは、年齢構成の分を除いた ratio_age_adjusted(または benefit_ratio_age_adjusted)が合う。"
                       "ratio は患者負担と公費を含む国民医療費の水準、benefit_ratio は保険が給付した額の水準を表す"
                       "(患者負担の割合が変わった年の前後で、2つの動きは違う)。",
            "years": {str(y): {
                "nme_total_yen": round(nme[y]) if y in nme else None,
                "nme_per_capita_yen": round(nme_pc[y]) if y in nme_pc else None,
                "medical_in_kind_benefit_yen": round(benefit[y] * BILLION),
                "benefit_method": benefit_method[y],
                "expected_per_capita_yen": round(expected_all[y]),
                "expected_method": expected_method[y],
                "ratio": round(ratio[y], 5), "ratio_method": ratio_method[y],
                "ratio_age_adjusted": round(age_adj[y], 5),
                "benefit_ratio": round(ratio_benefit[y], 5),
                "benefit_ratio_age_adjusted": round(benefit_adj[y], 5),
            } for y in med_years},
        },
        "missing": missing,
        "checks": checks,
        "sources": sources,
    }
    (ROOT / "data" / "receipts_history.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    # --- 計算ツールが読む形 ---------------------------------------------------
    def arr(series, first, last, f=lambda v: v):
        return [f(series[y]) for y in range(first, last + 1)]

    js = {
        "note": "名目の額(円)。年度の値を同じ西暦の年に使う。配列は first の年度から1年ずつ。詳細は data/receipts_history.json。",
        "central": {
            "first": EXT_FIRST, "last": SNA_LAST, "gfs_first": SNA_FIRST,
            "per_capita": arr(central, EXT_FIRST, SNA_LAST, lambda v: v["per_capita_yen"]),
            "methods": spans((y, v["method"]) for y, v in central.items()),
        },
        "local": {
            "first": EXT_FIRST, "last": SNA_LAST, "gfs_first": SNA_FIRST,
            "per_capita": arr(local, EXT_FIRST, SNA_LAST, lambda v: v["per_capita_yen"]),
            "methods": spans((y, v["method"]) for y, v in local.items()),
        },
        "pref": {
            "first": LOCAL_FIRST, "last": LOCAL_LAST, "codes": PREF_CODES,
            "index": arr(pref_index, LOCAL_FIRST, LOCAL_LAST),
        },
        "school": {
            "first": LOCAL_FIRST, "last": LOCAL_LAST,
            **{key: arr(school, LOCAL_FIRST, LOCAL_LAST, lambda v, k=key: v[k]["per_pupil_yen"]) for key, _, _ in school_keys},
        },
        "university": None,
        "medical": {
            "first": LINK_GG, "last": SNA_LAST, "base": MEDICAL_BASE,
            "ratio": arr(ratio, LINK_GG, SNA_LAST, lambda v: round(v, 5)),
            "ratio_adj": arr(age_adj, LINK_GG, SNA_LAST, lambda v: round(v, 5)),
            "benefit_ratio": arr(ratio_benefit, LINK_GG, SNA_LAST, lambda v: round(v, 5)),
            "benefit_ratio_adj": arr(benefit_adj, LINK_GG, SNA_LAST, lambda v: round(v, 5)),
            "observed": sorted(ratio_nme),
        },
        "flags": [{"series": f["series"], "year": f["year"], "change": f["change"], "cause": f["cause"]} for f in flags],
        "methods": method_names,
    }
    text = ("// scripts/build_receipts_history.py が作る。手で編集しない。\n(function (root) {\n  root.NC_RECEIPTS = "
            + json.dumps(js, ensure_ascii=False, separators=(",", ":"))
            + ";\n})(typeof window !== 'undefined' ? window : globalThis);\n")
    (ROOT / "site" / "receipts_history.js").write_text(text, encoding="utf-8")

    # --- 表示 -----------------------------------------------------------------
    man = 10_000
    print(f"大学の分の割合(最新年度): {university_share:.4%}")
    print(f"1975年度の(学校の経費 + 生活保護費)÷ 自治体が直接支払った額: {first_share:.4%}")
    print("国と自治体の1人当たりの額(名目、万円):")
    for y in (1955, 1960, 1970, 1975, 1980, 1990, 1994, 2000, 2010, 2020, 2025):
        print(f"  {y}: 国 {central[y]['per_capita_yen'] / man:6.2f}  自治体 {local[y]['per_capita_yen'] / man:6.2f}  ({central[y]['method']} / {local[y]['method']})")
    print("最新年度の値は data/public.json と一致")
    print("学校(円):", {y: [school[y][k]["per_pupil_yen"] for k, _, _ in school_keys] for y in (1975, 1994, 2022)})
    print("医療の比(ratio / 年齢構成を直した比 / 保険の給付の比 / 同、年齢構成を直した比):")
    for y in (1970, 1980, 1990, 1994, 1999, 2000, 2010, 2020, 2023, 2025):
        print(f"  {y}: {ratio[y]:.4f} / {age_adj[y]:.4f} / {ratio_benefit[y]:.4f} / {benefit_adj[y]:.4f}  ({ratio_method[y]})")
    print(f"前年比が±30%を超える年: {len(flags)}件")
    for f in flags:
        print(f"  {f['series']} {f['year']}: {f['change']:+.1%}  {f['cause'][:40]}")
    print(f"site/receipts_history.js: {len(text.encode('utf-8')):,} バイト")


if __name__ == "__main__":
    main()
