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
  // 入力した割合の表示。小数は必要な桁だけ出す(50%、12.5%)
  const ratioText = (x) => parseFloat((x * 100).toFixed(2)) + "%";

  const yenText = (n) => Math.round(n).toLocaleString("ja-JP") + "円";
  // 年ごとの表は万円、小数1桁
  const man1 = (yen) => (yen ? (yen / 10000).toFixed(1) : "0");

  function itemsTable(title, items) {
    const rows = Object.entries(items);
    if (!rows.length) return "";
    const sum = (k) => rows.reduce((t, [, v]) => t + v[k], 0);
    return `<table><thead><tr><th scope="col">${esc(title)}</th><th scope="col">累計</th><th scope="col">直近1年</th></tr></thead><tbody>`
      + rows.map(([k, v]) => `<tr><th scope="row">${esc(k)}</th><td>${man(v.total)}</td><td>${man(v.latest)}</td></tr>`).join("")
      + `</tbody><tfoot><tr><th scope="row">計</th><td>${man(sum("total"))}</td><td>${man(sum("latest"))}</td></tr></tfoot></table>`;
  }

  // 直近1年の計算式。項目ごとに式と金額(円)を並べる。
  function stepsTable(res, key) {
    const rows = res.steps.filter((x) => x.ledger === key);
    if (!rows.length) return "";
    const part = (side, title) => {
      const r = rows.filter((x) => x.side === side);
      if (!r.length) return "";
      return `<tr class="group"><th colspan="2" scope="colgroup">${title}</th></tr>` + r.map((x) =>
        `<tr><th scope="row">${esc(x.label)}<span class="formula">${esc(x.formula)}</span></th><td>${x.amount ? yenText(x.amount) : ""}</td></tr>`).join("");
    };
    return `<details><summary>直近1年の計算式</summary><div class="scroll"><table class="steps"><tbody>${part("paid", "渡した額")}${part("received", "受け取り")}</tbody></table></div></details>`;
  }

  // 年ごとの表では、保険料の項目を「本人分」「会社分」などにまとめる
  function shortLabel(label) {
    const m = label.match(/\((本人分|会社分)\)$/);
    if (m && !label.startsWith("給与")) return `保険料(${m[1]})`;
    if (label.startsWith("国民健康保険")) return "国民健康保険";
    return label;
  }

  function yearlyTable(res, key) {
    const cols = { paid: [], received: [] };
    for (const side of ["paid", "received"]) {
      for (const label of Object.keys(res.books[key][side])) {
        const s = shortLabel(label);
        if (!cols[side].includes(s)) cols[side].push(s);
      }
    }
    if (!cols.paid.length && !cols.received.length) return "";
    const head = `<tr><th scope="col">年齢</th><th scope="col">西暦</th>`
      + cols.paid.map((c) => `<th scope="col">渡:${esc(c)}</th>`).join("")
      + cols.received.map((c) => `<th scope="col">受:${esc(c)}</th>`).join("") + `<th scope="col">収支</th></tr>`;
    const body = res.byAge.map((r) => {
      const cell = (side, c) => {
        let v = 0;
        for (const [label, amount] of Object.entries(r[key][side])) if (shortLabel(label) === c) v += amount;
        return `<td>${man1(v)}</td>`;
      };
      return `<tr><th scope="row">${r.age}</th><td>${r.year}</td>${cols.paid.map((c) => cell("paid", c)).join("")}`
        + `${cols.received.map((c) => cell("received", c)).join("")}<td class="${tone(r.balance[key])}">${man1(r.balance[key])}</td></tr>`;
    }).join("");
    return `<details><summary>年ごとの明細(万円)</summary><p class="caption">「渡」は渡した額、「受」は受け取り。</p><div class="scroll tall"><table class="yearly"><thead>${head}</thead><tbody>${body}</tbody></table></div></details>`;
  }

  function breakdown(res, key) {
    const b = res.books[key];
    const body = itemsTable("渡した額", b.paid) + itemsTable("受け取り", b.received);
    if (!body) return "";
    return `<details open><summary>内訳(累計と直近1年)</summary><div class="scroll">${body}</div></details>`
      + stepsTable(res, key) + yearlyTable(res, key);
  }

  // 全体の年ごとの表: 年収と、所属先ごとの収支
  function overallYearly(res) {
    const hist = !!res.history; // その年の制度で計算した場合は、名目の年収の列を足す
    const body = res.byAge.map((r) => `<tr><th scope="row">${r.age}</th><td>${r.year}</td><td>${man1(r.base)}</td>${hist ? `<td>${man1(r.nominal != null ? r.nominal : r.base)}</td>` : ""}`
      + ["work", "national", "local", "social", "public"].map((k) => `<td class="${tone(r.balance[k])}">${man1(r.balance[k])}</td>`).join("") + "</tr>").join("");
    return `<details><summary>年ごとの収支の一覧(万円)</summary>
      <p class="caption">年収は、現在の額から賃金統計の比で推計した各年齢の額(自営業は付加価値)。${hist ? "名目の年収は、それにその年の賃金の指数の比をかけた額で、税と保険料の計算に使った。" : ""}</p>
      <div class="scroll tall"><table class="yearly"><thead><tr><th scope="col">年齢</th><th scope="col">西暦</th><th scope="col">年収</th>${hist ? '<th scope="col">名目の年収</th>' : ""}<th scope="col">勤め先</th><th scope="col">国</th><th scope="col">自治体</th><th scope="col">社会保険</th><th scope="col">公的部門の合計</th></tr></thead><tbody>${body}</tbody></table></div></details>`;
  }

  // 比較の相手(同い年の平均的な会社員)。本人が65歳以上の場合は出さない(peer は null)。docs/method.md の9章。
  const PEER_MAX_AGE = 64;
  const peerOf = (input, res) => (res.age > PEER_MAX_AGE ? null : NC.compute(NC.peerInput(input)));
  const peerRow = (peer, key) => (peer ? `<div><dt>同い年の平均的な会社員(累計)</dt><dd>${man(peer.totals[key].balance.total, true)}</dd></div>` : "");

  function balanceCard(res, peer, key, note) {
    const t = res.totals[key];
    return `<article class="card">
      <h3>${LEDGER_NAMES[key]}</h3>
      <p class="big ${tone(t.balance.total)}">${man(t.balance.total, true)}</p>
      <p class="caption">累計の収支(渡した額 − 受け取り)</p>
      <dl>
        <div><dt>渡した額(累計)</dt><dd>${man(t.paid.total)}</dd></div>
        <div><dt>受け取り(累計)</dt><dd>${man(t.received.total)}</dd></div>
        <div><dt>直近1年の収支</dt><dd class="${tone(t.balance.latest)}">${man(t.balance.latest, true)}</dd></div>
        ${peerRow(peer, key)}
      </dl>
      ${note ? `<p class="note">${note}</p>` : ""}
      ${breakdown(res, key)}
    </article>`;
  }

  function workCard(res, peer) {
    const t = res.totals.work;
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
          ${peerRow(peer, "work")}
        </dl>
        ${notes.map((n) => `<p class="note">${n}</p>`).join("")}`;
    }
    return `<article class="card"><h3>勤め先</h3>${body}${breakdown(res, "work")}</article>`;
  }

  const ALLOC_NAMES = { equal: "人口で均等に割る", mixed: "全員のための支出だけ所得に比例させる", income: "すべて仕事の所得に比例させる" };

  // 選べる仮定の組み合わせごとに、公的部門の収支を並べる
  function scenarioTable(res, input) {
    const rows = [];
    for (const c of ["equal", "mixed", "income"]) for (const r of [false, true]) {
      const current = c === res.options.commonAlloc && r === res.options.pensionRights;
      const x = current ? res : NC.compute(Object.assign({}, input, { options: Object.assign({}, res.options, { commonAlloc: c, pensionRights: r }) }));
      const b = x.publicBalance;
      rows.push(`<tr${current ? ' class="current"' : ""}><th scope="row">${ALLOC_NAMES[c]}${current ? "(表示中)" : ""}</th>`
        + `<td>${r ? (x.rightsSkipped ? "入れない(受給中)" : "入れる") : "入れない"}</td>`
        + `<td class="${tone(b.total)}">${man(b.total, true)}</td><td class="${tone(b.latest)}">${man(b.latest, true)}</td></tr>`);
    }
    return `<h4>仮定を変えた場合の、公的部門の収支</h4>
      <p class="caption">「支出の配り方」は、個人に切り分けられない支出を各人に配る方法。</p>
      <div class="scroll"><table><thead><tr><th scope="col">支出の配り方</th><th scope="col">年金の受給権</th><th scope="col">累計</th><th scope="col">直近1年</th></tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
  }

  // 項目を key の値ごとに合計する
  function groupBy(list, key, order) {
    const m = {};
    for (const d of list) {
      const g = m[d[key]] || (m[d[key]] = { share: 0, total: 0, latest: 0 });
      g.share += d.share; g.total += d.total; g.latest += d.latest;
    }
    return order.filter((k) => m[k]).map((k) => [k, m[k]]);
  }
  const shareRow = (name, v, extra) => `<tr><th scope="row">${esc(name)}</th><td>${pct(v.share)}</td><td>${man(v.total)}</td><td>${man(v.latest)}</td>${extra || ""}</tr>`;
  const shareHead = (title, extra) => `<thead><tr><th scope="col">${title}</th><th scope="col">構成比</th><th scope="col">累計</th><th scope="col">直近1年</th>${extra || ""}</tr></thead>`;
  const TARGETS = ["全員", "特定の人", "特定の地域や産業", "国外"];
  const FUTURES = ["つながる", "つながらない", "分けられない"];

  // 公的部門に渡した額の行き先
  function destinationCard(res) {
    const paid = res.publicPaid;
    if (!paid.total) {
      return `<article class="card total"><h3>渡した額の行き先</h3><p class="caption">公的部門に渡した額がないので、行き先は出さない。</p></article>`;
    }
    const d = res.destinations;
    return `<article class="card total">
      <h3>渡した額の行き先</h3>
      <p class="caption">国、自治体、社会保険に渡した額(累計 ${man(paid.total)}、直近1年 ${man(paid.latest)})を、公的部門全体の支出(${D.allocation.functions_year}年度)の構成比で分けた。</p>
      <div class="scroll"><table>${shareHead("将来の生産につながるか")}<tbody>${groupBy(d, "future", FUTURES).map(([k, v]) => shareRow(k, v)).join("")}</tbody></table>
      <table>${shareHead("誰のための支出か")}<tbody>${groupBy(d, "target", TARGETS).map(([k, v]) => shareRow(k, v)).join("")}</tbody></table></div>
      <details><summary>機能ごとの明細</summary><div class="scroll"><table>${shareHead("支出の機能", '<th scope="col">誰のため</th><th scope="col">将来の生産</th>')}<tbody>
        ${d.map((x) => shareRow(x.label, x, `<td>${esc(x.target)}</td><td>${esc(x.future)}</td>`)).join("")}</tbody></table></div></details>
      <p class="note">「将来の生産につながるか」と「誰のための支出か」は、このサイトで置いた仮の分類である。子ども、教育、研究開発を「つながる」、主に高齢者が受け取る給付を「つながらない」、それ以外を「分けられない」とした。</p>
      <p class="note">税と保険料の種類ごとの使い道は区別していない。渡した額が、公的部門の支出全体と同じ構成比で使われたと仮定している。支出の一部は借入で賄われている。</p>
    </article>`;
  }

  // 子ども: 公的部門が子どもに使った額、親に支給された額、家計が払った費用
  function childrenCard(res) {
    const c = res.children;
    if (!c) return "";
    const rows = Object.entries(c.items);
    const sum = (k) => rows.reduce((t, [, v]) => t + v[k], 0);
    const shareText = c.share === 1 ? "全額を本人の受け取りに入れている。" : c.share === 0.5 ? "半分を本人の受け取りに入れている。" : "本人の受け取りには入れていない。";
    // 児童手当を各年の制度で計算した場合だけ、所得制限で受けられなかった額と、現在の制度を当てた場合の額を出す
    const regimeRows = c.byRegime ? `<div><dt>所得制限で受けられなかった児童手当(累計)</dt><dd>${man(c.lostToIncomeLimit.total)}</dd></div>
        <div><dt>同(直近1年)</dt><dd>${man(c.lostToIncomeLimit.latest)}</dd></div>
        <div><dt>現在の制度を全期間に当てた場合の児童手当(累計)</dt><dd>${man(c.allowanceCurrentRule.total)}</dd></div>
        <div><dt>所得制限で受けられなかった高校の就学支援金(累計)</dt><dd>${man(c.lostSchoolSupport.total)}</dd></div>
        <div><dt>同(直近1年)</dt><dd>${man(c.lostSchoolSupport.latest)}</dd></div>` : "";
    const allowanceNote = c.byRegime
      ? "児童手当は、各年の制度の額(子ども手当と特例給付を含む)を、消費者物価指数で現在の物価に直した。所得制限は、本人を受給者とみなし、本人のその年の名目の年収だけで判定した。限度額の表の扶養親族の数には、その年に児童手当の対象の年齢にある子だけを数え、配偶者は数えていない。現在の制度には所得制限がないので、直近1年の受けられなかった額は0になる。出産育児一時金は現在の制度の額。"
      : "児童手当と出産育児一時金は現在の制度の額。";
    // 高校の就学支援金の所得制限(その年の制度で計算した場合)。所得制限で受けられなかった額がある年度の範囲と、年収の目安を、表から読んで書く
    const HS = c.byRegime && root.NC_HISTORY && root.NC_HISTORY.high_school_support;
    const hsYears = HS ? Object.keys(HS.years).filter((y) => HS.years[y].lost > 0).map(Number) : [];
    const hsRule = hsYears.length ? HS.years[Math.min(...hsYears)] : null;
    const schoolNote = hsRule
      ? `高校の就学支援金は、子どもが15〜17歳の年(公立高校として計算している)について、所得制限があった${Math.min(...hsYears)}〜${Math.max(...hsYears)}年度(${hsRule.from}年度以降に入学した子)に、本人のその年の名目の年収が年収の目安(${man(hsRule.limit)})以上の場合、受けられなかった額(年${yenText(hsRule.lost)}を現在の物価に直した額)を出した。同じ額を、親が払った「公立高校の授業料」として、自治体に渡した額に入れた。${HS.first - 1}年度以前の授業料は計上していない。`
      : "";
    // 保育所に通った場合の公費
    const CC = D.params.childcare;
    const childcareNote = c.childcareFromAge != null
      ? `保育所の公定価格(基本分)は、通い始めた${c.childcareFromAge}歳の年から5歳の年まで、${CC.fiscal_year}年度の基本分単価(保育所、保育標準時間、定員81〜90人)の月額 × 12 を計上した。地域区分は、その年に住んでいた場所が東京都の特別区なら「20/100地域」、それ以外は「その他地域」とした。基本分だけで、処遇改善などの加算を含まないので、実際の給付額より少ない。0〜2歳の保護者の負担(保育料)は引いていない。3〜5歳の保育料は、現在の制度では無償である。過去の年にも同じ単価を当てた。`
      : "保育所への公費は、「子どもが保育所に通い始めた年齢」を選ぶと計上する。";
    return `<article class="card total">
      <h3>子ども(${c.years.length}人。${c.years.join("年、")}年生まれ)</h3>
      <p class="caption">公的部門が子どもに使った額と、子どもについて支給された額。子どもが${c.untilAge}歳の年までの分を出している。${shareText}</p>
      <div class="scroll"><table><thead><tr><th scope="col">項目</th><th scope="col">累計</th><th scope="col">直近1年</th></tr></thead><tbody>
        ${rows.map(([k, v]) => `<tr><th scope="row">${esc(k)}</th><td>${man(v.total)}</td><td>${man(v.latest)}</td></tr>`).join("")}
        </tbody><tfoot><tr><th scope="row">計</th><td>${man(sum("total"))}</td><td>${man(sum("latest"))}</td></tr></tfoot></table></div>
      <dl><div><dt>家計が払った子育ての費用(統計の平均、累計)</dt><dd>${man(c.privateCost.total)}</dd></div>
        <div><dt>同(直近1年)</dt><dd>${man(c.privateCost.latest)}</dd></div>
        ${regimeRows}</dl>
      <p class="note">子どもへの支出は、子どもを1人の人として、本人と同じ方法で計算した(住んでいる場所はその年の本人の場所、学校は公立、医療の給付は年齢別の平均)。子どもが${c.untilAge}歳の年までを計上した。${c.untilAge + 1}歳以上の年は、子ども自身の収支であり、ここには出していない。${allowanceNote}育児休業給付、子どもの医療費の助成は入っていない。</p>
      <p class="note">${childcareNote}</p>
      ${schoolNote ? `<p class="note">${schoolNote}</p>` : ""}
      <p class="note">家計が払った費用は、国立成育医療研究センターの2024年の調査の年齢別の平均(預貯金と保険を除く)。本人の実際の額ではない。公的部門の収支には入れていない。子どもが将来払う税と保険料も入れていない。</p>
    </article>`;
  }

  // 住んだ場所の期間の書き方。last は現在の場所の期間(最後の期間)。
  function periodText(p, last) {
    if (p.fromAge === p.toAge) return (last ? "現在の" : "") + `${p.fromAge}歳の年`;
    return last ? `${p.fromAge}歳から現在の${p.toAge}歳まで` : `${p.fromAge}歳から${p.toAge}歳まで`;
  }
  // 計算に使った期間(当たる年が1年以上ある期間)に、書き方を付けて返す
  function usedPlaces(res) {
    const used = res.places.filter((p) => p.used);
    return used.map((p, i) => Object.assign({ text: periodText(p, i === used.length - 1) }, p));
  }

  // 住所から割り出した道路と水道管。r は計算結果の道路の値、place は住所から割り出した結果、title はその場所に住んだ期間。
  function placeCard(r, place, title) {
    if (!r || !place) return "";
    const P = D.place;
    const others = Object.entries(place.assigned).filter(([k]) => k !== "市区町村道等")
      .map(([k, v]) => `${esc(k)} ${Math.round(v).toLocaleString("ja-JP")}m`).join("、");
    return `<article class="card total">
      <h3>住所から割り出した道路、水道管、配電線(${esc(title)}、${esc(place.title)})</h3>
      <p class="caption">この期間の各年に、次の値を使った。区画 ${place.code}(2020年の人口 ${place.population.toLocaleString("ja-JP")}人)。${place.moved ? "住所の点は人が住んでいない区画にあったので、最も近い、人が住んでいる区画を使った。" : ""}</p>
      <dl>
        <div><dt>この区画に割り当たった市区町村道</dt><dd>${Math.round(place.municipal).toLocaleString("ja-JP")}m</dd></div>
        <div><dt>1人当たり</dt><dd>${r.metersPerPerson.toFixed(1)}m(全国平均 ${P.road_national_m_per_person}m)</dd></div>
        <div><dt>道路の費用(年)</dt><dd>${yenText(r.own)}</dd></div>
        <div><dt>同、市区町村の平均</dt><dd>${yenText(r.average)}</dd></div>
        ${r.all ? `<div><dt>都道府県道(1人当たり ${r.prefectural.toFixed(1)}m)の費用(年)</dt><dd>${yenText(r.ownPrefectural)}</dd></div>
        <div><dt>同、全国平均</dt><dd>${yenText(P.pref_avg)}</dd></div>
        <div><dt>国道(1人当たり ${r.national.toFixed(1)}m)の費用(年)</dt><dd>${yenText(r.ownNational)}</dd></div>
        <div><dt>同、全国平均</dt><dd>${yenText(P.national_avg)}</dd></div>` : ""}
        <div><dt>水道管の費用(年、収支には入れない)</dt><dd>${yenText(r.pipe)}</dd></div>
        <div><dt>下水道管の費用(年、収支には入れない)</dt><dd>${yenText(r.sewer)}</dd></div>
        <div><dt>配電線(架空線)の建設費の目安(年額ではない。収支には入れない)</dt><dd>${yenText(r.power)}</dd></div>
      </dl>
      <p class="note">規則: 住所から半径${P.radius_m / 1000}kmの道路を${P.step_m}mごとに区切り、各区間を、最も近い「人が住んでいる約500m四方の区画」に割り当てた。本人の区画に割り当たった市区町村道の長さを、区画の人口で割った。通過する車や、区画の外から来る人の利用は考えていない。</p>
      <p class="note">道路の費用 = 1人当たりの長さ × 市町村道の事業費の全国平均(1m当たり年${yenText(P.road_unit)}、${P.road_year}年度)。自治体の受け取りでは、平均の道路の費用と入れ替えた。${r.all ? `国道(1m当たり年${yenText(P.national_unit)})と都道府県道(同${yenText(P.pref_unit)})も、同じ規則で割り当てて入れ替えた。高速道路は入れていない。` : `国道と都道府県道は入れ替えていない${others ? `(この区画に割り当たった長さ: ${others})` : ""}。`}</p>
      <p class="note">水道管の費用 = 道路と同じ長さの水道管があるとみなし、1m当たり年${yenText(P.pipe_unit)}(更新の工事費${yenText(P.pipe_cost)} ÷ ${P.pipe_years}年)をかけた。水道は料金と公費の両方で賄われているので、公的部門の収支には入れていない。</p>
      <p class="note">下水道管の費用 = 道路と同じ長さの下水道管があるとみなし、1m当たり年${yenText(P.sewer_unit)}(更新の単価${yenText(P.sewer_cost)} ÷ ${P.sewer_years}年)をかけた。下水道も料金と公費の両方で賄われているので、収支には入れていない。下水道がない地域では合併処理浄化槽を使う。標準的な設置費用は${yenText(P.septic_cost)}(5人槽)で、個人が設置する場合はその${Math.round(P.septic_public_share * 100)}%が公費になる。</p>
      <p class="note">配電線(架空線)の建設費の目安 = 道路と同じ長さの配電線があるとみなし、1m当たり${yenText(P.power_unit)}(電柱と電線の整備費の目安、1km当たり約${P.power_per_km / 1e8}億円)をかけた。1年当たりの額ではなく、建設にかかる額である。電気は料金で賄われ、税は入っていないので、収支には入れていない。採算の取れない地域の配電の費用は、同じ電力会社の供給区域の利用者が、料金の中で負担している。配電線の年間の維持費は、公的な出典で確認できなかったので出していない。</p>
    </article>`;
  }

  // 住んでいる市区町村の、目的別の1人当たり歳出を全国平均と並べる
  function municipalTable(res) {
    const m = res.muni, M = root.NC_MUNI;
    if (!m || !M) return "";
    const rows = M.keys.map((k) => {
      const v = m.perCapita[k], n = M.national[k];
      return `<tr><th scope="row">${esc(M.labels[k])}</th><td>${yenText(v)}</td><td>${yenText(n)}</td><td>${(v / n).toFixed(2)}倍</td></tr>`;
    }).join("");
    return `<h4>${esc(m.name)}${usedPlaces(res).length > 1 ? "(現在の場所)" : ""}の1人当たりの歳出(${M.year}年度)</h4>
      <p class="caption">市区町村の普通会計の決算額 ÷ 人口(${m.population.toLocaleString("ja-JP")}人)。都道府県の分は含まない。自治体の受け取りには、都道府県の分と合わせた指数(全国平均の${res.placeIndex.toFixed(2)}倍)を使った。</p>
      <div class="scroll"><table><thead><tr><th scope="col">目的</th><th scope="col">この市区町村</th><th scope="col">全国平均</th><th scope="col">比</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  }

  // 個人に切り分けられない支出の内訳の目安
  function commonCard(res) {
    const c = res.common;
    if (!c.total) return "";
    const d = res.commonBreakdown;
    return `<article class="card total">
      <h3>個人に切り分けられない支出の内訳(目安)</h3>
      <p class="caption">国と自治体から受け取ったとした額(累計 ${man(c.total)}、直近1年 ${man(c.latest)})を、公的部門の支出のうち個人への給付を除いた分(${D.allocation.functions_year}年度)の構成比で分けた。</p>
      <div class="scroll"><table>${shareHead("誰のための支出か")}<tbody>${groupBy(d, "target", TARGETS).map(([k, v]) => shareRow(k, v)).join("")}</tbody></table></div>
      <details><summary>機能ごとの明細</summary><div class="scroll"><table>${shareHead("支出の機能", '<th scope="col">誰のため</th>')}<tbody>
        ${d.slice().sort((a, b) => b.total - a.total).map((x) => shareRow(x.label, x, `<td>${esc(x.target)}</td>`)).join("")}</tbody></table></div></details>
      <p class="note">この計算で使う「個人に切り分けられない支出」と、統計の機能別支出は、範囲が完全には一致しない。構成比を当てはめた目安である。</p>
      ${municipalTable(res)}
    </article>`;
  }

  function notes(res, input) {
    const L = [];
    L.push(`年齢は${res.age}歳。${res.age + 1}年分(0歳の年から現在の年まで)を合計した。`);
    L.push(`過去の年収は、現在の額に賃金統計(${D.wage.year}年)の年齢別平均年収の比をかけて推計した。${res.startAge}歳(${input.startAge != null ? "入力した、働き始めた年齢" : "最終学歴から決めた、働き始めた年齢"})より前は0とした。`);
    if (res.history) {
      const h = res.history;
      L.push(`渡した額(税と社会保険料)と、給与、会社負担の社会保険料、寄与は、その年の制度で計算した。各年の名目の年収(今の水準の年収 × その年の賃金の指数 ÷ 最新年の指数)にその年の税率と保険料率を当て、出た額を消費者物価指数で現在の物価に直した。賃金の指数は${h.wageLatest}年まで、消費者物価指数は${h.cpiLatest}年までの値があり、それより後の年は最新年の値を使った。`);
      L.push(`受け取りの側は、児童手当を除いて、現在の給付の水準のままである。過去の制度の表は${h.first}年からで${res.byAge.some((r) => r.regimeYear && r.regimeYear !== r.year && (r.base > 0 || Object.keys(r.national.paid).length)) ? `、${h.first - 1}年以前の年は${h.first}年の制度と指数で計算した` : "ある"}。国民健康保険、個人事業税、労災保険は現在の規則を使った。出典で確認できていない値は、最も近い確認済みの年の値で埋めている(計算方法の13.9)。`);
    } else {
      L.push("過去の各年も、現在の税率、保険料率、給付の水準で計算した。");
    }
    const perCapita = `人口1人当たりの仕事の所得(${yenText(D.allocation.work_income_per_capita)}、${D.allocation.work_income_year}年度)`;
    if (res.options.commonAlloc === "income") {
      L.push(`個人に切り分けられない支出は、仕事の所得に比例させて配った。倍率は、本人の仕事の所得 ÷ ${perCapita}。仕事の所得がない年は0になる。`);
    } else if (res.options.commonAlloc === "mixed") {
      L.push(`個人に切り分けられない支出のうち、全員のための支出(防衛、警察、一般行政、研究開発、利子の支払いなど。全体の${pct(D.allocation.common_all_share)})は仕事の所得に比例させて配り、残りは人口で均等に割った。倍率は、本人の仕事の所得 ÷ ${perCapita}。`);
    } else {
      L.push("個人に切り分けられない支出は、人口で均等に割った。");
    }
    if (res.rightsSkipped) {
      L.push("年金の受給額を入力しているので、年金の受給権は計上していない。");
    } else if (res.options.pensionRights) {
      const pb = D.params.pension_benefit;
      L.push(`年金の受給権を受け取りに入れた。保険料を納めた年ごとに、その年に増えた年金額(年額)の${pb.receiving_years}年分を計上した。${pb.receiving_years}年は65歳の平均余命の男女の単純平均。将来の額を割り引いていない。`);
    }
    const used = usedPlaces(res), withRoad = used.filter((p) => p.road);
    L.push(used.length > 1
      ? `自治体の個人に切り分けられない支出は、その年に住んでいた場所の1人当たりの額を使った。${used.map((p) => `${p.text}は${esc(p.name)}(全国平均の${p.index.toFixed(2)}倍)`).join("、")}。`
      : `自治体の個人に切り分けられない支出は、全期間に${esc(used[0].name)}の1人当たりの額を使った。`);
    if (withRoad.length) {
      L.push(`住所から道路の長さを割り出した期間(${withRoad.map((p) => p.text).join("、")})は、個人に切り分けられない支出に入っている平均の道路の費用を引き、割り出した長さの費用を足した。`
        + (withRoad.length < used.length ? "それ以外の期間は、平均の道路の費用のままである。" : ""));
    }
    if (root.NC_SCHOOL && used.some((p) => p.muni)) {
      L.push(`公立の小学校と中学校の経費は、その年に住んでいた市区町村の児童生徒1人当たりの額(${root.NC_SCHOOL.year}年度)を使った。市区町村を選んでいない期間は全国平均を使った。`);
    }
    if (!input.filed) L.push("所得を申告していないので、所得税、住民税、個人事業税、社会保険料を0とした。"
      + (res.kind !== "self" && res.everWorked ? "勤めていた期間は、社会保険に加入していないとみなし、会社負担の社会保険料も0とした。寄与は、額面の給与から計算した。" : ""));
    if (res.kind === "self") L.push("付加価値の全額を事業の所得として、税と保険料を計算した。国民健康保険は横浜市の料率を使った。");
    L.push(res.medical.ratio === 1
      ? `医療の給付は、各年齢の1人当たりの平均額(${D.medical.year}年度)。本人が実際に使った額ではない。`
      : `医療の給付は、各年齢の1人当たりの平均額(${D.medical.year}年度)の${ratioText(res.medical.ratio)}とした(入力値)。全期間に同じ割合を使った。同い年の平均的な会社員と、子どもの分には、平均額を使った。`);
    if (res.excise) {
      // 入力した項目ごとに、計上した年齢の範囲を書く。現在の年齢より後に始める入力は、計上した年がない
      const x = res.excise, a = x.annual, p = x.periods;
      const span = ([from, to]) => (to < from ? `${from}歳からの入力で、計上した年はない` : to === res.age ? `${from}歳から現在まで` : `${from}歳から${to}歳まで`);
      const used = [];
      if (a.cigarettes) used.push(`たばこ(年${Math.round(a.cigarettes).toLocaleString("ja-JP")}本)は${span(p.smoking)}`);
      if (a.liquorLitersTotal) used.push(`酒(年${a.liquorLitersTotal.toFixed(1)}リットル)は${span(p.drinking)}`);
      if (a.gasolineLiters || a.car) used.push(`${[a.gasolineLiters ? `ガソリン(年${Math.round(a.gasolineLiters).toLocaleString("ja-JP")}リットル)` : "", a.car ? "自動車" : ""].filter(Boolean).join("と")}は${span(p.driving)}`);
      L.push(`たばこ、酒、ガソリン、自動車にかかる税は、入力した現在の使い方が続いていたとして、${D.year}年の税額をかけた額を各年に計上した(${used.join("、")}。累計${man(x.total.total)}、直近1年${yenText(x.total.latest)})。`);
      L.push(`これらの税は、過去の年の制度を選んでも${D.year}年の額のままで、同い年の平均的な会社員と子どもの分には入れていない${a.car && a.car !== "kei" ? `。自動車重量税は、車両重量を${esc(a.assumedWeight)}と仮定した` : ""}。`);
    }
    return `<ul class="plain">${L.map((x) => `<li>${x}</li>`).join("")}</ul>`;
  }

  // peer は比較の相手の計算結果(65歳以上では null)。found は、住所から割り出した結果の配列。input.places と同じ並び(ない要素は null)。
  function render(res, peer, input, found) {
    const pub = res.publicBalance;
    const peerText = peer ? `同い年の平均的な会社員は累計 ${man(peer.publicBalance.total, true)}。`
      : `${PEER_MAX_AGE + 1}歳以上では、同い年の平均的な会社員との比較を出していない。`;
    const localNote = "自治体の支出の多くは国からの移転で賄われている。そのため自治体の収支は赤字に、国の収支は黒字に寄る。";
    const md = res.medical;
    const socialNote = md.ratio === 1 ? "" : `医療の給付は、同じ年齢の平均の${ratioText(md.ratio)}とした。平均の場合との差は累計${man(md.own.total - md.average.total, true)}、直近1年${man(md.own.latest - md.average.latest, true)}。`;
    return `
      <div class="cards">
        ${workCard(res, peer)}
        ${balanceCard(res, peer, "national")}
        ${balanceCard(res, peer, "local", localNote)}
        ${balanceCard(res, peer, "social", socialNote)}
      </div>
      <article class="card total">
        <h3>公的部門の合計(国 + 自治体 + 社会保険)</h3>
        <p class="big ${tone(pub.total)}">${man(pub.total, true)}</p>
        <p class="caption">累計の収支。直近1年は ${man(pub.latest, true)}。${peerText}</p>
        <p class="note">勤め先の数字は、この合計に足せない。勤め先から受け取った給与の一部が税と保険料になるので、同じ金が両方に出てくる。</p>
        ${scenarioTable(res, input)}
        ${overallYearly(res)}
      </article>
      ${childrenCard(res)}
      ${usedPlaces(res).map((p) => placeCard(p.road, found && found[p.source], p.text)).join("")}
      ${destinationCard(res)}
      ${commonCard(res)}
      <h3 class="sub">計算の前提</h3>
      ${notes(res, input)}`;
  }

  // ---------- 入力の読み方(画面がなくても試せるように、ここに置く) ----------
  // 量と金額の欄: 数でない値、負の値は0。上限 max より大きい値は max にする(桁あふれで結果が無限大になるのを防ぐ)。
  const amount = (text, max) => { const v = parseFloat(text); return Number.isFinite(v) && v > 0 ? Math.min(v, max) : 0; };
  const MAX_MAN_YEN = 1e12; // 金額の欄の上限(万円)
  const MAX_QUANTITY = 1e9; // たばこ、酒、ガソリンの量の上限
  const MAX_MEDICAL_PERCENT = 1e6; // 医療費の割合の上限(%)
  // 子どもの生まれ年。全角の数字と区切りを半角に直してから、数字の並びを取り出す。
  const parseChildren = (text) => String(text).normalize("NFKC").split(/[^0-9]+/).filter(Boolean).map(Number);
  // 医療費の割合(%)。空欄と数でない値は100%、負の値は0%。
  const medicalRatioOf = (text) => { const v = parseFloat(text); return Number.isFinite(v) ? Math.min(MAX_MEDICAL_PERCENT, Math.max(0, v)) / 100 : 1; };

  // 働き始めた年齢。空欄と数でない値は null(最終学歴から決める)。15歳から100歳までに丸める。
  const startAgeOf = (text) => { const v = parseFloat(text); return Number.isFinite(v) ? Math.min(100, Math.max(15, Math.round(v))) : null; };

  root.NCApp = { render, man, amount, parseChildren, medicalRatioOf, startAgeOf, peerOf, PEER_MAX_AGE, MAX_MAN_YEN, MAX_QUANTITY };
  if (typeof document === "undefined") return;

  // ---------- ここから画面 ----------
  const $ = (id) => document.getElementById(id);
  const num = (id) => { const v = parseFloat($(id).value); return Number.isFinite(v) ? v : 0; };
  const yen = (id) => amount($(id).value, MAX_MAN_YEN) * 10000; // 入力は万円。負の値は0として扱う
  const qty = (id) => amount($(id).value, MAX_QUANTITY);         // たばこ、酒、ガソリンの量

  // 都道府県の選択肢
  const prefOptions = (selected) => Object.keys(D.public.pref).sort()
    .map((c) => `<option value="${c}"${c === selected ? " selected" : ""}>${esc(D.public.pref[c].name)}</option>`).join("");

  function fillOptions() {
    const ind = $("industry");
    ind.innerHTML = D.labor.industry_order.map((c) =>
      `<option value="${c}">${esc(c === "104" ? "全産業(分からない場合)" : D.labor.industries[c].name)}</option>`).join("")
      + `<option value="FIN">金融業、保険業</option>`;
    $("size").innerHTML = D.labor.size_order.map((c) =>
      `<option value="${c}">${esc(c === "26" ? "全規模(分からない場合)" : D.labor.sizes[c].replace(" - ", "〜"))}</option>`).join("");
    $("pref").innerHTML = prefOptions("13000");
    // 車の区分。税額の表(data/params/2026.json の excise.car)にある区分を並べる
    const car = D.params.excise.car;
    $("car").innerHTML = `<option value="none">持っていない</option>`
      + car.class_order.map((k) => `<option value="${k}">${esc(car.classes[k].label)}</option>`).join("");
  }

  // ---------- 住んだ場所の行 ----------
  // 1行が1つの期間。行の中の部品は data-part の名前で取り出す。
  const placeRows = () => Array.from($("places").querySelectorAll(".place"));
  const part = (row, name) => row.querySelector(`[data-part="${name}"]`);
  // 行ごとの、住所から割り出した結果: { address(割り出したときの住所の文字), busy, result, error }
  const lookups = new WeakMap();
  const birthYear = () => Math.min(D.year, Math.max(1900, Math.round(num("birthYear")) || 1985));
  const fromAgeOf = (row, i) => {
    if (i === 0) return 0; // 1行目は0歳から
    const v = parseFloat(part(row, "from").value);
    return Number.isFinite(v) ? Math.max(0, Math.round(v)) : null;
  };
  // その行の住所から割り出した結果。住所の文字が割り出したときと違う場合は使わない。
  const foundOf = (row) => {
    const st = lookups.get(row);
    return st && st.result && st.address === part(row, "address").value.trim() ? st.result : null;
  };

  // 行を読み、計算に渡す期間の一覧を作る。「何歳から」が空の行と、現在の年齢より後の行は入れない。
  // 返す値: [{ row, fromAge, pref, muni, road, found }]。「何歳から」の順(同じ値は行の順)。
  function readPlaces(age) {
    const roadOf = (pl) => ({ metersPerPerson: pl.metersPerPerson,
      prefectural: (pl.assigned["都道府県道"] || 0) / pl.population, national: (pl.assigned["国道"] || 0) / pl.population });
    return placeRows().map((row, i) => {
      const found = foundOf(row);
      return { row, order: i, fromAge: fromAgeOf(row, i), pref: part(row, "pref").value, muni: part(row, "muni").value || null,
        road: found ? roadOf(found) : null, found };
    }).filter((x) => x.fromAge != null && x.fromAge <= age).sort((x, y) => x.fromAge - y.fromAge || x.order - y.order);
  }

  let placeList = []; // 直近の readInput で計算に渡した期間の一覧(input.places と同じ並び)
  function readInput() {
    const work = $("work").value;
    const input = {
      birthYear: birthYear(),
      education: $("education").value,
      school: { elementary: $("elementary").value, junior_high: $("juniorHigh").value, high: $("high").value },
      university: $("university").value,
      work, filed: $("filed").value === "yes",
      financialIncome: yen("financialIncome"), propertyTax: yen("propertyTax"),
      children: parseChildren($("children").value),
      // 本人の医療費が同じ年齢の平均の何%か。空欄と、数でない値は100%として扱う。
      medicalRatio: medicalRatioOf($("medicalPercent").value),
      options: { commonAlloc: $("commonAlloc").value, pensionRights: $("pensionRights").value === "yes",
        childrenShare: parseFloat($("childrenShare").value) || 0, roadScope: $("roadScope").value,
        history: $("history").value === "yes" },
    };
    // たばこ、酒、ガソリン、自動車。量は空欄を0、始めた年齢は空欄を20歳、やめた年齢は空欄を「現在も続けている」として扱う
    const blank = (id) => ($(id).value.trim() === "" || !Number.isFinite(parseFloat($(id).value)) ? null : parseFloat($(id).value));
    input.excise = {
      cigarettesPerDay: qty("cigarettesPerDay"), smokingFromAge: blank("smokingFromAge"), smokingToAge: blank("smokingToAge"),
      drinks: { beer: qty("drinkBeer"), chuhai: qty("drinkChuhai"), sake: qty("drinkSake"), wine: qty("drinkWine"), shochu: qty("drinkShochu") },
      drinkingFromAge: blank("drinkingFromAge"),
      gasolineLiters: qty("gasolineLiters"), car: $("car").value, carFromAge: blank("carFromAge"),
    };
    // 働き始めた年齢(空欄なら最終学歴から決める)と、子どもが保育所に通い始めた年齢(通っていなければ渡さない)
    const start = startAgeOf($("startAge").value);
    if (start != null) input.startAge = start;
    if ($("childcareFrom").value !== "") input.childcareFromAge = Number($("childcareFrom").value);
    placeList = readPlaces(D.year - input.birthYear);
    input.places = placeList.map((x) => ({ fromAge: x.fromAge, pref: x.pref, muni: x.muni, road: x.road }));
    if (work === "employee" || work === "public") input.income = yen("income");
    if (work === "employee") { input.industry = $("industry").value; input.size = $("size").value; }
    if (work === "self") input.valueAdded = Math.max(0, yen("sales") - yen("purchases") - yen("expenses") - yen("depreciation"));
    if (work === "none") {
      if ($("stopAge").value !== "") input.stopAge = Math.round(num("stopAge"));
      input.lastIncome = yen("lastIncome");
      input.premiums = yen("premiums");
    }
    if (yen("pensionAnnual") > 0) input.pension = { annual: yen("pensionAnnual"), startAge: num("pensionStart") || 65 };
    if (yen("welfareAnnual") > 0) input.welfare = { annual: yen("welfareAnnual"), startAge: num("welfareStart") || 0 };
    return input;
  }

  // 都道府県を選ぶと、その中の市区町村の一覧を入れ替える
  function fillMunicipalities(pref, muni) {
    const rows = (root.NC_MUNI && root.NC_MUNI.pref[pref.value]) || [];
    if (muni.dataset.pref !== pref.value) { // 都道府県が変わったときだけ作り直す
      const keep = muni.value;
      muni.innerHTML = `<option value="">選ばない(都道府県の平均を使う)</option>`
        + rows.map((r) => `<option value="${r[0]}">${esc(r[1])}</option>`).join("");
      if (rows.some((r) => r[0] === keep)) muni.value = keep;
      muni.dataset.pref = pref.value;
    }
    muni.closest("label").hidden = !rows.length;
  }

  function showFields() {
    for (const row of placeRows()) fillMunicipalities(part(row, "pref"), part(row, "muni"));
    const work = $("work").value, edu = $("education").value;
    for (const el of document.querySelectorAll("[data-work]")) {
      el.hidden = !el.dataset.work.split(" ").includes(work);
    }
    $("universityField").hidden = !NC.EDUCATION[edu].univ;
    $("highField").hidden = !NC.EDUCATION[edu].high;
    $("sizeField").hidden = work !== "employee" || $("industry").value === "FIN";
  }

  // 行ごとに、その行が当たる期間と、住所の状態を書く
  function showPlaces(res) {
    const used = usedPlaces(res), last = used[used.length - 1];
    placeRows().forEach((row, i) => {
      row.setAttribute("aria-label", `住んだ場所 ${i + 1}件目`);
      const k = placeList.findIndex((x) => x.row === row);
      const p = used.find((x) => x.source === k), from = fromAgeOf(row, i);
      const title = p ? p.text
        : from == null ? "「何歳から」を入れると、この行を計算に使う"
        : from > res.age ? `${from}歳から(現在の年齢の${res.age}歳より後なので、計算に使わない)`
        : `${from}歳から(同じ年齢から始まる行がほかにあるので、計算に使わない)`;
      const set = (el, text) => { if (el.textContent !== text) el.textContent = text; };
      set(part(row, "title"), title);
      part(row, "now").hidden = !(p && p === last);
      const st = lookups.get(row) || {}, address = part(row, "address").value.trim(), same = st.address === address;
      set(part(row, "status"), st.busy ? "割り出している(地図のデータを取得中)…"
        : !address ? ""
        : same && st.result ? `${st.result.title}: 1人当たり ${st.result.metersPerPerson.toFixed(1)}m の市区町村道を割り当てた。`
        : same && st.error ? `割り出せなかった(${st.error})。この画面から地図のデータに届かない場合がある。`
        : st.result ? "住所を変えた。「割り出す」を押すまで、前の結果は計算に使わない。"
        : "「割り出す」を押すと、この住所から道路の長さを割り出す。");
    });
  }

  function update() {
    showFields();
    const input = readInput();
    const res = NC.compute(input), peer = peerOf(input, res);
    showPlaces(res);
    $("result").innerHTML = render(res, peer, input, placeList.map((x) => x.found));
    $("exampleFlag").hidden = touched;
  }

  // 行を足す。「何歳から」は、2行目は18歳、3行目からは最も大きい値の10年後(現在の年齢まで)。都道府県は直前の行と同じにする。
  function addPlace() {
    const rows = placeRows(), age = D.year - birthYear();
    const row = $("placeTemplate").content.firstElementChild.cloneNode(true);
    const latest = Math.max(...rows.map((r, i) => fromAgeOf(r, i) || 0));
    part(row, "from").value = Math.max(1, Math.min(age, rows.length === 1 ? 18 : latest + 10));
    part(row, "pref").innerHTML = prefOptions(part(rows[rows.length - 1], "pref").value);
    $("places").appendChild(row);
    touched = true;
    update();
    part(row, "from").focus();
  }

  // 行を消す。その行の住所から割り出した結果も消す。
  function removePlace(row) {
    lookups.delete(row);
    row.remove();
    touched = true;
    update();
    $("addPlace").focus();
  }

  // 住所から道路の長さを割り出す。住所は国土地理院の住所検索に送られる。
  async function lookupPlace(row) {
    const address = part(row, "address").value.trim();
    if (!address) { lookups.delete(row); update(); return; }
    const st = { address, busy: true, result: null, error: null };
    lookups.set(row, st);
    part(row, "lookup").disabled = true;
    update();
    try {
      st.result = await root.NCPlace.lookup(address, { radius: D.place.radius_m, step: D.place.step_m, meshBase: "mesh/" });
    } catch (e) {
      st.error = e && e.message ? e.message : "通信に失敗した";
    }
    st.busy = false;
    if (lookups.get(row) !== st) return; // 割り出している間に行が消された
    part(row, "lookup").disabled = false;
    update();
  }

  let touched = false;
  function start() {
    fillOptions();
    document.querySelector("form").addEventListener("submit", (e) => e.preventDefault());
    for (const ev of ["input", "change"]) {
      document.querySelector("form").addEventListener(ev, (e) => { if (e.isTrusted) touched = true; update(); });
    }
    $("addPlace").addEventListener("click", addPlace);
    $("places").addEventListener("click", (e) => {
      const button = e.target.closest("button"), row = button && button.closest(".place");
      if (!row) return;
      if (button.dataset.part === "lookup") lookupPlace(row);
      if (button.dataset.part === "remove") removePlace(row);
    });
    $("dataYears").textContent =
      `国と自治体の支出は${D.public.years.sna_fiscal_year}年度、学校の経費と都道府県別の差は${D.public.years.local_detail_fiscal_year}年度、`
      + `労働分配率は${D.labor.years[0]}〜${D.labor.years[D.labor.years.length - 1]}年度の合算、賃金は${D.wage.year}年、医療費は${D.medical.year}年度、税率と保険料率は${D.year}年の値。`
      + `公的部門の支出の機能別の構成比は${D.allocation.functions_year}年度、人口1人当たりの仕事の所得は${D.allocation.work_income_year}年度、年金額は${D.year}年度の値。`;
    const gas = D.params.excise.gasoline;
    $("gasolineHint").textContent = `ガソリンの給油量が分からない場合の目安: 家計調査(2025年、二人以上の世帯)の平均は、1世帯当たり年${gas.household_average_liters_per_year}リットル。ガソリンの税は、車を持ち始めた年齢から計上する(車を持っていない場合も同じ)。自動車重量税は、排気量の区分ごとに仮定した車両重量で計算する。`;
    update();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})(typeof window !== "undefined" ? window : globalThis);
