#!/usr/bin/env python3
"""上場している会社ごとの、1人当たりの人件費と労働分配率を作る。

使い方: python3 scripts/build_company.py

入力: data/raw/edinet/companies.json(説明と、元データを更新した日時)
      data/raw/edinet/companies_*.json(会社ごとの、有価証券報告書の項目。scripts/fetch_edinet.py が作る)
      data/params/2026.json(社会保険料の率)
出力: data/company.json(会社ごとの値、式、出典、件数)
      site/company.json(画面が、会社を探すときに読む形。1社が1行の配列)

式(docs/method.md の 4.5):
  1人当たりの人件費 = 平均年間給与 + その給与に対する会社負担の社会保険料
  人件費 = 1人当たりの人件費 × 従業員数
  付加価値 = 人件費 + 利益
  労働分配率 = 人件費 ÷ 付加価値
連結の方法は、連結の従業員数と連結の利益を使う。提出会社の方法は、提出会社の従業員数と提出会社の利益を使う。
平均年間給与は、どちらの方法でも、提出会社の値を使う。
会社負担の社会保険料は、site/calc.js の employeeInsurance と同じ規則で、平均年齢(小数点以下を切り捨てた年齢)の人として計算する。

元データの日時(companies.json の updated)を、作った日時の代わりに書く。同じ元データからは、同じファイルができる。
外部のライブラリは使わない。
"""
import json
import pathlib
import re
import sys
import unicodedata

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from build_site import BONUS_MONTHS  # noqa: E402  賞与の月数(site/data.js の assumptions.bonus_months と同じ値)

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "edinet"

# 平均年間給与として使う範囲(円)。範囲の外の値は、単位が違うとみなして使わない。
SALARY_MIN, SALARY_MAX = 1_000_000, 100_000_000
# 提出会社の従業員数が、連結の従業員数のこの割合より少ない会社に、持株会社の印を付ける。
HOLDING_RATIO = 0.1

STANDARDS = {"Japan GAAP": ("J", "日本基準"), "IFRS": ("I", "IFRS"), "US GAAP": ("U", "米国基準")}
PROFIT_KINDS = ["営業利益", "税引前利益", "経常利益"]
# 経営指標の表の、税引前利益と経常利益の項目
SUMMARY_PRETAX = re.compile(r"(BeforeTax|BeforeIncomeTaxes)\w*SummaryOfBusinessResults$")
SUMMARY_ORDINARY = re.compile(r"^OrdinaryIncome\w*SummaryOfBusinessResults$")

REASONS = {
    "no_salary": "平均年間給与の値がない",
    "salary_out_of_range": "平均年間給与が100万円未満か1億円以上で、単位が違うとみなした",
    "no_age": "平均年齢の値がない",
    "no_employees": "従業員数の値がない",
    "no_profit": "利益の項目がない",
    "value_added_not_positive": "付加価値が0以下(赤字が人件費以上)",
}


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")


def employer_insurance(salary, age, params, bonus_months=BONUS_MONTHS):
    """会社負担の社会保険料(年額)。site/calc.js の employeeInsurance の employer と同じ規則。"""
    s = params["employee_social_insurance"]
    monthly = salary / (12 + bonus_months)
    bonus = salary - monthly * 12  # 年2回に等分
    cap = lambda x: float("inf") if x is None else x
    pension_m = min(monthly, s["pension"]["monthly_cap"]) * 12 if age < 70 else 0
    pension_b = 2 * min(bonus / 2, cap(s["pension"].get("bonus_cap_per_payment"))) if age < 70 else 0
    health_m = min(monthly, s["health"]["monthly_cap"]) * 12 if age < 75 else 0
    health_b = min(bonus, cap(s["health"].get("annual_bonus_cap"))) if age < 75 else 0

    def levy(rate, bonus_rate, m, b):
        return rate * (m + b) if bonus_rate is None else rate * m + bonus_rate * b

    care_on = s["care"]["ages"][0] <= age <= s["care"]["ages"][1]
    split = (levy(s["pension"]["rate"], s["pension"].get("bonus_rate"), pension_m, pension_b)
             + levy(s["health"]["rate"], s["health"].get("bonus_rate"), health_m, health_b)
             + (levy(s["care"]["rate"], s["care"].get("bonus_rate"), health_m, health_b) if care_on else 0)
             + s["child_support"]["rate"] * (health_m + health_b))
    return (split / 2 + s["employment"]["employer_rate"] * salary
            + levy(s["child_contribution"]["employer_rate"], s["child_contribution"].get("bonus_rate"), pension_m, pension_b)
            + s["workers_compensation"]["employer_rate"] * salary)


