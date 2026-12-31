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
  // 「その年の制度で計算する」を選んだ場合は、regime(年) が返すその年の値を渡す(docs/method.md の 13.9)。

  // 過去の年の制度。NC_HISTORY(site/history.js)にある年の値を、P と同じ形にして返す。
  // 表にない項目(国民健康保険、個人事業税、労災保険、支出の割合など)は P の値をそのまま使う。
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

  // 自営業の社会保険料(国民年金と国民健康保険)
  function selfInsurance(income, age, R = P) {
    const n = R.national_health_insurance;
    const base = Math.max(0, income - n.base_deduction);
    const part = (k) => Math.min(n.cap_yen[k], base * n.income_rate[k] + n.per_capita_yen[k]);
    const r = { base, medical: 0, support: 0, child: 0, care: 0 };
    if (age < 75) {
      r.medical = part("medical"); r.support = part("support"); r.child = part("child");
      if (inRange(age, n.care_ages)) r.care = part("care");
    }
    r.health = r.medical + r.support + r.child + r.care;
    r.pension = inRange(age, R.national_pension.ages) ? R.national_pension.monthly_yen * 12 : 0;
    return r;
  }

  // 所得にかかる税。totalIncome は給与所得または事業の所得、insurance は本人が払った社会保険料。
  function incomeTaxes(totalIncome, insurance, R = P) {
    const it = R.income_tax, rt = R.resident_tax;
    const basic = basicDeduction(totalIncome, R);
    const taxable = Math.floor(Math.max(0, totalIncome - insurance - basic) / 1000) * 1000;
    const row = it.brackets.find((b) => b[0] === null || taxable <= b[0]);
    const baseTax = bracketTax(taxable, R);
    const residentBase = Math.max(0, totalIncome - insurance - rt.basic_deduction);
    const levied = residentBase > 0;
    // 住民税の所得割。2006年度までは段階税率の表(brackets)、2007年度からは一律の率。
    const residentLevy = rt.brackets ? tableTax(residentBase, rt.brackets) : residentBase * rt.income_rate;
    return {
      basic, taxable, rate: row[1], subtract: row[2], baseTax,
      incomeTax: (baseTax - taxCredit(baseTax, it.credit)) * (1 + it.reconstruction_surtax_rate),
      residentBase, residentTax: residentLevy - taxCredit(residentLevy, rt.credit) + (levied ? rt.per_capita_yen : 0),
      forestTax: levied ? rt.forest_environment_tax_yen : 0,
    };
  }

  // 消費税。手取りに消費の割合をかけ、標準税率と軽減税率の支出に分ける。
  function consumptionTax(disposable, R = P) {
    const c = R.consumption_tax, sh = c.assumed_spending_shares;
    const spending = Math.max(0, disposable) * D.public.consumption_propensity;
    const std = spending * sh.standard / (1 + c.standard.total);
    const red = spending * sh.reduced / (1 + c.reduced.total);
    return {
      spending, std, red,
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
  const sides = () => ({ received: {}, paid: {} });

  // 入力から、所属先ごとの受け取りと渡した額を出す。
  // 返す内容: books(項目ごとの累計と直近1年)、byAge(年齢ごとの項目別の額)、steps(直近1年の計算式)
  function compute(input) {
    const age = D.year - input.birthYear;
    const edu = EDUCATION[input.education];
    // 働き始めた年齢。入力(input.startAge)が数でなければ、最終学歴から決める(docs/method.md の 3.3)。
    const givenStart = input.startAge != null && input.startAge !== "" ? Number(input.startAge) : NaN;
    const startAge = Number.isFinite(givenStart) ? Math.max(0, Math.round(givenStart)) : edu.start;
    const works = input.work !== "none";
    // 選べる仮定(docs/method.md の13章)。指定がなければ最初の版と同じ計算をする。
    const opt = Object.assign({ commonAlloc: "equal", pensionRights: false, childrenShare: 0, roadScope: "municipal", history: false }, input.options);
    opt.history = !!(opt.history && root.NC_HISTORY); // 過去の制度の表がない環境では、現在の制度を当てはめる
    const W = D.allocation.work_income_per_capita, PB = P.pension_benefit;
    const allShare = D.allocation.common_all_share; // 個人に切り分けられない支出のうち、全員のための支出の割合
    const commonEqual = { total: 0, latest: 0 }, commonScaled = { total: 0, latest: 0 };
    const rightsOn = opt.pensionRights && !input.pension; // すでに年金を受けている人は、入力した受給額だけを計上する
    // 本人の医療費が、同じ年齢の平均の何倍か(入力値。指定がなければ1)。全期間に同じ値を使う。子どもの分には使わない。
    const medRatio = Number.isFinite(input.medicalRatio) ? Math.max(0, input.medicalRatio) : 1;
    const medical = { ratio: medRatio, average: { total: 0, latest: 0 }, own: { total: 0, latest: 0 } };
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

    // その年齢での基準額(年収、または自営業の付加価値)。現在の額を賃金統計の比で過去に延ばす。
    function scaled(base, a) {
      if (a < startAge || a > lastWorkAge) return 0;
      return base * averageIncome(input.education, a) / averageIncome(input.education, refAge);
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
    const kind = works ? input.work : "employee"; // 働いていない人の過去の勤めは会社員として扱う
    const industry = works && input.work === "employee" ? input.industry : "104";
    const size = works && input.work === "employee" ? input.size : "26";
    const share = kind === "employee" ? laborShare(industry, size) : null;

    for (let a = 0; a <= age; a++) {
      const now = a === age;
      byAge[a] = { age: a, year: input.birthYear + a, base: 0 };
      for (const k of LEDGERS) byAge[a][k] = sides();

      // その年齢での年収(自営業は付加価値)
      // 数でない入力と負の入力は0として扱う(負のままだと、所得に比例させて配る受け取りが負になる)
      const rawBase = scaled(kind === "self" ? input.valueAdded : (works ? input.income : input.lastIncome || 0), a);
      const base = Number.isFinite(rawBase) && rawBase > 0 ? rawBase : 0;
      byAge[a].base = base;
      // 渡した額をその年の制度で計算する場合(13.9): その年の制度 R、名目にする係数 nf、現在の物価に直す係数 rf。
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
      const lc = pf ? pf.common : D.public.local_common_per_capita_national;
      const perCapita = D.public.central_common_per_capita + lc;
      commonEqual.total += perCapita; commonScaled.total += perCapita * ratio;
      if (now) { commonEqual.latest += perCapita; commonScaled.latest += perCapita * ratio; }
      if (rd) {
        const rdOwn = rd.metersPerPerson * D.place.road_unit, rdAvg = roadAverageOf(pf);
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
          const ownP = (rd.prefectural || 0) * RD.pref_unit, ownN = (rd.national || 0) * RD.national_unit;
          add("local", "received", "住所から割り出した都道府県道の費用", ownP, a);
          add("local", "received", "平均の都道府県道の費用(差し引き)", -RD.pref_avg * f, a);
          add("national", "received", "住所から割り出した国道の費用", ownN, a);
          add("national", "received", "平均の国道の費用(差し引き)", -RD.national_avg * f, a);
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
      add("national", "received", "個人に切り分けられない支出", D.public.central_common_per_capita * factor, a);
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
        const publicCost = local ? local[stage === "elementary" ? 0 : 1] : D.public.school[stage];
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
      const medOwn = med.benefit * medRatio;
      add("social", "received", "医療の給付", medOwn, a);
      medical.average.total += med.benefit; medical.own.total += medOwn;
      if (now) { medical.average.latest += med.benefit; medical.own.latest += medOwn; }
      const pension = input.pension && a >= input.pension.startAge ? input.pension.annual : 0;
      const welfare = input.welfare && a >= input.welfare.startAge ? input.welfare.annual : 0;
      add("social", "received", "年金", pension, a);
      add("local", "received", "生活保護", welfare, a);
      if (now) {
        step("social", "received", "医療の給付",
          `${group(MEDICAL_GROUPS, a)}の1人当たり国民医療費${yen(med.per_capita)} × 保険が給付した割合${pc(med.share)}`
          + (medRatio !== 1 ? ` × 平均に対する本人の医療費の割合${pc(medRatio)}(入力値)` : ""), medOwn);
        if (pension) step("social", "received", "年金", "入力値", pension);
        if (welfare) step("local", "received", "生活保護", "入力値", welfare);
      }

      // --- 仕事 ---
      let cash = (pension + welfare) / rf; // 手元に入る額(その年の名目の額)。消費税の計算に使う
      let insurance = 0, taxes = null, businessTax = 0, totalIncome = 0;
      // 年金の受給権のうち、この年に増えた分(年額)。保険料を納めた年にだけ増える。
      let rightEarnings = 0, rightBasic = 0, pensionBaseNow = 0;

      // 自営業は、事業をしている年(働き始めた年齢から現在まで)に、付加価値が0でも国民年金と国民健康保険の保険料を計上する
      // (docs/method.md の 7.1)。付加価値が0の年には、付加価値、税、消費税は出てこない。
      if (kind === "self" && a >= startAge && a <= lastWorkAge) {
        add("work", "paid", "付加価値", nominal * rf, a);
        if (now && base > 0) step("work", "paid", "付加価値", "売上 − 仕入 − 外部に支払った経費 − 減価償却費(入力値から計算)", base);
        cash += nominal;
        totalIncome = nominal;
        if (input.filed) {
          const si = selfInsurance(nominal, a, R);
          insurance = si.pension + si.health;
          const n = P.national_health_insurance;
          add("social", "paid", "国民年金", si.pension * rf, a);
          if (now && si.pension) step("social", "paid", "国民年金", `月額${yen(P.national_pension.monthly_yen)} × 12`, si.pension);
          for (const [k, name] of [["medical", "医療分"], ["support", "支援金分"], ["child", "子ども分"], ["care", "介護分"]]) {
            add("social", "paid", `国民健康保険(${name})`, si[k] * rf, a);
            if (now && si[k]) step("social", "paid", `国民健康保険(${name})`,
              `(所得${yen(base)} − ${yen(n.base_deduction)}) × ${pc(n.income_rate[k])} + 均等割${yen(n.per_capita_yen[k])}。上限${yen(n.cap_yen[k])}`, si[k]);
          }
          if (si.pension) rightBasic = PB.basic_full_monthly_yen * 12 * 12 / PB.basic_full_months;
          businessTax = R.business_tax.rate * Math.max(0, nominal - R.business_tax.owner_deduction);
          if (now && businessTax) step("local", "paid", "個人事業税",
            `(所得${yen(base)} − 事業主控除${yen(P.business_tax.owner_deduction)}) × ${pc(P.business_tax.rate)}`, businessTax);
        }
      } else if (base > 0) {
        const si = employeeInsurance(nominal, a, R);
        // 所得を申告していない場合は、社会保険に加入していないとみなし、会社負担の社会保険料を0とする(docs/method.md の 4.1)。
        // 人件費は額面の給与だけになり、社会保険の欄にも勤め先の欄にも保険料は出ない。
        const employer = input.filed ? si.employer : 0;
        const personnel = nominal + employer;
        const contribution = kind === "public" ? personnel : personnel / share;
        add("work", "received", "給与(額面)", nominal * rf, a);
        add("work", "received", "会社負担の社会保険料", employer * rf, a);
        add("work", "paid", "寄与(付加価値)", contribution * rf, a);
        cash += nominal;
        totalIncome = employmentIncome(nominal, R);
        if (now) {
          step("work", "received", "給与(額面)", "入力値", base);
          if (input.filed) step("work", "received", "会社負担の社会保険料", "社会保険の欄の「会社分」の合計", employer);
          const cost = input.filed ? `人件費${yen(personnel)}` : `額面の給与${yen(personnel)}(申告していないので、会社負担の社会保険料は0)`;
          step("work", "paid", "寄与(付加価値)", kind === "public" ? `${cost}と同額(公務員)` : `${cost} ÷ 労働分配率${pc(share)}`, contribution);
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
            if (now && amount) step("social", "paid", `${name}(本人分と会社分)`,
              `保険料の対象になる額${yen(baseAmount)} × ${pc(rate)} = ${yen(amount)}。半分ずつ負担`, amount);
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
            step("national", "paid", "給与所得(計算の前提)", `年収${yen(base)} − 給与所得控除${yen(base - totalIncome)}`, totalIncome);
          }
        }
      } else if (a >= 20 && !works && input.premiums && a > lastWorkAge) {
        insurance = input.premiums / rf; // 入力値は現在の物価の額として扱う
        add("social", "paid", "入力した保険料", input.premiums, a);
        if (now) step("social", "paid", "入力した保険料", "入力値", insurance);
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
        taxes = incomeTaxes(totalIncome, insurance, R);
        if (now) {
          step("national", "paid", "課税所得(計算の前提)",
            `所得${yen(totalIncome)} − 社会保険料${yen(insurance)} − 基礎控除${yen(taxes.basic)}。千円未満を切り捨て`, taxes.taxable);
          step("national", "paid", "所得税",
            `(課税所得${yen(taxes.taxable)} × ${pc(taxes.rate)} − ${yen(taxes.subtract)}) × ${1 + P.income_tax.reconstruction_surtax_rate}(復興特別所得税を含む)`, taxes.incomeTax);
          if (taxes.forestTax) step("national", "paid", "森林環境税", "定額", taxes.forestTax);
          step("local", "paid", "住民税",
            `(所得${yen(totalIncome)} − 社会保険料${yen(insurance)} − 基礎控除${yen(P.resident_tax.basic_deduction)}) × ${pc(P.resident_tax.income_rate)} + 均等割${yen(P.resident_tax.per_capita_yen)}`, taxes.residentTax);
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
      const ct = consumptionTax(cash - deducted, R);
      add("national", "paid", "消費税(国の分)", ct.national * rf, a);
      add("local", "paid", "消費税(地方の分)", ct.local * rf, a);
      if (now && ct.spending) {
        const sh = C.assumed_spending_shares;
        step("national", "paid", "消費(計算の前提)",
          `手取り(収入${yen(cash)} − 税と保険料${yen(deducted)}) × 消費の割合${pc(D.public.consumption_propensity)}`, ct.spending);
        step("national", "paid", "消費税(国の分)",
          `標準税率の対象(消費の${pc(sh.standard)}、税抜き${yen(ct.std)}) × ${pc(C.standard.national)} + 軽減税率の対象(消費の${pc(sh.reduced)}、税抜き${yen(ct.red)}) × ${pc(C.reduced.national)}`, ct.national);
        step("local", "paid", "消費税(地方の分)",
          `標準税率の対象${yen(ct.std)} × ${pc(C.standard.local)} + 軽減税率の対象${yen(ct.red)} × ${pc(C.reduced.local)}`, ct.local);
      }
    }

    // --- たばこ、酒、ガソリン、自動車にかかる税(docs/method.md の 13.10) ---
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
    // 高校の就学支援金の所得制限(NC_HISTORY.high_school_support)を当てる(docs/method.md の 13.7)。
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
        options: { commonAlloc: opt.commonAlloc } });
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
      history: opt.history ? { first: root.NC_HISTORY.first, wageLatest: root.NC_HISTORY.wage_latest, cpiLatest: root.NC_HISTORY.cpi_latest } : null,
      publicPaid, common, destinations, commonBreakdown,
    };
  }

  // 比較の相手: 同じ生まれ年、同じ学歴と学校の、平均的な会社員
  function peerInput(input) {
    const age = D.year - input.birthYear;
    const start = EDUCATION[input.education].start;
    return {
      birthYear: input.birthYear, education: input.education, school: input.school, university: input.university,
      work: "employee", income: age >= start ? averageIncome(input.education, age) : 0,
      industry: "104", size: "26", pref: null, filed: true, options: input.options,
    };
  }

  root.NC = { compute, peerInput, averageIncome, employeeInsurance, selfInsurance, incomeTaxes, employmentIncome,
    consumptionTax, laborShare, EDUCATION, LEDGERS };
})(typeof window !== "undefined" ? window : globalThis);
