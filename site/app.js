// 画面の処理。入力を読み、calc.js で計算し、結果を HTML にして表示する。
(function (root) {
  "use strict";
  const D = root.NC_DATA, NC = root.NC;
  const LEDGER_NAMES = { work: "勤め先", national: "国", local: "自治体", social: "社会保険" };

  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  // 金額は万円で表示する。収支には符号を付ける。
  function man(yen, signed) {
    const v = Math.round(yen / 10000);
    const body = Math.abs(v).toLocaleString("ja-JP") + "万円";
    const sign = (c) => `<span class="sign">${c}</span>`; // 符号は本文の書体で表示する
    if (!signed) return (v < 0 ? sign("−") : "") + body;
    return sign(v > 0 ? "+" : v < 0 ? "−" : "±") + body;
  }
  const tone = (yen) => (Math.round(yen / 10000) > 0 ? "pos" : Math.round(yen / 10000) < 0 ? "neg" : "zero");
  const pct = (x) => (x * 100).toFixed(1) + "%";

  function itemsTable(title, items) {
    const rows = Object.entries(items);
    if (!rows.length) return "";
    return `<table><thead><tr><th scope="col">${esc(title)}</th><th scope="col">累計</th><th scope="col">直近1年</th></tr></thead><tbody>`
      + rows.map(([k, v]) => `<tr><th scope="row">${esc(k)}</th><td>${man(v.total)}</td><td>${man(v.latest)}</td></tr>`).join("")
      + "</tbody></table>";
  }

  function breakdown(res, key) {
    const b = res.books[key];
    const body = itemsTable("渡した額", b.paid) + itemsTable("受け取り", b.received);
    return body ? `<details><summary>内訳を見る</summary><div class="scroll">${body}</div></details>` : "";
  }

  function balanceCard(res, peer, key, note) {
    const t = res.totals[key], p = peer.totals[key];
    return `<article class="card">
      <h3>${LEDGER_NAMES[key]}</h3>
      <p class="big ${tone(t.balance.total)}">${man(t.balance.total, true)}</p>
      <p class="caption">累計の収支(渡した額 − 受け取り)</p>
      <dl>
        <div><dt>渡した額(累計)</dt><dd>${man(t.paid.total)}</dd></div>
        <div><dt>受け取り(累計)</dt><dd>${man(t.received.total)}</dd></div>
        <div><dt>直近1年の収支</dt><dd class="${tone(t.balance.latest)}">${man(t.balance.latest, true)}</dd></div>
        <div><dt>同い年の平均的な会社員(累計)</dt><dd>${man(p.balance.total, true)}</dd></div>
      </dl>
      ${note ? `<p class="note">${note}</p>` : ""}
      ${breakdown(res, key)}
    </article>`;
  }

  function workCard(res, peer) {
    const t = res.totals.work, p = peer.totals.work;
    let body;
    if (!res.everWorked) {
      body = `<p class="big zero">空欄</p><p class="caption">働いた期間がないので、この欄には何も計上しない。</p>`;
    } else if (res.kind === "self") {
      body = `<p class="big">${man(t.paid.total)}</p>
        <p class="caption">生んだ付加価値(累計)。売上 − 仕入 − 外部に支払った経費 − 減価償却費</p>
        <dl><div><dt>直近1年の付加価値</dt><dd>${man(t.paid.latest)}</dd></div></dl>
        <p class="note">事業と本人が同じなので、収支は出さない。</p>`;
    } else {
      const notes = [];
      if (res.kind === "public") {
        notes.push("公務員の寄与は、統計の約束により人件費と同額とする。収支が0になるのは測り方によるもので、働きの大きさを表していない。");
      } else {
        if (res.kind === "none") notes.push("過去に勤めていた期間は、全産業・全規模の会社員として計算した。");
        notes.push(`労働分配率 ${pct(res.share)} を使った。寄与 = 人件費 ÷ 労働分配率。業種と規模の平均による値で、本人の働きぶりは反映していない。`);
        if (res.share >= 1) notes.push("この業種と規模の会社は、平均すると人件費より少ない付加価値しか生んでいない。そのため収支が赤字になる。");
      }
      body = `<p class="big">${man(t.paid.total)}</p>
        <p class="caption">寄与(本人の仕事が生んだ付加価値、累計)</p>
        <dl>
          <div><dt>人件費(累計)</dt><dd>${man(t.received.total)}</dd></div>
          <div><dt>付加価値のうち会社に残った分(累計)</dt><dd class="${tone(t.balance.total)}">${man(t.balance.total, true)}</dd></div>
          <div><dt>同(直近1年)</dt><dd class="${tone(t.balance.latest)}">${man(t.balance.latest, true)}</dd></div>
          <div><dt>同い年の平均的な会社員(累計)</dt><dd>${man(p.balance.total, true)}</dd></div>
        </dl>
        ${notes.map((n) => `<p class="note">${n}</p>`).join("")}`;
    }
    return `<article class="card"><h3>勤め先</h3>${body}${breakdown(res, "work")}</article>`;
  }

  function formulas(res, input) {
    const d = res.detail, L = [];
    const P = D.params;
    L.push(`年齢は${res.age}歳。${res.age + 1}年分(0歳の年から現在の年まで)を合計した。`);
    L.push(`国の個人に切り分けられない支出: 1人当たり年${man(D.public.central_common_per_capita)}(${D.public.years.sna_fiscal_year}年度)。`);
    L.push(`自治体の個人に切り分けられない支出: ${esc(res.prefName)}で1人当たり年${man(res.localCommon)}。`);
    if (d.salary) {
      L.push(`直近1年の人件費 = 給与${man(d.salary)} + 会社負担の社会保険料${man(d.employer)} = ${man(d.personnel)}。`);
      if (res.share) L.push(`直近1年の寄与 = ${man(d.personnel)} ÷ ${pct(res.share)} = ${man(d.contribution)}。`);
      if (input.filed) L.push(`給与所得 = ${man(d.employmentIncome)}(給与所得控除の後)。課税所得 = ${man(d.taxable)}(社会保険料${man(d.insurance)}と基礎控除を引いた額)。`);
    }
    if (d.valueAdded) {
      L.push(`直近1年の付加価値 = ${man(d.valueAdded)}。この額を事業の所得として税と保険料を計算した。`);
      if (input.filed) L.push(`課税所得 = ${man(d.taxable)}(国民年金と国民健康保険の保険料${man(d.insurance)}と基礎控除を引いた額)。国民健康保険は横浜市の料率を使った。`);
    }
    if (!input.filed) L.push("所得を申告していないので、所得税、住民税、個人事業税、社会保険料を0とした。");
    L.push(`消費税: 手取り${man(d.disposable)} × 消費の割合${pct(D.public.consumption_propensity)} = 消費${man(d.spending)}。そのうち標準税率の対象を${pct(P.consumption_tax.assumed_spending_shares.standard)}、軽減税率の対象を${pct(P.consumption_tax.assumed_spending_shares.reduced)}と仮定した。`);
    L.push(`過去の年収は、現在の額に賃金統計(${D.wage.year}年)の年齢別平均年収の比をかけて推計した。${res.startAge}歳より前は0とした。`);
    L.push(`医療の給付は、各年齢の1人当たりの平均額(${D.medical.year}年度)。本人が実際に使った額ではない。`);
    return `<ul class="plain">${L.map((x) => `<li>${x}</li>`).join("")}</ul>`;
  }

  function render(res, peer, input) {
    const pub = res.publicBalance, ppub = peer.publicBalance;
    const localNote = "自治体の支出の多くは国からの移転で賄われている。そのため自治体の収支は赤字に、国の収支は黒字に寄る。";
    return `
      <div class="cards">
        ${workCard(res, peer)}
        ${balanceCard(res, peer, "national")}
        ${balanceCard(res, peer, "local", localNote)}
        ${balanceCard(res, peer, "social")}
      </div>
      <article class="card total">
        <h3>公的部門の合計(国 + 自治体 + 社会保険)</h3>
        <p class="big ${tone(pub.total)}">${man(pub.total, true)}</p>
        <p class="caption">累計の収支。直近1年は ${man(pub.latest, true)}。同い年の平均的な会社員は累計 ${man(ppub.total, true)}。</p>
        <p class="note">勤め先の数字は、この合計に足せない。勤め先から受け取った給与の一部が税と保険料になるので、同じ金が両方に出てくる。</p>
      </article>
      <h3 class="sub">この数字の出し方</h3>
      ${formulas(res, input)}`;
  }

  root.NCApp = { render, man };
  if (typeof document === "undefined") return;

  // ---------- ここから画面 ----------
  const $ = (id) => document.getElementById(id);
  const num = (id) => { const v = parseFloat($(id).value); return Number.isFinite(v) ? v : 0; };
  const yen = (id) => num(id) * 10000; // 入力は万円

  function fillOptions() {
    const ind = $("industry");
    ind.innerHTML = D.labor.industry_order.map((c) =>
      `<option value="${c}">${esc(c === "104" ? "全産業(分からない場合)" : D.labor.industries[c].name)}</option>`).join("")
      + `<option value="FIN">金融業、保険業</option>`;
    $("size").innerHTML = D.labor.size_order.map((c) =>
      `<option value="${c}">${esc(c === "26" ? "全規模(分からない場合)" : D.labor.sizes[c].replace(" - ", "〜"))}</option>`).join("");
    $("pref").innerHTML = Object.keys(D.public.pref).sort().map((c) => [c, D.public.pref[c]]).map(([c, v]) =>
      `<option value="${c}"${c === "13000" ? " selected" : ""}>${esc(v.name)}</option>`).join("");
  }

  function readInput() {
    const work = $("work").value;
    const input = {
      birthYear: Math.min(D.year, Math.max(1900, Math.round(num("birthYear")) || 1985)),
      education: $("education").value,
      school: { elementary: $("elementary").value, junior_high: $("juniorHigh").value, high: $("high").value },
      university: $("university").value,
      work, pref: $("pref").value, filed: $("filed").value === "yes",
      financialIncome: yen("financialIncome"), propertyTax: yen("propertyTax"),
    };
    if (work === "employee" || work === "public") input.income = yen("income");
    if (work === "employee") { input.industry = $("industry").value; input.size = $("size").value; }
    if (work === "self") input.valueAdded = Math.max(0, yen("sales") - yen("purchases") - yen("expenses") - yen("depreciation"));
    if (work === "none") {
      if ($("stopAge").value !== "") input.stopAge = Math.round(num("stopAge"));
      input.lastIncome = yen("lastIncome");
      input.premiums = yen("premiums");
    }
    if (num("pensionAnnual") > 0) input.pension = { annual: yen("pensionAnnual"), startAge: num("pensionStart") || 65 };
    if (num("welfareAnnual") > 0) input.welfare = { annual: yen("welfareAnnual"), startAge: num("welfareStart") || 0 };
    return input;
  }

  function showFields() {
    const work = $("work").value, edu = $("education").value;
    for (const el of document.querySelectorAll("[data-work]")) {
      el.hidden = !el.dataset.work.split(" ").includes(work);
    }
    $("universityField").hidden = !NC.EDUCATION[edu].univ;
    $("highField").hidden = !NC.EDUCATION[edu].high;
    $("sizeField").hidden = work !== "employee" || $("industry").value === "FIN";
  }

  function update() {
    showFields();
    const input = readInput();
    const res = NC.compute(input), peer = NC.compute(NC.peerInput(input));
    $("result").innerHTML = render(res, peer, input);
    $("exampleFlag").hidden = touched;
  }

  let touched = false;
  function start() {
    fillOptions();
    document.querySelector("form").addEventListener("submit", (e) => e.preventDefault());
    for (const ev of ["input", "change"]) {
      document.querySelector("form").addEventListener(ev, (e) => { if (e.isTrusted) touched = true; update(); });
    }
    $("dataYears").textContent =
      `国と自治体の支出は${D.public.years.sna_fiscal_year}年度、学校の経費と都道府県別の差は${D.public.years.local_detail_fiscal_year}年度、`
      + `労働分配率は${D.labor.years[0]}〜${D.labor.years[D.labor.years.length - 1]}年度の合算、賃金は${D.wage.year}年、医療費は${D.medical.year}年度、税率と保険料率は${D.year}年の値。`;
    update();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})(typeof window !== "undefined" ? window : globalThis);