def profit_candidates(items, standard, ctx):
    """利益に使う項目の候補を、使う順に並べる。各要素は (項目の名前, 利益の種類)。"""
    ordinary_summary = sorted(k for k in items if SUMMARY_ORDINARY.search(k))
    if ctx == "DN":  # 提出会社: 営業利益、経常利益、経営指標の表の経常利益
        return ([("OperatingIncome", "営業利益"), ("OrdinaryIncome", "経常利益")]
                + [(k, "経常利益") for k in ordinary_summary])
    # 連結: 営業利益、税引前利益、経常利益
    operating = ["OperatingProfitLossIFRS", "OperatingIncome"] if standard == "IFRS" else ["OperatingIncome", "OperatingProfitLossIFRS"]
    pretax = ["IncomeBeforeIncomeTaxes", "ProfitLossBeforeTaxIFRS"] + sorted(k for k in items if SUMMARY_PRETAX.search(k))
    return ([(k, "営業利益") for k in operating] + [(k, "税引前利益") for k in pretax]
            + [("OrdinaryIncome", "経常利益")] + [(k, "経常利益") for k in ordinary_summary])


def basis_values(items, standard, per_employee, ctx_profit, ctx_employees):
    """1つの方法(連結か提出会社)の値。per_employee は1人当たりの人件費(計算できなければ None)。"""
    employees = (items.get("employees") or {}).get(ctx_employees)
    out = {"employees": employees if is_number(employees) and employees > 0 else None,
           "profit_yen": None, "profit_item": None, "profit_kind": None,
           "personnel_yen": None, "value_added_yen": None, "labor_share": None}
    for key, kind in profit_candidates(items, standard, ctx_profit):
        v = (items.get(key) or {}).get(ctx_profit)
        if is_number(v):
            out.update(profit_yen=v, profit_item=key, profit_kind=kind)
            break
    if per_employee is None:
        return out
    if out["employees"] is None:
        out["reason"] = "no_employees"
        return out
    if out["profit_yen"] is None:
        out["reason"] = "no_profit"
        return out
    personnel = per_employee * out["employees"]
    value_added = personnel + out["profit_yen"]
    out.update(personnel_yen=personnel, value_added_yen=value_added)
    if value_added > 0:
        out["labor_share"] = round(personnel / value_added, 6)
    else:
        out["reason"] = "value_added_not_positive"
    return out


def company_values(raw, params, bonus_months=BONUS_MONTHS):
    """1社の元データから、1人当たりの人件費と、連結の方法と提出会社の方法の労働分配率を出す。"""
    items, dei = raw.get("items") or {}, raw.get("dei") or {}
    standard = dei.get("AccountingStandardsDEI") or ""
    flag = dei.get("WhetherConsolidatedFinancialStatementsArePreparedDEI")
    emp = items.get("employees") or {}
    prepared = flag == "true" if flag in ("true", "false") else is_number(emp.get("I"))
    salary = (items.get("avg_salary") or {}).get("IN")
    avg_age = (items.get("avg_age") or {}).get("IN")
    rec = {
        "name": " ".join(unicodedata.normalize("NFKC", raw.get("filerName") or "").split()),
        "edinet_code": raw.get("edinetCode"), "doc_id": raw.get("docID"),
        "period_start": raw.get("periodStart"), "period_end": raw.get("periodEnd"),
        "standard": standard, "consolidated_prepared": prepared,
        "avg_salary_yen": salary if is_number(salary) else None,
        "avg_age": avg_age if is_number(avg_age) else None,
        "age_used": None, "employer_insurance_per_employee_yen": None, "personnel_per_employee_yen": None,
    }
    per = None
    if not is_number(salary):
        rec["reason"] = "no_salary"
    elif not SALARY_MIN <= salary < SALARY_MAX:
        rec["reason"] = "salary_out_of_range"
    elif not is_number(avg_age):
        rec["reason"] = "no_age"
    else:
        age = int(avg_age)  # 小数点以下を切り捨てた年齢
        insurance = employer_insurance(salary, age, params, bonus_months)
        per = round(salary + insurance)
        rec.update(age_used=age, employer_insurance_per_employee_yen=per - salary, personnel_per_employee_yen=per)
    if prepared:
        rec["consolidated"] = basis_values(items, standard, per, "D", "I")
    else:
        rec["consolidated"] = None
    rec["parent"] = basis_values(items, standard, per, "DN", "IN")
    rec["default_basis"] = "consolidated" if prepared else "parent"
    c, p = rec["consolidated"], rec["parent"]
    rec["holding"] = bool(c and c["employees"] and p["employees"] and p["employees"] < HOLDING_RATIO * c["employees"])
    return rec


