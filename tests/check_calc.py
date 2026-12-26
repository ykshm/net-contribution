"""site/calc.js の結果を、別に書いた計算と突き合わせる。

使い方: python3 tests/check_calc.py

直近1年の値を、docs/method.md の式に従って Python で計算し直し、一致を確かめる。
累計については、合計の整合(受け取りと渡した額の内訳の和、公的部門の合計)を確かめる。
"""
import json
import math
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
P = json.loads((ROOT / "data/params/2026.json").read_text())
PUB = json.loads((ROOT / "data/public.json").read_text())
LAB = json.loads((ROOT / "data/labor_share.json").read_text())
MED = json.loads((ROOT / "data/medical.json").read_text())
WAGE = json.loads((ROOT / "data/wage_profile.json").read_text())
BONUS_MONTHS = 2.6
failures = []


def run(inp):
    out = subprocess.run(["node", str(ROOT / "tests/run_calc.js")], input=json.dumps(inp),
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def close(name, got, want, tol=1.0):
    ok = abs(got - want) <= tol
    print(f"  {'一致' if ok else '不一致'} {name}: 計算ツール {got:,.0f} / 検算 {want:,.0f}")
    if not ok:
        failures.append(name)


def latest(res, ledger, side, label):
    return res["books"][ledger][side].get(label, {"latest": 0})["latest"]


def latest_sum(res, ledger, side, word):
    """項目名に word を含むものの、直近1年の合計"""
    return sum(v["latest"] for k, v in res["books"][ledger][side].items() if word in k)


def bracket(taxable):
    for top, rate, sub in P["income_tax"]["brackets"]:
        if top is None or taxable <= top:
            return max(0, taxable * rate - sub)


def employee_expected(salary, age, share):
    s = P["employee_social_insurance"]
    monthly = salary / (12 + BONUS_MONTHS)
    bonus = salary - monthly * 12
    pen_base = min(monthly, 650000) * 12 + 2 * min(bonus / 2, 1500000)
    hl_base = min(monthly, 1390000) * 12 + min(bonus, 5730000)
    care = 0.0162 if 40 <= age <= 64 else 0
    split = 0.183 * pen_base + (0.099 + care + 0.0023) * hl_base
    employee = split / 2 + 0.005 * salary
    employer = split / 2 + 0.0085 * salary + 0.0036 * pen_base + 0.0044 * salary
    # 給与所得控除(令和8年分)
    if salary <= 1800000: ded = salary * 0.4 - 100000
    elif salary <= 3600000: ded = salary * 0.3 + 80000
    elif salary <= 6600000: ded = salary * 0.2 + 440000
    elif salary <= 8500000: ded = salary * 0.1 + 1100000
    else: ded = 1950000
    emp_income = max(0, salary - max(740000, ded))
    basic = next(a for top, a in P["income_tax"]["basic_deduction"] if top is None or emp_income <= top)
    taxable = math.floor(max(0, emp_income - employee - basic) / 1000) * 1000
    income_tax = bracket(taxable) * 1.021
    res_base = max(0, emp_income - employee - 430000)
    resident = res_base * 0.10 + (4000 if res_base > 0 else 0)
    forest = 1000 if res_base > 0 else 0
    disposable = salary - employee - income_tax - resident - forest
    spending = disposable * PUB["consumption_propensity"]["value"]
    std, red = spending * 0.65 / 1.10, spending * 0.20 / 1.08
    personnel = salary + employer
    return dict(employee=employee, employer=employer, income_tax=income_tax, resident=resident, forest=forest,
                ct_national=std * 0.078 + red * 0.0624, ct_local=std * 0.022 + red * 0.0176,
                personnel=personnel, contribution=personnel / share)


def check_employee():
    print("例1: 1980年生まれ、大学卒、自動車製造業、資本金10億円以上、年収1,200万円、愛知県")
    inp = dict(birthYear=1980, education="大学", school=dict(elementary="public", junior_high="public", high="public"),
               university="private", work="employee", income=12000000, industry="123", size="25", pref="23000", filed=True)
    res = run(inp)
    age = 2026 - 1980
    share = LAB["industries"]["123"]["by_size"]["25"]["share"]
    e = employee_expected(12000000, age, share)
    close("社会保険料(本人分)", latest_sum(res, "social", "paid", "(本人分)"), e["employee"])
    close("社会保険料(会社分)", latest_sum(res, "social", "paid", "(会社分)"), e["employer"])
    close("所得税", latest(res, "national", "paid", "所得税"), e["income_tax"])
    close("住民税", latest(res, "local", "paid", "住民税"), e["resident"])
    close("消費税(国の分)", latest(res, "national", "paid", "消費税(国の分)"), e["ct_national"])
    close("消費税(地方の分)", latest(res, "local", "paid", "消費税(地方の分)"), e["ct_local"])
    close("寄与(付加価値)", latest(res, "work", "paid", "寄与(付加価値)"), e["contribution"])
    close("勤め先の収支(直近1年)", res["totals"]["work"]["balance"]["latest"], e["contribution"] - e["personnel"])
    close("国の受け取り(直近1年)", res["totals"]["national"]["received"]["latest"], PUB["central"]["common_cost_per_capita_yen"])
    close("自治体の受け取り(直近1年)", res["totals"]["local"]["received"]["latest"],
          PUB["local"]["by_pref"]["23000"]["common_cost_per_capita_yen"])
    close("医療の給付(直近1年)", latest(res, "social", "received", "医療の給付"),
          MED["by_age"]["45～49歳"]["benefit_per_capita_yen"])
    # 累計: 学校と大学の受け取り
    sc = PUB["school"]
    school = 6 * sc["elementary"]["per_pupil_yen"] + 3 * sc["junior_high"]["per_pupil_yen"] + 3 * sc["high"]["per_pupil_yen"]
    close("公立学校の経費(累計)", sum(v["total"] for k, v in res["books"]["local"]["received"].items() if k.startswith("公立")), school)
    close("私立大学への補助(累計)", res["books"]["national"]["received"]["私立大学への補助"]["total"],
          4 * PUB["university"]["private"]["per_student_yen"])
    close("国の個人に切り分けられない支出(累計)", res["books"]["national"]["received"]["個人に切り分けられない支出"]["total"],
          (age + 1) * PUB["central"]["common_cost_per_capita_yen"])
    # 累計: 過去の年収の推計(30歳の年の給与を別に計算して、合計に含まれることを確かめる代わりに、給与の累計を再計算)
    w = WAGE["annual_income_yen"]["大学"]
    def grp(a):
        for name in w:
            lo = 0 if name.startswith("～") else int(name[:2])
            hi = 19 if name.startswith("～") else (999 if name.endswith("歳～") else int(name[3:5]))
            if lo <= a <= hi: return name
    total_salary = sum(12000000 * w[grp(a)] / w[grp(age)] for a in range(22, age + 1))
    close("給与(額面)の累計", res["books"]["work"]["received"]["給与(額面)"]["total"], total_salary, tol=5)
    # 整合: 年齢ごとの額の合計が累計と一致し、計算式の金額が内訳の直近1年と一致する
    for k, name in (("work", "勤め先"), ("national", "国"), ("local", "自治体"), ("social", "社会保険")):
        close(f"年ごとの収支の合計({name})", sum(r["balance"][k] for r in res["byAge"]), res["totals"][k]["balance"]["total"])
    step_tax = next(x["amount"] for x in res["steps"] if x["label"] == "所得税")
    close("計算式の所得税", step_tax, latest(res, "national", "paid", "所得税"))
    step_ins = sum(x["amount"] for x in res["steps"] if x["ledger"] == "social" and x["side"] == "paid")
    close("計算式の保険料の合計", step_ins, res["totals"]["social"]["paid"]["latest"])
    # 整合: 公的部門の合計
    pub = sum(res["totals"][k]["balance"]["total"] for k in ("national", "local", "social"))
    close("公的部門の収支(累計)", res["publicBalance"]["total"], pub)
    return res


def check_self():
    print("例2: 1975年生まれ、高校卒、自営業、付加価値500万円、島根県")
    inp = dict(birthYear=1975, education="高校", school=dict(elementary="public", junior_high="public", high="public"),
               university="private", work="self", valueAdded=5000000, pref="32000", filed=True)
    res = run(inp)
    age = 2026 - 1975
    n = P["national_health_insurance"]
    base = 5000000 - 430000
    health = sum(min(n["cap_yen"][k], base * n["income_rate"][k] + n["per_capita_yen"][k])
                 for k in ("medical", "support", "child", "care"))  # 51歳なので介護分あり
    pension = 17920 * 12
    close("国民健康保険の保険料", latest_sum(res, "social", "paid", "国民健康保険"), health)
    close("国民年金の保険料", latest(res, "social", "paid", "国民年金"), pension)
    ins = health + pension
    basic = next(a for top, a in P["income_tax"]["basic_deduction"] if top is None or 5000000 <= top)
    taxable = math.floor((5000000 - ins - basic) / 1000) * 1000
    close("所得税", latest(res, "national", "paid", "所得税"), bracket(taxable) * 1.021)
    close("住民税", latest(res, "local", "paid", "住民税"), (5000000 - ins - 430000) * 0.10 + 4000)
    close("個人事業税", latest(res, "local", "paid", "個人事業税"), (5000000 - 2900000) * 0.05)
    close("付加価値(直近1年)", latest(res, "work", "paid", "付加価値"), 5000000)


def check_unfiled_and_none():
    print("例3: 申告していない自営業と、働いたことがない人")
    school = dict(elementary="public", junior_high="public", high="public")
    res = run(dict(birthYear=1996, education="高校", school=school, university="private", work="self",
                   valueAdded=6000000, pref="13000", filed=False))
    close("申告なし: 所得税", latest(res, "national", "paid", "所得税"), 0)
    close("申告なし: 住民税", latest(res, "local", "paid", "住民税"), 0)
    close("申告なし: 社会保険に渡した額(累計)", res["totals"]["social"]["paid"]["total"], 0)
    spending = 6000000 * PUB["consumption_propensity"]["value"]
    close("申告なし: 消費税(国の分)", latest(res, "national", "paid", "消費税(国の分)"),
          spending * 0.65 / 1.10 * 0.078 + spending * 0.20 / 1.08 * 0.0624)
    res = run(dict(birthYear=1990, education="高校", school=school, university="private", work="none",
                   pref="13000", filed=True))
    close("働いたことがない: 勤め先の渡した額(累計)", res["totals"]["work"]["paid"]["total"], 0)
    close("働いたことがない: 国に渡した額(累計)", res["totals"]["national"]["paid"]["total"], 0)


if __name__ == "__main__":
    r = check_employee()
    check_self()
    check_unfiled_and_none()
    t = r["totals"]
    print("例1の収支(万円): " + "、".join(
        f"{name} 累計{t[k]['balance']['total']/1e4:,.0f} 直近{t[k]['balance']['latest']/1e4:,.0f}"
        for k, name in (("work", "勤め先"), ("national", "国"), ("local", "自治体"), ("social", "社会保険"))))
    if failures:
        sys.exit(f"不一致: {failures}")
    print("すべて一致")
