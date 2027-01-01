"""site/calc.js の結果を、別に書いた計算と突き合わせる。

使い方: python3 tests/check_calc.py

直近1年の値を、docs/method.md の式に従って Python で計算し直し、一致を確かめる。
累計については、合計の整合(受け取りと渡した額の内訳の和、公的部門の合計)を確かめる。
「渡した額をその年の制度で計算する」場合(docs/method.md の8章)は、1995年、1998年、2005年、2015年の税と保険料を、
調べた表(data/raw/history_research.json)と、出典を読んで手で書いた値(雇用保険、児童手当拠出金、介護保険の料率、減税)から
別に計算して突き合わせる。
医療費の割合(7.2)と、児童手当をその年の制度で計算する場合(9.6)は、check_medical_ratio と check_children_history で確かめる。
住んだ場所を期間ごとに入れる場合(6.1、6.4、6.5、6.6、9.3)は、check_places で確かめる。
たばこ、酒、ガソリン、自動車にかかる税(5.5)は、check_excise で、data/params/2026.json の値から別に計算した額と突き合わせる。
data/params/2026.json の値そのものも、調べた表(data/raw/taxes_research.json)と突き合わせる。
児童手当は、調べた表(data/raw/children_research.json)から、build_history.py と site/history.js を通さずに計算し直す。
check_additions では、子どもの分を18歳の年までにすること(9.1)、申告していない会社員(3.8)、働き始めた年齢(3.3)、
画面が比較の相手を65歳以上でも出すこと(12章)、保育所の公定価格(9.4)、高校の就学支援金の所得制限(9.7)、配電線の建設費の目安(6.7)を確かめる。
保育所と就学支援金と配電線の値は、調べた表(data/raw/childcare_school_research.json)から、data/params/2026.json、build_history.py、
site/history.js を通さずに読んで計算し直す。
check_elderly では、年金にかかる所得税と住民税(公的年金等控除)、65歳以上の介護保険料、75歳以上の後期高齢者医療の保険料、
働いていない年の国民健康保険、介護の給付、65歳以上の人の比較の相手を確かめる。速算表、段階、料率は、調べた表
(data/raw/elderly_research.json)から、data/params/2026.json と site/data.js を通さずに読んで計算し直す。
介護の給付は、data/care.json の額と、調べた表の保険給付額 ÷ 人口の両方と突き合わせる。
check_receipts_history では、「その年の制度で計算する」場合に受け取った額を各年の値にする計算(8.8)を確かめる。年ごとの額は
data/receipts_history.json から、消費者物価指数は統計ダッシュボードの系列から、site/receipts_history.js と site/data.js を通さずに読む。
check_funding では、受け取った額の財源(11.5)を確かめる。財源の区分の額は、data/raw/sna_gfs.json から、data/allocation.json と
site/data.js を通さずに計算し直す。check_income_history では、過去の年収の入力(3.3)を確かめる。賃金の指数は、
統計ダッシュボードの系列(data/raw/dashboard_history_wage_*.json)から、build_history.py と site/history.js を通さずに読む。
check_lifetime では、これからの年の見込みと生涯の収支(3.9)を確かめる。生存数は、生命表の写し(data/raw/life_table.json)から、
build_lifetime.py と site/lifetime.js を通さずに読む。これからの各年の額は、会社員の年と、年金を受けて働いていない年を、Python で別に計算する。
check_spouse では、扶養していた配偶者(3.10)を確かめる。配偶者控除の額は、出典の額(docs/method.md の 3.10 の表)を検算の中に書き、
data/params/2026.json の表と突き合わせてから、所得税と住民税を別に計算する。
check_consumption では、消費の割合(5.3)を確かめる。年収の階級ごとの値は、data/consumption.json から、site/consumption.js を通さずに読み、
点の上、点の間、端の外の値と、会社員、年金を受けている人、その年の制度、これからの年、配偶者の年金の消費税を、別に計算する。
check_doc_examples では、docs/method.md の例(3.3、3.9、3.10、8.7、12章、付録Aの A.5 から A.14)に書いた数字が、計算ツールの結果と同じであることを確かめる。
check_company では、会社ごとの労働分配率(4.5)を確かめる。元データは、固定した写し(tests/fixtures/company_sample.json)だけを使い、
毎日変わる data/raw/edinet/ と site/company.json は読まない。scripts/build_company.py の式と、計算ツールの各年の寄与を、別に計算する。
check_invariants では、乱数の種を固定して作った400件の入力で、結果のどの値も有限で、合計の関係(収支、年齢ごとの和、財源の和、
生涯 = 現在まで + これから)が成り立つことと、境界の入力、単調性、画面の欄の並びを確かめる。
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
# 消費の割合(docs/method.md の 5.3)。年収の階級ごとの値は、data/consumption.json から、site/consumption.js を通さずに読む
CONS = json.loads((ROOT / "data/consumption.json").read_text())
CONS_HEAD_ALL = sorted(CONS["households"][CONS["rule"]["series"]]["classes"], key=lambda c: c["x_man"])
# 補う点から外す階級(data/consumption.json の rule.exclude)を除いた点
CONS_EXCLUDE = [e["label"] for e in CONS["rule"]["exclude"] if e["series"] == CONS["rule"]["series"]]
CONS_HEAD = [c for c in CONS_HEAD_ALL if c["label"] not in CONS_EXCLUDE]
CONS_RETIRED = CONS["retired"]["values"][CONS["rule"]["retired"]]["ratio"]
CONS_RETIRED_SHARES = CONS["retired"]["futari_mushoku_shares"]
CONS_AVERAGE_SHARES = CONS["base"]["shares"]


def cons_interpolate(x_man, value):
    """世帯主の定期収入階級別の系列(外す階級を除いた点)の、年収 x_man(万円)の位置の値。点の間は直線、端の外は端の値。value は階級から値を取る関数"""
    c = CONS_HEAD
    if x_man <= c[0]["x_man"]:
        return value(c[0])
    if x_man >= c[-1]["x_man"]:
        return value(c[-1])
    i = next(k for k in range(1, len(c)) if c[k]["x_man"] >= x_man)
    lo, hi = c[i - 1], c[i]
    return value(lo) + (value(hi) - value(lo)) * (x_man - lo["x_man"]) / (hi["x_man"] - lo["x_man"])


def cons_rule(income=0, retired=False, mode="income"):
    """消費の割合と、標準税率、軽減税率の対象の割合。income は年収(今の賃金の水準の額、円。働いていて年金も受け取っている年は、年金の年額を足した額)。
    retired は、給与がなく年金を受け取っている年。
    返す値: (消費の割合, 標準税率の対象の割合, 軽減税率の対象の割合)"""
    base = PUB["consumption_propensity"]["value"]
    if mode == "income" and retired:
        return base * CONS_RETIRED, CONS_RETIRED_SHARES["standard"], CONS_RETIRED_SHARES["reduced"]
    if mode == "income" and income > 0:
        x = income / 10000
        return (base * cons_interpolate(x, lambda c: c["ratio"]), cons_interpolate(x, lambda c: c["shares"]["standard"]),
                cons_interpolate(x, lambda c: c["shares"]["reduced"]))
    return base, CONS_AVERAGE_SHARES["standard"], CONS_AVERAGE_SHARES["reduced"]


def cons_tax(disposable, income=0, retired=False, mode="income", rate=None):
    """消費税(国の分, 地方の分)。rate は (標準税率の国の分, 地方の分, 軽減税率の国の分, 地方の分)。省略すると2026年の率"""
    propensity, standard, reduced = cons_rule(income, retired, mode)
    sn, sl, rn, rl = rate or (0.078, 0.022, 0.0624, 0.0176)
    spending = max(0, disposable) * propensity
    std, red = spending * standard / (1 + sn + sl), spending * reduced / (1 + rn + rl)
    return std * sn + red * rn, std * sl + red * rl


def run(inp):
    out = subprocess.run(["node", str(ROOT / "tests/run_calc.js")], input=json.dumps(inp),
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def run_without_receipts(inp):
    """受け取った額の年ごとの系列(site/receipts_history.js)を読み込まない環境で計算する。"""
    script = ("for (const f of ['data', 'consumption', 'muni', 'school', 'history', 'calc']) require(process.argv[1] + '/site/' + f + '.js');"
              "let t = ''; process.stdin.on('data', (c) => (t += c)); process.stdin.on('end', () => "
              "process.stdout.write(JSON.stringify(globalThis.NC.compute(JSON.parse(t)))));")
    out = subprocess.run(["node", "-e", script, str(ROOT)], input=json.dumps(inp), capture_output=True, text=True, check=True).stdout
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


def employee_expected(salary, age, share, mode="income"):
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
    ct_national, ct_local = cons_tax(disposable, salary, mode=mode)
    personnel = salary + employer
    return dict(employee=employee, employer=employer, income_tax=income_tax, resident=resident, forest=forest,
                ct_national=ct_national, ct_local=ct_local, disposable=disposable,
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
    close("申告なし: 消費税(国の分)", latest(res, "national", "paid", "消費税(国の分)"), cons_tax(6000000, 6000000)[0])
    res = run(dict(birthYear=1990, education="高校", school=school, university="private", work="none",
                   pref="13000", filed=True))
    close("働いたことがない: 勤め先の渡した額(累計)", res["totals"]["work"]["paid"]["total"], 0)
    close("働いたことがない: 国に渡した額(累計)", res["totals"]["national"]["paid"]["total"], 0)


def check_options():
    print("例4: 選べる仮定(例1と同じ人。所得に比例させて配り、年金の受給権を入れる)")
    raw = ROOT / "data/raw"
    inc = json.loads((raw / "sna_income.json").read_text())
    def item(label):
        return next(i for i in inc["items"] if i["label"] == label)["values"][inc["years"].index(2025)]
    per_capita = round((item("(1)賃金・俸給") + item("(2)混合所得(純)")) * 1e9 / PUB["population"]["national"])
    base = dict(birthYear=1980, education="大学", school=dict(elementary="public", junior_high="public", high="public"),
                university="private", work="employee", income=12000000, industry="123", size="25", pref="23000", filed=True)
    plain = run(base)
    res = run(dict(base, options=dict(commonAlloc="income", pensionRights=True)))
    age = 2026 - 1980
    central = PUB["central"]["common_cost_per_capita_yen"]
    local = PUB["local"]["by_pref"]["23000"]["common_cost_per_capita_yen"]
    close("所得比例: 国の個人に切り分けられない支出(直近1年)",
          latest(res, "national", "received", "個人に切り分けられない支出"), central * 12000000 / per_capita)
    close("所得比例: 自治体の個人に切り分けられない支出(直近1年)",
          latest(res, "local", "received", "個人に切り分けられない支出"), local * 12000000 / per_capita)
    salary_total = plain["books"]["work"]["received"]["給与(額面)"]["total"]
    close("所得比例: 国の個人に切り分けられない支出(累計)",
          res["books"]["national"]["received"]["個人に切り分けられない支出"]["total"], central * salary_total / per_capita, tol=5)
    # 年金の受給権
    monthly = 12000000 / (12 + BONUS_MONTHS)
    bonus = 12000000 - monthly * 12
    pen_base = min(monthly, 650000) * 12 + 2 * min(bonus / 2, 1500000)
    close("受給権(報酬比例の分、直近1年)", latest(res, "social", "received", "年金の受給権(報酬比例の分)"), pen_base * 5.481 / 1000 * 22.1)
    close("受給権(基礎年金の分、直近1年)", latest(res, "social", "received", "年金の受給権(基礎年金の分)"), 70608 * 12 / 40 * 22.1)
    close("受給権(基礎年金の分、累計)", res["books"]["social"]["received"]["年金の受給権(基礎年金の分)"]["total"],
          (age - 22 + 1) * 70608 * 12 / 40 * 22.1)
    close("渡した額は仮定によらず同じ", res["publicPaid"]["total"], plain["publicPaid"]["total"])
    # 行き先: 公的部門の支出の構成比を、元の表から計算し直す
    cofog = json.loads((raw / "sna_cofog.json").read_text())
    rows = {i["code"]: i["values"]["2024"] for i in cofog["items"]}
    gfs = json.loads((raw / "sna_gfs.json").read_text())
    interest = next(i for i in gfs["items"] if i["code"] == "24")["values"]["一般政府"][gfs["years"].index(2024)]
    total = sum(rows["total"][1:]) + interest
    dest = {d["key"]: d for d in res["destinations"]}
    paid = res["publicPaid"]["total"]
    close("行き先: 老齢(現金の給付)", dest["pension"]["total"], paid * rows["10.2"][4] / total, tol=paid * 2e-6)
    close("行き先: 防衛", dest["defense"]["total"], paid * sum(sum(rows[c][1:]) for c in ("2.1", "2.2", "2.3", "2.5")) / total, tol=paid * 2e-6)
    close("行き先: 利子の支払い", dest["interest"]["total"], paid * interest / total, tol=paid * 2e-6)
    close("行き先の合計 = 渡した額", sum(d["total"] for d in res["destinations"]), paid, tol=paid * 2e-5)
    close("内訳の合計 = 個人に切り分けられない支出", sum(d["total"] for d in res["commonBreakdown"]), res["common"]["total"],
          tol=res["common"]["total"] * 2e-5)
    close("公的部門の収支の差 = 受け取りの差",
          plain["publicBalance"]["total"] - res["publicBalance"]["total"],
          sum(res["totals"][k]["received"]["total"] - plain["totals"][k]["received"]["total"] for k in ("national", "local", "social")))
    # 全員のための支出だけ所得に比例させる場合
    alloc = json.loads((ROOT / "data/allocation.json").read_text())["functions"]["items"]
    all_share = sum(f["shared_yen"] for f in alloc if f["target"] == "全員") / sum(f["shared_yen"] for f in alloc)
    mixed = run(dict(base, options=dict(commonAlloc="mixed")))
    want = central * (all_share * 12000000 / per_capita + 1 - all_share)
    close("一部を所得比例: 国の個人に切り分けられない支出(直近1年)",
          latest(mixed, "national", "received", "個人に切り分けられない支出"), want, tol=want * 2e-5)
    close("一部を所得比例: 内訳の合計", sum(d["total"] for d in mixed["commonBreakdown"]), mixed["common"]["total"],
          tol=mixed["common"]["total"] * 2e-5)
    eq, inc_ = plain["common"]["total"], res["common"]["total"]
    close("一部を所得比例: 累計は均等割りと所得比例の加重平均", mixed["common"]["total"],
          all_share * inc_ + (1 - all_share) * eq, tol=eq * 2e-5)
    # 17歳までを別の都道府県で過ごした場合
    moved = run(dict(base, pref="13000", prefGrown="37000"))
    lp = PUB["local"]["by_pref"]
    close("育った都道府県: 自治体の個人に切り分けられない支出(累計)",
          moved["books"]["local"]["received"]["個人に切り分けられない支出"]["total"],
          18 * lp["37000"]["common_cost_per_capita_yen"] + (age - 17) * lp["13000"]["common_cost_per_capita_yen"])
    # 市区町村を選んだ場合: 指数を元のデータから計算し直す
    rawm = json.loads((raw / "dashboard_municipal.json").read_text())
    regs = {k: v for k, v in rawm["regions"].items()}
    popsum = sum(r["population"] for r in regs.values())
    nat = (sum(v for k, v in rawm["pref_total"].items() if k != "00000") + sum(r["total"] for r in regs.values())) * 1000 / popsum
    def muni_index(code):
        pc = code[:2] + "000"
        ppop = sum(r["population"] for k, r in regs.items() if k[:2] == code[:2])
        return (rawm["pref_total"][pc] * 1000 / ppop + regs[code]["total"] * 1000 / regs[code]["population"]) / nat
    village = run(dict(base, pref="07000", muni="07364"))
    want = PUB["local"]["common_cost_per_capita_national_yen"] * muni_index("07364")
    close("市区町村(檜枝岐村): 自治体の個人に切り分けられない支出(直近1年)",
          latest(village, "local", "received", "個人に切り分けられない支出"), want, tol=want * 1e-4)
    # 住所から割り出した道路の費用: 単価を道路統計年報の値から計算し直す
    rs = json.loads((raw / "road_stats.json").read_text())
    unit = rs["municipal_road_spending"]["by_payer"]["計"] * 1000 / rs["municipal_road_length_m"]
    remote = run(dict(base, pref="36000", muni="36208", road=dict(metersPerPerson=673.0)))
    close("道路: 本人の費用(直近1年)", latest(remote, "local", "received", "住所から割り出した道路の費用"), 673.0 * unit, tol=100)
    close("道路: 平均の差し引き(直近1年)", latest(remote, "local", "received", "平均の道路の費用(差し引き)"),
          -regs["36208"]["roads"] * 1000 / regs["36208"]["population"], tol=1)
    without = run(dict(base, pref="36000", muni="36208"))
    close("道路: 自治体の受け取りの差(累計)",
          remote["totals"]["local"]["received"]["total"] - without["totals"]["local"]["received"]["total"],
          (age + 1) * (673.0 * unit - regs["36208"]["roads"] * 1000 / regs["36208"]["population"]), tol=5000)
    # 子ども: 児童手当を別に計算する(2010年、2017年、2026年生まれ。親は1980年生まれ)
    kids = [2010, 2017, 2026]
    fam = run(dict(base, children=kids))
    want = 0
    for by in kids:
        for ca in range(0, min(2026 - by, 18) + 1):
            rank = sum(1 for o in kids if o <= by and by + ca - o <= 22)
            want += 12 * (30000 if rank >= 3 else 15000 if ca < 3 else 10000)
    close("子ども: 児童手当(累計)", fam["children"]["items"]["児童手当"]["total"], want)
    close("子ども: 出産育児一時金(累計)", fam["children"]["items"]["出産育児一時金"]["total"], 3 * 500000)
    close("子ども: 入れない場合は本人の収支が変わらない", fam["publicBalance"]["total"], plain["publicBalance"]["total"])
    half = run(dict(base, children=kids, options=dict(childrenShare=0.5)))
    close("子ども: 半分を入れた場合の収支の差", plain["publicBalance"]["total"] - half["publicBalance"]["total"],
          0.5 * sum(v["total"] for v in fam["children"]["items"].values()))
    alone = run(dict(birthYear=2010, education="高校", school=base["school"], university="private", work="none", pref="23000", filed=True))
    close("子ども: 子どもへの支出は、その子を1人で計算した受け取りと同じ",
          sum(alone["totals"][k]["received"]["total"] for k in ("national", "local", "social")),
          sum(v["total"] for k, v in run(dict(base, children=[2010]))["children"]["items"].items() if k not in ("児童手当", "出産育児一時金")))
    # 国道と都道府県道も割り当てる場合
    o = rs["other_roads"]
    unit_n = o["national"]["spending_thousand_yen"] * 1000 / o["national"]["length_m"]
    unit_p = o["prefectural"]["spending_thousand_yen"] * 1000 / o["prefectural"]["length_m"]
    wide = run(dict(base, pref="36000", muni="36208", road=dict(metersPerPerson=673.0, prefectural=80.7, national=203.4),
                    options=dict(roadScope="all")))
    close("道路: 国道の本人の費用(直近1年)", latest(wide, "national", "received", "住所から割り出した国道の費用"), 203.4 * unit_n, tol=100)
    close("道路: 都道府県道の本人の費用(直近1年)", latest(wide, "local", "received", "住所から割り出した都道府県道の費用"), 80.7 * unit_p, tol=100)
    close("道路: 国道の平均の差し引き(直近1年)", latest(wide, "national", "received", "平均の国道の費用(差し引き)"),
          -o["national"]["spending_thousand_yen"] * 1000 / popsum, tol=1)
    close("道路: 範囲を広げない場合は変わらない",
          run(dict(base, pref="36000", muni="36208", road=dict(metersPerPerson=673.0, prefectural=80.7, national=203.4)))["publicBalance"]["total"],
          remote["publicBalance"]["total"])
    # 学校: 市区町村を選ぶと、その市区町村の1人当たりの経費を使う
    sm = json.loads((ROOT / "data/school_municipal.json").read_text())["regions"]["36208"]
    sch = run(dict(base, pref="13000", muni="13112", prefGrown="36000", muniGrown="36208"))
    close("学校: 小学校(育った市区町村の額 × 6年)", sch["books"]["local"]["received"]["公立小学校"]["total"],
          6 * sm["elementary"]["per_pupil_yen"], tol=6)
    close("学校: 中学校(育った市区町村の額 × 3年)", sch["books"]["local"]["received"]["公立中学校"]["total"],
          3 * sm["junior_high"]["per_pupil_yen"], tol=3)
    # すでに年金を受けている人には受給権を計上しない
    res = run(dict(birthYear=1950, education="高校", school=base["school"], university="private", work="none", stopAge=65,
                   lastIncome=5000000, pension=dict(annual=1800000, startAge=65), pref="13000", filed=True,
                   options=dict(commonAlloc="equal", pensionRights=True)))
    close("受給中: 受給権の計上なし", latest_sum(res, "social", "received", "受給権")
          + sum(v["total"] for k, v in res["books"]["social"]["received"].items() if "受給権" in k), 0)


def check_history():
    """渡した額をその年の制度で計算する場合。build_history.py と site/history.js を通さずに、調べた表と、出典を読んで手で書いた値から計算し直す。"""
    print("例5: 渡した額をその年の制度で計算する(1965年生まれ、大学卒、会社員、年収900万円、全産業・全規模、東京都)")
    raw = ROOT / "data/raw"
    HR = json.loads((raw / "history_research.json").read_text())

    def idx(name):
        return {int(v["time"][:4]): v["value"] for v in json.loads((raw / f"dashboard_history_{name}.json").read_text())["values"]}
    cpi = idx("cpi_total")
    male = {**idx("wage_male_to2019"), **idx("wage_male")}
    female = {**idx("wage_female_to2019"), **idx("wage_female")}
    wage = {y: (male[y] + female[y]) / 2 for y in male}
    w_last, c_last = max(wage), max(cpi)

    def row_at(rows, ym):
        """ "YYYY-MM" の月に当たる行。from と to は "YYYY-MM" か "YYYY-MM-DD"。"""
        for r in rows:
            if r["from"][:7] <= ym and (r["to"] is None or ym <= r["to"][:7]):
                return r

    def mean(f, y):
        return sum(f(f"{y}-{m:02d}") for m in range(1, 13)) / 12

    def year_row(rows, y):
        for r in rows:
            if int(r["from"]) <= y and (r["to"] is None or y <= int(r["to"])):
                return r

    def steps_tax(x, steps):
        """超過累進: [{up_to, rate}] の区分ごとに税額を足す。"""
        tax, low = 0, 0
        for st in steps:
            top = st["up_to"] if st["up_to"] is not None else float("inf")
            if x > low:
                tax += (min(x, top) - low) * st["rate"]
            low = top
        return tax

    pen = HR["employees_pension_rate"]
    hl = HR["health_insurance_rate"]
    # 年ごとに、出典を読んで手で書いた値(1995、1998、2005年は、data/history.json と調べた表を通さない)。
    #   emp: 雇用保険の料率(労働者, 事業主)。厚生労働省「雇用保険料率及び国庫負担の推移」の表。1993〜2000年度は 4/1000 と 7.5/1000、
    #        2002年10月〜2004年度は 7/1000 と 10.5/1000、2005・2006年度は 8/1000 と 11.5/1000。年度は4月から翌年3月
    #   child: 児童手当拠出金の率。政府の答弁書(内閣衆質169第459号)。1993〜2002年度は 1.1/1000、2003〜2006年度は 0.9/1000
    #   care: 介護保険の料率(月ごと)。制度は2000年4月から。2004年度は 11.1/1000、2005年度は 12.5/1000(適用の月は未確認で、4月分からとして当てる)
    #   cut: 所得税の減税。財務省『平成財政史』。1995年分は特別減税(税額の15%、上限5万円)、1998年分は定額の特別減税(本人38,000円。税額まで)。
    #        2005年分は定率減税(税額の20%、上限25万円)
    #   rcut: 住民税の減税。1995年度は所得割額の15%(上限2万円)、1998年度は定額(本人17,000円)、2005年度は15%(上限4万円)
    #   ded_cap: 給与所得控除の上限。health_cap: 健康保険の標準報酬月額の上限。per_capita: 住民税の均等割(道府県民税 + 人口5万人以上50万人未満の市)
    care_rows = HR["care_insurance_rate"]["table"]
    HAND = {
        1995: dict(emp=lambda ym: (0.004, 0.0075), child=0.0011, care=lambda ym: 0, cut=("rate", 0.15, 50000), rcut=("rate", 0.15, 20000),
                   ded_cap=None, health_cap=980000, per_capita=700 + 2000),
        1998: dict(emp=lambda ym: (0.004, 0.0075), child=0.0011, care=lambda ym: 0, cut=("amount", 38000), rcut=("amount", 17000),
                   ded_cap=None, health_cap=980000, per_capita=1000 + 2500),
        2005: dict(emp=lambda ym: (0.007, 0.0105) if ym <= "2005-03" else (0.008, 0.0115), child=0.0009,
                   care=lambda ym: 0.0111 if ym <= "2005-03" else 0.0125, cut=("rate", 0.2, 250000), rcut=("rate", 0.15, 40000),
                   ded_cap=None, health_cap=980000, per_capita=1000 + 3000),
        2015: dict(emp=lambda ym: (0.005, 0.0085), child=0.0015, care=lambda ym: row_at(care_rows, ym)["rate"], cut=None, rcut=None,
                   ded_cap=2450000, health_cap=1210000, per_capita=1500 + 3500),
    }

    def reduce(tax, cut):
        """税額から引く減税の後の税額。cut は ("rate", 率, 上限)、("amount", 定額)、None のどれか。定額は税額まで。"""
        if not cut:
            return tax
        return tax - (min(tax * cut[1], cut[2]) if cut[0] == "rate" else min(tax, cut[1]))

    def expected(y, salary, age, level):
        h = HAND[y]
        total_pay = lambda ym: ym >= "2003-04"  # 総報酬制
        monthly = salary / (12 + BONUS_MONTHS)
        bonus = salary - monthly * 12
        pen_rate = mean(lambda ym: row_at(pen["table"], ym)["rate"], y)
        pen_bonus_rate = mean(lambda ym: row_at(pen["table"], ym)["rate"] if total_pay(ym)
                              else 0.01 if "1995-04" <= ym <= "2003-03" else 0, y)
        pen_cap = mean(lambda ym: row_at(pen["monthly_remuneration_cap"]["table"], ym)["cap"], y)
        pm = min(monthly, pen_cap) * 12
        pb = 2 * min(bonus / 2, 1500000) if y >= 2003 else bonus
        pension = pen_rate * pm + pen_bonus_rate * pb
        hm = min(monthly, h["health_cap"]) * 12
        hb = min(bonus, 5730000) if y >= 2003 else 0  # 2003年3月までは賞与に健康保険料と介護保険料をかけない
        health = mean(lambda ym: row_at(hl["table"], ym)["rate"], y) * (hm + hb)
        care = mean(h["care"], y) * (hm + hb) if 40 <= age <= 64 else 0
        child = h["child"] * (pm + (pb if y >= 2003 else 0))
        split = pension + health + care
        employee = split / 2 + mean(lambda ym: h["emp"](ym)[0], y) * salary
        employer = split / 2 + mean(lambda ym: h["emp"](ym)[1], y) * salary + child + 0.0044 * salary
        # 給与所得控除(1995〜2019年分の算式)
        if salary <= 1800000: ded = max(650000, salary * 0.4)
        elif salary <= 3600000: ded = salary * 0.3 + 180000
        elif salary <= 6600000: ded = salary * 0.2 + 540000
        elif salary <= 10000000: ded = salary * 0.1 + 1200000
        else: ded = salary * 0.05 + 1700000
        if h["ded_cap"]: ded = min(ded, h["ded_cap"])
        income = salary - ded
        # 所得税: その年の税率表、基礎控除38万円、特別減税か定率減税、復興特別所得税
        taxable = math.floor(max(0, income - employee - 380000) / 1000) * 1000
        base_tax = reduce(steps_tax(taxable, year_row(HR["income_tax_brackets"]["table"], y)["brackets"]), h["cut"])
        income_tax = base_tax * (1.021 if y >= 2013 else 1)
        # 住民税: y年度分の税率表、基礎控除33万円、減税、均等割
        rt = HR["resident_tax"]
        res_base = max(0, income - employee - 330000)
        levy = reduce(steps_tax(res_base, year_row(rt["income_levy_rate"]["table"], y)["combined"]), h["rcut"])
        resident = levy + (h["per_capita"] if res_base > 0 else 0)
        # 消費税
        ct = row_at(HR["consumption_tax"]["table"], f"{y}-06")  # この4つの年は、年の途中に率の変更がない
        # 消費の割合と支出の割合は、今の賃金の水準の年収(level)の位置の値(2025年の値を全期間に使う)。率はその年の値
        ct_n, ct_l = cons_tax(salary - employee - income_tax - resident, level, rate=(ct["national"], ct["local"], ct["national"], ct["local"]))
        return dict(pension=pension, employee=employee, employer=employer, income_tax=income_tax, resident=resident,
                    consumption=ct_n + ct_l, ct_national=ct_n)

    w = WAGE["annual_income_yen"]["大学"]
    def grp(a):
        for name in w:
            lo = 0 if name.startswith("～") else int(name[:2])
            hi = 19 if name.startswith("～") else (999 if name.endswith("歳～") else int(name[3:5]))
            if lo <= a <= hi: return name

    def person(birth, income):
        return dict(birthYear=birth, education="大学", school=dict(elementary="public", junior_high="public", high="public"),
                    university="private", work="employee", income=income, industry="104", size="26", pref="13000", filed=True)

    def compare(res, birth, income, y, tag=""):
        age, now = y - birth, 2026 - birth
        level = income * w[grp(age)] / w[grp(now)]
        nominal = level * wage[y] / wage[w_last]
        real = cpi[c_last] / cpi[y]
        e = expected(y, nominal, age, level)
        row = res["byAge"][age]
        paid = lambda ledger, word: sum(v for k, v in row[ledger]["paid"].items() if word in k)
        close(f"{y}年{tag}: 給与(名目の額を現在の物価に直した額)", row["work"]["received"]["給与(額面)"], nominal * real)
        close(f"{y}年{tag}: 所得税", paid("national", "所得税"), e["income_tax"] * real)
        close(f"{y}年{tag}: 厚生年金(本人分と会社分)", paid("social", "厚生年金"), e["pension"] * real)
        close(f"{y}年{tag}: 消費税(国と地方)", paid("national", "消費税") + paid("local", "消費税"), e["consumption"] * real)
        close(f"{y}年{tag}: 消費税(国の分)", paid("national", "消費税"), e["ct_national"] * real)
        close(f"{y}年{tag}: 住民税", paid("local", "住民税"), e["resident"] * real)
        close(f"{y}年{tag}: 社会保険料(本人分)", paid("social", "(本人分)"), e["employee"] * real)
        close(f"{y}年{tag}: 社会保険料(会社分)", paid("social", "(会社分)"), e["employer"] * real)

    base = person(1965, 9000000)
    plain = run(base)
    off = run(dict(base, options=dict(history=False)))
    res = run(dict(base, options=dict(history=True)))
    age = 2026 - 1965
    # (a) 選ばない場合は、これまでと同じ結果
    close("選ばない場合: 公的部門の収支(累計)は指定なしと同じ", off["publicBalance"]["total"], plain["publicBalance"]["total"], tol=0)
    close("選ばない場合: 勤め先の収支(累計)は指定なしと同じ", off["totals"]["work"]["balance"]["total"], plain["totals"]["work"]["balance"]["total"], tol=0)
    close("選ばない場合: 年ごとの明細が指定なしと同じ(違う年の数)", sum(1 for x, z in zip(off["byAge"], plain["byAge"]) if x != z), 0, tol=0)
    # (b) 1995年、1998年、2005年、2015年
    for y in (1995, 1998, 2005, 2015):
        compare(res, 1965, 9000000, y)
    # 所得税の特別減税の額(名目)。1995年分は上限の5万円、1998年分は定額の38,000円。減税がない場合の税額との差で確かめる
    for y, amount in ((1995, 50000), (1998, 38000)):
        age_y, real = y - 1965, cpi[c_last] / cpi[y]
        nominal = 9000000 * w[grp(age_y)] / w[grp(2026 - 1965)] * wage[y] / wage[w_last]
        with_cut, HAND[y] = HAND[y], dict(HAND[y], cut=None)
        without = expected(y, nominal, age_y, 0)["income_tax"]
        HAND[y] = with_cut
        got = sum(v for k, v in res["byAge"][age_y]["national"]["paid"].items() if "所得税" in k)
        close(f"{y}年: 所得税の特別減税の額(減税がない場合の税額との差、名目)", without - got / real, amount)
    rich = run(dict(person(1960, 40000000), options=dict(history=True)))
    compare(rich, 1960, 40000000, 2005, "(年収4,000万円。上限に当たる場合)")
    # (c) 2026年の値は変わらない。受け取りの側も変わらない
    close("2026年: 年ごとの明細が同じ(違う所属先の数)",
          sum(1 for k in ("work", "national", "local", "social") if res["byAge"][age][k] != plain["byAge"][age][k]), 0, tol=0)
    close("2026年: 公的部門の収支(直近1年)", res["publicBalance"]["latest"], plain["publicBalance"]["latest"], tol=0)
    close("2026年: 公的部門に渡した額(直近1年)", res["publicPaid"]["latest"], plain["publicPaid"]["latest"], tol=0)
    # 受け取った額の年ごとの系列を読み込まない環境では、受け取りは変わらない。読み込んだ場合の額は check_receipts_history で確かめる
    bare = run_without_receipts(dict(base, options=dict(history=True)))
    for k, name in (("national", "国"), ("local", "自治体"), ("social", "社会保険")):
        close(f"年ごとの系列がない環境: 受け取りは変わらない({name}、累計)", bare["totals"][k]["received"]["total"], plain["totals"][k]["received"]["total"], tol=0)
        close(f"年ごとの系列がない環境: 渡した額は、系列がある場合と同じ({name}、累計)", bare["totals"][k]["paid"]["total"], res["totals"][k]["paid"]["total"], tol=0)
    rights = run(dict(base, options=dict(history=True, pensionRights=True)))
    rights_plain = run(dict(base, options=dict(pensionRights=True)))
    rights_of = lambda r: sum(v["total"] for k, v in r["books"]["social"]["received"].items() if k.startswith("年金の受給権"))
    close("年金の受給権は変わらない(累計)", rights_of(rights), rights_of(rights_plain), tol=0)
    for k, name in (("work", "勤め先"), ("national", "国"), ("local", "自治体"), ("social", "社会保険")):
        close(f"年ごとの収支の合計({name})", sum(r["balance"][k] for r in res["byAge"]), res["totals"][k]["balance"]["total"])
    # 1983年以前の年は、1984年の制度と指数で計算する(1965年生まれは22歳の1987年から働くので、1960年生まれの高校卒で確かめる)
    old = run(dict(person(1960, 6000000), education="高校", options=dict(history=True)))
    wh = WAGE["annual_income_yen"]["高校"]
    hi = lambda a: next(wh[n] for n in wh if (0 if n.startswith("～") else int(n[:2])) <= a <= (19 if n.startswith("～") else 999 if n.endswith("歳～") else int(n[3:5])))
    close("1980年(1984年として計算): 給与", old["byAge"][20]["work"]["received"]["給与(額面)"],
          6000000 * hi(20) / hi(66) * wage[1984] / wage[w_last] * cpi[c_last] / cpi[1984])
    # 自営業: 国民年金はその年の月額(2005年は1〜3月13,300円、4〜12月13,580円)
    se = run(dict(birthYear=1975, education="高校", school=base["school"], university="private", work="self", valueAdded=5000000,
                  pref="32000", filed=True, options=dict(history=True)))
    close("自営業 2005年: 国民年金", se["byAge"][30]["social"]["paid"]["国民年金"], (3 * 13300 + 9 * 13580) * cpi[c_last] / cpi[2005])
    va = 5000000 * hi(30) / hi(51) * wage[2005] / wage[w_last]
    close("自営業 2005年: 個人事業税(現在の規則を名目の所得に当てる)", se["byAge"][30]["local"]["paid"]["個人事業税"],
          max(0, va - 2900000) * 0.05 * cpi[c_last] / cpi[2005])
    # 過去の制度の表を読み込まない環境では、選んでも現在の制度で計算する
    script = ("for (const f of ['data', 'consumption', 'muni', 'school', 'calc']) require('./site/' + f + '.js');"
              "let t = ''; process.stdin.on('data', (c) => (t += c)); process.stdin.on('end', () => "
              "process.stdout.write(JSON.stringify(globalThis.NC.compute(JSON.parse(t)).publicBalance)));")
    out = subprocess.run(["node", "-e", script], input=json.dumps(dict(base, options=dict(history=True))),
                         capture_output=True, text=True, check=True, cwd=ROOT).stdout
    close("表がない環境: 公的部門の収支(累計)は現在の制度と同じ", json.loads(out)["total"], plain["publicBalance"]["total"], tol=0)
    print("  公的部門の収支(累計、万円): 現在の制度 {:,.0f} / その年の制度 {:,.0f}".format(
        plain["publicBalance"]["total"] / 1e4, res["publicBalance"]["total"] / 1e4))


def check_medical_ratio():
    """本人の医療費が平均の何%かを入力した場合(docs/method.md の 7.2)。"""
    print("例6: 医療費の割合(例1と同じ人。平均の50%)")
    base = dict(birthYear=1980, education="大学", school=dict(elementary="public", junior_high="public", high="public"),
                university="private", work="employee", income=12000000, industry="123", size="25", pref="23000", filed=True,
                children=[2010, 2014])
    age = 2026 - 1980

    def benefit(a):  # 国民医療費の年齢階級(0～4歳、…、90歳以上)の、保険から給付された額
        for name, v in MED["by_age"].items():
            lo = int(name.split("～")[0].replace("歳以上", ""))
            hi = 999 if name.endswith("以上") else int(name.split("～")[1].replace("歳", ""))
            if lo <= a <= hi:
                return v["benefit_per_capita_yen"]
    average = sum(benefit(a) for a in range(age + 1))
    plain = run(base)
    one = run(dict(base, medicalRatio=1))
    half = run(dict(base, medicalRatio=0.5))
    med = lambda r: r["books"]["social"]["received"]["医療の給付"]
    close("指定なし: 医療の給付(累計)は年齢別の平均額の合計", med(plain)["total"], average, tol=0)
    close("指定なし: 100%を指定した場合と同じ(違う項目の数)",
          sum(1 for k in ("books", "totals", "byAge", "steps", "publicBalance", "children", "medical") if plain[k] != one[k]), 0, tol=0)
    close("50%: 医療の給付(累計)は平均の場合の半分", med(half)["total"], average / 2, tol=0)
    close("50%: 医療の給付(直近1年)は平均の場合の半分", med(half)["latest"], benefit(age) / 2, tol=0)
    close("50%: 返す値の平均の場合の額(累計)", half["medical"]["average"]["total"], average, tol=0)
    close("50%: 返す値の本人の額(累計)", half["medical"]["own"]["total"], med(half)["total"], tol=0)
    close("50%: 返す値の本人の額(直近1年)", half["medical"]["own"]["latest"], med(half)["latest"], tol=0)
    close("50%: 公的部門の収支の差(累計)は医療の給付の差", half["publicBalance"]["total"] - plain["publicBalance"]["total"], average / 2, tol=0.01)
    close("50%: 計算式の金額", next(x["amount"] for x in half["steps"] if x["label"] == "医療の給付"), benefit(age) / 2, tol=0)
    close("50%: 子どもの医療の給付は変わらない", half["children"]["items"]["子どもの医療の給付"]["total"],
          plain["children"]["items"]["子どもの医療の給付"]["total"], tol=0)
    close("0%: 医療の給付は計上されない", run(dict(base, medicalRatio=0))["totals"]["social"]["received"]["total"],
          plain["totals"]["social"]["received"]["total"] - average, tol=0.01)


def check_children_history():
    """児童手当をその年の制度で計算する場合(docs/method.md の 9.6)。調べた表から月ごとに計算し直す。"""
    print("例7: 児童手当をその年の制度で計算する(所得制限を含む)")
    raw = ROOT / "data/raw"
    V = json.loads((raw / "children_research.json").read_text())["items"]["child_allowance_history"]["values"]
    periods = V["periods"]
    # 期間の始まりと終わりの月、対象の満年齢の上限。表を読んで手で書いた(年だけの行は1月から。1984、1985年は最初の行で埋める)
    SPANS = [("1984-01", "1991-12", 6), ("1992-01", "1999-12", 2), ("2000-01", "2003-12", 6), ("2004-01", "2005-12", 9),
             ("2006-01", "2007-03", 12), ("2007-04", "2010-03", 12), ("2010-04", "2011-09", 15), ("2011-10", "2012-03", 15),
             ("2012-04", "2024-09", 15), ("2024-10", "9999-12", 18)]
    SAL = V["income_limit_model_household_annual_income_man_yen"]
    INC = V["income_limit_model_household_income_base_man_yen"]
    T12, TUP = V["income_limit_table_2012_06_to_2024_09_man_yen"], V["upper_limit_table_2022_10_to_2024_09_man_yen"]

    def idx(name):
        return {int(v["time"][:4]): v["value"] for v in json.loads((raw / f"dashboard_history_{name}.json").read_text())["values"]}
    cpi = idx("cpi_total")
    male = {**idx("wage_male_to2019"), **idx("wage_male")}
    female = {**idx("wage_female_to2019"), **idx("wage_female")}
    wage = {y: (male[y] + female[y]) / 2 for y in male}
    w_last, c_last = max(wage), max(cpi)

    def monthly(i, ca, rank):
        """期間 i の制度での、満年齢 ca、上から rank 番目の子の月額"""
        m = periods[i]["monthly_yen"]
        if ca > SPANS[i][2]:
            return 0
        by_rank = lambda t: t["third_child_and_later"] if rank >= 3 else t["first_and_second_child"]
        if i == 0:    # 第2子以降
            return 0 if rank == 1 else m["second_child"] if rank == 2 else m["third_child_and_later"]
        if i <= 4:
            return by_rank(m)
        if i == 5:    # 乳幼児加算
            return m["under_3"] if ca < 3 else by_rank(m["age_3_to_elementary"])
        if i == 6:    # 子ども手当
            return m["all"]
        if i <= 8:
            return m["under_3"] if ca < 3 else by_rank(m["age_3_to_elementary"]) if ca <= 12 else m["junior_high"]
        return m["third_child_and_later"] if rank >= 3 else m["under_3"] if ca < 3 else m["age_3_to_high_school_age"]

    def paid(ym, full, income, n, self_employed):
        """所得制限を当てた月額。income は本人のその年の名目の年収(自営業は付加価値)、n は対象の年齢にある子の数"""
        if not full:
            return 0
        if ym <= "2010-03":  # 夫婦と児童2人の世帯の額。会社員は特例給付の限度額(収入)、自営業は児童手当の限度額(所得)
            # 1997年度と1998年度の額(円)は、厚生省の全国厚生関係部局長会議資料を読んで手で書いた。年度の額は、6月分から翌年5月分まで。
            # 1997年5月分までは、額を確認していないので、1997年度の額で埋める。2001年の改正の後の額は、2001年6月分から
            if ym <= "1998-05":
                limit = 2396000 if self_employed else 6000000
            elif ym <= "1999-05":
                limit = 2429000 if self_employed else 6206000
            else:
                key = "until_2001_reform" if ym <= "2001-05" else "from_2001_reform" if ym <= "2005-12" else "from_2006_reform"
                limit = round((INC[key]["allowance"] if self_employed else SAL[key]["special_benefit_employees"]) * 10000)
            return 0 if income >= limit else full
        if "2012-06" <= ym <= "2024-09":
            col = "income" if self_employed else "annual_income_guide"
            limit = lambda t: round((t[str(min(n, 5))][col] + max(0, n - 5) * t["per_additional_dependent"]) * 10000)
            if ym >= "2022-10" and income >= limit(TUP):
                return 0
            if income >= limit(T12):
                return V["special_benefit"]["from_2012_06"]["monthly_yen"]
        return full

    def grp(w, a):
        for name in w:
            lo = 0 if name.startswith("～") else int(name[:2])
            hi = 19 if name.startswith("～") else (999 if name.endswith("歳～") else int(name[3:5]))
            if lo <= a <= hi: return name

    def expected(birth, education, start, income, kids, self_employed=False):
        """[その年の制度の児童手当の累計, 所得制限で受けられなかった額の累計, 現在の制度を全期間に当てた額]。現在の物価"""
        w = WAGE["annual_income_yen"][education]
        got = lost = current = 0
        for ki, by in enumerate(kids):
            for ca in range(0, 2026 - by + 1):
                y = by + ca
                # 上から何番目の子か。同じ年に生まれた子(双子など)は、並びの前の子を年上として数える
                rank = sum(1 for j, o in enumerate(kids) if j <= ki and y - o <= 22)
                now_rule = 12 * (30000 if rank >= 3 else 15000 if ca < 3 else 10000) if ca <= 18 else 0
                current += now_rule
                if y == 2026:  # 直近の年は現在の制度
                    got += now_rule
                    continue
                pa = y - birth
                nominal = income * w[grp(w, pa)] / w[grp(w, 2026 - birth)] * wage[min(y, w_last)] / wage[w_last] if pa >= start else 0
                real = cpi[c_last] / cpi[min(y, c_last)]
                for mo in range(1, 13):
                    ym = f"{y}-{mo:02d}"
                    i = next(k for k, sp in enumerate(SPANS) if sp[0] <= ym <= sp[1])
                    n = sum(1 for o in kids if 0 <= y - o <= SPANS[i][2])
                    full = monthly(i, ca, rank)
                    actual = paid(ym, full, nominal, n, self_employed)
                    got += actual * real
                    lost += (full - actual) * real
        return got, lost, current

    school = dict(elementary="public", junior_high="public", high="public")
    def person(birth, education, income, kids, **more):
        return dict(dict(birthYear=birth, education=education, school=school, university="private", work="employee", income=income,
                         industry="104", size="26", pref="13000", filed=True, children=kids), **more)

    def compare(tag, inp, birth, education, start, income, kids, self_employed=False):
        res = run(dict(inp, options=dict(history=True)))
        got, lost, current = expected(birth, education, start, income, kids, self_employed)
        c = res["children"]
        close(f"{tag}: 児童手当(累計)", c["items"].get("児童手当", {"total": 0})["total"], got)
        close(f"{tag}: 所得制限で受けられなかった額(累計)", c["lostToIncomeLimit"]["total"], lost)
        close(f"{tag}: 所得制限で受けられなかった額(直近1年)", c["lostToIncomeLimit"]["latest"], 0, tol=0)
        close(f"{tag}: 現在の制度を全期間に当てた場合の児童手当", c["allowanceCurrentRule"]["total"], current, tol=0)
        return res, lost

    # (b) 選ばない場合は、子どもの結果が変わらない
    kids = [2010, 2014]
    rich = person(1980, "大学", 20000000, kids)
    plain, off = run(rich), run(dict(rich, options=dict(history=False)))
    close("選ばない場合: 子どもの項目は指定なしと同じ(違う項目の数)",
          sum(1 for k in ("items", "privateCost", "years", "share") if off["children"][k] != plain["children"][k]), 0, tol=0)
    close("選ばない場合: 公的部門の収支(累計)は指定なしと同じ", off["publicBalance"]["total"], plain["publicBalance"]["total"], tol=0)
    close("選ばない場合: 児童手当は現在の制度を全期間に当てた額", off["children"]["items"]["児童手当"]["total"],
          off["children"]["allowanceCurrentRule"]["total"], tol=0)
    close("選ばない場合: 所得制限で受けられなかった額は0", off["children"]["lostToIncomeLimit"]["total"], 0, tol=0)
    # (c) 年収の高い人と低い人
    res, lost = compare("年収2,000万円", rich, 1980, "大学", 22, 20000000, kids)
    if lost <= 0:
        failures.append("年収2,000万円: 受けられなかった額が正にならない")
    # 受け取った額の年ごとの系列を読み込まない環境では、子どもへの支出は変わらない。読み込んだ場合の額は check_receipts_history で確かめる
    bare = run_without_receipts(dict(rich, options=dict(history=True)))
    for k in ("国から子どもへの支出", "自治体から子どもへの支出(学校を含む)", "子どもの医療の給付", "出産育児一時金"):
        close(f"選んだ場合(年ごとの系列がない環境): {k}は変わらない", bare["children"]["items"][k]["total"], plain["children"]["items"][k]["total"], tol=0)
    close("選んだ場合: 出産育児一時金は変わらない", res["children"]["items"]["出産育児一時金"]["total"], plain["children"]["items"]["出産育児一時金"]["total"], tol=0)
    close("選んだ場合: 児童手当は、年ごとの系列がない環境と同じ", res["children"]["items"]["児童手当"]["total"], bare["children"]["items"]["児童手当"]["total"], tol=0)
    low = person(1980, "大学", 4000000, kids)
    res, lost = compare("年収400万円", low, 1980, "大学", 22, 4000000, kids)
    close("年収400万円: 検算でも受けられなかった額は0", lost, 0, tol=0)
    close("年収400万円: 受けられなかった額は0", res["children"]["lostToIncomeLimit"]["total"], 0, tol=0)
    # 2010年3月までの制度(第何子か、対象の年齢の変更、特例給付の限度額)と、自営業(所得の限度額)
    compare("1960年生まれ、子ども3人(1989、1996、2001年)", person(1960, "高校", 9000000, [1989, 1996, 2001]),
            1960, "高校", 18, 9000000, [1989, 1996, 2001])
    compare("1958年生まれ、子ども2人(1984、1987年)", person(1958, "高校", 5000000, [1984, 1987]), 1958, "高校", 18, 5000000, [1984, 1987])
    # 1998年の名目の年収が610万円になる人。1997年度の限度額(600万円)以上で、1998年度の限度額(620.6万円)未満なので、
    # 1998年は、1〜5月分が支給なし、6〜12月分が支給(子どもは2歳。月5,000円)
    wh = WAGE["annual_income_yen"]["高校"]
    inc98 = round(6100000 / (wh[grp(wh, 1998 - 1960)] / wh[grp(wh, 2026 - 1960)] * wage[1998] / wage[w_last]))
    res, lost = compare("1960年生まれ、子ども1996年生まれ(1998年の名目の年収が610万円)", person(1960, "高校", inc98, [1996]), 1960, "高校", 18, inc98, [1996])
    if lost < 5 * 5000 * cpi[c_last] / cpi[1998] - 1:
        failures.append("1998年の名目の年収が610万円の人: 受けられなかった額に、1998年1〜5月分が入っていない")
    se = dict(person(1975, "高校", 0, [2001, 2003, 2008]), work="self", valueAdded=9000000)
    compare("自営業、付加価値900万円、子ども3人", se, 1975, "高校", 18, 9000000, [2001, 2003, 2008], self_employed=True)
    # 双子と三つ子(同じ年に生まれた子は、1人ずつ順位が下がる。2人とも下の順位にはしない)
    compare("1980年生まれ、上の子と双子(2005、2008、2008年)", person(1980, "大学", 6000000, [2005, 2008, 2008]),
            1980, "大学", 22, 6000000, [2005, 2008, 2008])
    compare("1955年生まれ、双子(1986、1986年)と下の子(1990年)", person(1955, "高校", 5000000, [1986, 1986, 1990]),
            1955, "高校", 18, 5000000, [1986, 1986, 1990])
    # 子どもの分を本人の受け取りに入れた場合、収支の差は表の合計と一致する
    full = run(dict(rich, options=dict(history=True, childrenShare=1)))
    none = run(dict(rich, options=dict(history=True)))
    close("選んだ場合: 全部を入れた収支の差", none["publicBalance"]["total"] - full["publicBalance"]["total"],
          sum(v["total"] for v in none["children"]["items"].values()))


def check_places():
    """住んだ場所を期間ごとに入れる場合(docs/method.md の 6.1、6.4、6.5、6.6、9.3)。"""
    print("例8: 住んだ場所を期間ごとに入れる(例1と同じ人。0歳から香川県綾川町、18歳から東京都世田谷区、30歳から徳島県三好市)")
    raw = ROOT / "data/raw"
    base = dict(birthYear=1980, education="大学", school=dict(elementary="public", junior_high="public", high="public"),
                university="private", work="employee", income=12000000, industry="123", size="25", filed=True)
    age = 2026 - 1980
    ledgers = (("national", "国"), ("local", "自治体"), ("social", "社会保険"), ("work", "勤め先"))

    def same(tag, x, y):
        close(f"{tag}: 公的部門の収支(累計)", x["publicBalance"]["total"], y["publicBalance"]["total"], tol=0)
        close(f"{tag}: 公的部門の収支(直近1年)", x["publicBalance"]["latest"], y["publicBalance"]["latest"], tol=0)
        for k, name in ledgers:
            for side, side_name in (("received", "受け取り"), ("paid", "渡した額")):
                close(f"{tag}: {name}の{side_name}(累計)", x["totals"][k][side]["total"], y["totals"][k][side]["total"], tol=0)
                close(f"{tag}: {name}の{side_name}(直近1年)", x["totals"][k][side]["latest"], y["totals"][k][side]["latest"], tol=0)
        close(f"{tag}: 年ごとの明細が同じ(違う年の数)", sum(1 for a, b in zip(x["byAge"], y["byAge"]) if a != b), 0, tol=0)

    # (a) これまでの入力(現在の場所と17歳まで住んだ場所)と、同じ意味の期間の一覧
    r_now = dict(metersPerPerson=673.0, prefectural=80.7, national=203.4)
    r_grown = dict(metersPerPerson=32.7, prefectural=3.1, national=0.4)
    opts = dict(roadScope="all", childrenShare=0.5)
    old = run(dict(base, pref="36000", muni="36208", road=r_now, prefGrown="37000", muniGrown="37387", roadGrown=r_grown,
                   children=[2010], options=opts))
    new = run(dict(base, children=[2010], options=opts, places=[
        dict(fromAge=0, pref="37000", muni="37387", road=r_grown), dict(fromAge=18, pref="36000", muni="36208", road=r_now)]))
    same("これまでの入力と期間の一覧", old, new)
    # 17歳まで住んだ住所だけを入れた場合: 都道府県と市区町村は現在と同じ。18歳からの年には住所の値がない
    old = run(dict(base, pref="13000", muni="13112", roadGrown=r_grown))
    new = run(dict(base, places=[dict(fromAge=0, pref="13000", muni="13112", road=r_grown), dict(fromAge=18, pref="13000", muni="13112")]))
    same("17歳までの住所だけ", old, new)
    # 期間が1つの場合と、並びが年齢の順でない場合
    same("期間が1つ", run(dict(base, pref="23000")), run(dict(base, places=[dict(fromAge=0, pref="23000")])))
    three = [dict(fromAge=0, pref="37000", muni="37387", road=dict(metersPerPerson=32.7)),
             dict(fromAge=18, pref="13000", muni="13112"),
             dict(fromAge=30, pref="36000", muni="36208", road=r_now)]
    res = run(dict(base, places=three))
    same("並びを入れ替えた場合", res, run(dict(base, places=[three[2], three[0], three[1]])))

    # (b) 3期間: 指数、道路の単価、平均の道路の費用を、元のデータから計算し直す
    rawm = json.loads((raw / "dashboard_municipal.json").read_text())
    regs = rawm["regions"]
    popsum = sum(r["population"] for r in regs.values())
    nat = (sum(v for k, v in rawm["pref_total"].items() if k != "00000") + sum(r["total"] for r in regs.values())) * 1000 / popsum

    def common(code):  # その市区町村の、自治体の個人に切り分けられない支出の1人当たりの額
        ppop = sum(r["population"] for k, r in regs.items() if k[:2] == code[:2])
        index = (rawm["pref_total"][code[:2] + "000"] * 1000 / ppop + regs[code]["total"] * 1000 / regs[code]["population"]) / nat
        return PUB["local"]["common_cost_per_capita_national_yen"] * index

    def road_average(code):
        return regs[code]["roads"] * 1000 / regs[code]["population"]

    rs = json.loads((raw / "road_stats.json").read_text())
    unit = rs["municipal_road_spending"]["by_payer"]["計"] * 1000 / rs["municipal_road_length_m"]
    spans = [("37387", 18, 32.7), ("13112", 12, None), ("36208", age - 29, 673.0)]  # (市区町村, 年数, 1人当たりの道路の長さ)
    got = res["books"]["local"]["received"]
    want = sum(years * common(code) for code, years, _ in spans)
    close("3期間: 自治体の個人に切り分けられない支出(累計)", got["個人に切り分けられない支出"]["total"], want, tol=want * 1e-4)
    close("3期間: 自治体の個人に切り分けられない支出(直近1年)", got["個人に切り分けられない支出"]["latest"], common("36208"), tol=common("36208") * 1e-4)
    want = sum(years * m * unit for _, years, m in spans if m)
    close("3期間: 住所から割り出した道路の費用(累計)", got["住所から割り出した道路の費用"]["total"], want, tol=want * 1e-4)
    close("3期間: 平均の道路の費用の差し引き(累計)", got["平均の道路の費用(差し引き)"]["total"],
          -sum(years * road_average(code) for code, years, m in spans if m), tol=age + 1)
    row = res["byAge"][20]["local"]["received"]  # 住所の値がない期間の年
    close("3期間: 住所の値がない期間(20歳の年)には道路の項目がない",
          sum(v for k, v in row.items() if "道路" in k), 0, tol=0)
    close("3期間: 20歳の年の個人に切り分けられない支出", row["個人に切り分けられない支出"], common("13112"), tol=common("13112") * 1e-4)
    sm = json.loads((ROOT / "data/school_municipal.json").read_text())["regions"]
    close("3期間: 小学校(綾川町の額 × 6年)", got["公立小学校"]["total"], 6 * sm["37387"]["elementary"]["per_pupil_yen"], tol=6)
    close("3期間: 中学校(綾川町の額 × 3年)", got["公立中学校"]["total"], 3 * sm["37387"]["junior_high"]["per_pupil_yen"], tol=3)
    # 国道と都道府県道も割り当てる場合は、住所の値がある期間の年だけ入れ替える(綾川町の値には国道と都道府県道の長さがないので0m)
    o = rs["other_roads"]
    unit_n = o["national"]["spending_thousand_yen"] * 1000 / o["national"]["length_m"]
    wide = run(dict(base, places=three, options=dict(roadScope="all")))
    want = (age - 29) * 203.4 * unit_n
    close("3期間: 住所から割り出した国道の費用(累計)", wide["books"]["national"]["received"]["住所から割り出した国道の費用"]["total"], want, tol=want * 1e-4)
    close("3期間: 平均の国道の費用の差し引き(累計)", wide["books"]["national"]["received"]["平均の国道の費用(差し引き)"]["total"],
          -(18 + age - 29) * o["national"]["spending_thousand_yen"] * 1000 / popsum, tol=age + 1)
    # 返す値: 期間の一覧と、互換のための値
    pl = res["places"]
    close("3期間: 返す期間の数", len(pl), 3, tol=0)
    close("3期間: 期間の始まりと終わりの年齢", sum(abs(x["fromAge"] - f) + abs(x["toAge"] - t) for x, (f, t) in zip(pl, ((0, 17), (18, 29), (30, age)))), 0, tol=0)
    if [x["name"] for x in pl] != ["香川県綾川町", "東京都世田谷区", "徳島県三好市"] or res["prefName"] != "徳島県三好市" \
            or res["prefGrownName"] != "香川県綾川町" or res["muni"]["code"] != "36208":
        failures.append("3期間: 場所の名前")
    close("3期間: 現在の場所の道路の長さ", res["road"]["metersPerPerson"], 673.0, tol=0)
    close("3期間: 住所の値がない期間の道路は空", 0 if pl[1]["road"] is None else 1, 0, tol=0)
    step = next(x for x in res["steps"] if x["ledger"] == "local" and x["label"] == "個人に切り分けられない支出")
    if "徳島県三好市" not in step["formula"]:
        failures.append("3期間: 直近1年の計算式が現在の場所でない")

    # (c) 子ども: 2005年生まれ(本人は25歳。子どもが0〜4歳の年は世田谷区、5歳からは三好市)
    high = PUB["school"]["high"]["per_pupil_yen"]

    def child_local(ca):  # 子どもが ca 歳の年の、自治体から子どもへの支出
        if ca <= 4:
            return common("13112")
        school = (sm["36208"]["elementary"]["per_pupil_yen"] if 6 <= ca <= 11
                  else sm["36208"]["junior_high"]["per_pupil_yen"] if 12 <= ca <= 14 else high if 15 <= ca <= 17 else 0)
        return common("36208") + 673.0 * unit - road_average("36208") + school

    fam = run(dict(base, places=three, children=[2005], options=dict(childrenShare=1)))
    label = "自治体から子どもへの支出(学校を含む)"
    # 親の側に出すのは、子どもが18歳の年まで(9.1)。2005年生まれの子は2026年に21歳なので、19〜21歳の年は入らない
    want = sum(child_local(ca) for ca in range(0, 18 + 1))
    close("子ども: 自治体から子どもへの支出(累計、18歳の年まで)は、その年の本人の場所の額", fam["children"]["items"][label]["total"], want, tol=want * 1e-4)
    for ca in (2, 8, 13, 16, 18):
        got_year = fam["byAge"][25 + ca]["local"]["received"]["子どもの分: " + label]
        close(f"子ども: 子どもが{ca}歳の年の自治体からの支出", got_year, child_local(ca), tol=child_local(ca) * 1e-4)
    for ca in (19, 21):
        close(f"子ども: 子どもが{ca}歳の年は、本人の受け取りに子どもの分がない(項目の数)",
              sum(1 for k in fam["byAge"][25 + ca]["local"]["received"] if k.startswith("子どもの分")), 0, tol=0)
    alone = run(dict(birthYear=2005, education="高校", school=base["school"], university="private", work="none", filed=True,
                     places=[dict(fromAge=0, pref="13000", muni="13112"), dict(fromAge=5, pref="36000", muni="36208", road=r_now)]))
    close("子ども: 子どもを1人で計算した自治体の受け取り(0〜18歳の年)と同じ", fam["children"]["items"][label]["total"],
          sum(sum(r["local"]["received"].values()) for r in alone["byAge"][:19]), tol=0.01)
    now_only = run(dict(base, pref="36000", muni="36208", road=r_now, children=[2005]))
    if abs(now_only["children"]["items"][label]["total"] - fam["children"]["items"][label]["total"]) < 1:
        failures.append("子ども: 現在の場所だけを使った場合と額が変わらない")


def check_excise():
    """たばこ、酒、ガソリン、自動車にかかる税(docs/method.md の 5.5)。"""
    print("例9: たばこ、酒、ガソリン、自動車にかかる税(1980年生まれ。1日20本を20歳から、ビール350ml缶を週7本、年440リットル、排気量1.5〜2.0リットルの車を25歳から)")
    X = P["excise"]
    R = json.loads((ROOT / "data/raw/taxes_research.json").read_text())["items"]
    base = dict(birthYear=1980, education="大学", school=dict(elementary="public", junior_high="public", high="public"),
                university="private", work="employee", income=12000000, industry="123", size="25", pref="23000", filed=True,
                children=[2010, 2014])
    age = 2026 - 1980
    keys = ("books", "totals", "byAge", "steps", "publicBalance", "children", "medical", "publicPaid", "destinations", "common", "commonBreakdown")
    differ = lambda x, y: sum(1 for k in keys if x[k] != y[k])

    # (0) data/params/2026.json の値が、調べた表と一致する。2026年の途中で変わる酒税は、月数で按分した額になっている
    for k in ("tobacco_tax", "gasoline_tax", "car_tax", "liquor_tax", "household_spending"):
        close(f"調べた表: {k} は確認済み", int(R[k]["status"] == "confirmed"), 1, tol=0)
    t1000 = R["tobacco_tax"]["values"]["cigarette_yen_per_1000"]
    T = X["tobacco"]["yen_per_cigarette"]
    for mine, theirs in (("national_tobacco_tax", "national_tobacco_tax"), ("national_special_tax", "national_tobacco_special_tax"),
                         ("prefectural", "prefectural_tobacco_tax"), ("municipal", "municipal_tobacco_tax")):
        close(f"たばこ1,000本当たりの額: {mine}", T[mine] * 1000, t1000[theirs], tol=1e-6)
    close("たばこ1,000本当たりの額: 合計", sum(T.values()) * 1000, t1000["total"], tol=1e-6)
    lq = R["liquor_tax"]["values"]
    before, after = lq["before_2023-10-01_to_2026-09-30_yen_per_kiloliter"], lq["after_2026-10-01_yen_per_kiloliter"]
    shochu = lambda t, base_key, add_key: t[base_key] + t[add_key] * (25 - 20)  # 25度: 21度未満の額に、21〜25度の5度分を加える
    kl = dict(beer=(before["beer"], after["beer"]),
              chuhai=(before["other_sparkling_chuhai_etc_under_10deg"], after["other_sparkling_chuhai_etc_under_11deg"]),
              sake=(before["sake"], after["sake"]), wine=(before["wine_fruit_wine"], after["wine_fruit_wine"]),
              shochu=(shochu(before, "shochu_continuous_or_single_under_21deg", "shochu_add_per_degree_from_21deg"),
                      shochu(after, "distilled_category_shochu_etc_under_21deg", "distilled_add_per_degree_from_21deg")))
    close("酒の種類の数", len(X["liquor"]["kinds"]), len(kl), tol=0)
    for k, (old, new) in kl.items():
        close(f"酒税 {k}: 2026年の1リットル当たりの額(9か月と3か月で按分)", X["liquor"]["kinds"][k]["yen_per_liter"], (old * 9 + new * 3) / 12 / 1000, tol=1e-9)
    can = lq["per_350ml_can_yen"]
    close("酒税 ビール350ml缶: 財務省の350ml換算を按分した額", X["liquor"]["kinds"]["beer"]["yen_per_liter"] * 0.35,
          (can["beer"]["2023-10"] * 9 + can["beer"]["2026-10"] * 3) / 12, tol=1e-9)
    close("酒税 チューハイ350ml缶: 財務省の350ml換算を按分した額", X["liquor"]["kinds"]["chuhai"]["yen_per_liter"] * 0.35,
          (can["chuhai_etc"]["2023-10"] * 9 + can["chuhai_etc"]["2026-10"] * 3) / 12, tol=1e-9)
    gs = R["gasoline_tax"]["values"]
    G = X["gasoline"]["yen_per_liter"]
    close("揮発油税(1kl)", G["volatile_oil_tax"] * 1000, gs["gasoline_yen_per_kiloliter_from_2025-12-31"]["national_volatile_oil_tax"], tol=1e-6)
    close("地方揮発油税(1kl)", G["local_volatile_oil_tax"] * 1000, gs["gasoline_yen_per_kiloliter_from_2025-12-31"]["local_volatile_oil_tax"], tol=1e-6)
    close("石油石炭税(1kl)", G["petroleum_and_coal_tax"] * 1000,
          gs["petroleum_and_coal_tax_national_crude_oil_and_petroleum_products"]["yen_per_kiloliter_total"], tol=1e-6)
    close("ガソリンの税の合計(1リットル)", sum(G.values()), gs["gasoline_national_and_local_summary_yen_per_liter_2026"]["total_excise"], tol=1e-9)
    close("家計調査のガソリンの購入数量(丸めた値)", X["gasoline"]["household_average_liters_per_year"],
          round(R["household_spending"]["values"]["gasoline"]["quantity_liter_per_year"]), tol=0)
    cr = R["car_tax"]["values"]
    table = cr["automobile_tax_prefectural_private_passenger_yen_per_year"]["first_registered_on_or_after_2019-10-01"]
    wt = cr["automobile_weight_tax_national_private_passenger_no_eco_reduction_under_13_years"]
    C = X["car"]
    close("車の区分の数(軽自動車と、排気量の10区分)", len(C["classes"]), 11, tol=0)
    for k, c in C["classes"].items():
        if k == "kei":
            close("軽自動車税の年額", c["annual_tax_yen"],
                  cr["light_motor_vehicle_tax_municipal_yen_per_year"]["four_wheel_passenger_private_first_inspected_on_or_after_2015-04-01"], tol=0)
            close("軽自動車の自動車重量税(2年分の半分)", C["weight_tax"]["yen_per_year"]["kei"], wt["kei_car_private"]["continuing_inspection_2_years_yen"] / 2, tol=0)
        else:
            close(f"自動車税の年額 {k}", c["annual_tax_yen"], table[k], tol=0)
            close(f"自動車重量税 {k}(仮定した重量の2年分の半分)", C["weight_tax"]["yen_per_year"][c["assumed_weight"]],
                  wt["continuing_inspection_2_years_yen"][c["assumed_weight"]] / 2, tol=0)
            # 0.5tごとに年4,100円
            close(f"自動車重量税 {k}(0.5tごとの額 × 0.5tの数)", C["weight_tax"]["yen_per_year"][c["assumed_weight"]],
                  wt["rate_yen_per_0.5t_per_year"] * float(c["assumed_weight"][3:-1]) / 0.5, tol=0)

    # (a) 入力しない場合と、すべて0または「なし」を入力した場合は、結果が変わらない
    zero = dict(cigarettesPerDay=0, smokingFromAge=20, smokingToAge=None, drinks=dict(beer=0, chuhai=0, sake=0, wine=0, shochu=0),
                drinkingFromAge=20, gasolineLiters=0, car="none", carFromAge=20)
    opts = dict(history=True, childrenShare=0.5, pensionRights=True, commonAlloc="mixed")
    plain, hist_plain = run(base), run(dict(base, options=opts))
    for tag, x, y in (("入力なしと、0の入力", plain, run(dict(base, excise=zero))),
                      ("入力なしと、0の入力(仮定を変えた場合)", hist_plain, run(dict(base, excise=zero, options=opts))),
                      ("入力なしと、空の入力", plain, run(dict(base, excise={})))):
        close(f"{tag}: 違う項目の数", differ(x, y), 0, tol=0)
        close(f"{tag}: 返す値の excise はない", int(x["excise"] is None and y["excise"] is None), 1, tol=0)

    # (b) 例。各税の1年の額を、data/params/2026.json の値から計算する
    ex = dict(cigarettesPerDay=20, smokingFromAge=20, smokingToAge=None, drinks=dict(beer=7), drinkingFromAge=20,
              gasolineLiters=440, car="1501_2000cc", carFromAge=25)
    res = run(dict(base, excise=ex))
    cigarettes = 20 * 365
    beer_liters = 7 * 0.35 * 365 / 7
    car = C["classes"]["1501_2000cc"]
    # 項目: (帳簿, 1年の額, 始めた年齢)
    want = {
        "たばこ税(国の分)": ("national", cigarettes * (T["national_tobacco_tax"] + T["national_special_tax"]), 20),
        "たばこ税(地方の分)": ("local", cigarettes * (T["prefectural"] + T["municipal"]), 20),
        "酒税": ("national", beer_liters * X["liquor"]["kinds"]["beer"]["yen_per_liter"], 20),
        "ガソリンにかかる税(国の分)": ("national", 440 * (G["volatile_oil_tax"] + G["petroleum_and_coal_tax"]), 25),
        "ガソリンにかかる税(地方の分)": ("local", 440 * G["local_volatile_oil_tax"], 25),
        "自動車重量税": ("national", C["weight_tax"]["yen_per_year"][car["assumed_weight"]], 25),
        "自動車税(種別割)": ("local", car["annual_tax_yen"], 25),
    }
    # 別の経路の確かめ: 1,000本当たりと1kl当たりの額から出した1年の額
    close("たばこ税の1年の額(国と地方の合計。1,000本当たり15,244円から)", sum(want[k][1] for k in ("たばこ税(国の分)", "たばこ税(地方の分)")),
          7300 * 15244 / 1000, tol=0.01)
    close("酒税の1年の額(ビール。9か月は350ml缶63.35円、3か月は54.25円)", want["酒税"][1], 365 * (63.35 * 9 + 54.25 * 3) / 12, tol=0.01)
    close("ガソリンにかかる税の1年の額(国と地方の合計。1リットル31.5円)", want["ガソリンにかかる税(国の分)"][1] + want["ガソリンにかかる税(地方の分)"][1],
          440 * 31.5, tol=0.01)
    close("自動車の税の1年の額(36,000円 + 12,300円)", want["自動車税(種別割)"][1] + want["自動車重量税"][1], 48300, tol=0)
    for label, (ledger, annual, start) in want.items():
        years = age - start + 1
        item = res["books"][ledger]["paid"].get(label, dict(total=0, latest=0))
        close(f"{label}: 直近1年", item["latest"], annual, tol=0.01)
        close(f"{label}: 累計({years}年分)", item["total"], annual * years, tol=0.01)
        close(f"{label}: 計算式の金額", next((s["amount"] for s in res["steps"] if s["label"] == label and s["ledger"] == ledger), 0), annual, tol=0.01)
        close(f"{label}: {start - 1}歳の年は計上しない", res["byAge"][start - 1][ledger]["paid"].get(label, 0), 0, tol=0)
        close(f"{label}: {start}歳の年に計上する", res["byAge"][start][ledger]["paid"].get(label, 0), annual, tol=0.01)
        e = res["excise"]["items"][label]
        close(f"{label}: 返す値の累計", e["total"], annual * years, tol=0.01)
        close(f"{label}: 返す値の直近1年", e["latest"], annual, tol=0.01)
        close(f"{label}: 返す値の年数", e["years"], years, tol=0)
    for ledger, name in (("national", "国"), ("local", "自治体")):
        total = sum(annual * (age - start + 1) for l, annual, start in want.values() if l == ledger)
        one = sum(annual for l, annual, start in want.values() if l == ledger)
        close(f"{name}に渡した額の差(累計)", res["totals"][ledger]["paid"]["total"] - plain["totals"][ledger]["paid"]["total"], total, tol=0.01)
        close(f"{name}に渡した額の差(直近1年)", res["totals"][ledger]["paid"]["latest"] - plain["totals"][ledger]["paid"]["latest"], one, tol=0.01)
        close(f"{name}の受け取りは変わらない", res["totals"][ledger]["received"]["total"], plain["totals"][ledger]["received"]["total"], tol=0)
        close(f"返す値の{name}の合計(累計)", res["excise"][ledger]["total"], total, tol=0.01)
        close(f"返す値の{name}の合計(直近1年)", res["excise"][ledger]["latest"], one, tol=0.01)
    all_total = sum(annual * (age - start + 1) for l, annual, start in want.values())
    close("公的部門の収支の差(累計)", res["publicBalance"]["total"] - plain["publicBalance"]["total"], all_total, tol=0.01)
    close("返す値の合計(累計)", res["excise"]["total"]["total"], all_total, tol=0.01)
    close("返す値の1年のたばこの本数", res["excise"]["annual"]["cigarettes"], 7300, tol=0)
    close("返す値の1年の酒の量(リットル)", res["excise"]["annual"]["liquorLitersTotal"], 127.75, tol=1e-9)
    close("返す値の1年の給油量(リットル)", res["excise"]["annual"]["gasolineLiters"], 440, tol=0)
    close("消費税(国の分)は変わらない", res["books"]["national"]["paid"]["消費税(国の分)"]["total"],
          plain["books"]["national"]["paid"]["消費税(国の分)"]["total"], tol=0)
    close("消費税(地方の分)は変わらない", res["books"]["local"]["paid"]["消費税(地方の分)"]["total"],
          plain["books"]["local"]["paid"]["消費税(地方の分)"]["total"], tol=0)
    for k, name in (("social", "社会保険"), ("work", "勤め先")):
        close(f"{name}の帳簿は変わらない(違いの数)", int(res["books"][k] != plain["books"][k]), 0, tol=0)
    close("子どもの分は変わらない(違いの数)", int(res["children"] != plain["children"]), 0, tol=0)
    # 子どもの分を本人の受け取りに入れても、子どもの分にこれらの税は入らない
    fam, fam_plain = run(dict(base, excise=ex, options=dict(childrenShare=1))), run(dict(base, options=dict(childrenShare=1)))
    close("子どもの分を全部入れた場合: 公的部門の収支の差(累計)", fam["publicBalance"]["total"] - fam_plain["publicBalance"]["total"], all_total, tol=0.01)
    close("子どもの分を全部入れた場合: 受け取りは変わらない(違いの数)",
          sum(1 for k in ("national", "local", "social") if fam["books"][k]["received"] != fam_plain["books"][k]["received"]), 0, tol=0)
    # その年の制度で計算する場合も、これらの税は2026年の額のまま
    hist = run(dict(base, excise=ex, options=opts))
    for label, (ledger, annual, start) in want.items():
        close(f"その年の制度で計算する場合: {label}(累計)", hist["books"][ledger]["paid"][label]["total"], annual * (age - start + 1), tol=0.01)
        close(f"その年の制度で計算する場合: {label}({start}歳の年)", hist["byAge"][start][ledger]["paid"][label], annual, tol=0.01)
    close("その年の制度で計算する場合: 公的部門の収支の差(累計)", hist["publicBalance"]["total"] - hist_plain["publicBalance"]["total"], all_total, tol=0.01)
    # 比較の相手(同い年の平均的な会社員)には入れない
    script = ("for (const f of ['data', 'consumption', 'muni', 'school', 'history', 'calc']) require('./site/' + f + '.js');"
              "let t = ''; process.stdin.on('data', (c) => (t += c)); process.stdin.on('end', () => { const NC = globalThis.NC, i = JSON.parse(t);"
              "const a = NC.compute(NC.peerInput(i)); delete i.excise; const b = NC.compute(NC.peerInput(i));"
              "process.stdout.write(JSON.stringify({ excise: a.excise, same: JSON.stringify(a) === JSON.stringify(b) })); });")
    out = json.loads(subprocess.run(["node", "-e", script], input=json.dumps(dict(base, excise=ex)),
                                    capture_output=True, text=True, check=True, cwd=ROOT).stdout)
    close("比較の相手: これらの税を入れない", int(out["excise"] is None and out["same"]), 1, tol=0)

    # (c) やめた年齢を入れた場合は、その年齢からは計上しない。40歳でやめた場合、20歳から39歳の20年分
    quit_ = run(dict(base, excise=dict(ex, smokingToAge=40)))
    for label in ("たばこ税(国の分)", "たばこ税(地方の分)"):
        ledger, annual, start = want[label]
        item = quit_["books"][ledger]["paid"][label]
        close(f"40歳でやめた場合: {label}(累計、20年分)", item["total"], annual * 20, tol=0.01)
        close(f"40歳でやめた場合: {label}(直近1年)", item["latest"], 0, tol=0)
        close(f"40歳でやめた場合: {label}(39歳の年)", quit_["byAge"][39][ledger]["paid"].get(label, 0), annual, tol=0.01)
        close(f"40歳でやめた場合: {label}(40歳から現在までに計上した年の数)",
              sum(1 for r in quit_["byAge"][40:] if r[ledger]["paid"].get(label, 0)), 0, tol=0)
        close(f"40歳でやめた場合: {label}(計算式に出ない)", sum(1 for s in quit_["steps"] if s["label"] == label), 0, tol=0)
    close("40歳でやめた場合: 酒税は変わらない", quit_["books"]["national"]["paid"]["酒税"]["total"], res["books"]["national"]["paid"]["酒税"]["total"], tol=0)
    close("40歳でやめた場合: 公的部門の収支の差(累計)", res["publicBalance"]["total"] - quit_["publicBalance"]["total"],
          cigarettes * sum(T.values()) * (age - 40 + 1), tol=0.01)
    close("吸い始めた年齢より前にやめた場合: たばこ税は計上しない",
          sum(1 for k in run(dict(base, excise=dict(cigarettesPerDay=20, smokingFromAge=30, smokingToAge=25)))["books"]["national"]["paid"] if "たばこ" in k), 0, tol=0)

    # 酒の5種類と軽自動車。始めた年齢を入れない場合は20歳から
    drinks = dict(beer=3, chuhai=4, sake=2, wine=0.5, shochu=1.5)
    kei = run(dict(base, excise=dict(drinks=drinks, car="kei")))
    liquor = sum(n * X["liquor"]["kinds"][k]["unit_liters"] * 365 / 7 * X["liquor"]["kinds"][k]["yen_per_liter"] for k, n in drinks.items())
    close("酒の5種類: 酒税(直近1年)", latest(kei, "national", "paid", "酒税"), liquor, tol=0.01)
    close("酒の5種類: 酒税(350ml缶と1合と1本の額から)", liquor,
          365 / 7 * (3 * (63.35 * 9 + 54.25 * 3) / 12 + 4 * (28 * 9 + 35 * 3) / 12 + 2 * 18 + 0.5 * 75 + 1.5 * 45), tol=0.01)
    close("酒の5種類: 酒税(累計、20歳から)", kei["books"]["national"]["paid"]["酒税"]["total"], liquor * (age - 20 + 1), tol=0.01)
    close("軽自動車: 軽自動車税(種別割)(直近1年)", latest(kei, "local", "paid", "軽自動車税(種別割)"), 10800, tol=0)
    close("軽自動車: 自動車重量税(累計、20歳から)", kei["books"]["national"]["paid"]["自動車重量税"]["total"], 3300 * (age - 20 + 1), tol=0)
    close("軽自動車: 自動車税(種別割)は計上しない", latest(kei, "local", "paid", "自動車税(種別割)"), 0, tol=0)
    print("  例の合計(万円): 累計 {:,.1f}、直近1年 {:,.1f}".format(res["excise"]["total"]["total"] / 1e4, res["excise"]["total"]["latest"] / 1e4))


def check_inspection():
    """点検で見つけた不具合の再発を防ぐ照合。"""
    print("例10: 点検で見つけた不具合(双子の児童手当、負の入力、数でない入力、付加価値0の自営業、画面の入力の読み方)")
    school = dict(elementary="public", junior_high="public", high="public")
    base = dict(birthYear=1985, education="大学", school=school, university="private", work="employee", income=6000000,
                industry="104", size="26", pref="13000", filed=True)

    # (1) 双子と三つ子の児童手当(現在の制度)。手で計算した額と突き合わせる。
    # 2015年生まれの子は、2026年に11歳。0〜2歳は月15,000円、3〜11歳は月10,000円。第3子以降は全期間が月30,000円。
    one = 12 * (3 * 15000 + 9 * 10000)       # 第1子、第2子: 1,620,000円
    third = 12 * 12 * 30000                  # 第3子: 4,320,000円
    older = 12 * (3 * 15000 + 12 * 10000)    # 2012年生まれ(0〜14歳)の第1子: 1,980,000円
    for tag, kids, want in (("双子(2015、2015年)", [2015, 2015], 2 * one),
                            ("三つ子(2015年が3人)", [2015, 2015, 2015], 2 * one + third),
                            ("上の子と双子(2012、2015、2015年)", [2012, 2015, 2015], older + one + third),
                            ("双子と下の子(2012、2012、2015年)", [2012, 2012, 2015], 2 * older + third)):
        res = run(dict(base, children=kids))
        close(f"{tag}: 児童手当(現在の制度、累計)", res["children"]["items"]["児童手当"]["total"], want, tol=0)
        close(f"{tag}: 現在の制度を全期間に当てた場合の児童手当", res["children"]["allowanceCurrentRule"]["total"], want, tol=0)
    # 子どもの並びを逆に入れても同じ
    res = run(dict(base, children=[2015, 2015, 2012]))
    close("上の子と双子(入力の順を逆にした場合): 児童手当(累計)", res["children"]["items"]["児童手当"]["total"], older + one + third, tol=0)

    # (2) 負の年収、負の付加価値は0として扱う。所得に比例させて配る場合に、受け取りが負にならない。
    for tag, neg, zero in (("会社員、年収が負", dict(base, income=-3000000), dict(base, income=0)),
                           ("自営業、付加価値が負", dict(base, work="self", valueAdded=-5000000), dict(base, work="self", valueAdded=0)),
                           ("働いていない、直前の年収が負", dict(base, work="none", stopAge=40, lastIncome=-5000000),
                            dict(base, work="none", stopAge=40, lastIncome=0))):
        for alloc in ("equal", "mixed", "income"):
            a, b = run(dict(neg, options=dict(commonAlloc=alloc))), run(dict(zero, options=dict(commonAlloc=alloc)))
            lowest = min([v["total"] for k in ("national", "local", "social") for v in a["books"][k]["received"].values()] + [0])
            close(f"{tag}({alloc}): 受け取りの項目の最小の額(負にならない)", lowest, 0, tol=0)
            close(f"{tag}({alloc}): 公的部門の収支は、0を入れた場合と同じ", a["publicBalance"]["total"], b["publicBalance"]["total"], tol=0)
            close(f"{tag}({alloc}): 勤め先の渡した額は0", a["totals"]["work"]["paid"]["total"], 0, tol=0)
    # 年収が数でない場合(欠けている、無限大)も、結果に数でない値が出ない
    for tag, inp in (("年収の入力がない", {k: v for k, v in base.items() if k != "income"}), ("年収が文字", dict(base, income="abc"))):
        res = run(dict(inp, options=dict(commonAlloc="income")))
        close(f"{tag}: 公的部門の収支は、年収0の場合と同じ", res["publicBalance"]["total"],
              run(dict(base, income=0, options=dict(commonAlloc="income")))["publicBalance"]["total"], tol=0)
        close(f"{tag}: 年齢ごとの年収に数でない値がない(数でない値の数)", sum(1 for r in res["byAge"] if not isinstance(r["base"], (int, float))), 0, tol=0)

    # (3) 子どもの生まれ年に、整数でない値、文字、本人より前の年、未来の年が混ざっても、例外にならず、整数の年だけを使う
    try:
        res = run(dict(base, children=[2015.5, "2015", None, -1, 1985, 2027, 1e9]))
        close("子どもの生まれ年が使えない値だけ: 子どもの欄は出ない", 0 if res["children"] is None else 1, 0, tol=0)
        res = run(dict(base, children=[2015.5, 2018, "2015"], options=dict(childrenShare=1, history=True)))
        close("使えない値が混ざった場合: 使う子どもの数", len(res["children"]["years"]), 1, tol=0)
        res = run(dict(base, children="2015"))
        close("子どもの入力が配列でない: 子どもの欄は出ない", 0 if res["children"] is None else 1, 0, tol=0)
    except subprocess.CalledProcessError as e:
        print("  不一致 子どもの生まれ年が使えない値: 計算ツールが例外で止まった", e.stderr.strip().splitlines()[-1:] )
        failures.append("子どもの生まれ年が使えない値で例外")

    # (5) 自営業で付加価値が0(仕入と経費が売上以上)の年にも、国民年金と国民健康保険(所得割は0、均等割だけ)を計上する(7.1)。
    # 付加価値が1円の場合と、保険料の累計が1円も違わない(0円を境に保険料が消えない)。
    n = P["national_health_insurance"]
    self0 = dict(base, work="self", valueAdded=0)
    res = run(self0)
    close("自営業、付加価値0: 国民年金(直近1年)", latest(res, "social", "paid", "国民年金"), P["national_pension"]["monthly_yen"] * 12, tol=0)
    close("自営業、付加価値0: 国民健康保険(直近1年、41歳なので介護分あり)", latest_sum(res, "social", "paid", "国民健康保険"),
          sum(n["per_capita_yen"][k] for k in ("medical", "support", "child", "care")), tol=0)
    # 累計: 大学卒は22歳から。国民年金は22〜41歳の20年分、国民健康保険は20年分(介護分は40、41歳の2年分)
    years = 2026 - 1985 - 22 + 1
    want = years * (P["national_pension"]["monthly_yen"] * 12 + sum(n["per_capita_yen"][k] for k in ("medical", "support", "child"))) \
        + 2 * n["per_capita_yen"]["care"]
    close("自営業、付加価値0: 社会保険に渡した額(累計)", res["totals"]["social"]["paid"]["total"], want, tol=0)
    close("自営業、付加価値0: 付加価値1円の場合との差(社会保険に渡した額、累計)",
          run(dict(self0, valueAdded=1))["totals"]["social"]["paid"]["total"] - res["totals"]["social"]["paid"]["total"], 0, tol=1)
    close("自営業、付加価値0: 国と自治体に渡した額(累計)", res["totals"]["national"]["paid"]["total"] + res["totals"]["local"]["paid"]["total"], 0, tol=0)
    close("自営業、付加価値0: 勤め先の渡した額(累計)", res["totals"]["work"]["paid"]["total"], 0, tol=0)
    close("自営業、付加価値0: 計算式の保険料の合計", sum(x["amount"] for x in res["steps"] if x["ledger"] == "social" and x["side"] == "paid"),
          res["totals"]["social"]["paid"]["latest"], tol=0)
    close("自営業、付加価値0、申告していない: 社会保険に渡した額(累計)", run(dict(self0, filed=False))["totals"]["social"]["paid"]["total"], 0, tol=0)
    rights = run(dict(self0, options=dict(pensionRights=True)))["books"]["social"]["received"]
    close("自営業、付加価値0: 年金の受給権(基礎年金の分、累計。国民年金を納めた20年分)",
          rights["年金の受給権(基礎年金の分)"]["total"], years * 70608 * 12 * 12 / 480 * 22.1)
    # 会社員の年収0は、勤めていないのと同じ扱いで、保険料を計上しない(変わっていないこと)
    close("会社員、年収0: 社会保険に渡した額(累計)", run(dict(base, income=0))["totals"]["social"]["paid"]["total"], 0, tol=0)

    # (4) 画面の入力の読み方(site/app.js)。画面を開かずに、読み方の関数だけを呼ぶ。
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "calc", "app"]) require(process.argv[1] + "/site/" + f + ".js");
      const A = globalThis.NCApp;
      console.log(JSON.stringify({
        kids_fullwidth: A.parseChildren("\uFF12\uFF10\uFF11\uFF15\u3001\uFF12\uFF10\uFF11\uFF18"),
        kids_halfwidth: A.parseChildren("2015\u30012018"), kids_mixed: A.parseChildren("2015\u5E74\uFF0C\uFF12\uFF10\uFF11\uFF18\u5E74"),
        kids_empty: A.parseChildren(""), kids_words: A.parseChildren("abc"),
        negative: A.amount("-300", A.MAX_MAN_YEN), blank: A.amount("", A.MAX_MAN_YEN), words: A.amount("abc", A.MAX_MAN_YEN),
        normal: A.amount("600", A.MAX_MAN_YEN), decimal: A.amount("0.5", A.MAX_QUANTITY),
        huge_yen: A.amount("1e308", A.MAX_MAN_YEN) * 10000, huge_quantity: A.amount("1e308", A.MAX_QUANTITY),
        med_blank: A.medicalRatioOf(""), med_negative: A.medicalRatioOf("-50"), med_300: A.medicalRatioOf("300"), med_0: A.medicalRatioOf("0"),
        med_huge: A.medicalRatioOf("1e308"),
      }));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT)], capture_output=True, text=True, check=True).stdout)
    def same(name, got, want):
        ok = got == want
        print(f"  {'一致' if ok else '不一致'} {name}: 計算ツール {got} / 検算 {want}")
        if not ok:
            failures.append(name)
    same("子どもの生まれ年(全角の数字と読点)", out["kids_fullwidth"], [2015, 2018])
    same("子どもの生まれ年(半角の数字と読点)", out["kids_halfwidth"], [2015, 2018])
    same("子どもの生まれ年(「年」と全角のコンマ)", out["kids_mixed"], [2015, 2018])
    same("子どもの生まれ年(空欄)", out["kids_empty"], [])
    same("子どもの生まれ年(数字がない)", out["kids_words"], [])
    same("金額の欄に負の値: 0として読む", out["negative"], 0)
    same("金額の欄が空欄: 0として読む", out["blank"], 0)
    same("金額の欄に文字: 0として読む", out["words"], 0)
    same("金額の欄に600: そのまま読む", out["normal"], 600)
    same("量の欄に0.5: そのまま読む", out["decimal"], 0.5)
    same("金額の欄に桁あふれする値: 上限(1e12万円 = 1e16円)にする", out["huge_yen"], 1e16)
    same("量の欄に桁あふれする値: 上限(1e9)にする", out["huge_quantity"], 1e9)
    same("医療費の割合が空欄: 100%", out["med_blank"], 1)
    same("医療費の割合が負: 0%", out["med_negative"], 0)
    same("医療費の割合が300: 3倍", out["med_300"], 3)
    same("医療費の割合が0: 0倍", out["med_0"], 0)
    same("医療費の割合に桁あふれする値: 上限(1e6%)にする", out["med_huge"], 1e4)
    # 画面が、上の読み方を使って入力を読んでいること(site/app.js の文を確かめる)
    app = (ROOT / "site/app.js").read_text()
    for name, text in (("金額の欄は amount で読む", "const yen = (id) => amount($(id).value, MAX_MAN_YEN) * 10000;"),
                       ("量の欄は amount で読む", "const qty = (id) => amount($(id).value, MAX_QUANTITY);"),
                       ("子どもの生まれ年は parseChildren で読む", 'children: parseChildren($("children").value),'),
                       ("医療費の割合は medicalRatioOf で読む", 'medicalRatio: medicalRatioOf($("medicalPercent").value),'),
                       ("たばこの本数は qty で読む", 'cigarettesPerDay: qty("cigarettesPerDay")'),
                       ("ガソリンの量は qty で読む", 'gasolineLiters: qty("gasolineLiters")')):
        same(f"画面の入力: {name}", text in app, True)
    # 上限の金額と量を入れても、結果に数でない値(無限大)が出ない
    big = run(dict(base, income=1e16, financialIncome=1e16, propertyTax=1e16, medicalRatio=1e4, pension=dict(annual=1e16, startAge=20),
                   excise=dict(cigarettesPerDay=1e9, smokingFromAge=0, drinks=dict(beer=1e9, chuhai=1e9, sake=1e9, wine=1e9, shochu=1e9),
                               drinkingFromAge=0, gasolineLiters=1e9, car="gt_6000cc", carFromAge=0),
                   options=dict(commonAlloc="income", pensionRights=True, history=True)))
    def finite(o):
        if isinstance(o, dict): return all(finite(v) for v in o.values())
        if isinstance(o, list): return all(finite(v) for v in o)
        return o is None or isinstance(o, (str, bool)) or (isinstance(o, (int, float)) and math.isfinite(o))
    same("上限の金額と量を入れた場合: 結果の数がすべて有限", finite(big), True)


def check_additions():
    """子どもの分の期間、申告していない会社員、働き始めた年齢、比較の相手、保育所、高校の就学支援金、配電線。"""
    print("例11: 子どもの分は18歳の年まで、申告していない会社員、働き始めた年齢、65歳以上の比較、保育所、高校の就学支援金の所得制限、配電線")
    raw = ROOT / "data/raw"
    RS = json.loads((raw / "childcare_school_research.json").read_text())["items"]
    school = dict(elementary="public", junior_high="public", high="public")
    base = dict(birthYear=1985, education="大学", school=school, university="private", work="employee", income=6000000,
                industry="104", size="26", pref="13000", filed=True)
    central = PUB["central"]["common_cost_per_capita_yen"]
    tokyo = PUB["local"]["by_pref"]["13000"]["common_cost_per_capita_yen"]
    sc = PUB["school"]

    def med(a):  # 国民医療費の年齢階級の、保険から給付された額
        for name, v in MED["by_age"].items():
            lo = int(name.split("～")[0].replace("歳以上", "")) if "～" in name else 90
            hi = int(name.split("～")[1].replace("歳", "")) if "～" in name else 999
            if lo <= a <= hi:
                return v["benefit_per_capita_yen"]

    def same(name, got, want):
        ok = got == want
        print(f"  {'一致' if ok else '不一致'} {name}: 計算ツール {got} / 検算 {want}")
        if not ok:
            failures.append(name)

    # --- A-1 子どもの分は、子どもが18歳の年まで(1940年生まれ、子どもが1965年生まれ。子どもは2026年に61歳) ---
    old = dict(birthYear=1940, education="高校", school=school, university="private", work="none", stopAge=60, lastIncome=5000000,
               pref="13000", filed=True, children=[1965])
    none, full = run(old), run(dict(old, options=dict(childrenShare=1)))
    it = full["children"]["items"]
    close("子ども18歳まで: 国から子どもへの支出(19年分)", it["国から子どもへの支出"]["total"], 19 * central)
    want_local = 19 * tokyo + 6 * sc["elementary"]["per_pupil_yen"] + 3 * sc["junior_high"]["per_pupil_yen"] + 3 * sc["high"]["per_pupil_yen"]
    close("子ども18歳まで: 自治体から子どもへの支出(19年分と、小学校6年、中学校3年、高校3年)", it["自治体から子どもへの支出(学校を含む)"]["total"], want_local)
    close("子ども18歳まで: 子どもの医療の給付(0〜18歳の年)", it["子どもの医療の給付"]["total"], sum(med(a) for a in range(19)))
    close("子ども18歳まで: 児童手当(現在の制度、0〜18歳の年)", it["児童手当"]["total"], 12 * (3 * 15000 + 16 * 10000), tol=0)
    close("子ども18歳まで: 出産育児一時金", it["出産育児一時金"]["total"], 500000, tol=0)
    want_all = 19 * central + want_local + sum(med(a) for a in range(19)) + 12 * (3 * 15000 + 16 * 10000) + 500000
    close("子ども18歳まで: 全部を入れた場合の、公的部門の収支の差", none["publicBalance"]["total"] - full["publicBalance"]["total"], want_all, tol=5)
    born = 1965 - 1940
    for ca in (18, 19, 30, 61):
        n = sum(1 for k in ("national", "local", "social") for name in full["byAge"][born + ca][k]["received"] if name.startswith("子どもの分"))
        # 18歳の年は、国、自治体、医療、児童手当の4項目。19歳からは0
        close(f"子ども18歳まで: 子どもが{ca}歳の年の、本人の受け取りにある子どもの分の項目の数", n, 4 if ca == 18 else 0, tol=0)
    same("子ども18歳まで: 結果にある、子どもの分を出す最後の年齢", full["children"]["untilAge"], 18)

    # --- A-3 所得を申告していない会社員: 会社負担の社会保険料は0、寄与 = 額面の給与 ÷ 労働分配率 ---
    share = LAB["industries"]["104"]["by_size"]["26"]["share"]
    for tag, opts in (("申告していない会社員", {}), ("申告していない会社員(その年の制度)", dict(history=True))):
        res = run(dict(base, filed=False, options=opts))
        w = res["books"]["work"]
        close(f"{tag}: 会社負担の社会保険料(累計)", w["received"].get("会社負担の社会保険料", {"total": 0})["total"], 0, tol=0)
        close(f"{tag}: 社会保険に渡した額(累計)", res["totals"]["social"]["paid"]["total"], 0, tol=0)
        close(f"{tag}: 人件費(累計)は給与(額面)だけ", res["totals"]["work"]["received"]["total"], w["received"]["給与(額面)"]["total"], tol=0)
        close(f"{tag}: 寄与(累計)= 給与(額面)の累計 ÷ 労働分配率", w["paid"]["寄与(付加価値)"]["total"], w["received"]["給与(額面)"]["total"] / share, tol=5)
        close(f"{tag}: 寄与(直近1年)= 年収 ÷ 労働分配率", latest(res, "work", "paid", "寄与(付加価値)"), 6000000 / share)
        close(f"{tag}: 計算式に会社負担の社会保険料がない(行の数)", sum(1 for x in res["steps"] if x["label"] == "会社負担の社会保険料"), 0, tol=0)
        close(f"{tag}: 所得税と住民税(累計)", res["books"]["national"]["paid"].get("所得税", {"total": 0})["total"]
              + res["books"]["local"]["paid"].get("住民税", {"total": 0})["total"], 0, tol=0)
    res = run(dict(base, work="public", filed=False))
    close("申告していない公務員: 寄与(直近1年)= 年収", latest(res, "work", "paid", "寄与(付加価値)"), 6000000)
    close("申告していない公務員: 勤め先の収支(累計)", res["totals"]["work"]["balance"]["total"], 0, tol=0.01)
    filed = run(base)
    e = employee_expected(6000000, 2026 - 1985, share)
    close("申告している会社員: 会社負担の社会保険料(直近1年)は変わらない", latest(filed, "work", "received", "会社負担の社会保険料"), e["employer"])
    close("申告している会社員: 寄与(直近1年)は変わらない", latest(filed, "work", "paid", "寄与(付加価値)"), e["contribution"])

    # --- A-4 働き始めた年齢 ---
    early = run(dict(base, startAge=18))
    close("働き始めた年齢18歳(大学卒): 17歳の年の年収", early["byAge"][17]["base"], 0, tol=0)
    w = WAGE["annual_income_yen"]["大学"]
    teen = w.get("～19歳") or WAGE["annual_income_yen"]["学歴計"]["～19歳"]  # 大学卒の19歳までの値は統計にないので、学歴計を使う(calc.js と同じ)
    close("働き始めた年齢18歳(大学卒): 18歳の年の年収", early["byAge"][18]["base"], 6000000 * teen / w["40～44歳"])
    same("働き始めた年齢18歳: 結果の働き始めた年齢", early["startAge"], 18)
    for tag, v in (("指定なし", None), ("空の文字", ""), ("数でない文字", "abc")):
        res = run(dict(base, startAge=v))
        same(f"働き始めた年齢が{tag}: 最終学歴から決めた年齢", res["startAge"], 22)
        close(f"働き始めた年齢が{tag}: 公的部門の収支は、入力がない場合と同じ", res["publicBalance"]["total"], filed["publicBalance"]["total"], tol=0)

    # --- A-2 比較の相手(画面の側。65歳以上でも出す)と、働き始めた年齢の欄の読み方 ---
    # 64歳までは「同い年の平均的な会社員」、65歳以上は「比較の相手」の行を4つ(勤め先、国、自治体、社会保険)出す。
    # 65歳以上では、要約に、相手の説明の文(年金の年額は data/params/2026.json の average_pension から作る)を出す。
    AVP = P["average_pension"]
    peer_text = (f"{AVP['start_age']}歳まで平均的な会社員として働き、{AVP['start_age']}歳から平均的な厚生年金"
                 f"(年{AVP['employees_pension_monthly_yen'] * AVP['months_per_year'] / 10000:.1f}万円)を受けている人")
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "calc", "app"]) require(process.argv[1] + "/site/" + f + ".js");
      const A = globalThis.NCApp, NC = globalThis.NC;
      const person = (birthYear) => ({ birthYear, education: "大学", school: { elementary: "public", junior_high: "public", high: "public" },
        university: "private", work: "employee", income: 6000000, industry: "104", size: "26", pref: "13000", filed: true, options: {} });
      const out = {};
      for (const y of [1961, 1962, 1940]) {
        const input = person(y), res = NC.compute(input), peer = A.peerOf(input, res), html = A.render(res, peer, input, []);
        out[y] = { age: res.age, peer: peer !== null, peerWork: NC.peerInput(input).work,
          rows: html.split("同い年の平均的な会社員(累計)").length - 1, rowsRetired: html.split("比較の相手(累計)").length - 1,
          sentence: html.includes(process.argv[2]), old: html.includes("比較を出していない"), bad: /NaN|undefined|Infinity/.test(html) };
      }
      out.start = [A.startAgeOf(""), A.startAgeOf("abc"), A.startAgeOf("18"), A.startAgeOf("5"), A.startAgeOf("200"), A.startAgeOf("19.6")];
      console.log(JSON.stringify(out));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), peer_text], capture_output=True, text=True, check=True).stdout)
    keys = ("age", "peer", "peerWork", "rows", "rowsRetired", "sentence", "old", "bad")
    same("65歳(1961年生まれ): 比較の相手(65歳でやめて年金を受けている人)を計算する、「比較の相手」の行が4つ、相手の説明の文がある、数でない値がない",
         [out["1961"][k] for k in keys], [65, True, "none", 0, 4, True, False, False])
    same("64歳(1962年生まれ): 比較の相手(会社員)を計算する、「同い年の平均的な会社員」の行が4つ、65歳以上の相手の説明の文がない",
         [out["1962"][k] for k in keys], [64, True, "employee", 4, 0, False, False, False])
    same("86歳(1940年生まれ): 65歳と同じ", [out["1940"][k] for k in keys], [86, True, "none", 0, 4, True, False, False])
    same("働き始めた年齢の欄の読み方(空欄、文字、18、5、200、19.6)", out["start"], [None, None, 18, 15, 100, 20])
    app = (ROOT / "site/app.js").read_text()
    for name, text in (("比較の相手は peerOf で決める", "peer = peerOf(input, res);"),
                       ("働き始めた年齢は startAgeOf で読む", 'const start = startAgeOf($("startAge").value);'),
                       ("保育所に通い始めた年齢を渡す", 'input.childcareFromAge = Number($("childcareFrom").value);')):
        same(f"画面の入力: {name}", text in app, True)

    # --- B 保育所の公定価格(基本分)。調べた表の単価(保育標準時間、定員81〜90人)から別に計算する ---
    CV = RS["childcare_official_price"]["values"]
    price = {"other": CV["region_other"]["capacity_81_to_90"], "tokyo": CV["region_20_per_100_tokyo_23ku"]["capacity_81_to_90"]}

    def annual(region, ca):  # 子どもが ca 歳の年の額(月額 × 12)。6歳以上は0
        key = "infant_age_0" if ca == 0 else "age_1_2" if ca <= 2 else "age_3" if ca == 3 else "age_4_and_over" if ca <= 5 else None
        return price[region][key] * 12 if key else 0
    same("保育所: data/params/2026.json の単価は調べた表と同じ", P["childcare"]["basic_unit_price_monthly_yen"],
         {"other": {"infant": price["other"]["infant_age_0"], "age_1_2": price["other"]["age_1_2"], "age_3": price["other"]["age_3"],
                    "age_4_and_over": price["other"]["age_4_and_over"]},
          "tokyo_special_wards": {"infant": price["tokyo"]["infant_age_0"], "age_1_2": price["tokyo"]["age_1_2"], "age_3": price["tokyo"]["age_3"],
                                  "age_4_and_over": price["tokyo"]["age_4_and_over"]}})
    label = "保育所の公定価格(基本分)"
    plain = run(dict(base, children=[2015]))
    same("保育所: 入力がなければ項目がない", label in plain["children"]["items"], False)
    close("保育所: 通い始めた年齢が6歳(対象の年がない)なら公的部門の収支は変わらない",
          run(dict(base, children=[2015], childcareFromAge=6, options=dict(childrenShare=1)))["publicBalance"]["total"],
          run(dict(base, children=[2015], options=dict(childrenShare=1)))["publicBalance"]["total"], tol=0)
    ward = dict(base, places=[dict(fromAge=0, pref="13000", muni="13112")])           # 世田谷区(特別区)
    city = dict(base, places=[dict(fromAge=0, pref="13000", muni="13201")])           # 八王子市(特別区でない)
    moved = dict(base, places=[dict(fromAge=0, pref="13000", muni="13112"), dict(fromAge=33, pref="36000", muni="36208")])  # 子どもが3歳の年から三好市
    for frm in (0, 1, 2, 3):
        for tag, inp, region in (("都道府県だけ(その他地域)", base, lambda ca: "other"), ("世田谷区(20/100地域)", ward, lambda ca: "tokyo"),
                                 ("八王子市(その他地域)", city, lambda ca: "other"),
                                 ("子どもが0〜2歳の年は世田谷区、3歳の年から三好市", moved, lambda ca: "tokyo" if ca <= 2 else "other")):
            res = run(dict(inp, children=[2015], childcareFromAge=frm))
            want = sum(annual(region(ca), ca) for ca in range(frm, 6))
            close(f"保育所 {frm}歳から、{tag}: 累計", res["children"]["items"][label]["total"], want, tol=0)
    # 現在3歳の子(2023年生まれ)が1歳から: 1歳、2歳、3歳の年。直近1年は3歳児の額
    res = run(dict(base, children=[2023], childcareFromAge=1, options=dict(childrenShare=0.5)))
    close("保育所 2023年生まれ、1歳から: 累計", res["children"]["items"][label]["total"], annual("other", 1) + annual("other", 2) + annual("other", 3), tol=0)
    close("保育所 2023年生まれ、1歳から: 直近1年", res["children"]["items"][label]["latest"], annual("other", 3), tol=0)
    close("保育所: 半分を入れた場合の、本人の自治体の受け取りの項目(累計)", res["books"]["local"]["received"]["子どもの分: " + label]["total"],
          0.5 * (annual("other", 1) + annual("other", 2) + annual("other", 3)), tol=0)
    same("保育所: 項目は自治体の受け取りに入る", res["children"]["items"][label]["ledger"], "local")
    # 子ども2人に同じ年齢を使う。その年の制度で計算しても額は同じ
    two = run(dict(ward, children=[2012, 2016], childcareFromAge=2, options=dict(history=True, childrenShare=1)))
    close("保育所 子ども2人、2歳から、世田谷区、その年の制度: 累計", two["children"]["items"][label]["total"],
          2 * sum(annual("tokyo", ca) for ca in range(2, 6)), tol=0)
    without = run(dict(ward, children=[2012, 2016], options=dict(history=True, childrenShare=1)))
    close("保育所: 全部を入れた場合の、公的部門の収支の差", without["publicBalance"]["total"] - two["publicBalance"]["total"],
          2 * sum(annual("tokyo", ca) for ca in range(2, 6)), tol=0.01)

    # --- C 高校の就学支援金の所得制限(その年の制度で計算する場合)。調べた表から別に計算する ---
    HV = RS["high_school_support_history"]["values"]
    support = HV["fy2014"]["amount_public"]                                                     # 公立の就学支援金(年額)
    guide = HV["fy2020"]["income_guide_by_household"]["one_earner_high_school_and_junior_high"][0] * 10000  # 年収の目安(円)
    same("就学支援金: 調べた表の公立の額と年収の目安", [support, HV["fy2020"]["amount_public"], HV["fy2025"]["amount_public"], guide],
         [118800, 118800, 118800, 9100000])
    same("就学支援金: data/params/2026.json の私立の上限額は調べた表と同じ", P["education"]["high_school_tuition_support_cap_yen"],
         HV["fy2026"]["amount_private_full_time"])
    private = run(dict(base, school=dict(school, high="private")))
    close("私立高校: 補助の単価と就学支援金の上限額の3年分", private["books"]["local"]["received"]["私立高校"]["total"],
          3 * (P["education"]["private_high_school_subsidy_per_student_yen"] + HV["fy2026"]["amount_private_full_time"]), tol=0)

    def idx(name):
        return {int(v["time"][:4]): v["value"] for v in json.loads((raw / f"dashboard_history_{name}.json").read_text())["values"]}
    cpi = idx("cpi_total")
    male = {**idx("wage_male_to2019"), **idx("wage_male")}
    female = {**idx("wage_female_to2019"), **idx("wage_female")}
    wage = {y: (male[y] + female[y]) / 2 for y in male}
    w_last, c_last = max(wage), max(cpi)

    def grp(w, a):
        for name in w:
            lo = 0 if name.startswith("～") else int(name[:2])
            hi = 19 if name.startswith("～") else (999 if name.endswith("歳～") else int(name[3:5]))
            if lo <= a <= hi: return name

    def lost_by_year(birth, income, kids, start=22, education="大学"):
        """{年: 所得制限で受けられなかった就学支援金(現在の物価)}。所得制限があるのは2014〜2024年度で、2014年度以降の入学者。"""
        w, out = WAGE["annual_income_yen"][education], {}
        for by in kids:
            for ca in (15, 16, 17):
                y, pa = by + ca, by + ca - birth
                if not (2014 <= y <= 2024 and by + 15 >= 2014):   # 2013年度まで不徴収、2025年度は臨時支援金、2026年度から所得制限なし
                    continue
                nominal = income * w[grp(w, pa)] / w[grp(w, 2026 - birth)] * wage[min(y, w_last)] / wage[w_last] if pa >= start else 0
                if nominal >= guide:
                    out[y] = out.get(y, 0) + support * cpi[c_last] / cpi[min(y, c_last)]
        return out

    tuition = "公立高校の授業料"
    def compare(tag, birth, income, kids, years):
        inp = dict(base, birthYear=birth, income=income, children=kids)
        res, off = run(dict(inp, options=dict(history=True))), run(inp)
        want = lost_by_year(birth, income, kids)
        same(f"{tag}: 所得制限に当たる年", sorted(want), years)
        close(f"{tag}: 所得制限で受けられなかった就学支援金(累計)", res["children"]["lostSchoolSupport"]["total"], sum(want.values()), tol=0.01)
        close(f"{tag}: 同(直近1年)", res["children"]["lostSchoolSupport"]["latest"], 0, tol=0)
        close(f"{tag}: 自治体に渡した額の「公立高校の授業料」(累計)", res["books"]["local"]["paid"].get(tuition, {"total": 0})["total"], sum(want.values()), tol=0.01)
        close(f"{tag}: 2010〜2026年のうち、その年の「公立高校の授業料」が検算と違う年の数",
              sum(1 for y in range(2010, 2027) if abs(res["byAge"][y - birth]["local"]["paid"].get(tuition, 0) - want.get(y, 0)) > 0.01), 0, tol=0)
        close(f"{tag}: 選ばない場合は受けられなかった額が0", off["children"]["lostSchoolSupport"]["total"], 0, tol=0)
        same(f"{tag}: 選ばない場合は「公立高校の授業料」の項目がない", tuition in off["books"]["local"]["paid"], False)
        return res, off

    # 2003年生まれの子(2018〜2020年が高校生): 年収2,000万円は3年とも当たる。年収400万円は当たらない
    rich, rich_off = compare("年収2,000万円、子ども2003年生まれ", 1975, 20000000, [2003], [2018, 2019, 2020])
    low, low_off = compare("年収400万円、子ども2003年生まれ", 1975, 4000000, [2003], [])
    close("年収2,000万円: 2018年の額は 118,800円 × 物価の比", rich["byAge"][2018 - 1975]["local"]["paid"][tuition], 118800 * cpi[c_last] / cpi[2018], tol=0.01)
    close("選ばない場合: 公的部門の収支は、子どもの入力だけの場合と同じ(年収2,000万円)", rich_off["publicBalance"]["total"],
          run(dict(base, birthYear=1975, income=20000000, children=[2003], options=dict(history=False)))["publicBalance"]["total"], tol=0)
    # 年収の高い人と低い人の、自治体に渡した額のうち授業料を除いた項目は、授業料を足しても変わらない(子どもなしの場合と同じ)
    nokid = run(dict(base, birthYear=1975, income=20000000, options=dict(history=True)))
    close("年収2,000万円: 自治体に渡した額の差(子どもなしの場合との差)= 授業料", rich["totals"]["local"]["paid"]["total"] - nokid["totals"]["local"]["paid"]["total"],
          rich["children"]["lostSchoolSupport"]["total"], tol=0.01)
    # 学年進行: 1998年生まれ(2013年度に入学)は当たらない。1999年生まれ(2014年度に入学)は3年とも当たる
    compare("年収2,000万円、子ども1998年生まれ(2013年度に入学)", 1970, 20000000, [1998], [])
    compare("年収2,000万円、子ども1999年生まれ(2014年度に入学)", 1970, 20000000, [1999], [2014, 2015, 2016])
    # 2025年度は臨時支援金があるので0、2026年度は所得制限なし: 2009年生まれは2024年だけ
    compare("年収2,000万円、子ども2009年生まれ", 1980, 20000000, [2009], [2024])
    # 2人が同じ年に高校生(2003年と2004年生まれ): 2019年と2020年は2人分
    res, _ = compare("年収2,000万円、子ども2人(2003、2004年生まれ)", 1975, 20000000, [2003, 2004], [2018, 2019, 2020, 2021])
    close("子ども2人: 2019年の授業料は2人分", res["byAge"][2019 - 1975]["local"]["paid"][tuition], 2 * 118800 * cpi[c_last] / cpi[2019], tol=0.01)
    # 名目の年収が、途中の年から年収の目安以上になる人(年収1,100万円。2018、2019年は約850万円、2020年から910万円以上):
    # 子どもが高校生の2018〜2023年のうち、2020年からの年だけが当たる
    compare("年収1,100万円、子ども2人(2003、2006年生まれ)", 1975, 11000000, [2003, 2006], [2020, 2021, 2022, 2023])

    # --- D 配電線(架空線)の建設費の目安。表示だけで、収支には入れない ---
    EV = RS["electricity_distribution"]["values"]["construction_cost_per_km"]
    per_m = EV["overhead_line_100m_yen_per_km"] * 1e8 / 1000
    place = json.loads((ROOT / "data/place.json").read_text())
    close("配電線: data/place.json の1m当たりの建設費", place["power_line"]["construction_yen_per_m"], per_m, tol=0)
    road = dict(base, pref="36000", muni="36208", road=dict(metersPerPerson=673.0))
    res = run(road)
    close("配電線: 建設費の目安 = 1人当たりの道路の長さ × 1m当たりの建設費", res["road"]["power"], 673.0 * 20000, tol=0.01)
    same("配電線: 収支の項目に入っていない(項目の数)",
         sum(1 for k in ("work", "national", "local", "social") for side in ("paid", "received") for name in res["books"][k][side] if "配電" in name), 0)


def check_elderly():
    """年金にかかる税、65歳以上の介護保険料、後期高齢者医療の保険料、働いていない年の国民健康保険、介護の給付、65歳以上の比較の相手。"""
    print("例12: 年金にかかる税、65歳以上の介護保険料、後期高齢者医療の保険料、働いていない年の国民健康保険、介護の給付、65歳以上の比較の相手")
    raw = ROOT / "data/raw"
    ER = json.loads((raw / "elderly_research.json").read_text())["items"]
    CARE = json.loads((ROOT / "data/care.json").read_text())
    school = dict(elementary="public", junior_high="public", high="public")
    N = P["national_health_insurance"]
    PV, CV, LV = (ER[k]["values"] for k in ("public_pension_deduction", "care_premium_65_plus", "late_elderly_medical_premium"))
    LM, LC, LR = LV["medical_part_fy2026_2027"], LV["child_support_part_fy2026"], LV["per_capita_reduction_fy2026"]
    stage_of = {s["stage"]: s for s in CV["stages"]}
    CARE_LABEL, CP_LABEL, LATE = "介護の給付(年齢別の平均)", "介護保険料(65歳以上)", "後期高齢者医療の保険料"

    def same(name, got, want):
        ok = got == want
        print(f"  {'一致' if ok else '不一致'} {name}: 計算ツール {got} / 検算 {want}")
        if not ok:
            failures.append(name)

    # --- 検算の式。調べた表の行をそのまま読む ---
    def pension_misc(revenue, age):
        """公的年金等の雑所得。調べた表の、収入金額の範囲(境目を含むかどうかも表のとおり)に当たる行を使う"""
        for r in PV["age_65_plus" if age >= 65 else "under_65"]:
            lo, hi = r["revenue_min_yen"], r["revenue_max_yen"]
            above = revenue > lo if r.get("min_exclusive") else revenue >= lo
            below = hi is None or (revenue <= hi if r.get("max_inclusive") else revenue < hi)
            if above and below:
                return 0 if r.get("income_is_zero") else revenue * r["income_rate"] - r["income_subtract_yen"]

    def care_premium(total_income, pension_revenue, misc, welfare=False, basic=430000):
        """[65歳以上の介護保険料, 段階]。本人1人の世帯。住民税が課税かどうかは、合計所得金額が住民税の基礎控除を超えるかどうか"""
        etc = pension_revenue + total_income - misc  # 年金収入等
        if welfare:
            n = 1
        elif total_income <= basic:
            n = 1 if etc <= 826500 else 2 if etc <= 1200000 else 3
        else:
            n = next(k for k in range(6, 14) if stage_of[k]["total_income_max_exclusive_yen"] is None
                     or total_income < stage_of[k]["total_income_max_exclusive_yen"])
        return CV["national_average_base_premium_monthly_yen"] * 12 * stage_of[n]["final_rate"], n

    def late_premium(total_income, misc):
        """[医療分, 子ども分, 均等割の軽減の割合]"""
        judged = total_income - min(misc, 150000)
        red = 0
        for tier in LR["tiers"]:
            if judged <= LR["base_yen"] + tier["per_insured_add_yen"] * 1:
                red = tier["reduction"]
                break
        base = max(0, total_income - LV["income_basis"]["basic_deduction_yen"])
        part = lambda v: min(v["cap_annual_yen"], v["per_capita_levy_annual_yen"] * (1 - red) + base * v["income_rate"])
        return part(LM), part(LC), red

    def nhi(income, age):
        """国民健康保険の医療分、支援金分、子ども分、介護分(40〜64歳だけ)"""
        base = max(0, income - N["base_deduction"])
        keys = ("medical", "support", "child") + (("care",) if 40 <= age <= 64 else ())
        return {k: min(N["cap_yen"][k], base * N["income_rate"][k] + N["per_capita_yen"][k]) for k in keys}

    def care_benefit(a):
        """人口1人当たりの介護の給付額。調べた表の保険給付額(百万円)÷ 総人口(千人)を、円に四捨五入する"""
        for r in ER["care_benefit_by_age"]["values"]["by_age"]:
            name = r["age"]
            if name in ("90歳以上", "65歳以上"):   # 足し上げの行は使わない
                continue
            lo = int(name[:2])
            hi = 999 if name.endswith("以上") else int(name[3:5])
            if lo <= a <= hi:
                return round(r["insurance_benefit_million_yen"] * 1e6 / (r["population_thousand"] * 1e3))
        return 0

    def taxes(total_income, insurance):
        basic = next(a for top, a in P["income_tax"]["basic_deduction"] if top is None or total_income <= top)
        taxable = math.floor(max(0, total_income - insurance - basic) / 1000) * 1000
        res_base = max(0, total_income - insurance - 430000)
        return bracket(taxable) * 1.021, res_base * 0.10 + (4000 if res_base > 0 else 0), (1000 if res_base > 0 else 0)

    def med(a):
        for name, v in MED["by_age"].items():
            lo = int(name.split("～")[0]) if "～" in name else 90
            hi = int(name.split("～")[1].replace("歳", "")) if "～" in name else 999
            if lo <= a <= hi:
                return v["benefit_per_capita_yen"]

    def expected(age, pension, work_income=0, welfare=False, idle=True, self_employed=False):
        """直近1年の額。働いていない人(idle)、または仕事の所得が work_income の人"""
        misc = pension_misc(pension, age) if pension else 0
        total = work_income + misc
        e = dict(misc=misc, care=0, late_medical=0, late_child=0, nhi={}, stage=None, reduction=None)
        if age >= 75:
            e["late_medical"], e["late_child"], e["reduction"] = late_premium(total, misc)
        elif self_employed or (idle and (age >= 65 or (age >= 60 and total > 0))):
            e["nhi"] = nhi(total, age)
        if age >= 65:
            e["care"], e["stage"] = care_premium(total, pension, misc, welfare)
        e["premiums"] = e["care"] + e["late_medical"] + e["late_child"] + sum(e["nhi"].values())
        return e

    def paid(res, word):
        return latest_sum(res, "social", "paid", word)

    # --- (0) data/params/2026.json と data/care.json の値が、調べた表と一致する ---
    for k in ("public_pension_deduction", "care_premium_65_plus", "late_elderly_medical_premium", "care_benefit_by_age", "average_pension"):
        close(f"調べた表: {k} は確認済み", int(ER[k]["status"] == "confirmed"), 1, tol=0)
    D = P["public_pension_deduction"]
    for key, age in (("under_65", 64), ("age_65_plus", 65)):
        # 表の境目と、その前後、行の中ほどの収入金額で、params の速算表と調べた表の行が同じ雑所得になる
        points = sorted({x + d for r in PV[key] for x in (r["revenue_min_yen"], r["revenue_max_yen"] or 0) for d in (-1, 0, 1, 250000) if x + d >= 0})
        def by_params(x):
            row = next(r for r in D[key] if r[0] is None or x <= r[0])
            return max(0, x * row[1] - row[2])
        close(f"公的年金等控除の速算表({key}): 調べた表と違う雑所得になる収入金額の数({len(points)}点のうち)",
              sum(1 for x in points if abs(by_params(x) - pension_misc(x, age)) > 1e-6), 0, tol=0)
    C = P["care_premium_65_plus"]
    close("介護保険料: 基準額(月額)", C["base_monthly_yen"], CV["national_average_base_premium_monthly_yen"], tol=0)
    same("介護保険料: 本人が非課税の段階(第1〜3段階)の年金収入等の上限と割合",
         [[s["stage"], s["pension_income_etc_max_yen"], s["rate"]] for s in C["stages"] if not s["taxed"]],
         [[n, stage_of[n].get("pension_income_etc_max_yen"), stage_of[n]["final_rate"]] for n in (1, 2, 3)])
    same("介護保険料: 本人が課税の段階(第6〜13段階)の合計所得金額の上限と割合",
         [[s["stage"], s["total_income_below_yen"], s["rate"]] for s in C["stages"] if s["taxed"]],
         [[n, stage_of[n]["total_income_max_exclusive_yen"], stage_of[n]["final_rate"]] for n in range(6, 14)])
    close("介護保険料: 第1・第2段階の境は2026年度の額", C["stages"][0]["pension_income_etc_max_yen"], CV["pension_income_etc_threshold_by_fiscal_year_yen"]["2026"], tol=0)
    L = P["late_elderly_medical"]
    same("後期高齢者医療: 均等割額、所得割率、賦課限度額(医療分と子ども分)",
         [L["per_capita_yen"], L["income_rate"], L["cap_yen"]],
         [dict(medical=LM["per_capita_levy_annual_yen"], child=LC["per_capita_levy_annual_yen"]), dict(medical=LM["income_rate"], child=LC["income_rate"]),
          dict(medical=LM["cap_annual_yen"], child=LC["cap_annual_yen"])])
    same("後期高齢者医療: 所得割の基礎控除と、均等割の軽減の基準", [L["base_deduction"], L["per_capita_reduction"]["base_yen"], L["per_capita_reduction"]["tiers"]],
         [LV["income_basis"]["basic_deduction_yen"], LR["base_yen"], [[x["per_insured_add_yen"], x["reduction"]] for x in LR["tiers"]]])
    close("平均の厚生年金(月額)", P["average_pension"]["employees_pension_monthly_yen"],
          ER["average_pension"]["values"]["employees_pension_type1_old_age"]["recipients_average_monthly_yen"], tol=0)
    close("介護の給付: data/care.json の階級の数(40～64歳から95歳以上まで)", len(CARE["by_age"]), 8, tol=0)
    for g in CARE["by_age"]:
        close(f"介護の給付: data/care.json の{g['age']}の額 = 保険給付額 ÷ 人口", g["benefit_per_capita_yen"], care_benefit(g["from_age"]), tol=0)
    close("介護の給付: 39歳は0円", care_benefit(39), 0, tol=0)

    # --- (a) 年金を受けていない現役の人。40歳未満は何も変わらず、40歳以上は介護の給付だけが加わる ---
    def worker(birth):
        return dict(birthYear=birth, education="大学", school=school, university="private", work="employee", income=6000000,
                    industry="104", size="26", pref="13000", filed=True)
    new_words = ("介護の給付", CP_LABEL, LATE, "国民健康保険", "入力した保険料")
    for birth in (1990, 1987, 1986, 1980):
        age = 2026 - birth
        res = run(worker(birth))
        got = res["books"]["social"]["received"]
        want_care = sum(care_benefit(a) for a in range(age + 1))
        tag = f"{age}歳の会社員"
        close(f"{tag}: 介護の給付(累計)", got.get(CARE_LABEL, {"total": 0})["total"], want_care, tol=0)
        close(f"{tag}: 社会保険の受け取り(累計)= 医療の給付 + 介護の給付", res["totals"]["social"]["received"]["total"],
              sum(med(a) for a in range(age + 1)) + want_care, tol=0)
        same(f"{tag}: 社会保険の受け取りの項目", sorted(got), sorted(["医療の給付"] + ([CARE_LABEL] if age >= 40 else [])))
        close(f"{tag}: 社会保険に渡した額に、高齢の年の項目がない(項目の数)",
              sum(1 for k in res["books"]["social"]["paid"] if any(w in k for w in new_words)), 0, tol=0)
        close(f"{tag}: 年金にかかる税と高齢の年の保険料を計上した年の数", sum(res["elderly"]["years"].values()), 0, tol=0)
        e = employee_expected(6000000, age, LAB["industries"]["104"]["by_size"]["26"]["share"])
        close(f"{tag}: 社会保険料(本人分、直近1年)は、これまでの検算と同じ", paid(res, "(本人分)"), e["employee"])
        close(f"{tag}: 所得税(直近1年)は、これまでの検算と同じ", latest(res, "national", "paid", "所得税"), e["income_tax"])
        close(f"{tag}: 住民税(直近1年)は、これまでの検算と同じ", latest(res, "local", "paid", "住民税"), e["resident"])
    close("39歳: 39歳の年に介護の給付がない", run(worker(1987))["byAge"][39]["social"]["received"].get(CARE_LABEL, 0), 0, tol=0)
    res = run(worker(1986))
    close("40歳: 40歳の年の介護の給付", res["byAge"][40]["social"]["received"][CARE_LABEL], CARE["by_age"][0]["benefit_per_capita_yen"], tol=0)
    close("40歳: 計算式の介護の給付", next(x["amount"] for x in res["steps"] if x["label"] == CARE_LABEL), CARE["by_age"][0]["benefit_per_capita_yen"], tol=0)
    half = run(dict(worker(1960), medicalRatio=0.5))
    close("医療費の割合50%: 介護の給付は変わらない", half["books"]["social"]["received"][CARE_LABEL]["total"],
          sum(care_benefit(a) for a in range(67)), tol=0)

    # --- (b) 1950年生まれ、65歳まで会社員、年金年180万円、働いていない ---
    def retired(birth, pension, stop=65, start=None, **more):
        inp = dict(birthYear=birth, education="高校", school=school, university="private", work="none", stopAge=stop, lastIncome=5000000,
                   pref="13000", filed=True)
        if pension:
            inp["pension"] = dict(annual=pension, startAge=stop if start is None else start)
        return dict(inp, **more)

    def compare(tag, res, e, age):
        ins = e["premiums"]
        it, rt, forest = taxes(e["total"] if "total" in e else e["misc"], ins)
        for name, got, want in ((CP_LABEL, latest(res, "social", "paid", CP_LABEL), e["care"]),
                                (LATE + "(医療分)", latest(res, "social", "paid", LATE + "(医療分)"), e["late_medical"]),
                                (LATE + "(子ども分)", latest(res, "social", "paid", LATE + "(子ども分)"), e["late_child"]),
                                ("国民健康保険", paid(res, "国民健康保険"), sum(e["nhi"].values())),
                                ("国民健康保険(介護分)", latest(res, "social", "paid", "国民健康保険(介護分)"), e["nhi"].get("care", 0)),
                                ("所得税", latest(res, "national", "paid", "所得税"), it), ("住民税", latest(res, "local", "paid", "住民税"), rt),
                                ("森林環境税", latest(res, "national", "paid", "森林環境税"), forest),
                                ("介護の給付", latest(res, "social", "received", CARE_LABEL), care_benefit(age))):
            close(f"{tag}: {name}", got, want, tol=0.01)
        return it, rt, forest

    res = run(retired(1950, 1800000))
    e = expected(76, 1800000)
    print("  1950年生まれ、65歳まで会社員、年金年180万円、働いていない(直近1年)")
    close("(b) 公的年金等控除後の雑所得(180万円 − 110万円)", res["elderly"]["latest"]["pension"]["income"], 700000, tol=0)
    close("(b) 公的年金等控除後の雑所得(調べた表から)", res["elderly"]["latest"]["pension"]["income"], e["misc"], tol=0)
    close("(b) 計算式の雑所得", next(x["amount"] for x in res["steps"] if x["label"] == "公的年金等の雑所得(計算の前提)"), 700000, tol=0)
    it, rt, forest = compare("(b)", res, e, 76)
    # 手で書いた額: 第6段階(課税、合計所得金額120万円未満)の割合1.2。均等割は5割軽減(70万円 − 15万円 = 55万円 ≤ 74万円)
    close("(b) 介護保険料(65歳以上)= 6,225円 × 12 × 1.2", latest(res, "social", "paid", CP_LABEL), 89640, tol=0.01)
    same("(b) 介護保険料の段階", res["elderly"]["latest"]["care"]["stage"], 6)
    close("(b) 後期高齢者医療の保険料(医療分)= 56,083円 × 0.5 + 27万円 × 10.17%", latest(res, "social", "paid", LATE + "(医療分)"), 56083 * 0.5 + 270000 * 0.1017, tol=0.01)
    close("(b) 後期高齢者医療の保険料(子ども分)= 1,351円 × 0.5 + 27万円 × 0.25%", latest(res, "social", "paid", LATE + "(子ども分)"), 1351 * 0.5 + 270000 * 0.0025, tol=0.01)
    close("(b) 所得税(70万円 − 保険料 − 基礎控除104万円 は0円以下)", latest(res, "national", "paid", "所得税"), 0, tol=0)
    close("(b) 住民税 =(70万円 − 保険料 − 43万円)× 10% + 4,000円", latest(res, "local", "paid", "住民税"),
          (700000 - 89640 - 55500.5 - 1350.5 - 430000) * 0.1 + 4000, tol=0.01)
    close("(b) 介護の給付(75～79歳)", latest(res, "social", "received", CARE_LABEL), 137166, tol=0)
    close("(b) 社会保険に渡した額(直近1年)= 介護保険料 + 後期高齢者医療の保険料", res["totals"]["social"]["paid"]["latest"], e["premiums"], tol=0.01)
    close("(b) 計算式の保険料の合計", sum(x["amount"] for x in res["steps"] if x["ledger"] == "social" and x["side"] == "paid"),
          res["totals"]["social"]["paid"]["latest"], tol=0.01)
    close("(b) 消費税(国の分): 手取りは、年金 − 保険料 − 税。消費の割合は、世帯主が65歳以上の無職世帯の値", latest(res, "national", "paid", "消費税(国の分)"),
          cons_tax(1800000 - e["premiums"] - it - rt - forest, retired=True)[0], tol=0.01)
    # 累計: 介護保険料は65〜76歳の12年、国民健康保険は65〜74歳の10年、後期高齢者医療の保険料は75、76歳の2年。どの年も同じ額
    e70 = expected(70, 1800000)
    close("(b) 介護保険料(65歳以上)(累計、12年分)", res["books"]["social"]["paid"][CP_LABEL]["total"], 12 * e["care"], tol=0.1)
    close("(b) 国民健康保険(累計、65〜74歳の10年分)", sum(v["total"] for k, v in res["books"]["social"]["paid"].items() if "国民健康保険" in k),
          10 * sum(e70["nhi"].values()), tol=0.1)
    close("(b) 後期高齢者医療の保険料(累計、2年分)", sum(v["total"] for k, v in res["books"]["social"]["paid"].items() if LATE in k),
          2 * (e["late_medical"] + e["late_child"]), tol=0.1)
    close("(b) 介護の給付(累計、40〜76歳)", res["books"]["social"]["received"][CARE_LABEL]["total"], sum(care_benefit(a) for a in range(77)), tol=0)
    same("(b) 計上した年の数(雑所得、介護保険料、後期高齢者医療、働いていない年の国民健康保険、制度の前の国民健康保険、入力した保険料)",
         [res["elderly"]["years"][k] for k in ("pensionIncome", "carePremium", "lateElderly", "nhiNotWorking", "nhiBeforeLateElderly", "premiumsInput")],
         [12, 12, 2, 10, 0, 0])
    close("(b) 64歳の年(会社員の最後の年)に、65歳以上の介護保険料がない", res["byAge"][64]["social"]["paid"].get(CP_LABEL, 0), 0, tol=0)
    close("(b) 64歳の年には、健康保険の介護保険料(40〜64歳の分)がある", int(res["byAge"][64]["social"]["paid"].get("介護保険(本人分)", 0) > 0), 1, tol=0)
    for k, name in (("work", "勤め先"), ("national", "国"), ("local", "自治体"), ("social", "社会保険")):
        close(f"(b) 年ごとの収支の合計({name})", sum(r["balance"][k] for r in res["byAge"]), res["totals"][k]["balance"]["total"])

    # 年齢と年金の額を変えた場合(60歳で働くのをやめ、60歳から年金を受けている人。直近1年)
    for birth in (1964, 1962, 1961, 1956, 1952, 1951, 1936, 1930):
        age = 2026 - birth
        for pension in (0, 500000, 600000, 600001, 800000, 826500, 826501, 1000000, 1100000, 1100001, 1200000, 1200001, 1300000, 1530000, 1530001,
                        1680000, 1680001, 1990000, 1990001, 2250000, 2250001, 2400000, 3300000, 4000000, 4100000, 8000000, 12000000, 30000000):
            res = run(retired(birth, pension, stop=60))
            e = expected(age, pension)
            tag = f"{age}歳、年金{pension:,}円"
            got_misc = res["elderly"]["latest"]["pension"]["income"] if res["elderly"]["latest"]["pension"] else 0
            ok = abs(got_misc - e["misc"]) <= 0.01
            it, rt, forest = taxes(e["misc"], e["premiums"])
            checks = (("介護保険料", latest(res, "social", "paid", CP_LABEL), e["care"]),
                      ("後期高齢者医療(医療分)", latest(res, "social", "paid", LATE + "(医療分)"), e["late_medical"]),
                      ("後期高齢者医療(子ども分)", latest(res, "social", "paid", LATE + "(子ども分)"), e["late_child"]),
                      ("国民健康保険", paid(res, "国民健康保険"), sum(e["nhi"].values())),
                      ("国民健康保険(介護分)", latest(res, "social", "paid", "国民健康保険(介護分)"), e["nhi"].get("care", 0)),
                      ("社会保険に渡した額", res["totals"]["social"]["paid"]["latest"], e["premiums"]),
                      ("所得税", latest(res, "national", "paid", "所得税"), it), ("住民税", latest(res, "local", "paid", "住民税"), rt),
                      ("森林環境税", latest(res, "national", "paid", "森林環境税"), forest),
                      ("介護の給付", latest(res, "social", "received", CARE_LABEL), care_benefit(age)),
                      ("計算式の保険料の合計", sum(x["amount"] for x in res["steps"] if x["ledger"] == "social" and x["side"] == "paid"), e["premiums"]))
            wrong = [name for name, got, want in checks if abs(got - want) > 0.01] + ([] if ok else ["雑所得"])
            stage = res["elderly"]["latest"]["care"]["stage"] if res["elderly"]["latest"]["care"] else None
            red = res["elderly"]["latest"]["lateElderly"]["reduction"] if res["elderly"]["latest"]["lateElderly"] else None
            if stage != e["stage"]: wrong.append("段階")
            if red != e["reduction"]: wrong.append("軽減")
            print(f"  {'一致' if not wrong else '不一致'} {tag}: 雑所得 {e['misc']:,.0f}、段階 {e['stage']}、軽減 {e['reduction']}、"
                  f"保険料 計算ツール {res['totals']['social']['paid']['latest']:,.0f} / 検算 {e['premiums']:,.0f}、"
                  f"所得税 {it:,.0f}、住民税 {rt:,.0f}" + (f"。違う項目: {wrong}" if wrong else ""))
            if wrong:
                failures.append(tag)
    # 後期高齢者医療の均等割の軽減: 資料にある単身の年金収入の例(168万円、199万円、225万円)が、7割、5割、2割の上限になる
    for pension, red in ((1680000, 0.7), (1680001, 0.5), (1990000, 0.5), (1990001, 0.2), (2250000, 0.2), (2250001, 0)):
        close(f"均等割の軽減: 76歳、年金{pension:,}円", run(retired(1950, pension))["elderly"]["latest"]["lateElderly"]["reduction"], red, tol=0)
    same("均等割の軽減: 調べた表の年金収入の例", [x["pension_example_single_yen"] for x in LR["tiers"]], [1680000, 1990000, 2250000])
    # 介護保険料の段階の境(本人1人の世帯): 年金80万円は第1段階、100万円は第2段階、130万円は第3段階、154万円(雑所得44万円)は第6段階、
    # 230万円(雑所得120万円)は第7段階、810万円(雑所得624万円)は第12段階、920万円(雑所得728.5万円)は第13段階
    for pension, n in ((800000, 1), (826500, 1), (826501, 2), (1200000, 2), (1200001, 3), (1530000, 3), (1530001, 6), (2299999, 6), (2300000, 7), (8100000, 12), (9200000, 13)):
        close(f"介護保険料の段階: 70歳、年金{pension:,}円", run(retired(1956, pension, stop=60))["elderly"]["latest"]["care"]["stage"], n, tol=0)
    # 生活保護を受けている年は第1段階。年金がなくても、65歳以上の介護保険料と後期高齢者医療の保険料(均等割の7割軽減)を計上する
    res = run(retired(1950, 0, welfare=dict(annual=1000000, startAge=70)))
    close("生活保護、年金なし: 介護保険料(第1段階)", latest(res, "social", "paid", CP_LABEL), 6225 * 12 * 0.285, tol=0.01)
    close("生活保護、年金なし: 後期高齢者医療の保険料(均等割の7割軽減)", paid(res, LATE), (56083 + 1351) * 0.3, tol=0.01)
    res = run(retired(1950, 2400000, welfare=dict(annual=1000000, startAge=70)))
    same("生活保護、年金240万円: 段階は第1段階", res["elderly"]["latest"]["care"]["stage"], 1)
    # 所得を申告していない場合は、年金にかかる税も保険料も計上しない
    res = run(retired(1950, 1800000, filed=False))
    close("申告していない: 社会保険に渡した額(累計)", res["totals"]["social"]["paid"]["total"], 0, tol=0)
    close("申告していない: 所得税と住民税(累計)", res["books"]["national"]["paid"].get("所得税", {"total": 0})["total"]
          + res["books"]["local"]["paid"].get("住民税", {"total": 0})["total"], 0, tol=0)
    close("申告していない: 介護の給付は変わらない", res["books"]["social"]["received"][CARE_LABEL]["total"], sum(care_benefit(a) for a in range(77)), tol=0)

    # 働いている65歳以上の人: 給与や事業の所得と、年金の雑所得を合算する
    share = LAB["industries"]["104"]["by_size"]["26"]["share"]
    def emp_income(salary):  # 給与所得(令和8年分)
        ded = salary * 0.4 - 100000 if salary <= 1800000 else salary * 0.3 + 80000 if salary <= 3600000 else salary * 0.2 + 440000 \
            if salary <= 6600000 else salary * 0.1 + 1100000 if salary <= 8500000 else 1950000
        return max(0, salary - max(740000, ded))
    for birth, tag in ((1959, "67歳の会社員、年収400万円、年金150万円"), (1949, "77歳の会社員、年収400万円、年金150万円")):
        age = 2026 - birth
        res = run(dict(worker(birth), education="高校", income=4000000, pension=dict(annual=1500000, startAge=65)))
        ee = employee_expected(4000000, age, share)
        wi = emp_income(4000000)
        e = expected(age, 1500000, work_income=wi, idle=False)
        close(f"{tag}: 雑所得", res["elderly"]["latest"]["pension"]["income"], 400000, tol=0)
        if age >= 75:   # 厚生年金は69歳まで、健康保険は74歳までなので、75歳以上の本人分は雇用保険だけ
            ee["employee"] = 0.005 * 4000000
        close(f"{tag}: 厚生年金(69歳まで)、健康保険(74歳まで)、雇用保険の本人分", paid(res, "(本人分)"), ee["employee"])
        close(f"{tag}: 健康保険の介護保険料(40〜64歳の分)はかからない", paid(res, "介護保険("), 0, tol=0)
        close(f"{tag}: 国民健康保険はかからない", paid(res, "国民健康保険"), 0, tol=0)
        close(f"{tag}: 介護保険料(65歳以上)", latest(res, "social", "paid", CP_LABEL), e["care"], tol=0.01)
        close(f"{tag}: 後期高齢者医療の保険料", paid(res, LATE), e["late_medical"] + e["late_child"], tol=0.01)
        if age >= 75:
            close(f"{tag}: 健康保険料は0", paid(res, "健康保険"), 0, tol=0)
        it, rt, forest = taxes(wi + 400000, ee["employee"] + e["premiums"])
        close(f"{tag}: 所得税(給与所得と雑所得の合計から)", latest(res, "national", "paid", "所得税"), it, tol=0.01)
        close(f"{tag}: 住民税(給与所得と雑所得の合計から)", latest(res, "local", "paid", "住民税"), rt, tol=0.01)
    for birth, tag in ((1958, "68歳の自営業、付加価値300万円、年金120万円"), (1948, "78歳の自営業、付加価値300万円、年金120万円")):
        age = 2026 - birth
        res = run(dict(birthYear=birth, education="高校", school=school, university="private", work="self", valueAdded=3000000,
                       pension=dict(annual=1200000, startAge=65), pref="13000", filed=True))
        e = expected(age, 1200000, work_income=3000000, idle=False, self_employed=True)
        close(f"{tag}: 国民健康保険(事業の所得と雑所得の合計から。介護分はない)", paid(res, "国民健康保険"), sum(e["nhi"].values()), tol=0.01)
        close(f"{tag}: 国民健康保険(介護分)", latest(res, "social", "paid", "国民健康保険(介護分)"), 0, tol=0)
        close(f"{tag}: 国民年金はかからない", latest(res, "social", "paid", "国民年金"), 0, tol=0)
        close(f"{tag}: 介護保険料(65歳以上)", latest(res, "social", "paid", CP_LABEL), e["care"], tol=0.01)
        close(f"{tag}: 後期高齢者医療の保険料", paid(res, LATE), e["late_medical"] + e["late_child"], tol=0.01)
        it, rt, forest = taxes(3000000 + 100000, e["premiums"])
        close(f"{tag}: 所得税", latest(res, "national", "paid", "所得税"), it, tol=0.01)
        close(f"{tag}: 住民税", latest(res, "local", "paid", "住民税"), rt, tol=0.01)
        close(f"{tag}: 計算式の保険料の合計", sum(x["amount"] for x in res["steps"] if x["ledger"] == "social" and x["side"] == "paid"),
              res["totals"]["social"]["paid"]["latest"], tol=0.01)

    # --- (c) 70歳の人: 国民健康保険が計上され、介護分はかからない ---
    res = run(retired(1956, 2000000))
    e = expected(70, 2000000)
    b = res["books"]["social"]["paid"]
    close("(c) 70歳、年金200万円: 国民健康保険(医療分、直近1年)", latest(res, "social", "paid", "国民健康保険(医療分)"),
          (900000 - 430000) * N["income_rate"]["medical"] + N["per_capita_yen"]["medical"], tol=0.01)
    close("(c) 70歳: 国民健康保険(医療分、支援金分、子ども分の合計)", paid(res, "国民健康保険"), sum(e["nhi"].values()), tol=0.01)
    same("(c) 70歳: 国民健康保険(介護分)の項目がない(65〜70歳のどの年にもかからない)", "国民健康保険(介護分)" in b, False)
    close("(c) 70歳: 介護保険料(65歳以上)は別に計上される", latest(res, "social", "paid", CP_LABEL), e["care"], tol=0.01)
    close("(c) 70歳: 後期高齢者医療の保険料はない", paid(res, LATE), 0, tol=0)
    close("(c) 70歳: 国民健康保険を計上した年の数(65〜70歳)", res["elderly"]["years"]["nhiNotWorking"], 6, tol=0)
    step = next(x for x in res["steps"] if x["label"] == "国民健康保険(医療分)")
    same("(c) 70歳: 計算式に、所得(年金の雑所得)と基礎控除を書いている", "(所得900,000円(公的年金等の雑所得) − 430,000円) × 8.33% + 均等割40,870円" in step["formula"], True)
    # 所得がない70歳は均等割だけ。所得がない62歳には計上しない。年金がある62歳には計上し、介護分もかかる
    res = run(retired(1956, 0, stop=60))
    close("70歳、年金なし: 国民健康保険は均等割だけ", paid(res, "国民健康保険"), sum(N["per_capita_yen"][k] for k in ("medical", "support", "child")), tol=0.01)
    step = next(x for x in res["steps"] if x["label"] == "国民健康保険(医療分)")
    same("70歳、年金なし: 計算式は「所得割の対象になる額0円」と書く(負の額に料率をかける式を出さない)",
         [step["formula"].startswith("所得割の対象になる額0円(所得0円が430,000円以下のため) × 8.33% + 均等割40,870円"), "(所得0円 −" in step["formula"]], [True, False])
    close("62歳、年金なし: 国民健康保険は計上しない", paid(run(retired(1964, 0, stop=60)), "国民健康保険"), 0, tol=0)
    res = run(retired(1964, 1500000, stop=60))
    close("62歳、年金150万円: 国民健康保険(介護分を含む)", paid(res, "国民健康保険"), sum(expected(62, 1500000)["nhi"].values()), tol=0.01)
    close("62歳、年金150万円: 国民健康保険(介護分)", latest(res, "social", "paid", "国民健康保険(介護分)"),
          (1500000 * 0.75 - 275000 - 430000) * N["income_rate"]["care"] + N["per_capita_yen"]["care"], tol=0.01)
    close("62歳: 59歳の年(働いていた年)に国民健康保険がない", sum(v for k, v in res["byAge"][59]["social"]["paid"].items() if "国民健康保険" in k), 0, tol=0)
    # 国民健康保険の計算式(自営業): 上限に当たる場合は、上限の額にしたことを書く
    rich = run(dict(birthYear=1975, education="高校", school=school, university="private", work="self", valueAdded=20000000, pref="13000", filed=True))
    step = next(x for x in rich["steps"] if x["label"] == "国民健康保険(医療分)")
    close("自営業、付加価値2,000万円: 国民健康保険(医療分)は上限", step["amount"], N["cap_yen"]["medical"], tol=0)
    same("自営業、付加価値2,000万円: 計算式に、上限を超える前の額と上限を書いている",
         "(所得20,000,000円 − 430,000円) × 8.33% + 均等割40,870円 = 1,671,051円。上限の670,000円を超えるので、上限の額とする" in step["formula"], True)

    # --- (d) 保険料を入力した場合: 入力した額を使い、式の保険料は計算しない ---
    res = run(retired(1950, 1800000, premiums=200000))
    b = res["books"]["social"]["paid"]
    close("(d) 入力した保険料(直近1年)", latest(res, "social", "paid", "入力した保険料"), 200000, tol=0)
    close("(d) 入力した保険料(累計。働くのをやめた65歳から76歳の12年分)", b["入力した保険料"]["total"], 12 * 200000, tol=0)
    same("(d) 式で計算する保険料(介護保険料、後期高齢者医療、国民健康保険)の項目がない", [k for k in b if CP_LABEL in k or LATE in k or "国民健康保険" in k], [])
    close("(d) 社会保険に渡した額(直近1年)は入力した額だけ", res["totals"]["social"]["paid"]["latest"], 200000, tol=0)
    it, rt, forest = taxes(700000, 200000)
    close("(d) 住民税: 入力した保険料を社会保険料控除に使う((70万円 − 20万円 − 43万円)× 10% + 4,000円 = 11,000円)", latest(res, "local", "paid", "住民税"), 11000, tol=0.01)
    close("(d) 所得税", latest(res, "national", "paid", "所得税"), it, tol=0.01)
    close("(d) 介護の給付は変わらない", latest(res, "social", "received", CARE_LABEL), 137166, tol=0)
    same("(d) 返す値: 直近1年は入力した保険料を使った", [res["elderly"]["latest"]["premiumsInput"], res["elderly"]["latest"]["care"], res["elderly"]["years"]["premiumsInput"]],
         [True, None, 12])
    # 70歳まで働いた人が保険料を入力した場合: 働いていた65〜69歳の年は式で計算し、70歳からは入力した額を使う
    res = run(retired(1950, 1800000, stop=70, start=65, premiums=200000))
    close("(d) 70歳まで会社員: 65〜69歳の5年は介護保険料(65歳以上)を式で計算する", res["elderly"]["years"]["carePremium"], 5, tol=0)
    close("(d) 70歳まで会社員: 70〜76歳の7年は入力した保険料", res["books"]["social"]["paid"]["入力した保険料"]["total"], 7 * 200000, tol=0)
    close("(d) 70歳まで会社員: 後期高齢者医療の保険料と国民健康保険はない", sum(v["total"] for k, v in res["books"]["social"]["paid"].items() if LATE in k or "国民健康保険" in k), 0, tol=0)
    # 保険料に0を入力した場合は、入力がない場合と同じ(式で計算する)
    close("(d) 保険料に0を入力: 入力がない場合と同じ", run(retired(1950, 1800000, premiums=0))["publicBalance"]["total"],
          run(retired(1950, 1800000))["publicBalance"]["total"], tol=0)

    # --- (e) その年の制度で計算する場合(1925年生まれ。60歳でやめ、60歳から年金240万円) ---
    def idx(name):
        return {int(v["time"][:4]): v["value"] for v in json.loads((raw / f"dashboard_history_{name}.json").read_text())["values"]}
    cpi = idx("cpi_total")
    c_last = max(cpi)
    old = retired(1925, 2400000, stop=60)
    plain, hist = run(old), run(dict(old, options=dict(history=True)))
    age = 2026 - 1925
    year_of = lambda r: r["year"]
    rows = hist["byAge"]
    close("(e) 2000年より前の年に、65歳以上の介護保険料を計上した年の数", sum(1 for r in rows if year_of(r) < 2000 and r["social"]["paid"].get(CP_LABEL, 0)), 0, tol=0)
    close("(e) 2000年より前の年に、介護の給付を計上した年の数", sum(1 for r in rows if year_of(r) < 2000 and r["social"]["received"].get(CARE_LABEL, 0)), 0, tol=0)
    close("(e) 2000年からの年(75〜101歳)に、65歳以上の介護保険料を計上した年の数", sum(1 for r in rows if year_of(r) >= 2000 and r["social"]["paid"].get(CP_LABEL, 0) > 0), 27, tol=0)
    close("(e) 2000年からの年の介護の給付(累計。受け取りは現在の額のまま)", hist["books"]["social"]["received"][CARE_LABEL]["total"],
          sum(care_benefit(a) for a in range(75, age + 1)), tol=0)
    late_years = [year_of(r) for r in rows if any(LATE in k and v > 0 for k, v in r["social"]["paid"].items())]
    nhi_years = [year_of(r) for r in rows if any("国民健康保険" in k and v > 0 for k, v in r["social"]["paid"].items())]
    same("(e) 後期高齢者医療の保険料を計上した年(2008年から)", late_years, list(range(2008, 2027)))
    same("(e) 国民健康保険を計上した年(60歳の1985年から、2007年まで。75歳以上の2000〜2007年を含む)", nhi_years, list(range(1985, 2008)))
    for y in (1995, 2005, 2010, 2020):   # 名目の年金額に2026年の規則を当て、消費者物価指数で現在の物価に直す
        a, real = y - 1925, cpi[c_last] / cpi[y]
        nominal = 2400000 / real
        misc = pension_misc(nominal, a)
        r = rows[a]["social"]["paid"]
        got_nhi = sum(v for k, v in r.items() if "国民健康保険" in k)
        got_late = sum(v for k, v in r.items() if LATE in k)
        want_nhi = sum(nhi(misc, a).values()) * real if y < 2008 else 0
        want_late = sum(late_premium(misc, misc)[:2]) * real if y >= 2008 else 0
        # 住民税が課税かどうかの判定には、その年の住民税の基礎控除を使う(1995〜2020年は33万円。調べた表 history_research.json)
        want_care = care_premium(misc, nominal, misc, basic=330000 if y <= 2020 else 430000)[0] * real if y >= 2000 else 0
        close(f"(e) {y}年({a}歳): 国民健康保険", got_nhi, want_nhi, tol=0.01)
        close(f"(e) {y}年({a}歳): 後期高齢者医療の保険料", got_late, want_late, tol=0.01)
        close(f"(e) {y}年({a}歳): 介護保険料(65歳以上)", r.get(CP_LABEL, 0), want_care, tol=0.01)
        close(f"(e) {y}年({a}歳): 介護の給付", rows[a]["social"]["received"].get(CARE_LABEL, 0), care_benefit(a) if y >= 2000 else 0, tol=0)
    # その年の住民税の基礎控除で、課税かどうかを判定する。2010年の名目の年金が148万円(雑所得38万円)になる人は、
    # 2010年の基礎控除33万円を超えるので第6段階(割合1.2)。現在の基礎控除43万円で判定すると第3段階(割合0.685)になる額である
    real = cpi[c_last] / cpi[2010]
    edge = run(dict(retired(1940, 1480000 * real, stop=60), options=dict(history=True)))
    close("(e) 2010年(70歳)、名目の年金148万円: 介護保険料は第6段階(その年の基礎控除33万円で判定)",
          edge["byAge"][70]["social"]["paid"][CP_LABEL], 6225 * 12 * 1.2 * real, tol=0.01)
    close("(e) 同じ人の2026年(86歳): 現在の基礎控除43万円で判定する",
          latest(edge, "social", "paid", CP_LABEL), care_premium(pension_misc(1480000 * real, 86), 1480000 * real, pension_misc(1480000 * real, 86))[0], tol=0.01)
    close("(e) 2026年の年ごとの明細は、選ばない場合と同じ(違う所属先の数)",
          sum(1 for k in ("work", "national", "local", "social") if hist["byAge"][age][k] != plain["byAge"][age][k]), 0, tol=0)
    # 選ばない場合は、2026年の制度を全期間に当てる: 介護保険料は65〜101歳の37年、後期高齢者医療の保険料は75〜101歳の27年、介護の給付は40歳から
    e80 = expected(80, 2400000)
    close("(e) 選ばない場合: 介護保険料(65歳以上)(累計、37年分)", plain["books"]["social"]["paid"][CP_LABEL]["total"], 37 * e80["care"], tol=0.1)
    close("(e) 選ばない場合: 後期高齢者医療の保険料(累計、27年分)", sum(v["total"] for k, v in plain["books"]["social"]["paid"].items() if LATE in k),
          27 * (e80["late_medical"] + e80["late_child"]), tol=0.1)
    close("(e) 選ばない場合: 介護の給付(累計、40〜101歳)", plain["books"]["social"]["received"][CARE_LABEL]["total"], sum(care_benefit(a) for a in range(age + 1)), tol=0)
    same("(e) 選ばない場合: 制度の前の年の国民健康保険として計上した年はない", plain["elderly"]["years"]["nhiBeforeLateElderly"], 0)
    same("(e) 選んだ場合: 制度の前の年(2000〜2007年)の75歳以上を国民健康保険として計上した年の数", hist["elderly"]["years"]["nhiBeforeLateElderly"], 8)
    for k, name in (("national", "国"), ("local", "自治体"), ("social", "社会保険")):
        close(f"(e) 年ごとの収支の合計({name})", sum(r["balance"][k] for r in hist["byAge"]), hist["totals"][k]["balance"]["total"])

    # --- (f) 道路の範囲(国道と都道府県道も含める)が、子どもの分に反映される ---
    rs = json.loads((raw / "road_stats.json").read_text())
    o = rs["other_roads"]
    rawm = json.loads((raw / "dashboard_municipal.json").read_text())
    popsum = sum(r["population"] for r in rawm["regions"].values())
    unit_n = o["national"]["spending_thousand_yen"] * 1000 / o["national"]["length_m"]
    unit_p = o["prefectural"]["spending_thousand_yen"] * 1000 / o["prefectural"]["length_m"]
    road = dict(metersPerPerson=673.0, prefectural=80.7, national=203.4)
    parent = dict(worker(1980), pref="36000", muni="36208", road=road, children=[2010])
    narrow = run(dict(parent, options=dict(childrenShare=1)))
    wide = run(dict(parent, options=dict(childrenShare=1, roadScope="all")))
    years = 2026 - 2010 + 1   # 子どもが0〜16歳の17年
    want_n = years * (203.4 * unit_n - o["national"]["spending_thousand_yen"] * 1000 / popsum)
    want_p = years * (80.7 * unit_p - o["prefectural"]["spending_thousand_yen"] * 1000 / popsum)
    ci = lambda r, k: r["children"]["items"][k]["total"]
    close("(f) 国から子どもへの支出の差(国道の本人の費用 − 平均、17年分)", ci(wide, "国から子どもへの支出") - ci(narrow, "国から子どもへの支出"), want_n, tol=abs(want_n) * 1e-4)
    close("(f) 自治体から子どもへの支出の差(都道府県道の本人の費用 − 平均、17年分)",
          ci(wide, "自治体から子どもへの支出(学校を含む)") - ci(narrow, "自治体から子どもへの支出(学校を含む)"), want_p, tol=abs(want_p) * 1e-4)
    alone = run(dict(birthYear=2010, education="高校", school=school, university="private", work="none", pref="36000", muni="36208", road=road,
                     filed=True, options=dict(roadScope="all")))
    close("(f) 国から子どもへの支出は、子どもを1人で計算した国の受け取りと同じ(範囲を広げた場合)", ci(wide, "国から子どもへの支出"),
          alone["totals"]["national"]["received"]["total"], tol=0.01)
    close("(f) 本人の受け取りにある子どもの分(国、累計)も同じ額", wide["books"]["national"]["received"]["子どもの分: 国から子どもへの支出"]["total"],
          ci(wide, "国から子どもへの支出"), tol=0.01)
    close("(f) 範囲を広げない場合は、子どもの分がこれまでと同じ(子どもを1人で計算した額)", ci(narrow, "国から子どもへの支出"),
          run(dict(birthYear=2010, education="高校", school=school, university="private", work="none", pref="36000", muni="36208", road=road,
                   filed=True))["totals"]["national"]["received"]["total"], tol=0.01)

    # --- (g) 比較の相手: 65歳以上では、65歳まで平均的な会社員として働き、65歳から平均的な厚生年金を受けている人 ---
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "calc"]) require(process.argv[1] + "/site/" + f + ".js");
      const NC = globalThis.NC, out = {};
      for (const y of [1950, 1961, 1962, 1990]) {
        const input = { birthYear: y, education: "高校", school: { elementary: "public", junior_high: "public", high: "public" }, university: "private",
          work: "none", stopAge: 50, lastIncome: 3000000, premiums: 300000, pension: { annual: 900000, startAge: 60 }, pref: "13000", muni: "13112",
          filed: false, medicalRatio: 2, options: { commonAlloc: "mixed" } };
        const peer = NC.peerInput(input), res = NC.compute(peer);
        out[y] = { peer, base64: res.byAge.length > 64 ? res.byAge[64].base : null, base65: res.byAge.length > 65 ? res.byAge[65].base : null,
          base30: res.byAge[30].base, pension: (res.books.social.received["年金"] || { latest: 0, total: 0 }), paid: res.books.social.paid,
          years: res.elderly.years, option: res.options.commonAlloc };
      }
      console.log(JSON.stringify(out));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT)], capture_output=True, text=True, check=True).stdout)
    wh = WAGE["annual_income_yen"]["高校"]
    annual = 154747 * 12
    for y in ("1950", "1961"):
        age = 2026 - int(y)
        pr = out[y]["peer"]
        same(f"(g) {age}歳の相手: 働いていない、65歳でやめた、65歳から年金(平均の厚生年金の月額 × 12)、申告している、保険料の入力なし",
             [pr["work"], pr["stopAge"], pr["pension"], pr["filed"], pr.get("premiums"), pr.get("medicalRatio"), pr["pref"]],
             ["none", 65, dict(annual=annual, startAge=65), True, None, None, None])
        close(f"(g) {age}歳の相手: やめる直前の年収は、60～64歳の平均年収", pr["lastIncome"], wh["60～64歳"], tol=0)
        close(f"(g) {age}歳の相手: 64歳の年の年収", out[y]["base64"], wh["60～64歳"], tol=0.01)
        close(f"(g) {age}歳の相手: 30歳の年の年収は、30～34歳の平均年収", out[y]["base30"], wh["30～34歳"], tol=0.01)
        close(f"(g) {age}歳の相手: 65歳の年の年収は0", out[y]["base65"], 0, tol=0)
        close(f"(g) {age}歳の相手: 年金(直近1年)", out[y]["pension"]["latest"], annual, tol=0)
        close(f"(g) {age}歳の相手: 年金(累計)", out[y]["pension"]["total"], (age - 64) * annual, tol=0)
        e = expected(age, annual)
        close(f"(g) {age}歳の相手: 介護保険料(65歳以上)(直近1年)", out[y]["paid"][CP_LABEL]["latest"], e["care"], tol=0.01)
        close(f"(g) {age}歳の相手: 国民健康保険と後期高齢者医療の保険料(直近1年)",
              sum(v["latest"] for k, v in out[y]["paid"].items() if "国民健康保険" in k or LATE in k), e["premiums"] - e["care"], tol=0.01)
        same(f"(g) {age}歳の相手: 入力した保険料の項目がない。仮定は本人と同じ", ["入力した保険料" in out[y]["paid"], out[y]["option"]], [False, "mixed"])
    close("(g) 平均の厚生年金の年額(154,747円 × 12)", P["average_pension"]["employees_pension_monthly_yen"] * P["average_pension"]["months_per_year"], annual, tol=0)
    for y in ("1962", "1990"):
        age = 2026 - int(y)
        pr = out[y]["peer"]
        g = next(n for n in wh if (0 if n.startswith("～") else int(n[:2])) <= age <= (19 if n.startswith("～") else 999 if n.endswith("歳～") else int(n[3:5])))
        same(f"(g) {age}歳の相手: これまでと同じ(会社員、全産業・全規模、年金と保険料の入力なし)",
             [pr["work"], pr["industry"], pr["size"], pr.get("pension"), pr.get("stopAge"), pr.get("premiums"), pr["filed"]],
             ["employee", "104", "26", None, None, None, True])
        close(f"(g) {age}歳の相手: 年収は、その年齢の平均年収", pr["income"], wh[g], tol=0)


def check_receipts_history():
    """「その年の制度で計算する」場合に、受け取った額を各年の値にする(docs/method.md の 8.8)。
    年ごとの額は data/receipts_history.json、消費者物価指数は統計ダッシュボードの系列から、別に読んで計算し直す。"""
    print("例13: 受け取った額を各年の値にする(その年の制度で計算する。1985年生まれと1950年生まれ、東京都)")
    RH = json.loads((ROOT / "data/receipts_history.json").read_text())
    cpi = {int(x["time"][:4]): x["value"] for x in json.loads((ROOT / "data/raw/dashboard_history_cpi_total.json").read_text())["values"]}
    c_first, c_last = min(cpi), max(cpi)

    def price(y):  # y 年の名目の額を現在の物価に直す係数
        return cpi[c_last] / cpi[min(c_last, max(c_first, y))]

    def at(series, y):
        """系列(年度 → 名目の額)の y 年の値を、現在の物価に直した額。系列か物価の指数がない前の年は、両方がある最初の年度の額を
        その年度の物価で直す。系列の最後の年度より後の年は、最後の年度の名目の額をその年の物価で直す。"""
        lo = max(min(series), c_first)
        return series[lo] * price(lo) if y < lo else series[min(y, max(series))] * price(y)
    central = {int(y): v["per_capita_yen"] for y, v in RH["central"]["years"].items()}
    local = {int(y): v["per_capita_yen"] for y, v in RH["local"]["years"].items()}
    school = {st: {int(y): v[st]["per_pupil_yen"] for y, v in RH["school"]["years"].items()} for st in ("elementary", "junior_high", "high")}
    med_ratio = {int(y): v["benefit_ratio_age_adjusted"] for y, v in RH["medical"]["years"].items()}
    idx_years = {int(y): v for y, v in RH["pref_index"]["years"].items()}

    def pref_index(code, y):  # その年度の都道府県の指数。範囲の外の年は、端の年度の指数
        return idx_years[min(max(idx_years), max(min(idx_years), y))][RH["pref_index"]["codes"].index(code)]

    def benefit(a):  # 年齢階級別の、保険から給付された額(2023年度)
        for name, v in MED["by_age"].items():
            lo = int(name.split("～")[0].replace("歳以上", ""))
            hi = 999 if name.endswith("以上") else int(name.split("～")[1].replace("歳", ""))
            if lo <= a <= hi:
                return v["benefit_per_capita_yen"]
    stage_of = lambda a: "elementary" if 6 <= a <= 11 else "junior_high" if 12 <= a <= 14 else "high" if 15 <= a <= 17 else None
    stage_label = dict(elementary="公立小学校", junior_high="公立中学校", high="公立高校")
    COMMON = "個人に切り分けられない支出"
    school_in = dict(elementary="public", junior_high="public", high="public")

    close("範囲: 国と自治体の額は1955〜2025年度、都道府県の指数と学校の経費は1975〜2022年度、医療の比は1970〜2025年度、消費者物価指数は1970〜2025年",
          sum(1 for got, want in ((min(central), 1955), (max(central), 2025), (min(local), 1955), (max(local), 2025), (min(idx_years), 1975),
                                  (max(idx_years), 2022), (min(school["high"]), 1975), (max(school["high"]), 2022), (min(med_ratio), 1970),
                                  (max(med_ratio), 2025), (c_first, 1970), (c_last, 2025)) if got != want), 0, tol=0)
    close("最新年度(2025年度)の国の額は、現在の額と同じ", central[2025], PUB["central"]["common_cost_per_capita_yen"], tol=0)
    close("最新年度(2025年度)の自治体の額(全国平均)は、現在の額と同じ", local[2025], PUB["local"]["common_cost_per_capita_national_yen"], tol=0)
    close("最後の年度(2022年度)の小学校の経費は、現在の額と同じ", school["elementary"][2022], PUB["school"]["elementary"]["per_pupil_yen"], tol=0)
    close("医療の比は、2023年度が1", med_ratio[2023], 1, tol=0)

    def expected_rows(birth, pref, age_now):
        """各年齢の、国と自治体の個人に切り分けられない支出、公立学校の経費、医療の給付(平均)。現在の年は現在の額。"""
        out = []
        for a in range(age_now + 1):
            y = birth + a
            st = stage_of(a)
            if a == age_now:
                out.append(dict(national=PUB["central"]["common_cost_per_capita_yen"], local=PUB["local"]["by_pref"][pref]["common_cost_per_capita_yen"],
                                school=PUB["school"][st]["per_pupil_yen"] if st else 0, medical=benefit(a)))
            else:
                out.append(dict(national=at(central, y), local=at(local, y) * pref_index(pref, y),
                                school=at(school[st], y) if st else 0, medical=benefit(a) * at(med_ratio, y)))
        return out

    def compare(tag, res, want, ratio=1):
        rows = res["byAge"]
        bad = dict(national=0, local=0, school=0, medical=0)
        for r, w in zip(rows, want):
            st = stage_of(r["age"])
            got = dict(national=r["national"]["received"].get(COMMON, 0), local=r["local"]["received"].get(COMMON, 0),
                       school=r["local"]["received"].get(stage_label[st], 0) if st else 0, medical=r["social"]["received"]["医療の給付"])
            for k in bad:
                bad[k] += 1 if abs(got[k] - w[k] * (ratio if k == "medical" else 1)) > 0.01 else 0
        for k, name in (("national", "国の個人に切り分けられない支出"), ("local", "自治体の個人に切り分けられない支出"),
                        ("school", "公立の学校の経費"), ("medical", "医療の給付")):
            close(f"{tag}: 各年の{name}が、別に計算した額と一致する(違う年の数)", bad[k], 0, tol=0)

    # (a) 1985年生まれ、大学卒、会社員、年収600万円、東京都
    base = dict(birthYear=1985, education="大学", school=school_in, university="private", work="employee", income=6000000,
                industry="104", size="26", pref="13000", filed=True)
    plain, res = run(base), run(dict(base, options=dict(history=True)))
    want = expected_rows(1985, "13000", 41)
    compare("(a) 1985年生まれ", res, want)
    row = lambda r, a: r["byAge"][a]
    close("(a) 1998年(13歳): 国の額 = 1998年度の額 × 物価の比", row(res, 13)["national"]["received"][COMMON], central[1998] * cpi[2025] / cpi[1998], tol=0.01)
    close("(a) 1998年(13歳): 自治体の額 = 1998年度の全国平均 × 1998年度の東京都の指数 × 物価の比", row(res, 13)["local"]["received"][COMMON],
          local[1998] * idx_years[1998][RH["pref_index"]["codes"].index("13000")] * cpi[2025] / cpi[1998], tol=0.01)
    close("(a) 1995年(10歳): 公立小学校 = 1995年度の経費 × 物価の比", row(res, 10)["local"]["received"]["公立小学校"], school["elementary"][1995] * cpi[2025] / cpi[1995], tol=0.01)
    close("(a) 2010年(25歳): 医療の給付 = 25〜29歳の額 × 2010年度の比 × 物価の比", row(res, 25)["social"]["received"]["医療の給付"],
          benefit(25) * med_ratio[2010] * cpi[2025] / cpi[2010], tol=0.01)
    close("(a) 2024年(39歳): 自治体の額は、2022年度の指数を使う", row(res, 39)["local"]["received"][COMMON],
          local[2024] * idx_years[2022][RH["pref_index"]["codes"].index("13000")] * cpi[2025] / cpi[2024], tol=0.01)
    close("(a) 2026年(41歳)の受け取りは、選ばない場合と同じ(違う所属先の数)",
          sum(1 for k in ("national", "local", "social") if row(res, 41)[k]["received"] != row(plain, 41)[k]["received"]), 0, tol=0)
    close("(a) 直近1年の公的部門の収支は、選ばない場合と同じ", res["publicBalance"]["latest"], plain["publicBalance"]["latest"], tol=0)
    uni = PUB["university"]["private"]["per_student_yen"]
    close("(a) 国の受け取り(累計)= 各年の額の合計 + 私立大学への補助4年分(現在の額)", res["totals"]["national"]["received"]["total"],
          sum(w["national"] for w in want) + 4 * uni)
    close("(a) 自治体の受け取り(累計)= 各年の額と学校の経費の合計", res["totals"]["local"]["received"]["total"], sum(w["local"] + w["school"] for w in want))
    care = sum(r["social"]["received"].get("介護の給付(年齢別の平均)", 0) for r in res["byAge"])
    close("(a) 社会保険の受け取り(累計)= 各年の医療の給付の合計 + 介護の給付(現在の額)", res["totals"]["social"]["received"]["total"], sum(w["medical"] for w in want) + care)
    close("(a) 介護の給付は、選ばない場合と同じ", care, plain["books"]["social"]["received"]["介護の給付(年齢別の平均)"]["total"], tol=0)
    close("(a) 私立大学への補助は、選ばない場合と同じ", res["books"]["national"]["received"]["私立大学への補助"]["total"],
          plain["books"]["national"]["received"]["私立大学への補助"]["total"], tol=0)
    bare = run_without_receipts(dict(base, options=dict(history=True)))
    for k, name in (("national", "国"), ("local", "自治体"), ("social", "社会保険"), ("work", "勤め先")):
        close(f"(a) {name}に渡した額(累計)は、受け取った額を現在の水準のままにした場合と同じ", res["totals"][k]["paid"]["total"], bare["totals"][k]["paid"]["total"], tol=0)
    close("(a) 公的部門の収支(累計)= 渡した額 − 各年の値にした受け取り", res["publicBalance"]["total"],
          sum(res["totals"][k]["paid"]["total"] for k in ("national", "local", "social")) - sum(w["national"] + w["local"] + w["school"] + w["medical"] for w in want) - 4 * uni - care)
    for k, name in (("national", "国"), ("local", "自治体"), ("social", "社会保険")):
        close(f"(a) 年ごとの収支の合計({name})", sum(r["balance"][k] for r in res["byAge"]), res["totals"][k]["balance"]["total"])
    rc = res["history"]["receipts"]
    ok = rc["central"] == [1970, 2025] and rc["pref"] == [1975, 2022] and rc["school"] == [1975, 2022] and rc["medical"] == [1970, 2025] and plain["history"] is None
    print(f"  {'一致' if ok else '不一致'} (a) 返す値: 各年の値にした系列の範囲: {rc}")
    if not ok:
        failures.append("(a) 返す値: 系列の範囲")

    # (b) 選ばない場合は、年ごとの系列を読み込まない場合と同じ結果になる
    keys = ("books", "totals", "byAge", "steps", "publicBalance", "children", "medical", "elderly", "destinations", "commonBreakdown", "funding", "history")
    kids = dict(base, birthYear=1960, children=[1988, 1991], childcareFromAge=1)
    for name, inp in (("1985年生まれ", base), ("子どもがいる人、配り方と受給権を変えた場合", dict(kids, options=dict(commonAlloc="mixed", pensionRights=True, childrenShare=0.5))),
                      ("history に false を指定", dict(base, options=dict(history=False)))):
        x, y = run(inp), run_without_receipts(inp)
        close(f"(b) 選ばない場合({name}): 年ごとの系列を読み込まない場合と同じ(違う項目の数)", sum(1 for k in keys if x[k] != y[k]), 0, tol=0)

    # (c) 範囲の外の年: 1950年生まれ、高校卒、65歳まで会社員、年金を受けている人
    old_in = dict(birthYear=1950, education="高校", school=school_in, university="private", work="none", stopAge=65, lastIncome=5000000,
                  pension=dict(annual=1800000, startAge=65), pref="13000", filed=True)
    old_plain, old = run(old_in), run(dict(old_in, options=dict(history=True)))
    want_old = expected_rows(1950, "13000", 76)
    compare("(c) 1950年生まれ", old, want_old)
    tokyo = RH["pref_index"]["codes"].index("13000")
    close("(c) 1955年(5歳): 国の額は、1970年度の額を1970年の物価で直した額(消費者物価指数が1970年からのため)",
          row(old, 5)["national"]["received"][COMMON], central[1970] * cpi[2025] / cpi[1970], tol=0.01)
    close("(c) 1955年(5歳): 自治体の額は、1970年度の全国平均 × 1975年度の指数 × 1970年の物価の比",
          row(old, 5)["local"]["received"][COMMON], local[1970] * idx_years[1975][tokyo] * cpi[2025] / cpi[1970], tol=0.01)
    close("(c) 1972年(22歳): 自治体の額は、1972年度の全国平均 × 1975年度の指数 × 1972年の物価の比",
          row(old, 22)["local"]["received"][COMMON], local[1972] * idx_years[1975][tokyo] * cpi[2025] / cpi[1972], tol=0.01)
    close("(c) 1960年(10歳): 公立小学校は、1975年度の経費を1975年の物価で直した額", row(old, 10)["local"]["received"]["公立小学校"],
          school["elementary"][1975] * cpi[2025] / cpi[1975], tol=0.01)
    close("(c) 1965年(15歳): 公立高校は、1975年度の経費を1975年の物価で直した額", row(old, 15)["local"]["received"]["公立高校"],
          school["high"][1975] * cpi[2025] / cpi[1975], tol=0.01)
    close("(c) 1955年(5歳): 医療の給付は、1970年度の比と1970年の物価の比を使う", row(old, 5)["social"]["received"]["医療の給付"],
          benefit(5) * med_ratio[1970] * cpi[2025] / cpi[1970], tol=0.01)
    close("(c) 2025年(75歳): 医療の給付 = 75〜79歳の額 × 2025年度の比", row(old, 75)["social"]["received"]["医療の給付"], benefit(75) * med_ratio[2025], tol=0.01)
    close("(c) 年金(入力値)は変わらない", old["books"]["social"]["received"]["年金"]["total"], old_plain["books"]["social"]["received"]["年金"]["total"], tol=0)
    close("(c) 直近1年の公的部門の収支は、選ばない場合と同じ", old["publicBalance"]["latest"], old_plain["publicBalance"]["latest"], tol=0)
    young = run(dict(base, birthYear=2000, education="高校", options=dict(history=True)))
    close("(c) 2000年生まれ: 2017年(17歳)の公立高校 = 2017年度の経費 × 物価の比", row(young, 17)["local"]["received"]["公立高校"],
          school["high"][2017] * cpi[2025] / cpi[2017], tol=0.01)
    late = run(dict(base, birthYear=2008, education="高校", work="none", options=dict(history=True)))
    close("(c) 2008年生まれ: 2024年(16歳)の公立高校は、2022年度の経費(名目)を2024年の物価で直した額", row(late, 16)["local"]["received"]["公立高校"],
          school["high"][2022] * cpi[2025] / cpi[2024], tol=0.01)
    close("(c) 2008年生まれ: 2026年(18歳)は現在の額(国の個人に切り分けられない支出)", row(late, 18)["national"]["received"][COMMON],
          PUB["central"]["common_cost_per_capita_yen"], tol=0)

    # (d) 医療費の割合、配り方
    half = run(dict(base, medicalRatio=0.5, options=dict(history=True)))
    compare("(d) 医療費の割合50%", half, want, ratio=0.5)
    close("(d) 医療費の割合50%: 返す値の平均の場合の額(累計)", half["medical"]["average"]["total"], sum(w["medical"] for w in want), tol=0.01)
    W = json.loads((ROOT / "data/allocation.json").read_text())["work_income"]["per_capita_yen"]
    inc = run(dict(base, options=dict(history=True, commonAlloc="income")))
    close("(d) すべて仕事の所得に比例させる: 2010年(25歳)の国の額 = 2010年度の額(現在の物価)× 今の水準の年収 ÷ 人口1人当たりの仕事の所得",
          row(inc, 25)["national"]["received"][COMMON], at(central, 2010) * row(inc, 25)["base"] / W, tol=0.01)
    close("(d) すべて仕事の所得に比例させる: 1995年(10歳)の国の額は0", row(inc, 10)["national"]["received"].get(COMMON, 0), 0, tol=0)
    share_all = json.loads((ROOT / "data/allocation.json").read_text())["functions"]["items"]
    all_share = sum(f["shared_share"] for f in share_all if f["target"] == "全員")
    mixed = run(dict(base, options=dict(history=True, commonAlloc="mixed")))
    close("(d) 全員のための支出だけ所得に比例させる: 2010年(25歳)の自治体の額", row(mixed, 25)["local"]["received"][COMMON],
          at(local, 2010) * pref_index("13000", 2010) * (all_share * row(mixed, 25)["base"] / W + 1 - all_share), tol=0.01)
    close("(d) 個人に切り分けられない支出の内訳の合計 = 国と自治体の各年の額の合計", sum(x["total"] for x in res["commonBreakdown"]),
          sum(w["national"] + w["local"] for w in want), tol=sum(w["national"] + w["local"] for w in want) * 3e-6)  # 構成比は小数6桁に丸めた値
    close("(d) 渡した額の行き先の合計 = 公的部門に渡した額(累計)", sum(x["total"] for x in res["destinations"]), res["publicPaid"]["total"],
          tol=res["publicPaid"]["total"] * 3e-6)

    # (e) 市区町村を選んだ場合: 現在の市区町村の指数 ÷ 現在の都道府県の指数、現在の市区町村の学校の経費 ÷ 現在の全国平均 を、その年度の値にかける
    muni = json.loads((ROOT / "data/municipal.json").read_text())["regions"]["13112"]
    sm = json.loads((ROOT / "data/school_municipal.json").read_text())["regions"]["13112"]
    ward = run(dict(base, birthYear=1990, muni="13112", options=dict(history=True)))
    ratio = muni["index"] / PUB["local"]["by_pref"]["13000"]["index"]
    close("(e) 世田谷区: 2005年(15歳)の自治体の額 = 2005年度の全国平均 × 2005年度の東京都の指数 × (世田谷区の指数 ÷ 東京都の指数)",
          row(ward, 15)["local"]["received"][COMMON], at(local, 2005) * pref_index("13000", 2005) * ratio, tol=0.01)
    close("(e) 世田谷区: 2000年(10歳)の公立小学校 = 2000年度の全国平均 × (世田谷区の経費 ÷ 現在の全国平均)", row(ward, 10)["local"]["received"]["公立小学校"],
          at(school["elementary"], 2000) * sm["elementary"]["per_pupil_yen"] / PUB["school"]["elementary"]["per_pupil_yen"], tol=0.01)
    close("(e) 世田谷区: 2003年(13歳)の公立中学校 = 2003年度の全国平均 × (世田谷区の経費 ÷ 現在の全国平均)", row(ward, 13)["local"]["received"]["公立中学校"],
          at(school["junior_high"], 2003) * sm["junior_high"]["per_pupil_yen"] / PUB["school"]["junior_high"]["per_pupil_yen"], tol=0.01)
    close("(e) 世田谷区: 2006年(16歳)の公立高校は、全国平均の額", row(ward, 16)["local"]["received"]["公立高校"], at(school["high"], 2006), tol=0.01)
    none_place = run(dict(base, pref=None, options=dict(history=True)))
    close("(e) 場所を選ばない場合: 2005年(20歳)の自治体の額は、2005年度の全国平均", row(none_place, 20)["local"]["received"][COMMON], at(local, 2005), tol=0.01)

    # (f) 住所から割り出した道路: 本人の分と、差し引く平均の分の両方に、その年度の1人当たりの額(現在の物価)÷ 現在の額 の比をかける
    road_in = dict(base, birthYear=1990, road=dict(metersPerPerson=20.0, prefectural=3.0, national=1.0))
    road = run(dict(road_in, options=dict(history=True, roadScope="all")))
    scale_l = at(local, 2005) / PUB["local"]["common_cost_per_capita_national_yen"]
    scale_c = at(central, 2005) / PUB["central"]["common_cost_per_capita_yen"]
    for ledger, label, scale in (("local", "住所から割り出した道路の費用", scale_l), ("local", "平均の道路の費用(差し引き)", scale_l),
                                 ("local", "住所から割り出した都道府県道の費用", scale_l), ("local", "平均の都道府県道の費用(差し引き)", scale_l),
                                 ("national", "住所から割り出した国道の費用", scale_c), ("national", "平均の国道の費用(差し引き)", scale_c)):
        close(f"(f) 2005年(15歳)の「{label}」= 現在の年の額 × その年度の比", row(road, 15)[ledger]["received"][label],
              row(road, 36)[ledger]["received"][label] * scale, tol=0.01)
    road_plain = run(dict(road_in, options=dict(roadScope="all")))
    close("(f) 現在の年(2026年)の道路の費用は、選ばない場合と同じ(違う所属先の数)",
          sum(1 for k in ("national", "local") if row(road, 36)[k]["received"] != row(road_plain, 36)[k]["received"]), 0, tol=0)

    # (g) 子どもの分と、比較の相手にも、同じ計算が効く
    parent = dict(base, birthYear=1960, children=[1990])
    fam = run(dict(parent, options=dict(history=True)))
    items = fam["children"]["items"]
    child_rows = [(a, 1990 + a) for a in range(19)]
    close("(g) 国から子どもへの支出 = 1990〜2008年度の国の額(現在の物価)の合計", items["国から子どもへの支出"]["total"], sum(at(central, y) for _, y in child_rows), tol=0.01)
    close("(g) 自治体から子どもへの支出 = 各年度の自治体の額と公立学校の経費(現在の物価)の合計", items["自治体から子どもへの支出(学校を含む)"]["total"],
          sum(at(local, y) * pref_index("13000", y) + (at(school[stage_of(a)], y) if stage_of(a) else 0) for a, y in child_rows), tol=0.01)
    close("(g) 子どもの医療の給付 = 年齢別の額 × 各年度の比(現在の物価)の合計", items["子どもの医療の給付"]["total"],
          sum(benefit(a) * at(med_ratio, y) for a, y in child_rows), tol=0.01)
    fam_plain = run(parent)
    close("(g) 選ばない場合の国から子どもへの支出は、現在の額の19年分", fam_plain["children"]["items"]["国から子どもへの支出"]["total"],
          19 * PUB["central"]["common_cost_per_capita_yen"], tol=0)
    full = run(dict(parent, options=dict(history=True, childrenShare=1)))
    close("(g) 子どもの分を全部入れた場合: 国の受け取りの差 = 国から子どもへの支出", full["totals"]["national"]["received"]["total"] - fam["totals"]["national"]["received"]["total"],
          items["国から子どもへの支出"]["total"], tol=0.01)
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "calc"]) require(process.argv[1] + "/site/" + f + ".js");
      const NC = globalThis.NC, input = JSON.parse(process.argv[2]);
      const peer = NC.compute(NC.peerInput(input));
      console.log(JSON.stringify({ history: !!(peer.history && peer.history.receipts), rows: peer.byAge.map((r) => [r.year, r.national.received["個人に切り分けられない支出"], r.local.received["個人に切り分けられない支出"]]) }));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(dict(base, options=dict(history=True)))], capture_output=True, text=True, check=True).stdout)
    close("(g) 比較の相手: 各年の国と自治体(全国平均)の額が、別に計算した額と一致する(違う年の数)",
          sum(1 for y, n, l in out["rows"][:-1] if abs(n - at(central, y)) > 0.01 or abs(l - at(local, y)) > 0.01) + (0 if out["history"] else 1), 0, tol=0)

    # (h) 画面: 計算の前提の文と、年ごとの明細の列
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "calc", "app"]) require(process.argv[1] + "/site/" + f + ".js");
      const A = globalThis.NCApp, NC = globalThis.NC;
      const show = (input) => { const res = NC.compute(input); return A.render(res, A.peerOf(input, res), input, []); };
      const base = JSON.parse(process.argv[2]);
      const html = show(Object.assign({}, base, { options: { history: true } })), plain = show(Object.assign({}, base, { options: {} }));
      const yearly = html.slice(html.indexOf('data-k="yearly/national"'));
      console.log(JSON.stringify({ bad: /NaN|undefined|Infinity/.test(html),
        note: html.includes("各年度の額を、消費者物価指数で現在の物価に直した額にした"), old: html.includes("現在の給付の水準のままである"),
        plain: [plain.includes("各年度の額を、消費者物価指数で現在の物価に直した額にした"), plain.includes("過去の各年も、現在の税率、保険料率、給付の水準で計算した。")],
        column: yearly.slice(0, 2000).includes("受:個人に切り分けられない支出"), cell: yearly.includes("<td>56.5</td>") }));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(base)], capture_output=True, text=True, check=True).stdout)
    want_h = dict(bad=False, note=True, old=False, plain=[False, True], column=True, cell=True)
    ok = out == want_h and round(row(res, 13)["national"]["received"][COMMON] / 10000, 1) == 56.5
    print(f"  {'一致' if ok else '不一致'} (h) 画面: 計算の前提に各年の値にしたことの文があり、年ごとの明細で1998年の国の個人に切り分けられない支出(56.5万円)が読める: {out}")
    if not ok:
        failures.append("(h) 画面: 受け取った額を各年の値にする")


def check_funding():
    """受け取った額の財源(docs/method.md の 11.5)。区分の額は、部門別勘定(GFS)の表から、data/allocation.json を通さずに計算し直す。"""
    print("例14: 受け取った額の財源(1985年生まれ、大学卒、会社員、年収600万円、全産業・全規模、東京都)")
    gfs = json.loads((ROOT / "data/raw/sna_gfs.json").read_text())
    alloc = json.loads((ROOT / "data/allocation.json").read_text())["funding"]
    years = gfs["years"]
    rows = {i["code"]: i["values"] for i in gfs["items"] if i["code"]}
    keys = ["individual", "corporate", "other_tax", "other_revenue", "borrowing"]

    def parts(year):
        """その年度の一般政府の、支出の合計と、財源の5つの区分の額(10億円)。値がない行は0。"""
        yi = years.index(year)
        v = lambda code: (rows[code]["一般政府"][yi] or 0) if rows[code] else 0
        total = v("2") + v("31")                                      # 支出 + 非金融資産の純取得
        return total, [v("1111") + v("12") + v("114"),               # 個人の所得にかかる税、社会負担、財貨・サービスに課される税
                       v("1112"),                                     # 法人の所得にかかる税
                       v("112") + v("113") + v("1113") + v("115") + v("116"),  # 労働力、資産、その他の所得、国際貿易に課される税と、その他の税
                       v("13") + v("14"),                             # 交付金(外国政府と国際機関から)、その他の収入
                       total - v("1")]                                # 支出の合計 − 収入
    first, last = years[0], years[-1]
    total, want = parts(last)
    close("財源の区分の合計 = 支出の合計(10億円)", sum(want), total, tol=0.05)
    yi = len(years) - 1
    close("税の5つの区分の合計 = 税(コード11)(10億円)", want[0] - rows["12"]["一般政府"][yi] + want[1] + want[2], rows["11"]["一般政府"][yi], tol=0.05)
    close("借入 = 表の「純貸出(+)/純借入(-)」の符号を変えた額(10億円)",
          want[4], -next(i for i in gfs["items"] if i["label"].startswith("純貸出"))["values"]["一般政府"][-1], tol=0.05)
    close("支出の合計は、3.5 の一般政府の合計と同じ(円)", alloc["total_yen"], PUB["direct_spending"]["general_government_yen"], tol=0)
    close("data/allocation.json: 年度は部門別勘定の最新年度", alloc["fiscal_year"], last, tol=0)
    close("data/allocation.json: 支出の合計(円)", alloc["total_yen"], total * 1e9, tol=1)
    close("data/allocation.json: 区分の額の合計 = 支出の合計(円)", sum(f["yen"] for f in alloc["items"]), alloc["total_yen"], tol=0)
    for key, amount, f in zip(keys, want, alloc["items"]):
        close(f"data/allocation.json: {f['label']}の額(円)", f["yen"] if f["key"] == key else -1, amount * 1e9, tol=1)
        close(f"data/allocation.json: {f['label']}の割合(100万分の1の単位)", f["share"] * 1e6, amount / total * 1e6, tol=0.5)
    # 年度ごとの割合 = 区分の額 ÷ 5つの区分の額の合計
    shares = {y: [x / sum(parts(y)[1]) for x in parts(y)[1]] for y in years}
    by = alloc["by_year"]
    close("data/allocation.json: 年度ごとの表の最初と最後の年度", by["first_fiscal_year"] * 10000 + by["last_fiscal_year"], first * 10000 + last, tol=0)
    close("data/allocation.json: 年度ごとの表の年度の数", len(by["years"]), len(years), tol=0)
    close("どの年度でも、区分の合計と支出の合計の差は0.2以下(10億円。表の値の丸めによる。差が大きい年度の数)",
          sum(1 for y in years if abs(sum(parts(y)[1]) - parts(y)[0]) > 0.2001), 0, tol=0)
    close("data/allocation.json: 年度ごとの区分の額が、表の値と一致する(違う値の数)",
          sum(1 for row in by["years"] for k, x in zip(keys, parts(row["fiscal_year"])[1]) if abs(row["oku_yen"][k] - x * 10) > 1e-6), 0, tol=0)
    close("data/allocation.json: 年度ごとの割合が、別に計算した値と一致する(違う値の数)",
          sum(1 for row in by["years"] for k, x in zip(keys, shares[row["fiscal_year"]]) if abs(row["shares"][k] - x) > 5e-7), 0, tol=0)
    close("年度ごとの割合の合計は1(合計が1でない年度の数)", sum(1 for y in years if abs(sum(shares[y]) - 1) > 1e-12), 0, tol=0)
    close("借入の割合が最も大きい年度", max(years, key=lambda y: shares[y][4]), 1998, tol=0)
    close("借入の割合が最も小さい年度", min(years, key=lambda y: shares[y][4]), last, tol=0)
    population = PUB["population"]["national"]
    latest_share = dict(zip(keys, shares[last]))

    base = dict(birthYear=1985, education="大学", school=dict(elementary="public", junior_high="public", high="public"),
                university="private", work="employee", income=6000000, industry="104", size="26", pref="13000", filed=True)

    def check(tag, res, rights_expected=False, before_expected=None):
        """各年に受け取った額を、その年の年度の割合で分けて足した額を、年ごとの明細から別に計算して突き合わせる。"""
        f = res["funding"]
        t = res["totals"]
        age = res["age"]
        recv = {k: sum(t[x]["received"][k] for x in ("national", "local", "social")) for k in ("total", "latest")}
        paid = {k: sum(t[x]["paid"][k] for x in ("national", "local", "social")) for k in ("total", "latest")}
        want_items = {k: dict(total=0, latest=0) for k in keys}
        split, rights = dict(total=0, latest=0), dict(total=0, latest=0)
        before = 0
        for r in res["byAge"]:
            got = sum(v for x in ("national", "local", "social") for name, v in r[x]["received"].items() if not name.startswith("年金の受給権"))
            right = sum(v for name, v in r["social"]["received"].items() if name.startswith("年金の受給権"))
            sh = shares[min(last, max(first, r["year"]))]  # 表より前の年は最初の年度、後の年は最後の年度の割合
            before += 1 if r["year"] < first else 0
            for scope in ("total", "latest") if r["age"] == age else ("total",):
                split[scope] += got
                rights[scope] += right
                for k, x in zip(keys, sh):
                    want_items[k][scope] += got * x
        if rights_expected:
            close(f"{tag}: 年金の受給権がある(1 = ある)", 1 if rights["total"] > 0 else 0, 1, tol=0)
        close(f"{tag}: 割合の表より前の年の数", f["yearsBefore"], before if before_expected is None else before_expected, tol=0)
        for k, kn in (("total", "累計"), ("latest", "直近1年")):
            close(f"{tag}: 公的部門から受け取った額({kn})", f["received"][k], recv[k], tol=0.01)
            close(f"{tag}: 年ごとの明細の受け取りの合計 = 公的部門から受け取った額({kn})", split[k] + rights[k], recv[k], tol=0.01)
            close(f"{tag}: 財源で分けない額(年金の受給権)({kn})", f["notSplit"][k], rights[k], tol=0.01)
            close(f"{tag}: 財源で分けた額({kn})", f["split"][k], split[k], tol=0.01)
            for x in f["items"]:
                close(f"{tag}: {x['label']}で賄われた分({kn})", x[k], want_items[x["key"]][k], tol=0.01)
            close(f"{tag}: 区分の合計 = 財源で分けた額({kn})", sum(x[k] for x in f["items"]), split[k], tol=0.01)
            close(f"{tag}: 借入で賄われた分({kn})", f["borrowed"][k], want_items["borrowing"][k], tol=0.01)
            close(f"{tag}: 会社が払う税、資産にかかる税とその他の税、税と保険料以外の収入で賄われた分({kn})", f["otherPayers"][k],
                  sum(want_items[x][k] for x in ("corporate", "other_tax", "other_revenue")), tol=0.01)
            counted = want_items["individual"][k] + rights[k]
            close(f"{tag}: 個人が払う分だけを受け取りとした場合の収支({kn})", f["individualOnly"]["balance"][k], paid[k] - counted, tol=0.01)
        for x in f["items"]:
            close(f"{tag}: {x['label']}の、累計に占める割合(100万分の1の単位)", x["totalShare"] * 1e6, want_items[x["key"]]["total"] / split["total"] * 1e6, tol=1e-3)
        return f

    res = run(base)
    f = check("初めの設定", res, before_expected=9)
    close("人口1人当たりの年額(支出の合計 ÷ 総人口)", f["perCapita"], total * 1e9 / population, tol=0.01)
    for x, amount in zip(f["items"], want):
        close(f"人口1人当たりの年額: {x['label']}", x["perCapita"], amount * 1e9 / population, tol=0.01)
        close(f"最新年度の割合: {x['label']}(100万分の1の単位)", x["share"] * 1e6, latest_share[x["key"]] * 1e6, tol=1e-3)
    close("個人が払う分の割合(最新年度。100万分の1の単位)", f["individualShare"] * 1e6, latest_share["individual"] * 1e6, tol=1e-3)
    close("割合の表の最初と最後の年度", f["sharesFirst"] * 10000 + f["sharesLast"], first * 10000 + last, tol=0)
    close("初めの設定: 直近1年は、最新年度の割合で分ける(個人が払う税と保険料)", f["individual"]["latest"], f["received"]["latest"] * latest_share["individual"], tol=0.01)
    close("初めの設定: 直近1年の、個人が払う分だけを受け取りとした場合の収支 = 渡した額 − 受け取った額 × 最新年度の割合",
          f["individualOnly"]["balance"]["latest"], f["paid"]["latest"] - f["received"]["latest"] * latest_share["individual"], tol=0.01)
    # 表より前の年(1985〜1993年)は1994年度、表の年は各年度、2026年は2025年度の借入の割合を使う
    got = {r["year"]: sum(v for x in ("national", "local", "social") for v in r[x]["received"].values()) for r in res["byAge"]}
    borrowed = (sum(got[y] for y in range(1985, 1994)) * shares[1994][4] + sum(got[y] * shares[y][4] for y in range(1994, 2026))
                + got[2026] * shares[2025][4])
    close("初めの設定: 借入で賄われた分(累計)= 1993年以前の年 × 1994年度の割合 + 各年 × その年度の割合 + 2026年 × 2025年度の割合",
          f["borrowed"]["total"], borrowed, tol=0.01)
    close("初めの設定: 最新年度の割合を全期間に使った場合の額とは違う(差が1万円より大きい = 1)",
          1 if abs(f["borrowed"]["total"] - f["received"]["total"] * latest_share["borrowing"]) > 10000 else 0, 1, tol=0)
    check("年金の受給権を入れる", run(dict(base, options=dict(pensionRights=True))), rights_expected=True)
    fh = check("その年の制度で計算する", run(dict(base, options=dict(history=True))))
    close("その年の制度で計算する: 最新年度の割合は同じ(違う区分の数)", sum(1 for a, b in zip(f["items"], fh["items"]) if a["share"] != b["share"]), 0, tol=0)
    check("子どもの分を全部入れる、すべて仕事の所得に比例させる",
          run(dict(base, children=[2015, 2018], options=dict(childrenShare=1, commonAlloc="income"))))
    check("子どもの分を半分入れる、その年の制度で計算する(1960年生まれ、子どもが1988年と1991年生まれ)",
          run(dict(base, birthYear=1960, children=[1988, 1991], options=dict(childrenShare=0.5, history=True))), before_expected=34)
    old = check("年金を受けている人(1950年生まれ)", run(dict(birthYear=1950, education="高校", school=base["school"], university="private", work="none",
                                                    stopAge=65, lastIncome=5000000, pension=dict(annual=1800000, startAge=65), pref="13000", filed=True,
                                                    options=dict(pensionRights=True))), before_expected=44)
    close("年金を受けている人: 受給権は計上しない(分けない額は0)", old["notSplit"]["total"], 0, tol=0)

    # 画面: 要約の行と、「受け取った額の財源」の欄(表が4つ、図3)が出る
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "calc", "app"]) require(process.argv[1] + "/site/" + f + ".js");
      const A = globalThis.NCApp, NC = globalThis.NC;
      const input = JSON.parse(process.argv[2]), res = NC.compute(input), html = A.render(res, A.peerOf(input, res), input, []);
      const card = html.slice(html.indexOf('id="sec-funding"'), html.indexOf('id="sec-dest"'));
      const Y = A.fundingByYear(), svg = A.figureFunding(340);
      console.log(JSON.stringify({ bad: /NaN|undefined|Infinity/.test(html), card: html.includes('id="sec-funding"'), toc: html.includes('href="#sec-funding"'),
        summary: ["受け取った額のうち、借入で賄われた分", "同、会社が払った税、資産にかかる税、税と保険料以外の収入で賄われた分"].map((t) => html.includes(t)),
        tables: card.split("<table").length - 1, borrowed: card.includes(A.man(res.funding.borrowed.total)),
        balance: card.includes(A.man(res.funding.individualOnly.balance.total, true)),
        figure: card.includes('data-chart="funding"'), rects: svg.split("<rect class=\\"f-").length - 1, years: [Y.first, Y.last, Y.rows.length],
        labels: [svg.includes("1998年度 借入26.2%"), svg.includes("2025年度 借入1.0%")], yearTable: card.includes("年度ごとの割合の表"),
        legend: card.split('<li><i class="f-').length - 1, oldNote: card.includes("同じ割合を使った。「その年の制度") }));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(dict(base, options={}))], capture_output=True, text=True, check=True).stdout)
    ok = out == dict(bad=False, card=True, toc=True, summary=[True, True], tables=4, borrowed=True, balance=True, figure=True, rects=160,
                     years=[first, last, len(years)], labels=[True, True], yearTable=True, legend=5, oldNote=False)
    print(f"  {'一致' if ok else '不一致'} 画面: 要約の2行、財源の欄(表が4つ)、図3(棒が32年度分で区分が5つ、凡例、数字)、年度ごとの表、目次のリンクがあり、数でない値がない: {out}")
    if not ok:
        failures.append("画面: 受け取った額の財源")


def check_income_history():
    """過去の年収の入力(docs/method.md の 3.3)。賃金の指数は、統計ダッシュボードの系列から別に読む。"""
    print("例15: 過去の年収の入力(1985年生まれ、大学卒、会社員、年収600万円。25歳300万円、30歳450万円、35歳700万円)")
    raw = ROOT / "data/raw"

    def idx(name):
        return {int(x["time"][:4]): x["value"] for x in json.loads((raw / f"dashboard_history_{name}.json").read_text())["values"]}
    male = {**idx("wage_male_to2019"), **idx("wage_male")}
    female = {**idx("wage_female_to2019"), **idx("wage_female")}
    wage = {y: (male[y] + female[y]) / 2 for y in male}
    w_last = max(wage)

    def factor(year):  # その年の賃金の指数 ÷ 最新年の指数。1983年以前は1984年、最新年より後は最新年の値
        return wage[min(max(year, 1984), w_last)] / wage[w_last]

    def average(edu, a):  # 賃金統計の、その学歴と年齢の平均年収
        for name, val in WAGE["annual_income_yen"][edu].items():
            lo = 0 if name.startswith("～") else int(name[:2])
            hi = 19 if name.startswith("～") else 999 if name.endswith("歳～") else int(name[3:5])
            if lo <= a <= hi:
                return val if val is not None else WAGE["annual_income_yen"]["学歴計"][name]

    def profile(edu, birth, start, points, anchor_age, anchor, last_age, adjust=True):
        """各年齢の、今の水準の年収。points は [(年齢, 当時の額)]。anchor は現在の年収(anchor_age 歳の年の額)。"""
        pts = sorted([(a, v / (factor(birth + a) if adjust else 1)) for a, v in points] + [(anchor_age, anchor)])
        out = {}
        for a in range(0, 2026 - birth + 1):
            if a < start or a > last_age:
                out[a] = 0
            elif a <= pts[0][0]:
                out[a] = pts[0][1] * average(edu, a) / average(edu, pts[0][0])
            else:
                (a0, v0), (a1, v1) = next((lo, hi) for lo, hi in zip(pts, pts[1:]) if lo[0] < a <= hi[0])
                out[a] = v0 + (v1 - v0) * (a - a0) / (a1 - a0)
        return out

    school = dict(elementary="public", junior_high="public", high="public")
    base = dict(birthYear=1985, education="大学", school=school, university="private", work="employee", income=6000000,
                industry="104", size="26", pref="13000", filed=True)
    keys = ("books", "totals", "byAge", "steps", "publicBalance", "funding")

    def differ(x, y):
        return sum(1 for k in keys if x[k] != y[k])

    # (a) 入力がない場合は、結果が変わらない
    plain = run(base)
    for a, name in ((22, "22歳"), (30, "30歳"), (41, "41歳")):
        close(f"(a) 入力なし: {name}の年収 = 現在の年収 × 年齢別の平均年収の比", plain["byAge"][a]["base"],
              6000000 * average("大学", a) / average("大学", 41), tol=0.01)
    close("(a) 入力なし: 21歳の年収は0", plain["byAge"][21]["base"], 0, tol=0)
    close("(a) 入力なし: 返す値は null(1 = null)", 1 if plain["incomeHistory"] is None else 0, 1, tol=0)
    close("(a) 空の一覧: 入力なしと同じ(違う項目の数)", differ(plain, run(dict(base, incomeHistory=[]))), 0, tol=0)
    unused = [dict(age=10, income=1000000), dict(age=41, income=9000000), dict(age=50, income=9000000), dict(age="x", income=5), dict(age=30, income=-1), None]
    res = run(dict(base, incomeHistory=unused))
    close("(a) 使わない点だけ(働き始める前、現在の年齢、現在より後、数でない値、負の値): 入力なしと同じ(違う項目の数)", differ(plain, res), 0, tol=0)
    reasons = [x["reason"] for x in res["incomeHistory"]["ignored"]]
    ok = reasons == ["beforeStart", "current", "afterLast", "invalid", "invalid", "invalid"] and res["incomeHistory"]["used"] == []
    print(f"  {'一致' if ok else '不一致'} (a) 使わない点の理由: {reasons}")
    if not ok:
        failures.append("(a) 使わない点の理由")
    for o, name in ((dict(history=True), "その年の制度で計算する"), (dict(commonAlloc="income", pensionRights=True), "配り方と受給権を変えた場合")):
        close(f"(a) {name}: 空の一覧は入力なしと同じ(違う項目の数)", differ(run(dict(base, options=o)), run(dict(base, options=o, incomeHistory=[]))), 0, tol=0)

    # (b) 3点を入れた場合: 点の間は直線、最も若い点より前は年齢別の平均年収の比
    points = [(25, 3000000), (30, 4500000), (35, 7000000)]
    given = [dict(age=a, income=v) for a, v in points]
    want = profile("大学", 1985, 22, points, 41, 6000000, 41)
    res = run(dict(base, incomeHistory=given))
    close("(b) 各年齢の年収が、別に計算した額と一致する(違う年の数)", sum(1 for a in range(42) if abs(res["byAge"][a]["base"] - want[a]) > 1), 0, tol=0)
    for a in (22, 24, 25, 27, 30, 33, 35, 38, 41):
        close(f"(b) {a}歳の年収(今の水準)", res["byAge"][a]["base"], want[a])
    close("(b) 25歳の年収(今の水準) = 入力した額 ÷ (2010年の賃金の指数 ÷ 最新年の指数)", res["byAge"][25]["base"], 3000000 / (wage[2010] / wage[w_last]))
    close("(b) 27歳の年収 = 25歳と30歳の額を直線で補った額", res["byAge"][27]["base"],
          res["byAge"][25]["base"] + (res["byAge"][30]["base"] - res["byAge"][25]["base"]) * 2 / 5, tol=0.01)
    close("(b) 22歳の年収 = 25歳の額 × 20～24歳の平均年収 ÷ 25～29歳の平均年収", res["byAge"][22]["base"],
          res["byAge"][25]["base"] * WAGE["annual_income_yen"]["大学"]["20～24歳"] / WAGE["annual_income_yen"]["大学"]["25～29歳"], tol=0.01)
    close("(b) 21歳の年収は0", res["byAge"][21]["base"], 0, tol=0)
    close("(b) 41歳の年収は、現在の年収", res["byAge"][41]["base"], 6000000, tol=0)
    close("(b) 直近1年の公的部門の収支は、入力なしと同じ", res["publicBalance"]["latest"], plain["publicBalance"]["latest"], tol=0)
    close("(b) 受け取りの累計は、入力なしと同じ", sum(res["totals"][k]["received"]["total"] for k in ("national", "local", "social")),
          sum(plain["totals"][k]["received"]["total"] for k in ("national", "local", "social")), tol=0)
    close("(b) 給与(額面)の累計 = 各年齢の年収の合計", res["books"]["work"]["received"]["給与(額面)"]["total"], sum(want.values()))
    close("(b) 30歳の年の社会保険料(本人分)は、その年収で会社員の式を計算した額",
          sum(val for name, val in res["byAge"][30]["social"]["paid"].items() if "(本人分)" in name),
          employee_expected(want[30], 30, LAB["industries"]["104"]["by_size"]["26"]["share"])["employee"])
    used = res["incomeHistory"]["used"]
    ok = [(x["age"], x["year"], x["income"]) for x in used] == [(25, 2010, 3000000), (30, 2015, 4500000), (35, 2020, 7000000)] \
        and [res["byAge"][a].get("entered") for a in (24, 25, 30, 35, 41)] == [None, 3000000, 4500000, 7000000, None]
    print(f"  {'一致' if ok else '不一致'} (b) 返す値: 使った点(年齢、西暦、入力した額)と、年ごとの明細の入力した額")
    if not ok:
        failures.append("(b) 返す値")
    close("(b) 入力の順を変えても同じ(違う項目の数)", differ(res, run(dict(base, incomeHistory=given[::-1]))), 0, tol=0)

    # (c) その年の制度で計算する場合: 入力した年の名目の年収が、入力した額に戻る
    hist = run(dict(base, incomeHistory=given, options=dict(history=True)))
    for a, val in points:
        close(f"(c) その年の制度: {a}歳の年の名目の年収 = 入力した額", hist["byAge"][a]["nominal"], val, tol=0.01)
    close("(c) その年の制度: 27歳の年の名目の年収 = 今の水準の年収 × (2012年の賃金の指数 ÷ 最新年の指数)", hist["byAge"][27]["nominal"], want[27] * factor(2012))
    close("(c) その年の制度: 今の水準の年収は、選ばない場合と同じ(違う年の数)",
          sum(1 for x, y in zip(hist["byAge"], res["byAge"]) if x["base"] != y["base"]), 0, tol=0)

    # (d) 同じ年齢の行は、後の行を使う
    dup = run(dict(base, incomeHistory=[dict(age=30, income=1000000), dict(age=30, income=4500000)]))
    close("(d) 同じ年齢の行: 後の行の額を使う", dup["byAge"][30]["base"], 4500000 / factor(2015))
    ok = [(x["source"], x["reason"]) for x in dup["incomeHistory"]["ignored"]] == [(0, "duplicate")]
    print(f"  {'一致' if ok else '不一致'} (d) 同じ年齢の行: 前の行は使わない")
    if not ok:
        failures.append("(d) 同じ年齢の行")

    # (e) 働いていない人: やめる直前の年収を、最後に働いた年の点とする。やめた年齢からの点は使わない
    none = dict(birthYear=1950, education="高校", school=school, university="private", work="none", stopAge=60, lastIncome=5000000, pref="13000", filed=True)
    pts = [(30, 2500000), (45, 6000000)]
    res_n = run(dict(none, incomeHistory=[dict(age=a, income=val) for a, val in pts] + [dict(age=59, income=1), dict(age=60, income=1), dict(age=16, income=1)]))
    want_n = profile("高校", 1950, 18, pts, 59, 5000000, 59)
    close("(e) 働いていない人: 各年齢の年収が、別に計算した額と一致する(違う年の数)",
          sum(1 for a in range(77) if abs(res_n["byAge"][a]["base"] - want_n[a]) > 1), 0, tol=0)
    close("(e) 働いていない人: 30歳(1980年)の年収 = 入力した額 ÷ (1984年の賃金の指数 ÷ 最新年の指数)", res_n["byAge"][30]["base"], 2500000 / (wage[1984] / wage[w_last]))
    close("(e) 働いていない人: 59歳の年収は、やめる直前の年収", res_n["byAge"][59]["base"], 5000000, tol=0)
    close("(e) 働いていない人: 60歳の年収は0", res_n["byAge"][60]["base"], 0, tol=0)
    reasons = [(x["age"], x["reason"]) for x in res_n["incomeHistory"]["ignored"]]
    ok = reasons == [(59, "current"), (60, "afterLast"), (16, "beforeStart")]
    print(f"  {'一致' if ok else '不一致'} (e) 働いていない人: 使わない点の理由: {reasons}")
    if not ok:
        failures.append("(e) 使わない点の理由")
    hist_n = run(dict(none, incomeHistory=[dict(age=a, income=val) for a, val in pts], options=dict(history=True)))
    close("(e) その年の制度: 30歳(1980年)の名目の年収 = 入力した額", hist_n["byAge"][30]["nominal"], 2500000, tol=0.01)
    close("(e) その年の制度: 45歳(1995年)の名目の年収 = 入力した額", hist_n["byAge"][45]["nominal"], 6000000, tol=0.01)
    never = run(dict(birthYear=1990, education="高校", school=school, university="private", work="none", pref="13000", filed=True,
                     incomeHistory=[dict(age=25, income=3000000)]))
    ok = [x["reason"] for x in never["incomeHistory"]["ignored"]] == ["noWork"] and all(r["base"] == 0 for r in never["byAge"])
    print(f"  {'一致' if ok else '不一致'} (e) 働いた期間がない人: 点を使わず、年収は全部0")
    if not ok:
        failures.append("(e) 働いた期間がない人")

    # (f) 自営業: 入力した額を付加価値とみなす
    self_in = dict(birthYear=1975, education="高校", school=school, university="private", work="self", valueAdded=4200000, pref="27000", filed=True)
    res_s = run(dict(self_in, incomeHistory=[dict(age=35, income=2000000)]))
    want_s = profile("高校", 1975, 18, [(35, 2000000)], 51, 4200000, 51)
    close("(f) 自営業: 各年齢の付加価値が、別に計算した額と一致する(違う年の数)",
          sum(1 for a in range(52) if abs(res_s["byAge"][a]["base"] - want_s[a]) > 1), 0, tol=0)
    close("(f) 自営業: 付加価値の累計 = 各年齢の額の合計", res_s["books"]["work"]["paid"]["付加価値"]["total"], sum(want_s.values()))

    # (g) 賃金の指数の表がない環境では、入力した額をそのまま使う
    script = """
      for (const f of ["data", "consumption", "muni", "school", "calc"]) require(process.argv[1] + "/site/" + f + ".js");
      const res = globalThis.NC.compute(JSON.parse(process.argv[2]));
      console.log(JSON.stringify({ base: res.byAge.map((r) => r.base), adjusted: res.incomeHistory.adjusted }));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(dict(base, incomeHistory=given))], capture_output=True, text=True, check=True).stdout)
    want_g = profile("大学", 1985, 22, points, 41, 6000000, 41, adjust=False)
    close("(g) 賃金の指数の表がない環境: 入力した額をそのまま使う(違う年の数)", sum(1 for a in range(42) if abs(out["base"][a] - want_g[a]) > 0.01), 0, tol=0)
    close("(g) 賃金の指数の表がない環境: 25歳の年収は入力した額", out["base"][25], 3000000, tol=0)
    close("(g) 賃金の指数の表がない環境: 直したことにしない(0 = 直していない)", 1 if out["adjusted"] else 0, 0, tol=0)

    # (h) 画面: 行の読み方、計算の前提の文、勤め先の欄の文、年ごとの一覧の列
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "calc", "app"]) require(process.argv[1] + "/site/" + f + ".js");
      const A = globalThis.NCApp, NC = globalThis.NC;
      const show = (input) => { const res = NC.compute(input); return A.render(res, A.peerOf(input, res), input, []); };
      const base = JSON.parse(process.argv[2]), given = JSON.parse(process.argv[3]);
      const html = show(Object.assign({}, base, { incomeHistory: given })), plain = show(base);
      console.log(JSON.stringify({
        points: [A.incomePointOf("25", "300"), A.incomePointOf("", "300"), A.incomePointOf("25", ""), A.incomePointOf("abc", "300"), A.incomePointOf("25", "-5"), A.incomePointOf("30.4", "450.5"), A.incomePointOf("30", "0")],
        bad: /NaN|undefined|Infinity/.test(html),
        premise: html.includes("過去の年収は、入力した3点(25歳の年に300万円、30歳の年に450万円、35歳の年に700万円)と、現在の年収(41歳の年に600万円)から出した。"),
        work: html.includes("過去の年収は、入力した3点(25歳、30歳、35歳の年)と現在の年収から出した。"),
        column: html.includes('<th scope="col">入力した年収</th>'), cell: html.includes("<td>300.0</td>"),
        plain: [plain.includes("入力した年収"), plain.includes("過去の年収は、入力した"), plain.includes("過去の年収は、現在の額に賃金統計")],
      }));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(dict(base, options={})), json.dumps(given)],
                                    capture_output=True, text=True, check=True).stdout)
    want_h = dict(points=[dict(age=25, income=3000000), None, None, None, None, dict(age=30, income=4505000), dict(age=30, income=0)],
                  bad=False, premise=True, work=True, column=True, cell=True, plain=[False, False, True])
    ok = out == want_h
    print(f"  {'一致' if ok else '不一致'} (h) 画面: 行の読み方、計算の前提の文、勤め先の欄の文、年ごとの一覧の「入力した年収」の列: {out}")
    if not ok:
        failures.append("(h) 画面: 過去の年収")


# ---------- これからの年の見込みと、生涯の収支(docs/method.md の 3.9) ----------
LIFE_RAW = json.loads((ROOT / "data/raw/life_table.json").read_text())
CARE_JSON = json.loads((ROOT / "data/care.json").read_text())
SCHOOL_PUBLIC = dict(elementary="public", junior_high="public", high="public")
WAGE_GROUPS = [("～19歳", 0, 19), ("20～24歳", 20, 24), ("25～29歳", 25, 29), ("30～34歳", 30, 34), ("35～39歳", 35, 39), ("40～44歳", 40, 44),
               ("45～49歳", 45, 49), ("50～54歳", 50, 54), ("55～59歳", 55, 59), ("60～64歳", 60, 64), ("65～69歳", 65, 69), ("70歳～", 70, 999)]


def run_without_lifetime(inp):
    """生命表(site/lifetime.js)を読み込まない環境で計算する。"""
    script = ("for (const f of ['data', 'consumption', 'muni', 'school', 'history', 'receipts_history', 'calc']) require(process.argv[1] + '/site/' + f + '.js');"
              "let t = ''; process.stdin.on('data', (c) => (t += c)); process.stdin.on('end', () => "
              "process.stdout.write(JSON.stringify(globalThis.NC.compute(JSON.parse(t)))));")
    out = subprocess.run(["node", "-e", script, str(ROOT)], input=json.dumps(inp), capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def same_value(name, got, want):
    ok = got == want
    text = lambda v: (str(v) if len(str(v)) < 160 else str(v)[:160] + "…")
    print(f"  {'一致' if ok else '不一致'} {name}: 計算ツール {text(got)} / 検算 {text(want)}")
    if not ok:
        failures.append(name)


def lt_lx(sex):
    """生存数。性別の指定がない場合は、男と女の生存数の平均(小数1桁)"""
    m, f = LIFE_RAW["male"]["lx"], LIFE_RAW["female"]["lx"]
    return m if sex == "male" else f if sex == "female" else [round((a + b) / 2, 1) for a, b in zip(m, f)]


def lt_wage(edu, age):
    g = next(name for name, lo, hi in WAGE_GROUPS if lo <= age <= hi)
    v = WAGE["annual_income_yen"][edu][g]
    return v if v is not None else WAGE["annual_income_yen"]["学歴計"][g]


def lt_med(a):
    for name, v in MED["by_age"].items():
        lo = int(name.split("～")[0]) if "～" in name else 90
        hi = int(name.split("～")[1].replace("歳", "")) if "～" in name else 999
        if lo <= a <= hi:
            return v["benefit_per_capita_yen"]


def lt_care(a):
    return next((g["benefit_per_capita_yen"] for g in CARE_JSON["by_age"] if g["from_age"] <= a and (g["to_age"] is None or a <= g["to_age"])), 0)


def lt_pension_base(salary):
    """厚生年金の対象になる額(69歳まで)。月給の上限65万円、賞与の上限1回150万円"""
    monthly = salary / (12 + BONUS_MONTHS)
    return min(monthly, 650000) * 12 + 2 * min((salary - monthly * 12) / 2, 1500000)


def lt_consumption(disposable):
    """給与がなく年金を受け取っている年の消費税(国の分, 地方の分)"""
    return cons_tax(disposable, retired=True)


def lt_worker_year(salary, age, share, central, local):
    """会社員(64歳まで。年金なし)の1年の、所属先ごとの渡した額と受け取った額"""
    e = employee_expected(salary, age, share)
    return dict(national=(e["income_tax"] + e["forest"] + e["ct_national"], central), local=(e["resident"] + e["ct_local"], local),
                social=(e["employee"] + e["employer"], lt_med(age) + lt_care(age)), work=(e["contribution"], e["personnel"]))


def lt_pensioner_year(age, pension, central, local, ded_income=0, ded_resident=0, mode="income"):
    """65歳以上で、働いていない人の1年。pension は年金の受給額。所属先ごとの(渡した額, 受け取った額)。
    ded_income と ded_resident は、配偶者控除の額(所得税の分、住民税の分)。income_tax と resident に、所得税と住民税を入れる"""
    D, N, C, L = P["public_pension_deduction"], P["national_health_insurance"], P["care_premium_65_plus"], P["late_elderly_medical"]
    row = next(r for r in D["age_65_plus"] if r[0] is None or pension <= r[0])
    misc = max(0, pension * row[1] - row[2]) if pension > 0 else 0
    premiums = 0
    if age >= 75:
        red = L["per_capita_reduction"]
        judged = misc - min(misc, red["pension_income_deduction_yen"])
        cut = next((x[1] for x in red["tiers"] if judged <= red["base_yen"] + x[0] * red["insured_persons"]), 0)
        for k in ("medical", "child"):
            premiums += min(L["cap_yen"][k], L["per_capita_yen"][k] * (1 - cut) + max(0, misc - L["base_deduction"]) * L["income_rate"][k])
    else:
        for k in ("medical", "support", "child"):
            premiums += min(N["cap_yen"][k], max(0, misc - N["base_deduction"]) * N["income_rate"][k] + N["per_capita_yen"][k])
    if misc > 430000:
        stage = next(s for s in C["stages"] if s["taxed"] and (s["total_income_below_yen"] is None or misc < s["total_income_below_yen"]))
    else:
        stage = next(s for s in C["stages"] if not s["taxed"] and (s["pension_income_etc_max_yen"] is None or pension <= s["pension_income_etc_max_yen"]))
    premiums += C["base_monthly_yen"] * C["months_per_year"] * stage["rate"]
    income_tax = resident = forest = 0
    if misc > 0:
        basic = next(a for top, a in P["income_tax"]["basic_deduction"] if top is None or misc <= top)
        income_tax = bracket(math.floor(max(0, misc - premiums - basic - ded_income) / 1000) * 1000) * 1.021
        base = max(0, misc - premiums - 430000)
        resident, forest = max(0, base - ded_resident) * 0.10 + (4000 if base > 0 else 0), (1000 if base > 0 else 0)
    ct_n, ct_l = cons_tax(pension - premiums - income_tax - resident - forest, retired=True, mode=mode)
    return dict(national=(income_tax + forest + ct_n, central), local=(resident + ct_l, local), ct=(ct_n, ct_l),
                social=(premiums, pension + lt_med(age) + lt_care(age)), work=(0, 0), income_tax=income_tax, resident=resident)


def lt_row_sums(row):
    """これからの年の1行の、所属先ごとの(渡した額, 受け取った額)"""
    return {k: (sum(row[k]["paid"].values()), sum(row[k]["received"].values())) for k in ("national", "local", "social", "work")}


def strip_new(res):
    """生涯の収支と配偶者の値を除いた結果(現在までの値の比較に使う)"""
    return {k: v for k, v in res.items() if k not in ("lifetime", "spouse", "accrual")}


def check_lifetime():
    print("例16: これからの年の見込みと、生涯の収支(3.9)")
    PB = P["pension_benefit"]
    central = PUB["central"]["common_cost_per_capita_yen"]
    tokyo = PUB["local"]["by_pref"]["13000"]["common_cost_per_capita_yen"]
    national_avg = PUB["local"]["common_cost_per_capita_national_yen"]
    share = LAB["industries"]["104"]["by_size"]["26"]["share"]
    full_basic = PB["basic_full_monthly_yen"] * 12
    base = dict(birthYear=1985, education="大学", school=SCHOOL_PUBLIC, university="private", work="employee", income=6000000,
                industry="104", size="26", filed=True, places=[dict(fromAge=0, pref="13000", muni=None)])
    age = 41

    def salary_at(a, income=6000000, edu="大学", ref=41):
        return income * lt_wage(edu, a) / lt_wage(edu, ref)

    def formula_pension(income, last_work=64, edu="大学", start=22, ref=41, until=None):
        """老齢厚生年金と老齢基礎年金(繰上げ、繰下げの率をかける前)。until 歳の年までに納めた分(指定がなければ全部)"""
        years = [a for a in range(start, last_work + 1) if until is None or a <= until]
        earnings = sum(lt_pension_base(salary_at(a, income, edu, ref)) for a in years if a < 70) * PB["earnings_related_multiplier"]
        basic = full_basic * sum(1 for a in years if 20 <= a <= 59) * 12 / 480
        return earnings, basic

    def expected_rows(sex, income=6000000):
        """入力例の、これからの各年(42〜105歳)。64歳の年まで会社員、65歳の年から年金"""
        lx = lt_lx(sex)
        e, b = formula_pension(income)
        rows = []
        for a in range(42, 106):
            y = lt_worker_year(salary_at(a, income), a, share, central, tokyo) if a < 65 else lt_pensioner_year(a, e + b, central, tokyo)
            rows.append((a, lx[a] / lx[41], y))
        return rows, e + b

    # --- (a) 入力例: これからの各年の額、生存の割合、年金の年額、合計 ---
    res = run(base)
    L = res["lifetime"]
    plain = run_without_lifetime(base)
    same_value("(a) 生命表を読み込まない環境では、生涯の収支は null", plain["lifetime"], None)
    same_value("(a) 現在までの値は、生命表を読み込まない環境と、すべて同じ", strip_new(res), strip_new(plain))
    rows, pension = expected_rows(None)
    close("(a) これからの年の数(42歳の年から105歳の年まで)", len(L["byAge"]), 64, tol=0)
    close("(a) 年金の年額(報酬比例の分 + 基礎年金の分)", L["pension"]["annual"], pension, tol=0.01)
    close("(a) 年金のうち、基礎年金の分(22〜59歳の38年分)", L["pension"]["basic"], full_basic * 38 / 40, tol=0.01)
    same_value("(a) 性別、やめる年齢、年金を受け取り始める年齢(初めの値)", [L["sex"], L["retireAge"], L["pensionAge"], L["pension"]["source"]], ["both", 65, 65, "formula"])
    close("(a) 平均余命(41歳。男と女の平均)", L["expectedYears"], round((LIFE_RAW["male"]["ex"][41] + LIFE_RAW["female"]["ex"][41]) / 2, 2), tol=0)
    bad_s = bad_v = 0
    want_future = {k: [0, 0] for k in ("national", "local", "social", "work")}
    cum = res["publicBalance"]["total"]
    bad_cum = 0
    for r, (a, s, y) in zip(L["byAge"], rows):
        got = lt_row_sums(r)
        if r["age"] != a or abs(r["survival"] - s) > 1e-12:
            bad_s += 1
        for k in want_future:
            if abs(got[k][0] - y[k][0]) > 0.5 or abs(got[k][1] - y[k][1]) > 0.5:
                bad_v += 1
            want_future[k][0] += y[k][0] * s
            want_future[k][1] += y[k][1] * s
        cum += sum(y[k][0] - y[k][1] for k in ("national", "local", "social"))
        if abs(r["cumulative"] - cum) > 1 or abs(r["balance"] - sum(y[k][0] - y[k][1] for k in ("national", "local", "social"))) > 1:
            bad_cum += 1
    close("(a) 生存の割合が、生存数の比(その年齢 ÷ 41歳)と違う年の数", bad_s, 0, tol=0)
    close("(a) 所属先ごとの渡した額か受け取った額が、別に計算した額と違う件数(64年 × 4つの所属先)", bad_v, 0, tol=0)
    close("(a) その年の差か、0歳の年からの累計が、別に計算した額と違う年の数", bad_cum, 0, tol=0)
    for k, name in (("national", "国"), ("local", "自治体"), ("social", "社会保険")):
        close(f"(a) これから: {name}に渡した額(生存の割合をかけた額)", L["future"][k]["paid"], want_future[k][0])
        close(f"(a) これから: {name}から受け取った額(同)", L["future"][k]["received"], want_future[k][1])
    paid = sum(want_future[k][0] for k in ("national", "local", "social"))
    recv = sum(want_future[k][1] for k in ("national", "local", "social"))
    close("(a) これから: 公的部門に渡した額", L["future"]["paid"], paid)
    close("(a) これから: 公的部門から受け取った額", L["future"]["received"], recv)
    close("(a) これから: 公的部門の収支", L["future"]["balance"], paid - recv)
    close("(a) これから: 勤め先の寄与", L["workplace"]["paid"], want_future["work"][0])
    close("(a) これから: 勤め先の人件費", L["workplace"]["received"], want_future["work"][1])
    pt = {s: sum(res["totals"][k][s]["total"] for k in ("national", "local", "social")) for s in ("paid", "received")}
    close("(a) 現在まで: 渡した額は、累計と同じ", L["present"]["paid"], pt["paid"], tol=0)
    close("(a) 現在まで: 受け取った額は、累計と同じ", L["present"]["received"], pt["received"], tol=0)
    close("(a) 現在まで: 収支は、公的部門の収支(累計)と同じ", L["present"]["balance"], res["publicBalance"]["total"], tol=0.001)
    for s in ("paid", "received", "balance"):
        close(f"(a) 生涯 = 現在まで + これから({s})", L["total"][s], L["present"][s] + L["future"][s], tol=0.001)
        close(f"(a) 生涯({s})= 国 + 自治体 + 社会保険", L["total"][s], sum(L["total"][k][s] for k in ("national", "local", "social")), tol=0.001)
    close("(a) 項目ごとの額の合計 = これからの渡した額", sum(v for k in ("national", "local", "social") for v in L["items"][k]["paid"].values()), L["future"]["paid"], tol=0.01)
    close("(a) 項目ごとの額の合計 = これからの受け取った額", sum(v for k in ("national", "local", "social") for v in L["items"][k]["received"].values()), L["future"]["received"], tol=0.01)
    close("(a) 64歳の年の年収(現在の年収 × 60〜64歳の平均年収 ÷ 40〜44歳の平均年収)", L["byAge"][64 - 42]["base"], 6000000 * 5875000 / 6471800, tol=0.01)
    close("(a) 65歳の年の年収は0", L["byAge"][65 - 42]["base"], 0, tol=0)
    close("(a) 65歳の年の年金", L["byAge"][65 - 42]["social"]["received"]["年金"], pension, tol=0.01)
    close("(a) 64歳の年に年金がない", L["byAge"][64 - 42]["social"]["received"].get("年金", 0), 0, tol=0)

    # --- (b) 性別: 生存の割合だけが変わる ---
    for sex in ("male", "female"):
        r2 = run(dict(base, sex=sex))["lifetime"]
        lx = lt_lx(sex)
        close(f"(b) {sex}: 生存の割合が違う年の数", sum(1 for r in r2["byAge"] if abs(r["survival"] - lx[r["age"]] / lx[41]) > 1e-12), 0, tol=0)
        close(f"(b) {sex}: これからの収支 = 各年の差 × 生存の割合 の合計", r2["future"]["balance"],
              sum(r["balance"] * lx[r["age"]] / lx[41] for r in L["byAge"]))
        close(f"(b) {sex}: 平均余命", r2["expectedYears"], LIFE_RAW[sex]["ex"][41], tol=0)
        same_value(f"(b) {sex}: 各年の額(生存の割合をかけない額)は、性別を指定しない場合と同じ",
                   [[r["paid"], r["received"]] for r in r2["byAge"]], [[r["paid"], r["received"]] for r in L["byAge"]])
    same_value("(b) 性別が男でも女でもない値は、指定なしとして扱う", run(dict(base, sex="x"))["lifetime"]["future"], L["future"])

    # --- (c) 年金を受け取り始める年齢: 繰上げは1か月0.4%減、繰下げは1か月0.7%増 ---
    for claim, factor in ((60, 1 - 0.004 * 60), (62, 1 - 0.004 * 36), (65, 1), (70, 1 + 0.007 * 60), (75, 1 + 0.007 * 120), (50, 1 - 0.004 * 60), (80, 1 + 0.007 * 120)):
        r2 = run(dict(base, pensionAge=claim))["lifetime"]
        start = min(75, max(60, claim))
        e, b = formula_pension(6000000)
        close(f"(c) {claim}歳: 受け取り始める年齢", r2["pensionAge"], start, tol=0)
        close(f"(c) {claim}歳: 繰上げ、繰下げの率", r2["pension"]["factor"], factor, tol=1e-9)
        close(f"(c) {claim}歳: 年金の年額(保険料を納め終えた後)", r2["pension"]["annual"], factor * (e + b), tol=0.01)
        # 受け取り始める年の額は、その前の年までに納めた分
        e1, b1 = formula_pension(6000000, until=start - 1)
        close(f"(c) {claim}歳: 受け取り始める年の年金(その前の年までに納めた分)", r2["byAge"][start - 42]["social"]["received"]["年金"], factor * (e1 + b1), tol=0.01)
        close(f"(c) {claim}歳: その前の年に年金がない", r2["byAge"][start - 43]["social"]["received"].get("年金", 0), 0, tol=0)
    r2 = run(dict(base, pensionAge=62))["lifetime"]
    e1, b1 = formula_pension(6000000, until=62)
    close("(c) 62歳から受け取り、64歳まで働く場合: 63歳の年の年金は、62歳の年までに納めた分", r2["byAge"][63 - 42]["social"]["received"]["年金"], (1 - 0.004 * 36) * (e1 + b1), tol=0.01)

    # --- (d) 仕事をやめる年齢 ---
    for retire in (60, 70):
        r2 = run(dict(base, retireAge=retire, pensionAge=max(65, retire)))["lifetime"]
        close(f"(d) やめる年齢{retire}歳: {retire - 1}歳の年の年収", r2["byAge"][retire - 1 - 42]["base"], salary_at(retire - 1), tol=0.01)
        close(f"(d) やめる年齢{retire}歳: {retire}歳の年の年収は0", r2["byAge"][retire - 42]["base"], 0, tol=0)
        e, b = formula_pension(6000000, last_work=retire - 1)
        factor = 1 + 0.007 * 12 * (max(65, retire) - 65)
        close(f"(d) やめる年齢{retire}歳: 年金の年額", r2["pension"]["annual"], factor * (e + b), tol=0.01)
        same_value(f"(d) やめる年齢{retire}歳: これからの年に働く最後の年齢", r2["lastWorkAge"], retire - 1)
    r2 = run(dict(base, retireAge=60))["lifetime"]
    y = lt_worker_year(salary_at(59), 59, share, central, tokyo)
    same_value("(d) やめる年齢60歳: 59歳の年の額は、会社員の年の額", [round(v) for k in ("national", "local", "social") for v in lt_row_sums(r2["byAge"][59 - 42])[k]],
               [round(v) for k in ("national", "local", "social") for v in y[k]])
    # 60〜64歳の働いていない年: 所得(公的年金等の雑所得)がないので、国民健康保険はかからない
    close("(d) やめる年齢60歳: 60歳の年に社会保険に渡した額がない", sum(r2["byAge"][60 - 42]["social"]["paid"].values()), 0, tol=0)
    # 在職老齢年金: 70歳まで働き、65歳から年金を受け取る。年収が高い場合に、支給停止がある
    high = dict(base, income=20000000, retireAge=70)
    r2 = run(high)["lifetime"]
    bad = 0
    for a in range(65, 70):
        e1, b1 = formula_pension(20000000, last_work=69, until=a - 1)
        stopped = min(e1, max(0, (e1 / 12 + lt_pension_base(salary_at(a, 20000000)) / 12 - 650000) / 2) * 12)
        row = r2["byAge"][a - 42]
        if stopped <= 0 or abs(row["pensionParts"]["stopped"] - stopped) > 0.01 or abs(row["social"]["received"]["年金"] - (e1 + b1 - stopped)) > 0.01:
            bad += 1
    close("(d) 年収2,000万円、70歳まで働く: 65〜69歳の年の、在職老齢年金による支給停止の額と年金が違う年の数", bad, 0, tol=0)
    close("(d) 同: 支給停止の年の数", r2["pension"]["stoppedYears"], 5, tol=0)
    e, b = formula_pension(20000000, last_work=69)
    close("(d) 同: 70歳の年の年金(支給停止がない)", r2["byAge"][70 - 42]["social"]["received"]["年金"], e + b, tol=0.01)
    close("(d) 入力例(年収600万円)で70歳まで働く場合: 支給停止の年の数", run(dict(base, retireAge=70))["lifetime"]["pension"]["stoppedYears"], 0, tol=0)

    # --- (e) 105歳の人と、それより上の年齢の人: これからの年がない ---
    for birth in (1921, 1916):
        old = dict(birthYear=birth, education="中学", school=SCHOOL_PUBLIC, university="private", work="none", stopAge=60, lastIncome=2000000, filed=True,
                   pension=dict(annual=900000, startAge=60), pref="13000")
        r3 = run(old)
        L3 = r3["lifetime"]
        tag = f"(e) {2026 - birth}歳"
        close(f"{tag}: これからの年の数", len(L3["byAge"]), 0, tol=0)
        same_value(f"{tag}: これからの渡した額、受け取った額、収支", [L3["future"][s] for s in ("paid", "received", "balance")], [0, 0, 0])
        close(f"{tag}: 生涯の収支 = 現在までの収支", L3["total"]["balance"], r3["publicBalance"]["total"], tol=0.001)
        same_value(f"{tag}: 現在までの値は、生命表を読み込まない環境と同じ", strip_new(r3), strip_new(run_without_lifetime(old)))
    r3 = run(dict(birthYear=1922, education="中学", school=SCHOOL_PUBLIC, university="private", work="none", filed=True, pension=dict(annual=900000, startAge=60)))
    lx = lt_lx(None)
    close("(e) 104歳: これからの年は105歳の年の1年", len(r3["lifetime"]["byAge"]), 1, tol=0)
    close("(e) 104歳: 生存の割合", r3["lifetime"]["byAge"][0]["survival"], lx[105] / lx[104], tol=1e-12)

    # --- (f) 年金の受給権を受け取りに入れた場合: 生涯の収支では、受給権を除く ---
    rr = run(dict(base, options=dict(pensionRights=True)))
    Lr = rr["lifetime"]
    rights = sum(v["total"] for k, v in rr["books"]["social"]["received"].items() if "年金の受給権" in k)
    close("(f) 現在までの公的部門の収支(累計)は、受給権を入れた額のまま", rr["publicBalance"]["total"], res["publicBalance"]["total"] - rights, tol=0.01)
    close("(f) 除いた受給権の額", Lr["rightsExcluded"], rights, tol=0.001)
    close("(f) 生涯の表の「現在まで」の受け取った額 = 受給権を除いた額", Lr["present"]["received"], pt["received"], tol=0.01)
    close("(f) 生涯の収支は、受給権を入れない場合と同じ", Lr["total"]["balance"], L["total"]["balance"], tol=0.01)
    close("(f) これからの年に、年金の受給権の項目がない(項目の数)", sum(1 for k in Lr["items"]["social"]["received"] if "受給権" in k), 0, tol=0)

    # --- (g) その年の制度で計算する場合: これからの年は、現在の制度のまま ---
    rh = run(dict(base, options=dict(history=True)))
    drop_cum = lambda rows: [{k: v for k, v in r.items() if k != "cumulative"} for r in rows]  # 累計は、現在までの収支から始まるので変わる
    same_value("(g) その年の制度: これからの各年の額は、選ばない場合と同じ", drop_cum(rh["lifetime"]["byAge"]), drop_cum(L["byAge"]))
    close("(g) その年の制度: 現在までの収支は変わる(差が1万円より大きい)", int(abs(rh["lifetime"]["present"]["balance"] - L["present"]["balance"]) > 10000), 1, tol=0)
    close("(g) その年の制度: 生涯 = 現在まで + これから", rh["lifetime"]["total"]["balance"], rh["publicBalance"]["total"] + L["future"]["balance"], tol=0.01)

    # --- (h) 年金の受給額を入力した人: その額が続く ---
    pensioner = dict(birthYear=1956, education="高校", school=SCHOOL_PUBLIC, university="private", work="none", stopAge=65, lastIncome=4000000, filed=True,
                     pension=dict(annual=1800000, startAge=65), pref="13000")
    r4 = run(pensioner)
    L4 = r4["lifetime"]
    same_value("(h) 70歳、年金180万円: 年金は入力した額", [L4["pension"]["source"], L4["pension"]["annual"], L4["pensionAge"]], ["input", 1800000, 65])
    bad = 0
    lx = lt_lx(None)
    want = 0
    for r in L4["byAge"]:
        y = lt_pensioner_year(r["age"], 1800000, central, tokyo)
        got = lt_row_sums(r)
        bad += sum(1 for k in ("national", "local", "social") for i in (0, 1) if abs(got[k][i] - y[k][i]) > 0.5)
        want += lx[r["age"]] / lx[70] * sum(y[k][0] - y[k][1] for k in ("national", "local", "social"))
    close("(h) 70歳、年金180万円: 71〜105歳の年の額が、別に計算した額と違う件数", bad, 0, tol=0)
    close("(h) 同: これからの収支", L4["future"]["balance"], want)
    same_value("(h) 同: 仕事をやめる年齢と、年金を受け取り始める年齢の入力は、結果を変えない",
               run(dict(pensioner, retireAge=80, pensionAge=75))["lifetime"]["future"], L4["future"])
    # 60歳の人が「65歳から年200万円」と入力した場合: 65歳の年から計上する
    r5 = run(dict(base, birthYear=1966, pension=dict(annual=2000000, startAge=65)))["lifetime"]
    same_value("(h) 60歳で「65歳から年200万円」: 64歳の年の年金と、65歳の年の年金",
               [r5["byAge"][64 - 61]["social"]["received"].get("年金", 0), r5["byAge"][65 - 61]["social"]["received"]["年金"]], [0, 2000000])
    # 65歳以上で、年金の入力がない人: 次の年から受け取る
    r6 = run(dict(base, birthYear=1956, income=3000000))["lifetime"]
    same_value("(h) 70歳の会社員で年金の入力なし: 71歳から受け取る(繰下げの率は71歳の率)、次の年から働かない",
               [r6["pensionAge"], round(r6["pension"]["factor"], 6), r6["lastWorkAge"], r6["byAge"][0]["base"]], [71, round(1 + 0.007 * 72, 6), None, 0])

    # --- (i) これからの各年は、「その年齢になった本人」の現在の年の額と同じ ---
    busy = dict(base, children=[2015, 2018], childcareFromAge=1, options=dict(childrenShare=0.5, commonAlloc="mixed"), financialIncome=300000, propertyTax=150000,
                medicalRatio=1.2, excise=dict(cigarettesPerDay=10, smokingFromAge=20, drinks=dict(beer=3), drinkingFromAge=20, gasolineLiters=400, car="kei", carFromAge=25),
                incomeHistory=[dict(age=25, income=3000000), dict(age=30, income=4500000)],
                places=[dict(fromAge=0, pref="37000", muni=None), dict(fromAge=18, pref="13000", muni="13112")])
    rb = run(busy)
    Lb = rb["lifetime"]
    same_value("(i) 現在までの値は、生命表を読み込まない環境と同じ(子ども、たばこ、過去の年収、市区町村を入れた場合)", strip_new(rb), strip_new(run_without_lifetime(busy)))
    eb, bb = None, None
    for a in (45, 52, 60, 64, 66, 80):
        shift = a - 41
        person = {k: v for k, v in busy.items() if k != "incomeHistory"}
        person.update(birthYear=1985 - shift, children=[y - shift for y in busy["children"]], startAge=22)
        if a < 65:
            person.update(income=salary_at(a))
        else:
            row = Lb["byAge"][a - 42]
            person.update(work="none", stopAge=65, lastIncome=0, pension=dict(annual=row["pension"], startAge=65))
            for k in ("income", "industry", "size"):
                person.pop(k)
        now = run_without_lifetime(person)
        got = lt_row_sums(Lb["byAge"][a - 42])
        want = {k: (now["totals"][k]["paid"]["latest"], now["totals"][k]["received"]["latest"]) for k in got}
        same_value(f"(i) {a}歳の年: 所属先ごとの額が、{a}歳の人の直近1年の額と同じ", {k: [round(v, 2) for v in got[k]] for k in got}, {k: [round(v, 2) for v in want[k]] for k in want})
    # 子ども: 2015年と2018年生まれ。児童手当は、子どもが18歳の年まで
    def allowance(row):
        return row["local"]["received"].get("子どもの分: 児童手当", 0)
    same_value("(i) 児童手当(半分を入れる): 2027年は2人、2034年(19歳と16歳)は1人、2037年(22歳と19歳)は0",
               [allowance(Lb["byAge"][0]), allowance(Lb["byAge"][2034 - 2027]), allowance(Lb["byAge"][2037 - 2027])], [120000.0, 60000.0, 0])
    close("(i) 金融所得にかかる税(国の分)は、これからの各年に計上する", Lb["byAge"][30]["national"]["paid"]["金融所得にかかる税(国の分)"],
          300000 * P["financial_income_tax"]["national"], tol=0.01)
    close("(i) 固定資産税は、これからの各年に計上する", Lb["byAge"][30]["local"]["paid"]["固定資産税"], 150000, tol=0)
    close("(i) 65歳の年収は0(過去の年収を入力しても、これからの年は現在の年収をもとにする)", Lb["byAge"][50 - 42]["base"], salary_at(50), tol=0.01)
    close("(i) 子どもの分(これから。割合をかける前の額)の2倍の半分 = 項目に入った額", sum(Lb["children"]["items"].values()) * 0.5,
          sum(v for k in ("national", "local", "social") for label, v in Lb["items"][k]["received"].items() if label.startswith("子どもの分")), tol=0.01)

    # --- (j) 比較の相手: 同じ計算をする ---
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "lifetime", "calc"]) require(process.argv[1] + "/site/" + f + ".js");
      const NC = globalThis.NC, out = {};
      for (const [name, input] of Object.entries(JSON.parse(process.argv[2]))) { const pi = NC.peerInput(input); out[name] = { input: pi, res: NC.compute(pi) }; }
      console.log(JSON.stringify(out));
    """
    young = dict(birthYear=2012, education="大学", school=SCHOOL_PUBLIC, university="private", work="employee", income=0, industry="104", size="26", filed=True)
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(dict(ex=dict(base, sex="female", retireAge=70, pensionAge=70), old=pensioner, young=young))],
                                    capture_output=True, text=True, check=True).stdout)
    peer = out["ex"]["res"]["lifetime"]
    same_value("(j) 比較の相手: 性別は本人と同じ。やめる年齢と年金を受け取り始める年齢は65歳", [peer["sex"], peer["retireAge"], peer["pensionAge"]], ["female", 65, 65])
    lx = lt_lx("female")
    pe = sum(lt_pension_base(lt_wage("大学", a)) for a in range(22, 65)) * PB["earnings_related_multiplier"]
    pb = full_basic * 38 / 40
    close("(j) 比較の相手: 年金の年額(平均年収から式で出した額)", peer["pension"]["annual"], pe + pb, tol=0.01)
    bad, want = 0, 0
    for r in peer["byAge"]:
        a = r["age"]
        y = lt_worker_year(lt_wage("大学", a), a, share, central, national_avg) if a < 65 else lt_pensioner_year(a, pe + pb, central, national_avg)
        got = lt_row_sums(r)
        bad += sum(1 for k in ("national", "local", "social") for i in (0, 1) if abs(got[k][i] - y[k][i]) > 0.5)
        want += lx[a] / lx[41] * sum(y[k][0] - y[k][1] for k in ("national", "local", "social"))
    close("(j) 比較の相手: 42〜105歳の年の額が、別に計算した額と違う件数", bad, 0, tol=0)
    close("(j) 比較の相手: これからの収支", peer["future"]["balance"], want)
    close("(j) 比較の相手: 生涯 = 現在まで + これから", peer["total"]["balance"], out["ex"]["res"]["publicBalance"]["total"] + want)
    old_peer = out["old"]["res"]["lifetime"]
    same_value("(j) 70歳の人の比較の相手: 平均の厚生年金が続く", [old_peer["pension"]["source"], old_peer["pension"]["annual"]],
               ["input", P["average_pension"]["employees_pension_monthly_yen"] * 12])
    yp = out["young"]["res"]
    close("(j) 14歳の人の比較の相手: 現在までの勤め先の額は0", yp["totals"]["work"]["paid"]["total"], 0, tol=0)
    close("(j) 14歳の人の比較の相手: 22歳の年の年収は、20〜24歳の平均年収", yp["lifetime"]["byAge"][22 - 15]["base"], lt_wage("大学", 22), tol=0.01)
    close("(j) 14歳の人の比較の相手: 21歳の年の年収は0", yp["lifetime"]["byAge"][21 - 15]["base"], 0, tol=0)
    close("(j) 14歳の人の比較の相手: 50歳の年の年収は、50〜54歳の平均年収", yp["lifetime"]["byAge"][50 - 15]["base"], lt_wage("大学", 50), tol=0.01)
    close("(j) 14歳の人の比較の相手: 16歳の年に公立高校の経費を受け取る", yp["lifetime"]["byAge"][16 - 15]["local"]["received"]["公立高校"], PUB["school"]["high"]["per_pupil_yen"], tol=0)

    # --- (k) 働いていない人、自営業 ---
    idle = dict(birthYear=1980, education="高校", school=SCHOOL_PUBLIC, university="private", work="none", stopAge=40, lastIncome=4000000, filed=True, pref="13000")
    r7 = run(idle)["lifetime"]
    e7 = sum(lt_pension_base(4000000 * lt_wage("高校", a) / lt_wage("高校", 39)) for a in range(18, 40)) * PB["earnings_related_multiplier"]
    close("(k) 働いていない人: これからの年に年収がない(年収がある年の数)", sum(1 for r in r7["byAge"] if r["base"] > 0), 0, tol=0)
    close("(k) 働いていない人: 年金の年額(40歳の前の年までに納めた分)", r7["pension"]["annual"], e7 + full_basic * 20 / 40, tol=0.01)
    selfemp = dict(birthYear=1975, education="高校", school=SCHOOL_PUBLIC, university="private", work="self", valueAdded=4200000, filed=True, pref="13000")
    r8 = run(selfemp)["lifetime"]
    close("(k) 自営業: 年金の年額は基礎年金だけ(20〜59歳の40年分)", r8["pension"]["annual"], full_basic, tol=0.01)
    close("(k) 自営業: 55歳の年の付加価値", r8["byAge"][55 - 52]["base"], 4200000 * lt_wage("高校", 55) / lt_wage("高校", 51), tol=0.01)
    close("(k) 自営業: 59歳の年に国民年金を払う", r8["byAge"][59 - 52]["social"]["paid"]["国民年金"], P["national_pension"]["monthly_yen"] * 12, tol=0)
    close("(k) 自営業: 60歳の年に国民年金を払わない", r8["byAge"][60 - 52]["social"]["paid"].get("国民年金", 0), 0, tol=0)

    # --- (m) 受け取った額の財源: これからの年は最新年度の割合で分ける(11.5) ---
    by_year = json.loads((ROOT / "data/allocation.json").read_text())["funding"]["by_year"]
    last_year = by_year["years"][-1]["oku_yen"]
    share = {k: last_year[k] / sum(last_year.values()) for k in by_year["keys"]}
    for tag, x in (("本人", res), ("年金の受給権を入れた場合", rr), ("比較の相手", out["ex"]["res"]), ("70歳の人", r4)):
        F, Lx, fd = x["lifetime"]["funding"], x["lifetime"], x["funding"]
        close(f"(m) {tag}: 割合に使う年度", F["shareYear"], by_year["last_fiscal_year"], tol=0)
        close(f"(m) {tag}: これからの受け取った額のうち、個人が払う税と保険料で賄われた分", F["future"]["individual"], Lx["future"]["received"] * share["individual"], tol=0.01)
        close(f"(m) {tag}: 同、借入で賄われた分", F["future"]["borrowed"], Lx["future"]["received"] * share["borrowing"], tol=0.01)
        close(f"(m) {tag}: 同、会社が払う税などで賄われた分", F["future"]["otherPayers"], Lx["future"]["received"] * (share["corporate"] + share["other_tax"] + share["other_revenue"]), tol=0.01)
        close(f"(m) {tag}: これからの3つの分の合計 = これからの受け取った額", sum(F["future"].values()), Lx["future"]["received"], tol=0.01)
        close(f"(m) {tag}: 現在までの個人が払う分は、年ごとの割合で分けた額(受給権を含まない)", F["present"]["individual"], fd["individual"]["total"], tol=0)
        close(f"(m) {tag}: 現在までの3つの分の合計 = 生涯の表の、現在までの受け取った額", sum(F["present"].values()), Lx["present"]["received"], tol=0.01)
        for part, paid in (("present", Lx["present"]["paid"]), ("future", Lx["future"]["paid"]), ("total", Lx["total"]["paid"])):
            close(f"(m) {tag}: 個人が払う分だけを受け取った額とした場合の差({part})", F["individualOnly"][part]["balance"], paid - F[part]["individual"], tol=0.01)
            close(f"(m) {tag}: 同、受け取った額({part})", F["individualOnly"][part]["received"], F[part]["individual"], tol=0)
        close(f"(m) {tag}: 生涯 = 現在まで + これから", F["individualOnly"]["total"]["balance"], F["individualOnly"]["present"]["balance"] + F["individualOnly"]["future"]["balance"], tol=0.01)
    close("(m) 本人: 現在までの差は、累計の「個人が払う分だけを受け取った額とした場合の収支」と同じ", L["funding"]["individualOnly"]["present"]["balance"], res["funding"]["individualOnly"]["balance"]["total"], tol=0.01)
    close("(m) 年金の受給権を入れた場合: 生涯の差は、入れない場合と同じ", Lr["funding"]["individualOnly"]["total"]["balance"], L["funding"]["individualOnly"]["total"]["balance"], tol=0.01)
    close("(m) 年金の受給権を入れた場合: 累計の側の差は、受給権の分だけ小さい", rr["funding"]["individualOnly"]["balance"]["total"], res["funding"]["individualOnly"]["balance"]["total"] - rights, tol=0.01)

    # --- (l) 画面 ---
    script = """
      const life = process.argv[3] === "life";
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history"].concat(life ? ["lifetime"] : [], ["calc", "app"])) require(process.argv[1] + "/site/" + f + ".js");
      const A = globalThis.NCApp, NC = globalThis.NC, input = JSON.parse(process.argv[2]);
      const res = NC.compute(input), html = A.render(res, A.peerOf(input, res), input, []);
      console.log(JSON.stringify({ bad: /NaN|undefined|Infinity/.test(html), card: html.includes('id="sec-lifetime"'), toc: html.includes('href="#sec-lifetime"'),
        summary: html.includes('class="sumtable three"'), sentence: html.includes("現在の制度が続くと仮定し、各年の額に"),
        n: Number((html.match(/data-chart="ages"[^>]*data-n="(\\d+)"/) || [])[1]), nowline: (html.match(/class="nowline"/g) || []).length,
        future: (html.match(/<rect class="(paid|recv) fut"/g) || []).length, dotted: html.includes('class="cum fut"'), yearly: html.includes('data-k="yearly/lifetime"'),
        funding: [html.includes("差(受け取った額を、個人の税と保険料で賄われた分に限った場合)"), (html.match(/<h4>個人が払う税と保険料で賄われた分だけを、受け取った額とした場合<\\/h4>/g) || []).length] }));
    """
    def screen(inp, life):
        return json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(dict(inp, options={})), "life" if life else "none"], capture_output=True, text=True, check=True).stdout)
    same_value("(l) 画面: 要約の行と文、「これからの年の見込み」の欄、目次、図2(106年分、現在の線、これからの棒64本、点線)、年齢ごとの明細、財源で分けた場合の生涯の行と表",
               screen(base, True), dict(bad=False, card=True, toc=True, summary=True, sentence=True, n=106, nowline=1, future=64, dotted=True, yearly=True, funding=[True, 2]))
    same_value("(l) 画面: 生命表を読み込まない環境では、欄も行も出さず、図2は現在までの42年分",
               screen(base, False), dict(bad=False, card=False, toc=False, summary=False, sentence=False, n=42, nowline=0, future=0, dotted=False, yearly=False, funding=[False, 1]))
    out = screen(dict(birthYear=1921, education="中学", school=SCHOOL_PUBLIC, university="private", work="none", filed=True), True)
    same_value("(l) 画面: 105歳の人は、欄に「計算していない」と出し、図2は現在までの106年分", [out["bad"], out["card"], out["n"], out["future"]], [False, True, 106, 0])


# ---------- 扶養していた配偶者(docs/method.md の 3.10) ----------
def check_spouse():
    print("例17: 扶養していた配偶者(3.10)")
    PB = P["pension_benefit"]
    central = PUB["central"]["common_cost_per_capita_yen"]
    tokyo = PUB["local"]["by_pref"]["13000"]["common_cost_per_capita_yen"]
    full_basic = PB["basic_full_monthly_yen"] * 12
    base = dict(birthYear=1985, education="大学", school=SCHOOL_PUBLIC, university="private", work="employee", income=6000000,
                industry="104", size="26", filed=True, places=[dict(fromAge=0, pref="13000", muni=None)])
    sp = dict(dependent=True, fromAge=30)
    plain = run(base)

    # --- (a) 入力がない場合と、割合だけを選んだ場合: 結果が変わらない ---
    for name, more in (("配偶者の入力がなく、割合が全部", dict(options=dict(spouseShare=1))), ("扶養していない(dependent が false)", dict(spouse=dict(dependent=False, fromAge=30))),
                       ("「何歳から」がない", dict(spouse=dict(dependent=True), options=dict(spouseShare=1)))):
        r = run(dict(base, **more))
        r["options"]["spouseShare"] = 0
        same_value(f"(a) {name}: 結果のすべての項目が、入力がない場合と同じ", r, plain)
    same_value("(a) 入力がない場合: 配偶者の値は null", plain["spouse"], None)

    # --- (b) 30歳から扶養、割合0: 本人の欄は変わらず、配偶者の欄にだけ額が出る ---
    r0 = run(dict(base, spouse=sp))
    S = r0["spouse"]
    pub = ("national", "local", "social")
    same_value("(b) 割合0: 本人の受け取った額は、項目も額も変わらない", [r0["books"][k]["received"] for k in pub], [plain["books"][k]["received"] for k in pub])
    changed = sorted(label for k in pub for label, v in r0["books"][k]["paid"].items() if v != plain["books"][k]["paid"].get(label))
    same_value("(b) 割合0: 渡した額のうち変わる項目は、所得税、住民税、消費税だけ(配偶者控除の分)", changed, sorted(["所得税", "住民税", "消費税(国の分)", "消費税(地方の分)"]))
    same_value("(b) 割合0: 勤め先の額は変わらない", r0["totals"]["work"], plain["totals"]["work"])
    same_value("(b) 扶養していた期間(30歳から41歳までの12年)", [S["fromAge"], S["toAge"], S["years"], S["continues"]], [30, 41, 12, True])
    close("(b) 配偶者の分: 国の個人に切り分けられない支出(12年分)", S["items"]["国の個人に切り分けられない支出"]["total"], central * 12, tol=0.01)
    close("(b) 配偶者の分: 自治体の個人に切り分けられない支出(東京都、12年分)", S["items"]["自治体の個人に切り分けられない支出"]["total"], tokyo * 12, tol=0.01)
    close("(b) 配偶者の分: 医療の給付(30〜41歳の平均額)", S["items"]["医療の給付"]["total"], sum(lt_med(a) for a in range(30, 42)), tol=0.01)
    close("(b) 配偶者の分: 医療の給付(直近1年)", S["items"]["医療の給付"]["latest"], lt_med(41), tol=0.01)
    same_value("(b) 配偶者の分の項目(年金の受給権を入れない場合)", sorted(S["items"]), sorted(["国の個人に切り分けられない支出", "自治体の個人に切り分けられない支出", "医療の給付"]))
    close("(b) 第3号被保険者の期間(月)", S["pension"]["months"], 144, tol=0)
    close("(b) その期間の分の基礎年金(年額)", S["pension"]["annual"], full_basic * 144 / 480, tol=0.01)
    close("(b) 配偶者控除を引いた年の数", S["deduction"]["years"], 12, tol=0)

    # --- (c) 割合1と0.5: 本人の受け取った額に、割合をかけた額が入る ---
    total_items = sum(v["total"] for v in S["items"].values())
    for share in (1, 0.5):
        r = run(dict(base, spouse=sp, options=dict(spouseShare=share)))
        close(f"(c) 割合{share}: 公的部門の収支(累計)の、割合0の場合との差 = −配偶者の分 × 割合", r["publicBalance"]["total"] - r0["publicBalance"]["total"], -total_items * share, tol=0.01)
        close(f"(c) 割合{share}: 「配偶者の分: 医療の給付」", r["books"]["social"]["received"]["配偶者の分: 医療の給付"]["total"], sum(lt_med(a) for a in range(30, 42)) * share, tol=0.01)
        close(f"(c) 割合{share}: 「配偶者の分: 国の個人に切り分けられない支出」", r["books"]["national"]["received"]["配偶者の分: 国の個人に切り分けられない支出"]["total"], central * 12 * share, tol=0.01)
        close(f"(c) 割合{share}: 渡した額は、割合0の場合と同じ(配偶者控除は割合によらない)", sum(r["totals"][k]["paid"]["total"] for k in ("national", "local", "social")),
              sum(r0["totals"][k]["paid"]["total"] for k in ("national", "local", "social")), tol=0)
        close(f"(c) 割合{share}: 29歳の年に配偶者の分がない(項目の数)", sum(1 for k in ("national", "local", "social") for label in r["byAge"][29][k]["received"] if label.startswith("配偶者の分")), 0, tol=0)
        same_value(f"(c) 割合{share}: 配偶者の欄の額(割合をかける前)は同じ", r["spouse"]["items"], S["items"])

    # --- (d) 年金の受給権を受け取りに入れた場合: 第3号被保険者の期間の分の基礎年金 ---
    rr = run(dict(base, spouse=sp, options=dict(spouseShare=1, pensionRights=True)))
    want = full_basic * 12 / 480 * PB["receiving_years"] * 12
    close("(d) 配偶者の分: 年金の受給権(基礎年金の分。12年分)", rr["books"]["social"]["received"]["配偶者の分: 年金の受給権(基礎年金の分)"]["total"], want, tol=0.01)
    rights = sum(v["total"] for k, v in rr["books"]["social"]["received"].items() if "年金の受給権" in k)
    close("(d) 受け取った額の財源: 配偶者の分の受給権も、財源で分けない額に入る", rr["funding"]["notSplit"]["total"], rights, tol=0.01)
    close("(d) 生涯の収支で除く受給権の額", rr["lifetime"]["rightsExcluded"], rights, tol=0.01)
    r_in = run(dict(base, birthYear=1956, spouse=sp, pension=dict(annual=1800000, startAge=65), options=dict(spouseShare=1, pensionRights=True)))
    close("(d) 年金の受給額を入力した人: 配偶者の分の受給権も計上しない(項目の数)", sum(1 for k in r_in["books"]["social"]["received"] if "受給権" in k), 0, tol=0)

    # --- (e) 個人に切り分けられない支出の配り方 ---
    alloc = json.loads((ROOT / "data/allocation.json").read_text())
    all_share = round(sum(f["shared_share"] for f in alloc["functions"]["items"] if f["target"] == "全員"), 6)
    ri = run(dict(base, spouse=sp, options=dict(commonAlloc="income")))["spouse"]["items"]
    same_value("(e) すべて所得に比例させる場合: 配偶者の個人に切り分けられない支出は0(項目がない)", sorted(ri), ["医療の給付"])
    rm = run(dict(base, spouse=sp, options=dict(commonAlloc="mixed")))["spouse"]["items"]
    close("(e) 全員のための支出だけ所得に比例させる場合: 国の分 × (1 − 全員のための支出の割合)", rm["国の個人に切り分けられない支出"]["total"], central * 12 * (1 - all_share), tol=0.01)

    # --- (f) 期間 ---
    rt = run(dict(base, spouse=dict(dependent=True, fromAge=30, toAge=35)))["spouse"]
    same_value("(f) 30歳から35歳まで: 6年分。これからの年には続かない", [rt["years"], rt["toAge"], rt["continues"], rt["pension"]["months"]], [6, 35, False, 72])
    rt = run(dict(base, spouse=dict(dependent=True, fromAge=50)))["spouse"]
    same_value("(f) 50歳から(現在は41歳): 現在までに当たる年がない", [rt["years"], rt["items"]], [0, {}])
    rt = run(dict(base, spouse=dict(dependent=True, fromAge=30, toAge=60)))
    same_value("(f) 30歳から60歳まで: 現在までは12年分。これからの年は60歳の年まで続く", [rt["spouse"]["years"], rt["spouse"]["continues"],
               "医療の給付" in rt["lifetime"]["spouse"]["items"]], [12, True, True])

    # --- (g) 自営業と、所得を申告していない場合: 第3号被保険者の期間にならない ---
    rs = run(dict(birthYear=1985, education="高校", school=SCHOOL_PUBLIC, university="private", work="self", valueAdded=4200000, filed=True, pref="13000", spouse=sp))["spouse"]
    same_value("(g) 自営業: 第3号被保険者の期間は0か月。医療の給付と個人に切り分けられない支出は計算する", [rs["pension"]["months"], rs["years"], len(rs["items"])], [0, 12, 3])
    rn = run(dict(base, filed=False, spouse=sp))["spouse"]
    close("(g) 所得を申告していない会社員: 第3号被保険者の期間は0か月", rn["pension"]["months"], 0, tol=0)
    rw = run(dict(base, birthYear=1960, spouse=dict(dependent=True, fromAge=30)))["spouse"]
    close("(g) 66歳の会社員(30歳から扶養): 第3号被保険者の期間は30〜59歳の360か月", rw["pension"]["months"], 360, tol=0)

    # --- (h) 配偶者控除。額は、出典の額(国税庁の確定申告の手引きとタックスアンサー No.1191、広島市と和歌山県のページ)を、ここに書く ---
    # [本人の合計所得金額の上限, 控除額]。70歳以上の配偶者(老人控除対象配偶者)は、別の額
    table = dict(income_tax=[[9000000, 380000], [9500000, 260000], [10000000, 130000], [None, 0]],
                 resident_tax=[[9000000, 330000], [9500000, 220000], [10000000, 110000], [None, 0]])
    elderly = dict(income_tax=[[9000000, 480000], [9500000, 320000], [10000000, 160000], [None, 0]],
                   resident_tax=[[9000000, 380000], [9500000, 260000], [10000000, 130000], [None, 0]])
    SD = P["spouse_deduction"]
    same_value("(h) data/params/2026.json の配偶者控除の表(70歳未満の配偶者)", [SD["income_tax"], SD["resident_tax"]], [table["income_tax"], table["resident_tax"]])
    same_value("(h) 同(70歳以上の配偶者)と、その年齢", [SD["elderly"]["income_tax"], SD["elderly"]["resident_tax"], SD["elderly_age"]], [elderly["income_tax"], elderly["resident_tax"], 70])
    pick = lambda rows, income: next(v for top, v in rows if top is None or income <= top)

    def with_deduction(salary, age):
        """直近1年の所得税と住民税。配偶者控除を引いた場合と、引かない場合。[所得税, 住民税, 引かない所得税, 引かない住民税, 給与所得]"""
        e = employee_expected(salary, age, 1)
        if salary <= 1800000: ded = salary * 0.4 - 100000
        elif salary <= 3600000: ded = salary * 0.3 + 80000
        elif salary <= 6600000: ded = salary * 0.2 + 440000
        elif salary <= 8500000: ded = salary * 0.1 + 1100000
        else: ded = 1950000
        income = max(0, salary - max(740000, ded))
        d_it, d_rt = pick(table["income_tax"], income), pick(table["resident_tax"], income)
        basic = next(a for top, a in P["income_tax"]["basic_deduction"] if top is None or income <= top)
        it = bracket(math.floor(max(0, income - e["employee"] - basic - d_it) / 1000) * 1000) * 1.021
        rt = max(0, max(0, income - e["employee"] - 430000) - d_rt) * 0.10 + 4000
        return it, rt, e["income_tax"], e["resident"], income

    # 年収ごとの給与所得: 600万円 → 436万円、1,090万円 → 895万円、1,095万円 → 900万円(段階の境目)、1,120万円 → 925万円、
    # 1,145万円 → 950万円(境目)、1,180万円 → 985万円、1,195万円 → 1,000万円(境目)、1,300万円 → 1,105万円
    for salary, d_it in ((6000000, 380000), (10900000, 380000), (10950000, 380000), (10950001, 260000), (11200000, 260000), (11450000, 260000),
                         (11800000, 130000), (11950000, 130000), (11950001, 0), (13000000, 0)):
        r = run(dict(base, income=salary, spouse=sp))
        it, rt, it0, rt0, income = with_deduction(salary, 41)
        tag = f"(h) 年収{salary:,}円"
        close(f"{tag}: 所得税の配偶者控除の額(給与所得{income:,.0f}円)", pick(table["income_tax"], income), d_it, tol=0)
        close(f"{tag}: 計算ツールが引いた控除の額(所得税の分)", r["spouse"]["deduction"]["latest"]["incomeTax"], d_it, tol=0)
        close(f"{tag}: 所得税(直近1年)", latest(r, "national", "paid", "所得税"), it)
        close(f"{tag}: 住民税(直近1年)", latest(r, "local", "paid", "住民税"), rt)
        close(f"{tag}: 配偶者控除で減った所得税(直近1年)", r["spouse"]["deduction"]["incomeTax"]["latest"], it0 - it)
        close(f"{tag}: 配偶者控除で減った住民税(直近1年)", r["spouse"]["deduction"]["residentTax"]["latest"], rt0 - rt)
        no = run(dict(base, income=salary))
        close(f"{tag}: 配偶者の入力がなければ、所得税は変わらない", latest(no, "national", "paid", "所得税"), it0)
        close(f"{tag}: 減った税の累計 = 配偶者の入力がない場合との、所得税と住民税の累計の差", r["spouse"]["deduction"]["incomeTax"]["total"] + r["spouse"]["deduction"]["residentTax"]["total"],
              sum(no["books"][k]["paid"][label]["total"] - r["books"][k]["paid"][label]["total"] for k, label in (("national", "所得税"), ("local", "住民税"))), tol=0.5)
    r = run(dict(base, spouse=sp))
    close("(h) 入力例: 住民税の配偶者控除で減った額(直近1年)= 33万円 × 10%", r["spouse"]["deduction"]["residentTax"]["latest"], 33000, tol=0.01)
    close("(h) 入力例: 29歳の年の所得税は、配偶者の入力がない場合と同じ", r["byAge"][29]["national"]["paid"]["所得税"], plain["byAge"][29]["national"]["paid"]["所得税"], tol=0)
    close("(h) 入力例: 30歳の年の所得税は、配偶者の入力がない場合より少ない(1 = 少ない)", int(r["byAge"][30]["national"]["paid"]["所得税"] < plain["byAge"][30]["national"]["paid"]["所得税"]), 1, tol=0)
    close("(h) 入力例: 社会保険に渡した額は変わらない", r["totals"]["social"]["paid"]["total"], plain["totals"]["social"]["paid"]["total"], tol=0)
    close("(h) 入力例: 森林環境税は変わらない", r["books"]["national"]["paid"]["森林環境税"]["total"], plain["books"]["national"]["paid"]["森林環境税"]["total"], tol=0)
    close("(h) 入力例: 税が減った分だけ手取りが増え、消費税が増える(増えた年の数)", sum(1 for a in range(30, 42) if r["byAge"][a]["national"]["paid"]["消費税(国の分)"] > plain["byAge"][a]["national"]["paid"]["消費税(国の分)"]), 12, tol=0)
    r_share1 = run(dict(base, spouse=sp, options=dict(spouseShare=1)))
    close("(h) 配偶者控除で減る税は、割合によらず同じ", r_share1["books"]["national"]["paid"]["所得税"]["total"], r["books"]["national"]["paid"]["所得税"]["total"], tol=0)
    rh = run(dict(base, spouse=sp, options=dict(history=True)))
    close("(h) その年の制度で計算する場合: 直近1年の減った税は同じ", rh["spouse"]["deduction"]["incomeTax"]["latest"] + rh["spouse"]["deduction"]["residentTax"]["latest"],
          r["spouse"]["deduction"]["incomeTax"]["latest"] + r["spouse"]["deduction"]["residentTax"]["latest"], tol=0.01)
    close("(h) その年の制度で計算する場合: 過去の年にも現在の表を当てる(引いた年の数)", rh["spouse"]["deduction"]["years"], 12, tol=0)
    # 70歳以上の年は、70歳以上の配偶者の額。年金300万円を受けて働いていない人(69歳と72歳)
    for birth, d_it, d_rt in ((1957, 380000, 330000), (1954, 480000, 380000)):
        age = 2026 - birth
        old = dict(birthYear=birth, education="高校", school=SCHOOL_PUBLIC, university="private", work="none", stopAge=65, lastIncome=4000000, filed=True,
                   pension=dict(annual=3000000, startAge=65), pref="13000", spouse=sp)
        ro = run(old)
        y = lt_pensioner_year(age, 3000000, central, tokyo, d_it, d_rt)
        y0 = lt_pensioner_year(age, 3000000, central, tokyo)
        close(f"(h) {age}歳、年金300万円: 所得税(控除{d_it // 10000}万円)", latest(ro, "national", "paid", "所得税"), y["income_tax"])
        close(f"(h) {age}歳、年金300万円: 住民税(控除{d_rt // 10000}万円)", latest(ro, "local", "paid", "住民税"), y["resident"])
        close(f"(h) {age}歳、年金300万円: 減った税(直近1年)", ro["spouse"]["deduction"]["incomeTax"]["latest"] + ro["spouse"]["deduction"]["residentTax"]["latest"],
              y0["income_tax"] + y0["resident"] - y["income_tax"] - y["resident"])
        same_value(f"(h) {age}歳: 70歳以上の配偶者の額を使ったか", ro["spouse"]["deduction"]["latest"]["elderly"], age >= 70)

    # --- (i) これからの年: 配偶者の分と、配偶者が受け取る基礎年金 ---
    r1 = run(dict(base, spouse=sp, options=dict(spouseShare=1)))
    L1, L0 = r1["lifetime"], r["lifetime"]  # 割合1と、割合0(どちらも配偶者控除は同じ)
    lx = lt_lx(None)
    months = 12 * 30  # 30歳から59歳までの30年
    sp_pension = full_basic * months / 480
    close("(i) 配偶者の基礎年金(これからの期間を足した年額)", L1["spouse"]["pension"]["annual"], sp_pension, tol=0.01)
    close("(i) 65歳の年の「配偶者の分: 年金」", L1["byAge"][65 - 42]["social"]["received"]["配偶者の分: 年金"], sp_pension, tol=0.01)
    close("(i) 64歳の年に配偶者の年金がない", L1["byAge"][64 - 42]["social"]["received"].get("配偶者の分: 年金", 0), 0, tol=0)
    ct_n, ct_l = lt_consumption(sp_pension)
    close("(i) 65歳の年の「配偶者の分: 消費税(国の分)」(配偶者の年金 × 消費の割合から)", L1["byAge"][65 - 42]["national"]["paid"]["配偶者の分: 消費税(国の分)"], ct_n, tol=0.01)
    close("(i) 65歳の年の「配偶者の分: 消費税(地方の分)」", L1["byAge"][65 - 42]["local"]["paid"]["配偶者の分: 消費税(地方の分)"], ct_l, tol=0.01)
    want_recv = want_paid = 0
    for a in range(42, 106):
        s = lx[a] / lx[41]
        want_recv += s * (central + tokyo + lt_med(a) + (sp_pension if a >= 65 else 0))
        want_paid += s * ((ct_n + ct_l) if a >= 65 else 0)
    close("(i) これから: 受け取った額の差(配偶者の分)", L1["future"]["received"] - L0["future"]["received"], want_recv)
    close("(i) これから: 渡した額の差(配偶者の年金にかかる消費税)", L1["future"]["paid"] - L0["future"]["paid"], want_paid)
    close("(i) これから: 配偶者の欄の額の合計(受け取った額)", sum(v["amount"] for v in L1["spouse"]["items"].values() if v["side"] == "received"), want_recv)
    # これからの年にも、扶養が続く年に配偶者控除を引く
    s50 = 6000000 * lt_wage("大学", 50) / lt_wage("大学", 41)
    it50, rt50 = with_deduction(s50, 50)[:2]
    close("(i) 50歳の年の所得税(配偶者控除を引く)", L0["byAge"][50 - 42]["national"]["paid"]["所得税"], it50)
    close("(i) 50歳の年の住民税(配偶者控除を引く)", L0["byAge"][50 - 42]["local"]["paid"]["住民税"], rt50)
    for a, d_it, d_rt in ((69, 380000, 330000), (72, 480000, 380000)):
        row = L0["byAge"][a - 42]
        y = lt_pensioner_year(a, row["pension"], central, tokyo, d_it, d_rt)
        close(f"(i) {a}歳の年の所得税(年金にかかる税から、控除{d_it // 10000}万円を引く)", row["national"]["paid"].get("所得税", 0), y["income_tax"])
        close(f"(i) {a}歳の年の住民税(控除{d_rt // 10000}万円)", row["local"]["paid"].get("住民税", 0), y["resident"])
    close("(i) これからの渡した額は、配偶者の入力がない場合より少ない(1 = 少ない)", int(L0["future"]["paid"] < plain["lifetime"]["future"]["paid"]), 1, tol=0)
    L5 = run(dict(base, spouse=dict(dependent=True, fromAge=30, toAge=35), options=dict(spouseShare=1)))["lifetime"]
    close("(i) 30〜35歳だけ扶養した場合: これからの年の配偶者の分は、65歳からの基礎年金(6年分)だけ", L5["byAge"][65 - 42]["social"]["received"]["配偶者の分: 年金"], full_basic * 72 / 480, tol=0.01)
    close("(i) 同: 50歳の年に配偶者の分がない(項目の数)", sum(1 for k in ("national", "local", "social") for label in L5["byAge"][50 - 42][k]["received"] if label.startswith("配偶者の分")), 0, tol=0)

    # --- (j) 画面 ---
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "lifetime", "calc", "app"]) require(process.argv[1] + "/site/" + f + ".js");
      const A = globalThis.NCApp, NC = globalThis.NC, show = (input) => { const res = NC.compute(input); return A.render(res, A.peerOf(input, res), input, []); };
      const base = JSON.parse(process.argv[2]), html = show(Object.assign({}, base, { spouse: { dependent: true, fromAge: 30 }, options: { spouseShare: 1 } })), plain = show(base);
      console.log(JSON.stringify({ bad: /NaN|undefined|Infinity/.test(html), card: html.includes('id="sec-spouse"'), toc: html.includes('href="#sec-spouse"'),
        note: html.includes("は、配偶者を扶養していた年のうち、本人に所得がある年(12年分)の、所得税と住民税の計算で、所得から引いた。"),
        saved: html.includes("配偶者控除で減った所得税(累計)") && html.includes("配偶者控除で減った住民税(累計)"),
        period: html.includes("本人が30歳の年から41歳の年(現在)まで(12年分)"), months: html.includes("<dd>144か月</dd>"),
        item: html.includes("配偶者の分: 医療の給付"), plain: [plain.includes('id="sec-spouse"'), plain.includes("配偶者の分: ")] }));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(dict(base, options={}))], capture_output=True, text=True, check=True).stdout)
    same_value("(j) 画面: 「配偶者」の欄、目次、配偶者控除を引いたことの文と減った税の行、期間、月数、内訳の項目が出る。入力がなければ出ない",
               out, dict(bad=False, card=True, toc=True, note=True, saved=True, period=True, months=True, item=True, plain=[False, False]))


# ---------- 多くの入力での、不変の関係と境界の点検 ----------
def check_invariants():
    """乱数の種を固定して作った入力で、結果のどの値も有限で、合計の関係が成り立つことを確かめる(docs/method.md の17章)。"""
    print("例18: 多くの入力での不変の関係、境界、単調性")
    script = r"""
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "lifetime", "calc", "app"]) require(process.argv[1] + "/site/" + f + ".js");
      const NC = globalThis.NC, D = globalThis.NC_DATA, A = globalThis.NCApp;
      if (!globalThis.NC_CONSUMPTION) throw new Error("年収の階級ごとの消費の割合を読み込んでいない");
      // 乱数(種を固定)
      let seed = 20270101;
      const R = () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
      const pick = (xs) => xs[Math.floor(R() * xs.length)], chance = (p) => R() < p;
      const AGES = [0, 17, 18, 19, 30, 41, 59, 60, 64, 65, 69, 70, 74, 75, 90, 104, 105, 106, 126];
      const INC = [0, 1, 1030000, 3000000, 6000000, 9500000, 20000000, 1e16];
      const PREFS = Object.keys(D.public.pref), EDU = Object.keys(NC.EDUCATION);
      function makeInput() {
        const age = pick(AGES), work = pick(["employee", "employee", "public", "self", "none"]);
        const x = { birthYear: D.year - age, education: pick(EDU), school: { elementary: pick(["public", "private"]), junior_high: "public", high: pick(["public", "private"]) },
          university: pick(["national", "private", "public"]), work, filed: chance(0.85), children: [], places: [{ fromAge: 0, pref: pick(PREFS), muni: null }],
          options: { commonAlloc: pick(["equal", "income", "mixed"]), pensionRights: chance(0.5), childrenShare: pick([0, 0.5, 1]), roadScope: pick(["municipal", "all"]), history: chance(0.5), spouseShare: pick([0, 0.5, 1]), consumption: pick(["income", "average"]) } };
        if (chance(0.3)) x.places.push({ fromAge: Math.min(age, 18), pref: pick(PREFS), muni: null, road: { metersPerPerson: pick([0.5, 50]), prefectural: 0.2, national: 0.1 } });
        if (work === "employee" || work === "public") x.income = pick(INC);
        if (work === "employee") { x.industry = "104"; x.size = "26"; }
        if (work === "self") x.valueAdded = pick(INC);
        if (work === "none") { if (chance(0.8)) x.stopAge = pick([0, 22, 60, 65, age, age + 1, age + 30, -5]); x.lastIncome = pick(INC); x.premiums = chance(0.3) ? 300000 : 0; }
        if (chance(0.4) && age >= 20) { x.children = [x.birthYear + 20, x.birthYear + 20, D.year - pick([0, 5, 17, 18, 19])]; if (chance(0.5)) x.childcareFromAge = pick([0, 3]); }
        if (chance(0.4)) x.incomeHistory = [{ age: pick([10, 25, age - 1, age, age + 1]), income: pick(INC) }, { age: 25, income: 3000000 }, { age: 30, income: -1 }, { age: "", income: "" }];
        if (chance(0.3)) x.pension = { annual: pick([1, 800000, 2400000]), startAge: pick([60, 65, 75, age + 1, 0]) };
        if (chance(0.5)) x.sex = pick(["male", "female"]);
        if (chance(0.5)) x.retireAge = pick([0, 60, 65, 70, 106, 200, age, age + 1, -3]);
        if (chance(0.5)) x.pensionAge = pick([60, 65, 75, 50, 90, age]);
        if (chance(0.5)) { x.spouse = { dependent: true, fromAge: pick([0, 25, 60, age, age + 10, ""]) }; if (chance(0.5)) x.spouse.toAge = pick([0, 20, 45, 70, age + 5]); }
        return x;
      }
      const bad = {}, hit = (k) => { bad[k] = (bad[k] || 0) + 1; };
      const close = (x, y) => Math.abs(x - y) <= 1e-6 * Math.max(1, Math.abs(x), Math.abs(y));
      const sum = (o) => Object.values(o).reduce((t, v) => t + v, 0);
      const walk = (v) => v === undefined || (typeof v === "number" && !Number.isFinite(v)) || (typeof v === "string" && /NaN|Infinity|undefined/.test(v))
        || (v !== null && typeof v === "object" && Object.values(v).some(walk));
      const PUB = ["national", "local", "social"];
      function check(input, res) {
        if (walk(res)) hit("有限でない値");
        for (const k of NC.LEDGERS) {
          const t = res.totals[k];
          if (!close(t.balance.total, t.paid.total - t.received.total)) hit("収支");
          for (const s of ["paid", "received"]) for (const [label, v] of Object.entries(res.books[k][s])) {
            if (!close(v.total, res.byAge.reduce((x, r) => x + (r[k][s][label] || 0), 0))) hit("年齢ごとの和");
            if (!label.includes("差し引き") && (v.total < -1e-6 || res.byAge.some((r) => (r[k][s][label] || 0) < -1e-6))) hit("負の項目");
          }
        }
        if (!close(res.publicBalance.total, PUB.reduce((x, k) => x + res.totals[k].balance.total, 0))) hit("公的部門の合計");
        const fd = res.funding, lf = res.lifetime;
        if (!close(fd.items.reduce((x, f) => x + f.total, 0), fd.split.total) || !close(fd.received.total, fd.split.total + fd.notSplit.total)) hit("財源の和");
        for (const s of ["paid", "received", "balance"]) if (!close(lf.total[s], lf.present[s] + lf.future[s])) hit("生涯 = 現在まで + これから");
        let prev = 1;
        const f = { paid: 0, received: 0 };
        for (const r of lf.byAge) {
          if (!(r.survival >= 0 && r.survival <= 1 && r.survival <= prev + 1e-12)) hit("生存の割合");
          prev = r.survival;
          for (const k of PUB) for (const s of ["paid", "received"]) {
            f[s] += sum(r[k][s]) * r.survival;
            if (Object.entries(r[k][s]).some(([label, v]) => v < -1e-6 && !label.includes("差し引き"))) hit("これからの年の負の項目");
          }
        }
        if (!close(f.paid, lf.future.paid) || !close(f.received, lf.future.received)) hit("これからの年の和");
        if (lf.byAge.length !== Math.max(0, lf.lastAge - Math.max(res.age, -1))) hit("これからの年の数");
        if (input.work === "none" && lf.byAge.some((r) => r.base > 0)) hit("働いていない人の、これからの年の年収");
        if (lf.lastWorkAge !== lf.byAge.reduce((t, r) => (r.base > 0 ? r.age : t), null)) hit("働く最後の年齢");
        if (lf.funding && !close(lf.funding.future.individual + lf.funding.future.borrowed + lf.funding.future.otherPayers, lf.future.received)) hit("これからの財源の和");
      }
      let n = 0, screens = 0;
      for (let i = 0; i < 400; i++) {
        const input = makeInput();
        let res;
        try { res = NC.compute(JSON.parse(JSON.stringify(input))); check(input, res); n++; } catch (e) { hit("例外: " + String(e).slice(0, 80)); continue; }
        if (i % 8 === 0) {
          try {
            const peer = A.peerOf(input, res); check(NC.peerInput(input), peer);
            const html = A.render(res, peer, input, []);
            if (/NaN|undefined|Infinity|∞/.test(html)) hit("画面の数でない値");
            screens++;
          } catch (e) { hit("画面の例外: " + String(e).slice(0, 80)); }
        }
      }
      console.log(JSON.stringify({ n, screens, bad }));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT)], capture_output=True, text=True, check=True).stdout)
    same_value("(a) 400件の入力(年齢0〜126歳、年収0円〜1京円、選べる仮定の組み合わせ、配偶者、過去の年収、これからの年の入力)で、例外がなく、"
               "有限でない値、合計の関係の不一致、負の項目がない。50件は画面も作る", out, dict(n=400, screens=50, bad={}))

    base = dict(birthYear=1985, education="大学", school=SCHOOL_PUBLIC, university="private", work="employee", income=6000000,
                industry="104", size="26", filed=True, places=[dict(fromAge=0, pref="13000", muni=None)])
    # --- (b) 働いていない人で、働くのをやめた年齢が現在の年齢より後の入力: これからの年に年収を出さない ---
    none = dict(birthYear=1976, education="大学", school=SCHOOL_PUBLIC, university="private", work="none", lastIncome=5000000, filed=True)
    late, next_year = run(dict(none, stopAge=80))["lifetime"], run(dict(none, stopAge=51))["lifetime"]
    same_value("(b) 50歳の働いていない人、やめた年齢80歳: これからの年に年収がある年の数と、働く最後の年齢",
               [sum(1 for r in late["byAge"] if r["base"] > 0), late["lastWorkAge"]], [0, None])
    close("(b) 同: これからの渡した額は、やめた年齢を51歳とした場合と同じ", late["future"]["paid"], next_year["future"]["paid"], tol=0.01)
    close("(b) 同: 年金の年額も同じ", late["pension"]["annual"], next_year["pension"]["annual"], tol=0.01)
    # --- (c) これからの年に働く最後の年齢 ---
    same_value("(c) やめる年齢200歳: 働く最後の年齢は、計算の最後の105歳", run(dict(base, retireAge=200))["lifetime"]["lastWorkAge"], 105)
    same_value("(c) 10歳の人で、やめる年齢15歳(働き始める22歳より前): 働く年がない", run(dict(base, birthYear=2016, retireAge=15))["lifetime"]["lastWorkAge"], None)
    same_value("(c) 年収0円の会社員: 働く年がない", run(dict(base, income=0))["lifetime"]["lastWorkAge"], None)
    same_value("(c) 10歳の人: 22歳の年から64歳の年まで働く", [run(dict(base, birthYear=2016))["lifetime"][k] for k in ("startWorkAge", "lastWorkAge")], [22, 64])

    # --- (d) 単調性 ---
    def paid(r):
        return [sum(r["totals"][k]["paid"]["total"] for k in ("national", "local", "social")), r["lifetime"]["future"]["paid"], r["lifetime"]["pension"]["annual"]]
    for tag, more in (("41歳の会社員", {}), ("60歳の公務員", dict(birthYear=1966, work="public")), ("41歳の自営業", dict(work="self")),
                      ("41歳の会社員、消費の割合が全員同じ値", dict(options=dict(consumption="average")))):
        rows = [paid(run(dict(base, **more, **({"valueAdded": v} if more.get("work") == "self" else {"income": v}))))
                for v in (1, 1030000, 3000000, 6000000, 9000000, 9500000, 10000000, 13976000, 14588000, 20000000, 100000000)]
        same_value(f"(d) {tag}: 年収を上げると、渡した額(累計)、これからの渡した額、年金の年額が減らない",
                   all(b[i] >= a[i] - 0.5 for a, b in zip(rows, rows[1:]) for i in range(3)), True)
    annual = [run(dict(base, pensionAge=a))["lifetime"]["pension"]["annual"] for a in (60, 62, 65, 68, 70, 75)]
    same_value("(d) 年金を受け取り始める年齢を60、62、65、68、70、75歳と遅らせると、年額が増える", all(b > a for a, b in zip(annual, annual[1:])), True)
    close("(d) 同: 75歳の年額 ÷ 65歳の年額 = 1.84", annual[5] / annual[2] * 1000, 1840, tol=0.001)
    close("(d) 同: 60歳の年額 ÷ 65歳の年額 = 0.76", annual[0] / annual[2] * 1000, 760, tol=0.001)
    future = [run(dict(base, retireAge=a))["lifetime"]["future"]["paid"] for a in (55, 60, 65, 70, 75, 80)]
    same_value("(d) 仕事をやめる年齢を55歳から80歳まで遅らせると、これからの渡した額が増える(年収600万円)", all(b > a for a, b in zip(future, future[1:])), True)
    shares = [run(dict(base, spouse=dict(dependent=True, fromAge=30), options=dict(spouseShare=s))) for s in (0, 0.5, 1)]
    recv = [sum(r["totals"][k]["received"]["total"] for k in ("national", "local", "social")) for r in shares]
    same_value("(d) 配偶者の分を入れる割合を上げると、受け取った額(累計と生涯)が増える",
               [recv[0] < recv[1] < recv[2], shares[0]["lifetime"]["total"]["received"] < shares[1]["lifetime"]["total"]["received"] < shares[2]["lifetime"]["total"]["received"]], [True, True])
    # 65〜74歳の会社員は、年収が1円でもあれば勤め先の健康保険に入っているとして計算する(7.1)。年収0円の年は、国民健康保険の均等割を計上する。
    # このため、年収0円と1円の間では、渡した額が下がる
    old0, old1 = (run(dict(base, birthYear=1957, income=v)) for v in (0, 1))
    same_value("(d) 69歳の会社員: 年収0円の年は国民健康保険を計上し、年収1円の年は計上しない(7.1 の規則どおり)",
               [any(k.startswith("国民健康保険") for k in r["books"]["social"]["paid"] if r["books"]["social"]["paid"][k]["latest"] > 0) for r in (old0, old1)], [True, False])

    # --- (e) 画面: 並びの順、表の単位、要約の表が横に送れる枠に入っている ---
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "lifetime", "calc", "app"]) require(process.argv[1] + "/site/" + f + ".js");
      const A = globalThis.NCApp, NC = globalThis.NC, show = (input) => { const res = NC.compute(input); return A.render(res, A.peerOf(input, res), input, []); };
      const base = JSON.parse(process.argv[2]);
      const html = show(Object.assign({}, base, { children: [2015], spouse: { dependent: true, fromAge: 30 } }));
      const ids = ["sec-summary", "sec-figures", "sec-ledgers", "sec-lifetime", "sec-funding", "sec-dest", "sec-common", "sec-scenario", "sec-children", "sec-spouse", "sec-notes"];
      const order = (mark) => { const at = ids.map((id) => html.indexOf(mark(id))); return at.every((x, i) => x >= 0 && (i === 0 || x > at[i - 1])); };
      const none = show({ birthYear: 1976, education: "大学", school: base.school, university: "private", work: "none", stopAge: 80, lastIncome: 5000000, filed: true, options: {} });
      const big = show(Object.assign({}, base, { income: 1e16 }));
      console.log(JSON.stringify({ cards: order((id) => `id="${id}"`), toc: order((id) => `href="#${id}"`),
        summary: html.includes('<div class="scroll"><table class="sumtable three">'), unit: (html.match(/<caption>単位は万円。/g) || []).length,
        facts: html.includes("受け取った額のほうが多い年(0歳の年から現在までの42年のうち)"), group: (html.match(/<tr class="group">/g) || []).length,
        none: none.includes("働いていない(これからも働かないとする)"), bad: /NaN|undefined|Infinity|∞/.test(html + none + big) }));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(dict(base, options={}))], capture_output=True, text=True, check=True).stdout)
    same_value("(e) 画面: 欄の並びと目次が、要約、図、所属先ごと、これから、財源、行き先、内訳、仮定、子ども、配偶者、前提の順。要約の表は横に送れる枠の中。"
               "単位を表の上に書いた表が4つ(要約、生涯、財源で分けた場合、配偶者)。図2の下は項目と数字の行。表の中の見出しの行が4つ",
               out, dict(cards=True, toc=True, summary=True, unit=4, facts=True, group=4, none=True, bad=False))


# ---------- 消費の割合(docs/method.md の 5.3) ----------
def check_consumption():
    """年収の階級ごとの消費の割合。値は data/consumption.json から読み、site/consumption.js と site/calc.js を通さずに計算し直す。"""
    print("例19: 消費の割合(5.3)。年収の階級ごとの値と、全員同じ値")
    base_p = PUB["consumption_propensity"]["value"]
    # --- (a) 値の写し ---
    same_value("(a) data/params/2026.json の支出の割合は、家計調査の平均(data/consumption.json の base.shares)と同じで、合計が1",
               [P["consumption_tax"]["assumed_spending_shares"], round(sum(P["consumption_tax"]["assumed_spending_shares"].values()), 9)],
               [CONS["base"]["shares"], 1.0])
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "lifetime", "calc"]) require(process.argv[1] + "/site/" + f + ".js");
      const NC = globalThis.NC, C = globalThis.NC_CONSUMPTION, S = C.series[C.rule.default];
      const xs = JSON.parse(process.argv[2]);
      console.log(JSON.stringify({ series: C.rule.default, retiredKey: C.rule.retired, exclude: C.rule.exclude.map((e) => [e.series, e.x_man]), x: S.x_man, ratio: S.ratio, standard: S.standard, reduced: S.reduced,
        rules: xs.map((x) => { const r = NC.consumptionRule("income", x, false); return [r.kind, r.propensity, r.standard, r.reduced]; }),
        retired: (() => { const r = NC.consumptionRule("income", 0, true); return [r.kind, r.propensity, r.standard, r.reduced]; })(),
        retiredWithIncome: NC.consumptionRule("income", 5000000, true).kind,
        average: (() => { const r = NC.consumptionRule("average", 6000000, false); return [r.kind, r.propensity, r.standard, r.reduced]; })(),
        none: (() => { const r = NC.consumptionRule("income", 0, false); return [r.kind, r.propensity, r.standard, r.reduced]; })(),
        line: [NC.interpolate([1, 3], [10, 30], 0), NC.interpolate([1, 3], [10, 30], 1), NC.interpolate([1, 3], [10, 30], 2), NC.interpolate([1, 3], [10, 30], 3), NC.interpolate([1, 3], [10, 30], 9)] }));
    """
    # 点の上(163.8万円、552万円、2,205.2万円)、点の間(200万円、600万円、1,428.2万円)、端の外(1円、外した階級の34.4万円、100万円、3,000万円、1京円)
    xs = [1638000, 5520000, 22052000, 2000000, 6000000, 14282000, 1, 344000, 1000000, 30000000, 1e16]
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(xs)], capture_output=True, text=True, check=True).stdout)
    same_value("(a) 使う系列と、年金の年に使う区分", [out["series"], out["retiredKey"]], [CONS["rule"]["series"], CONS["rule"]["retired"]])
    same_value("(a) site/consumption.js の系列(年収、比、標準税率と軽減税率の対象の割合)は、data/consumption.json の階級を年収の順に並べた値と同じ",
               [out["x"], out["ratio"], out["standard"], out["reduced"]],
               [[c["x_man"] for c in CONS_HEAD_ALL], [c["ratio"] for c in CONS_HEAD_ALL], [c["shares"]["standard"] for c in CONS_HEAD_ALL], [c["shares"]["reduced"] for c in CONS_HEAD_ALL]])
    same_value("(a) 補う点から外す階級は、世帯主の定期収入階級別の最も低い階級(34.4万円)の1つで、site/consumption.js の規則にも同じ階級がある",
               [CONS_EXCLUDE, [e["x_man"] for e in CONS["rule"]["exclude"]], out["exclude"], len(CONS_HEAD), CONS_HEAD[0]["x_man"]],
               [["0～99,999円"], [34.4], [["futari_kinro_head", 34.4]], len(CONS_HEAD_ALL) - 1, 163.8])
    same_value("(a) 直線で補う関数: 端より下、点の上、点の間、点の上、端より上", out["line"], [10, 10, 20, 30, 30])
    # --- (b) 補い方 ---
    for x, (kind, propensity, standard, reduced) in zip(xs, out["rules"]):
        want = cons_rule(x)
        ok = kind == "income" and all(abs(g - w) < 1e-12 for g, w in zip((propensity, standard, reduced), want))
        print(f"  {'一致' if ok else '不一致'} (b) 年収{x:,.0f}円: 消費の割合 {propensity:.6f}、標準税率の対象 {standard:.6f}、軽減税率の対象 {reduced:.6f} / 検算 {want[0]:.6f}、{want[1]:.6f}、{want[2]:.6f}")
        if not ok:
            failures.append(f"消費の割合: 年収{x}")
    lo, hi = CONS_HEAD[0], CONS_HEAD[-1]
    close("(b) 点の上(552万円): 消費の割合 × 1,000,000 は、全員同じ値 × その階級の比", out["rules"][1][1] * 1e6, base_p * next(c["ratio"] for c in CONS_HEAD if c["x_man"] == 552) * 1e6, tol=1e-6)
    close("(b) 点の間(1,428.2万円は、1,397.6万円と1,458.8万円の中央): 2つの階級の比の平均", out["rules"][5][1] * 1e6,
          base_p * (CONS_HEAD[-3]["ratio"] + CONS_HEAD[-2]["ratio"]) / 2 * 1e6, tol=1e-6)
    close("(b) 端の外(1円、34.4万円、100万円): 外した階級を除いた、最も低い階級(163.8万円)の値で固定", sum(out["rules"][k][1] for k in (6, 7, 8)) / 3 * 1e6, base_p * lo["ratio"] * 1e6, tol=1e-6)
    close("(b) 同: 163.8万円の階級の比 × 10,000", lo["ratio"] * 1e4, 13460, tol=0)
    close("(b) 端の外(3,000万円と1京円): 最も高い階級の値で固定", (out["rules"][9][1] + out["rules"][10][1]) / 2 * 1e6, base_p * hi["ratio"] * 1e6, tol=1e-6)
    same_value("(b) 補った割合は、標準税率の対象 + 軽減税率の対象 が1以下で、どちらも0以上",
               all(0 <= s and 0 <= r and s + r <= 1 for _, _, s, r in out["rules"]), True)
    same_value("(b) 給与がなく年金を受け取っている年: 世帯主が65歳以上の無職世帯の比と、無職世帯の割合。年収を渡しても同じ",
               [out["retired"], out["retiredWithIncome"]], [["retired", base_p * CONS_RETIRED, CONS_RETIRED_SHARES["standard"], CONS_RETIRED_SHARES["reduced"]], "retired"])
    same_value("(b) 全員同じ値: 比は1、割合は家計調査の平均", out["average"], ["average", base_p, CONS_AVERAGE_SHARES["standard"], CONS_AVERAGE_SHARES["reduced"]])
    same_value("(b) 給与も年金もない年: 全員同じ値", out["none"], ["average", base_p, CONS_AVERAGE_SHARES["standard"], CONS_AVERAGE_SHARES["reduced"]])

    # --- (c) 会社員の直近1年(年収300万円、600万円、1,200万円、3,000万円)。2つの選択肢 ---
    share = LAB["industries"]["104"]["by_size"]["26"]["share"]
    base = dict(birthYear=1985, education="大学", school=SCHOOL_PUBLIC, university="private", work="employee",
                industry="104", size="26", filed=True, places=[dict(fromAge=0, pref="13000", muni=None)])
    ct = lambda r: (latest(r, "national", "paid", "消費税(国の分)"), latest(r, "local", "paid", "消費税(地方の分)"))
    results = {}
    for income in (3000000, 6000000, 12000000, 30000000):
        for mode in ("average", "income"):
            r = results[(income, mode)] = run(dict(base, income=income, options=dict(consumption=mode)))
            e = employee_expected(income, 41, share, mode)
            close(f"(c) 年収{income // 10000:,}万円、{mode}: 消費税(国の分)", ct(r)[0], e["ct_national"], tol=0.01)
            close(f"(c) 年収{income // 10000:,}万円、{mode}: 消費税(地方の分)", ct(r)[1], e["ct_local"], tol=0.01)
            u = r["consumption"]["latest"]
            close(f"(c) 同: 結果に返す消費の割合 × 手取り = 消費の額", u["spending"], e["disposable"] * cons_rule(income, mode=mode)[0], tol=0.01)
            same_value(f"(c) 同: 使った規則の種類と、選んだ値", [u["kind"], r["consumption"]["mode"], r["options"]["consumption"]], [mode, mode, mode])
    r6 = results[(6000000, "income")]
    same_value("(c) 選択肢を指定しない場合は、年収の階級ごとの値", run(dict(base, income=6000000))["books"], r6["books"])
    same_value("(c) 選択肢にほかの値を入れた場合は、全員同じ値", run(dict(base, income=6000000, options=dict(consumption="x")))["books"], results[(6000000, "average")]["books"])
    same_value("(c) 選択肢で変わる項目は、消費税(国の分、地方の分)だけ",
               sorted({f"{k}/{s}/{label}" for k in ("work", "national", "local", "social") for s in ("paid", "received")
                       for label in r6["books"][k][s] if r6["books"][k][s][label] != results[(6000000, "average")]["books"][k][s][label]}),
               ["local/paid/消費税(地方の分)", "national/paid/消費税(国の分)"])
    same_value("(c) 年収の階級ごとの値では、年収300万円の消費税(累計)は全員同じ値より多く、1,200万円と3,000万円では少ない",
               [sum(results[(i, "income")]["books"][k]["paid"][f"消費税({n})"]["total"] for k, n in (("national", "国の分"), ("local", "地方の分")))
                > sum(results[(i, "average")]["books"][k]["paid"][f"消費税({n})"]["total"] for k, n in (("national", "国の分"), ("local", "地方の分")))
                for i in (3000000, 12000000, 30000000)], [True, False, False])
    # 年ごとの額: 各年の年収(今の賃金の水準の額)の位置の値を使う
    w = WAGE["annual_income_yen"]["大学"]
    grp = lambda a: next(n for n in w if (0 if n.startswith("～") else int(n[:2])) <= a <= (19 if n.startswith("～") else 999 if n.endswith("歳～") else int(n[3:5])))
    for a in (22, 30, 40):
        salary = 6000000 * w[grp(a)] / w[grp(41)]
        e = employee_expected(salary, a, share)
        close(f"(c) 年収600万円の人の{a}歳の年(年収{salary:,.0f}円): 消費税(国の分)", r6["byAge"][a]["national"]["paid"]["消費税(国の分)"], e["ct_national"], tol=0.01)

    # --- (d) 年金の年、自営業、働いていて年金も受け取っている年、給与も年金もない年 ---
    central = PUB["central"]["common_cost_per_capita_yen"]
    tokyo = PUB["local"]["by_pref"]["13000"]["common_cost_per_capita_yen"]
    old = dict(birthYear=1950, education="高校", school=SCHOOL_PUBLIC, university="private", work="none", stopAge=65, lastIncome=5000000, filed=True,
               pension=dict(annual=2000000, startAge=65), places=[dict(fromAge=0, pref="13000", muni=None)])
    for mode in ("average", "income"):
        r = run(dict(old, options=dict(consumption=mode)))
        y = lt_pensioner_year(76, 2000000, central, tokyo, mode=mode)
        close(f"(d) 76歳、年金200万円、{mode}: 消費税(国の分)", ct(r)[0], y["ct"][0], tol=0.01)
        close(f"(d) 同: 消費税(地方の分)", ct(r)[1], y["ct"][1], tol=0.01)
        same_value(f"(d) 同: 使った規則の種類", r["consumption"]["latest"]["kind"], "retired" if mode == "income" else "average")
        close(f"(d) 同: 70歳の年の消費税(国の分)", r["byAge"][70]["national"]["paid"]["消費税(国の分)"], lt_pensioner_year(70, 2000000, central, tokyo, mode=mode)["ct"][0], tol=0.01)
        e = employee_expected(5000000 * WAGE["annual_income_yen"]["高校"]["55～59歳"] / WAGE["annual_income_yen"]["高校"]["60～64歳"], 55, share, mode)
        close(f"(d) 同: 働いていた55歳の年の消費税(国の分)は、その年の年収の位置の値", r["byAge"][55]["national"]["paid"]["消費税(国の分)"], e["ct_national"], tol=0.01)
    both = run(dict(base, birthYear=1958, income=4000000, pension=dict(annual=1500000, startAge=65)))["consumption"]["latest"]
    same_value("(d) 68歳で年収400万円、年金150万円: 年収と年金の合計(550万円)の位置の値を使う", [both["kind"], both["xMan"], both["withPension"]], ["income", 550, True])
    close("(d) 同: 消費の割合 × 1,000,000", both["propensity"] * 1e6, cons_rule(5500000)[0] * 1e6, tol=1e-6)
    # 年金200万円の人が、年収0円、1円、100万円、300万円で働く場合(70歳)
    rows = []
    for income in (0, 1, 1000000, 3000000):
        inp = dict(base, birthYear=1956, pension=dict(annual=2000000, startAge=65), **(dict(income=income) if income else dict(work="none", stopAge=65, lastIncome=4000000)))
        u = run(inp)["consumption"]["latest"]
        want = cons_rule(income + 2000000, retired=income == 0)[0]
        close(f"(d) 70歳、年金200万円、年収{income:,}円: 消費の割合 × 1,000,000", u["propensity"] * 1e6, want * 1e6, tol=1e-6)
        rows.append(u["propensity"])
    same_value("(d) 同: 年収1円、100万円、300万円の順に、消費の割合が下がる。年収0円(無職世帯の値)は、年収1円より高い", [rows[1] > rows[2] > rows[3], rows[0] > rows[1]], [True, True])
    self_emp = run(dict(base, work="self", valueAdded=8000000))["consumption"]["latest"]
    same_value("(d) 自営業、付加価値800万円: 付加価値を年収の位置として使う", [self_emp["kind"], self_emp["xMan"], self_emp["withPension"]], ["income", 800, False])
    self_old = run(dict(base, birthYear=1956, work="self", valueAdded=0, pension=dict(annual=1200000, startAge=65)))["consumption"]["latest"]
    same_value("(d) 自営業で付加価値0円、年金120万円: 無職世帯の値", self_old["kind"], "retired")
    welfare = run(dict(birthYear=1980, education="高校", school=SCHOOL_PUBLIC, university="private", work="none", filed=True, welfare=dict(annual=1500000, startAge=40)))
    same_value("(d) 給与も年金もなく、生活保護だけがある人: 全員同じ値", welfare["consumption"]["latest"]["kind"], "average")
    close("(d) 同: 消費税(国の分)", ct(welfare)[0], cons_tax(1500000, mode="average")[0], tol=0.01)
    nothing = run(dict(birthYear=1990, education="高校", school=SCHOOL_PUBLIC, university="private", work="none", filed=True))
    same_value("(d) 収入がない人: 消費税は0で、使った割合は返さない", [ct(nothing), nothing["consumption"]["latest"]], [(0, 0), None])

    # --- (e) その年の制度を選んだ場合、これからの年、比較の相手、配偶者の年金 ---
    hist = {m: run(dict(base, income=6000000, options=dict(history=True, consumption=m))) for m in ("average", "income")}
    close("(e) その年の制度: 直近1年の消費税は、現在の制度と同じ", sum(ct(hist["income"])), sum(ct(r6)), tol=0.01)
    hist_script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "lifetime", "calc"]) require(process.argv[1] + "/site/" + f + ".js");
      const H = globalThis.NC_HISTORY, y = Number(process.argv[2]), h = H.years[y];
      console.log(JSON.stringify({ ct: h.p.consumption_tax, real: h.rf }));
    """
    for a in (25, 33):   # 2010年(消費税5%、軽減税率がない)と2018年(8%)
        yr = 1985 + a
        h = json.loads(subprocess.run(["node", "-e", hist_script, str(ROOT), str(yr)], capture_output=True, text=True, check=True).stdout)
        level = hist["income"]["byAge"][a]["base"]
        pa, std, red = cons_rule(level)
        got = {m: hist[m]["byAge"][a]["national"]["paid"]["消費税(国の分)"] + hist[m]["byAge"][a]["local"]["paid"]["消費税(地方の分)"] for m in hist}
        # 手取りは同じなので、2つの選択肢の消費税の比は、消費の割合 ×(標準税率の対象 + 軽減税率の対象)の比になる(その年は2つの率が同じ)
        same_value(f"(e) その年の制度、{yr}年: 標準税率と軽減税率が同じ率", h["ct"]["standard"]["total"], h["ct"]["reduced"]["total"])
        close(f"(e) 同: 年収の階級ごとの値 ÷ 全員同じ値(消費税。年収は今の賃金の水準で{level:,.0f}円) × 1,000,000", got["income"] / got["average"] * 1e6,
              pa * (std + red) / (base_p * (CONS_AVERAGE_SHARES["standard"] + CONS_AVERAGE_SHARES["reduced"])) * 1e6, tol=0.01)
    L6 = r6["lifetime"]
    e = employee_expected(6000000 * w["50～54歳"] / w[grp(41)], 50, share)
    close("(e) これからの年(50歳の年): 消費税(国の分)は、その年の年収の位置の値", L6["byAge"][50 - 42]["national"]["paid"]["消費税(国の分)"], e["ct_national"], tol=0.01)
    y = lt_pensioner_year(80, L6["pension"]["annual"], central, tokyo)
    close("(e) これからの年(80歳の年): 消費税(国の分)は、無職世帯の値", L6["byAge"][80 - 42]["national"]["paid"]["消費税(国の分)"], y["ct"][0], tol=0.01)
    peer_script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "lifetime", "calc"]) require(process.argv[1] + "/site/" + f + ".js");
      const NC = globalThis.NC, input = JSON.parse(process.argv[2]);
      const out = {};
      for (const m of ["average", "income"]) { const p = NC.compute(NC.peerInput(Object.assign({}, input, { options: { consumption: m } })));
        out[m] = [p.consumption.mode, p.consumption.latest.kind, p.books.national.paid["消費税(国の分)"].latest, p.lifetime.future.paid]; }
      console.log(JSON.stringify(out));
    """
    peer = json.loads(subprocess.run(["node", "-e", peer_script, str(ROOT), json.dumps(dict(base, income=6000000))], capture_output=True, text=True, check=True).stdout)
    same_value("(e) 比較の相手: 本人と同じ選択肢で計算する", [peer["average"][:2], peer["income"][:2]], [["average", "average"], ["income", "income"]])
    close("(e) 同: 直近1年の消費税(国の分)。年収は賃金統計の平均", peer["income"][2], employee_expected(w[grp(41)], 41, share)["ct_national"], tol=0.01)
    same_value("(e) 同: これからの渡した額は、選択肢で変わる", peer["average"][3] != peer["income"][3], True)
    kid = {m: run(dict(base, income=6000000, children=[2015], options=dict(childrenShare=1, consumption=m))) for m in ("average", "income")}
    same_value("(e) 子どもの分(収入がないので消費税は0): 選択肢で変わらない", kid["average"]["children"]["items"], kid["income"]["children"]["items"])
    sp = {m: run(dict(base, income=6000000, spouse=dict(dependent=True, fromAge=30), options=dict(spouseShare=1, consumption=m)))["lifetime"] for m in ("average", "income")}
    sp_pension = sp["income"]["spouse"]["pension"]["annual"]
    for m in ("average", "income"):
        close(f"(e) 配偶者の年金にかかる消費税(国の分、65歳の年)、{m}", sp[m]["byAge"][65 - 42]["national"]["paid"]["配偶者の分: 消費税(国の分)"],
              cons_tax(sp_pension, retired=True, mode=m)[0], tol=0.01)

    # --- (f) 年収の階級ごとの値を読み込まない環境 ---
    script = """
      for (const f of ["data", "muni", "school", "history", "receipts_history", "lifetime", "calc"]) require(process.argv[1] + "/site/" + f + ".js");
      const r = globalThis.NC.compute(JSON.parse(process.argv[2]));
      console.log(JSON.stringify({ mode: r.consumption.mode, option: r.options.consumption, year: r.consumption.year, books: r.books, future: r.lifetime.future }));
    """
    for tag, opts in (("選択肢を指定しない", {}), ("年収の階級ごとの値を選ぶ", dict(consumption="income"))):
        out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(dict(base, income=6000000, options=opts))], capture_output=True, text=True, check=True).stdout)
        avg = results[(6000000, "average")]
        same_value(f"(f) 読み込まない環境、{tag}: 全員同じ値として計算する", [out["mode"], out["option"], out["year"], out["books"] == avg["books"], out["future"] == avg["lifetime"]["future"]],
                   ["average", "average", None, True, True])

    # --- (g) docs/method.md の 5.3 の表(年収ごとの消費の割合と、消費の額に対する消費税の割合) ---
    text = (ROOT / "docs/method.md").read_text()
    section = text[text.index("### 5.3 消費税"):text.index("### 5.4 ")]
    rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in section.splitlines() if line.startswith("| ")]
    want = []
    for man in (100, 200, 400, 600, 800, 1000, 1500, 2000):
        pa, std, red = cons_rule(man * 10000)
        want.append([f"{man:,}万円", f"{pa * 100:.1f}%", f"{std * 100:.1f}%", f"{red * 100:.1f}%", f"{(1 - std - red) * 100:.1f}%", f"{(std / 1.10 * 0.10 + red / 1.08 * 0.08) * 100:.2f}%"])
    pa, std, red = cons_rule(mode="average")
    want.append(["全員同じ値", f"{pa * 100:.1f}%", f"{std * 100:.1f}%", f"{red * 100:.1f}%", f"{(1 - std - red) * 100:.1f}%", f"{(std / 1.10 * 0.10 + red / 1.08 * 0.08) * 100:.2f}%"])
    pa, std, red = cons_rule(retired=True)
    want.append(["給与がなく年金を受け取っている年", f"{pa * 100:.1f}%", f"{std * 100:.1f}%", f"{red * 100:.1f}%", f"{(1 - std - red) * 100:.1f}%", f"{(std / 1.10 * 0.10 + red / 1.08 * 0.08) * 100:.2f}%"])
    same_value("(g) docs/method.md の 5.3 の表(年収100万円〜2,000万円、全員同じ値、年金の年)の数字が、別に計算した値と同じ", [r for r in rows if r[0] in [x[0] for x in want]], want)
    # 5.3 の例(70歳、高校卒、年金200万円の人が、年収0円、1円、100万円、300万円で働く場合)
    want = []
    for income in (0, 1, 1000000, 3000000):
        inp = dict(base, birthYear=1956, education="高校", pension=dict(annual=2000000, startAge=65),
                   **(dict(income=income) if income else dict(work="none", stopAge=65, lastIncome=4000000)))
        r = run(inp)
        u = r["consumption"]["latest"]
        want.append([f"{income:,}円", "無職世帯の値" if income == 0 else f"{round((income + 2000000) / 10000):,}万円", f"{cons_rule(income + 2000000, retired=income == 0)[0] * 100:.1f}%",
                     f"{round(u['disposable']):,}円", f"{round(u['spending']):,}円", f"{round(sum(ct(r))):,}円"])
        close(f"(g) 5.3 の例、年収{income:,}円: 消費額 = 手取り × 消費の割合", u["spending"], u["disposable"] * cons_rule(income + 2000000, retired=income == 0)[0], tol=0.01)
    same_value("(g) docs/method.md の 5.3 の例(年金200万円の人の、年収ごとの消費の割合、手取り、消費額、消費税)の数字が、計算と同じ", [r for r in rows if r[0] in [x[0] for x in want]], want)

    # --- (h) 画面 ---
    script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "lifetime", "calc", "app"]) require(process.argv[1] + "/site/" + f + ".js");
      const A = globalThis.NCApp, NC = globalThis.NC, show = (input) => { const res = NC.compute(input); return A.render(res, A.peerOf(input, res), input, []); };
      const base = JSON.parse(process.argv[2]);
      const inc = show(base), avg = show(Object.assign({}, base, { options: { consumption: "average" } }));
      const old = show({ birthYear: 1950, education: "高校", school: base.school, university: "private", work: "none", stopAge: 65, lastIncome: 5000000, filed: true, pension: { annual: 2000000, startAge: 65 }, options: {} });
      console.log(JSON.stringify({ bad: /NaN|undefined|Infinity/.test(inc + avg + old),
        formula: [inc.includes(process.argv[3]), avg.includes("× 消費の割合65%(全員同じ値)"), old.includes("(全員同じ値65% × 世帯主が65歳以上の無職世帯の比1.8014)")],
        note: [inc.includes("世帯主の収入の階級ごとの値を、各年の年収(今の賃金の水準の額)の位置に当てた。"), avg.includes("消費の割合は、全員に同じ値(65.0%)を使った。"), old.includes("直近1年の消費の割合は117.1%(世帯主が65歳以上の無職世帯の値)")] }));
    """
    pa = cons_rule(6000000)[0]
    pc = lambda x: f"{x * 100:.3f}".rstrip("0").rstrip(".") + "%"
    text = f"× 消費の割合{pc(pa)}(全員同じ値{pc(base_p)} × 年収6,000,000円の位置の比{round(pa / base_p, 4):g})"
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT), json.dumps(dict(base, income=6000000, options={})), text], capture_output=True, text=True, check=True).stdout)
    same_value("(h) 画面: 消費税の計算式に、使った消費の割合と、その出し方(年収の位置の比、全員同じ値、無職世帯の比)が出る。計算の前提に、消費の割合の文が出る",
               out, dict(bad=False, formula=[True, True, True], note=[True, True, True]))


# ---------- docs/method.md の例の数字 ----------
def check_company():
    """会社ごとの労働分配率(docs/method.md の 4.5)。固定した元データ(tests/fixtures/company_sample.json)だけを使い、
    毎日変わる data/raw/edinet/ と site/company.json は読まない。"""
    print("例21: 会社ごとの労働分配率(4.5)")
    import copy
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_company as BC
    FX = json.loads((ROOT / "tests/fixtures/company_sample.json").read_text())
    raw = FX["companies"]
    data, site = BC.build(raw, FX["updated"], P)
    recs = data["companies"]
    header = {k: v for k, v in site.items() if k != "rows"}
    rows = {r[0]: r for r in site["rows"]}

    def near(name, got, want, tol=1e-6):
        ok = got is not None and want is not None and abs(got - want) <= tol
        print(f"  {'一致' if ok else '不一致'} {name}: 計算ツール {got if got is None else format(got, '.6f')} / 検算 {want if want is None else format(want, '.6f')}")
        if not ok:
            failures.append(name)

    # --- (a) scripts/build_company.py の式。使う項目(元データのキーと文脈)は、検算の側で会社ごとに書く ---
    EXPECT = {
        "1301": dict(prepared=True, cons=("OperatingIncome", "D"), parent=("OperatingIncome", "DN"), holding=False, standard="Japan GAAP"),
        "130A": dict(prepared=False, cons=None, parent=("OperatingIncome", "DN"), holding=False, standard="Japan GAAP"),
        "135A": dict(prepared=False, cons=None, parent=("OperatingIncome", "DN"), holding=False, standard="Japan GAAP"),
        "1375": dict(prepared=True, cons=("OperatingProfitLossIFRS", "D"), parent=("OperatingIncome", "DN"), holding=False, standard="IFRS"),
        "1382": dict(prepared=True, cons=("OperatingIncome", "D"), parent=("OperatingIncome", "DN"), holding=False, standard="Japan GAAP"),
        "1414": dict(prepared=True, cons=("OperatingIncome", "D"), parent=("OperatingIncome", "DN"), holding=True, standard="Japan GAAP"),
    }

    def own(code):
        """元データから別に計算した、1人当たりの人件費と、方法ごとの人件費、利益、付加価値、労働分配率"""
        it, e = raw[code]["items"], EXPECT[code]
        salary = it["avg_salary"]["IN"]
        per = round(salary + employee_expected(salary, math.floor(it["avg_age"]["IN"]), 1)["employer"])
        out = dict(per=per, salary=salary)
        for name, key, ctx in (("consolidated", e["cons"], "I"), ("parent", e["parent"], "IN")):
            if key is None:
                out[name] = None
                continue
            employees, profit = it["employees"][ctx], it[key[0]][key[1]]
            personnel = per * employees
            out[name] = dict(employees=employees, profit=profit, personnel=personnel, va=personnel + profit,
                             share=personnel / (personnel + profit) if personnel + profit > 0 else None)
        return out

    OWN = {code: own(code) for code in EXPECT}
    for code, e in EXPECT.items():
        r, o = recs[code], OWN[code]
        same_value(f"{code}: 会計基準、連結財務諸表を作っているか、初めの設定の方法、持株会社の印",
                   [r["standard"], r["consolidated_prepared"], r["default_basis"], r["holding"]],
                   [e["standard"], e["prepared"], "consolidated" if e["prepared"] else "parent", e["holding"]])
        close(f"{code}: 1人当たりの人件費(平均年間給与 + 会社負担の社会保険料)", r["personnel_per_employee_yen"], o["per"], tol=0)
        for name, key in (("consolidated", e["cons"]), ("parent", e["parent"])):
            b, w = r[name], o[name]
            if w is None:
                same_value(f"{code}: 連結財務諸表を作っていない会社は、連結の方法の値がない", b, None)
                continue
            same_value(f"{code}({name}): 使った利益の項目と種類", [b["profit_item"], b["profit_kind"]], [key[0], "営業利益"])
            close(f"{code}({name}): 人件費", b["personnel_yen"], w["personnel"], tol=0)
            close(f"{code}({name}): 付加価値", b["value_added_yen"], w["va"], tol=0)
            if w["share"] is None:
                same_value(f"{code}({name}): 付加価値が0以下なので、労働分配率は計算できない", [b["labor_share"], b.get("reason")], [None, "value_added_not_positive"])
            else:
                near(f"{code}({name}): 労働分配率", b["labor_share"], w["share"])
    same_value("130A: 提出会社の方法の付加価値は負", OWN["130A"]["parent"]["va"] < 0, True)
    same_value("1382: 労働分配率が1を超える(連結、提出会社)", [recs["1382"]["consolidated"]["labor_share"] > 1, recs["1382"]["parent"]["labor_share"] > 1], [True, True])
    r = recs["1407"]
    same_value("1407: 平均年間給与が1億円以上なので、1人当たりの人件費と労働分配率を計算しない",
               [r.get("reason"), r["personnel_per_employee_yen"], r["consolidated"]["labor_share"], r["parent"]["labor_share"], r["holding"], rows["1407"][5], rows["1407"][6]],
               ["salary_out_of_range", None, None, None, True, None, None])
    same_value("件数(会社、連結の方法で計算できた会社、提出会社の方法、初めの設定の方法、持株会社の印、1人当たりの人件費がない会社)",
               [data["counts"][k] for k in ("companies", "labor_share_consolidated", "labor_share_parent", "labor_share_default", "holding", "no_personnel_per_employee")],
               [7, 4, 5, 5, 2, 1])
    same_value("元データを更新した日時を、そのまま書く", [data["updated"], site["updated"]], [FX["updated"], FX["updated"]])

    # 値を作った例: 利益の項目の順、平均年齢がない会社、付加価値がちょうど0の会社、平均年間給与の範囲、持株会社の印の境目
    def variant(code, drop=(), items=None, dei=None):
        c = copy.deepcopy(raw[code])
        for k in drop:
            c["items"].pop(k, None)
        c["items"].update(items or {})
        c["dei"].update(dei or {})
        return BC.company_values(c, P)
    picked = lambda v: [v["consolidated"] and v["consolidated"]["profit_item"], v["consolidated"] and v["consolidated"]["profit_kind"],
                        v["parent"]["profit_item"], v["parent"]["profit_kind"]]
    v = variant("1301", drop=["OperatingIncome"])
    same_value("値を作った例: 営業利益がない会社は、連結は税引前利益、提出会社は経常利益", picked(v),
               ["IncomeBeforeIncomeTaxes", "税引前利益", "OrdinaryIncome", "経常利益"])
    close("同: 連結の利益の額", v["consolidated"]["profit_yen"], raw["1301"]["items"]["IncomeBeforeIncomeTaxes"]["D"], tol=0)
    near("同: 連結の方法の労働分配率", v["consolidated"]["labor_share"],
         OWN["1301"]["consolidated"]["personnel"] / (OWN["1301"]["consolidated"]["personnel"] + raw["1301"]["items"]["IncomeBeforeIncomeTaxes"]["D"]))
    v = variant("1301", drop=["OperatingIncome", "IncomeBeforeIncomeTaxes", "OrdinaryIncome"])
    same_value("値を作った例: 営業利益、税引前利益、経常利益の項目がない会社は、経営指標の表の経常利益", picked(v),
               ["OrdinaryIncomeLossSummaryOfBusinessResults", "経常利益", "OrdinaryIncomeLossSummaryOfBusinessResults", "経常利益"])
    v = variant("1301", drop=["OperatingIncome", "IncomeBeforeIncomeTaxes"])
    same_value("値を作った例: 営業利益と税引前利益がない会社は、連結は経常利益", picked(v)[:2], ["OrdinaryIncome", "経常利益"])
    v = variant("1301", drop=["OperatingIncome", "IncomeBeforeIncomeTaxes", "OrdinaryIncome"], dei={"AccountingStandardsDEI": "US GAAP"},
                items={"ProfitLossBeforeTaxUSGAAPSummaryOfBusinessResults": {"D": 5000000000}})
    same_value("値を作った例: 米国基準の会社は、経営指標の表の税引前利益", picked(v)[:2] + [v["consolidated"]["profit_yen"]],
               ["ProfitLossBeforeTaxUSGAAPSummaryOfBusinessResults", "税引前利益", 5000000000])
    v = variant("1375", items={"OperatingIncome": {"D": 1, "DN": raw["1375"]["items"]["OperatingIncome"]["DN"]}})
    same_value("値を作った例: IFRS の会社は、OperatingProfitLossIFRS を先に使う", picked(v)[0], "OperatingProfitLossIFRS")
    v = variant("1301", items={"OperatingProfitLossIFRS": {"D": 1}})
    same_value("値を作った例: 日本基準の会社は、OperatingIncome を先に使う", picked(v)[0], "OperatingIncome")
    v = variant("1301", drop=["OperatingIncome", "IncomeBeforeIncomeTaxes", "OrdinaryIncome", "OrdinaryIncomeLossSummaryOfBusinessResults"])
    same_value("値を作った例: 利益の項目がない会社は計算できない", [v["consolidated"]["labor_share"], v["consolidated"]["reason"], v["parent"]["reason"]], [None, "no_profit", "no_profit"])
    v = variant("1301", drop=["employees"])
    same_value("値を作った例: 従業員数がない会社は計算できない", [v["consolidated"]["reason"], v["parent"]["reason"]], ["no_employees", "no_employees"])
    v = variant("1301", drop=["avg_age"])
    same_value("値を作った例: 平均年齢がない会社は、1人当たりの人件費を計算しない", [v.get("reason"), v["personnel_per_employee_yen"], v["parent"]["labor_share"]], ["no_age", None, None])
    per135, emp135 = OWN["135A"]["per"], raw["135A"]["items"]["employees"]["IN"]
    v = variant("135A", items={"OperatingIncome": {"DN": -per135 * emp135}})
    same_value("値を作った例: 付加価値がちょうど0の会社は計算できない", [v["parent"]["value_added_yen"], v["parent"]["labor_share"], v["parent"]["reason"]], [0, None, "value_added_not_positive"])
    v = variant("135A", items={"OperatingIncome": {"DN": -per135 * emp135 // 2}})
    near("値を作った例: 赤字が人件費の半分の会社の労働分配率は2", v["parent"]["labor_share"], 2.0)
    for salary, ok in ((999999, False), (1000000, True), (99999999, True), (100000000, False)):
        v = variant("135A", items={"avg_salary": {"IN": salary}})
        same_value(f"値を作った例: 平均年間給与が{salary:,}円の会社は、1人当たりの人件費を計算{'する' if ok else 'しない'}", v["personnel_per_employee_yen"] is not None, ok)
    for parent_emp, mark in ((100, False), (99, True)):
        v = variant("1301", items={"employees": {"I": 1000, "IN": parent_emp}})
        same_value(f"値を作った例: 提出会社が{parent_emp}人、連結が1,000人の会社の、持株会社の印", v["holding"], mark)
    c = copy.deepcopy(raw["135A"])
    del c["dei"]["WhetherConsolidatedFinancialStatementsArePreparedDEI"]
    same_value("値を作った例: 連結財務諸表を作っているかの項目がなく、連結の従業員数もない会社は、提出会社の方法", BC.company_values(c, P)["default_basis"], "parent")

    # site/company.json の形
    same_value("site/company.json の値の並び", header["keys"],
               ["code", "name", "period", "standard", "flags", "salary", "personnel", "employees", "profit", "profitKind", "parentEmployees", "parentProfit", "parentProfitKind"])
    o = OWN["1301"]
    same_value("site/company.json の1行(1301)", rows["1301"],
               ["1301", "株式会社 極洋", "2026-03", "J", 1, o["salary"], o["per"], o["consolidated"]["employees"], o["consolidated"]["profit"], 0,
                o["parent"]["employees"], o["parent"]["profit"], 0])
    same_value("site/company.json の1行(1414。持株会社の印)と、(135A。連結財務諸表を作っていない)", [rows["1414"][4], rows["135A"][4], rows["135A"][7:10]], [3, 0, [None, None, None]])
    longest = max(len(json.dumps(r, ensure_ascii=False, separators=(",", ":")).encode()) for r in site["rows"])
    same_value("site/company.json の1行が150バイト以下", longest <= 150, True)

    # --- (b) NC.compute ---
    base = dict(birthYear=1985, education="大学", school=SCHOOL_PUBLIC, university="private", work="employee", income=6000000,
                industry="104", size="26", filed=True, places=[dict(fromAge=0, pref="13000", muni=None)])
    age = 2026 - 1985
    ind = LAB["industries"]["104"]["by_size"]["26"]["share"]
    site_of = lambda code: dict(header=header, row=rows[code])

    def person(code, from_age=None, basis=None, **more):
        inp = dict(base, company=dict(code=code), companySite=site_of(code), **more)
        if from_age is not None:
            inp["company"]["fromAge"] = from_age
        if basis:
            inp["options"] = dict(inp.get("options") or {}, companyBasis=basis)
        return inp
    without = lambda res: {k: v for k, v in res.items() if k != "company"}
    plain = run(base)
    same_value("会社を指定しない場合は、company が null", plain["company"], None)
    same_value("会社の値だけを渡し、会社を指定しない場合は、結果のすべての項目が同じ", run(dict(base, companySite=site_of("1301"))), plain)
    same_value("会社を指定し、会社の値を渡さない場合は、結果のすべての項目が同じ", run(dict(base, company=dict(code="1301"))), plain)
    same_value("証券コードが違う会社の値を渡した場合は、結果のすべての項目が同じ", run(dict(base, company=dict(code="1301"), companySite=site_of("1375"))), plain)
    same_value("選べる仮定だけを変えた場合は、options のほかの項目が同じ",
               {k: v for k, v in run(dict(base, options=dict(companyBasis="parent"))).items() if k != "options"}, {k: v for k, v in plain.items() if k != "options"})
    for name, more in (("公務員", dict(work="public")), ("自営業", dict(work="self", valueAdded=5000000)), ("働いていない人", dict(work="none", stopAge=40, lastIncome=5000000))):
        same_value(f"{name}が会社を指定した場合は、結果のすべての項目が、指定しない場合と同じ", run(person("1301", **more)), run(dict(base, **more)))

    def check_years(tag, res, company_share, from_age):
        """現在までの各年と、これからの各年の寄与が「その年の人件費 ÷ 労働分配率」と一致する"""
        worst, total, used = 0, 0, 0
        for row in res["byAge"]:
            personnel = sum(row["work"]["received"].values())
            by_company = company_share is not None and row["age"] >= from_age
            want = personnel / (company_share if by_company else ind)
            worst = max(worst, abs(sum(row["work"]["paid"].values()) - want))
            total += want
            used += 1 if by_company and personnel > 0 else 0
        close(f"{tag}: 現在までの各年の寄与と「人件費 ÷ 労働分配率」の差の最大", worst, 0, tol=0.01)
        close(f"{tag}: 寄与の累計", res["totals"]["work"]["paid"]["total"], total)
        worst, future = 0, 0
        for row in res["lifetime"]["byAge"]:
            personnel = sum(row["work"]["received"].values())
            want = personnel / (company_share if company_share is not None and row["age"] >= from_age else ind)
            worst = max(worst, abs(sum(row["work"]["paid"].values()) - want))
            future += want * row["survival"]
        close(f"{tag}: これからの各年の寄与と「人件費 ÷ 労働分配率」の差の最大", worst, 0, tol=0.01)
        close(f"{tag}: これからの年の寄与(生存の割合をかけた額)", res["lifetime"]["workplace"]["paid"], future)
        same_value(f"{tag}: 国、自治体、社会保険の数字は、会社を指定しない場合と同じ",
                   [res["books"][k] for k in ("national", "local", "social")] + [res["publicBalance"], res["lifetime"]["total"]],
                   [plain["books"][k] for k in ("national", "local", "social")] + [plain["publicBalance"], plain["lifetime"]["total"]])
        same_value(f"{tag}: 人件費は、会社を指定しない場合と同じ", res["books"]["work"]["received"], plain["books"]["work"]["received"])
        return used

    sc, sp = OWN["1301"]["consolidated"]["share"], OWN["1301"]["parent"]["share"]
    res = run(person("1301"))
    c = res["company"]
    same_value("1301: 会社の名前、決算期、会計基準、使った方法、利益の項目、持株会社の印、その会社で働き始めた年齢、計算に使ったか",
               [c["code"], c["name"], c["periodEnd"], c["standard"], c["basis"], c["profitItem"], c["holding"], c["fromAge"], c["used"]],
               ["1301", "株式会社 極洋", "2026-03", "日本基準", "consolidated", "営業利益", False, 22, True])
    near("1301: 使った労働分配率(連結の方法)", c["laborShare"], sc, tol=1e-12)
    near("1301: 連結の方法の労働分配率", c["consolidated"]["laborShare"], sc, tol=1e-12)
    near("1301: 提出会社の方法の労働分配率", c["parent"]["laborShare"], sp, tol=1e-12)
    near("1301: 業種と規模の平均の労働分配率", c["industryShare"], ind, tol=0)
    o = OWN["1301"]["consolidated"]
    close("1301: 1人当たりの人件費", c["perEmployee"]["personnel"], OWN["1301"]["per"], tol=0)
    close("1301: 1人当たりの利益", c["perEmployee"]["profit"], o["profit"] / o["employees"], tol=0.001)
    close("1301: 1人当たりの付加価値", c["perEmployee"]["valueAdded"], o["va"] / o["employees"], tol=0.001)
    same_value("1301: 会社の値を使った年の数", c["years"], check_years("1301(年齢の入力なし)", res, sc, 22))
    same_value("1301: 会社の値を使った年の数は20年(22〜41歳)", c["years"], age - 22 + 1)
    e = employee_expected(6000000, age, sc)
    close("1301: 直近1年の寄与", latest(res, "work", "paid", "寄与(付加価値)"), e["contribution"])
    close("1301: 直近1年の勤め先の収支", res["totals"]["work"]["balance"]["latest"], e["contribution"] - e["personnel"])
    step = next(x for x in res["steps"] if x["label"] == "寄与(付加価値)")
    same_value("1301: 寄与の計算式に、会社の労働分配率と会社名がある", "÷ 労働分配率71.924%(株式会社 極洋の値)" in step["formula"], True)
    close("1301: 計算式の寄与", step["amount"], e["contribution"])
    same_value("会社の値を、NC.compute の2つ目の引数で渡しても、結果のすべての項目が同じ", run(person("1301", companyInternal=True)), res)
    # その会社で働き始めた年齢
    for from_age, years in ((30, 12), (10, 20), (50, 0)):
        r2 = run(person("1301", from_age=from_age))
        used = check_years(f"1301({from_age}歳から)", r2, sc, from_age)
        same_value(f"1301({from_age}歳から): 会社の値を使った年の数、その会社で働き始めた年齢", [r2["company"]["years"], used, r2["company"]["fromAge"]], [years, years, from_age])
    r30 = run(person("1301", from_age=30))
    close("1301(30歳から): 29歳の年の寄与は、業種と規模の平均で計算した額", sum(r30["byAge"][29]["work"]["paid"].values()), sum(plain["byAge"][29]["work"]["paid"].values()), tol=0)
    close("1301(30歳から): 30歳の年の寄与は、会社の労働分配率で計算した額", sum(r30["byAge"][30]["work"]["paid"].values()), sum(plain["byAge"][30]["work"]["received"].values()) / sc, tol=0.01)
    r50 = run(person("1301", from_age=50))
    same_value("1301(50歳から): 現在までの勤め先の数字は、会社を指定しない場合と同じ", [r50["books"]["work"], r50["totals"]["work"]], [plain["books"]["work"], plain["totals"]["work"]])
    same_value("1301(50歳から): これからの年の寄与は、会社を指定しない場合より多い", r50["lifetime"]["workplace"]["paid"] > plain["lifetime"]["workplace"]["paid"], True)
    # 方法の3通り
    for basis, share, name in (("default", sc, "consolidated"), ("consolidated", sc, "consolidated"), ("parent", sp, "parent")):
        r2 = run(person("1301", basis=basis))
        same_value(f"1301(方法 {basis}): 使った方法", [r2["company"]["requestedBasis"], r2["company"]["basis"], r2["company"]["used"]], [basis, name, True])
        near(f"1301(方法 {basis}): 使った労働分配率", r2["company"]["laborShare"], share, tol=1e-12)
        check_years(f"1301(方法 {basis})", r2, share, 22)
    s135 = OWN["135A"]["parent"]["share"]
    for basis, share, name in (("default", s135, "parent"), ("parent", s135, "parent"), ("consolidated", None, "consolidated")):
        r2 = run(person("135A", basis=basis))
        same_value(f"135A(連結財務諸表を作っていない。方法 {basis}): 使った方法、計算に使ったか", [r2["company"]["basis"], r2["company"]["used"], r2["company"]["laborShare"] is None], [name, share is not None, share is None])
        if share is None:
            same_value("135A(方法 consolidated): 計算できないので、company と options のほかの項目が、会社を指定しない場合と同じ",
                       {k: v for k, v in without(r2).items() if k != "options"}, {k: v for k, v in without(plain).items() if k != "options"})
        else:
            near(f"135A(方法 {basis}): 使った労働分配率", r2["company"]["laborShare"], share, tol=1e-12)
            check_years(f"135A(方法 {basis})", r2, share, 22)
    # IFRS の会社、労働分配率が1を超える会社、付加価値が0以下の会社、平均年間給与を使えない会社、持株会社の印
    r2 = run(person("1375"))
    same_value("1375: 会計基準と利益の項目", [r2["company"]["standard"], r2["company"]["profitItem"]], ["IFRS", "営業利益"])
    check_years("1375(IFRS)", r2, OWN["1375"]["consolidated"]["share"], 22)
    r2 = run(person("1382"))
    s1382 = OWN["1382"]["consolidated"]["share"]
    near("1382: 使った労働分配率(1を超える)", r2["company"]["laborShare"], s1382, tol=1e-12)
    check_years("1382(労働分配率が1を超える)", r2, s1382, 22)
    same_value("1382: 勤め先の収支(累計、直近1年)が負", [r2["totals"]["work"]["balance"]["total"] < 0, r2["totals"]["work"]["balance"]["latest"] < 0], [True, True])
    for code, why in (("130A", "付加価値が0以下"), ("1407", "平均年間給与を使えない")):
        r2 = run(person(code))
        same_value(f"{code}({why}): 労働分配率は計算できない", [r2["company"]["used"], r2["company"]["laborShare"], r2["company"]["years"]], [False, None, 0])
        same_value(f"{code}({why}): company のほかの項目が、会社を指定しない場合と同じ", without(r2), without(plain))
    close("130A: 提出会社の方法の付加価値(負)", run(person("130A"))["company"]["parent"]["valueAdded"], OWN["130A"]["parent"]["va"], tol=0)
    same_value("1414: 持株会社の印", run(person("1414"))["company"]["holding"], True)
    # 値を作った例: 付加価値がちょうど0の会社と、赤字が人件費の半分の会社(労働分配率2)
    made = list(rows["135A"])
    made[11] = -per135 * emp135
    r2 = run(dict(base, company=dict(code="135A"), companySite=dict(header=header, row=made)))
    same_value("値を作った例(付加価値が0): company のほかの項目が、会社を指定しない場合と同じ", [r2["company"]["used"], without(r2) == without(plain)], [False, True])
    made[11] = -per135 * emp135 // 2
    r2 = run(dict(base, company=dict(code="135A"), companySite=dict(header=header, row=made)))
    near("値を作った例(赤字が人件費の半分): 使った労働分配率は2", r2["company"]["laborShare"], 2.0, tol=1e-12)
    check_years("値を作った例(労働分配率2)", r2, 2.0, 22)
    close("値を作った例(労働分配率2): 勤め先の収支(累計)は、人件費の半分の赤字", r2["totals"]["work"]["balance"]["total"], -plain["totals"]["work"]["received"]["total"] / 2)
    # その年の制度で計算する場合
    hist = run(person("1301", from_age=30, options=dict(history=True)))
    worst = 0
    for row in hist["byAge"]:
        personnel = sum(row["work"]["received"].values())
        worst = max(worst, abs(sum(row["work"]["paid"].values()) - personnel / (sc if row["age"] >= 30 else ind)))
    close("1301(30歳から、その年の制度で計算する): 各年の寄与と「人件費 ÷ 労働分配率」の差の最大", worst, 0, tol=0.01)

    # 年齢、年収、その会社で働き始めた年齢、方法の組み合わせ(1,120件)で、例外が出ず、結果に有限でない値がなく、収支 = 渡した額 − 受け取り が成り立つ
    script = r"""
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "lifetime", "calc"]) require(process.argv[1] + "/site/" + f + ".js");
      const NC = globalThis.NC, D = globalThis.NC_DATA, arg = JSON.parse(require("fs").readFileSync(0, "utf8"));
      const finite = (o) => (o === null || typeof o === "string" || typeof o === "boolean" ? true : typeof o === "number" ? Number.isFinite(o)
        : Array.isArray(o) ? o.every(finite) : typeof o === "object" ? Object.values(o).every(finite) : false);
      let count = 0; const bad = [];
      for (const code of ["1301", "1382", "130A", "1407"]) for (const age of [0, 17, 41, 64, 65, 104, 126]) for (const income of [0, 1, 6000000, 1e16])
        for (const fromAge of [undefined, -5, 0, 200, "abc"]) for (const basis of ["default", "parent"]) {
          const input = Object.assign({}, arg.base, { birthYear: D.year - age, income, company: { code, fromAge }, companyData: NC.companyRow(arg.header, arg.rows[code]),
            options: { companyBasis: basis, history: count % 2 === 0 } });
          count++;
          try {
            const r = NC.compute(input), w = r.totals.work, L = r.lifetime;
            const ok = finite(r) && Math.abs(w.balance.total - (w.paid.total - w.received.total)) <= 1e-6 * Math.max(1, Math.abs(w.paid.total))
              && Math.abs(L.workplace.balance - (L.workplace.paid - L.workplace.received)) <= 1e-6 * Math.max(1, Math.abs(L.workplace.paid))
              && r.company && r.company.code === code && (r.company.used || r.company.years === 0);
            if (!ok) bad.push([code, age, income, fromAge, basis]);
          } catch (e) { bad.push([code, age, income, fromAge, basis, String(e)]); }
        }
      console.log(JSON.stringify({ count, bad: bad.slice(0, 5), badCount: bad.length }));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT)], input=json.dumps(dict(base=base, header=header, rows=rows)),
                                    capture_output=True, text=True, check=True).stdout)
    same_value("年齢、年収、その会社で働き始めた年齢、方法の組み合わせ: 件数と、例外や有限でない値が出た件数", [out["count"], out["badCount"], out["bad"]], [1120, 0, []])

    # --- (c) 画面 ---
    script = r"""
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "lifetime", "calc", "app"]) require(process.argv[1] + "/site/" + f + ".js");
      const A = globalThis.NCApp, NC = globalThis.NC, arg = JSON.parse(require("fs").readFileSync(0, "utf8"));
      const show = (code, more) => {
        const input = Object.assign({}, arg.base, code ? { company: { code }, companyData: NC.companyRow(arg.header, arg.rows[code]) } : {}, more || {});
        const res = NC.compute(input);
        return A.render(res, A.peerOf(input, res), input, []);
      };
      const list = arg.list, many = [];
      for (let i = 0; i < 50; i++) many.push([String(2000 + i), "株式会社見本" + i]);
      const codes = (q, rows) => { const r = A.companySearch(rows || list, q, 20); return [r.items.map((x) => x[0]), r.total]; };
      console.log(JSON.stringify({
        plain: show(null), c1301: show("1301"), c1301from: show("1301", { company: { code: "1301", fromAge: 30 } }), c1414: show("1414"), c130A: show("130A"), c135A: show("135A"),
        byCode: codes("13"), byFullCode: codes("130a"), byName: codes("極洋"), byWide: codes("\uFF36\uFF45\uFF52\uFF49\uFF54\uFF41\uFF53"), bySpace: codes("veritas in"),
        blank: codes(""), none: codes("見つからない名前"), limit: codes("見本", many), codeFirst: codes("20", many.concat([["9999", "株式会社20"]])),
        period: A.periodName("2026-03"),
      }));
    """
    out = json.loads(subprocess.run(["node", "-e", script, str(ROOT)], input=json.dumps(dict(base=base, header=header, rows=rows, list=site["rows"])),
                                    capture_output=True, text=True, check=True).stdout)
    pct = lambda x: f"{x * 100:.1f}%"
    man1 = lambda v: f"{v / 1e4:,.1f}万円"
    o = OWN["1301"]
    card = out["c1301"]
    for name, token in (("会社名と証券コード", "会社の値: 株式会社 極洋(証券コード 1301)"), ("決算期", "2026年3月期"), ("会計基準", "日本基準"),
                        ("平均年間給与", man1(o["salary"])), ("1人当たりの人件費", man1(o["per"])),
                        ("1人当たりの利益", man1(o["consolidated"]["profit"] / o["consolidated"]["employees"])),
                        ("1人当たりの付加価値", man1(o["consolidated"]["va"] / o["consolidated"]["employees"])),
                        ("連結の方法の労働分配率(計算に使った値)", f"連結の方法。計算に使った値)</dt><dd>{pct(sc)}</dd>"),
                        ("提出会社の方法の労働分配率", f"労働分配率(提出会社の方法)</dt><dd>{pct(sp)}</dd>"),
                        ("業種と規模の平均の労働分配率", f"業種と規模の平均の労働分配率</dt><dd>{pct(ind)}</dd>"),
                        ("使った利益の項目", "使った利益の項目</dt><dd>営業利益</dd>"), ("会社の値を使った年", "<dd>22歳の年から</dd>"),
                        ("出典", "出典: EDINET閲覧(提出)サイトをもとに作成"),
                        ("要約の行", f"の値。22歳の年から)</dt><dd>{pct(sc)}</dd>"), ("計算の前提の文", f"の労働分配率 {pct(sc)}(連結の方法)で計算した。")):
        same_value(f"画面(1301): {name}が出る", token in card, True)
    same_value("画面(1301、30歳から): それより前の年に業種と規模の平均を使ったことが出る", f"それより前の年は、業種と規模の平均 {pct(ind)} を使った。" in out["c1301from"], True)
    same_value("画面(1414): 持株会社の注意が出る", "提出会社の従業員数(23人)が、連結の従業員数(1,068人)の1割未満である。" in out["c1414"], True)
    same_value("画面(1301): 持株会社の注意が出ない", "1割未満である" in card, False)
    same_value("画面(130A): 計算できないことと、業種と規模の平均で計算したことが出る",
               ["提出会社の方法の労働分配率を計算できない(付加価値が0以下)" in out["c130A"], "連結財務諸表なし" in out["c130A"]], [True, True])
    same_value("画面(135A): 提出会社の方法を使ったことが出る", f"提出会社の方法。計算に使った値)</dt><dd>{pct(s135)}</dd>" in out["c135A"], True)
    same_value("画面(会社を指定しない): 会社の値の一覧と、要約の行が出ない", ["会社の値:" in out["plain"], "年から)</dt>" in out["plain"]], [False, False])
    for key in ("plain", "c1301", "c1301from", "c1414", "c130A", "c135A"):
        same_value(f"画面({key}): NaN、undefined、null が出ない", [w for w in ("NaN", "undefined", "null", "Infinity") if w in out[key]], [])
    same_value("会社を探す: 証券コードの先頭(13)", out["byCode"], [["1301", "130A", "135A", "1375", "1382"], 5])
    same_value("会社を探す: 証券コードの英字は、大文字と小文字を区別しない(130a)", out["byFullCode"], [["130A"], 1])
    same_value("会社を探す: 会社名の一部(極洋)", out["byName"], [["1301"], 1])
    same_value("会社を探す: 全角の英字(Ｖｅｒｉｔａｓ)", out["byWide"], [["130A"], 1])
    same_value("会社を探す: 空白を入れた文字(veritas in)", out["bySpace"], [["130A"], 1])
    same_value("会社を探す: 空欄と、当てはまる会社がない文字", [out["blank"], out["none"]], [[[], 0], [[], 0]])
    same_value("会社を探す: 50社が当てはまる場合は、20社までを返し、当てはまる数を返す", [len(out["limit"][0]), out["limit"][1]], [20, 50])
    same_value("会社を探す: 証券コードの先頭が合う会社を、会社名が合う会社より先に並べる", [out["codeFirst"][0][:2], out["codeFirst"][0][-1], out["codeFirst"][1]], [["2000", "2001"], "2019", 51])
    same_value("決算期の表示", out["period"], "2026年3月期")
    app, page = (ROOT / "site/app.js").read_text(), (ROOT / "site/index.html").read_text()
    same_value("画面: 会社の一覧は、探す欄に触れたときに fetch で読み込み、ページを開いたときに読み込むファイルに入っていない",
               ['fetch("company.json")' in app, "company.json" in page, "company.json" in (ROOT / "site/data.js").read_text()], [True, False, False])
    for el in ('id="companyQuery"', 'id="companyList"', 'id="companyCode"', 'id="companyFrom"', 'id="companyClear"', 'id="companyInfo"',
               '<select id="companyBasis"><option value="default">', '<option value="consolidated">', '<option value="parent">', 'id="fx-companyBasis"'):
        same_value(f"画面: 入力の欄 {el} がある", el in page, True)
    same_value("画面: 会社の証券コード、働き始めた年齢、値の出し方を読んで、計算に渡す",
               ['input.company = { code: companyCode };' in app, 'input.companyData = NC.companyRow(companyStore, row);' in app, 'companyBasis: $("companyBasis").value' in app], [True, True, True])

    # --- (d) docs/method.md の 4.5 の例の数字 ---
    text = (ROOT / "docs/method.md").read_text()
    i = text.index("### 4.5 ")
    sec = text[i:text.index("## 5. 国", i)]
    yen = lambda v: f"{round(v):,}"
    p2 = lambda x: f"{x * 100:.2f}%"
    tokens = [f"{yen(o['per'] - o['salary'])}円(平均年間給与 {yen(o['salary'])}円", f"= {yen(o['salary'])} + {yen(o['per'] - o['salary'])} = {yen(o['per'])}円"]
    for b in (o["consolidated"], o["parent"]):
        tokens += [f"= {yen(o['per'])} × {yen(b['employees'])} = {yen(b['personnel'])}円", f"= {yen(b['personnel'])} + {yen(b['profit'])} = {yen(b['va'])}円",
                   f"= {yen(b['personnel'])} ÷ {yen(b['va'])} = {p2(b['share'])}"]
    for code in EXPECT:
        w = OWN[code]
        cells = [("連結財務諸表を作っていない" if w[k] is None else f"計算できない(付加価値が −{yen(-w[k]['va'])}円)" if w[k]["share"] is None else p2(w[k]["share"])) for k in ("consolidated", "parent")]
        tokens.append(f"| {code} | {recs[code]['name']} | {A_period(recs[code]['period_end'])}、{header['standards'][rows[code][3]]} | {yen(w['salary'])}円 | {yen(w['per'])}円 | {cells[0]} | {cells[1]} |")
    tokens.append(f"元データの値は {yen(raw['1407']['items']['avg_salary']['IN'])}円")
    tokens.append(f"1414 は{raw['1414']['items']['employees']['IN']}人と{yen(raw['1414']['items']['employees']['I'])}人")
    e = employee_expected(6000000, age, sc)
    tokens += [f"寄与   = {yen(e['personnel'])} ÷ {p2(sc)} = {yen(e['contribution'])}円", f"= {yen(e['contribution'])} − {yen(e['personnel'])} = +{yen(e['contribution'] - e['personnel'])}円"]
    man = lambda v: f"{abs(round(v / 1e4)):,}万円"
    sman = lambda v: ("−" if round(v / 1e4) < 0 else "+") + man(v)
    line = lambda x: f"| {man(x['totals']['work']['received']['total'])} | {man(x['totals']['work']['paid']['total'])} | {sman(x['totals']['work']['balance']['total'])} | {man(x['lifetime']['workplace']['paid'])} |"
    tokens += ["| 会社を指定しない " + line(plain), "連結の方法) " + line(res), "30歳とした場合) " + line(r30), "極洋(提出会社の方法) " + line(run(person("1301", basis="parent"))),
               f"公的部門の収支(累計 {sman(plain['publicBalance']['total'])})", f"全産業・全規模の労働分配率 {p2(ind)}"]
    missing = [x for x in tokens if x not in sec]
    print(f"  {'一致' if not missing else '不一致'} 4.5 の例の数字: {len(tokens)}個" + (f"。文書にない数字: {missing[:6]}" if missing else ""))
    if missing:
        failures.append("4.5 の例の数字")


def A_period(ymd):
    """決算期の表示(2026-03-31 を「2026年3月期」にする)"""
    return f"{int(ymd[:4])}年{int(ymd[5:7])}月期"


def check_doc_examples():
    """docs/method.md の例(3.9、3.10、8.7、12章、付録A)に書いた数字が、計算ツールの結果と同じであることを確かめる。"""
    print("例20: docs/method.md の例の数字")
    text = (ROOT / "docs/method.md").read_text()

    def section(start, end):
        i = text.index(start)
        return text[i:text.index(end, i + len(start))]
    man = lambda v: f"{abs(round(v / 1e4)):,}"
    sman = lambda v: ("−" if round(v / 1e4) < 0 else "+") + man(v) + "万円"
    yen = lambda v: f"{abs(round(v)):,}"
    syen = lambda v: ("−" if round(v) < 0 else "+") + yen(v) + "円"

    def has(name, sec, tokens):
        missing = [x for x in tokens if x not in sec]
        print(f"  {'一致' if not missing else '不一致'} {name}: {len(tokens)}個の数字" + (f"。文書にない数字: {missing[:8]}" if missing else ""))
        if missing:
            failures.append(name)

    base = dict(birthYear=1985, education="大学", school=SCHOOL_PUBLIC, university="private", work="employee", income=6000000,
                industry="104", size="26", filed=True, places=[dict(fromAge=0, pref="13000", muni=None)])
    r = run(base)
    L, T = r["lifetime"], r["totals"]
    pub = lambda x, side, k: sum(x["totals"][led][side][k] for led in ("national", "local", "social"))
    # 3.9 の表
    has("3.9 の例の表(現在まで、これから、生涯の、渡した額と収支)", section("### 3.9 ", "### 3.10 "),
        [man(L[p]["paid"]) + "万円" for p in ("present", "future", "total")] + [sman(L[p]["balance"]) for p in ("present", "future", "total")])
    # A.5、A.6
    u = r["consumption"]["latest"]
    a5 = section("### A.5 ", "### A.6 ")
    has("A.5 の消費税の式(手取り、消費額、標準税率と軽減税率の対象、消費税、国に渡した額、国の収支)", a5,
        [yen(u["disposable"]) + "円", yen(u["spending"]) + "円", yen(u["spending"] * u["standard"] / 1.10) + "円", yen(u["spending"] * u["reduced"] / 1.08) + "円",
         yen(latest(r, "national", "paid", "消費税(国の分)")) + "円", yen(latest(r, "local", "paid", "消費税(地方の分)")) + "円",
         yen(T["national"]["paid"]["latest"]) + "円", "−" + yen(T["national"]["balance"]["latest"]) + "円",
         f"{u['ratio']:.4f}", f"{u['propensity'] * 100:.2f}%", f"{u['standard'] * 100:.2f}%", f"{u['reduced'] * 100:.2f}%"])
    a6 = section("### A.6 ", "### A.7 ")
    tokens = []
    for k in ("work", "national", "local", "social"):
        tokens += [yen(T[k]["paid"]["latest"]) + "円", yen(T[k]["received"]["latest"]) + "円", syen(T[k]["balance"]["latest"]),
                   man(T[k]["paid"]["total"]) + "万円", man(T[k]["received"]["total"]) + "万円", sman(T[k]["balance"]["total"])]
    tokens += [yen(pub(r, "paid", "latest")) + "円", yen(pub(r, "received", "latest")) + "円", syen(r["publicBalance"]["latest"]),
               man(pub(r, "paid", "total")) + "万円", man(pub(r, "received", "total")) + "万円", sman(r["publicBalance"]["total"])]
    for k, label in (("national", "所得税"), ("national", "消費税(国の分)"), ("local", "住民税"), ("local", "消費税(地方の分)")):
        tokens.append(f"{label}{man(r['books'][k]['paid'][label]['total'])}万円")
    has("A.6 のまとめの表と、累計の主な項目", a6, tokens)
    # A.7
    tokens = []
    for c in ("equal", "mixed", "income"):
        for rights in (False, True):
            x = run(dict(base, options=dict(commonAlloc=c, pensionRights=rights)))
            tokens.append(f"| {sman(x['publicBalance']['total'])} | {syen(x['publicBalance']['latest'])} |")
    has("A.7 の6通りの表", section("### A.7 ", "### A.8 "), tokens)
    # A.8
    groups = {}
    for d in r["destinations"]:
        for key in ("future", "target"):
            groups[d[key]] = groups.get(d[key], 0) + d["latest"]
    has("A.8 の、渡した額の行き先(直近1年)", section("### A.8 ", "### A.9 "), [yen(pub(r, "paid", "latest")) + "円"] + [f"| {yen(v)}円 |" for v in groups.values()])
    # A.9、A.13 の比較の相手、12章
    peer_script = """
      for (const f of ["data", "consumption", "muni", "school", "history", "receipts_history", "lifetime", "calc"]) require(process.argv[1] + "/site/" + f + ".js");
      const NC = globalThis.NC, p = NC.compute(NC.peerInput(JSON.parse(process.argv[2])));
      console.log(JSON.stringify({ totals: p.totals, publicBalance: p.publicBalance, lifetime: { present: p.lifetime.present, future: p.lifetime.future, total: p.lifetime.total, pension: p.lifetime.pension, funding: p.lifetime.funding } }));
    """
    peer_of = lambda inp: json.loads(subprocess.run(["node", "-e", peer_script, str(ROOT), json.dumps(inp)], capture_output=True, text=True, check=True).stdout)
    peer = peer_of(base)
    has("A.9 の表(本人と比較の相手の収支の累計)", section("### A.9 ", "### A.10 "),
        [f"| {sman(T[k]['balance']['total'])} | {sman(peer['totals'][k]['balance']['total'])} |" for k in ("work", "national", "local", "social")]
        + [f"| {sman(r['publicBalance']['total'])} | {sman(peer['publicBalance']['total'])} |"])
    peer_line = f"現在まで {sman(peer['lifetime']['present']['balance'])}、これから {sman(peer['lifetime']['future']['balance'])}、生涯 {sman(peer['lifetime']['total']['balance'])}"
    has("12章の、A.1 の例の相手の収支", section("## 12. 比較の相手", "## 13. "), [peer_line, f"年金は年{yen(peer['lifetime']['pension']['annual'])}円"])
    old_peer = peer_of(dict(birthYear=1950, education="高校", school=SCHOOL_PUBLIC, university="private", work="none", filed=True))
    has("12章の、1950年生まれ、高校卒の人の相手の収支", section("## 12. 比較の相手", "## 13. "),
        [f"累計 {sman(old_peer['publicBalance']['total'])}、直近1年 {sman(old_peer['publicBalance']['latest'])}"])
    # A.10
    fd = r["funding"]
    has("A.10 の、個人が払う税と保険料で賄われた分だけを受け取りとした場合の収支", section("### A.10 ", "### A.11 "),
        [syen(fd["individualOnly"]["balance"]["latest"]), syen(fd["individualOnly"]["balance"]["total"]), yen(fd["paid"]["total"]), yen(fd["paid"]["latest"])])
    # A.11
    ih = run(dict(base, incomeHistory=[dict(age=25, income=3000000), dict(age=30, income=4500000), dict(age=35, income=7000000)]))
    tokens = [f"| {man(ih['totals'][k]['paid']['total'])}万円 | {man(ih['totals'][k]['received']['total'])}万円 | {sman(ih['totals'][k]['balance']['total'])} | {sman(T[k]['balance']['total'])} |"
              for k in ("work", "national", "local", "social")]
    tokens.append(f"| {man(pub(ih, 'paid', 'total'))}万円 | {man(pub(ih, 'received', 'total'))}万円 | {sman(ih['publicBalance']['total'])} | {sman(r['publicBalance']['total'])} |")
    has("A.11 の表(過去の年収を入力した場合)", section("### A.11 ", "### A.12 "), tokens)
    has("3.3 の例の、公的部門の収支の累計と、渡した額", section("### 3.3 ", "### 3.4 "),
        [sman(ih["publicBalance"]["total"]), sman(r["publicBalance"]["total"]), man(pub(r, "paid", "total")) + "万円", man(pub(ih, "paid", "total")) + "万円",
         f"{round((ih['publicBalance']['total'] - r['publicBalance']['total']) / 1e4):,}万円大きい"])
    # A.12、8.7
    h = run(dict(base, options=dict(history=True)))
    sm = lambda v: ("−" if round(v / 1e4) < 0 else "+") + man(v)
    tokens = [f"| {man(T[k]['paid']['total'])} | {man(T[k]['received']['total'])} | {sm(T[k]['balance']['total'])} | {man(h['totals'][k]['paid']['total'])} | {man(h['totals'][k]['received']['total'])} | {sm(h['totals'][k]['balance']['total'])} |"
              for k in ("work", "national", "local", "social")]
    tokens.append(f"| {man(pub(r, 'paid', 'total'))} | {man(pub(r, 'received', 'total'))} | {sm(r['publicBalance']['total'])} | {man(pub(h, 'paid', 'total'))} | {man(pub(h, 'received', 'total'))} | {sm(h['publicBalance']['total'])} |")
    has("A.12 の表(その年の制度で計算した場合)", section("### A.12 ", "### A.13 "), tokens)
    b80 = dict(base, birthYear=1980, income=12000000)
    x0, x1 = run(b80), run(dict(b80, options=dict(history=True)))
    ct_total = lambda x: x["books"]["national"]["paid"]["消費税(国の分)"]["total"] + x["books"]["local"]["paid"]["消費税(地方の分)"]["total"]
    tokens = [f"| {name} | {man(x0['totals'][k][s]['total'])} | {man(x1['totals'][k][s]['total'])} |"
              for name, k, s in (("国に渡した額", "national", "paid"), ("自治体に渡した額", "local", "paid"), ("社会保険に渡した額", "social", "paid"),
                                 ("国からの受け取り", "national", "received"), ("自治体からの受け取り", "local", "received"), ("社会保険からの受け取り", "social", "received"))]
    tokens += [f"| 公的部門の収支 | {sm(x0['publicBalance']['total'])} | {sm(x1['publicBalance']['total'])} |", f"消費税({man(ct_total(x0))}万円から{man(ct_total(x1))}万円)"]
    has("8.7 の例の表と、消費税の累計", section("### 8.7 ", "### 8.8 "), tokens)
    # A.13
    a13 = section("### A.13 ", "### A.14 ")
    tokens = []
    for a in (42, 50, 59, 64, 65, 75, 85, 95, 105):
        row = L["byAge"][a - 42]
        tokens.append(f"| {yen(row['paid'])}円 | {yen(row['received'])}円 | {syen(row['balance'])} | {sman(row['cumulative'])} |")
    for k in ("national", "local", "social"):
        tokens.append("| " + " | ".join(x for p in ("present", "future", "total") for x in (man(L[p][k]["paid"]), man(L[p][k]["received"]), sm(L[p][k]["balance"]))) + " |")
    tokens.append("| " + " | ".join(x for p in ("present", "future", "total") for x in (man(L[p]["paid"]), man(L[p]["received"]), sm(L[p]["balance"]))) + " |")
    ct_future = L["items"]["national"]["paid"]["消費税(国の分)"] + L["items"]["local"]["paid"]["消費税(地方の分)"]
    io = L["funding"]["individualOnly"]
    tokens += [f"| 消費税 | {man(ct_future)}万円 |", f"| 収支 | {sman(io['present']['balance'])} | {sman(io['future']['balance'])} | {sman(io['total']['balance'])} |", peer_line]
    row65 = L["byAge"][65 - 42]
    tokens.append(f"消費税(国の分){yen(row65['national']['paid']['消費税(国の分)'])}円、消費税(地方の分){yen(row65['local']['paid']['消費税(地方の分)'])}円")
    for more in (dict(sex="male"), dict(sex="female"), dict(pensionAge=60), dict(pensionAge=70), dict(retireAge=70), dict(retireAge=70, pensionAge=70), dict(income=12000000)):
        x = run(dict(base, **more))["lifetime"]
        tokens.append(f"| {yen(x['pension']['annual'])}円 | {sman(x['present']['balance'])} | {sman(x['future']['balance'])} | {sman(x['total']['balance'])} |")
    old70 = run(dict(birthYear=1956, education="高校", school=SCHOOL_PUBLIC, university="private", work="none", stopAge=65, lastIncome=4000000, filed=True,
                     pension=dict(annual=1800000, startAge=65), places=[dict(fromAge=0, pref="13000", muni=None)]))["lifetime"]
    tokens.append(f"渡した額{man(old70['future']['paid'])}万円、受け取り{man(old70['future']['received'])}万円、収支 {sman(old70['future']['balance'])}")
    tokens.append(f"生涯の収支は {sman(old70['total']['balance'])}")
    has("A.13 の表(これからの各年、現在までとこれからと生涯、内訳、入力を変えた場合)と、70歳の人の例", a13, tokens)
    # A.14、3.10
    a14 = section("### A.14 ", "## 付録B")
    tokens = []
    sp = {}
    for name, share in (("入れない", 0), ("半分", 0.5), ("全部", 1)):
        x = sp[share] = run(dict(base, spouse=dict(dependent=True, fromAge=30), options=dict(spouseShare=share)))
        tokens.append(f"| {name} | {sman(x['publicBalance']['total'])} | {sman(x['lifetime']['future']['balance'])} | {sman(x['lifetime']['total']['balance'])} |")
    items = sp[1]["lifetime"]["spouse"]["items"]
    tokens += [f"| 渡した額: 消費税(国の分) | {man(items['消費税(国の分)']['amount'])}万円 |", f"| 渡した額: 消費税(地方の分) | {man(items['消費税(地方の分)']['amount'])}万円 |",
               f"= {yen(sp[1]['lifetime']['byAge'][65 - 42]['national']['paid']['配偶者の分: 消費税(国の分)'])}円",
               f"{man(L['future']['paid'])}万円から{man(sp[0]['lifetime']['future']['paid'])}万円になる"]
    has("A.14 の表(配偶者の分を入れる割合ごとの収支、これからの年の配偶者の消費税)", a14, tokens)
    has("3.10 の例の、公的部門の収支の累計", section("### 3.10 ", "## 4. "),
        [f"配偶者の入力がない場合が {sman(r['publicBalance']['total'])}、割合が「入れない」の場合が {sman(sp[0]['publicBalance']['total'])}、「全部」の場合が {sman(sp[1]['publicBalance']['total'])}"])


if __name__ == "__main__":
    r = check_employee()
    check_self()
    check_unfiled_and_none()
    check_options()
    check_history()
    check_medical_ratio()
    check_children_history()
    check_places()
    check_excise()
    check_inspection()
    check_additions()
    check_elderly()
    check_receipts_history()
    check_funding()
    check_income_history()
    check_lifetime()
    check_spouse()
    check_invariants()
    check_consumption()
    check_company()
    check_doc_examples()
    t = r["totals"]
    print("例1の収支(万円): " + "、".join(
        f"{name} 累計{t[k]['balance']['total']/1e4:,.0f} 直近{t[k]['balance']['latest']/1e4:,.0f}"
        for k, name in (("work", "勤め先"), ("national", "国"), ("local", "自治体"), ("social", "社会保険"))))
    if failures:
        sys.exit(f"不一致: {failures}")
    print("すべて一致")