def site_row(code, rec):
    """site/company.json の1行。並びは SITE_KEYS。"""
    c, p = rec["consolidated"] or {}, rec["parent"]
    kind = lambda b: PROFIT_KINDS.index(b["profit_kind"]) if b.get("profit_kind") else None
    return [code, rec["name"], (rec["period_end"] or "")[:7], STANDARDS.get(rec["standard"], ("", ""))[0],
            (1 if rec["consolidated_prepared"] else 0) + (2 if rec["holding"] else 0),
            rec["avg_salary_yen"] if rec["personnel_per_employee_yen"] is not None else None, rec["personnel_per_employee_yen"],
            c.get("employees"), c.get("profit_yen"), kind(c),
            p.get("employees"), p.get("profit_yen"), kind(p)]


SITE_KEYS = ["code", "name", "period", "standard", "flags", "salary", "personnel",
             "employees", "profit", "profitKind", "parentEmployees", "parentProfit", "parentProfitKind"]
SOURCE = {
    "name": "EDINET(金融庁)。有価証券報告書",
    "credit": "EDINET閲覧(提出)サイトをもとに作成",
    "terms": "公共データ利用規約(第1.0版)に準拠",
    "url": "https://disclosure2.edinet-fsa.go.jp/",
}


def build(companies, updated, params, bonus_months=BONUS_MONTHS):
    """元データ(証券コード → 会社の項目)から、data/company.json と site/company.json の中身を作る。"""
    recs = {code: company_values(companies[code], params, bonus_months) for code in sorted(companies)}
    share = lambda r, b: (r[b] or {}).get("labor_share")
    counts = {
        "companies": len(recs),
        "consolidated_prepared": sum(1 for r in recs.values() if r["consolidated_prepared"]),
        "labor_share_consolidated": sum(1 for r in recs.values() if share(r, "consolidated") is not None),
        "labor_share_parent": sum(1 for r in recs.values() if share(r, "parent") is not None),
        "labor_share_default": sum(1 for r in recs.values() if share(r, r["default_basis"]) is not None),
        "labor_share_over_1_default": sum(1 for r in recs.values() if (share(r, r["default_basis"]) or 0) > 1),
        "holding": sum(1 for r in recs.values() if r["holding"]),
        "no_personnel_per_employee": sum(1 for r in recs.values() if r["personnel_per_employee_yen"] is None),
    }
    data = {
        "description": "上場している会社ごとの、1人当たりの人件費と労働分配率。scripts/build_company.py が、"
                       "data/raw/edinet/companies_*.json から作る。手で編集しない。",
        "source": SOURCE,
        "updated": updated,
        "updated_note": "元データ(data/raw/edinet/companies.json)を更新した日時。",
        "formula": {
            "personnel_per_employee": "1人当たりの人件費 = 平均年間給与 + その給与に対する会社負担の社会保険料(平均年齢の小数点以下を切り捨てた年齢の人として計算する)",
            "personnel": "人件費 = 1人当たりの人件費 × 従業員数",
            "value_added": "付加価値 = 人件費 + 利益",
            "labor_share": "労働分配率 = 人件費 ÷ 付加価値。付加価値が0以下の場合は、計算できないとする",
            "consolidated": "連結の方法: 従業員数は連結(当期末)、利益は連結(当期)。営業利益、税引前利益、経常利益の順に、値がある最初の項目を使う",
            "parent": "提出会社の方法: 従業員数は提出会社(当期末)、利益は提出会社(当期)。営業利益、経常利益の順に、値がある最初の項目を使う",
            "default_basis": "連結財務諸表を作っている会社は連結の方法、作っていない会社は提出会社の方法",
            "holding": f"提出会社の従業員数が、連結の従業員数の{HOLDING_RATIO:.0%}未満の会社に付ける印",
            "salary_range_yen": [SALARY_MIN, SALARY_MAX],
            "bonus_months": bonus_months,
        },
        "approximations": [
            "平均年間給与は、提出会社の従業員の値である。連結の方法では、グループ全体の平均給与の代わりに使う。",
            "連結の従業員数には、海外の子会社の従業員が入る。",
            "会社負担の社会保険料は、2026年の率で計算する。平均年齢の人が1人いるとして計算し、年齢の分布は使わない。",
            "決算期が最も新しい有価証券報告書の値だけを使う。",
        ],
        "reasons": REASONS,
        "counts": counts,
        "companies": recs,
    }
    site = {
        "note": "scripts/build_company.py が作る。手で編集しない。rows は1社が1行で、値の並びは keys のとおり。金額は円。",
        "source": SOURCE["credit"],
        "updated": updated,
        "count": len(recs),
        "keys": SITE_KEYS,
        "standards": {v[0]: v[1] for v in STANDARDS.values()},
        "profitKinds": PROFIT_KINDS,
        "flags": {"1": "連結財務諸表を作っている", "2": "提出会社の従業員数が、連結の従業員数の1割未満"},
        "rows": [site_row(code, r) for code, r in recs.items()],
    }
    return data, site


