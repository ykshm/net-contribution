// 計算の本体。docs/method.md の式をそのまま実装する。画面の処理は app.js にある。
// 金額の単位はすべて円。
(function (root) {
  "use strict";
  const D = root.NC_DATA;
  const P = D.params;

  // 年齢階級。賃金統計と国民医療費で区切りが違う。
  const WAGE_GROUPS = [["～19歳", 0, 19], ["20～24歳", 20, 24], ["25～29歳", 25, 29], ["30～34歳", 30, 34],
    ["35～39歳", 35, 39], ["40～44歳", 40, 44], ["45～49歳", 45, 49], ["50～54歳", 50, 54],
    ["55～59歳", 55, 59], ["60～64歳", 60, 64], ["65～69歳", 65, 69], ["70歳～", 70, 999]];
  const MEDICAL_GROUPS = [["0～4歳", 0, 4], ["5～9歳", 5, 9], ["10～14歳", 10, 14], ["15～19歳", 15, 19],
    ["20～24歳", 20, 24], ["25～29歳", 25, 29], ["30～34歳", 30, 34], ["35～39歳", 35, 39],
    ["40～44歳", 40, 44], ["45～49歳", 45, 49], ["50～54歳", 50, 54], ["55～59歳", 55, 59],
    ["60～64歳", 60, 64], ["65～69歳", 65, 69], ["70～74歳", 70, 74], ["75～79歳", 75, 79],
    ["80～84歳", 80, 84], ["85～89歳", 85, 89], ["90歳以上", 90, 999]];

  // 最終学歴ごとの、働き始める年齢と、大学などに通う年齢の範囲
  const EDUCATION = {
    "中学": { start: 15, high: false, univ: null },
    "高校": { start: 18, high: true, univ: null },
    "専門学校": { start: 20, high: true, univ: null },
    "高専・短大": { start: 20, high: true, univ: null },
    "大学": { start: 22, high: true, univ: [18, 21] },
    "大学院": { start: 24, high: true, univ: [18, 23] },
  };

  function group(groups, age) {
    return groups.find((g) => age >= g[1] && age <= g[2])[0];
  }

  // 賃金統計の、その学歴と年齢の平均年収。値がない区分は学歴計を使う。
  function averageIncome(education, age) {
    const g = group(WAGE_GROUPS, age);
    const v = D.wage.income[education] && D.wage.income[education][g];
    return v != null ? v : D.wage.income["学歴計"][g];
  }

  function inRange(age, range) {
    return range && age >= range[0] && age <= range[1];
  }

  // 税と保険料の関数は、制度の値 R を引数で受け取る。省略すると2026年の制度(P)を使う。
  // 「その年の制度で計算する」を選んだ場合は、regime(年) が返すその年の値を渡す(docs/method.md の8章。式は 8.1)。

  // 過去の年の制度。NC_HISTORY(site/history.js)にある年の値を、P と同じ形にして返す。
  // 表にない項目(国民健康保険、個人事業税、労災保険、支出の割合、公的年金等控除、65歳以上の介護保険料、
  // 後期高齢者医療の保険料など)は P の値をそのまま使う。
  const regimes = {};
  function regime(year) {
    const H = root.NC_HISTORY;
    if (!H || year > H.last) return null; // 直近の年は P を使う
    const y = Math.max(H.first, year);    // 表より前の年は、表の最初の年として計算する
    if (!regimes[y]) {
      const h = H.years[y];
      const R = Object.assign({}, P, h.p);
      R.employee_social_insurance = Object.assign({}, P.employee_social_insurance, h.p.employee_social_insurance);
      R.consumption_tax = Object.assign({}, P.consumption_tax, h.p.consumption_tax);
      regimes[y] = { year: y, R, nominal: h.nf, real: h.rf };
    }
    return regimes[y];
  }

  // 速算表: [上限, 率, 控除額] の表から税額を出す
  function tableTax(taxable, table) {
    const row = table.find((b) => b[0] === null || taxable <= b[0]);
    return Math.max(0, taxable * row[1] - row[2]);
  }

  function bracketTax(taxable, R = P) {
    return tableTax(taxable, R.income_tax.brackets);
  }

  function employmentIncome(salary, R = P) {
    const t = R.income_tax.employment_income_deduction;
    const row = t.table.find((r) => r[0] === null || salary <= r[0]);
    let deduction = Math.max(t.min, salary * row[1] + row[2]);
    if (t.cap != null) deduction = Math.min(deduction, t.cap); // 控除額の上限(2013年分から)
    return Math.max(0, salary - deduction);
  }

  function basicDeduction(totalIncome, R = P) {
    return R.income_tax.basic_deduction.find((b) => b[0] === null || totalIncome <= b[0])[1];
  }

  // 税額から引く減税(定率減税、特別減税)。credit は { rate, cap } または { amount }。
  function taxCredit(tax, credit) {
    if (!credit) return 0;
    return credit.amount != null ? Math.min(tax, credit.amount) : Math.min(tax * credit.rate, credit.cap);
  }

  const yen = (n) => Math.round(n).toLocaleString("ja-JP") + "円";
  const pc = (x) => (x * 100).toFixed(3).replace(/\.?0+$/, "") + "%";

  // 会社員と公務員の社会保険料。保険の種類ごとの額と、本人分と会社分の合計を返す。
  function employeeInsurance(salary, age, R = P) {
    const s = R.employee_social_insurance;
    const months = D.assumptions.bonus_months;
    const monthly = salary / (12 + months);
    const bonus = salary - monthly * 12; // 年2回に等分
    const cap = (x) => (x == null ? Infinity : x); // 上限がない年は null
    // 対象額を、月給の分と賞与の分に分けて持つ。過去の年には、賞与にかかる料率が月給と違う年がある。
    const pensionMonthly = age < 70 ? Math.min(monthly, s.pension.monthly_cap) * 12 : 0;
    const pensionBonus = age < 70 ? 2 * Math.min(bonus / 2, cap(s.pension.bonus_cap_per_payment)) : 0;
    const pensionBase = pensionMonthly + pensionBonus;
    const healthMonthly = age < 75 ? Math.min(monthly, s.health.monthly_cap) * 12 : 0;
    const healthBonus = age < 75 ? Math.min(bonus, cap(s.health.annual_bonus_cap)) : 0;
    const healthBase = healthMonthly + healthBonus;
    // 料率 × 対象額。bonusRate(賞与にかかる料率)がある年は、月給の分と賞与の分を別の料率で計算する。
    const levy = (rate, bonusRate, m, b, base) => (bonusRate == null ? rate * base : rate * m + bonusRate * b);
    const careOn = inRange(age, s.care.ages);
    const careRate = careOn ? s.care.rate : 0;
    // 労使で半分ずつ負担するもの: [名前, 額, 対象額, 料率]
    const split = [
      ["厚生年金", levy(s.pension.rate, s.pension.bonus_rate, pensionMonthly, pensionBonus, pensionBase), pensionBase, s.pension.rate],
      ["健康保険", levy(s.health.rate, s.health.bonus_rate, healthMonthly, healthBonus, healthBase), healthBase, s.health.rate],
      ["介護保険", levy(careRate, careOn ? s.care.bonus_rate : null, healthMonthly, healthBonus, healthBase), healthBase, careRate],
      ["子ども・子育て支援金", s.child_support.rate * healthBase, healthBase, s.child_support.rate],
    ];
    const half = split.reduce((t, x) => t + x[1], 0) / 2;
    const r = {
      monthly, bonus, pensionBase, healthBase, split,
      employmentEmployee: s.employment.employee_rate * salary,
      employmentEmployer: s.employment.employer_rate * salary,
      childContribution: levy(s.child_contribution.employer_rate, s.child_contribution.bonus_rate, pensionMonthly, pensionBonus, pensionBase),
      workersComp: s.workers_compensation.employer_rate * salary,
    };
    r.employee = half + r.employmentEmployee;
    r.employer = half + r.employmentEmployer + r.childContribution + r.workersComp;
    return r;
  }

  // 自営業の社会保険料(国民年金と国民健康保険)。働いていない年の国民健康保険にも、同じ式を使う。
  // income は所得(事業の所得と、公的年金等の雑所得の合計)。
  // anyAge が true の場合は、75歳以上にも国民健康保険を計算する(「その年の制度で計算する」場合の、後期高齢者医療の制度がなかった年)。
  function selfInsurance(income, age, R = P, anyAge = false) {
    const n = R.national_health_insurance;
    const base = Math.max(0, income - n.base_deduction);
    const part = (k) => Math.min(n.cap_yen[k], base * n.income_rate[k] + n.per_capita_yen[k]);
    const r = { base, medical: 0, support: 0, child: 0, care: 0 };
    if (age < R.late_elderly_medical.min_age || anyAge) {
      r.medical = part("medical"); r.support = part("support"); r.child = part("child");
      if (inRange(age, n.care_ages)) r.care = part("care");
    }
    r.health = r.medical + r.support + r.child + r.care;
    r.pension = inRange(age, R.national_pension.ages) ? R.national_pension.monthly_yen * 12 : 0;
    return r;
  }

  // 公的年金等の雑所得。revenue は公的年金等の収入金額(年金の受給額)、age はその年の年齢。
  // 速算表は、65歳未満と65歳以上で違う。公的年金等以外の合計所得金額が1,000万円以下の表だけを使う。
  function pensionIncome(revenue, age, R = P) {
    const t = R.public_pension_deduction;
    const senior = age >= t.age_65;
    const row = (senior ? t.age_65_plus : t.under_65).find((r) => r[0] === null || revenue <= r[0]);
    const income = Math.max(0, revenue * row[1] - row[2]);
    return { revenue, income, deduction: revenue - income, senior };
  }

  // 65歳以上の介護保険料(第1号被保険者の保険料)。国が示す標準の段階のうち、本人1人の世帯で当てはまる段階を使う。
  // totalIncome は合計所得金額、pensionRevenue は公的年金等の収入金額、pensionMisc は公的年金等の雑所得、
  // taxed は本人の住民税が課税かどうか、onWelfare は生活保護を受けているかどうか。
  function carePremium(totalIncome, pensionRevenue, pensionMisc, taxed, onWelfare, R = P) {
    const c = R.care_premium_65_plus;
    const pensionEtc = pensionRevenue + (totalIncome - pensionMisc); // 年金収入等
    const st = onWelfare ? c.stages.find((s) => s.stage === c.welfare_stage)
      : taxed ? c.stages.find((s) => s.taxed && (s.total_income_below_yen === null || totalIncome < s.total_income_below_yen))
        : c.stages.find((s) => !s.taxed && (s.pension_income_etc_max_yen === null || pensionEtc <= s.pension_income_etc_max_yen));
    return { stage: st.stage, rate: st.rate, taxed: !onWelfare && taxed, onWelfare, pensionEtc, totalIncome,
      amount: c.base_monthly_yen * c.months_per_year * st.rate };
  }

  // 75歳以上の後期高齢者医療の保険料。医療分と子ども分(子ども・子育て支援金の分)を、それぞれ
  // 均等割額 × (1 − 軽減の割合) + (総所得金額等 − 基礎控除) × 所得割率 で計算し、それぞれの賦課限度額を上限にする。
  // 均等割の軽減は、本人1人の世帯として判定する。判定のときだけ、公的年金等の雑所得から15万円を引く。
  function lateElderlyPremium(totalIncome, pensionMisc, R = P) {
    const L = R.late_elderly_medical, red = L.per_capita_reduction;
    const base = Math.max(0, totalIncome - L.base_deduction);
    const judged = totalIncome - Math.min(pensionMisc, red.pension_income_deduction_yen);
    const tier = red.tiers.find((x) => judged <= red.base_yen + x[0] * red.insured_persons);
    const reduction = tier ? tier[1] : 0;
    const raw = (k) => L.per_capita_yen[k] * (1 - reduction) + base * L.income_rate[k];
    const part = (k) => Math.min(L.cap_yen[k], raw(k));
    return { base, judged, reduction, threshold: tier ? red.base_yen + tier[0] * red.insured_persons : null,
      raw: { medical: raw("medical"), child: raw("child") }, medical: part("medical"), child: part("child") };
  }

  // その年齢の、人口1人当たりの介護の給付額(年額)。40歳未満は0。
  function careBenefit(age) {
    const g = D.care.groups.find((x) => age >= x.from && (x.to === null || age <= x.to));
    return g ? { label: g.label, benefit: g.benefit } : { label: null, benefit: 0 };
  }

  // 所得にかかる税。totalIncome は合計所得金額(給与所得、事業の所得、公的年金等の雑所得の合計)、insurance は本人が払った社会保険料。
  // spouse は配偶者控除の額 { incomeTax, residentTax }(ない場合は省略する)。所得税と、住民税の所得割の計算で、所得から引く。
  // 住民税の均等割と森林環境税がかかるかどうかは、配偶者控除を引く前の額で決める。
  function incomeTaxes(totalIncome, insurance, R = P, spouse = null) {
    const it = R.income_tax, rt = R.resident_tax;
    const basic = basicDeduction(totalIncome, R);
    const taxable = Math.floor(Math.max(0, totalIncome - insurance - basic - (spouse ? spouse.incomeTax : 0)) / 1000) * 1000;
    const row = it.brackets.find((b) => b[0] === null || taxable <= b[0]);
    const baseTax = bracketTax(taxable, R);
    const residentBase = Math.max(0, totalIncome - insurance - rt.basic_deduction);
    const levied = residentBase > 0;
    const residentTaxable = spouse ? Math.max(0, residentBase - spouse.residentTax) : residentBase;
    // 住民税の所得割。2006年度までは段階税率の表(brackets)、2007年度からは一律の率。
    const residentLevy = rt.brackets ? tableTax(residentTaxable, rt.brackets) : residentTaxable * rt.income_rate;
    return {
      basic, taxable, rate: row[1], subtract: row[2], baseTax,
      incomeTax: (baseTax - taxCredit(baseTax, it.credit)) * (1 + it.reconstruction_surtax_rate),
      residentBase, residentTax: residentLevy - taxCredit(residentLevy, rt.credit) + (levied ? rt.per_capita_yen : 0),
      forestTax: levied ? rt.forest_environment_tax_yen : 0,
    };
  }

  // 配偶者控除の額。本人の合計所得金額の段階ごとの額の表(P.spouse_deduction)から読む。
  // 表は [合計所得金額の上限, 控除額] の並びで、所得税の分と住民税の分がある。配偶者の年齢は本人と同じとみなすので、
  // 本人が70歳以上の年(age)は、老人控除対象配偶者の表(elderly)を使う。表がなければ null(配偶者控除を計算しない)。
  function spouseDeduction(totalIncome, age) {
    const t = P.spouse_deduction;
    if (!t) return null;
    const table = age >= t.elderly_age ? t.elderly : t;
    const pick = (rows) => rows.find((r) => r[0] === null || totalIncome <= r[0])[1];
    return { incomeTax: pick(table.income_tax), residentTax: pick(table.resident_tax), elderly: age >= t.elderly_age };
  }

  // 系列(xs の昇順の点と、同じ長さの値 ys)の、x での値。点の間は直線で補い、端の外は端の値で固定する。
  function interpolate(xs, ys, x) {
    const n = xs.length;
    if (!(x > xs[0])) return ys[0];
    if (x >= xs[n - 1]) return ys[n - 1];
    let i = 1;
    while (xs[i] < x) i++;
    return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1]);
  }

  // 年収の階級ごとの値の系列(NC_CONSUMPTION.series の1つ)から、補う点から外す階級(NC_CONSUMPTION.rule.exclude)を除いた系列。
  // 外す階級は、系列の名前と階級の位置(x_man)で決める。除いた後の最も低い点より下は、その点の値で固定される(interpolate)。
  const consumptionSeries = {};
  function seriesOf(C, key) {
    if (!consumptionSeries[key]) {
      const S = C.series[key], skip = (C.rule.exclude || []).filter((e) => e.series === key).map((e) => e.x_man);
      const keep = S.x_man.map((x, i) => i).filter((i) => !skip.includes(S.x_man[i]));
      const pickAll = (values) => keep.map((i) => values[i]);
      consumptionSeries[key] = { label: S.label, x_man: pickAll(S.x_man), ratio: pickAll(S.ratio), standard: pickAll(S.standard), reduced: pickAll(S.reduced) };
    }
    return consumptionSeries[key];
  }

  // 消費の割合(手取りのうち消費に回す割合)と、消費のうち標準税率の対象、軽減税率の対象の割合(docs/method.md の 5.3)。
  // mode が "income" で、年収の階級ごとの値(NC_CONSUMPTION。site/consumption.js)がある場合:
  //   retired が true(給与がなく年金を受け取っている年)は、世帯主が65歳以上の無職世帯の比と割合。年金の額によらない。
  //   income(年収。自営業は付加価値。今の賃金の水準の額。働いていて年金も受け取っている年は、年金の年額を足した額)が
  //   0より大きい年は、その額の位置の比と割合。
  //   どちらでもない年(給与も年金もなく、生活保護や金融所得だけがある年)は、全員同じ値。
  // それ以外は、全員同じ値(比は1、割合は制度の値 R の assumed_spending_shares)。
  // 返す値: kind("average"、"income"、"retired")、xMan(年収、万円)、ratio(全員同じ値に対する比)、propensity、standard、reduced。
  function consumptionRule(mode, income, retired, R = P) {
    const C = mode === "income" ? root.NC_CONSUMPTION : null;
    const base = D.public.consumption_propensity, sh = R.consumption_tax.assumed_spending_shares;
    const rule = (kind, xMan, ratio, standard, reduced) => ({ kind, xMan, ratio, propensity: base * ratio, standard, reduced });
    if (C && retired) {
      const r = C.retired[C.rule.retired];
      return Object.assign(rule("retired", null, r.ratio, C.retired_shares.standard, C.retired_shares.reduced), { label: r.label });
    }
    if (C && income > 0) {
      const S = seriesOf(C, C.rule.default), x = income / 10000;
      return Object.assign(rule("income", x, interpolate(S.x_man, S.ratio, x), interpolate(S.x_man, S.standard, x), interpolate(S.x_man, S.reduced, x)), { label: S.label });
    }
    return rule("average", null, 1, sh.standard, sh.reduced);
  }

  // 消費税。手取りに消費の割合をかけ、標準税率と軽減税率の支出に分ける。
  // rule は、消費の割合と、標準税率、軽減税率の対象の割合(consumptionRule の返す値)。省略すると、全員同じ値。
  function consumptionTax(disposable, R = P, rule = null) {
    const c = R.consumption_tax, u = rule || consumptionRule("average", 0, false, R);
    const spending = Math.max(0, disposable) * u.propensity;
    const std = spending * u.standard / (1 + c.standard.total);
    const red = spending * u.reduced / (1 + c.reduced.total);
    return {
      spending, std, red, rule: u,
      national: std * c.standard.national + red * c.reduced.national,
      local: std * c.standard.local + red * c.reduced.local,
    };
  }

  function laborShare(industry, size) {
    if (industry === "FIN") return D.labor.finance;
    const ind = D.labor.industries[industry].by_size;
    if (ind[size] != null) return ind[size];
    if (ind["26"] != null) return ind["26"];           // その業種の全規模
    return D.labor.industries["104"].by_size[size];   // 全産業の同じ規模
  }

  // --- 会社ごとの値(docs/method.md の 4.5) ---
  // site/company.json の1行(配列)を、項目の名前がある形にする。header は、そのファイルの rows のほかの部分(keys、standards、profitKinds)。
  // 返す値: { code, name, periodEnd(決算期の年と月), standard(会計基準の名前), prepared(連結財務諸表を作っているか), holding(持株会社の印),
  //   salary(平均年間給与), personnel(1人当たりの人件費), consolidated と parent: { employees(従業員数), profit(利益), profitItem(利益の種類) } }。
  // 連結財務諸表を作っていない会社の consolidated は null。金額は円。
  function companyRow(header, row) {
    if (!header || !Array.isArray(header.keys) || !Array.isArray(row)) return null;
    const v = {};
    header.keys.forEach((k, i) => { v[k] = row[i]; });
    const kind = (i) => (i != null && header.profitKinds ? header.profitKinds[i] || null : null);
    const flags = Number(v.flags) || 0, prepared = !!(flags & 1);
    return { code: v.code, name: v.name, periodEnd: v.period, standard: (header.standards && header.standards[v.standard]) || v.standard || "",
      prepared, holding: !!(flags & 2), salary: v.salary, personnel: v.personnel,
      consolidated: prepared ? { employees: v.employees, profit: v.profit, profitItem: kind(v.profitKind) } : null,
      parent: { employees: v.parentEmployees, profit: v.parentProfit, profitItem: kind(v.parentProfitKind) } };
  }

  // 1つの方法(連結か提出会社)の、人件費、付加価値、労働分配率。per は1人当たりの人件費、b は { employees, profit, profitItem }。
  // 人件費 = 1人当たりの人件費 × 従業員数。付加価値 = 人件費 + 利益。労働分配率 = 人件費 ÷ 付加価値。
  // 値が足りない場合と、付加価値が0以下の場合は、laborShare が null(計算できない)。
  function companyBasis(per, b) {
    const ok = (v) => typeof v === "number" && Number.isFinite(v);
    const out = { employees: null, profit: null, profitItem: null, personnel: null, valueAdded: null, laborShare: null, perEmployee: null };
    if (!b) return out;
    if (ok(b.employees) && b.employees > 0) out.employees = b.employees;
    if (ok(b.profit)) { out.profit = b.profit; out.profitItem = b.profitItem || null; }
    if (!ok(per) || !(per > 0) || out.employees == null || out.profit == null) return out;
    out.personnel = per * out.employees;
    out.valueAdded = out.personnel + out.profit;
    out.perEmployee = { personnel: per, profit: out.profit / out.employees, valueAdded: out.valueAdded / out.employees };
    if (out.valueAdded > 0) out.laborShare = out.personnel / out.valueAdded;
    return out;
  }

  const LEDGERS = ["work", "national", "local", "social"];
  const PUBLIC_LEDGERS = ["national", "local", "social"]; // 公的部門の3つ
  const sides = () => ({ received: {}, paid: {} });
  // これからの年の見込み(docs/method.md の 3.9)で、仕事をやめる年齢の初めの値
  const DEFAULT_RETIRE_AGE = 65;

  // 入力から、所属先ごとの受け取りと渡した額を出す。
  // 返す内容: books(項目ごとの累計と直近1年)、byAge(年齢ごとの項目別の額)、steps(直近1年の計算式)
  // internal は、この関数が自分を呼ぶときに渡す値(画面の、仮定を変えた場合の計算でも使う)。
  //   noLifetime: これからの年の見込みを計算しない。
  //   latestOnly: 現在の年齢の年だけを計算する(これからの年の1年分を出すときに使う。それより前の年の行は空になる)。
  //   spousePension: その年に、扶養していた配偶者が受け取る年金の額(これからの年の計算で渡す)。
  function compute(input, internal) {
    internal = internal || {};
    const age = D.year - input.birthYear;
    const edu = EDUCATION[input.education];
    // 働き始めた年齢。入力(input.startAge)が数でなければ、最終学歴から決める(docs/method.md の 3.3)。
    const givenStart = input.startAge != null && input.startAge !== "" ? Number(input.startAge) : NaN;
    const startAge = Number.isFinite(givenStart) ? Math.max(0, Math.round(givenStart)) : edu.start;
    const works = input.work !== "none";
    // 選べる仮定(docs/method.md の10章)。指定がなければ、初めの設定の計算をする。
    const opt = Object.assign({ commonAlloc: "equal", pensionRights: false, childrenShare: 0, roadScope: "municipal", history: false, spouseShare: 0, consumption: "income" }, input.options);
    opt.history = !!(opt.history && root.NC_HISTORY); // 過去の制度の表がない環境では、現在の制度を当てはめる
    // 消費の割合: "income"(年収の階級ごとの値)か "average"(全員同じ値)。年収の階級ごとの値の表がない環境と、ほかの値は、全員同じ値
    opt.consumption = opt.consumption === "income" && root.NC_CONSUMPTION ? "income" : "average";
    // 消費税の計算に使った、消費の割合(直近1年の値。消費がなければ null)
    let consumptionLatest = null;
    // 扶養していた配偶者の分を本人に足す割合(0、0.5、1)。数でない値と負の値は0、1より大きい値は1
    opt.spouseShare = Math.min(1, Math.max(0, Number(opt.spouseShare) || 0));
    const W = D.allocation.work_income_per_capita, PB = P.pension_benefit;
    const allShare = D.allocation.common_all_share; // 個人に切り分けられない支出のうち、全員のための支出の割合
    const commonEqual = { total: 0, latest: 0 }, commonScaled = { total: 0, latest: 0 };
    const rightsOn = opt.pensionRights && !input.pension; // すでに年金を受けている人は、入力した受給額だけを計上する
    // 本人の医療費が、同じ年齢の平均の何倍か(入力値。指定がなければ1)。全期間に同じ値を使う。子どもの分には使わない。
    const medRatio = Number.isFinite(input.medicalRatio) ? Math.max(0, input.medicalRatio) : 1;
    const medical = { ratio: medRatio, average: { total: 0, latest: 0 }, own: { total: 0, latest: 0 } };
    // 年金にかかる税、65歳以上の介護保険料、後期高齢者医療の保険料、働いていない年の国民健康保険、介護の給付について、画面に返す値。
    // latest は直近1年の計算の中身(当てはまらなければ null)。years は、それぞれを計上した年の数。
    const CP = P.care_premium_65_plus, LE = P.late_elderly_medical, NH = P.national_health_insurance;
    const NHI_PARTS = [["medical", "医療分"], ["support", "支援金分"], ["child", "子ども分"], ["care", "介護分"]];
    const elderly = { latest: { pension: null, care: null, lateElderly: null, nhi: null, premiumsInput: false },
      years: { pensionIncome: 0, carePremium: 0, lateElderly: 0, nhiNotWorking: 0, nhiBeforeLateElderly: 0, premiumsInput: 0 },
      careBenefit: { total: 0, latest: 0 } };
    const lastWorkAge = works ? age : (input.stopAge != null ? input.stopAge - 1 : -1);
    const refAge = Math.max(startAge, Math.min(lastWorkAge, age));
    const books = {}, byAge = [], steps = [];
    for (const k of LEDGERS) books[k] = sides();
    const step = (ledger, side, label, formula, amount) => steps.push({ ledger, side, label, formula, amount });

    function add(ledger, side, label, amount, a) {
      if (!amount) return;
      const item = books[ledger][side][label] || (books[ledger][side][label] = { total: 0, latest: 0 });
      item.total += amount;
      if (a === age) item.latest += amount;
      const row = byAge[a][ledger][side];
      row[label] = (row[label] || 0) + amount;
    }

    // 年金の年額のうち、保険料を納めた年ごとに増えた分の合計(docs/method.md の 7.3 と同じ式)。
    // earnings は報酬比例の分、basic は基礎年金の分、spouseBasic は扶養していた配偶者の基礎年金の分(第3号被保険者の期間の分)。
    // これからの年の年金の額を出すのに使う(3.9)。年金の受給権を受け取りに入れるかどうかによらず、足し上げる。
    const accrual = { earnings: 0, basic: 0, spouseBasic: 0 };

    // --- 扶養していた配偶者(docs/method.md の 3.10) ---
    // input.spouse = { dependent: true, fromAge, toAge }。本人が fromAge 歳の年から toAge 歳の年まで、収入のない配偶者を扶養していたとする。
    // toAge の指定がなければ現在まで。fromAge が数でなければ、配偶者の入力を使わない。配偶者の年齢は、本人と同じとみなす。
    // items は、配偶者の分として計算した項目(割合をかける前の額)。deduction は、配偶者控除で減った税の額(控除の額の表がなければ null)。
    const ageOr = (v) => (v != null && v !== "" && Number.isFinite(Number(v)) ? Math.round(Number(v)) : null);
    const spIn = input.spouse && typeof input.spouse === "object" && input.spouse.dependent ? input.spouse : null;
    const spFrom = spIn ? ageOr(spIn.fromAge) : null, spTo = spIn ? ageOr(spIn.toAge) : null;
    const spouse = spFrom == null ? null : {
      fromAge: Math.max(0, spFrom), toAge: Math.min(age, spTo != null ? spTo : age), toAgeGiven: spTo, share: opt.spouseShare, years: 0,
      items: {}, pensionMonths: 0,
      deduction: P.spouse_deduction ? { incomeTax: { total: 0, latest: 0 }, residentTax: { total: 0, latest: 0 }, years: 0 } : null,
    };
    function addSpouse(ledger, side, label, amount, a) {
      if (!amount) return;
      const it = spouse.items[label] || (spouse.items[label] = { ledger, side, total: 0, latest: 0 });
      it.total += amount;
      if (a === age) it.latest += amount;
      if (opt.spouseShare) add(ledger, side, `配偶者の分: ${label}`, amount * opt.spouseShare, a);
    }

    // その年齢での基準額(年収、または自営業の付加価値)。現在の額を賃金統計の比で過去に延ばす。
    // 過去の年収の入力がある場合(profile)は、入力した点と現在の点の間を、年齢について直線で補う。
    // 最も若い点より前は、その点の額に賃金統計の比をかけて延ばす(docs/method.md の 3.3)。
    let profile = null;
    function scaled(base, a) {
      if (a < startAge || a > lastWorkAge) return 0;
      if (!profile) return base * averageIncome(input.education, a) / averageIncome(input.education, refAge);
      const first = profile[0];
      if (a <= first.age) return a === first.age ? first.level : first.level * averageIncome(input.education, a) / averageIncome(input.education, first.age);
      for (let i = 1; i < profile.length; i++) {
        const lo = profile[i - 1], hi = profile[i];
        if (a <= hi.age) return a === hi.age ? hi.level : lo.level + (hi.level - lo.level) * (a - lo.age) / (hi.age - lo.age);
      }
      return profile[profile.length - 1].level;
    }

    // 住んでいる場所。市区町村を選んだ場合は市区町村の指数、選ばなければ都道府県の平均の指数を使う。
    function place(prefCode, muniCode) {
      const pr = prefCode && D.public.pref[prefCode];
      const row = muniCode && root.NC_MUNI && (root.NC_MUNI.pref[muniCode.slice(0, 2) + "000"] || []).find((r) => r[0] === muniCode);
      if (!row) return pr || null;
      const perCapita = {};
      root.NC_MUNI.keys.forEach((k, i) => { perCapita[k] = row[4 + i]; });
      return { name: (pr ? pr.name : "") + row[1], index: row[2], common: Math.round(D.public.local_common_per_capita_national * row[2]),
        muni: { code: row[0], name: row[1], population: row[3], perCapita } };
    }
    const roadOf = (r) => (r && Number.isFinite(r.metersPerPerson) ? r : null);
    // 住んだ場所の期間の一覧。各要素は { fromAge, pref, muni, road }。fromAge はその場所に住み始めた年齢。
    // road は住所から割り出した道路の長さ(1人当たり、m)。その場所に住んでいる年に、市区町村の平均の道路の費用と入れ替える。
    let list, hadGrown = false;
    const given = (Array.isArray(input.places) ? input.places : []).map((p, i) => [p, i]).filter(([p]) => p && typeof p === "object");
    if (given.length) {
      list = given.map(([p, i]) => ({ fromAge: Math.max(0, Math.round(Number(p.fromAge)) || 0), pref: p.pref || null, muni: p.muni || null, road: p.road, source: i }));
    } else {
      // 期間の一覧がない入力(現在の場所と、17歳まで住んだ場所)は、同じ意味の一覧に直す。
      // 17歳までの場所(都道府県か住所)の入力があれば、0〜17歳はその場所、18歳からは現在の場所。なければ全期間が現在の場所。
      const now = { fromAge: 0, pref: input.pref || null, muni: input.muni || null, road: input.road, source: 0 };
      hadGrown = !!(input.prefGrown && place(input.prefGrown, input.muniGrown));
      const grown = hadGrown ? { pref: input.prefGrown, muni: input.muniGrown || null } : { pref: now.pref, muni: now.muni };
      list = hadGrown || roadOf(input.roadGrown)
        ? [Object.assign({ fromAge: 0, road: input.roadGrown, source: 0 }, grown), Object.assign(now, { fromAge: 18, source: 1 })] : [now];
    }
    // fromAge の昇順に並べる(同じ値は入力の順)。年齢 a の年の場所は、fromAge ≤ a である最後の要素。最初の要素は0歳からとする。
    const periods = list.map((p, i) => [p, i]).sort((x, y) => x[0].fromAge - y[0].fromAge || x[1] - y[1])
      .map(([p]) => Object.assign(p, { place: place(p.pref, p.muni), road: roadOf(p.road) }));
    periods[0].fromAge = 0;
    periods.forEach((p, i) => { p.toAge = Math.min(age, i + 1 < periods.length ? periods[i + 1].fromAge - 1 : age); });
    // 受け取った額を各年の値にする場合(docs/method.md の 8.8)に使う、期間ごとの値。
    // prefCode: その場所の都道府県のコード(市区町村を選んだ場合は、その市区町村がある都道府県)。
    // muniRatio: 現在の市区町村の指数 ÷ 現在の都道府県の指数(市区町村を選んでいなければ1)。年ごとの都道府県の指数にかける。
    for (const p of periods) {
      const muniPref = p.place && p.place.muni ? p.place.muni.code.slice(0, 2) + "000" : null;
      p.prefCode = muniPref || (p.place ? p.pref : null);
      const prefNow = muniPref && D.public.pref[muniPref] ? D.public.pref[muniPref].index : null;
      p.muniRatio = prefNow ? p.place.index / prefNow : 1;
    }
    const periodAt = (a) => { let k = 0; for (let i = 1; i < periods.length && periods[i].fromAge <= a; i++) k = i; return periods[k]; };
    // 現在の場所は最後の要素、育った場所は最初の要素(要素が2つ以上ある場合)
    const current = periods[periods.length - 1], first = periods.length > 1 ? periods[0] : null;
    const pref = current.place, road = current.road;
    const localCommon = pref ? pref.common : D.public.local_common_per_capita_national;
    const roadAverageOf = (pl) => (pl && pl.muni ? pl.muni.perCapita.roads
      : root.NC_MUNI ? root.NC_MUNI.national.roads : D.place.road_unit * D.place.road_national_m_per_person);
    const roadInfo = (r, pl) => (r ? { metersPerPerson: r.metersPerPerson, own: r.metersPerPerson * D.place.road_unit, average: roadAverageOf(pl),
      pipe: r.metersPerPerson * D.place.pipe_unit, sewer: r.metersPerPerson * D.place.sewer_unit, all: opt.roadScope === "all",
      power: r.metersPerPerson * D.place.power_unit, // 配電線(架空線)の建設費の目安。年額ではない。収支には入れない
      prefectural: r.prefectural || 0, national: r.national || 0,
      ownPrefectural: (r.prefectural || 0) * D.place.pref_unit, ownNational: (r.national || 0) * D.place.national_unit } : null);
    const E = P.education, S = P.employee_social_insurance, C = P.consumption_tax;
    // --- 受け取った額を各年の値にする(「その年の制度で計算する」を選び、年ごとの系列 NC_RECEIPTS がある場合。docs/method.md の 8.8) ---
    // 系列の値は名目の額なので、消費者物価指数(D.cpi)で現在の物価に直す。
    const RH = opt.history && root.NC_RECEIPTS && D.cpi ? root.NC_RECEIPTS : null;
    // y 年の名目の額を現在の物価に直す係数 = 消費者物価指数(最新年) ÷ 消費者物価指数(y)。指数がない年は、端の年の指数を使う
    const priceFactor = (y) => D.cpi.values[D.cpi.last - D.cpi.first] / D.cpi.values[Math.min(D.cpi.last, Math.max(D.cpi.first, y)) - D.cpi.first];
    // 系列(first の年度から1年ずつの配列)の y 年の値を、現在の物価に直した額。
    // 系列か物価の指数がない前の年は、両方がある最初の年度の額を、その年度の物価で直した額(実質の額を固定)。
    // 系列の最後の年度より後の年は、最後の年度の名目の額を、その年の物価で直した額。
    const seriesAt = (values, first, last, y) => {
      const lo = Math.max(first, D.cpi.first);
      return y < lo ? values[lo - first] * priceFactor(lo) : values[Math.min(y, last) - first] * priceFactor(y);
    };
    // y 年の、その場所の指数。都道府県の指数は年ごとの値(範囲の外の年は端の年度の値)。市区町村は、現在の比(muniRatio)をかける
    const placeIndexAt = (period, y) => {
      const k = period.prefCode ? RH.pref.codes.indexOf(period.prefCode) : -1;
      if (k < 0) return period.place ? period.place.index : 1;
      return RH.pref.index[Math.min(RH.pref.last, Math.max(RH.pref.first, y)) - RH.pref.first][k] * period.muniRatio;
    };
    const kind = works ? input.work : "employee"; // 働いていない人の過去の勤めは会社員として扱う
    const industry = works && input.work === "employee" ? input.industry : "104";
    const size = works && input.work === "employee" ? input.size : "26";
    const share = kind === "employee" ? laborShare(industry, size) : null;

    // --- 会社ごとの労働分配率(docs/method.md の 4.5) ---
    // input.company = { code(証券コードの4文字), fromAge(その会社で働き始めた年齢。指定がなければ、働き始めた年齢) }。
    // 会社の値は、internal.company か input.companyData で受け取る(companyRow が返す形)。この関数の中では、ファイルを読み込まない。
    // input.options.companyBasis は、会社の値の出し方: "default"(連結財務諸表を作っている会社は連結、作っていない会社は提出会社)、
    // "consolidated"(連結の方法)、"parent"(提出会社の方法)。ほかの値と、指定がない場合は "default"。
    // 会社員で、選んだ方法の労働分配率が計算できる場合に、fromAge 歳以後の年の寄与を、業種と規模の平均の代わりに、会社の労働分配率で計算する。
    // 公務員、自営業、働いていない人では、会社の指定を使わない(company は null)。
    const companyIn = input.work === "employee" && input.company && typeof input.company === "object" && input.company.code != null ? input.company : null;
    const companyData = companyIn ? internal.company || input.companyData || null : null;
    let company = null;
    if (companyData && typeof companyData === "object" && String(companyData.code) === String(companyIn.code)) {
      const requested = opt.companyBasis === "consolidated" || opt.companyBasis === "parent" ? opt.companyBasis : "default";
      const basis = requested === "default" ? (companyData.prepared ? "consolidated" : "parent") : requested;
      const consolidated = companyBasis(companyData.personnel, companyData.prepared ? companyData.consolidated : null);
      const parent = companyBasis(companyData.personnel, companyData.parent);
      const chosen = basis === "consolidated" ? consolidated : parent;
      const from = ageOr(companyIn.fromAge);
      // used: 会社の労働分配率を計算に使ったか(選んだ方法で計算できたか)。years: 現在までの年のうち、会社の労働分配率を使った年の数。
      // industryShare: 業種と規模の平均の労働分配率(fromAge より前の年と、計算できない場合に使う値)。
      // perEmployee: 選んだ方法の、1人当たりの人件費、利益、付加価値。salary は平均年間給与。
      company = { code: String(companyData.code), name: companyData.name, periodEnd: companyData.periodEnd, standard: companyData.standard,
        prepared: !!companyData.prepared, requestedBasis: requested, basis, laborShare: chosen.laborShare, used: chosen.laborShare != null,
        consolidated, parent, profitItem: chosen.profitItem, holding: !!companyData.holding, industryShare: share,
        salary: Number.isFinite(companyData.salary) ? companyData.salary : null,
        personnelPerEmployee: Number.isFinite(companyData.personnel) ? companyData.personnel : null,
        perEmployee: chosen.perEmployee, fromAge: from != null ? Math.max(0, from) : startAge, fromAgeGiven: from != null, years: 0 };
    }
    // その年齢の年に、会社の労働分配率を使うか
    const byCompany = (a) => !!company && company.used && a >= company.fromAge;

    // --- 過去の年収の入力(docs/method.md の 3.3) ---
    // input.incomeHistory の各要素は { age, income }。income は、その年齢の年の、当時の額面の年収(自営業は付加価値)。
    // 当時の額を、賃金の指数の比で今の賃金の水準の額に直す(level)。NC_HISTORY がない環境では、直さない。
    // 使わない点: 数でない値と負の値(invalid)、働いた期間がない(noWork)、働き始めた年齢より前(beforeStart)、
    // 最後に働いた年より後(afterLast)、現在の年収を入れた年と同じ年齢(current)、同じ年齢の行が後にある(duplicate)。
    const anchorBase = kind === "self" ? input.valueAdded : (works ? input.income : input.lastIncome || 0);
    const anchorLevel = Number.isFinite(anchorBase) && anchorBase > 0 ? anchorBase : 0;
    const givenHistory = Array.isArray(input.incomeHistory) ? input.incomeHistory : [];
    let incomeHistory = null;
    if (givenHistory.length) {
      const H = root.NC_HISTORY;
      // その年の賃金の指数 ÷ 最新年の指数。表より前の年は表の最初の年、表より後の年は1(8.1 の名目の年収と同じ係数)
      const wageFactor = (year) => (!H || year > H.last ? 1 : H.years[Math.max(H.first, year)].nf);
      const numOf = (v) => (v == null || v === "" ? NaN : Number(v));
      const byPointAge = new Map(), ignored = [];
      givenHistory.forEach((pt, i) => {
        const ok = pt && typeof pt === "object";
        const rawAge = ok ? numOf(pt.age) : NaN, income = ok ? numOf(pt.income) : NaN;
        const a = Math.round(rawAge);
        const skip = (reason) => ignored.push({ source: i, age: Number.isFinite(rawAge) ? a : null, income: Number.isFinite(income) ? income : null, reason });
        if (!Number.isFinite(rawAge) || !Number.isFinite(income) || income < 0) return skip("invalid");
        if (startAge > lastWorkAge) return skip("noWork");
        if (a < startAge) return skip("beforeStart");
        if (a > Math.min(lastWorkAge, age)) return skip("afterLast");
        if (a === refAge) return skip("current");
        const before = byPointAge.get(a);
        if (before) ignored.push({ source: before.source, age: a, income: before.income, reason: "duplicate" });
        const year = input.birthYear + a, factor = wageFactor(year);
        byPointAge.set(a, { source: i, age: a, year, income, factor, level: income / factor });
      });
      const used = Array.from(byPointAge.values()).sort((x, y) => x.age - y.age);
      if (used.length) profile = used.concat([{ age: refAge, level: anchorLevel }]);
      // used: 計算に使った点(年齢の順)。ignored: 使わなかった点と理由。source は入力の配列での位置。
      // anchorAge と anchorIncome: 現在の年収(働いていない人は、やめる直前の年収)を当てた年齢と額。adjusted: 賃金の指数で直したか。
      incomeHistory = { used, ignored: ignored.sort((x, y) => x.source - y.source), anchorAge: refAge, anchorIncome: anchorLevel,
        adjusted: !!H, wageLatest: H ? H.wage_latest : null };
    }

    for (let a = 0; a <= age; a++) {
      const now = a === age;
      byAge[a] = { age: a, year: input.birthYear + a, base: 0 };
      for (const k of LEDGERS) byAge[a][k] = sides();
      if (internal.latestOnly && !now) continue;
      // この年に、配偶者を扶養していたか
      const spOn = !!spouse && a >= spouse.fromAge && a <= spouse.toAge;

      // その年齢での年収(自営業は付加価値)
      // 数でない入力と負の入力は0として扱う(負のままだと、所得に比例させて配る受け取りが負になる)
      const rawBase = scaled(anchorBase, a);
      const base = Number.isFinite(rawBase) && rawBase > 0 ? rawBase : 0;
      byAge[a].base = base;
      // 年収を入力した年には、入力した額(当時の額)も持たせる(年ごとの表に出す)
      const entered = incomeHistory && incomeHistory.used.find((pt) => pt.age === a);
      if (entered) byAge[a].entered = entered.income;
      // 渡した額をその年の制度で計算する場合(docs/method.md の 8.1): その年の制度 R、名目にする係数 nf、現在の物価に直す係数 rf。
      // 選んでいない場合と直近の年は、R = P、nf = rf = 1 で、これまでと同じ計算になる。
      const hist = opt.history && !now ? regime(byAge[a].year) : null;
      const R = hist ? hist.R : P, nf = hist ? hist.nominal : 1, rf = hist ? hist.real : 1;
      const nominal = base * nf; // その年の名目の年収(自営業は付加価値)
      if (hist) { byAge[a].nominal = nominal; byAge[a].real = nominal * rf; byAge[a].regimeYear = hist.year; }

      // --- 受け取り: 個人に切り分けられない支出 ---
      // 配り方: equal は人口で均等に割る(倍率1)。income は仕事の所得に比例させる(倍率 = 本人の所得 ÷ 1人当たりの所得)。
      // mixed は、全員のための支出の分だけ所得に比例させ、残りを均等に割る。
      const ratio = base / W;
      const factor = opt.commonAlloc === "income" ? ratio : opt.commonAlloc === "mixed" ? allShare * ratio + (1 - allShare) : 1;
      const incomeText = `本人の仕事の所得${yen(base)} ÷ 人口1人当たりの仕事の所得${yen(W)}`;
      const ratioText = opt.commonAlloc === "income" ? ` × (${incomeText})`
        : opt.commonAlloc === "mixed" ? ` × (全員のための支出の割合${pc(allShare)} × ${incomeText} + それ以外の割合${pc(1 - allShare)})` : "";
      // その年に住んでいた場所と、その住所から割り出した道路
      const period = periodAt(a), pf = period.place, rd = period.road;
      // 受け取った額を各年の値にする年(西暦)。現在の水準を使う年は null
      const recvYear = RH && hist ? byAge[a].year : null;
      if (recvYear) byAge[a].receiptsYear = recvYear;
      // 国の分と、自治体の分(全国平均)の、人口1人当たりの額。各年の値にする年は、その年度の額を現在の物価に直した額
      const centralPC = recvYear ? seriesAt(RH.central.per_capita, RH.central.first, RH.central.last, recvYear) : D.public.central_common_per_capita;
      const localNational = recvYear ? seriesAt(RH.local.per_capita, RH.local.first, RH.local.last, recvYear) : D.public.local_common_per_capita_national;
      const lc = recvYear ? localNational * placeIndexAt(period, recvYear) : pf ? pf.common : D.public.local_common_per_capita_national;
      // 道路の費用にかける比: その年の1人当たりの額(現在の物価)÷ 現在の額。道路の単価の年ごとの値がないので、この比で縮める
      const localScale = recvYear ? localNational / D.public.local_common_per_capita_national : 1;
      const centralScale = recvYear ? centralPC / D.public.central_common_per_capita : 1;
      const perCapita = centralPC + lc;
      commonEqual.total += perCapita; commonScaled.total += perCapita * ratio;
      if (now) { commonEqual.latest += perCapita; commonScaled.latest += perCapita * ratio; }
      if (rd) {
        const rdOwn = rd.metersPerPerson * D.place.road_unit * localScale, rdAvg = roadAverageOf(pf) * localScale;
        // 個人に切り分けられない支出に入っている平均の道路の費用を引き、本人の分を足す
        const included = rdAvg * (opt.commonAlloc === "income" ? ratio : 1);
        add("local", "received", "住所から割り出した道路の費用", rdOwn, a);
        add("local", "received", "平均の道路の費用(差し引き)", -included, a);
        if (now) {
          step("local", "received", "住所から割り出した道路の費用",
            `本人に割り当たる市区町村道${rd.metersPerPerson.toFixed(1)}m × 1m当たりの市町村道の事業費${yen(D.place.road_unit)}(${D.place.road_year}年度)`, rdOwn);
          step("local", "received", "平均の道路の費用(差し引き)",
            `${pf && pf.muni ? pf.muni.name : "全国の市区町村"}の1人当たり道路橋りょう費${yen(rdAvg)}`
            + (opt.commonAlloc === "income" ? ` × (${incomeText})` : "") + "。個人に切り分けられない支出に入っている分", -included);
        }
        if (opt.roadScope === "all") {
          // 国道と都道府県道も同じ規則で割り当てる。国道は国、都道府県道は自治体の受け取りに入れる。
          const f = opt.commonAlloc === "income" ? ratio : 1, RD = D.place;
          const ownP = (rd.prefectural || 0) * RD.pref_unit * localScale, ownN = (rd.national || 0) * RD.national_unit * centralScale;
          add("local", "received", "住所から割り出した都道府県道の費用", ownP, a);
          add("local", "received", "平均の都道府県道の費用(差し引き)", -RD.pref_avg * localScale * f, a);
          add("national", "received", "住所から割り出した国道の費用", ownN, a);
          add("national", "received", "平均の国道の費用(差し引き)", -RD.national_avg * centralScale * f, a);
          if (now) {
            step("local", "received", "住所から割り出した都道府県道の費用",
              `本人に割り当たる都道府県道${(rd.prefectural || 0).toFixed(1)}m × 1m当たりの事業費${yen(RD.pref_unit)}`, ownP);
            step("local", "received", "平均の都道府県道の費用(差し引き)", `都道府県道の事業費 ÷ 人口 = ${yen(RD.pref_avg)}`, -RD.pref_avg * f);
            step("national", "received", "住所から割り出した国道の費用",
              `本人に割り当たる国道${(rd.national || 0).toFixed(1)}m × 1m当たりの事業費${yen(RD.national_unit)}`, ownN);
            step("national", "received", "平均の国道の費用(差し引き)", `国道の事業費 ÷ 人口 = ${yen(RD.national_avg)}`, -RD.national_avg * f);
          }
        }
      }
      add("national", "received", "個人に切り分けられない支出", centralPC * factor, a);
      add("local", "received", "個人に切り分けられない支出", lc * factor, a);
      if (now) {
        step("national", "received", "個人に切り分けられない支出",
          `国が直接支払った額(大学の分を除く)${yen(D.public.central_common_total)} ÷ 総人口${D.public.population.toLocaleString("ja-JP")}人${ratioText}`,
          D.public.central_common_per_capita * factor);
        step("local", "received", "個人に切り分けられない支出",
          (pf ? `全国平均の1人当たりの額${yen(D.public.local_common_per_capita_national)} × ${pf.name}の指数${pf.index}`
            : "全国平均の1人当たりの額") + ratioText, lc * factor);
      }

      // --- 受け取り: 学校 ---
      const stage = a >= 6 && a <= 11 ? "elementary" : a >= 12 && a <= 14 ? "junior_high"
        : a >= 15 && a <= 17 && edu.high ? "high" : null;
      if (stage) {
        const type = input.school[stage];
        let amount;
        // 公立の小学校と中学校は、その年に住んでいた市区町村の1人当たりの経費を使う(市区町村を選んだ場合)
        const local = stage !== "high" && pf && pf.muni && root.NC_SCHOOL && root.NC_SCHOOL.muni[pf.muni.code];
        // 各年の値にする年は、その年度の全国平均(現在の物価)に、「現在の市区町村の額 ÷ 現在の全国平均」の比をかける
        const localCost = local ? local[stage === "elementary" ? 0 : 1] : D.public.school[stage];
        const publicCost = recvYear
          ? seriesAt(RH.school[stage], RH.school.first, RH.school.last, recvYear) * (localCost / D.public.school[stage]) : localCost;
        if (type === "public") amount = publicCost;
        else if (stage === "high") amount = E.private_high_school_subsidy_per_student_yen + E.high_school_tuition_support_cap_yen;
        else amount = E.private_junior_high_subsidy_per_student_yen;
        const name = { elementary: "小学校", junior_high: "中学校", high: "高校" }[stage];
        add("local", "received", `${type === "public" ? "公立" : "私立"}${name}`, amount, a);
        if (now) step("local", "received", `${type === "public" ? "公立" : "私立"}${name}`,
          type === "public" ? (local ? `${pf.muni.name}の児童生徒1人当たりの経費(全国平均は${yen(D.public.school[stage])})` : "在学者1人当たりの学校教育費(全国平均)")
            : "生徒1人当たりの補助の単価(高校は就学支援金の上限額を加える)", amount);
      }
      if (inRange(a, edu.univ) && input.university !== "public") {
        const label = input.university === "national" ? "国立大学への支出" : "私立大学への補助";
        add("national", "received", label, D.public.university[input.university], a);
        if (now) step("national", "received", label, "国の予算額 ÷ 学生数", D.public.university[input.university]);
      }

      // --- 受け取り: 医療、年金、生活保護 ---
      const med = D.medical.by_age[group(MEDICAL_GROUPS, a)];
      // 各年の値にする年は、年齢階級別の額に、その年度の保険の給付の水準の比(年齢構成の変化を除いた比)をかけ、現在の物価に直す
      const medAverage = med.benefit * (recvYear ? seriesAt(RH.medical.benefit_ratio_adj, RH.medical.first, RH.medical.last, recvYear) : 1);
      const medOwn = medAverage * medRatio;
      add("social", "received", "医療の給付", medOwn, a);
      medical.average.total += medAverage; medical.own.total += medOwn;
      if (now) { medical.average.latest += medAverage; medical.own.latest += medOwn; }
      const pension = input.pension && a >= input.pension.startAge ? input.pension.annual : 0;
      const welfare = input.welfare && a >= input.welfare.startAge ? input.welfare.annual : 0;
      add("social", "received", "年金", pension, a);
      add("local", "received", "生活保護", welfare, a);
      // 介護の給付: その年齢階級の、人口1人当たりの保険給付額(40歳未満は0)。全員に平均の額を当てる。医療費の割合(medRatio)は使わない。
      // 「その年の制度で計算する」場合は、介護保険の制度が始まる前の年には計上しない。
      const careGroup = careBenefit(a);
      const careGiven = hist && byAge[a].year < CP.since_year ? 0 : careGroup.benefit;
      add("social", "received", "介護の給付(年齢別の平均)", careGiven, a);
      elderly.careBenefit.total += careGiven;
      if (now) {
        elderly.careBenefit.latest += careGiven;
        step("social", "received", "医療の給付",
          `${group(MEDICAL_GROUPS, a)}の1人当たり国民医療費${yen(med.per_capita)} × 保険が給付した割合${pc(med.share)}`
          + (medRatio !== 1 ? ` × 平均に対する本人の医療費の割合${pc(medRatio)}(入力値)` : ""), medOwn);
        if (careGiven) step("social", "received", "介護の給付(年齢別の平均)",
          `${careGroup.label}の介護保険の保険給付額 ÷ その年齢階級の総人口(${D.care.year}年度)。介護を受けていない人を含む1人当たりの額`, careGiven);
        if (pension) step("social", "received", "年金", "入力値", pension);
        if (welfare) step("local", "received", "生活保護", "入力値", welfare);
      }

      // --- 仕事 ---
      let cash = (pension + welfare) / rf; // 手元に入る額(その年の名目の額)。消費税の計算に使う
      // workIncome は仕事の所得(給与所得、または事業の所得)。公的年金等の雑所得を足した額が、合計所得金額(totalIncome)になる。
      let insurance = 0, taxes = null, businessTax = 0, workIncome = 0;
      // 年金の受給権のうち、この年に増えた分(年額)。保険料を納めた年にだけ増える。
      let rightEarnings = 0, rightBasic = 0, pensionBaseNow = 0;
      // 公的年金等の雑所得 = 年金の受給額 − 公的年金等控除。年金の受給額(入力値)は現在の物価の額なので、その年の名目の額に戻して表に当てる。
      // 所得を申告している場合だけ、税と保険料の計算に使う。
      const pensionNominal = pension / rf;
      const pin = input.filed && pensionNominal > 0 ? pensionIncome(pensionNominal, a, R) : null;
      const misc = pin ? pin.income : 0;
      if (pin) elderly.years.pensionIncome++;
      if (now && pin) {
        elderly.latest.pension = pin;
        step("national", "paid", "公的年金等の雑所得(計算の前提)",
          `年金の受給額${yen(pensionNominal)} − 公的年金等控除${yen(pin.deduction)}(${pin.senior ? "65歳以上" : "65歳未満"}の表)`, misc);
      }
      const selfYear = kind === "self" && a >= startAge && a <= lastWorkAge; // 自営業で、事業をしている年
      const idle = !selfYear && !(base > 0);                                // 働いていない年(会社員と公務員の年収が0の年を含む)
      // 働いていない人が入力した保険料を使う年。この年には、国民健康保険、65歳以上の介護保険料、後期高齢者医療の保険料を計算しない。
      const usesInput = !!(idle && a >= 20 && !works && input.premiums && a > lastWorkAge);
      // 「その年の制度で計算する」場合は、制度が始まる前の年には、65歳以上の介護保険料を計上せず、
      // 75歳以上の後期高齢者医療の保険料の代わりに、国民健康保険の保険料を計算する。
      const careOn = a >= CP.min_age && !(hist && byAge[a].year < CP.since_year);
      const lateOn = a >= LE.min_age && !(hist && byAge[a].year < LE.since_year);
      const oldNhi = a >= LE.min_age && !lateOn;
      // 国民健康保険を、医療分、支援金分、子ども分、介護分に分けて計上する。計算式には、実際の計算と同じ順に、
      // 所得割の対象になる額(所得 − 基礎控除。0円未満は0円)、均等割、上限を書く。
      const bookNhi = (si, income, incomeNote) => {
        for (const [k, name] of NHI_PARTS) {
          add("social", "paid", `国民健康保険(${name})`, si[k] * rf, a);
          if (!now || !si[k]) continue;
          const raw = si.base * NH.income_rate[k] + NH.per_capita_yen[k];
          step("social", "paid", `国民健康保険(${name})`,
            (income > NH.base_deduction ? `(所得${yen(income)}${incomeNote} − ${yen(NH.base_deduction)})`
              : `所得割の対象になる額0円(所得${yen(income)}${incomeNote}が${yen(NH.base_deduction)}以下のため)`)
            + ` × ${pc(NH.income_rate[k])} + 均等割${yen(NH.per_capita_yen[k])}`
            + (raw > NH.cap_yen[k] ? ` = ${yen(raw)}。上限の${yen(NH.cap_yen[k])}を超えるので、上限の額とする` : `。上限${yen(NH.cap_yen[k])}`), si[k]);
        }
      };

      // 自営業は、事業をしている年(働き始めた年齢から現在まで)に、付加価値が0でも国民年金と国民健康保険の保険料を計上する
      // (docs/method.md の 7.1)。付加価値が0の年には、付加価値、税、消費税は出てこない。
      if (selfYear) {
        add("work", "paid", "付加価値", nominal * rf, a);
        if (now && base > 0) step("work", "paid", "付加価値", "売上 − 仕入 − 外部に支払った経費 − 減価償却費(入力値から計算)", base);
        cash += nominal;
        workIncome = nominal;
        if (input.filed) {
          // 国民健康保険の所得は、事業の所得と公的年金等の雑所得の合計。75歳以上の年は、後期高齢者医療の保険料を下で計算する
          const si = selfInsurance(nominal + misc, a, R, oldNhi);
          insurance = si.pension + si.health;
          add("social", "paid", "国民年金", si.pension * rf, a);
          if (now && si.pension) step("social", "paid", "国民年金", `月額${yen(P.national_pension.monthly_yen)} × 12`, si.pension);
          bookNhi(si, nominal + misc, misc ? `(事業の所得${yen(nominal)} + 公的年金等の雑所得${yen(misc)})` : "");
          if (si.health) { if (oldNhi) elderly.years.nhiBeforeLateElderly++; if (now) elderly.latest.nhi = "self"; }
          if (si.pension) rightBasic = PB.basic_full_monthly_yen * 12 * 12 / PB.basic_full_months;
          businessTax = R.business_tax.rate * Math.max(0, nominal - R.business_tax.owner_deduction);
          if (now && businessTax) step("local", "paid", "個人事業税",
            `(所得${yen(base)} − 事業主控除${yen(P.business_tax.owner_deduction)}) × ${pc(P.business_tax.rate)}`, businessTax);
        }
      } else if (base > 0) {
        const si = employeeInsurance(nominal, a, R);
        // 所得を申告していない場合は、社会保険に加入していないとみなし、会社負担の社会保険料を0とする(docs/method.md の 3.8)。
        // 人件費は額面の給与だけになり、社会保険の欄にも勤め先の欄にも保険料は出ない。
        const employer = input.filed ? si.employer : 0;
        const personnel = nominal + employer;
        // 労働分配率。会社を指定した年(その会社で働き始めた年齢以後)は会社の値、ほかの年は業種と規模の平均(docs/method.md の 4.5)
        const yearShare = byCompany(a) ? company.laborShare : share;
        if (byCompany(a)) company.years++;
        const contribution = kind === "public" ? personnel : personnel / yearShare;
        add("work", "received", "給与(額面)", nominal * rf, a);
        add("work", "received", "会社負担の社会保険料", employer * rf, a);
        add("work", "paid", "寄与(付加価値)", contribution * rf, a);
        cash += nominal;
        workIncome = employmentIncome(nominal, R);
        if (now) {
          step("work", "received", "給与(額面)", "入力値", base);
          if (input.filed) step("work", "received", "会社負担の社会保険料", "社会保険の欄の「会社分」の合計", employer);
          const cost = input.filed ? `人件費${yen(personnel)}` : `額面の給与${yen(personnel)}(申告していないので、会社負担の社会保険料は0)`;
          step("work", "paid", "寄与(付加価値)", kind === "public" ? `${cost}と同額(公務員)`
            : `${cost} ÷ 労働分配率${pc(yearShare)}${byCompany(a) ? `(${company.name}の値)` : ""}`, contribution);
        }
        if (input.filed) {
          insurance = si.employee;
          // 年金の受給権は受け取りの側なので、現在の制度と今の水準の年収から出す
          pensionBaseNow = hist ? employeeInsurance(base, a).pensionBase : si.pensionBase;
          rightEarnings = pensionBaseNow * PB.earnings_related_multiplier;
          if (inRange(a, PB.basic_ages)) rightBasic = PB.basic_full_monthly_yen * 12 * 12 / PB.basic_full_months;
          if (now) step("social", "paid", "月給と賞与(計算の前提)",
            `月給 = 年収 ÷ (12 + ${D.assumptions.bonus_months}) = ${yen(si.monthly)}。賞与 = ${yen(si.bonus)}(年2回に等分)`, 0);
          for (const [name, amount, baseAmount, rate] of si.split) {
            add("social", "paid", `${name}(本人分)`, amount / 2 * rf, a);
            add("social", "paid", `${name}(会社分)`, amount / 2 * rf, a);
            // 計算式の行の名前は、内訳の項目名(本人分、会社分)と同じにする。式は同じで、額は半分ずつ。
            if (now && amount) for (const who of ["本人分", "会社分"]) step("social", "paid", `${name}(${who})`,
              `保険料の対象になる額${yen(baseAmount)} × ${pc(rate)} = ${yen(amount)}。本人と会社が半分ずつ負担する。その${who}`, amount / 2);
          }
          add("social", "paid", "雇用保険(本人分)", si.employmentEmployee * rf, a);
          add("social", "paid", "雇用保険(会社分)", si.employmentEmployer * rf, a);
          add("social", "paid", "子ども・子育て拠出金(会社分)", si.childContribution * rf, a);
          add("social", "paid", "労災保険(会社分)", si.workersComp * rf, a);
          if (now) {
            step("social", "paid", "雇用保険(本人分)", `年収${yen(base)} × ${pc(S.employment.employee_rate)}`, si.employmentEmployee);
            step("social", "paid", "雇用保険(会社分)", `年収${yen(base)} × ${pc(S.employment.employer_rate)}`, si.employmentEmployer);
            if (si.childContribution) step("social", "paid", "子ども・子育て拠出金(会社分)",
              `厚生年金の対象になる額${yen(si.pensionBase)} × ${pc(S.child_contribution.employer_rate)}`, si.childContribution);
            step("social", "paid", "労災保険(会社分)", `年収${yen(base)} × ${pc(S.workers_compensation.employer_rate)}(全業種の平均)`, si.workersComp);
            step("national", "paid", "給与所得(計算の前提)", `年収${yen(base)} − 給与所得控除${yen(base - workIncome)}`, workIncome);
          }
        }
      } else if (usesInput) {
        insurance = input.premiums / rf; // 入力値は現在の物価の額として扱う
        add("social", "paid", "入力した保険料", input.premiums, a);
        elderly.years.premiumsInput++;
        if (now) { elderly.latest.premiumsInput = true; step("social", "paid", "入力した保険料", "入力値", insurance); }
      }

      const totalIncome = workIncome + misc; // 合計所得金額(給与所得または事業の所得 + 公的年金等の雑所得)
      // 所得の内訳を書いた文(計算式に使う)
      const incomeParts = [workIncome ? `${kind === "self" ? "事業の所得" : "給与所得"}${yen(workIncome)}` : "", misc ? `公的年金等の雑所得${yen(misc)}` : ""].filter(Boolean);
      const incomeNote = incomeParts.length > 1 ? `(${incomeParts.join(" + ")})` : misc ? "(公的年金等の雑所得)" : "";

      // --- 働いていない年の国民健康保険、75歳以上の後期高齢者医療の保険料、65歳以上の介護保険料 ---
      // 所得を申告している場合に計算する。本人が保険料を入力した年(usesInput)には計算しない。
      // 金額は、2026年の規則をその年の名目の所得に当てて出し、消費者物価指数で現在の物価に直す(国民健康保険と同じ扱い)。
      if (input.filed && !usesInput) {
        // 国民健康保険: 働いていない年のうち、65〜74歳の年(所得が0でも均等割を計上する)と、60〜64歳で所得がある年。
        // 後期高齢者医療の制度がなかった年の75歳以上(oldNhi)は、働いているかどうかによらず、国民健康保険として計算する。
        // 自営業で事業をしている年は、上で計算している。会社員と公務員で年収がある74歳までの年は、勤め先の健康保険に入っている。
        const idleNhi = idle && (inRange(a, NH.not_working_ages) || (inRange(a, NH.not_working_with_income_ages) && totalIncome > 0));
        if (!selfYear && (idleNhi || oldNhi)) {
          const si = selfInsurance(totalIncome, a, R, oldNhi);
          insurance += si.health;
          bookNhi(si, totalIncome, incomeNote);
          if (oldNhi) elderly.years.nhiBeforeLateElderly++; else elderly.years.nhiNotWorking++;
          if (now) elderly.latest.nhi = "notWorking";
        }
        if (lateOn) {
          const le = lateElderlyPremium(totalIncome, misc, R);
          insurance += le.medical + le.child;
          elderly.years.lateElderly++;
          const red = LE.per_capita_reduction;
          for (const [k, name] of [["medical", "医療分"], ["child", "子ども分"]]) {
            add("social", "paid", `後期高齢者医療の保険料(${name})`, le[k] * rf, a);
            if (!now || !le[k]) continue;
            step("social", "paid", `後期高齢者医療の保険料(${name})`,
              `均等割${yen(LE.per_capita_yen[k])}` + (le.reduction ? ` × (1 − 軽減の割合${pc(le.reduction)})` : "")
              + (totalIncome > LE.base_deduction ? ` + (所得${yen(totalIncome)}${incomeNote} − ${yen(LE.base_deduction)})`
                : ` + 所得割の対象になる額0円(所得${yen(totalIncome)}${incomeNote}が${yen(LE.base_deduction)}以下のため)`)
              + ` × ${pc(LE.income_rate[k])}`
              + (le.raw[k] > LE.cap_yen[k] ? ` = ${yen(le.raw[k])}。上限の${yen(LE.cap_yen[k])}を超えるので、上限の額とする` : `。上限${yen(LE.cap_yen[k])}`)
              + (le.reduction ? `。均等割の軽減は、判定に使う所得${yen(le.judged)}(公的年金等の雑所得から${yen(red.pension_income_deduction_yen)}までを引いた額)が${yen(le.threshold)}以下のため`
                : "。均等割の軽減はない"), le[k]);
          }
          if (now) elderly.latest.lateElderly = le;
        }
        if (careOn) {
          // 本人の住民税が課税かどうかは、合計所得金額が住民税の基礎控除を超えるかどうかで判定する(社会保険料を引く前の額で見る)
          const taxed = totalIncome > R.resident_tax.basic_deduction;
          const cp = carePremium(totalIncome, pensionNominal, misc, taxed, welfare > 0, R);
          insurance += cp.amount;
          elderly.years.carePremium++;
          add("social", "paid", "介護保険料(65歳以上)", cp.amount * rf, a);
          if (now) {
            elderly.latest.care = cp;
            const why = cp.onWelfare ? "生活保護を受けているため"
              : cp.taxed ? `本人の住民税が課税(合計所得金額${yen(totalIncome)}が${yen(P.resident_tax.basic_deduction)}を超える)で、合計所得金額で決まる段階`
                : `本人の住民税が非課税(合計所得金額${yen(totalIncome)}が${yen(P.resident_tax.basic_deduction)}以下)で、年金収入等${yen(cp.pensionEtc)}で決まる段階`;
            step("social", "paid", "介護保険料(65歳以上)",
              `基準額(月額、全国平均)${yen(CP.base_monthly_yen)} × ${CP.months_per_year} × 第${cp.stage}段階の割合${cp.rate}。${why}。本人1人の世帯として判定`, cp.amount);
          }
        }
      }

      accrual.earnings += rightEarnings; accrual.basic += rightBasic;

      // --- 扶養していた配偶者の分(docs/method.md の 3.10) ---
      if (spOn) {
        spouse.years++;
        // 個人に切り分けられない支出の1人分。配偶者の仕事の所得は0なので、所得に比例させて配る分は0になる
        const spFactor = opt.commonAlloc === "income" ? 0 : opt.commonAlloc === "mixed" ? 1 - allShare : 1;
        addSpouse("national", "received", "国の個人に切り分けられない支出", centralPC * spFactor, a);
        addSpouse("local", "received", "自治体の個人に切り分けられない支出", lc * spFactor, a);
        // 医療の給付: 本人と同じ年齢の平均額。本人の医療費の割合(medRatio)は使わない
        addSpouse("social", "received", "医療の給付", medAverage, a);
        // 第3号被保険者の期間: 配偶者が20〜59歳で、本人が厚生年金に入っている年(会社員と公務員で、所得を申告していて、年収がある年)
        if (inRange(a, PB.basic_ages) && input.filed && !selfYear && base > 0) {
          const spBasic = PB.basic_full_monthly_yen * 12 * 12 / PB.basic_full_months;
          spouse.pensionMonths += 12;
          accrual.spouseBasic += spBasic;
          if (rightsOn && a < PB.start_age) addSpouse("social", "received", "年金の受給権(基礎年金の分)", spBasic * PB.receiving_years, a);
        }
      }
      // これからの年の計算で渡された、配偶者が受け取る年金(第3号被保険者の期間の分の基礎年金)と、その消費にかかる消費税。
      // 消費税は、本人と同じ規則(手取り × 消費の割合)を、配偶者の年金の額に当てる
      if (spouse && now && internal.spousePension > 0) {
        addSpouse("social", "received", "年金", internal.spousePension, a);
        // 配偶者は、給与がなく年金を受け取っている人として、消費の割合を決める
        const sct = consumptionTax(internal.spousePension, P, consumptionRule(opt.consumption, 0, true, P));
        addSpouse("national", "paid", "消費税(国の分)", sct.national, a);
        addSpouse("local", "paid", "消費税(地方の分)", sct.local, a);
      }

      if (rightsOn && a < PB.start_age) {
        const years = PB.receiving_years;
        add("social", "received", "年金の受給権(報酬比例の分)", rightEarnings * years, a);
        add("social", "received", "年金の受給権(基礎年金の分)", rightBasic * years, a);
        if (now && rightEarnings) step("social", "received", "年金の受給権(報酬比例の分)",
          `厚生年金の対象になる額${yen(pensionBaseNow)} × ${PB.earnings_related_multiplier * 1000}/1000 = 年額${yen(rightEarnings)}。これを${years}年分`, rightEarnings * years);
        if (now && rightBasic) step("social", "received", "年金の受給権(基礎年金の分)",
          `満額の月額${yen(PB.basic_full_monthly_yen)} × 12 × (12 ÷ ${PB.basic_full_months}) = 年額${yen(rightBasic)}。これを${years}年分`, rightBasic * years);
      }

      if (input.filed && totalIncome > 0) {
        // 配偶者を扶養していた年は、配偶者控除を引く(入れる割合によらない。過去の年にも現在の表を当てる)
        const sd = spOn ? spouseDeduction(totalIncome, a) : null;
        taxes = incomeTaxes(totalIncome, insurance, R, sd);
        if (sd) {
          const plain = incomeTaxes(totalIncome, insurance, R), sv = spouse.deduction;
          const savedIncome = (plain.incomeTax - taxes.incomeTax) * rf, savedResident = (plain.residentTax - taxes.residentTax) * rf;
          sv.years++;
          sv.incomeTax.total += savedIncome; sv.residentTax.total += savedResident;
          if (now) { sv.incomeTax.latest += savedIncome; sv.residentTax.latest += savedResident; sv.latest = sd; }
        }
        const sdIncome = sd && sd.incomeTax ? ` − 配偶者控除${yen(sd.incomeTax)}` : "", sdResident = sd && sd.residentTax ? ` − 配偶者控除${yen(sd.residentTax)}` : "";
        if (now) {
          step("national", "paid", "課税所得(計算の前提)",
            `所得${yen(totalIncome)}${incomeNote} − 社会保険料${yen(insurance)} − 基礎控除${yen(taxes.basic)}${sdIncome}。千円未満を切り捨て`, taxes.taxable);
          step("national", "paid", "所得税",
            `(課税所得${yen(taxes.taxable)} × ${pc(taxes.rate)} − ${yen(taxes.subtract)}) × ${1 + P.income_tax.reconstruction_surtax_rate}(復興特別所得税を含む)`, taxes.incomeTax);
          if (taxes.forestTax) step("national", "paid", "森林環境税", "定額", taxes.forestTax);
          step("local", "paid", "住民税",
            taxes.residentBase > 0
              ? `(所得${yen(totalIncome)}${incomeNote} − 社会保険料${yen(insurance)} − 基礎控除${yen(P.resident_tax.basic_deduction)}${sdResident}) × ${pc(P.resident_tax.income_rate)} + 均等割${yen(P.resident_tax.per_capita_yen)}`
              : `所得${yen(totalIncome)}${incomeNote} − 社会保険料${yen(insurance)} − 基礎控除${yen(P.resident_tax.basic_deduction)} が0円以下なので、0円`, taxes.residentTax);
        }
      }
      const tx = taxes || { incomeTax: 0, residentTax: 0, forestTax: 0 };

      // 金融所得と固定資産税は、現在の額しか分からないので直近1年にだけ計上する
      let financeNational = 0, financeLocal = 0;
      if (now && input.financialIncome) {
        financeNational = input.financialIncome * P.financial_income_tax.national;
        financeLocal = input.financialIncome * P.financial_income_tax.local;
        cash += input.financialIncome;
        step("national", "paid", "金融所得にかかる税(国の分)", `金融所得${yen(input.financialIncome)} × ${pc(P.financial_income_tax.national)}`, financeNational);
        step("local", "paid", "金融所得にかかる税(地方の分)", `金融所得${yen(input.financialIncome)} × ${pc(P.financial_income_tax.local)}`, financeLocal);
      }

      add("national", "paid", "所得税", tx.incomeTax * rf, a);
      add("national", "paid", "森林環境税", tx.forestTax * rf, a);
      add("national", "paid", "金融所得にかかる税(国の分)", financeNational, a);
      add("local", "paid", "住民税", tx.residentTax * rf, a);
      add("local", "paid", "個人事業税", businessTax * rf, a);
      add("local", "paid", "金融所得にかかる税(地方の分)", financeLocal, a);
      if (now && input.propertyTax) {
        add("local", "paid", "固定資産税", input.propertyTax, a);
        step("local", "paid", "固定資産税", "入力値", input.propertyTax);
      }

      const deducted = insurance + tx.incomeTax + tx.residentTax + tx.forestTax + businessTax + financeNational + financeLocal;
      // 消費の割合: 年収(自営業は付加価値)がある年は、その年収(今の賃金の水準の額)の位置の値。
      // 働いていて年金も受け取っている年は、年収に年金の年額を足した額の位置の値。
      // 年収がなく年金を受け取っている年は、無職世帯の値(docs/method.md の 5.3)。
      const withPension = base > 0 && pension > 0;
      const cr = consumptionRule(opt.consumption, base > 0 ? base + pension : 0, !(base > 0) && pension > 0, R);
      const ct = consumptionTax(cash - deducted, R, cr);
      add("national", "paid", "消費税(国の分)", ct.national * rf, a);
      add("local", "paid", "消費税(地方の分)", ct.local * rf, a);
      if (now && ct.spending) {
        consumptionLatest = { kind: cr.kind, xMan: cr.xMan, withPension: cr.kind === "income" && withPension, ratio: cr.ratio, propensity: cr.propensity, standard: cr.standard, reduced: cr.reduced,
          nonTaxable: 1 - cr.standard - cr.reduced, label: cr.label || null, disposable: Math.max(0, cash - deducted), spending: ct.spending };
        const sh = cr, n4 = (x) => parseFloat(x.toFixed(4));
        const xName = (kind === "self" ? "付加価値" : "年収") + (withPension ? "と年金の合計" : "");
        const how = cr.kind === "income" ? `(全員同じ値${pc(D.public.consumption_propensity)} × ${xName}${yen(base + (withPension ? pension : 0))}の位置の比${n4(cr.ratio)})`
          : cr.kind === "retired" ? `(全員同じ値${pc(D.public.consumption_propensity)} × 世帯主が65歳以上の無職世帯の比${n4(cr.ratio)})`
            : opt.consumption === "income" ? "(給与も年金もない年なので、全員同じ値)" : "(全員同じ値)";
        step("national", "paid", "消費(計算の前提)",
          `手取り(収入${yen(cash)} − 税と保険料${yen(deducted)}) × 消費の割合${pc(cr.propensity)}${how}`, ct.spending);
        step("national", "paid", "消費税(国の分)",
          `標準税率の対象(消費の${pc(sh.standard)}、税抜き${yen(ct.std)}) × ${pc(C.standard.national)} + 軽減税率の対象(消費の${pc(sh.reduced)}、税抜き${yen(ct.red)}) × ${pc(C.reduced.national)}`, ct.national);
        step("local", "paid", "消費税(地方の分)",
          `標準税率の対象${yen(ct.std)} × ${pc(C.standard.local)} + 軽減税率の対象${yen(ct.red)} × ${pc(C.reduced.local)}`, ct.local);
      }
    }

    // --- たばこ、酒、ガソリン、自動車にかかる税(docs/method.md の 5.5) ---
    // 入力した使い方 × 2026年の税額を、その習慣がある年齢の各年に、渡した額として計上する。
    // 「その年の制度で計算する」を選んでいても、2026年の額のまま計算する(過去の年の税額の表がないため)。
    // 入力がないか、すべて0の場合は何も計上せず、excise は null になる。
    let excise = null;
    const X = P.excise, ex = input.excise;
    if (X && ex && typeof ex === "object") {
      const qty = (v) => (Number.isFinite(Number(v)) && Number(v) > 0 ? Number(v) : 0); // 量。数でない値と負の値は0
      const ageOf = (v, d) => (v != null && v !== "" && Number.isFinite(Number(v)) ? Math.max(0, Math.round(Number(v))) : d);
      const n3 = (x) => parseFloat(Number(x).toFixed(3)).toLocaleString("ja-JP", { maximumFractionDigits: 3 });
      const items = {};
      // 項目を、fromAge 歳から toAge 歳までの各年に計上する
      const post = (ledger, label, annual, range, formula) => {
        if (!annual) return;
        const from = range[0], to = Math.min(range[1], age);
        const it = items[label] = { ledger, annual, fromAge: from, toAge: to, years: Math.max(0, to - from + 1), total: 0, latest: 0 };
        for (let a = from; a <= to; a++) {
          add(ledger, "paid", label, annual, a);
          it.total += annual;
          if (a === age) it.latest += annual;
        }
        if (it.latest) step(ledger, "paid", label, formula, annual);
      };
      // 続いている期間: 始めた年齢から、やめた年齢の前の年まで。やめた年齢がなければ現在まで
      const smoking = [ageOf(ex.smokingFromAge, 20), ageOf(ex.smokingToAge, age + 1) - 1];
      const drinking = [ageOf(ex.drinkingFromAge, 20), age];
      const driving = [ageOf(ex.carFromAge, 20), age];

      // たばこ: 1日の本数 × 365 × 1本当たりの税額
      const T = X.tobacco.yen_per_cigarette, perDay = qty(ex.cigarettesPerDay);
      const cigarettes = perDay * X.days_per_year;
      const tNational = T.national_tobacco_tax + T.national_special_tax, tLocal = T.prefectural + T.municipal;
      const sticksText = `1日${n3(perDay)}本 × ${X.days_per_year}日 = 年${n3(cigarettes)}本`;
      post("national", "たばこ税(国の分)", cigarettes * tNational, smoking,
        `${sticksText}。これに1本当たり${n3(tNational)}円(たばこ税${n3(T.national_tobacco_tax)}円 + たばこ特別税${n3(T.national_special_tax)}円)をかける`);
      post("local", "たばこ税(地方の分)", cigarettes * tLocal, smoking,
        `年${n3(cigarettes)}本 × 1本当たり${n3(tLocal)}円(道府県たばこ税${n3(T.prefectural)}円 + 市町村たばこ税${n3(T.municipal)}円)`);

      // 酒: 1週間の量 × (365 ÷ 7) × 単位の量(リットル) × 1リットル当たりの酒税。種類ごとに計算して足す
      const drinks = ex.drinks && typeof ex.drinks === "object" ? ex.drinks : {};
      const liquorLiters = {}, parts = [];
      let liquorTax = 0, liquorTotal = 0;
      for (const k of X.liquor.kind_order) {
        const kd = X.liquor.kinds[k], perWeek = qty(drinks[k]);
        const liters = perWeek * kd.unit_liters * X.days_per_year / 7;
        liquorLiters[k] = liters;
        liquorTotal += liters;
        liquorTax += liters * kd.yen_per_liter;
        if (liters) parts.push(`${kd.label} 年${n3(liters)}リットル(${kd.unit} × 週${n3(perWeek)} × ${X.days_per_year} ÷ 7) × 1リットル当たり${n3(kd.yen_per_liter)}円`);
      }
      post("national", "酒税", liquorTax, drinking, parts.join(" + "));

      // ガソリン: 1年の給油量 × 1リットル当たりの税額。車を持ち始めた年齢から計上する
      const G = X.gasoline.yen_per_liter, gasoline = qty(ex.gasolineLiters);
      const gNational = G.volatile_oil_tax + G.petroleum_and_coal_tax;
      post("national", "ガソリンにかかる税(国の分)", gasoline * gNational, driving,
        `年${n3(gasoline)}リットル × 1リットル当たり${n3(gNational)}円(揮発油税${n3(G.volatile_oil_tax)}円 + 石油石炭税${n3(G.petroleum_and_coal_tax)}円)`);
      post("local", "ガソリンにかかる税(地方の分)", gasoline * G.local_volatile_oil_tax, driving,
        `年${n3(gasoline)}リットル × 地方揮発油税 1リットル当たり${n3(G.local_volatile_oil_tax)}円`);

      // 自動車: 車の区分ごとの年額。自動車重量税は、区分ごとに仮定した車両重量の額
      const carKey = Object.prototype.hasOwnProperty.call(X.car.classes, ex.car) ? ex.car : null;
      const car = carKey ? X.car.classes[carKey] : null;
      if (car) {
        const WT = X.car.weight_tax, weightTax = WT.yen_per_year[car.assumed_weight];
        post("national", "自動車重量税", weightTax, driving, carKey === "kei"
          ? "軽自動車の年額(継続検査のときに払う2年分の半分)"
          : `${car.label}の車両重量を${WT.labels[car.assumed_weight]}と仮定した年額(継続検査のときに払う2年分の半分)`);
        post("local", car.tax_label, car.annual_tax_yen, driving,
          carKey === "kei" ? `${car.label}の年額` : `${car.label}の自家用の乗用車の年額(2019年10月以後に初めて登録した車の税率)`);
      }

      const labels = Object.keys(items);
      if (labels.length) {
        const sumBy = (ledger) => labels.filter((l) => !ledger || items[l].ledger === ledger)
          .reduce((t, l) => ({ total: t.total + items[l].total, latest: t.latest + items[l].latest }), { total: 0, latest: 0 });
        excise = {
          // 入力から計算した1年の量
          annual: { cigarettes, liquorLiters, liquorLitersTotal: liquorTotal, gasolineLiters: gasoline,
            car: carKey, carLabel: car ? car.label : null, assumedWeight: car ? X.car.weight_tax.labels[car.assumed_weight] : null },
          // 計上した年齢の範囲 [初めの年齢, 終わりの年齢]。現在の年齢までに切る。終わりが初めより小さい場合は、計上した年がない
          periods: { smoking: [smoking[0], Math.min(smoking[1], age)], drinking, driving },
          items, national: sumBy("national"), local: sumBy("local"), total: sumBy(null),
        };
      }
    }

    // --- 子ども ---
    // 子ども自身への公的な支出(子どもを1人の人として計算したもの)と、児童手当、出産育児一時金を出す。
    // childrenShare(0、0.5、1)の割合だけ、本人の受け取りに入れる。0でも、別の表に表示するために計算する。
    // 親の側に出すのは、子どもが18歳の年までである。19歳以上の年は子ども自身の収支であり、ここには出さない。
    // 「その年の制度で計算する」を選んだ場合は、児童手当を各年の制度(NC_HISTORY.child_allowance)で計算し、
    // 高校の就学支援金の所得制限(NC_HISTORY.high_school_support)を当てる(docs/method.md の 9.6 と 9.7)。
    const CH = P.children;
    const CHILD_UNTIL_AGE = 18;
    // 保育所: 子どもが通い始めた年齢(0〜3歳。入力がなければ通っていない)。子ども全員に同じ値を使う。
    const CC = P.childcare, ccGiven = input.childcareFromAge;
    const ccFrom = CC && ccGiven != null && ccGiven !== "" && Number.isFinite(Number(ccGiven)) ? Math.max(0, Math.round(Number(ccGiven))) : null;
    const childcareLabel = "保育所の公定価格(基本分)";
    // 高校の就学支援金。所得制限がある年度の { limit: 年収の目安, lost: 受けられなかった額, from: 所得制限を当てる入学の年度 }
    const HS = opt.history && root.NC_HISTORY.high_school_support ? root.NC_HISTORY.high_school_support : null;
    const lostSchool = { total: 0, latest: 0 };
    // 生まれ年は整数だけを受け付ける(小数だと、年齢ごとの表にない位置を読んで例外になる)
    const kids = (Array.isArray(input.children) ? input.children : []).filter((y) => Number.isInteger(y) && y > input.birthYear && y <= D.year).sort((x, y) => x - y);
    const childItems = {}, childCost = { total: 0, latest: 0 };
    const HA = opt.history ? root.NC_HISTORY.child_allowance : null;
    const lost = { total: 0, latest: 0 }, currentRule = { total: 0 };
    // その制度での、ある年齢と順位の子の月額。対象でなければ0。
    const allowanceOf = (rule, childAge, rank) => {
      const band = rule.bands.find((b) => childAge <= b[0]);
      return band ? band[1][Math.min(rank, 3) - 1] : 0;
    };
    // 限度額。扶養親族等の数 n ごとの表(0〜5人)は、6人以上で1人につき step を足す。表が1つの額だけの期間は、n によらずその額。
    const limitOf = (t, col, n, step) => {
      const i = Math.min(n, t[col].length - 1);
      return t[col][i] + (t[col].length > 1 ? (n - i) * step : 0);
    };
    function addChild(ledger, label, amount, pa) {
      if (!amount) return;
      const it = childItems[label] || (childItems[label] = { ledger, total: 0, latest: 0 });
      it.total += amount;
      if (pa === age) it.latest += amount;
      if (opt.childrenShare) add(ledger, "received", `子どもの分: ${label}`, amount * opt.childrenShare, pa);
    }
    const sumValues = (o) => Object.values(o).reduce((t, v) => t + v, 0);
    for (let ki = 0; ki < kids.length; ki++) {
      const by = kids[ki];
      // 子どもの場所は、その年の本人の場所。本人の期間の一覧を、子どもの年齢に合わせてずらして渡す。
      const born = by - input.birthYear; // 子どもが生まれた年の本人の年齢
      const childPlaces = periods.slice(periods.indexOf(periodAt(born)))
        .map((p) => ({ fromAge: Math.max(0, p.fromAge - born), pref: p.pref, muni: p.muni, road: p.road }));
      const child = compute({ birthYear: by, education: "高校", school: { elementary: "public", junior_high: "public", high: "public" },
        university: "private", work: "none", places: childPlaces, filed: true,
        options: { commonAlloc: opt.commonAlloc, roadScope: opt.roadScope, history: opt.history, consumption: opt.consumption } }, { noLifetime: true, latestOnly: internal.latestOnly });
      for (const r of child.byAge) {
        const pa = by - input.birthYear + r.age; // その年の本人の年齢
        if (pa > age || r.age > CHILD_UNTIL_AGE) break;
        addChild("national", "国から子どもへの支出", sumValues(r.national.received), pa);
        addChild("local", "自治体から子どもへの支出(学校を含む)", sumValues(r.local.received), pa);
        addChild("social", "子どもの医療の給付", sumValues(r.social.received), pa);
        // その年に、上から何番目の子か。年上のきょうだいは一定の年齢まで数に入れる。
        // 同じ年に生まれた子(双子など)は、並びの前の子を年上として数える。互いを年上に数えると、2人とも下の順位になる。
        const rank = kids.filter((o, j) => j <= ki && by + r.age - o <= CH.allowance.count_siblings_until_age).length;
        const m = CH.allowance.monthly_yen;
        // 現在の制度の額
        const current = r.age <= CH.allowance.max_age
          ? 12 * (rank >= 3 ? m.third_child_and_later : r.age < 3 ? m.under_3 : m.age_3_and_over) : 0;
        currentRule.total += current;
        const hist = HA && pa !== age ? regime(r.year) : null;
        if (hist) {
          // その年の制度の額。本人のその年の名目の年収(自営業は付加価値)を、限度額と比べる。
          const income = byAge[pa].nominal || 0;
          const col = kind === "self" ? "income" : "salary";
          let full = 0, actual = 0;
          for (const [index, months] of HA.years[hist.year]) {
            const rule = HA.rules[index], L = rule.limit;
            const monthly = allowanceOf(rule, r.age, rank);
            let paidMonthly = monthly;
            if (L && monthly) {
              // 扶養親族等の数: その年に児童手当の対象の年齢にある子の数。配偶者は数えない。
              const n = kids.filter((o) => r.year >= o && r.year - o <= rule.max_age).length;
              if (L.upper && income >= limitOf(L.upper, col, n, L.step)) paidMonthly = 0;   // 特例給付の上限以上: 支給なし
              else if (income >= limitOf(L, col, n, L.step)) paidMonthly = L.over;         // 限度額以上: 特例給付の額(ない期間は0)
            }
            full += months * monthly;
            actual += months * paidMonthly;
          }
          addChild("local", "児童手当", actual * hist.real, pa); // 消費者物価指数で現在の物価に直す
          lost.total += (full - actual) * hist.real;
        } else {
          addChild("local", "児童手当", current, pa);
        }
        if (r.age === 0) addChild("social", "出産育児一時金", CH.childbirth_lump_sum_yen, pa);
        // 保育所に通った年(通い始めた年齢から5歳の年まで): 公定価格の基本分単価(月額)× 12。過去の年にも現在の単価を当てる。
        // 地域区分は、その年に本人が住んでいた市区町村が東京都の特別区(コードが131で始まる)なら20/100地域、それ以外はその他地域。
        if (ccFrom != null && r.age >= ccFrom) {
          const cls = Object.keys(CC.age_classes).find((k) => inRange(r.age, CC.age_classes[k]));
          if (cls) {
            const pl = periodAt(pa).place;
            const region = pl && pl.muni && pl.muni.code.startsWith("131") ? "tokyo_special_wards" : "other";
            addChild("local", childcareLabel, CC.basic_unit_price_monthly_yen[region][cls] * CC.months_per_year, pa);
          }
        }
        // 高校の就学支援金の所得制限(その年の制度で計算する場合)。子どもの高校は公立として計算している。
        // 子どもが15〜17歳の年を高校の1〜3年、15歳の年を入学の年度とする。本人のその年の名目の年収が年収の目安以上なら、
        // その年度の公立の就学支援金を受けられず、同じ額の授業料を自治体に払ったとする(現在の物価に直す)。
        const hs = hist && HS && r.age >= 15 && r.age <= 17 ? HS.years[r.year] : null;
        if (hs && hs.lost && by + 15 >= hs.from && (byAge[pa].nominal || 0) >= hs.limit) {
          lostSchool.total += hs.lost * hist.real;
          add("local", "paid", "公立高校の授業料", hs.lost * hist.real, pa);
        }
        const cost = CH.rearing_cost.annual_yen_by_age[r.age] || 0;
        childCost.total += cost;
        if (pa === age) childCost.latest += cost;
      }
    }

    // 合計と収支
    const sumOf = (obj, key) => Object.values(obj).reduce((s, v) => s + (key ? v[key] : v), 0);
    const totals = {};
    for (const k of LEDGERS) {
      totals[k] = {
        received: { total: sumOf(books[k].received, "total"), latest: sumOf(books[k].received, "latest") },
        paid: { total: sumOf(books[k].paid, "total"), latest: sumOf(books[k].paid, "latest") },
      };
      totals[k].balance = {
        total: totals[k].paid.total - totals[k].received.total,
        latest: totals[k].paid.latest - totals[k].received.latest,
      };
    }
    const pub = { total: 0, latest: 0 };
    for (const k of ["national", "local", "social"]) {
      pub.total += totals[k].balance.total;
      pub.latest += totals[k].balance.latest;
    }
    // 年齢ごとの、所属先別の収支
    for (const r of byAge) {
      r.balance = {};
      for (const k of LEDGERS) r.balance[k] = sumOf(r[k].paid) - sumOf(r[k].received);
      r.balance.public = r.balance.national + r.balance.local + r.balance.social;
    }
    // 公的部門に渡した額の行き先: 公的部門全体の支出の構成比で分ける
    const publicPaid = { total: 0, latest: 0 }, common = { total: 0, latest: 0 };
    for (const k of ["national", "local", "social"]) {
      publicPaid.total += totals[k].paid.total;
      publicPaid.latest += totals[k].paid.latest;
    }
    for (const k of ["national", "local"]) {
      const c = books[k].received["個人に切り分けられない支出"];
      if (c) { common.total += c.total; common.latest += c.latest; }
    }
    const F = D.allocation.functions;
    const destinations = F.map((f) => ({ key: f.key, label: f.label, target: f.target, future: f.future, share: f.share,
      total: publicPaid.total * f.share, latest: publicPaid.latest * f.share }));
    // 個人に切り分けられない支出の内訳の目安: 個人への給付を除いた支出の構成比で分ける
    // 所得に比例させる機能は、比例させた額から、それ以外は均等に割った額から出す
    const commonBreakdown = F.filter((f) => f.shared_share > 0).map((f) => {
      const scaled = opt.commonAlloc === "income" || (opt.commonAlloc === "mixed" && f.target === "全員");
      const src = scaled ? commonScaled : commonEqual;
      return { key: f.key, label: f.label, target: f.target, byIncome: scaled,
        total: src.total * f.shared_share, latest: src.latest * f.shared_share };
    });
    for (const x of commonBreakdown) x.share = common.total ? x.total / common.total : 0;

    // --- 受け取った額の財源(docs/method.md の 11.5) ---
    // 公的部門(国、自治体、社会保険)から受け取った額を、年ごとに、その年の年度の公的部門の支出の財源の割合で分けて、足し上げる。
    // 割合の表(by_year)より前の年は最初の年度の割合、後の年(直近1年を含む)は最後の年度の割合を使う。
    // 年金の受給権は、公的部門がまだ支払っていない額なので、分ける対象から除き(notSplit)、全額を受け取った額に残す。
    // 子どもの分を受け取りに入れた場合は、その支出が生じた年(本人のその年齢の年)の行に入っているので、その年の割合で分ける。
    let funding = null;
    const FD = D.allocation.funding;
    if (FD) {
      const BY = FD.by_year, fundTotal = FD.items.reduce((t, f) => t + f.yen, 0);
      // 年度ごとの割合 = 区分の額 ÷ 5つの区分の額の合計
      const shareRows = BY.oku_yen.map((row) => { const t = row.reduce((x, v) => x + v, 0); return row.map((v) => v / t); });
      const sharesOf = (year) => shareRows[Math.min(BY.last, Math.max(BY.first, year)) - BY.first];
      const received = { total: 0, latest: 0 }, notSplit = { total: 0, latest: 0 }, split = { total: 0, latest: 0 };
      const sums = BY.keys.map(() => ({ total: 0, latest: 0 }));
      let yearsBefore = 0; // 割合の表より前の年の数
      for (const r of byAge) {
        let got = 0, rights = 0;
        for (const k of ["national", "local", "social"]) {
          for (const [label, v] of Object.entries(r[k].received)) { if (label.includes("年金の受給権")) rights += v; else got += v; }
        }
        const sh = sharesOf(r.year), last = r.age === age;
        if (r.year < BY.first) yearsBefore++;
        received.total += got + rights; notSplit.total += rights; split.total += got;
        if (last) { received.latest += got + rights; notSplit.latest += rights; split.latest += got; }
        sh.forEach((x, i) => { sums[i].total += got * x; if (last) sums[i].latest += got * x; });
      }
      // share: 最新年度の割合。totalShare: 累計に占める割合(年ごとの割合で分けた額 ÷ 分けた額の合計)
      const items = FD.items.map((f) => {
        const v = sums[BY.keys.indexOf(f.key)];
        return { key: f.key, label: f.label, yen: f.yen, share: f.yen / fundTotal, perCapita: f.yen / FD.population,
          total: v.total, latest: v.latest, totalShare: split.total ? v.total / split.total : 0 };
      });
      const part = (keys) => items.filter((f) => keys.includes(f.key))
        .reduce((t, f) => ({ total: t.total + f.total, latest: t.latest + f.latest }), { total: 0, latest: 0 });
      const individual = part(["individual"]);
      // 個人が払う税と保険料で賄われた分だけを受け取りとした場合の、受け取った額と収支
      const counted = { total: individual.total + notSplit.total, latest: individual.latest + notSplit.latest };
      funding = {
        year: FD.year, totalYen: fundTotal, population: FD.population, perCapita: fundTotal / FD.population,
        items, individualShare: items.find((f) => f.key === "individual").share,
        // 割合の表の最初と最後の年度と、最初の年度より前の年の数(その年には最初の年度の割合を使った)
        sharesFirst: BY.first, sharesLast: BY.last, yearsBefore,
        // received: 公的部門から受け取った額の合計。split: そのうち財源で分けた額。notSplit: 分けなかった額(年金の受給権)
        received, split, notSplit, paid: { total: publicPaid.total, latest: publicPaid.latest },
        // borrowed: 借入で賄われた分。otherPayers: 会社が払う税、資産にかかる税とその他の税、税と保険料以外の収入で賄われた分の合計
        individual, borrowed: part(["borrowing"]), otherPayers: part(["corporate", "other_tax", "other_revenue"]),
        individualOnly: { received: counted,
          balance: { total: publicPaid.total - counted.total, latest: publicPaid.latest - counted.latest } },
      };
    }

    // --- これからの年の見込みと、生涯の収支(docs/method.md の 3.9) ---
    // 現在の年齢の次の年から、生命表の最後の年齢(105歳)の年までを、現在の制度と現在の物価で計算する。
    // 各年は、「その年齢になった本人」を、この関数で1年分だけ計算して出す(生まれ年を前にずらした入力を作り、現在の年齢の年の行を読む)。
    // 各年の額に、現在の年齢の人がその年齢に生きている割合(lx[その年齢] ÷ lx[現在の年齢])をかけて足す。
    // 現在までの値(books、totals、byAge)は、この計算で変わらない。生命表(NC_LIFE)がない環境では null。
    let lifetime = null;
    const LT = root.NC_LIFE;
    if (LT && !internal.noLifetime) {
      const CA = PB.claim_age, WP = PB.working_pension;
      const sex = input.sex === "male" || input.sex === "female" ? input.sex : "both";
      const lx = LT.lx[sex], lastAge = LT.last;
      const retireGiven = ageOr(input.retireAge), claimGiven = ageOr(input.pensionAge);
      const retireAge = retireGiven != null ? Math.max(0, retireGiven) : DEFAULT_RETIRE_AGE;
      // 年金を受け取り始める年齢(60〜75歳)。受給額を入力した人は、入力した年齢と額が続く。
      // 入力していない人は、式で年額を出す。現在の年齢が受け取り始める年齢以上の人は、次の年から受け取るとする。
      const pensionInput = input.pension || null;
      const pensionAge = Math.min(CA.max, Math.max(CA.min, claimGiven != null ? claimGiven : CA.standard));
      const startEff = pensionInput ? pensionInput.startAge : Math.max(pensionAge, age + 1);
      const claimAge = Math.min(CA.max, startEff);
      // 繰上げは1か月につき減額、繰下げは1か月につき増額(65歳との差の月数)
      const factor = claimAge < CA.standard ? 1 - CA.early_reduction_per_month * 12 * (CA.standard - claimAge)
        : 1 + CA.deferral_increase_per_month * Math.min(CA.deferral_max_months, 12 * (claimAge - CA.standard));
      const part = () => ({ paid: 0, received: 0, balance: 0 });
      const sum = (o) => Object.values(o).reduce((t, v) => t + v, 0);
      // 現在まで。年金の受給権を受け取りに入れている場合は、受給権を除く(これからの年の年金として計算するので、足すと二重になる)
      const present = part(), future = part(), total = part(), workplace = part();
      let rightsExcluded = 0;
      for (const k of PUBLIC_LEDGERS) {
        const rights = Object.entries(books[k].received).reduce((s, [label, v]) => s + (label.includes("年金の受給権") ? v.total : 0), 0);
        present[k] = { paid: totals[k].paid.total, received: totals[k].received.total - rights };
        present[k].balance = present[k].paid - present[k].received;
        rightsExcluded += rights;
        future[k] = part();
        for (const s of ["paid", "received", "balance"]) present[s] += present[k][s];
      }
      // これからの年の、その年齢での年収(自営業は付加価値)。現在の年収に、賃金統計の年齢別の比を当てる。働いている人だけ、やめる年齢の前の年まで
      const refBase = averageIncome(input.education, refAge);
      const baseAt = (a) => (works && a < retireAge && a >= startAge && anchorLevel > 0 ? anchorLevel * averageIncome(input.education, a) / refBase : 0);
      // 住んだ場所は、現在までの期間の一覧のまま(現在の場所が続く)
      const futurePlaces = periods.filter((p) => p.fromAge <= age).map((p) => ({ fromAge: p.fromAge, pref: p.pref, muni: p.muni, road: p.road }));
      const siblingAge = Math.max(CHILD_UNTIL_AGE, CH.allowance.count_siblings_until_age);
      const items = {}, childFuture = {}, spouseFuture = {}, rows = [];
      for (const k of LEDGERS) items[k] = sides();
      // 年金の年額のもとになる額。現在までに納めた分から始め、これからの年に納める分を、年ごとに足す
      let E = accrual.earnings, B = accrual.basic, SB = accrual.spouseBasic;
      const spouseStart = Math.max(PB.start_age, age + 1); // 配偶者が年金を受け取り始める年齢(本人と同じ年齢とみなす)
      let cumulative = present.balance, firstYear = null, stoppedYears = 0, stoppedTotal = 0;
      if (lx[age] > 0) for (let a = age + 1; a <= lastAge; a++) {
        const shift = a - age, survival = lx[a] / lx[age];
        const working = works && a < retireAge, fb = baseAt(a);
        let pension = pensionInput, parts = null;
        if (!pensionInput && a >= startEff) {
          // その年の年金 = (前の年までに増えた報酬比例の分 + 基礎年金の分)× 繰上げ、繰下げの率 − 在職老齢年金による支給停止
          const earnings = factor * E, basic = factor * B;
          let stopped = 0;
          if (working && input.filed && input.work !== "self" && fb > 0 && a <= WP.max_insured_age) {
            const pensionBase = employeeInsurance(fb, a).pensionBase;
            stopped = Math.min(earnings, Math.max(0, (earnings / 12 + pensionBase / 12 - WP.threshold_monthly_yen) * WP.stop_share_of_excess) * 12);
          }
          parts = { earnings, basic, stopped, annual: earnings + basic - stopped };
          if (stopped > 0) { stoppedYears++; stoppedTotal += stopped; }
          if (!firstYear) firstYear = Object.assign({ age: a }, parts);
          if (parts.annual > 0) pension = { annual: parts.annual, startAge: a };
        }
        const fin = {
          birthYear: input.birthYear - shift, education: input.education, school: input.school, university: input.university,
          startAge, filed: input.filed, places: futurePlaces, medicalRatio: input.medicalRatio,
          welfare: input.welfare, financialIncome: input.financialIncome, propertyTax: input.propertyTax, excise: input.excise,
          // 現在いる子どもだけ。きょうだいの順位を数える年齢までの子を渡す
          children: kids.filter((y) => D.year - y + shift <= siblingAge).map((y) => y - shift), childcareFromAge: input.childcareFromAge,
          spouse: input.spouse, pension,
          options: { commonAlloc: opt.commonAlloc, roadScope: opt.roadScope, childrenShare: opt.childrenShare, spouseShare: opt.spouseShare, consumption: opt.consumption },
        };
        if (working) Object.assign(fin, { work: input.work, income: fb, valueAdded: fb, industry: input.industry, size: input.size });
        else if (works) Object.assign(fin, { work: "none", stopAge: Math.min(a, Math.max(retireAge, age + 1)), lastIncome: 0 });
        // 働いていない人は、これからも働かない。働くのをやめた年齢が現在の年齢より後の入力は、現在の年齢の次の年にやめたとして渡す
        // (そのまま渡すと、やめた年齢の前の年まで、これからの年にも年収が出る)。
        else Object.assign(fin, { work: "none", stopAge: input.stopAge != null ? Math.min(input.stopAge, age + 1) : input.stopAge, lastIncome: input.lastIncome, premiums: input.premiums });
        // 会社を指定している場合は、これからの年も、同じ会社の値が続く(docs/method.md の 4.5)
        if (working && company) {
          fin.company = { code: company.code, fromAge: company.fromAge };
          fin.companyData = companyData;
          fin.options.companyBasis = company.requestedBasis;
        }
        const sub = compute(fin, { noLifetime: true, latestOnly: true, spousePension: spouse && a >= spouseStart ? SB : 0 });
        const r = sub.byAge[a];
        const row = { age: a, year: D.year + shift, survival, base: r.base, pension: pension && a >= pension.startAge ? pension.annual : 0,
          pensionParts: parts, paid: 0, received: 0 };
        for (const k of LEDGERS) {
          row[k] = { paid: r[k].paid, received: r[k].received };
          for (const s of ["paid", "received"]) {
            for (const [label, v] of Object.entries(r[k][s])) items[k][s][label] = (items[k][s][label] || 0) + v * survival;
            const amount = sum(r[k][s]);
            if (k === "work") workplace[s] += amount * survival;
            else { row[s] += amount; future[k][s] += amount * survival; }
          }
        }
        row.balance = row.paid - row.received;          // その年の公的部門の収支(生存の割合をかけない額)
        row.workBalance = r.balance.work;
        cumulative += row.balance;
        row.cumulative = cumulative;                    // 0歳の年からその年までの累計(その年齢まで生きた場合の額)
        if (sub.children) for (const [label, v] of Object.entries(sub.children.items)) childFuture[label] = (childFuture[label] || 0) + v.latest * survival;
        if (sub.spouse) for (const [label, v] of Object.entries(sub.spouse.items)) {
          const it = spouseFuture[label] || (spouseFuture[label] = { ledger: v.ledger, side: v.side, amount: 0 });
          it.amount += v.latest * survival;
        }
        rows.push(row);
        E += sub.accrual.earnings; B += sub.accrual.basic; SB += sub.accrual.spouseBasic;
      }
      for (const k of PUBLIC_LEDGERS) {
        future[k].balance = future[k].paid - future[k].received;
        total[k] = { paid: present[k].paid + future[k].paid, received: present[k].received + future[k].received };
        total[k].balance = total[k].paid - total[k].received;
        for (const s of ["paid", "received", "balance"]) { future[s] += future[k][s]; total[s] += total[k][s]; }
      }
      workplace.balance = workplace.paid - workplace.received;
      // 受け取った額の財源(docs/method.md の 11.5)。これからの年の受け取った額は、最新年度の財源の割合で分ける
      // (これからの年には現在の制度を当てる、という規則と同じ)。現在までの分は、年ごとの割合で分けた額(funding)を使う。
      // 年金の受給権は、生涯の収支では現在までの受け取った額から除いているので、ここにも入れない。
      // individualOnly は、個人が払う税と保険料で賄われた分だけを受け取った額とした場合の、受け取った額と収支。
      let lifeFunding = null;
      if (funding) {
        const BY = FD.by_year, row = BY.oku_yen[BY.oku_yen.length - 1], rowTotal = row.reduce((s, v) => s + v, 0);
        const shareOf = (keys) => keys.reduce((s, k) => s + row[BY.keys.indexOf(k)] / rowTotal, 0);
        const GROUPS = { individual: ["individual"], borrowed: ["borrowing"], otherPayers: ["corporate", "other_tax", "other_revenue"] };
        const shares = {}, now = {}, coming = {}, whole = {};
        for (const [name, keys] of Object.entries(GROUPS)) {
          shares[name] = shareOf(keys);
          now[name] = funding[name].total;
          coming[name] = future.received * shares[name];
          whole[name] = now[name] + coming[name];
        }
        const only = (paid, received) => ({ received, balance: paid - received });
        lifeFunding = { shareYear: BY.last, shares, present: now, future: coming, total: whole,
          individualOnly: { present: only(present.paid, now.individual), future: only(future.paid, coming.individual), total: only(total.paid, whole.individual) } };
      }
      const fullBasic = PB.basic_full_monthly_yen * 12;
      lifetime = {
        sex, table: LT.table, tableYear: LT.year, lastAge, fromAge: age + 1, years: rows.length,
        expectedYears: LT.ex[sex][age] != null ? LT.ex[sex][age] : null,   // 現在の年齢の平均余命
        // lastWorkAge: これからの年に働く最後の年齢(年収がある最後の年。なければ null)。startWorkAge: 働き始める年齢
        retireAge, lastWorkAge: rows.reduce((last, x) => (x.base > 0 && works && x.age < retireAge ? x.age : last), null), startWorkAge: startAge,
        pensionAge: startEff,
        // 年金。source は "input"(入力した受給額)か "formula"(式)。annual は、保険料を納め終えた後の年額(支給停止を引く前)。
        // first は、受け取り始めた年の額(その年までに納めた分。在職老齢年金による支給停止 stopped を引いた額が annual)。
        pension: pensionInput ? { source: "input", annual: pensionInput.annual, startAge: pensionInput.startAge }
          : { source: "formula", startAge: startEff, claimAge, factor, annual: factor * (E + B), earnings: factor * E, basic: factor * B,
            basicMonths: Math.round(B / fullBasic * PB.basic_full_months), first: firstYear, stoppedYears, stoppedTotal },
        // present: 現在まで(年金の受給権を除く)。future: これから(生存の割合をかけた額)。total: 生涯(現在まで + これから)。
        // それぞれ、公的部門の合計と、国、自治体、社会保険ごとの、渡した額、受け取った額、収支。
        present, future, total, rightsExcluded,
        // funding: 受け取った額を財源で分けた額(現在まで、これから、生涯)と、個人が払う税と保険料で賄われた分だけを受け取った額とした場合の収支
        funding: lifeFunding,
        // items: これからの年の項目ごとの額(生存の割合をかけた額)。byAge: これからの各年(生存の割合をかけない額)。workplace: 勤め先の台帳の、これからの分。
        items, byAge: rows, workplace,
        children: kids.length ? { items: childFuture, share: opt.childrenShare } : null,
        spouse: spouse ? { items: spouseFuture, share: opt.spouseShare, pension: { annual: SB, startAge: spouseStart, months: Math.round(SB / fullBasic * PB.basic_full_months) } } : null,
      };
    }
    return {
      age, startAge, kind: works ? input.work : "none", share, prefName: pref ? pref.name : "全国平均",
      // 互換のための値: 現在の場所(最後の期間)と、育った場所(最初の期間。現在の場所と違う場合)
      prefGrownName: first && first.place && (first.pref !== current.pref || first.muni !== current.muni || hadGrown) ? first.place.name : null,
      grownUntil: first ? periods[1].fromAge - 1 : 17,
      muni: pref && pref.muni ? pref.muni : null, placeIndex: pref ? pref.index : 1,
      road: roadInfo(road, pref), roadGrown: first ? roadInfo(first.road, first.place) : null,
      // 住んだ場所の期間ごとの値。used は、その期間に当たる年が1年以上あるか。source は入力の配列での位置。
      places: periods.map((p) => ({ fromAge: p.fromAge, toAge: p.toAge, used: p.toAge >= p.fromAge, source: p.source,
        name: p.place ? p.place.name : "全国平均", index: p.place ? p.place.index : 1,
        common: p.place ? p.place.common : D.public.local_common_per_capita_national,
        muni: p.place && p.place.muni ? p.place.muni : null, road: roadInfo(p.road, p.place) })),
      localCommon, books, totals, publicBalance: pub, byAge, steps,
      everWorked: startAge <= lastWorkAge,
      medical,
      // 年金にかかる税と、高齢の年の保険料、介護の給付。latest は直近1年の計算の中身(公的年金等の雑所得、介護保険料の段階、
      // 後期高齢者医療の保険料の軽減、国民健康保険を計上した理由、入力した保険料を使ったか)。years はそれぞれを計上した年の数。
      // careBenefit は介護の給付の累計と直近1年。
      elderly,
      // たばこ、酒、ガソリン、自動車にかかる税。入力がなければ null。項目ごとの1年の額、計上した年数、累計、直近1年と、入力から計算した1年の量
      excise,
      // lostToIncomeLimit: その年の制度で、所得制限がなければ受け取れた児童手当 − 実際の額(現在の物価)。現在の制度には所得制限がないので、直近1年は0。
      // allowanceCurrentRule: 現在の制度を全期間に当てた場合の児童手当。byRegime: 児童手当を各年の制度で計算したか。
      // lostSchoolSupport: その年の制度で、所得制限で受けられなかった高校の就学支援金(公立の額、現在の物価)。同じ額を、自治体に渡した額の「公立高校の授業料」に計上している。
      // untilAge: 子どもの分を出す最後の年齢。childcareFromAge: 保育所に通い始めた年齢(通っていなければ null)。
      children: kids.length ? { years: kids, items: childItems, privateCost: childCost, share: opt.childrenShare,
        lostToIncomeLimit: lost, allowanceCurrentRule: currentRule, byRegime: !!HA, lostSchoolSupport: lostSchool,
        untilAge: CHILD_UNTIL_AGE, childcareFromAge: ccFrom } : null,
      options: opt, rightsSkipped: opt.pensionRights && !rightsOn,
      // receipts: 受け取った額も各年の値にした場合の、系列の範囲(年度)。していなければ null。
      // from は、国と自治体の額を各年の値にした最初の年(系列と消費者物価指数の両方がある最初の年)
      history: opt.history ? { first: root.NC_HISTORY.first, wageLatest: root.NC_HISTORY.wage_latest, cpiLatest: root.NC_HISTORY.cpi_latest,
        receipts: RH ? { central: [Math.max(RH.central.first, D.cpi.first), RH.central.last], pref: [RH.pref.first, RH.pref.last],
          school: [RH.school.first, RH.school.last], medical: [Math.max(RH.medical.first, D.cpi.first), RH.medical.last],
          medicalBase: RH.medical.base, cpiFirst: D.cpi.first, seriesFirst: RH.central.first } : null } : null,
      publicPaid, common, destinations, commonBreakdown,
      // 消費税の計算に使った、消費の割合(docs/method.md の 5.3)。mode は "income"(年収の階級ごとの値)か "average"(全員同じ値)。
      // base は全員同じ値。latest は直近1年に使った値(kind、位置に使った額 xMan(万円。年収。withPension が true なら年収と年金の合計)、
      // 比、消費の割合、標準税率と軽減税率の対象の割合、手取り、消費の額)。消費がなければ null。
      consumption: { mode: opt.consumption, base: D.public.consumption_propensity, shares: P.consumption_tax.assumed_spending_shares,
        year: root.NC_CONSUMPTION ? root.NC_CONSUMPTION.year : null, latest: consumptionLatest },
      // 受け取った額を、公的部門の支出の財源の割合で分けた額と、個人が払う税と保険料で賄われた分だけを受け取りとした場合の収支
      funding,
      // 過去の年収の入力。入力がなければ null。used は計算に使った点、ignored は使わなかった点と理由
      incomeHistory,
      // 年金の年額のうち、現在までに保険料を納めた年に増えた分の合計(報酬比例の分、基礎年金の分、扶養していた配偶者の基礎年金の分)
      accrual,
      // 扶養していた配偶者(docs/method.md の 3.10)。入力がなければ null。items は、配偶者の分として計算した項目(割合をかける前の額)。
      // deduction は、配偶者控除で減った所得税と住民税(控除の額の表がなければ null)。pension は、第3号被保険者の期間の月数と、その分の基礎年金の年額。
      spouse: spouse ? { fromAge: spouse.fromAge, toAge: spouse.toAge, continues: spouse.toAgeGiven == null || spouse.toAgeGiven > age, share: spouse.share,
        years: spouse.years, items: spouse.items, deduction: spouse.deduction,
        pension: { months: spouse.pensionMonths, annual: accrual.spouseBasic } } : null,
      // これからの年の見込みと、生涯の収支(docs/method.md の 3.9)。生命表がない環境では null
      lifetime,
      // 会社ごとの労働分配率(docs/method.md の 4.5)。会社員が会社を指定し、会社の値を受け取った場合のほかは null。
      // basis は使った方法("consolidated" か "parent")、laborShare はその方法の労働分配率(計算できなければ null)、used は計算に使ったか。
      // consolidated と parent は、それぞれの方法の従業員数、利益、利益の種類、人件費、付加価値、労働分配率、1人当たりの額。
      company,
    };
  }

  // 比較の相手: 同じ生まれ年、同じ学歴と学校の、平均的な会社員。
  // 本人が65歳以上の場合は、65歳まで平均的な会社員として働き(64歳の年まで。各年齢の年収は賃金統計の平均)、
  // 65歳から平均的な厚生年金(老齢基礎年金を含む平均月額 × 12)を受けている人にする。
  // 保険料の入力はないので、65歳以上の介護保険料、国民健康保険、後期高齢者医療の保険料は式で計算される。
  function peerInput(input) {
    const age = D.year - input.birthYear;
    const start = EDUCATION[input.education].start;
    // 性別(これからの年の生存の割合に使う)は、本人と同じにする。仕事をやめる年齢と、年金を受け取り始める年齢は、初めの値(65歳)のままにする。
    const base = { birthYear: input.birthYear, education: input.education, school: input.school, university: input.university,
      pref: null, filed: true, options: input.options, sex: input.sex };
    const AP = P.average_pension;
    if (age >= AP.start_age) {
      return Object.assign(base, { work: "none", stopAge: AP.start_age, lastIncome: averageIncome(input.education, AP.start_age - 1),
        pension: { annual: AP.employees_pension_monthly_yen * AP.months_per_year, startAge: AP.start_age } });
    }
    // 働き始める前の年齢の人は、働き始める年齢の平均年収を入れる(現在までの年収は0のままで、これからの年の年収のもとになる)
    return Object.assign(base, { work: "employee", income: averageIncome(input.education, Math.max(age, start)),
      industry: "104", size: "26" });
  }

  root.NC = { compute, peerInput, averageIncome, employeeInsurance, selfInsurance, incomeTaxes, employmentIncome, spouseDeduction,
    pensionIncome, carePremium, lateElderlyPremium, careBenefit, consumptionTax, consumptionRule, interpolate, laborShare, companyRow, companyBasis, EDUCATION, LEDGERS };
})(typeof window !== "undefined" ? window : globalThis);
