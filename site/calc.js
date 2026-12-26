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

  // 速算表: [上限, 率, 控除額] の表から税額を出す
  function bracketTax(taxable) {
    const row = P.income_tax.brackets.find((b) => b[0] === null || taxable <= b[0]);
    return Math.max(0, taxable * row[1] - row[2]);
  }

  function employmentIncome(salary) {
    const t = P.income_tax.employment_income_deduction;
    const row = t.table.find((r) => r[0] === null || salary <= r[0]);
    const deduction = Math.max(t.min, salary * row[1] + row[2]);
    return Math.max(0, salary - deduction);
  }

  function basicDeduction(totalIncome) {
    return P.income_tax.basic_deduction.find((b) => b[0] === null || totalIncome <= b[0])[1];
  }

  // 会社員と公務員の社会保険料。本人分と会社分を返す。
  function employeeInsurance(salary, age) {
    const s = P.employee_social_insurance;
    const months = D.assumptions.bonus_months;
    const monthly = salary / (12 + months);
    const bonus = salary - monthly * 12; // 年2回に等分
    const pensionBase = age < 70
      ? Math.min(monthly, s.pension.monthly_cap) * 12 + 2 * Math.min(bonus / 2, s.pension.bonus_cap_per_payment) : 0;
    const healthBase = age < 75
      ? Math.min(monthly, s.health.monthly_cap) * 12 + Math.min(bonus, s.health.annual_bonus_cap) : 0;
    const careRate = inRange(age, s.care.ages) ? s.care.rate : 0;
    const split = s.pension.rate * pensionBase + (s.health.rate + careRate + s.child_support.rate) * healthBase;
    return {
      employee: split / 2 + s.employment.employee_rate * salary,
      employer: split / 2 + s.employment.employer_rate * salary
        + s.child_contribution.employer_rate * pensionBase + s.workers_compensation.employer_rate * salary,
    };
  }

  // 自営業の社会保険料(国民年金と国民健康保険)
  function selfInsurance(income, age) {
    const n = P.national_health_insurance;
    const base = Math.max(0, income - n.base_deduction);
    let health = 0;
    if (age < 75) {
      for (const k of ["medical", "support", "child"]) {
        health += Math.min(n.cap_yen[k], base * n.income_rate[k] + n.per_capita_yen[k]);
      }
      if (inRange(age, n.care_ages)) {
        health += Math.min(n.cap_yen.care, base * n.income_rate.care + n.per_capita_yen.care);
      }
    }
    const pension = inRange(age, P.national_pension.ages) ? P.national_pension.monthly_yen * 12 : 0;
    return { pension, health };
  }

  // 所得にかかる税。totalIncome は給与所得または事業の所得、insurance は本人が払った社会保険料。
  function incomeTaxes(totalIncome, insurance) {
    const it = P.income_tax, rt = P.resident_tax;
    const taxable = Math.floor(Math.max(0, totalIncome - insurance - basicDeduction(totalIncome)) / 1000) * 1000;
    const incomeTax = bracketTax(taxable) * (1 + it.reconstruction_surtax_rate);
    const residentBase = Math.max(0, totalIncome - insurance - rt.basic_deduction);
    const levied = residentBase > 0;
    return {
      taxable, incomeTax,
      residentTax: residentBase * rt.income_rate + (levied ? rt.per_capita_yen : 0),
      forestTax: levied ? rt.forest_environment_tax_yen : 0,
    };
  }

  // 消費税。手取りに消費の割合をかけ、標準税率と軽減税率の支出に分ける。
  function consumptionTax(disposable) {
    const c = P.consumption_tax, sh = c.assumed_spending_shares;
    const spending = Math.max(0, disposable) * D.public.consumption_propensity;
    const std = spending * sh.standard / (1 + c.standard.total);
    const red = spending * sh.reduced / (1 + c.reduced.total);
    return {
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

  const LEDGERS = ["work", "national", "local", "social"];

  function emptyBooks() {
    const b = {};
    for (const k of LEDGERS) b[k] = { received: {}, paid: {} };
    return b;
  }

  // 入力から、所属先ごとの受け取りと渡した額を、累計と直近1年について出す。
  function compute(input) {
    const age = D.year - input.birthYear;
    const edu = EDUCATION[input.education];
    const startAge = input.startAge != null ? input.startAge : edu.start;
    const works = input.work !== "none";
    const lastWorkAge = works ? age : (input.stopAge != null ? input.stopAge - 1 : -1);
    const refAge = Math.max(startAge, Math.min(lastWorkAge, age));
    const books = emptyBooks();
    const detail = {};

    function add(ledger, side, label, amount, a) {
      if (!amount) return;
      const item = books[ledger][side][label] || (books[ledger][side][label] = { total: 0, latest: 0 });
      item.total += amount;
      if (a === age) item.latest += amount;
    }

    // その年齢での基準額(年収、または自営業の付加価値)。現在の額を賃金統計の比で過去に延ばす。
    function scaled(base, a) {
      if (a < startAge || a > lastWorkAge) return 0;
      return base * averageIncome(input.education, a) / averageIncome(input.education, refAge);
    }

    const pref = input.pref && D.public.pref[input.pref];
    const localCommon = pref ? pref.common : D.public.local_common_per_capita_national;
    const E = P.education;
    const kind = works ? input.work : "employee"; // 働いていない人の過去の勤めは会社員として扱う
    const industry = works && input.work === "employee" ? input.industry : "104";
    const size = works && input.work === "employee" ? input.size : "26";
    const share = kind === "employee" ? laborShare(industry, size) : null;

    for (let a = 0; a <= age; a++) {
      // --- 受け取り: 個人に切り分けられない支出 ---
      add("national", "received", "個人に切り分けられない支出", D.public.central_common_per_capita, a);
      add("local", "received", "個人に切り分けられない支出", localCommon, a);

      // --- 受け取り: 学校 ---
      const stage = a >= 6 && a <= 11 ? "elementary" : a >= 12 && a <= 14 ? "junior_high"
        : a >= 15 && a <= 17 && edu.high ? "high" : null;
      if (stage) {
        const type = input.school[stage];
        let amount;
        if (type === "public") amount = D.public.school[stage];
        else if (stage === "high") amount = E.private_high_school_subsidy_per_student_yen + E.high_school_tuition_support_cap_yen;
        else amount = E.private_junior_high_subsidy_per_student_yen;
        add("local", "received", type === "public" ? "公立学校の経費" : "私立学校への補助", amount, a);
      }
      if (inRange(a, edu.univ) && input.university !== "public") {
        add("national", "received", input.university === "national" ? "国立大学への支出" : "私立大学への補助",
          D.public.university[input.university], a);
      }

      // --- 受け取り: 医療、年金、生活保護 ---
      add("social", "received", "医療の給付", D.medical.benefit[group(MEDICAL_GROUPS, a)], a);
      const pension = input.pension && a >= input.pension.startAge ? input.pension.annual : 0;
      const welfare = input.welfare && a >= input.welfare.startAge ? input.welfare.annual : 0;
      add("social", "received", "年金", pension, a);
      add("local", "received", "生活保護", welfare, a);

      // --- 仕事 ---
      const base = scaled(kind === "self" ? input.valueAdded : (works ? input.income : input.lastIncome || 0), a);
      let cash = pension + welfare; // 手元に入る額。消費税の計算に使う
      let insurance = 0, taxes = { incomeTax: 0, residentTax: 0, forestTax: 0, taxable: 0 }, businessTax = 0;
      let row = null;

      if (base > 0 && kind === "self") {
        add("work", "paid", "付加価値", base, a);
        cash += base;
        if (input.filed) {
          const si = selfInsurance(base, a);
          insurance = si.pension + si.health;
          add("social", "paid", "国民年金の保険料", si.pension, a);
          add("social", "paid", "国民健康保険の保険料", si.health, a);
          taxes = incomeTaxes(base, insurance);
          businessTax = P.business_tax.rate * Math.max(0, base - P.business_tax.owner_deduction);
        }
        row = { valueAdded: base };
      } else if (base > 0) {
        const si = employeeInsurance(base, a);
        const personnel = base + si.employer;
        const contribution = kind === "public" ? personnel : personnel / share;
        add("work", "received", "給与(額面)", base, a);
        add("work", "received", "会社負担の社会保険料", si.employer, a);
        add("work", "paid", "寄与(付加価値)", contribution, a);
        cash += base;
        if (input.filed) {
          insurance = si.employee;
          add("social", "paid", "保険料(本人分)", si.employee, a);
          add("social", "paid", "保険料(会社分)", si.employer, a);
          taxes = incomeTaxes(employmentIncome(base), insurance);
        }
        row = { salary: base, employer: si.employer, personnel, contribution, share,
          employmentIncome: employmentIncome(base) };
      } else if (a >= 20 && !works && input.premiums && (a > lastWorkAge)) {
        insurance = input.premiums;
        add("social", "paid", "入力した保険料", insurance, a);
      }

      // 金融所得と固定資産税は、現在の額しか分からないので直近1年にだけ計上する
      let financeNational = 0, financeLocal = 0;
      if (a === age && input.financialIncome) {
        financeNational = input.financialIncome * P.financial_income_tax.national;
        financeLocal = input.financialIncome * P.financial_income_tax.local;
        cash += input.financialIncome;
      }

      add("national", "paid", "所得税", taxes.incomeTax, a);
      add("national", "paid", "森林環境税", taxes.forestTax, a);
      add("national", "paid", "金融所得にかかる税(国の分)", financeNational, a);
      add("local", "paid", "住民税", taxes.residentTax, a);
      add("local", "paid", "個人事業税", businessTax, a);
      add("local", "paid", "金融所得にかかる税(地方の分)", financeLocal, a);
      if (a === age) add("local", "paid", "固定資産税", input.propertyTax || 0, a);

      const disposable = cash - insurance - taxes.incomeTax - taxes.residentTax - taxes.forestTax
        - businessTax - financeNational - financeLocal;
      const ct = consumptionTax(disposable);
      add("national", "paid", "消費税(国の分)", ct.national, a);
      add("local", "paid", "消費税(地方の分)", ct.local, a);

      if (a === age) {
        Object.assign(detail, row || {}, { insurance, taxable: taxes.taxable, disposable,
          spending: Math.max(0, disposable) * D.public.consumption_propensity });
      }
    }

    // 合計と収支
    const totals = {};
    for (const k of LEDGERS) {
      const sum = (side, key) => Object.values(books[k][side]).reduce((s, v) => s + v[key], 0);
      totals[k] = {
        received: { total: sum("received", "total"), latest: sum("received", "latest") },
        paid: { total: sum("paid", "total"), latest: sum("paid", "latest") },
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
    return {
      age, startAge, kind: works ? input.work : "none", share, prefName: pref ? pref.name : "全国平均",
      localCommon, books, totals, publicBalance: pub, detail,
      everWorked: startAge <= lastWorkAge,
    };
  }

  // 比較の相手: 同じ生まれ年、同じ学歴と学校の、平均的な会社員
  function peerInput(input) {
    const age = D.year - input.birthYear;
    const start = EDUCATION[input.education].start;
    return {
      birthYear: input.birthYear, education: input.education, school: input.school, university: input.university,
      work: "employee", income: age >= start ? averageIncome(input.education, age) : 0,
      industry: "104", size: "26", pref: null, filed: true,
    };
  }

  root.NC = { compute, peerInput, averageIncome, employeeInsurance, selfInsurance, incomeTaxes, employmentIncome,
    consumptionTax, laborShare, EDUCATION, LEDGERS };
})(typeof window !== "undefined" ? window : globalThis);