def read_raw():
    """元データを読む。返り値は (証券コード → 会社の項目, 更新の日時)。"""
    meta = json.loads((RAW / "companies.json").read_text(encoding="utf-8"))
    companies = dict(meta.get("companies") or {})
    for p in sorted(RAW.glob("companies_*.json")):
        companies.update(json.loads(p.read_text(encoding="utf-8"))["companies"])
    return companies, meta.get("updated")


def dump_lines(head, name, entries):
    """head の内容に、name の項目を、1件を1行にして足した JSON の文字列。entries は、行の文字列の一覧。"""
    text = json.dumps(head, ensure_ascii=False, indent=1)
    return text[:text.rindex("}")].rstrip() + f',\n "{name}": ' + entries + "\n}\n"


def write(data, site):
    compact = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    recs = data["companies"]
    lines = "{\n" + ",\n".join(f"  {json.dumps(c)}: {compact(r)}" for c, r in recs.items()) + "\n }"
    (ROOT / "data" / "company.json").write_text(
        dump_lines({k: v for k, v in data.items() if k != "companies"}, "companies", lines), encoding="utf-8")
    rows = "[\n" + ",\n".join(compact(r) for r in site["rows"]) + "\n]"
    head = compact({k: v for k, v in site.items() if k != "rows"})
    text = head[:-1] + ',\n"rows":' + rows + "}\n"
    (ROOT / "site" / "company.json").write_text(text, encoding="utf-8")
    return text, rows


def main():
    companies, updated = read_raw()
    params = json.loads((ROOT / "data" / "params" / "2026.json").read_text(encoding="utf-8"))
    data, site = build(companies, updated, params)
    text, rows = write(data, site)
    c = data["counts"]
    print(f"会社 {c['companies']}社(元データの更新 {updated})")
    print(f"労働分配率を計算できた会社: 連結の方法 {c['labor_share_consolidated']}社、提出会社の方法 {c['labor_share_parent']}社、"
          f"既定の方法 {c['labor_share_default']}社。持株会社の印 {c['holding']}社。1人当たりの人件費を計算できない会社 {c['no_personnel_per_employee']}社")
    for b, name in (("consolidated", "連結の方法"), ("parent", "提出会社の方法")):
        v = sorted(r[b]["labor_share"] for r in data["companies"].values() if r[b] and r[b]["labor_share"] is not None)
        if v:
            print(f"{name}の労働分配率: 最小 {v[0]:.1%}、中央 {v[len(v) // 2]:.1%}、最大 {v[-1]:.1%}")
    n = max(1, len(site["rows"]))
    print(f"site/company.json: {len(text.encode('utf-8'))} バイト。1社当たり {len(rows.encode('utf-8')) / n:.0f} バイト")


if __name__ == "__main__":
    main()
