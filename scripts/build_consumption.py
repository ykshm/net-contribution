#!/usr/bin/env python3
"""家計調査の年間収入階級別の表から、年収ごとの消費の割合と、消費税の税率の区分ごとの支出の割合を作る。

入力: data/raw/kakei_income_class.json(総務省統計局「家計調査 家計収支編」2025年。e-Stat の統計表から読み取った値)
      data/public.json(今の消費の割合。比べるためだけに読む)
      data/params/2026.json(今の標準税率、軽減税率、非課税の割合。比べるためだけに読む)
出力: data/consumption.json、site/consumption.js(NC_CONSUMPTION)

消費の割合(平均消費性向) = 消費支出 ÷ 可処分所得。表の額(1世帯当たり1か月間、円)から計算する。
比 = 階級の消費の割合 ÷ 二人以上の世帯のうち勤労者世帯の平均の消費の割合。
    data/public.json の consumption_propensity(同じ世帯の区分の平均)にこの比をかけて使う。
税率の区分は、品目分類の表(1世帯当たり年間の支出金額)から出す。
    軽減税率の対象 = 食料 − 酒類 − 外食(学校給食を除く) + 新聞
    消費税がかからない支出 = NON_TAXABLE の項目の合計
    標準税率の対象 = 消費支出 − 軽減税率の対象 − 消費税がかからない支出
表の値は直さない。年収が上がっても消費の割合が下がらない階級は、そのまま出して reversals に書く。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 直線で補う点から外す階級: (系列, 階級の名前)。理由は main の中で、表の値を入れて書く。
# 世帯主の定期収入階級別の最も低い階級は、その月の世帯主の定期収入が少なかった世帯で、世帯にはほかの収入がある。
EXCLUDE = [("futari_kinro_head", "0～99,999円")]

BASE_TABLE = "futari_kinro_class"   # 比の分母にする世帯の区分(data/public.json の値と同じ区分)

# 消費税がかからない支出とした品目(品目分類の表の項目名)と、理由
NON_TAXABLE = {
    "家賃地代": "住宅の貸付けと土地の貸付けは非課税",
    "火災・地震保険料": "保険料は非課税",
    "医科診療代": "保険診療は非課税(自由診療の分は分けられないので、全額を非課税とした)",
    "歯科診療代": "保険診療は非課税(自由診療の分は分けられないので、全額を非課税とした)",
    "出産入院料": "助産は非課税",
    "他の入院料": "保険診療は非課税(差額ベッド代などは分けられないので、全額を非課税とした)",
    "自動車保険料(自賠責)": "保険料は非課税",
    "自動車保険料(任意)": "保険料は非課税",
    "自動車保険料以外の輸送機器保険料": "保険料は非課税",
    "授業料等": "学校の授業料、入学金などは非課税(通信教育の費用なども入っているが、分けられない)",
    "外国パック旅行費": "国際輸送と国外での役務は消費税の対象外(国内の手数料の分は分けられない)",
    "信仰・祭祀費": "お布施、さい銭などは対価ではないので消費税の対象外",
    "医療保険料": "保険料は非課税",
    "他の非貯蓄型保険料": "保険料は非課税",
    "寄付金": "対価ではないので消費税の対象外",
    "保育費用": "保育所などの保育料は非課税(保育施設以外の利用の分も入っているが、分けられない)",
    "介護サービス": "介護保険のサービスは非課税",
    "贈与金": "現金の贈与は消費税の対象外",
    "住宅関係負担費": "集合住宅の共益費などの負担費。住宅の貸付けに伴う共益費は非課税、管理組合に払う管理費は消費税の対象外",
    "他の負担費": "半ば公的な会費、負担費。対価ではないので消費税の対象外",
    "仕送り金": "現金の仕送りは消費税の対象外",
}
# 消費税がかからない支出の内訳をまとめる区分
NON_TAXABLE_GROUPS = {
    "家賃地代": ["家賃地代"],
    "医療(診療代、入院料)": ["医科診療代", "歯科診療代", "出産入院料", "他の入院料"],
    "授業料等": ["授業料等"],
    "保険料": ["火災・地震保険料", "自動車保険料(自賠責)", "自動車保険料(任意)", "自動車保険料以外の輸送機器保険料",
              "医療保険料", "他の非貯蓄型保険料"],
    "贈与金、仕送り金": ["贈与金", "仕送り金"],
    "その他": ["外国パック旅行費", "信仰・祭祀費", "寄付金", "保育費用", "介護サービス", "住宅関係負担費", "他の負担費"],
}
assert sorted(sum(NON_TAXABLE_GROUPS.values(), [])) == sorted(NON_TAXABLE)

STANDARD_RATE, REDUCED_RATE = 0.10, 0.08


def r4(v):
    return None if v is None else round(v, 4)


def interp(x, xs, ys):
    """xs(昇順)の点の間を直線で補う。両端の外は、端の値で固定する。"""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            t = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + (ys[i] - ys[i - 1]) * t
    raise AssertionError


def tax_shares(items, j):
    """品目分類の表の j 番目の列から、標準税率、軽減税率、消費税がかからない支出の割合を出す。"""
    def v(name):
        col = items.get(name)
        return None if col is None else col[j]
    total = v("消費支出")
    eating_out = v("一般外食") if v("一般外食") is not None else v("外食")   # 単身世帯の表は、外食に学校給食がない
    reduced = v("食料") - v("酒類") - eating_out + v("新聞")
    used = [k for k in NON_TAXABLE if v(k) is not None]
    non = sum(v(k) for k in used)
    groups = {g: r4(sum(v(k) for k in ks if v(k) is not None) / total) for g, ks in NON_TAXABLE_GROUPS.items()}
    sh = {"standard": (total - reduced - non) / total, "reduced": reduced / total, "non_taxable": non / total}
    assert abs(sum(sh.values()) - 1) < 1e-12 and min(sh.values()) > 0
    return sh, groups, [k for k in NON_TAXABLE if k not in used]


def effective_rate(sh):
    """消費の額(税込み)に対する消費税の割合。"""
    return sh["standard"] / (1 + STANDARD_RATE) * STANDARD_RATE + sh["reduced"] / (1 + REDUCED_RATE) * REDUCED_RATE


def build_series(key, t, base, x_kind, checks, shares_from=None, shares_const=None, shares_avg=None):
    """統計表1つ(t)から、列ごとの値を作る。最初の列は平均。"""
    m = t["monthly"]["rows"]
    items = t["items_annual"]["rows"] if t.get("items_annual") else None
    cols = t["columns"]
    n = len(cols)
    out = []
    worst = 0.0
    for j in range(n):
        disp, cons = m["可処分所得"][j], m["消費支出"][j]
        prop = cons / disp if disp and cons else None
        table_pct = m["平均消費性向_pct"][j]
        if prop is not None and table_pct is not None:
            diff = abs(prop * 100 - table_pct)          # 表の値は%で小数1位
            worst = max(worst, diff)
            assert diff < 0.0501, (key, cols[j], prop * 100, table_pct)
        if x_kind == "annual_income":
            x = m["年間収入_万円"][j] if "年間収入_万円" in m else None
        elif x_kind == "head_earnings":
            x = round(m["世帯主収入"][j] * 12 / 10000, 1)
        else:
            x = None
        e = {
            "label": cols[j],
            "x_man": x,
            "annual_income_man": m["年間収入_万円"][j] if "年間収入_万円" in m else None,
            "household_share": None if m["世帯数分布_万分比"][j] is None else m["世帯数分布_万分比"][j] / 10000,
            "sample_households": m["集計世帯数"][j],
            "household_size": m["世帯人員"][j] if "世帯人員" in m else (1 if key.startswith("tanshin") else None),
            "earners": m["有業人員"][j] if "有業人員" in m else None,
            "head_age": m["世帯主の年齢"][j] if "世帯主の年齢" in m else None,
            "real_income_month_yen": m["実収入"][j],
            "head_earnings_month_yen": m["世帯主収入"][j] if "世帯主収入" in m else None,
            "disposable_month_yen": disp,
            "consumption_month_yen": cons,
            "propensity": r4(prop),
            "propensity_table_pct": table_pct,
            "ratio": r4(prop / base) if prop is not None else None,
        }
        if t.get("bounds_man"):
            b = t["bounds_man"][j]
            e["lower_man"], e["upper_man"] = (b[0], b[1]) if b else (None, None)
        if t.get("bounds_yen_month"):
            b = t["bounds_yen_month"][j]
            e["head_regular_income_lower_yen_month"], e["head_regular_income_upper_yen_month"] = (b[0], b[1]) if b else (None, None)
        sh = None
        if items is not None and len(items["消費支出"]) == n:
            assert abs(items["消費支出"][j] / 12 - cons) <= 1, (key, cols[j])   # 品目分類の表(年額)と用途分類の表(月額)の消費支出が合う
            sh, groups, missing = tax_shares(items, j)
            e["shares_basis"] = "この階級の品目分類の表の値"
            e["non_taxable_detail"] = groups
        elif j == 0 and shares_avg is not None:
            sh = dict(shares_avg[0])
            e["shares_basis"] = shares_avg[1]
        elif shares_from is not None and cons:
            xs, ys = shares_from
            sh = {k: interp(cons, xs, ys[k]) for k in ("standard", "reduced", "non_taxable")}
            e["shares_basis"] = ("推計。二人以上の世帯のうち勤労者世帯の年間収入階級別の割合を、"
                                 "1か月の消費支出の額が同じになる位置で直線で補った値")
        elif shares_const is not None:
            sh = dict(shares_const)
            e["shares_basis"] = "この世帯の区分の全体の平均の値(階級別の品目分類の表がない)"
        if sh is not None:
            e["shares"] = {k: r4(val) for k, val in sh.items()}
            e["consumption_tax_per_spending"] = r4(effective_rate(sh))
        else:
            e["shares"] = None
        out.append(e)
    checks["table_propensity_max_abs_diff_pct_point"][key] = round(worst, 4)
    return out


def weighted_check(key, rows, checks):
    """階級ごとの世帯の割合で重み付けした平均を、表の平均の列と比べる。"""
    avg, cls = rows[0], rows[1:]
    w = [c["household_share"] for c in cls]
    if any(v is None for v in w) or any(c["disposable_month_yen"] is None for c in cls):
        return
    sw = sum(w)
    disp = sum(a * c["disposable_month_yen"] for a, c in zip(w, cls)) / sw
    cons = sum(a * c["consumption_month_yen"] for a, c in zip(w, cls)) / sw
    res = {
        "weight_sum": round(sw, 4),
        "disposable_month_yen": {"weighted": round(disp), "table_average": avg["disposable_month_yen"]},
        "consumption_month_yen": {"weighted": round(cons), "table_average": avg["consumption_month_yen"]},
        "propensity": {"weighted": r4(cons / disp), "table_average": avg["propensity"]},
    }
    if all(c["annual_income_man"] is not None for c in cls) and avg["annual_income_man"] is not None:
        res["annual_income_man"] = {"weighted": round(sum(a * c["annual_income_man"] for a, c in zip(w, cls)) / sw, 1),
                                    "table_average": avg["annual_income_man"]}
    assert abs(sw - 1) < 0.002, (key, sw)
    assert abs(cons / disp - avg["propensity"]) < 0.005, (key, cons / disp, avg["propensity"])
    checks["weighted_average"][key] = res


def reversals(rows):
    """x(年収)の順に並べたとき、消費の割合が前の階級より高い階級。"""
    cls = [c for c in rows[1:] if c["x_man"] is not None and c["propensity"] is not None]
    cls = sorted(cls, key=lambda c: c["x_man"])
    return [{"label": b["label"], "x_man": b["x_man"], "propensity": b["propensity"],
             "previous_label": a["label"], "previous_propensity": a["propensity"]}
            for a, b in zip(cls, cls[1:]) if b["propensity"] > a["propensity"]]


def js_series(label, x_label, rows, sort=False):
    avg, cls = rows[0], rows[1:]
    if sort:
        cls = sorted(cls, key=lambda c: c["x_man"])
    xs = [c["x_man"] for c in cls]
    assert all(a < b for a, b in zip(xs, xs[1:])), (label, xs)   # 直線で補うので、x は昇順
    s = {
        "label": label, "x": x_label,
        "avg": {"x_man": avg["x_man"], "propensity": avg["propensity"], "ratio": avg["ratio"]},
        "x_man": xs,
        "propensity": [c["propensity"] for c in cls],
        "ratio": [c["ratio"] for c in cls],
        "weight": [c["household_share"] for c in cls],
    }
    if all(c["shares"] for c in cls):
        for k in ("standard", "reduced", "non_taxable"):
            s[k] = [c["shares"][k] for c in cls]
        if avg["shares"]:
            s["avg"].update(avg["shares"])
    return s


def main():
    raw = json.loads((ROOT / "data/raw/kakei_income_class.json").read_text())
    public = json.loads((ROOT / "data/public.json").read_text())
    params = json.loads((ROOT / "data/params/2026.json").read_text())
    T = raw["tables"]
    checks = {"table_propensity_max_abs_diff_pct_point": {}, "weighted_average": {}, "reversals": {}}

    bm = T[BASE_TABLE]["monthly"]["rows"]
    base = bm["消費支出"][0] / bm["可処分所得"][0]       # 二人以上の世帯のうち勤労者世帯の平均

    # 年間収入階級別(二人以上の世帯のうち勤労者世帯)。割合を他の表に当てるときの元にもする
    A = build_series("futari_kinro_income", T["futari_kinro_class"], base, "annual_income", checks)
    pts = sorted(A[1:], key=lambda c: c["consumption_month_yen"])
    share_curve = ([c["consumption_month_yen"] for c in pts],
                   {k: [c["shares"][k] for c in pts] for k in ("standard", "reduced", "non_taxable")})
    a_avg = tax_shares(T["futari_kinro_class"]["items_annual"]["rows"], 0)[0]
    B = build_series("futari_kinro_head", T["futari_kinro_head_regular"], base, "head_earnings", checks,
                     shares_from=share_curve,
                     shares_avg=(a_avg, "二人以上の世帯のうち勤労者世帯の全体の品目分類の表の値(第4-2表の平均)"))
    C = build_series("tanshin_kinro_income", T["tanshin_kinro_class"], base, "annual_income", checks)
    mu_avg, _, _ = tax_shares(T["futari_mushoku_class"]["items_annual"]["rows"], 0)
    R = build_series("futari_mushoku_income", T["futari_mushoku_class"], base, "annual_income", checks,
                     shares_const=mu_avg,
                     shares_avg=(mu_avg, "二人以上の世帯のうち無職世帯の全体の品目分類の表の値(第4-1表)"))
    others = {
        "futari_kinro_quintile": build_series("futari_kinro_quintile", T["futari_kinro_quintile"], base, "annual_income", checks),
        "futari_kinro_decile": build_series("futari_kinro_decile", T["futari_kinro_decile"], base, "annual_income", checks),
        "tanshin_kinro_quintile": build_series("tanshin_kinro_quintile", T["tanshin_kinro_quintile"], base, "annual_income", checks),
        "sou_kinro_quintile": build_series("sou_kinro_quintile", T["sou_kinro_quintile"], base, "annual_income", checks),
        "sou_kinro_decile": build_series("sou_kinro_decile", T["sou_kinro_decile"], base, "annual_income", checks),
    }
    ref = {
        "futari_mushoku_age": build_series("futari_mushoku_age", T["futari_mushoku_age"], base, None, checks),
        "futari_mushoku_elderly": build_series("futari_mushoku_elderly", T["futari_mushoku_elderly"], base, None, checks),
        "sou_elderly": build_series("sou_elderly", T["sou_elderly"], base, None, checks),
        "sou_summary": build_series("sou_summary", T["sou_summary"], base, None, checks),
        "tanshin_summary": build_series("tanshin_summary", T["tanshin_summary"], base, None, checks),
    }
    main_series = {"futari_kinro_income": A, "futari_kinro_head": B, "tanshin_kinro_income": C,
                   "futari_mushoku_income": R}
    for k, rows in {**main_series, **others}.items():
        weighted_check(k, rows, checks)
        checks["reversals"][k] = reversals(rows)

    def find(rows, label):
        return next(c for c in rows if c["label"] == label)

    def pick(c):
        return {"label": c["label"], "propensity": c["propensity"], "ratio": c["ratio"],
                "disposable_month_yen": c["disposable_month_yen"], "consumption_month_yen": c["consumption_month_yen"]}

    retired_ref = {
        "futari_mushoku": pick(R[0]),
        "futari_mushoku_65plus": pick(find(ref["futari_mushoku_age"], "(再掲)65歳～")),
        "futari_mushoku_couple_65plus": pick(find(ref["futari_mushoku_elderly"], "(再掲)65歳以上の夫婦一組の世帯(無職世帯)")),
        "tanshin_mushoku": pick(find(ref["tanshin_summary"], "無職世帯")),
        "tanshin_mushoku_65plus": pick(find(ref["sou_elderly"], "(再掲)高齢単身世帯のうち無職世帯")),
        "sou_mushoku": pick(find(ref["sou_summary"], "無職世帯")),
        "sou_mushoku_65plus": pick(find(ref["sou_elderly"], "(再掲)世帯主が65歳以上の無職世帯")),
    }
    labels = {
        "futari_mushoku": "二人以上の世帯のうち無職世帯",
        "futari_mushoku_65plus": "二人以上の世帯のうち無職世帯(世帯主が65歳以上)",
        "futari_mushoku_couple_65plus": "二人以上の世帯のうち、65歳以上の夫婦一組の無職世帯",
        "tanshin_mushoku": "単身世帯のうち無職世帯",
        "tanshin_mushoku_65plus": "65歳以上の単身の無職世帯",
        "sou_mushoku": "総世帯のうち無職世帯",
        "sou_mushoku_65plus": "総世帯のうち無職世帯(世帯主が65歳以上)",
    }
    for k, v in retired_ref.items():
        v["table_label"], v["label"] = v["label"], labels[k]

    # 今の値との比較
    cur = public["consumption_propensity"]
    cur_sh = params["consumption_tax"]["assumed_spending_shares"]
    sna = raw["sna_household"]
    sna_prop = sna["最終消費支出(個別消費支出)"] / (sna["可処分所得(純)"] + sna["年金受給権の変動調整(受取)"])
    assert abs((1 - sna_prop) * 100 - sna["貯蓄率_pct"]) < 0.06
    assert abs(cur["value"] - base) < 0.0006, (cur["value"], base)   # 今の値は同じ統計の同じ区分の平均(小数1位の%)
    avg_sh = A[0]["shares"]

    def at(rows, x, skip=()):
        cls = sorted((c for c in rows[1:] if c["label"] not in skip), key=lambda c: c["x_man"])
        return r4(interp(x, [c["x_man"] for c in cls], [c["propensity"] for c in cls]))

    # 補う点から外す階級と、その理由(表の値を入れて書く)
    series_rows = {"futari_kinro_income": A, "futari_kinro_head": B, "tanshin_kinro_income": C, "futari_mushoku_income": R}
    exclude = []
    for key, label in EXCLUDE:
        c = find(series_rows[key][1:], label)
        nxt = sorted((x for x in series_rows[key][1:] if x["label"] != label), key=lambda x: x["x_man"])[0]
        exclude.append({
            "series": key, "label": label, "x_man": c["x_man"], "propensity": c["propensity"], "ratio": c["ratio"],
            "reason": "その月の世帯主の定期収入が少なかった世帯の階級である。世帯主収入は月%s円で、世帯の実収入(月%s円)の%.0f%%である。"
                      "世帯にはほかの収入があり、この階級の消費の割合(%s)は、年収%s万円の人の消費の割合を表していない。"
                      "補う点は、次の階級(%s。%s万円)からとし、それより下は、その階級の値で固定する。"
                      % ("{:,}".format(c["head_earnings_month_yen"]), "{:,}".format(c["real_income_month_yen"]),
                         c["head_earnings_month_yen"] / c["real_income_month_yen"] * 100, c["propensity"], c["x_man"], nxt["label"], nxt["x_man"]),
        })
    skip_head = [e["label"] for e in exclude if e["series"] == "futari_kinro_head"]

    def applied_average(curve_rows, skip=()):
        """世帯主の定期収入階級別の表の各階級の世帯主収入(年額)を x として curve_rows の曲線を当て、
        世帯の割合と可処分所得で重み付けした平均の消費の割合。skip は、補う点から外す階級。"""
        num = sum(c["household_share"] * c["disposable_month_yen"] * at(curve_rows, c["x_man"], skip) for c in B[1:])
        den = sum(c["household_share"] * c["disposable_month_yen"] for c in B[1:])
        return r4(num / den)

    checks["average_if_applied_to_head_earnings"] = {
        "note": "二人以上の世帯のうち勤労者世帯の世帯主の年収(世帯主収入 × 12)を x として、それぞれの系列の曲線を当てた場合の、"
                "可処分所得で重み付けした平均の消費の割合。表の平均は %.4f。" % base,
        "futari_kinro_income": applied_average(A),
        "futari_kinro_head": applied_average(B),
        "futari_kinro_head_excluding": applied_average(B, skip_head),
        "futari_kinro_head_excluding_note": "補う点から外す階級(rule.exclude)を外して当てた場合。",
    }
    sample_x = [200, 300, 400, 500, 600, 800, 1000, 1500, 2000]
    f = raw["files"]

    def src(key, sheet):
        return {"provider": raw["provider"], "survey": raw["survey"], "year": raw["year"],
                "table": f[key]["table_no"] + " " + f[key]["title"], "sheet": sheet, "url": f[key]["url"],
                "list_url": f[key]["list_url"], "fetched": raw["fetched"]}

    out = {
        "description": "年収ごとの消費の割合(手取りのうち消費に回す割合)と、消費の額のうち標準税率の対象、軽減税率の対象、"
                       "消費税がかからない支出の割合。家計調査の、世帯の年間収入階級別(と世帯主の定期収入階級別)の、"
                       "1世帯当たり1か月間の可処分所得と消費支出から作る。"
                       "scripts/build_consumption.py が data/raw/kakei_income_class.json から作る。手で編集しない。",
        "year": raw["year"],
        "source": [
            src("a203", "勤労・全国、無職"), src("a402", "勤労"), src("a201", "勤労"), src("a401", "無職"),
            src("a204", "勤労・全国"), src("a403", "勤労（支出金額）"), src("a205", "勤労"),
            src("a302", "無職"), src("a312", "二人"),
            src("t05", "勤労"), src("t12", "勤労"), src("t04", "勤労"), src("t11", "勤労"), src("t01", "単身，勤労，勤労以外，無職"),
            src("s03", "勤労"), src("s10", "総，勤労"), src("s09", "総"), src("s01", "総，勤労，勤労以外，無職"),
            sna["source"],
        ],
        "definitions": {
            "propensity": "消費支出 ÷ 可処分所得(家計調査の平均消費性向)。表の額から計算した値。propensity_table_pct は表に載っている値(%、小数1位)。",
            "disposable": raw["definitions"]["可処分所得"] + "世帯員全員の分。年金、児童手当などの社会保障給付も実収入に入る。",
            "consumption": raw["definitions"]["消費支出"] + "住宅の購入と、借金の返済は入らない。",
            "annual_income": raw["definitions"]["年間収入"] + "世帯員全員の、税と社会保険料を引く前の額。",
            "ratio": "propensity ÷ 二人以上の世帯のうち勤労者世帯の平均の propensity(%.4f)。"
                     "data/public.json の consumption_propensity(同じ区分の平均)にかけて使う。" % base,
            "x_man": "直線で補うときの横の軸(万円)。futari_kinro_income、tanshin_kinro_income、futari_mushoku_income は階級の平均の年間収入。"
                     "futari_kinro_head は階級の平均の世帯主収入(世帯主の勤め先収入。賞与を含む月額)× 12。",
            "household_share": "その階級の世帯の割合(世帯数分布(抽出率調整)÷ 10,000)。",
            "shares": "消費支出のうち、standard(標準税率10%の対象)、reduced(軽減税率8%の対象)、non_taxable(消費税がかからない支出)の割合。合計は1。税込みの額の割合。",
            "consumption_tax_per_spending": "消費の額(税込み)に対する消費税の割合。standard ÷ 1.10 × 10% + reduced ÷ 1.08 × 8%。",
        },
        "base": {
            "household": T[BASE_TABLE]["household"],
            "propensity": r4(base),
            "propensity_table_pct": bm["平均消費性向_pct"][0],
            "annual_income_man": bm["年間収入_万円"][0],
            "shares": avg_sh,
            "non_taxable_detail": A[0]["non_taxable_detail"],
            "consumption_tax_per_spending": A[0]["consumption_tax_per_spending"],
        },
        "current": {
            "consumption_propensity": {"value": cur["value"], "year": cur["year"], "basis": cur["basis"],
                                       "file": "data/public.json",
                                       "source": "統計ダッシュボードの系列 0704010230000020010(家計調査)。scripts/build_public.py が最新年を取る。"
                                                 "国民経済計算(SNA)の値は使っていない。"},
            "assumed_spending_shares": {**cur_sh, "file": "data/params/2026.json",
                                        "status": params["consumption_tax"]["assumed_spending_shares_status"]},
            "consumption_tax_per_spending": r4(effective_rate(cur_sh)),
            "handling_of_non_taxable": "site/calc.js の consumptionTax は、消費額 × standard と 消費額 × reduced にだけ税率をかける。"
                                       "残り(non_taxable)には消費税がかからないとして扱う。"
                                       "全員同じ値を使う場合は、この割合(assumed_spending_shares)を全員に使う。"
                                       "年収の階級ごとの値を使う場合は、年収の位置の割合を使う(rule)。",
        },
        "comparison": {
            "kakei_average_propensity": {
                "二人以上の世帯のうち勤労者世帯": A[0]["propensity"],
                "総世帯のうち勤労者世帯": others["sou_kinro_quintile"][0]["propensity"],
                "単身世帯のうち勤労者世帯": C[0]["propensity"],
                "二人以上の世帯のうち無職世帯": R[0]["propensity"],
                "総世帯のうち無職世帯": retired_ref["sou_mushoku"]["propensity"],
                "単身世帯のうち無職世帯": retired_ref["tanshin_mushoku"]["propensity"],
            },
            "kakei_note": "今の値(%s)は、第2-3表の二人以上の世帯のうち勤労者世帯の平均(表の値 %s%%、額から計算すると %.4f)と同じ。"
                          "家計調査は、勤労者世帯と無職世帯だけ可処分所得を集計している。"
                          "勤労者と無職以外の世帯(自営業、会社の役員など)と、世帯の全体の平均消費性向は、表にない。"
                          % (cur["value"], bm["平均消費性向_pct"][0], base),
            "average_shares_vs_current": {
                "current": {k: cur_sh[k] for k in ("standard", "reduced", "non_taxable")},
                "二人以上の世帯のうち勤労者世帯の平均": avg_sh,
                "単身世帯のうち勤労者世帯の平均": C[0]["shares"],
                "総世帯のうち勤労者世帯の平均": others["sou_kinro_quintile"][0]["shares"],
                "二人以上の世帯のうち無職世帯の平均": R[0]["shares"],
            },
            "sna": {
                "calendar_year": sna["calendar_year"],
                "household_final_consumption_billion_yen": sna["最終消費支出(個別消費支出)"],
                "household_disposable_income_net_billion_yen": sna["可処分所得(純)"],
                "pension_entitlement_adjustment_billion_yen": sna["年金受給権の変動調整(受取)"],
                "saving_rate_pct": sna["貯蓄率_pct"],
                "propensity": r4(sna_prop),
                "propensity_formula": "最終消費支出 ÷ (可処分所得(純) + 年金受給権の変動調整(受取))",
                "differences_from_kakei": [
                    "SNA の家計は、無職の世帯、自営業の世帯(個人企業)を含む全部の家計。家計調査の今の値は、二人以上の世帯のうち勤労者世帯だけ。",
                    "SNA の最終消費支出は、持ち家の帰属家賃を含む。家計調査の消費支出は、実際に払った額だけで、帰属家賃を含まない。",
                    "SNA の最終消費支出は、保険や金融の帰属サービス(保険料のうちサービスの分、FISIM)を含む。家計調査は、払った保険料の額を入れる(貯蓄型の保険料は消費支出に入れない)。",
                    "SNA の可処分所得(純)は、持ち家の営業余剰(帰属家賃から経費と固定資本減耗を引いた額)と、雇主の社会負担から出る給付を含む。家計調査の可処分所得は、現金の実収入から非消費支出を引いた額。",
                    "SNA の貯蓄率は、年金受給権の変動調整を可処分所得に足して計算する。",
                    "帰属家賃と帰属サービスには消費税がかからない。SNA の割合を手取りにかけると、消費税がかかる支出を多めに見積もる。",
                ],
            },
        },
        "tax_classification": {
            "basis": "品目分類の表(1世帯当たり年間の支出金額)。品目分類は、他の世帯への贈り物も品目ごとに入れる。",
            "reduced": "食料 − 酒類 − 外食(学校給食を除く) + 新聞。単身世帯の表は外食の内訳がないので、外食の全額を引く。",
            "non_taxable": NON_TAXABLE,
            "standard": "消費支出 − 軽減税率の対象 − 消費税がかからない支出。",
            "approximations": [
                "外食(一般外食)は全額を標準税率とした。家計調査は、飲食店の持ち帰りと出前も外食に入れる。これらは軽減税率の対象なので、軽減税率の割合を少なめに見積もる。",
                "新聞(家計調査では日刊新聞。一部買いを含む)は全額を軽減税率とした。軽減税率は、週2回以上発行の新聞の定期購読だけが対象。一部買いは標準税率なので、軽減税率の割合を少し多めに見積もる。",
                "調味料のうち、みりん、料理酒など酒類に当たるものは標準税率だが、分けられないので軽減税率に入っている。",
                "医科診療代、歯科診療代、入院料は全額を非課税とした。自由診療、差額ベッド代は標準税率だが、分けられない。",
                "医薬品は全額を標準税率とした。家計調査は、医師の処方箋で院外の薬局から買った薬も医薬品に入れる。保険の調剤は非課税だが、分けられない。",
                "教科書は全額を標準税率とした。家計調査の教科書は高校と大学の教科書で、非課税になるのは検定を受けた教科用図書だけなので、分けられない(二人以上の世帯のうち勤労者世帯の平均で年1,644円)。",
                "整骨・鍼灸、マッサージ、人間ドックは標準税率とした。",
                "こづかい(使途不明)、使途不明金、つきあい費は、全額を標準税率とした。",
                "贈与金と仕送り金は、消費税がかからない支出とした。受け取った人がそれを使って払う消費税は、この計算に入らない。",
                "単身世帯の表には、入院料、授業料等、保育費用の項目がない。その額は標準税率に入っている(単身世帯のうち勤労者世帯の教育は、第1表で月69円)。",
                "家賃地代は、持ち家の世帯も含めた平均。借家の人の割合は、この値より高い。",
                "住宅(建物)の購入にかかる消費税は、消費支出に入らないので、この計算に入らない。",
            ],
        },
        "households": {
            "futari_kinro_income": {
                "label": "二人以上の世帯のうち勤労者世帯(年間収入階級別)",
                "table": "第2-3表(用途分類、月額)、第4-2表(品目分類、年額)", "x": "世帯の年間収入(階級の平均、万円)",
                "average": A[0], "classes": A[1:],
            },
            "futari_kinro_head": {
                "label": "二人以上の世帯のうち勤労者世帯(世帯主の定期収入階級別)",
                "table": "第2-1表(用途分類、月額)", "x": "世帯主収入(世帯主の勤め先収入。賞与を含む。階級の平均の月額 × 12、万円)",
                "note": "階級は、その月の世帯主の定期収入(賞与を除く月額)で分けている。年間収入はこの表にない。"
                        "階級の順と x_man の順が、上の2つの階級で入れ替わる(賞与の額の違い)。site/consumption.js は x_man の順に並べる。"
                        "shares は、この階級の品目分類の表がないので、年間収入階級別の値から推計した。",
                "average": B[0], "classes": B[1:],
            },
            "tanshin_kinro_income": {
                "label": "単身世帯のうち勤労者世帯(年間収入階級別)",
                "table": "第5表(用途分類、月額)、第12表(品目分類、年額)", "x": "年間収入(階級の平均、万円)。単身なので本人の年収",
                "note": "集計世帯数が少ない(全体で226世帯、100万円未満は4世帯)。",
                "average": C[0], "classes": C[1:],
            },
            "futari_mushoku_income": {
                "label": "二人以上の世帯のうち無職世帯(年間収入階級別)",
                "table": "第2-3表(用途分類、月額)、第4-1表(品目分類、年額。全体の平均だけ)", "x": "世帯の年間収入(階級の平均、万円)",
                "note": "世帯主が無職の世帯。年金で暮らす世帯が多い。消費支出が可処分所得より多く、差は貯蓄の取り崩しなどで払っている。",
                "average": R[0], "classes": R[1:],
            },
        },
        "other_tables": {
            k: {"label": T[k]["household"] + "(" + T[k]["class_type"] + "別)",
                "bounds_source": T[k]["bounds_source"], "average": v[0], "classes": v[1:]}
            for k, v in others.items()
        },
        "retired": {
            "note": "無職世帯の値。年間収入の階級別ではない区分。ratio は、二人以上の世帯のうち勤労者世帯の平均に対する比。",
            "values": retired_ref,
            "futari_mushoku_by_head_age": [pick(c) for c in ref["futari_mushoku_age"]],
            "futari_mushoku_shares": R[0]["shares"],
            "futari_mushoku_non_taxable_detail": tax_shares(T["futari_mushoku_class"]["items_annual"]["rows"], 0)[1],
        },
        "rule": {
            "status": "site/calc.js に入れた規則(docs/method.md の 5.3)。初めの設定で使う。「全員に同じ値を使う」を選んだ場合は、base の値を全員に使う。",
            "series": "futari_kinro_head",
            "x": "本人のその年の年収(額面。今の賃金の水準の額、万円)。自営業は付加価値。働いていて年金も受け取っている年は、年収 + 年金の年額。",
            "between": "点の間は直線で補う",
            "outside": "外す階級を除いた、最も低い点より下と、最も高い点より上は、端の値で固定する",
            "exclude": exclude,
            "retired": "sou_mushoku_65plus",
            "retired_note": "給与がなく年金を受け取っている年(年収が0円で、年金がある年)は、retired.values のこの区分の比を、年金の額によらず使う。"
                            "割合は retired.futari_mushoku_shares を使う。",
            "no_income_note": "給与も年金もない年(生活保護や金融所得だけがある年)は、base の値を使う。",
        },
        "rule_background": {
            "status": "規則を決めたときの検討。入れた規則は rule にある。",
            "steps": [
                "消費の割合 = data/public.json の consumption_propensity.value × ratio(x)。x は本人のその年の年収(額面、万円)。",
                "ratio(x) は、選んだ系列の x_man の点の間を直線で補う。最も低い点より下と、最も高い点より上は、端の値で固定する。"
                "世帯主の定期収入階級別の系列では、最も低い階級を点から外す(rule.exclude)。",
                "標準税率、軽減税率、消費税がかからない支出の割合も、同じ x で、同じ方法で補う(standard、reduced、non_taxable)。3つの合計は、直線で補っても1になる。",
                "標準税率、軽減税率、消費税がかからない支出の割合は、階級ごとの違いが消費税の額に与える影響が小さい"
                "(消費の額に対する消費税の割合は、二人以上の世帯のうち勤労者世帯の年間収入階級別で%.1f%%〜%.1f%%、平均%.1f%%。今の値は%.1f%%)。"
                "階級ごとの値を使わず、平均(base.shares)を全員に使う方法もある。"
                % (min(c["consumption_tax_per_spending"] for c in A[1:]) * 100, max(c["consumption_tax_per_spending"] for c in A[1:]) * 100,
                   A[0]["consumption_tax_per_spending"] * 100, effective_rate(cur_sh) * 100),
                "給与がなく年金で暮らす年は、retired.values.sou_mushoku_65plus(総世帯のうち世帯主が65歳以上の無職世帯。単身も含む)の比を、年金の額によらず使う。"
                "割合は retired.futari_mushoku_shares(二人以上の世帯のうち無職世帯の平均)を使う。"
                "年間収入階級別の値(futari_mushoku_income)もあるが、世帯の年間収入の階級なので、本人の年金の額を x にすると実際より低い階級の値が当たる。",
            ],
            "series_options": {
                "futari_kinro_income": "依頼の例の方法。世帯の年間収入を本人の年収とみなす。世帯で働く人が本人だけなら合う。"
                                       "共働きの世帯では、本人の年収は世帯の年間収入より低いので、実際より低い階級の値(高い割合)が当たる。",
                "futari_kinro_head": "世帯主の勤め先収入(賞与を含む)を本人の年収とみなす。配偶者の収入がある世帯も、その世帯主の収入の位置に入るので、"
                                     "本人の年収から世帯の消費の割合を出す向きに合う。この系列を既定にする案を勧める。",
                "tanshin_kinro_income": "単身の人に使える。年間収入が本人の年収と同じ。標本が少ない。",
            },
            "recommended_default": "futari_kinro_head",
            "reasons": [
                "サイトの入力は本人の年収で、手取りも本人の分だけで計算している。家計調査の階級別の表は世帯の単位なので、どの収入を本人の年収に当てるかを決める必要がある。",
                "二人以上の世帯のうち勤労者世帯は、有業人員が平均%s人、世帯主収入が実収入の%.0f%%。世帯の年間収入の平均は%s万円、世帯主収入の年額は%.0f万円。"
                % (A[0]["earners"], A[0]["head_earnings_month_yen"] / A[0]["real_income_month_yen"] * 100,
                   A[0]["annual_income_man"], A[0]["head_earnings_month_yen"] * 12 / 10000),
                "年間収入階級別の曲線(futari_kinro_income)に、世帯主の年収を x として当てると、可処分所得で重み付けした平均の消費の割合は%.4fになり、表の平均%.4fより高い。"
                "世帯主の定期収入階級別の曲線(futari_kinro_head)では%.4fで、表の平均に近い(checks.average_if_applied_to_head_earnings)。"
                % (checks["average_if_applied_to_head_earnings"]["futari_kinro_income"], base,
                   checks["average_if_applied_to_head_earnings"]["futari_kinro_head"]),
                "比は、二人以上の世帯のうち勤労者世帯の平均に対する値にした。今の値がその平均なので、今の値 × 比 は、2025年では階級の値そのものになる。今の値の年が変わっても、階級の間の比はこの表の年のまま使える。",
                "階級の平均の年間収入の点で値を持つので、点の間は直線で補う。端の階級は上と下が開いていて、その外の値は表にないので、端の値で固定する。",
            ],
            "propensity_at_sample_incomes": {
                "x_man": sample_x,
                "futari_kinro_income": [at(A, x) for x in sample_x],
                "futari_kinro_head": [at(B, x, skip_head) for x in sample_x],
                "tanshin_kinro_income": [at(C, x) for x in sample_x],
                "note": "補った消費の割合(比をかける前の、2025年の値)。futari_kinro_head は、rule.exclude の階級を外して補った値。",
            },
            "approximations": [
                "世帯の年収と個人の年収の違い: 表の階級は世帯(または世帯主)の収入で分けている。本人が世帯主でない場合(配偶者の扶養の範囲で働く人など)は、どの系列も合わない。",
                "共働き: 世帯の消費を、世帯員の手取りの割合で分けたとみなしている。実際の分け方は世帯ごとに違う。",
                "世帯の人数: 二人以上の世帯の平均は%s人。人数が多い世帯ほど消費の割合が高い傾向があるが、人数別と年収別を組み合わせた値は使っていない。単身は別の系列にした。" % A[0]["household_size"],
                "手取りの定義の違い: 家計調査の可処分所得は、世帯員全員の実収入(年金、児童手当などを含む)から、税と社会保険料(固定資産税なども含む)を引いた額。サイトの手取りは、本人の収入から本人の税と保険料を引いた額。",
                "年間収入は過去1年間の額。その月の実収入の12倍とは違う。世帯主の定期収入階級は、その月の額で分けるので、一時的に収入が低い月の世帯が低い階級に入り、低い階級の消費の割合が高く出る。",
                "1年分の横断面の値。同じ人の年収が変わったときの消費の変わり方とは違う(一時的に年収が低い年の世帯は、貯蓄を取り崩して消費を保つので、低い階級の割合は1を超える)。",
                "勤労者世帯だけの値。世帯主が自営業、会社の役員の世帯は、可処分所得が集計されていないので入っていない。",
                "集計世帯数が少ない階級がある(二人以上の世帯のうち勤労者世帯の200万円未満は29世帯、1,500万円以上は169世帯)。階級の順に並べても消費の割合が下がらない所があり、値は直していない(checks.reversals)。",
                "無職世帯の消費の割合は1を超える。この値を年金の手取りにかけると、手取りより多い消費を計上する。差は、働いていた年の貯蓄などから払う分に当たる。",
            ],
        },
        "checks": checks,
    }
    (ROOT / "data/consumption.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")

    js = {
        "year": out["year"],
        "table": "家計調査 家計収支編 %d年" % out["year"],
        "base": {"household": out["base"]["household"], "propensity": out["base"]["propensity"],
                 "standard": avg_sh["standard"], "reduced": avg_sh["reduced"], "non_taxable": avg_sh["non_taxable"]},
        # exclude: 補う点から外す階級(系列、階級の位置、理由)。site/calc.js は、この階級を除いた点で補う
        "rule": {"x": "本人の年収(万円)。働いていて年金も受け取っている年は、年収 + 年金の年額", "between": "linear", "outside": "clamp",
                 "default": "futari_kinro_head", "retired": "sou_mushoku_65plus",
                 "exclude": [{k: e[k] for k in ("series", "label", "x_man", "reason")} for e in exclude]},
        "series": {
            "futari_kinro_income": js_series("二人以上の世帯のうち勤労者世帯(年間収入階級別)", "世帯の年間収入(万円)", A),
            "futari_kinro_head": js_series("二人以上の世帯のうち勤労者世帯(世帯主の定期収入階級別)", "世帯主収入の年額(万円)", B, sort=True),
            "tanshin_kinro_income": js_series("単身世帯のうち勤労者世帯(年間収入階級別)", "年間収入(万円)", C),
            "futari_mushoku_income": js_series("二人以上の世帯のうち無職世帯(年間収入階級別)", "世帯の年間収入(万円)", R),
        },
        "retired": {k: {"label": v["label"], "propensity": v["propensity"], "ratio": v["ratio"]} for k, v in retired_ref.items()},
        "retired_shares": R[0]["shares"],
    }
    (ROOT / "site/consumption.js").write_text(
        "// scripts/build_consumption.py が作る。手で編集しない。\n(function (root) {\n  root.NC_CONSUMPTION = "
        + json.dumps(js, ensure_ascii=False, separators=(",", ":"))
        + ";\n})(typeof window !== 'undefined' ? window : globalThis);\n")

    print("二人以上の世帯のうち勤労者世帯の平均の消費の割合:", r4(base), "(今の値", cur["value"], ")")
    for name, rows in (("年間収入階級別", A), ("世帯主の定期収入階級別", B), ("単身(年間収入階級別)", C), ("無職(年間収入階級別)", R)):
        cls = sorted(rows[1:], key=lambda c: c["x_man"])
        print(name, [(c["x_man"], c["propensity"]) for c in (cls[0], cls[len(cls) // 2], cls[-1])])
    print("割合(標準、軽減、かからない) 今の値:", [cur_sh[k] for k in ("standard", "reduced", "non_taxable")],
          " 二人以上勤労の平均:", [avg_sh[k] for k in ("standard", "reduced", "non_taxable")],
          " 200万円未満:", [A[1]["shares"][k] for k in ("standard", "reduced", "non_taxable")],
          " 1,500万円以上:", [A[-1]["shares"][k] for k in ("standard", "reduced", "non_taxable")])
    print("表の平均消費性向との差の最大(%ポイント):", max(checks["table_propensity_max_abs_diff_pct_point"].values()))
    for k, v in checks["weighted_average"].items():
        print("重み付けした平均", k, v["propensity"])
    print("世帯主の年収に当てた場合の平均:", {k: v for k, v in checks["average_if_applied_to_head_earnings"].items() if k != "note"})
    print("年収が上がっても消費の割合が下がらない階級の数:", {k: len(v) for k, v in checks["reversals"].items()})


if __name__ == "__main__":
    main()
