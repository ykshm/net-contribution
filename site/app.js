// 画面の処理。入力を読み、calc.js で計算し、結果を HTML にして表示する。
(function (root) {
  "use strict";
  const D = root.NC_DATA, NC = root.NC;
  const LEDGER_NAMES = { work: "勤め先", national: "国", local: "自治体", social: "社会保険" };
  const PUBLIC_KEYS = ["national", "local", "social"]; // 公的部門の3つ

  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  // 金額は万円で表示する。収支には符号を付ける。
  function man(yen, signed) {
    const v = Math.round(yen / 10000);
    const body = Math.abs(v).toLocaleString("ja-JP") + "万円";
    const sign = (c) => `<span class="sign">${c}</span>`; // 符号は本文の書体で表示する
    if (!signed) return (v < 0 ? sign("−") : "") + body;
    return sign(v > 0 ? "+" : v < 0 ? "−" : "±") + body;
  }
  // 図と読み上げ用の文で使う、タグのない金額の文字
  function manText(yen, signed) {
    const v = Math.round(yen / 10000);
    const body = Math.abs(v).toLocaleString("ja-JP") + "万円";
    if (!signed) return (v < 0 ? "−" : "") + body;
    return (v > 0 ? "+" : v < 0 ? "−" : "±") + body;
  }
  const tone = (yen) => (Math.round(yen / 10000) > 0 ? "pos" : Math.round(yen / 10000) < 0 ? "neg" : "zero");
  const pct = (x) => (x * 100).toFixed(1) + "%";
  // 入力した割合の表示。小数は必要な桁だけ出す(50%、12.5%)
  const ratioText = (x) => parseFloat((x * 100).toFixed(2)) + "%";

  const yenText = (n) => Math.round(n).toLocaleString("ja-JP") + "円";
  // 単位(万円)を表の上に書く表で使う、「万円」を付けない数字。列が3つ以上ある表で、幅に収めるために使う。
  const manNum = (yen, signed) => man(yen, signed).replace("万円", "");
  const signedNum = (bal) => `<span class="${tone(bal)}">${manNum(bal, true)}</span>`;
  const UNIT_NOTE = "単位は万円。";
  const DIFF_NOTE = "差は「渡した額 − 受け取った額」。+は渡した額のほうが多く、−は受け取った額のほうが多い。";
  // 年ごとの表は万円、小数1桁
  const man1 = (yen) => (yen ? (yen / 10000).toFixed(1) : "0");
  // 本文の用語から、ページの下の「用語」の説明に移るリンク
  const term = (id, text) => `<a class="term" href="#t-${id}">${text}</a>`;
  // 折りたたんだ注記。list は注記の文の配列(空の文は除く)。key は、開いた状態を覚えるための名前。
  function foldNotes(key, list, title) {
    const L = list.filter(Boolean);
    if (!L.length) return "";
    return `<details class="notes" data-k="${esc(key)}"><summary>${title || "計算の規則と注記"}(${L.length}件)</summary>${L.map((n) => `<p class="note">${n}</p>`).join("")}</details>`;
  }

  // ---------- 内訳の表と、項目ごとの計算式 ----------
  // 項目の短い説明。内訳の表で項目を開いたときに、計算式の上に出す。[項目名に当てる正規表現, 説明]
  const ITEM_NOTES = [
    [/^個人に切り分けられない支出$/, "防衛、外交、警察、消防、道路、一般行政、国債の利払いなど、特定の個人に帰属させられない支出を、各人に配った額。配り方は「選べる仮定」で変えられる。"],
    [/^私立大学への補助$/, "私立大学に通った年の、学生1人当たりの補助の額(私立大学等経常費補助 ÷ 私立の大学と短期大学の学生数)。"],
    [/^国立大学への支出$/, "国立大学に通った年の、学生1人当たりの国の支出(国立大学法人運営費交付金 ÷ 国立大学の学生数)。研究と附属病院の分を含む。"],
    [/^公立(小学校|中学校|高校)$/, "公立の学校に通った年の、児童生徒1人当たりの学校の経費。"],
    [/^私立(小学校|中学校|高校)$/, "私立の学校に通った年の、児童生徒1人当たりの補助の額。高校は、就学支援金の上限額を加える。"],
    [/^生活保護$/, "入力した受給額。受け始めた年齢からの各年に計上する。"],
    [/^医療の給付$/, "各年齢の1人当たり医療費のうち、保険から給付された分。同じ年齢の平均額で、本人が実際に使った額ではない。患者の自己負担は入っていない。"],
    [/^介護の給付/, "介護保険が支払った額を、その年齢の人口で割った、1人当たりの額。介護を受けていない人も含めた平均で、本人が実際に受けた介護の額ではない。40歳からの各年に計上する。医療費の割合の入力は使わない。利用者の自己負担は入っていない。"],
    [/^年金$/, "入力した受給額。受け始めた年齢からの各年に計上する。この額にかかる所得税と住民税は、国と自治体に渡した額に入れている。"],
    [/^年金の受給権/, "保険料を納めた年に増えた、将来受け取る年金の額。その年に増えた年金額(年額)に、受け取る年数をかける。"],
    [/^子どもの分: /, "公的部門が子どもに使った額のうち、本人の受け取りに入れた分。入れる割合は「選べる仮定」で選ぶ。項目ごとの額は「子ども」の欄にある。"],
    [/^配偶者の分: /, "扶養していた配偶者について計算した額のうち、本人の欄に入れた分。入れる割合は「選べる仮定」で選ぶ。項目ごとの額は「配偶者」の欄にある。"],
    [/^住所から割り出した/, "入力した住所から割り出した、本人1人当たりの道路の長さに、1m当たりの事業費をかけた額。"],
    [/^平均の.*\(差し引き\)$/, "個人に切り分けられない支出に入っている、平均の道路の費用。住所から割り出した費用と入れ替えるために引く。"],
    [/^給与\(額面\)$/, "税と社会保険料が引かれる前の給与。過去の年は、現在の年収に、賃金統計の年齢別の平均年収の比をかけて推計した。過去の年収を入力した場合は、入力した額から出した。"],
    [/^会社負担の社会保険料$/, "勤め先が、本人を雇うために払う社会保険料。人件費に入れている。同じ額が、社会保険に渡した額の「会社分」にも出てくる。"],
    [/^寄与\(付加価値\)$/, "本人の仕事が生んだ付加価値として計算した額。会社員は「人件費 ÷ 労働分配率」、公務員は人件費と同額とする。労働分配率は、業種と規模の平均の値を使う。勤め先の会社を選んだ年は、その会社の値を使う。"],
    [/^付加価値$/, "売上から、仕入、外部に支払った経費、減価償却費を引いた額。"],
    [/^所得税$/, "復興特別所得税を含む。年金を受けている年は、受給額から公的年金等控除(年金の受給額から引ける額)を引いた額を、所得に入れる。配偶者控除は、配偶者を扶養していた期間を入力した場合に、その年の所得から引く。扶養控除などの、ほかの所得控除は入れていない。"],
    [/^森林環境税$/, "年1,000円の国税。住民税と一緒に集められる。"],
    [/^消費税\(国の分\)$/, "手取りの所得に消費の割合をかけて消費額を推計し、税率をかけた額のうち、国に入る分。消費の割合は「選べる仮定」で、年収の階級ごとの値と、全員同じ値から選べる。使った割合は、下の計算式にある。"],
    [/^消費税\(地方の分\)$/, "手取りの所得に消費の割合をかけて消費額を推計し、税率をかけた額のうち、自治体に入る分(地方消費税)。消費の割合は「選べる仮定」で、年収の階級ごとの値と、全員同じ値から選べる。使った割合は、「国」の欄の消費税の計算式にある。"],
    [/^住民税$/, "所得に比例する分と、定額の均等割の合計。年金を受けている年は、受給額から公的年金等控除(年金の受給額から引ける額)を引いた額を、所得に入れる。配偶者控除は、配偶者を扶養していた期間を入力した場合に、その年の所得から引く。調整控除と、扶養控除などの、ほかの所得控除は入れていない。"],
    [/^個人事業税$/, "自営業の所得にかかる自治体の税。"],
    [/^固定資産税$/, "入力した額。直近1年にだけ計上する。"],
    [/^金融所得にかかる税/, "入力した金融所得(配当、利子、売却益)にかかる税。直近1年にだけ計上する。"],
    [/^公立高校の授業料$/, "高校の就学支援金に所得制限があった年度に、所得制限で就学支援金を受けられなかった年の、公立高校の授業料。「その年の制度で計算する」を選んだ場合に計上する。"],
    [/\(本人分\)$/, "給与から引かれる保険料。本人分と会社分の両方を、本人が社会保険に渡した額として数える。"],
    [/\(会社分\)$/, "勤め先が払う保険料。本人を雇うためにかかる費用なので、本人が社会保険に渡した額として数える。同じ額を、勤め先の欄の人件費にも入れている。"],
    [/^入力した保険料$/, "「支払っている社会保険料」に入力した額。働くのをやめた後の、20歳以上の年に計上する。この額を計上した年には、国民健康保険、介護保険料(65歳以上)、後期高齢者医療の保険料を、式で計算していない。"],
    [/^国民年金$/, "自営業の人が払う国民年金の保険料。"],
    [/^国民健康保険/, "勤め先の健康保険に入っていない人が払う、医療保険の保険料。自営業の年と、働いていない65〜74歳の年に計上する。働いていない60〜64歳の年は、所得がある年にだけ計上する。横浜市の料率を使った。実際の料率は市区町村ごとに違う。"],
    [/^介護保険料\(65歳以上\)$/, "65歳からの各年に払う、介護保険の保険料。全国平均の基準額に、所得で決まる段階の割合をかけた額。段階は、本人1人の世帯として決めた。実際の額は市区町村ごとに違う。"],
    [/^後期高齢者医療の保険料\(医療分\)$/, "75歳からの各年に払う、医療保険の保険料。所得によらない定額の分(均等割)と、所得に比例する分の合計。全国平均の保険料率を使った。均等割の軽減は、本人1人の世帯として判定した。実際の料率は都道府県ごとに違う。"],
    [/^後期高齢者医療の保険料\(子ども分\)$/, "75歳からの各年に、後期高齢者医療の保険料と一緒に払う、子ども・子育て支援金の分。全国平均の率を使った。"],
    [/^(たばこ税|酒税|ガソリンにかかる税|自動車)/, "入力した現在の使い方が、始めた年齢から続いていたとして計算した税。"],
    [/^軽自動車税/, "入力した現在の使い方が、始めた年齢から続いていたとして計算した税。"],
  ];
  const itemNote = (label) => { const hit = ITEM_NOTES.find(([re]) => re.test(label)); return hit ? hit[1] : ""; };
  // 計算の前提の行(名前が「…(計算の前提)」の行)を、どの項目の式と一緒に出すか。[前提の行の名前, 項目の名前]
  const PREMISES = [
    [/^消費\(計算の前提\)$/, /^消費税/],
    [/^(給与所得|課税所得)\(計算の前提\)$/, /^所得税$/],
    [/^給与所得\(計算の前提\)$/, /^住民税$/],
    [/^月給と賞与\(計算の前提\)$/, /^(厚生年金|健康保険|介護保険|子ども・子育て支援金)\((本人分|会社分)\)$/],
    [/^公的年金等の雑所得\(計算の前提\)$/, /^(所得税$|住民税$|介護保険料\(65歳以上\)$|後期高齢者医療の保険料|国民健康保険)/],
  ];
  const isPremise = (x) => /\(計算の前提\)$/.test(x.label);
  // 項目(所属先 key、側 side、名前 label)の、直近1年の計算式の行。計算式の行の名前は、内訳の項目名と同じである。前提の行を先に並べる。
  function stepsOf(res, key, side, label) {
    const own = res.steps.filter((x) => x.ledger === key && x.side === side && x.label === label);
    if (!own.length) return [];
    return res.steps.filter((x) => PREMISES.some(([p, item]) => p.test(x.label) && item.test(label))).concat(own);
  }
  // 計算の前提の行で額が0のもの(月給と賞与)は、額を出さない。項目の行は、0円でも額を出す。
  const stepLine = (x) => `<li><span>${esc(x.label)}${x.amount || !isPremise(x) ? ` = <span class="amt">${yenText(x.amount)}</span>` : ""}</span><span class="formula">${esc(x.formula)}</span></li>`;
  // 項目を開いたときに出す中身: 短い説明と、直近1年の計算式。出すものがなければ空の文字。used に、出した式の行を入れる。
  function whyBody(res, key, side, label, v, used) {
    const steps = stepsOf(res, key, side, label), note = itemNote(label);
    for (const x of steps) used.add(x);
    if (!steps.length && !note) return "";
    const formula = steps.length
      ? `<h5>直近1年(${D.year}年)の計算式</h5><ul>${steps.map(stepLine).join("")}</ul>`
      : Math.round(v.latest) === 0 ? `<p class="caption">直近1年には、この項目の計上がない。計算式は、直近1年に計上がある項目に出している。</p>` : "";
    return `<div class="why-body">${note ? `<p>${note}</p>` : ""}${formula}</div>`;
  }

  // 内訳の表。式か説明がある項目は、名前を押すと、すぐ下の行に開く。
  function itemsTable(res, key, side, title, used) {
    const rows = Object.entries(res.books[key][side]);
    if (!rows.length) return "";
    const sum = (k) => rows.reduce((t, [, v]) => t + v[k], 0);
    return `<table class="items"><thead><tr><th scope="col">${esc(title)}</th><th scope="col">累計</th><th scope="col">直近1年</th></tr></thead><tbody>`
      + rows.map(([k, v]) => {
        const body = whyBody(res, key, side, k, v, used), cells = `<td>${man(v.total)}</td><td>${man(v.latest)}</td>`;
        if (!body) return `<tr><th scope="row">${esc(k)}</th>${cells}</tr>`;
        return `<tr class="item"><th scope="row"><button type="button" class="why" aria-expanded="false" data-k="${esc(`${key}/${side}/${k}`)}">${esc(k)}</button></th>${cells}</tr>`
          + `<tr class="detail" hidden><td colspan="3">${body}</td></tr>`;
      }).join("")
      + `</tbody><tfoot><tr><th scope="row">計</th><td>${man(sum("total"))}</td><td>${man(sum("latest"))}</td></tr></tfoot></table>`;
  }

  // 年ごとの表では、保険料の項目を「本人分」「会社分」などにまとめる
  function shortLabel(label) {
    const m = label.match(/\((本人分|会社分)\)$/);
    if (m && !label.startsWith("給与")) return `保険料(${m[1]})`;
    if (label.startsWith("国民健康保険")) return "国民健康保険";
    if (label.startsWith("後期高齢者医療の保険料")) return "後期高齢者医療の保険料";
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
    return `<details data-k="yearly/${key}"><summary>年ごとの明細(万円)</summary><p class="caption">0歳の年から現在の年までの、項目ごとの額。「渡」は渡した額、「受」は受け取り。</p><div class="scroll tall"><table class="yearly"><thead>${head}</thead><tbody>${body}</tbody></table></div></details>`;
  }

  function breakdown(res, key, used) {
    const body = itemsTable(res, key, "paid", "渡した額", used) + itemsTable(res, key, "received", "受け取り", used);
    if (!body) return "";
    return `<details open data-k="items/${key}"><summary>内訳(累計と直近1年)</summary><p class="caption">項目の名前を押すと、その項目の説明と、直近1年の計算式が開く。</p><div class="scroll">${body}</div></details>`
      + yearlyTable(res, key);
  }

  // 全体の年ごとの表: 年収と、所属先ごとの収支、公的部門の収支の累計
  function overallYearly(res) {
    const hist = !!res.history; // その年の制度で計算した場合は、名目の年収の列を足す
    const given = historyUsed(res); // 過去の年収を入力した場合は、入力した年収(当時の額)の列を足す
    let cum = 0;
    const body = res.byAge.map((r) => {
      cum += r.balance.public;
      return `<tr><th scope="row">${r.age}</th><td>${r.year}</td><td>${man1(r.base)}</td>${hist ? `<td>${man1(r.nominal != null ? r.nominal : r.base)}</td>` : ""}`
        + (given ? `<td>${r.entered != null ? man1(r.entered) : ""}</td>` : "")
        + ["work", "national", "local", "social", "public"].map((k) => `<td class="${tone(r.balance[k])}">${man1(r.balance[k])}</td>`).join("")
        + `<td class="${tone(cum)}">${man1(cum)}</td></tr>`;
    }).join("");
    const incomeText = given
      ? "年収は、入力した過去の年収と現在の額から出した、各年齢の額(自営業は付加価値)。今の賃金の水準の額である。「入力した年収」は、入力した年の、当時の額。"
      : "年収は、現在の額から賃金統計の比で推計した各年齢の額(自営業は付加価値)。";
    return `<details data-k="yearly/all"><summary>年ごとの収支の一覧(万円)。図と同じ数字の表</summary>
      <p class="caption">${incomeText}${hist ? "名目の年収は、それにその年の賃金の指数の比をかけた額で、税と保険料の計算に使った。" : ""}「公的部門の累計」は、0歳の年からその年までの、公的部門の合計の収支を足した額。</p>
      <div class="scroll tall"><table class="yearly"><thead><tr><th scope="col">年齢</th><th scope="col">西暦</th><th scope="col">年収</th>${hist ? '<th scope="col">名目の年収</th>' : ""}${given ? '<th scope="col">入力した年収</th>' : ""}<th scope="col">勤め先</th><th scope="col">国</th><th scope="col">自治体</th><th scope="col">社会保険</th><th scope="col">公的部門の合計</th><th scope="col">公的部門の累計</th></tr></thead><tbody>${body}</tbody></table></div></details>`;
  }

  // ---------- 過去の年収の入力(docs/method.md の 3.3) ----------
  // 計算に使った点があれば、その結果(res.incomeHistory)を返す。なければ null。
  const historyUsed = (res) => (res.incomeHistory && res.incomeHistory.used.length ? res.incomeHistory : null);
  // 現在の年収に当たる入力の名前
  const anchorName = (res) => (res.kind === "none" ? "やめる直前の年収" : res.kind === "self" ? "現在の付加価値" : "現在の年収");
  // 計算に使った点の説明
  function incomeUsedText(p, ih) {
    const changed = ih.adjusted && Math.round(p.level / 10000) !== Math.round(p.income / 10000);
    return `${p.year}年の年収として、計算に使う。` + (changed ? `今の賃金の水準に直した額は${manText(p.level)}。` : "");
  }
  // 計算に使わなかった点の理由
  function incomeIgnoredText(reason, res) {
    const ih = res.incomeHistory;
    if (reason === "noWork") return "働いた期間がないので、計算に使わない。";
    if (reason === "beforeStart") return `働き始めた年齢(${res.startAge}歳)より前なので、計算に使わない。`;
    if (reason === "afterLast") return res.kind === "none" && ih.anchorAge < res.age
      ? `最後に働いた年(${ih.anchorAge}歳)より後なので、計算に使わない。` : `現在の年齢(${res.age}歳)より後なので、計算に使わない。`;
    if (reason === "current") return res.kind === "none"
      ? `最後に働いた年(${ih.anchorAge}歳)の年収は、「やめる直前の年収」の欄の額を使う。この行は計算に使わない。`
      : res.kind === "self" ? `現在の年齢(${res.age}歳)の付加価値は、売上などの欄から出した額を使う。この行は計算に使わない。`
        : `現在の年齢(${res.age}歳)の年収は、「現在の年収」の欄の額を使う。この行は計算に使わない。`;
    if (reason === "duplicate") return "同じ年齢の行が後にあるので、計算に使わない。";
    return "年齢か年収が数でないので、計算に使わない。";
  }
  // 過去の年収を使ったことを書く1文(勤め先の欄に出す)
  function incomeHistorySentence(res) {
    const ih = historyUsed(res);
    if (!ih) return "";
    return `過去の年収は、入力した${ih.used.length}点(${ih.used.map((p) => `${p.age}歳`).join("、")}の年)と${anchorName(res)}から出した。点と点の間の年は、直線で補った。`;
  }

  // ---------- 図(SVG)。外部のライブラリは使わない。色は index.html の CSS 変数で決める。 ----------
  const f1 = (x) => String(Math.round(x * 10) / 10);
  // 図の文字の幅の見積もり(px)。半角は7、全角は12として数える(文字の大きさ12pxの場合)。
  const textWidth = (s) => Array.from(s).reduce((t, c) => t + (c.charCodeAt(0) < 256 ? 7 : 12), 0);
  const svgText = (x, y, s, cls, anchor) => `<text x="${f1(x)}" y="${f1(y)}"${cls ? ` class="${cls}"` : ""}${anchor ? ` text-anchor="${anchor}"` : ""}>${esc(s)}</text>`;
  // 国、自治体、社会保険の合計
  function publicTotals(res) {
    const t = { paid: { total: 0, latest: 0 }, received: { total: 0, latest: 0 } };
    for (const k of PUBLIC_KEYS) for (const s of ["paid", "received"]) { t[s].total += res.totals[k][s].total; t[s].latest += res.totals[k][s].latest; }
    return t;
  }

  // 図1: 国、自治体、社会保険と、3つの合計について、渡した額と受け取った額の累計を横棒で並べる。W は図の幅(px)。
  function figureBars(res, W) {
    const pt = publicTotals(res);
    const groups = PUBLIC_KEYS.map((k) => [LEDGER_NAMES[k], res.totals[k].paid.total, res.totals[k].received.total])
      .concat([["3つの合計(公的部門)", pt.paid.total, pt.received.total]]);
    const labels = groups.flatMap((g) => [manText(g[1]), manText(g[2])]);
    const left = 84, right = Math.max(...labels.map(textWidth)) + 10, plot = Math.max(40, W - left - right), bar = 16;
    const max = Math.max(1, ...groups.flatMap((g) => [g[1], g[2]]));
    const out = [], spoken = [];
    let y = 0;
    groups.forEach(([name, paid, recv], i) => {
      if (i === groups.length - 1) { out.push(`<line class="grid" x1="0" x2="${f1(W)}" y1="${f1(y + 1)}" y2="${f1(y + 1)}"/>`); y += 12; }
      const bal = paid - recv;
      out.push(svgText(0, y + 14, name, "gname"), svgText(W, y + 14, `収支 ${manText(bal, true)}`, `val t-${tone(bal)}`, "end"));
      [["渡した額", paid, "paid"], ["受け取った額", recv, "recv"]].forEach(([label, v, cls], j) => {
        const by = y + 24 + j * (bar + 6), w = Math.max(0, v) / max * plot, r = Math.min(4, w, bar / 2);
        out.push(svgText(0, by + 12, label, "ax"));
        if (w > 0) out.push(`<path class="${cls}" d="M${left} ${f1(by)}h${f1(w - r)}a${f1(r)} ${f1(r)} 0 0 1 ${f1(r)} ${f1(r)}v${f1(bar - 2 * r)}a${f1(r)} ${f1(r)} 0 0 1 -${f1(r)} ${f1(r)}h-${f1(w - r)}z"><title>${esc(`${name} ${label} ${manText(v)}`)}</title></path>`);
        out.push(svgText(left + w + 6, by + 12, manText(v), "val"));
      });
      spoken.push(`${name}: 渡した額${manText(paid)}、受け取った額${manText(recv)}、収支${manText(bal, true)}。`);
      y += 78;
    });
    const H = y - 10;
    return `<svg viewBox="0 0 ${f1(W)} ${H}" width="${f1(W)}" height="${H}" role="img" aria-label="${esc("渡した額と受け取った額の累計の横棒の図。" + spoken.join(""))}">${out.join("")}</svg>`;
  }

  // 目盛り: min から max までを入れる、切りのよい間隔の目盛り(0を含む)
  function axisOf(min, max, count) {
    min = Math.min(0, min); max = Math.max(0, max);
    if (!(max - min > 0)) max = min + 1;
    const raw = (max - min) / count, p = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 5, 10].map((m) => m * p).find((s) => s >= raw) || 10 * p;
    const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step, ticks = [];
    for (let i = Math.round(lo / step); i <= Math.round(hi / step); i++) ticks.push(i * step);
    return { lo, hi, ticks };
  }
  const tickText = (v) => (v === 0 ? "0" : (v > 0 ? "+" : "−") + Math.abs(v).toLocaleString("ja-JP"));
  // 年齢ごとの、公的部門の収支(万円)と、0歳の年からの累計(万円)。
  // これからの年の見込み(res.lifetime)がある場合は、現在の年齢の後に、これからの各年を続ける(生存の割合をかけない額)。
  // n0 は現在までの年の数。ages と years は各年の年齢と西暦。survival は、これからの年の生存の割合(現在の年齢の人が、その年齢に生きている割合)。
  // start は、これからの年の累計の出発点(現在までの累計。年金の受給権を受け取りに入れている場合は、受給権を除いた額)。
  function ageSeries(res) {
    let c = 0;
    const yearly = res.byAge.map((r) => r.balance.public / 10000);
    const cum = yearly.map((v) => (c += v));
    const s = { yearly, cum, n0: yearly.length, ages: res.byAge.map((r) => r.age), years: res.byAge.map((r) => r.year), survival: [], start: c };
    const L = res.lifetime;
    if (L && L.byAge.length) {
      s.start = L.present.balance / 10000;
      for (const r of L.byAge) {
        s.yearly.push(r.balance / 10000); s.cum.push(r.cumulative / 10000);
        s.ages.push(r.age); s.years.push(r.year); s.survival[s.yearly.length - 1] = r.survival;
      }
    }
    return s;
  }

  // 図2: 上の段に各年の公的部門の収支(棒)、下の段に0歳の年からの累計(線)。2つの段は、横の軸(年齢)をそろえる。
  // 額の大きさが違うので、縦の軸は段ごとに別にする。W は図の幅(px)。
  // これからの年は、薄い棒と点線で描き、現在の年齢の位置に縦の線と「現在」の文字を置く。
  function figureAges(res, W) {
    const S = ageSeries(res), { yearly, cum } = S, n = yearly.length, last = S.n0 - 1, future = n > S.n0;
    const A = axisOf(Math.min(...yearly), Math.max(...yearly), 4), B = axisOf(Math.min(...cum, S.start), Math.max(...cum, S.start), 4);
    const left = Math.max(30, ...A.ticks.concat(B.ticks).map((v) => textWidth(tickText(v)))) + 8, right = 8;
    const plot = Math.max(40, W - left - right), step = plot / n;
    const hA = 150, hB = 150, yA = 24, yB = yA + hA + 40, H = yB + hB + 26;
    // 目盛りの範囲の上下に、数字を書くための余白(18px)を取る
    const sy = (ax, y0, h) => (v) => y0 + 18 + (ax.hi - v) / (ax.hi - ax.lo) * (h - 36);
    const ya = sy(A, yA, hA), yb = sy(B, yB, hB), xc = (i) => left + (i + 0.5) * step;
    const out = [];
    const frame = (ax, y, title, y0) => {
      out.push(svgText(0, y0 - 8, title, "ax"));
      for (const v of ax.ticks) {
        out.push(`<line class="${v === 0 ? "zero" : "grid"}" x1="${left}" x2="${f1(W - right)}" y1="${f1(y(v))}" y2="${f1(y(v))}"/>`, svgText(left - 6, y(v) + 4, tickText(v), "ax", "end"));
      }
    };
    frame(A, ya, "各年の収支(万円)", yA);
    frame(B, yb, "0歳の年からの累計(万円)", yB);
    // 現在の年齢の位置の縦の線と、「現在」の文字(これからの年がある場合)
    if (future) {
      const x = xc(last) + step / 2;
      // 文字は、2つの段の間に置く。線の左に「現在」、右に「これから(見込み)」。右に入らない幅では、右の文字を出さない
      const yt = yA + hA + 15, more = "これから(見込み)";
      out.push(`<line class="nowline" x1="${f1(x)}" x2="${f1(x)}" y1="${yA}" y2="${yB + hB}"/>`, svgText(x - 4, yt, "現在", "ax", "end"));
      if (x + 4 + textWidth(more) <= W) out.push(svgText(x + 4, yt, more, "ax"));
    }
    // 棒: 上向きは渡した額のほうが多い年、下向きは受け取った額のほうが多い年。これからの年は薄い色
    const bw = step >= 5 ? step - 2 : step >= 3 ? step - 1 : step * 0.8;
    yearly.forEach((v, i) => {
      const h = Math.abs(ya(v) - ya(0));
      if (h < 0.3) return;
      out.push(`<rect class="${v > 0 ? "paid" : "recv"}${i > last ? " fut" : ""}" x="${f1(xc(i) - bw / 2)}" y="${f1(v > 0 ? ya(v) : ya(0))}" width="${f1(bw)}" height="${f1(h)}"/>`);
    });
    // 文字を置く向き: 左端に近ければ左寄せ、右端に近ければ右寄せ
    const anchorAt = (x, s) => { const w = textWidth(s) / 2 + 2; return x - w < left ? ["start", left + 2] : x + w > W - 2 ? ["end", W - 2] : ["middle", x]; };
    // 置いた文字の範囲。後から置く文字が、前に置いた文字と重なる場合は、後の文字を出さない
    const placed = [];
    const put = (x, y, s, anchor) => {
      const w = textWidth(s), x0 = anchor === "start" ? x : anchor === "end" ? x - w : x - w / 2;
      const box = [x0 - 3, y - 13, x0 + w + 3, y + 4];
      if (future && placed.some((b) => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1])) return false;
      placed.push(box);
      out.push(svgText(x, y, s, "val", anchor));
      return true;
    };
    const mark = (i, v, y, above, name) => {
      const s = `${name || `${S.ages[i]}歳`} ${manText(v * 10000, true)}`, [anchor, x] = anchorAt(xc(i), s);
      return put(x, above ? y - 5 : y + 15, s, anchor);
    };
    // 棒の数字は、文字の幅に入る棒のうち、最も高い棒の上(最も低い棒の下)に置く
    const markBar = (i, above) => {
      const s = `${S.ages[i]}歳 ${manText(yearly[i] * 10000, true)}`, [anchor, x] = anchorAt(xc(i), s), w = textWidth(s);
      const x0 = anchor === "start" ? x : anchor === "end" ? x - w : x - w / 2;
      const covered = yearly.filter((v, k) => xc(k) + bw / 2 >= x0 && xc(k) - bw / 2 <= x0 + w);
      mark(i, yearly[i], ya(above ? Math.max(...covered) : Math.min(...covered)), above);
    };
    const hiIdx = yearly.indexOf(Math.max(...yearly)), loIdx = yearly.indexOf(Math.min(...yearly));
    if (Math.round(yearly[hiIdx]) > 0) markBar(hiIdx, true);
    if (Math.round(yearly[loIdx]) < 0) markBar(loIdx, false);
    // 累計の線。現在までは実線、これからの年は点線。現在の年、最後の年、最も高い年、最も低い年に数字を書く
    const path = (from, to, head) => (head || "") + cum.slice(from, to + 1).map((v, k) => `${k || head ? "L" : "M"}${f1(xc(from + k))} ${f1(yb(v))}`).join("");
    if (last > 0) out.push(`<path class="cum" d="${path(0, last)}"/>`);
    if (future) out.push(`<path class="cum fut" d="${path(S.n0, n - 1, `M${f1(xc(last))} ${f1(yb(S.start))}`)}"/>`);
    const dot = (i, v, r) => out.push(`<circle class="dot" cx="${f1(xc(i))}" cy="${f1(yb(v))}" r="${r}"/>`);
    dot(last, cum[last], 5);
    const rising = cum[last] >= cum[Math.max(0, last - 5)];
    if (future) {
      // 現在の数字は、縦の線の左に置く。左に入らない幅では、右に置く
      const nowText = `現在 ${manText(cum[last] * 10000, true)}`, xn = xc(last) - 8;
      const leftSide = xn - textWidth(nowText) >= left;
      // 高さは、文字の幅の中にある線(左に置く場合は現在までの線、右に置く場合は点線)の、上か下にする。現在の点に近いほうを選ぶ
      const x0 = leftSide ? xn - textWidth(nowText) : xc(last) + step / 2 + 6, x1 = x0 + textWidth(nowText);
      const ys = cum.map((v, k) => (xc(k) >= x0 - step && xc(k) <= x1 + step ? yb(v) : null)).filter((v) => v != null).concat([yb(cum[last])]);
      const above = Math.min(...ys) - 9, below = Math.max(...ys) + 19, yDot = yb(cum[last]);
      const fits = (y) => y - 12 >= yB && y + 4 <= yB + hB;
      const useAbove = fits(above) && (!fits(below) || yDot - above <= below - yDot);
      put(leftSide ? xn : xc(last) + step / 2 + 6, useAbove || !fits(below) ? above : below, nowText, leftSide ? "end" : "start");
      dot(n - 1, cum[n - 1], 4);
      mark(n - 1, cum[n - 1], yb(cum[n - 1]) + (cum[n - 1] >= cum[n - 2] ? -4 : 4), cum[n - 1] >= cum[n - 2]);
      // これからの年のうち、累計が最も高い年(現在の年と最後の年を除く)
      const peak = cum.indexOf(Math.max(...cum.slice(S.n0)), S.n0);
      if (peak > last && peak < n - 1 && cum[peak] > cum[last]) { if (mark(peak, cum[peak], yb(cum[peak]) - 4, true)) dot(peak, cum[peak], 4); }
    } else {
      out.push(svgText(W - 2, yb(cum[last]) + (rising ? -10 : 20), `現在 ${manText(cum[last] * 10000, true)}`, "val", "end"));
    }
    const minIdx = cum.indexOf(Math.min(...cum.slice(0, S.n0)));
    const apart = Math.abs(xc(minIdx) - xc(last)) > 120 || Math.abs(yb(cum[minIdx]) - yb(cum[last])) > 34;
    if (minIdx !== last && apart) {
      if (!future) { dot(minIdx, cum[minIdx], 4); mark(minIdx, cum[minIdx], yb(cum[minIdx]) + 3, false); }
      else if (mark(minIdx, cum[minIdx], yb(cum[minIdx]) + 3, false)) dot(minIdx, cum[minIdx], 4);
    }
    // 横の軸(年齢)。目盛りは10歳ごと。幅が狭いときは20歳ごと
    const every = 10 * step >= 28 ? 10 : 20;
    out.push(svgText(left - 6, yB + hB + 18, "年齢", "ax", "end"));
    for (let a = 0; a < n; a += every) {
      out.push(`<line class="grid" x1="${f1(xc(a))}" x2="${f1(xc(a))}" y1="${yB + hB}" y2="${yB + hB + 4}"/>`, svgText(xc(a), yB + hB + 18, String(S.ages[a]), "ax", "middle"));
    }
    // 指やマウスを置いた年齢を示す縦の線(初めは出さない)と、指やマウスを受ける面
    out.push(`<line class="cross" x1="0" x2="0" y1="${yA}" y2="${yB + hB}" visibility="hidden"/>`,
      `<rect x="${left}" y="${yA}" width="${f1(plot)}" height="${yB + hB - yA}" fill="transparent"/>`);
    return `<svg viewBox="0 0 ${f1(W)} ${H}" width="${f1(W)}" height="${H}" role="img" data-chart="ages" data-left="${left}" data-step="${step}" data-n="${n}" aria-label="${esc("年齢ごとの公的部門の収支と、その累計の図。" + agesSentence(res))}">${out.join("")}</svg>`;
  }
  // 図2の内容を文にしたもの(図の下に出し、読み上げにも使う)
  function agesSentence(res) {
    const S = ageSeries(res), yearly = S.yearly.slice(0, S.n0), cum = S.cum.slice(0, S.n0), last = cum.length - 1;
    const neg = yearly.filter((v) => Math.round(v) < 0).length, pos = yearly.filter((v) => Math.round(v) > 0).length;
    const minIdx = cum.indexOf(Math.min(...cum));
    let text = `0歳の年から現在の${res.age}歳の年までの${yearly.length}年のうち、受け取った額のほうが多い年は${neg}年、渡した額のほうが多い年は${pos}年。`
      + (minIdx === last ? `累計は、現在の${manText(cum[last] * 10000, true)}が最も低い。`
        : `累計が最も低いのは${res.byAge[minIdx].age}歳の年(${manText(cum[minIdx] * 10000, true)})で、現在は${manText(cum[last] * 10000, true)}。`);
    if (S.yearly.length > S.n0) {
      // これからの年: 累計が最も高い年と、最後の年
      const n = S.yearly.length, peak = S.cum.indexOf(Math.max(...S.cum.slice(S.n0)), S.n0);
      text += `これからの年を、現在の制度が続くとして足すと、累計は`
        + (peak < n - 1 && S.cum[peak] > S.start ? `${S.ages[peak]}歳の年に${manText(S.cum[peak] * 10000, true)}で最も高くなり、` : "")
        + `${S.ages[n - 1]}歳の年に${manText(S.cum[n - 1] * 10000, true)}になる(その年齢まで生きた場合の額)。`;
    }
    return text;
  }
  // 図2の下に出す、項目と数字の行(agesSentence と同じ内容)
  function agesFacts(res) {
    const S = ageSeries(res), yearly = S.yearly.slice(0, S.n0), cum = S.cum.slice(0, S.n0), last = cum.length - 1;
    const neg = yearly.filter((v) => Math.round(v) < 0).length, pos = yearly.filter((v) => Math.round(v) > 0).length;
    const minIdx = cum.indexOf(Math.min(...cum));
    const sn = (v) => `<span class="${tone(v * 10000)}">${man(v * 10000, true)}</span>`;
    const fact = (name, value) => `<div><dt>${name}</dt><dd>${value}</dd></div>`;
    const rows = [
      fact(`受け取った額のほうが多い年(0歳の年から現在までの${yearly.length}年のうち)`, `${neg}年`),
      fact("渡した額のほうが多い年(同)", `${pos}年`),
      minIdx === last ? "" : fact(`累計が最も低い年(${res.byAge[minIdx].age}歳の年)の累計`, sn(cum[minIdx])),
      fact(`現在(${res.age}歳の年)の累計${minIdx === last ? "。現在までで最も低い" : ""}`, sn(cum[last])),
    ];
    if (S.yearly.length > S.n0) {
      const n = S.yearly.length, peak = S.cum.indexOf(Math.max(...S.cum.slice(S.n0)), S.n0);
      if (peak < n - 1 && S.cum[peak] > S.start) rows.push(fact(`これからの年で累計が最も高い年(${S.ages[peak]}歳の年)の累計。見込み`, sn(S.cum[peak])));
      rows.push(fact(`${S.ages[n - 1]}歳の年の累計。見込み。その年齢まで生きた場合の額`, sn(S.cum[n - 1])));
    }
    return `<dl>${rows.join("")}</dl>`;
  }
  // 図2の下に出す、1つの年齢の数字
  function ageReadout(res, i) {
    const S = ageSeries(res);
    const head = `${S.ages[i]}歳の年(${S.years[i]}年${i >= S.n0 ? "。見込み" : ""}): その年の収支 ${manText(S.yearly[i] * 10000, true)}、0歳の年からの累計 ${manText(S.cum[i] * 10000, true)}`;
    return i >= S.n0 ? `${head}。生存の割合(現在${res.age}歳の人が、この年齢に生きている割合) ${pct(S.survival[i])}` : head;
  }
  // ---------- 図3: 公的部門の支出の財源の割合(年度ごと) ----------
  // 年度ごとの、財源の区分の割合。{ first, last, keys, labels, rows(年度ごとの割合の配列) }
  function fundingByYear() {
    const F = D.allocation.funding, BY = F.by_year;
    const rows = BY.oku_yen.map((row) => { const t = row.reduce((x, v) => x + v, 0); return row.map((v) => v / t); });
    return { first: BY.first, last: BY.last, keys: BY.keys, labels: BY.keys.map((k) => F.items.find((f) => f.key === k).label), rows };
  }
  // 借入の割合の、すべての年度の額を足した場合の値と、最も大きい年度
  function borrowingSummary() {
    const BY = D.allocation.funding.by_year, k = BY.keys.indexOf("borrowing"), Y = fundingByYear();
    const all = BY.oku_yen.reduce((t, row) => t + row.reduce((x, v) => x + v, 0), 0);
    const maxIdx = Y.rows.reduce((best, row, i) => (row[k] > Y.rows[best][k] ? i : best), 0);
    return { all: BY.oku_yen.reduce((t, row) => t + row[k], 0) / all, max: Y.rows[maxIdx][k], maxYear: Y.first + maxIdx, maxIdx,
      latest: Y.rows[Y.rows.length - 1][k], index: k };
  }
  // 文の中で使う区分の名前(読点を含む名前は「と」でつなぐ)
  const plainLabel = (label) => label.replace("、", "と");
  // 図3の下に出す、1つの年度の割合
  function fundingReadout(i) {
    const Y = fundingByYear();
    return `${Y.first + i}年度: ` + Y.labels.map((l, k) => `${plainLabel(l)} ${pct(Y.rows[i][k])}`).join("、");
  }
  // 1年度が1本の積み上げの棒。下から、個人が払う税と保険料、会社が払う税、資産にかかる税とその他の税、税と保険料以外の収入、借入。W は図の幅(px)。
  function figureFunding(W) {
    const Y = fundingByYear(), B = borrowingSummary(), n = Y.rows.length, last = n - 1;
    const left = 36, right = 4, top = 26, h = 200, gap = 2;
    const plot = Math.max(40, W - left - right), step = plot / n, bw = Math.max(2, Math.min(24, step - gap));
    const y = (v) => top + (1 - v) * h, xc = (i) => left + (i + 0.5) * step;
    const out = [];
    for (const v of [0, 0.25, 0.5, 0.75, 1]) {
      out.push(`<line class="${v === 0 ? "zero" : "grid"}" x1="${left}" x2="${f1(W - right)}" y1="${f1(y(v))}" y2="${f1(y(v))}"/>`, svgText(left - 6, y(v) + 4, `${v * 100}%`, "ax", "end"));
    }
    // 棒。区分の間には、面の色のすき間(2px)を空ける。すき間より低い区分は、1pxの高さで描く
    Y.rows.forEach((row, i) => {
      let c = 0;
      row.forEach((v, k) => {
        const y0 = y(c), y1 = y(c + Math.max(0, v));
        c += Math.max(0, v);
        const lower = k > 0 ? gap / 2 : 0, upper = k < row.length - 1 ? gap / 2 : 0;
        const height = Math.max(1, y0 - y1 - lower - upper);
        out.push(`<rect class="f-${Y.keys[k]}" x="${f1(xc(i) - bw / 2)}" y="${f1(y0 - lower - height)}" width="${f1(bw)}" height="${f1(height)}"><title>${esc(`${Y.first + i}年度 ${plainLabel(Y.labels[k])} ${pct(v)}`)}</title></rect>`);
      });
    });
    // 棒の上の数字: 借入の割合が最も大きい年度と、最後の年度
    const label = (i, anchorEnd) => {
      const t = `${Y.first + i}年度 借入${pct(Y.rows[i][B.index])}`, w = textWidth(t);
      const x = anchorEnd ? W - 2 : Math.min(Math.max(xc(i), left + w / 2), W - 2 - w / 2);
      out.push(`<line class="grid" x1="${f1(xc(i))}" x2="${f1(xc(i))}" y1="${top - 5}" y2="${top - 1}"/>`, svgText(x, top - 9, t, "val", anchorEnd ? "end" : "middle"));
      return anchorEnd ? [x - w, x] : [x - w / 2, x + w / 2];
    };
    const lastSpan = label(last, true);
    if (B.maxIdx !== last) {
      const t = `${B.maxYear}年度 借入${pct(B.max)}`, w = textWidth(t), x = Math.min(Math.max(xc(B.maxIdx), left + w / 2), W - 2 - w / 2);
      if (x + w / 2 + 8 < lastSpan[0]) label(B.maxIdx, false); // 最後の年度の数字と重なる幅では、出さない
    }
    // 横の軸(年度)。5年ごと。幅が狭いときは10年ごと
    const every = 5 * step >= 34 ? 5 : 10;
    out.push(svgText(left - 6, top + h + 18, "年度", "ax", "end"));
    for (let i = 0; i < n; i++) {
      if ((Y.first + i) % every) continue;
      out.push(`<line class="grid" x1="${f1(xc(i))}" x2="${f1(xc(i))}" y1="${top + h}" y2="${top + h + 4}"/>`, svgText(Math.min(xc(i), W - 1 - textWidth(String(Y.first + i)) / 2), top + h + 18, String(Y.first + i), "ax", "middle"));
    }
    // 指やマウスを置いた年度を示す印(棒の下の短い線。初めは出さない)と、指やマウスを受ける面
    out.push(`<rect class="mark" x="0" y="${top + h + 1}" width="${f1(bw)}" height="3" visibility="hidden"/>`,
      `<rect x="${left}" y="${top}" width="${f1(plot)}" height="${h}" fill="transparent"/>`);
    const H = top + h + 26;
    const spoken = `公的部門の支出の財源の割合を、${Y.first}年度から${Y.last}年度まで、年度ごとの積み上げの棒で示した図。借入の割合は、${Y.first}年度${pct(Y.rows[0][B.index])}、最も大きい${B.maxYear}年度${pct(B.max)}、${Y.last}年度${pct(B.latest)}。`;
    return `<svg viewBox="0 0 ${f1(W)} ${H}" width="${f1(W)}" height="${H}" role="img" data-chart="funding" data-left="${left}" data-step="${step}" data-n="${n}" data-bw="${f1(bw)}" aria-label="${esc(spoken)}">${out.join("")}</svg>`;
  }

  function figureCards(res, width) {
    const L = res.lifetime, future = !!(L && L.byAge.length);
    return `<div class="cards" id="sec-figures">
      <article class="card">
        <h3>図1 渡した額と受け取った額(累計)</h3>
        <p class="caption">国、自治体、社会保険のそれぞれについて、生まれてから現在までに渡した額と受け取った額を並べる。棒の長さは金額に比例する。</p>
        <div class="fig" data-fig="bars">${figureBars(res, width)}</div>
        <p class="caption">同じ数字と内訳は、下の「<a href="#sec-ledgers">所属先ごとの収支</a>」にある。</p>
      </article>
      <article class="card">
        <h3>図2 年齢ごとの公的部門の収支と、その累計</h3>
        <p class="caption">上の段は、各年に公的部門(国、自治体、社会保険)へ渡した額から、受け取った額を引いた額。下の段は、それを0歳の年から足していった額。${future ? `「現在」の線より右は、これからの年の見込みである(${L.fromAge}歳の年から${L.lastAge}歳の年まで。現在の制度が続くとした額)。` : ""}</p>
        <ul class="legend"><li><i class="paid"></i>上向きの棒: 渡した額のほうが多い年</li><li><i class="recv"></i>下向きの棒: 受け取った額のほうが多い年</li><li><i class="line"></i>線: 0歳の年からの累計</li>${future ? `<li><i class="paid fut"></i><i class="recv fut"></i>薄い棒: これからの年(見込み)</li><li><i class="line dash"></i>点線: これからの年の累計。その年齢まで生きた場合の額で、生存の割合をかけていない</li>` : ""}</ul>
        <div class="fig" data-fig="ages">${figureAges(res, width)}</div>
        <p class="readout" data-part="readout">${ageReadout(res, res.byAge.length - 1)}</p>
        <p class="caption">図の上に指やマウスを置くと、その年齢の数字を上の行に出す。</p>
        ${agesFacts(res)}
        ${future && L.rightsExcluded ? `<p class="caption">点線は、現在までの累計から年金の受給権(${man(L.rightsExcluded)})を除いた額から始めている。これからの年に受け取る年金として計算しているためである。</p>` : ""}
        ${future ? `<p class="caption">これからの年の各年の数字は、<a href="#sec-lifetime">これからの年の見込み</a>の「年齢ごとの明細」にある。</p>` : ""}
        ${overallYearly(res)}
      </article>
    </div>`;
  }

  // 比較の相手(docs/method.md の12章)。本人が64歳までの場合は、同い年の平均的な会社員。
  // 65歳以上の場合は、65歳まで平均的な会社員として働き、65歳から平均的な厚生年金を受けている人。入力は NC.peerInput が作る。
  const AP = D.params.average_pension;
  const peerOf = (input, res) => NC.compute(NC.peerInput(input));
  const peerRetired = (age) => age >= AP.start_age;
  // 相手の年金の年額(万円、小数1桁)
  const peerPension = () => `年${(AP.employees_pension_monthly_yen * AP.months_per_year / 10000).toFixed(1)}万円`;
  // 65歳以上の場合の、相手の説明
  const peerRetiredText = () => `${AP.start_age}歳まで平均的な会社員として働き、${AP.start_age}歳から平均的な厚生年金(${peerPension()})を受けている人`;
  // 表と注記で使う、相手の呼び名
  const peerName = (age) => (peerRetired(age) ? "比較の相手" : "同い年の平均的な会社員");
  const peerRow = (peer, key) => (peer ? `<div><dt>${peerName(peer.age)}(累計)</dt><dd>${man(peer.totals[key].balance.total, true)}</dd></div>` : "");

  function balanceCard(res, peer, key, note, used) {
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
      ${breakdown(res, key, used)}
    </article>`;
  }

  // ---------- 勤め先の会社(docs/method.md の 4.5) ----------
  const BASIS_NAMES = { consolidated: "連結の方法", parent: "提出会社の方法" };
  const COMPANY_CREDIT = "EDINET閲覧(提出)サイトをもとに作成";
  // 決算期の表示("2026-03" を「2026年3月期」にする)
  const periodName = (ym) => { const m = /^(\d{4})-(\d{2})/.exec(ym || ""); return m ? `${m[1]}年${Number(m[2])}月期` : "不明"; };
  // 万円、小数1桁(1人当たりの額)
  const manOneSigned = (yen) => (yen < 0 ? "−" : "") + (Math.abs(yen) / 10000).toLocaleString("ja-JP", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "万円";
  // 選んだ方法の労働分配率を計算できない理由
  function companyReason(c) {
    const b = c[c.basis];
    if (c.basis === "consolidated" && !c.prepared) return "連結財務諸表を作っていない";
    if (c.personnelPerEmployee == null) return "平均年間給与か平均年齢の値を使えない";
    if (b.employees == null) return "従業員数の値がない";
    if (b.profit == null) return "利益の項目がない";
    return "付加価値が0以下";
  }
  // 会社の名前や証券コードの文字を、探すときの形にそろえる(全角の英数字を半角に、大文字を小文字にして、空白を除く)
  const searchKey = (text) => String(text == null ? "" : text).normalize("NFKC").toLowerCase().replace(/\s+/g, "");
  // 会社を探す。rows は site/company.json の rows(先頭が証券コード、次が会社名)。証券コードの先頭が合う会社、会社名に文字が含まれる会社の順に、limit 件まで返す。
  // 返す値: { items(行の配列), total(当てはまる会社の数) }
  function companySearch(rows, query, limit) {
    const q = searchKey(query);
    if (!q) return { items: [], total: 0 };
    const byCode = [], byName = [];
    for (const r of rows) {
      if (searchKey(r[0]).startsWith(q)) byCode.push(r);
      else if (searchKey(r[1]).includes(q)) byName.push(r);
    }
    const all = byCode.concat(byName);
    return { items: all.slice(0, limit), total: all.length };
  }
  // 勤め先のカードに出す、会社の値の一覧。会社を指定していなければ、空の文字
  function companyBlock(res) {
    const c = res.company;
    if (!c) return "";
    const row = (name, value, cls) => `<div${cls ? ` class="${cls}"` : ""}><dt>${name}</dt><dd>${value}</dd></div>`;
    const shareOf = (key) => {
      const b = c[key];
      if (key === "consolidated" && !c.prepared) return "連結財務諸表なし";
      return b.laborShare != null ? pct(b.laborShare) : "計算できない";
    };
    const mark = (key) => (c.used && c.basis === key ? "。計算に使った値" : "");
    const people = (n) => (n != null ? n.toLocaleString("ja-JP") + "人" : "値がない");
    const pe = c.perEmployee, b = c[c.basis];
    const rows = [
      row("決算期", periodName(c.periodEnd)),
      row("会計基準", esc(c.standard || "不明")),
      row("平均年間給与(提出会社)", c.salary != null ? manOneSigned(c.salary) : "値を使えない"),
      row(`1人当たりの${term("jinkenhi", "人件費")}(平均年間給与 + 会社負担の社会保険料)`, c.personnelPerEmployee != null ? manOneSigned(c.personnelPerEmployee) : "計算できない"),
      row(`1人当たりの利益(${esc(c.profitItem || "利益")}。${BASIS_NAMES[c.basis]})`, pe ? manOneSigned(pe.profit) : "計算できない"),
      row(`1人当たりの${term("fukakachi", "付加価値")}(人件費 + 利益)`, pe ? manOneSigned(pe.valueAdded) : "計算できない"),
      row(`${term("bunpairitsu", "労働分配率")}(連結の方法${mark("consolidated")})`, shareOf("consolidated"), c.used && c.basis === "consolidated" ? "current" : ""),
      row(`労働分配率(提出会社の方法${mark("parent")})`, shareOf("parent"), c.used && c.basis === "parent" ? "current" : ""),
      row("業種と規模の平均の労働分配率", pct(c.industryShare)),
      row("使った利益の項目", esc(b.profitItem || "なし")),
      row("従業員数(連結)", people(c.consolidated.employees)),
      row("従業員数(提出会社)", people(c.parent.employees)),
      row("会社の値を使った年", c.used ? `${c.fromAge}歳の年から` : "なし"),
    ];
    const notes = [];
    if (!c.used) notes.push(`${BASIS_NAMES[c.basis]}の労働分配率を計算できない(${companyReason(c)})。勤め先の寄与は、業種と規模の平均の労働分配率 ${pct(c.industryShare)} で計算した。`);
    if (c.holding) notes.push(`提出会社の従業員数(${c.parent.employees.toLocaleString("ja-JP")}人)が、連結の従業員数(${c.consolidated.employees.toLocaleString("ja-JP")}人)の1割未満である。平均年間給与は提出会社だけの値で、連結の方法では、グループ全体の平均給与の代わりに使う。`);
    return `<h4>会社の値: ${esc(c.name)}(証券コード ${esc(c.code)})</h4>
      <dl class="company">${rows.join("")}</dl>
      ${notes.map((n) => `<p class="note">${n}</p>`).join("")}
      <p class="caption">直近の決算期の有価証券報告書の値。その会社で働いた全期間と、これからの年に、同じ値を当てている。出典: ${COMPANY_CREDIT}。式は<a href="method.html#sec-4-5">計算方法の4.5</a>にある。</p>`;
  }

  function workCard(res, peer, used) {
    const t = res.totals.work;
    const apart = `<p class="note">勤め先の数字は、公的部門の合計に足せない。勤め先から受け取った給与の一部が税と保険料になるので、同じ金が両方に出てくる。</p>`;
    let body;
    if (!res.everWorked) {
      body = `<p class="big zero">空欄</p><p class="caption">働いた期間がないので、この欄には何も計上しない。</p>`;
    } else if (res.kind === "self") {
      body = `<p class="big">${man(t.paid.total)}</p>
        <p class="caption">生んだ${term("fukakachi", "付加価値")}(累計)。売上 − 仕入 − 外部に支払った経費 − 減価償却費</p>
        <dl><div><dt>直近1年の付加価値</dt><dd>${man(t.paid.latest)}</dd></div></dl>
        <p class="note">事業と本人が同じなので、収支は出さない。</p>`;
    } else {
      const notes = [];
      if (res.kind === "public") {
        notes.push("公務員の寄与は、統計の約束により人件費と同額とする。収支が0になるのは測り方によるもので、働きの大きさを表していない。");
      } else {
        if (res.kind === "none") notes.push("過去に勤めていた期間は、全産業・全規模の会社員として計算した。");
        const c = res.company && res.company.used ? res.company : null;
        if (c) {
          notes.push(`${c.fromAge}歳の年からは、会社の${term("bunpairitsu", "労働分配率")} ${pct(c.laborShare)} を使った。${c.fromAge > res.startAge ? `それより前の年は、業種と規模の平均 ${pct(res.share)} を使った。` : ""}寄与 = 人件費 ÷ 労働分配率。会社全体の値で、本人の働きぶりは反映していない。`);
          if (c.laborShare >= 1) notes.push("会社の労働分配率が100%以上なので、その年の寄与は人件費以下になる。");
        } else {
          notes.push(`${term("bunpairitsu", "労働分配率")} ${pct(res.share)} を使った。寄与 = 人件費 ÷ 労働分配率。業種と規模の平均による値で、本人の働きぶりは反映していない。`);
          if (res.share >= 1) notes.push("この業種と規模の会社は、平均すると人件費より少ない付加価値しか生んでいない。そのため収支が赤字になる。");
        }
      }
      body = `<p class="big">${man(t.paid.total)}</p>
        <p class="caption">${term("kiyo", "寄与")}(本人の仕事が生んだ${term("fukakachi", "付加価値")}、累計)</p>
        <dl>
          <div><dt>${term("jinkenhi", "人件費")}(累計)</dt><dd>${man(t.received.total)}</dd></div>
          <div><dt>付加価値のうち会社に残った分(累計)</dt><dd class="${tone(t.balance.total)}">${man(t.balance.total, true)}</dd></div>
          <div><dt>同(直近1年)</dt><dd class="${tone(t.balance.latest)}">${man(t.balance.latest, true)}</dd></div>
          ${peerRow(peer, "work")}
        </dl>
        ${notes.map((n) => `<p class="note">${n}</p>`).join("")}
        ${companyBlock(res)}`;
    }
    const history = res.everWorked && incomeHistorySentence(res) ? `<p class="note">${incomeHistorySentence(res)}</p>` : "";
    return `<article class="card"><h3>勤め先</h3>${body}${history}${apart}${breakdown(res, "work", used)}</article>`;
  }

  const ALLOC_NAMES = { equal: "人口で均等に割る", mixed: "全員のための支出だけ所得に比例させる", income: "すべて仕事の所得に比例させる" };

  // 要約: 公的部門の合計と勤め先について、渡した額、受け取った額、差を、数字を並べて見せる
  function summaryCard(res, peer) {
    const pub = res.publicBalance, pt = publicTotals(res), w = res.totals.work;
    const side = (bal) => (tone(bal) === "zero" ? "渡した額と受け取った額が同じ" : tone(bal) === "pos" ? "渡した額のほうが多い" : "受け取った額のほうが多い");
    const signed = (bal) => `<span class="${tone(bal)}">${man(bal, true)}</span>`;
    const fact = (name, value) => `<div><dt>${name}</dt><dd>${value}</dd></div>`;
    const facts = [];
    if (res.common.total) facts.push(fact(`受け取った額のうち、${term("kyotsu", "個人に切り分けられない支出")}(防衛、警察、道路など。現金ではない)`, man(res.common.total)));
    // 年金を受けている人と65歳以上の人には、受け取った額のうち、年金、医療の給付、介護の給付の額を出す
    const sr = res.books.social.received, got = (k) => (sr[k] ? sr[k].total : 0);
    if (got("年金") || peerRetired(res.age)) {
      if (got("年金")) facts.push(fact("受け取った額のうち、年金(入力した受給額の合計)", man(got("年金"))));
      facts.push(fact("受け取った額のうち、医療の給付(同じ年齢の平均)", man(got("医療の給付"))));
      facts.push(fact(`受け取った額のうち、${term("kaigokyufu", "介護の給付")}(同じ年齢の平均)`, man(res.elderly.careBenefit.total)));
    }
    // 受け取った額のうち、個人が払う税と保険料のほかの財源で賄われた分(docs/method.md の 11.5)
    const fd = res.funding, L = res.lifetime, lf = L && L.funding;
    const hasFd = !!(fd && fd.received.total);
    const who = !peer ? "" : peerRetired(res.age) ? `${term("aite", "比較の相手")}(${peerRetiredText()})` : term("doitoshi", "同い年の平均的な会社員");
    if (hasFd) {
      facts.push(fact(`受け取った額のうち、借入で賄われた分`, man(fd.borrowed.total)));
      facts.push(fact("同、会社が払った税、資産にかかる税、税と保険料以外の収入で賄われた分", man(fd.otherPayers.total)));
    }
    // 表。これからの年の見込み(docs/method.md の 3.9)がある場合は、現在まで、これから、生涯の3列。ない場合は、累計と直近1年の2列。
    const row = (name, cells, cls) => `<tr${cls ? ` class="${cls}"` : ""}><th scope="row">${name}</th>${cells.map((c) => `<td>${c}</td>`).join("")}</tr>`;
    let table, life = "";
    if (L) {
      const P = L.present, F = L.future, T = L.total;
      // この表は3列なので、数字に「万円」を付けず、表の上に単位を書く
      const num = (yen, sg) => man(yen, sg).replace("万円", "");
      const sn = (bal) => `<span class="${tone(bal)}">${num(bal, true)}</span>`;
      const rows = [
        row("渡した額", [num(P.paid), num(F.paid), num(T.paid)]),
        row("受け取った額", [num(P.received), num(F.received), num(T.received)]),
        row("差", [sn(P.balance), sn(F.balance), sn(T.balance)], "diff"),
      ];
      if (hasFd && lf) {
        const o = lf.individualOnly;
        rows.push(row("差(受け取った額を、個人の税と保険料で賄われた分に限った場合)", [sn(o.present.balance), sn(o.future.balance), sn(o.total.balance)]));
      }
      if (peer && peer.lifetime) {
        const q = peer.lifetime;
        rows.push(row(`${peerRetired(res.age) ? term("aite", "比較の相手") : who}の差`, [sn(q.present.balance), sn(q.future.balance), sn(q.total.balance)]));
      }
      table = `<div class="scroll"><table class="sumtable three"><caption>${UNIT_NOTE}${DIFF_NOTE}</caption><thead><tr><th scope="col"></th><th scope="col">現在まで</th><th scope="col">これから</th><th scope="col">${term("shogai", "生涯")}</th></tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
      facts.unshift(fact(`直近1年(${D.year}年)の差(渡した額 ${man(pt.paid.latest)}、受け取った額 ${man(pt.received.latest)})`, signed(pub.latest)));
      life = `<p class="caption">「これから」は、${L.years ? `${L.fromAge}歳の年から${L.lastAge}歳の年まで` : "計算する年がない"}。現在の制度が続くと仮定し、各年の額に${term("seizon", "生存の割合")}(その年齢に生きている割合)をかけて足した見込みである。${L.rightsExcluded ? `表の「現在まで」は、受け取った額から年金の受給権(${man(L.rightsExcluded)})を除いた額。これからの年に受け取る年金として計算しているためである。` : ""}内訳は、<a href="#sec-lifetime">これからの年の見込み</a>にある。</p>`
        + (peer && peer.lifetime && peerRetired(res.age) ? `<p class="caption">比較の相手は、${peerRetiredText()}。</p>` : "");
    } else {
      const rows = [
        row("渡した額", [man(pt.paid.total), man(pt.paid.latest)]),
        row("受け取った額", [man(pt.received.total), man(pt.received.latest)]),
        row("差(渡した額 − 受け取った額)", [signed(pub.total), signed(pub.latest)], "diff"),
      ];
      table = `<div class="scroll"><table class="sumtable"><thead><tr><th scope="col"></th><th scope="col">累計</th><th scope="col">直近1年(${D.year}年)</th></tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
      if (hasFd) facts.push(fact(`個人が払う税と保険料で賄われた分だけを、受け取った額とした場合の差(累計。${side(fd.individualOnly.balance.total)})`, signed(fd.individualOnly.balance.total)));
      if (peer) facts.push(fact(`${who}の差(累計。${side(peer.publicBalance.total)})`, signed(peer.publicBalance.total)));
    }
    let work;
    if (!res.everWorked) {
      work = `<p class="caption">働いた期間がないので、勤め先には何も計上していない。</p>`;
    } else if (res.kind === "self") {
      work = `<dl>${fact(`事業が生んだ${term("fukakachi", "付加価値")}(累計)`, man(w.paid.total))}${fact("同(直近1年)", man(w.paid.latest))}</dl>
        <p class="caption">事業と本人が同じなので、勤め先との収支は出していない。</p>`;
    } else if (res.kind === "public") {
      work = `<dl>${fact(`${term("jinkenhi", "人件費")}(給与と会社負担の社会保険料。累計)`, man(w.received.total))}${fact(`${term("kiyo", "寄与")}(累計)`, man(w.paid.total))}</dl>
        <p class="caption">公務員は、統計の約束により、寄与を人件費と同額としている。収支は0になる。</p>`;
    } else {
      work = `<dl>${fact(`${term("jinkenhi", "人件費")}(給与と会社負担の社会保険料。累計)`, man(w.received.total))}
        ${fact(`生んだ${term("fukakachi", "付加価値")}(累計)`, man(w.paid.total))}
        ${fact(tone(w.balance.total) === "neg" ? "付加価値が人件費より少ない額" : "付加価値のうち会社に残った分", man(Math.abs(w.balance.total)))}
        ${res.company && res.company.used ? fact(`使った${term("bunpairitsu", "労働分配率")}(${esc(res.company.name)}の値。${res.company.fromAge}歳の年から)`, pct(res.company.laborShare)) : ""}</dl>
        <p class="caption">付加価値は、${res.company && res.company.used ? "選んだ会社の" : "業種と規模の平均の"}${term("bunpairitsu", "労働分配率")}から出した額で、本人の働きぶりは反映していない。</p>`;
    }
    const rights = res.options.pensionRights ? (res.rightsSkipped ? "入れない(年金を受給中のため)" : "受け取りに入れる") : "受け取りに入れない";
    return `<article class="card total summary" id="sec-summary">
      <h3>要約</h3>
      <p class="caption">${term("koteki", "公的部門")}(国、自治体、社会保険の合計)との${term("shushi", "収支")}。生まれてから現在(${res.age}歳)まで。</p>
      <p class="big ${tone(pub.total)}">${man(pub.total, true)}</p>
      <p class="sub">${tone(pub.total) === "zero" ? side(pub.total) : `${side(pub.total)}(差は${man(Math.abs(pub.total))})`}</p>
      ${table}
      ${life}
      ${facts.length ? `<dl>${facts.join("")}</dl>` : ""}
      <h4>勤め先</h4>
      ${work}
      ${L ? "" : `<p class="caption">${DIFF_NOTE}</p>`}
      ${fd && fd.received.total ? `<p class="caption">受け取った額には、借入や、会社が払った税などで賄われた支出の分も入っている。この分は、誰の渡した額にも入っていない。割合と額は、<a href="#sec-funding">受け取った額の財源</a>にある。</p>` : ""}
      <p class="caption">この数字は、個人に切り分けられない支出の配り方を「${ALLOC_NAMES[res.options.commonAlloc]}」、年金の受給権を「${rights}」とした場合のもの。ほかの場合の数字は、<a href="#sec-scenario">仮定を変えた場合</a>の表にある。使った前提は、<a href="#sec-notes">計算の前提</a>にある。</p>
    </article>`;
  }

  // 選べる仮定の組み合わせごとに、公的部門の収支を並べる
  function scenarioCard(res, input) {
    const rows = [];
    for (const c of ["equal", "mixed", "income"]) {
      rows.push(`<tr class="group"><th scope="rowgroup" colspan="3">支出の配り方: ${ALLOC_NAMES[c]}</th></tr>`);
      for (const r of [false, true]) {
        const current = c === res.options.commonAlloc && r === res.options.pensionRights;
        const x = current ? res : NC.compute(Object.assign({}, input, { options: Object.assign({}, res.options, { commonAlloc: c, pensionRights: r }) }), { noLifetime: true });
        const b = x.publicBalance;
        rows.push(`<tr${current ? ' class="current"' : ""}><th scope="row">年金の受給権を${r ? (x.rightsSkipped ? "入れない(受給中)" : "入れる") : "入れない"}${current ? "(表示中)" : ""}</th>`
          + `<td class="${tone(b.total)}">${man(b.total, true)}</td><td class="${tone(b.latest)}">${man(b.latest, true)}</td></tr>`);
      }
    }
    return `<article class="card total" id="sec-scenario">
      <h3>仮定を変えた場合の、公的部門の収支</h3>
      <p class="caption">この欄は、選べる仮定のうち2つ(個人に切り分けられない支出の配り方と、年金の受給権)を変えた6通りについて、公的部門の合計の収支(渡した額 − 受け取った額)を並べる。「表示中」の行が、要約と同じ数字である。</p>
      <div class="scroll"><table class="grouped"><thead><tr><th scope="col">仮定</th><th scope="col">累計</th><th scope="col">直近1年</th></tr></thead><tbody>${rows.join("")}</tbody></table></div>
      ${foldNotes("notes/scenario", [
        `「支出の配り方」は、${term("kyotsu", "個人に切り分けられない支出")}を各人に配る方法。均等に割る方法は「全員が同じだけ使っている」という見方、所得に比例させる方法は「守られる所得や資産が大きい人ほど多く使っている」という見方に当たる。どちらが正しいかを決める根拠は、統計にはない。`,
        `「${term("jukyuken", "年金の受給権")}」を入れると、保険料を納めた年ごとに、将来受け取る年金のうちその年に増えた分を、受け取りに入れる。`,
        "子どもの分を入れる割合、配偶者の分を入れる割合、道路の範囲、過去の年の制度、消費の割合は、この表では、入力の欄で選んでいる値のままで計算している。",
      ], "表の読み方")}
    </article>`;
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
  // 機能ごとの明細の行。分類(誰のため、将来の生産)は、列にせず、機能の名前の下に書く
  const functionRow = (x, kind) => `<tr><th scope="row">${esc(x.label)}<span class="formula">${esc(kind)}</span></th><td>${pct(x.share)}</td><td>${man(x.total)}</td><td>${man(x.latest)}</td></tr>`;
  const shareHead = (title, extra) => `<thead><tr><th scope="col">${title}</th><th scope="col">構成比</th><th scope="col">累計</th><th scope="col">直近1年</th>${extra || ""}</tr></thead>`;
  const TARGETS = ["全員", "特定の人", "特定の地域や産業", "国外"];
  const FUTURES = ["つながる", "つながらない", "分けられない"];

  // 公的部門に渡した額の行き先
  function destinationCard(res) {
    const paid = res.publicPaid;
    if (!paid.total) {
      return `<article class="card total" id="sec-dest"><h3>渡した額の行き先</h3><p class="caption">公的部門に渡した額がないので、行き先は出さない。</p></article>`;
    }
    const d = res.destinations;
    return `<article class="card total" id="sec-dest">
      <h3>渡した額の行き先</h3>
      <p class="caption">この欄は、国、自治体、社会保険に渡した額が、どの分野の支出に回ったことになるかを示す。渡した額(累計 ${man(paid.total)}、直近1年 ${man(paid.latest)})を、公的部門全体の支出(${D.allocation.functions_year}年度)の${term("kouseihi", "構成比")}で分けた。</p>
      <div class="scroll"><table>${shareHead("将来の生産につながるか")}<tbody>${groupBy(d, "future", FUTURES).map(([k, v]) => shareRow(k, v)).join("")}</tbody></table>
      <table>${shareHead("誰のための支出か")}<tbody>${groupBy(d, "target", TARGETS).map(([k, v]) => shareRow(k, v)).join("")}</tbody></table></div>
      <details data-k="dest/functions"><summary>機能ごとの明細</summary>
        <p class="caption">機能の名前の下に、誰のための支出かと、将来の生産につながるかの分類を書いた。</p>
        <div class="scroll"><table>${shareHead("支出の機能")}<tbody>
        ${d.map((x) => functionRow(x, `${x.target}のため。将来の生産: ${x.future}`)).join("")}</tbody></table></div></details>
      ${foldNotes("notes/dest", [
        `「将来の生産につながるか」と「誰のための支出か」は、このサイトで置いた仮の分類である。子ども、教育、研究開発を「つながる」、主に高齢者が受け取る給付を「つながらない」、それ以外を「分けられない」とした。`,
        `税と保険料の種類ごとの使い道は区別していない。渡した額が、公的部門の支出全体と同じ構成比で使われたと仮定している。支出の一部は借入で賄われている。`,
      ])}
    </article>`;
  }

  // 受け取った額の財源(docs/method.md の 11.5)。公的部門の支出の財源の割合と、本人の受け取った額を年ごとの割合で分けた額
  function fundingCard(res, width) {
    const f = res.funding;
    if (!f) return "";
    const only = f.individualOnly, Y = fundingByYear(), B = borrowingSummary();
    const cho = (yen) => (yen / 1e12).toFixed(1);
    const num = (n) => Math.round(n).toLocaleString("ja-JP");
    const signed = (bal) => `<span class="${tone(bal)}">${man(bal, true)}</span>`;
    const rights = Math.round(f.notSplit.total) !== 0;
    const before = f.yearsBefore ? `${f.sharesFirst - 1}年以前の年(${f.yearsBefore}年分)は、${f.sharesFirst}年度の割合を使った。` : "";
    const sourceRows = f.items.map((x) => `<tr><th scope="row">${esc(x.label)}</th><td>${pct(x.share)}</td><td>${cho(x.yen)}</td><td>${num(x.perCapita)}</td></tr>`).join("");
    const ownRows = f.items.map((x) => `<tr><th scope="row">${esc(x.label)}</th><td>${man(x.total)}</td><td>${pct(x.totalShare)}</td><td>${man(x.latest)}</td></tr>`).join("")
      + (rights ? `<tr><th scope="row">年金の受給権(財源で分けていない)</th><td>${man(f.notSplit.total)}</td><td></td><td>${man(f.notSplit.latest)}</td></tr>` : "");
    const counted = `受け取った額のうち、個人が払う税と保険料で賄われた分${rights ? "と、年金の受給権" : ""}`;
    const yearRows = Y.rows.map((row, i) => `<tr><th scope="row">${Y.first + i}</th>${row.map((v) => `<td>${pct(v)}</td>`).join("")}</tr>`).join("");
    return `<article class="card total" id="sec-funding">
      <h3>受け取った額の財源</h3>
      <p class="caption">この欄は、公的部門の支出が、どの収入で賄われたかを示す。本人が公的部門から受け取った額を、受け取った年の割合で分ける。${term("zaigen", "財源")}は、支出を賄った収入のこと。</p>
      <h4>公的部門の支出の財源(${f.year}年度)</h4>
      <div class="scroll"><table><caption>額の単位は兆円。「1人当たり」は、額を総人口で割った、人口1人当たりの1年の額で、単位は円。</caption><thead><tr><th scope="col">財源</th><th scope="col">割合</th><th scope="col">額</th><th scope="col">1人当たり</th></tr></thead><tbody>${sourceRows}</tbody>
        <tfoot><tr><th scope="row">支出の合計</th><td>${pct(1)}</td><td>${cho(f.totalYen)}</td><td>${num(f.perCapita)}</td></tr></tfoot></table></div>
      <dl>
        <div><dt>支出のうち、個人が払う税と保険料で賄われた割合</dt><dd>${pct(f.individualShare)}</dd></div>
        <div><dt>そのほかの財源(会社が払う税、資産にかかる税とその他の税、税と保険料以外の収入、借入)で賄われた割合</dt><dd>${pct(1 - f.individualShare)}</dd></div>
        <div><dt>人口1人当たりの支出が、個人が払う税と保険料より多い額(年)</dt><dd>${yenText(f.perCapita * (1 - f.individualShare))}</dd></div>
      </dl>
      <p class="note">受け取った額には、公的部門の支出の全体を割り当てている。渡した額に入れているのは、個人が払う税と保険料である。そのため、人口全体で合計すると、受け取った額のほうが多くなる。借入の分は、将来の税や保険料で返す分である。</p>
      <h4>図3 財源の割合(${Y.first}〜${Y.last}年度)</h4>
      <p class="caption">棒は1年度分で、支出の合計を100%として、財源の区分ごとの割合を積み上げている。借入の割合は、年度によって違う。${Y.first}〜${Y.last}年度の額を足して出した借入の割合は${pct(B.all)}である。</p>
      <ul class="legend">${Y.keys.map((k, i) => `<li><i class="f-${k}"></i>${esc(plainLabel(Y.labels[i]))}</li>`).reverse().join("")}</ul>
      <div class="fig" data-fig="funding">${figureFunding(width)}</div>
      <p class="readout" data-part="readout">${fundingReadout(Y.rows.length - 1)}</p>
      <p class="caption">図の上に指やマウスを置くと、その年度の割合を上の行に出す。凡例の並びは、棒の上から下の順。</p>
      <details data-k="funding/years"><summary>年度ごとの割合の表(図3と同じ数字)</summary><div class="scroll tall"><table class="yearly"><thead><tr><th scope="col">年度</th>${Y.labels.map((l) => `<th scope="col">${esc(plainLabel(l))}</th>`).join("")}</tr></thead><tbody>${yearRows}</tbody></table></div></details>
      <h4>本人が公的部門から受け取った額を、受け取った年の財源の割合で分けた額</h4>
      <p class="caption">各年に受け取った額を、その年の年度の割合で分けて、足した。${before}直近1年(${D.year}年)は、${f.sharesLast}年度の割合で分けた。</p>
      <div class="scroll"><table><thead><tr><th scope="col">財源</th><th scope="col">累計</th><th scope="col">累計の割合</th><th scope="col">直近1年</th></tr></thead><tbody>${ownRows}</tbody>
        <tfoot><tr><th scope="row">計</th><td>${man(f.received.total)}</td><td></td><td>${man(f.received.latest)}</td></tr></tfoot></table></div>
      <h4>個人が払う税と保険料で賄われた分だけを、受け取った額とした場合</h4>
      <div class="scroll"><table><thead><tr><th scope="col"></th><th scope="col">累計</th><th scope="col">直近1年</th></tr></thead><tbody>
        <tr><th scope="row">渡した額</th><td>${man(f.paid.total)}</td><td>${man(f.paid.latest)}</td></tr>
        <tr><th scope="row">${counted}</th><td>${man(only.received.total)}</td><td>${man(only.received.latest)}</td></tr>
        <tr><th scope="row">差(渡した額 − 上の行)</th><td>${signed(only.balance.total)}</td><td>${signed(only.balance.latest)}</td></tr>
        <tr><th scope="row">受け取った額の全体を引いた場合の差(要約の数字)</th><td>${signed(res.publicBalance.total)}</td><td>${signed(res.publicBalance.latest)}</td></tr>
      </tbody></table></div>
      ${foldNotes("notes/funding", [
        `財源の区分は、国民経済計算の「一般政府の部門別勘定」の収入の項目で決めた。個人が払う税と保険料は、個人の所得にかかる税、社会保険料(本人分と会社分)、物とサービスにかかる税(消費税など)の合計である。借入は、支出の合計から収入の合計を引いた額である。人口1人当たりの額は、総人口${f.population.toLocaleString("ja-JP")}人で割った。`,
        `年度ごとの割合は、${f.sharesFirst}〜${f.sharesLast}年度の値がある。${f.sharesFirst - 1}年以前の年に受け取った額には${f.sharesFirst}年度の割合を、${D.year}年に受け取った額には${f.sharesLast}年度の割合を使った。借入の割合が最も大きい年度は${B.maxYear}年度(${pct(B.max)})、最も小さい年度は${Y.first + Y.rows.reduce((best, row, i) => (row[B.index] < Y.rows[best][B.index] ? i : best), 0)}年度(${pct(Math.min(...Y.rows.map((row) => row[B.index])))})である。`,
        "どの財源がどの支出に使われたかは区別していない。国、自治体、社会保険から受け取った額の全体に、同じ割合を使った。子どもの分を受け取った額に入れた場合は、その支出があった年の割合で分けた。",
        "物とサービスにかかる税には、事業者が仕入れのときに払った分も入っているが、すべて個人が払う税とした。固定資産税は、会社が払う分と分けられないので、「資産にかかる税、その他の税」に入れた。入力した固定資産税は、渡した額に入っている。",
        rights ? "年金の受給権は、公的部門がまだ支払っていない額なので、財源で分けていない。下の表では、全額を受け取った額に残した。" : "",
      ])}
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
    return `<article class="card total" id="sec-children">
      <h3>子ども(${c.years.length}人。${c.years.join("年、")}年生まれ)</h3>
      <p class="caption">この欄は、公的部門が子どもに使った額と、子どもについて支給された額を示す。子どもが${c.untilAge}歳の年までの分を出している。${shareText}</p>
      <div class="scroll"><table><thead><tr><th scope="col">項目</th><th scope="col">累計</th><th scope="col">直近1年</th></tr></thead><tbody>
        ${rows.map(([k, v]) => `<tr><th scope="row">${esc(k)}</th><td>${man(v.total)}</td><td>${man(v.latest)}</td></tr>`).join("")}
        </tbody><tfoot><tr><th scope="row">計</th><td>${man(sum("total"))}</td><td>${man(sum("latest"))}</td></tr></tfoot></table></div>
      <dl><div><dt>家計が払った子育ての費用(統計の平均、累計)</dt><dd>${man(c.privateCost.total)}</dd></div>
        <div><dt>同(直近1年)</dt><dd>${man(c.privateCost.latest)}</dd></div>
        ${regimeRows}</dl>
      ${foldNotes("notes/children", [
        `子どもへの支出は、子どもを1人の人として、本人と同じ方法で計算した(住んでいる場所はその年の本人の場所、学校は公立、医療の給付は年齢別の平均)。子どもが${c.untilAge}歳の年までを計上した。${c.untilAge + 1}歳以上の年は、子ども自身の収支であり、ここには出していない。${allowanceNote}育児休業給付、子どもの医療費の助成は入っていない。`,
        childcareNote,
        schoolNote,
        "家計が払った費用は、国立成育医療研究センターの2024年の調査の年齢別の平均(預貯金と保険を除く)。本人の実際の額ではない。公的部門の収支には入れていない。子どもが将来払う税と保険料も入れていない。",
      ])}
    </article>`;
  }

  // ---------- これからの年の見込みと、生涯の収支(docs/method.md の 3.9) ----------
  // 万円、小数1桁(年金の年額など)
  const manOne = (yen) => (yen / 10000).toFixed(1) + "万円";
  const SEX_NAMES = { male: "男", female: "女", both: "指定なし(男と女の平均)" };
  // これからの年の項目を、主な区分にまとめる。[区分の名前, 側, 項目(所属先 k、名前 l)がその区分に入るか]。上から順に当てはめる。
  const LIFE_GROUPS = [
    ["所得税、住民税(森林環境税を含む)", "paid", (k, l) => /^(所得税|住民税|森林環境税)$/.test(l)],
    ["消費税", "paid", (k, l) => /^消費税/.test(l)],
    ["配偶者の分(消費税)", "paid", (k, l) => /^配偶者の分: /.test(l)],
    ["社会保険料(本人分と会社分)", "paid", (k) => k === "social"],
    ["そのほかの税", "paid", () => true],
    ["年金", "received", (k, l) => l === "年金"],
    ["医療の給付", "received", (k, l) => l === "医療の給付"],
    ["介護の給付", "received", (k, l) => /^介護の給付/.test(l)],
    ["個人に切り分けられない支出", "received", (k, l) => l === "個人に切り分けられない支出" || /^住所から割り出した|\(差し引き\)$/.test(l)],
    ["学校と大学", "received", (k, l) => /^(公立|私立)(小学校|中学校|高校)$|大学/.test(l)],
    ["生活保護", "received", (k, l) => l === "生活保護"],
    ["子どもの分", "received", (k, l) => /^子どもの分: /.test(l)],
    ["配偶者の分", "received", (k, l) => /^配偶者の分: /.test(l)],
    ["そのほか", "received", () => true],
  ];
  // 国、自治体、社会保険の項目(items[所属先][側][名前] = 額)を、区分ごとに足す。返す値: 区分の並びと同じ順の額の配列
  function lifeGroupSums(items) {
    const sums = LIFE_GROUPS.map(() => 0);
    for (const k of PUBLIC_KEYS) for (const side of ["paid", "received"]) {
      for (const [label, v] of Object.entries(items[k][side])) sums[LIFE_GROUPS.findIndex((g) => g[1] === side && g[2](k, label))] += v;
    }
    return sums;
  }
  // これからの年の、仕事の仮定を書いた文
  function lifeWorkText(res) {
    const L = res.lifetime;
    if (res.kind === "none") return "働いていない(これからも働かないとする)";
    if (L.lastWorkAge == null) return res.age + 1 >= L.retireAge ? `次の年から働かない(現在の年齢が、やめる年齢の${L.retireAge}歳以上のため)` : "これからの年に、年収がある年はない";
    // やめる年齢が計算の最後の年齢より後の入力では、計算の最後の年まで働くことになる
    const until = L.lastWorkAge === L.retireAge - 1 ? `(やめる年齢は${L.retireAge}歳)` : `(やめる年齢の入力は${L.retireAge}歳。計算は${L.lastAge}歳の年まで)`;
    return res.age < L.startWorkAge ? `${L.startWorkAge}歳の年から${L.lastWorkAge}歳の年まで働く${until}` : `${L.lastWorkAge}歳の年まで、今の働き方を続ける${until}`;
  }
  // これからの年の、年金の仮定を書いた文
  function lifePensionText(L) {
    const p = L.pension;
    if (p.source === "input") return `入力した受給額(${p.startAge}歳から、年${manOne(p.annual)})が続く`;
    if (!(p.annual > 0)) return "0円(保険料を納めた年がない)";
    return `${p.startAge}歳の年から、年${manOne(p.annual)}(式で出した額)`;
  }

  function lifetimeCard(res, peer) {
    const L = res.lifetime;
    if (!L) return "";
    const PB = D.params.pension_benefit, CA = PB.claim_age, WP = PB.working_pension, FP = PB.financial_projection;
    if (!L.years) {
      return `<article class="card total" id="sec-lifetime"><h3>これからの年の見込み</h3>
        <p class="caption">現在の年齢(${res.age}歳)が、生命表の最後の年齢(${L.lastAge}歳)以上なので、これからの年は計算していない。${term("shogai", "生涯の収支")}は、現在までの収支と同じである。</p></article>`;
    }
    const p = L.pension, fact = (name, value) => `<div><dt>${name}</dt><dd>${value}</dd></div>`;
    const facts = [
      fact("計算した範囲", `${L.fromAge}歳の年から${L.lastAge}歳の年まで(${L.years}年分)`),
      fact(`${term("seizon", "生存の割合")}に使った表`, `${esc(L.table)}。性別は${SEX_NAMES[L.sex]}`),
      L.expectedYears != null ? fact(`${res.age}歳の人の${term("yomei", "平均余命")}(同じ表。平均してあと何年生きるか)`, `${L.expectedYears}年`) : "",
      fact("仕事", lifeWorkText(res)),
      fact("年金", lifePensionText(L)),
    ];
    if (p.source === "formula" && p.annual > 0) {
      facts.push(fact(`年金のうち、${term("hoshuhirei", "報酬比例の分")}(老齢厚生年金)`, `年${manOne(p.earnings)}`),
        fact(`同、基礎年金の分(保険料を納めた月数 ${Math.round(p.basicMonths)}か月)`, `年${manOne(p.basic)}`));
      if (p.factor !== 1) facts.push(fact(`${term("kuriage", p.claimAge < CA.standard ? "繰上げ" : "繰下げ")}の率(${p.claimAge}歳から受け取る。上の額は、この率をかけた後の額)`, `${ratioText(p.factor)}`));
      if (p.first && Math.round(p.first.annual) !== Math.round(p.annual)) facts.push(fact(`受け取り始める${p.first.age}歳の年の額(その前の年までに納めた分${p.first.stopped ? "から、支給停止の額を引いた額" : ""})`, `年${manOne(p.first.annual)}`));
    }
    const cols = [L.present, L.future, L.total];
    // 3列の表は、数字に「万円」を付けず、表の上に単位を書く
    const head3 = (title) => `<thead><tr><th scope="col">${title || ""}</th><th scope="col">現在まで</th><th scope="col">これから</th><th scope="col">生涯</th></tr></thead>`;
    const mainRows = [["渡した額", "paid"], ["受け取った額", "received"]].map(([name, s]) => `<tr><th scope="row">${name}</th>${cols.map((c) => `<td>${manNum(c[s])}</td>`).join("")}</tr>`).join("")
      + `<tr class="diff"><th scope="row">差</th>${cols.map((c) => `<td>${signedNum(c.balance)}</td>`).join("")}</tr>`;
    // 個人が払う税と保険料で賄われた分だけを、受け取った額とした場合(docs/method.md の 11.5)
    const lf = L.funding, pf = peer && peer.lifetime ? peer.lifetime.funding : null;
    const onlyCols = lf ? [lf.individualOnly.present, lf.individualOnly.future, lf.individualOnly.total] : [];
    const partRow = (name, key) => `<tr><th scope="row">${name}</th>${[lf.present, lf.future, lf.total].map((c) => `<td>${manNum(c[key])}</td>`).join("")}</tr>`;
    const fundingTable = !lf ? "" : `<h4>個人が払う税と保険料で賄われた分だけを、受け取った額とした場合</h4>
      <div class="scroll"><table class="lifetable"><caption>${UNIT_NOTE}受け取った額を、${term("zaigen", "財源")}で3つに分けた額と、その場合の差</caption>${head3("受け取った額のうち")}<tbody>
        ${partRow("個人が払う税と保険料で賄われた分", "individual")}
        ${partRow("借入で賄われた分", "borrowed")}
        ${partRow("会社が払った税、資産にかかる税、税と保険料以外の収入で賄われた分", "otherPayers")}
        <tr class="diff"><th scope="row">差(渡した額 − 個人が払う税と保険料で賄われた分)</th>${onlyCols.map((c) => `<td>${signedNum(c.balance)}</td>`).join("")}</tr>
        ${pf ? `<tr><th scope="row">${peerName(res.age)}の、同じ差</th>${[pf.individualOnly.present, pf.individualOnly.future, pf.individualOnly.total].map((c) => `<td>${signedNum(c.balance)}</td>`).join("")}</tr>` : ""}
      </tbody></table></div>
      <p class="caption">現在までの受け取った額は、受け取った年の財源の割合で分けた。これからの年の受け取った額は、${lf.shareYear}年度の割合(個人が払う税と保険料は${pct(lf.shares.individual)})で分けた。</p>`;
    const ledgerRows = `<tr class="group"><th scope="rowgroup" colspan="4">差の内訳(所属先ごと)</th></tr>`
      + PUBLIC_KEYS.map((k) => `<tr><th scope="row">${LEDGER_NAMES[k]}</th>${cols.map((c) => `<td>${signedNum(c[k].balance)}</td>`).join("")}</tr>`).join("");
    // これからの年の内訳(生存の割合をかけた額)
    const sums = lifeGroupSums(L.items);
    const groupRows = (side) => LIFE_GROUPS.map(([name, s], i) => (s === side && Math.round(sums[i]) !== 0 ? `<tr><th scope="row">${name}</th><td>${man(sums[i])}</td></tr>` : "")).join("");
    const w = L.workplace;
    const workRows = Math.round(w.paid) || Math.round(w.received)
      ? (res.kind === "self" ? fact("事業が生む付加価値(これからの見込み)", man(w.paid))
        : fact("勤め先の人件費(給与と会社負担の社会保険料。これからの見込み)", man(w.received)) + fact("本人の仕事が生む付加価値(同)", man(w.paid))) : "";
    const kidsSum = L.children ? Object.values(L.children.items).reduce((s, v) => s + v, 0) : 0;
    const spouseSum = L.spouse ? Object.values(L.spouse.items).reduce((s, v) => s + (v.side === "paid" ? -v.amount : v.amount), 0) : 0;
    const extra = [
      workRows,
      Math.round(kidsSum) ? fact(`子どもの分(これからの見込み。割合をかける前の額。${L.children.share ? `このうち${ratioText(L.children.share)}を、上の表に入れている` : "上の表には入れていない"})`, man(kidsSum)) : "",
      L.spouse && Math.round(spouseSum) ? fact(`配偶者の分(これからの見込み。受け取った額 − 渡した額。割合をかける前の額。${L.spouse.share ? `このうち${ratioText(L.spouse.share)}を、上の表に入れている` : "上の表には入れていない"})`, man(spouseSum)) : "",
    ].join("");
    // 年齢ごとの明細(生存の割合をかけない額)
    const yearly = L.byAge.map((r) => {
      const g = lifeGroupSums(r), paidOf = (i) => g[i], sumSide = (side, skip) => LIFE_GROUPS.reduce((s, x, i) => s + (x[1] === side && !skip.includes(i) ? g[i] : 0), 0);
      return `<tr><th scope="row">${r.age}</th><td>${r.year}</td><td>${pct(r.survival)}</td><td>${man1(r.base)}</td>`
        + `<td>${man1(paidOf(0) + paidOf(1) + paidOf(2) + paidOf(4))}</td><td>${man1(paidOf(3))}</td>`
        + `<td>${man1(g[5])}</td><td>${man1(g[6])}</td><td>${man1(g[7])}</td><td>${man1(g[8])}</td><td>${man1(sumSide("received", [5, 6, 7, 8]))}</td>`
        + `<td class="${tone(r.balance)}">${man1(r.balance)}</td><td class="${tone(r.cumulative)}">${man1(r.cumulative)}</td></tr>`;
    }).join("");
    const stopText = p.source === "formula" ? `働きながら年金を受け取る年(${WP.max_insured_age}歳まで)は、年金の報酬比例の分の月額と、月給と賞与の1か月当たりの額の合計が${man(WP.threshold_monthly_yen)}を超えた分の半分を、支給停止とした(${term("zaishoku", "在職老齢年金")})。${p.stoppedYears ? `この入力では、${p.stoppedYears}年分、計${man(p.stoppedTotal)}を支給停止とした。` : "この入力では、支給停止になる年はない。"}` : "";
    const cases = FP.cases.map((c) => `${c.case}で${pct(c.final_replacement_rate)}(${c.adjustment_end_fiscal_year}年度)`).join("、");
    return `<article class="card total" id="sec-lifetime">
      <h3>これからの年の見込み</h3>
      <p class="caption">この欄は、現在の年齢の次の年から${L.lastAge}歳の年までを、現在の制度と現在の物価で計算した見込みを示す。各年の額に、${term("seizon", "生存の割合")}(現在${res.age}歳の人が、その年齢に生きている割合)をかけて足した。現在までの額と足したものが、${term("shogai", "生涯の収支")}である。</p>
      <dl class="stack">${facts.join("")}</dl>
      <h4>生涯の収支(公的部門の合計と、所属先ごとの差)</h4>
      <div class="scroll"><table class="lifetable"><caption>${UNIT_NOTE}${DIFF_NOTE}</caption>${head3()}<tbody>${mainRows}${ledgerRows}</tbody></table></div>
      ${L.rightsExcluded ? `<p class="note">「現在まで」の受け取った額からは、年金の受給権(${man(L.rightsExcluded)})を除いている。これからの年に受け取る年金として計算しているためである。要約の累計の数字とは、この分だけ違う。</p>` : ""}
      ${fundingTable}
      <h4>これからの年の内訳(公的部門の合計)</h4>
      <p class="caption">${L.fromAge}歳の年から${L.lastAge}歳の年までの各年の額に、生存の割合をかけて足した額。上の表の「これから」の列の内訳である。</p>
      <div class="scroll"><table><thead><tr><th scope="col">渡した額</th><th scope="col">これから</th></tr></thead><tbody>${groupRows("paid")}</tbody>
        <tfoot><tr><th scope="row">計</th><td>${man(L.future.paid)}</td></tr></tfoot></table>
      <table><thead><tr><th scope="col">受け取った額</th><th scope="col">これから</th></tr></thead><tbody>${groupRows("received")}</tbody>
        <tfoot><tr><th scope="row">計</th><td>${man(L.future.received)}</td></tr></tfoot></table></div>
      ${extra ? `<dl>${extra}</dl>` : ""}
      <details data-k="yearly/lifetime"><summary>年齢ごとの明細(万円)</summary>
        <p class="caption">これからの各年の額。生存の割合をかけていない額である。「渡」は渡した額、「受」は受け取った額。「累計」は、0歳の年からその年までの差を足した額で、その年齢まで生きた場合の生涯の収支に当たる。</p>
        <div class="scroll tall"><table class="yearly"><thead><tr><th scope="col">年齢</th><th scope="col">西暦</th><th scope="col">生存の割合</th><th scope="col">年収</th><th scope="col">渡:税</th><th scope="col">渡:保険料</th><th scope="col">受:年金</th><th scope="col">受:医療の給付</th><th scope="col">受:介護の給付</th><th scope="col">受:個人に切り分けられない支出</th><th scope="col">受:そのほか</th><th scope="col">その年の差</th><th scope="col">累計</th></tr></thead><tbody>${yearly}</tbody></table></div></details>
      ${foldNotes("notes/lifetime", [
        `これからの各年は、その年齢になった本人を、現在(${D.year}年)の制度と現在の物価で計算した。将来の制度の変更、賃金と物価の変化は入れていない。将来の額を、現在の価値に割り引いていない。`,
        `生存の割合は、${esc(L.table)}の生存数(生まれた10万人のうち、その年齢に生きている人の数)から出した。その年齢の生存数 ÷ 現在の年齢の生存数である。性別を指定しない場合は、男と女の生存数の平均を使う。図2の点線と、年齢ごとの明細の累計は、この割合をかけていない額である。`,
        res.kind === "none" ? "働いていない人は、これからも働かないとした。" : `働いている人は、やめる年齢の前の年まで、今の働き方を続けるとした。各年の年収${res.kind === "self" ? "(付加価値)" : ""}は、現在の額に、賃金統計の年齢別の平均年収の比をかけた額である。過去の年収を入力した場合も、現在の額をもとにした。`,
        p.source === "input" ? "年金は、入力した受給額が、これからも同じ額で続くとした。"
          : `年金は、老齢厚生年金(厚生年金の対象になる額の合計 × ${PB.earnings_related_multiplier * 1000}/1000)と、老齢基礎年金(満額の年${manOne(PB.basic_full_monthly_yen * 12)} × 保険料を納めた月数 ÷ ${PB.basic_full_months})の合計とした。これからの年に働く分を含む。${CA.standard}歳より前に受け取り始めると1か月につき${ratioText(CA.early_reduction_per_month)}減り、後に受け取り始めると1か月につき${ratioText(CA.deferral_increase_per_month)}増える(${CA.min}〜${CA.max}歳)。現在の年齢が、受け取り始める年齢以上の場合は、次の年から受け取るとした。`,
        stopText,
        `令和6年の財政検証(国が5年ごとに行う、年金の財政の見通しの計算)では、所得代替率(現役の男性の手取りの賃金に対する、夫婦2人の年金の割合)が、${FP.base_fiscal_year}年度の${pct(FP.replacement_rate)}から、${cases}に下がる見通しである。この低下は、計算に入れていない。`,
        "税、保険料、医療の給付、介護の給付、個人に切り分けられない支出は、現在までの年と同じ規則で計算した。住んでいる場所は、現在の場所が続くとした。金融所得、固定資産税、たばこ、酒、ガソリン、自動車の使い方、生活保護、入力した保険料、医療費の割合は、現在の入力が続くとした。",
        res.children ? "子どもの分は、現在いる子どもが18歳になる年までを計算した。これから生まれる子どもは入れていない。" : "",
        res.history ? "「その年の制度で計算する」は、現在までの年にだけ使った。これからの年は、現在の制度で計算した。" : "",
        peer && peer.lifetime ? `${peerName(res.age)}は、本人と同じ性別の生存の割合を使い、${peer.lifetime.pension.source === "input" ? "平均的な厚生年金が続く" : `${peer.lifetime.retireAge}歳の前の年まで働き、${peer.lifetime.pension.startAge}歳から年${manOne(peer.lifetime.pension.annual)}の年金(同じ式で出した額)を受け取る`}として計算した。` : "",
      ], "仮定と注記")}
    </article>`;
  }

  // ---------- 扶養していた配偶者(docs/method.md の 3.10) ----------
  function spouseCard(res) {
    const s = res.spouse;
    if (!s) return "";
    const L = res.lifetime && res.lifetime.years ? res.lifetime.spouse : null;
    const labels = Object.keys(s.items).concat(L ? Object.keys(L.items).filter((l) => !s.items[l]) : []);
    const sideOf = (l) => (s.items[l] || L.items[l]).side;
    const row = (l) => `<tr><th scope="row">${sideOf(l) === "paid" ? "渡した額: " : ""}${esc(l)}</th><td>${manNum(s.items[l] ? s.items[l].total : 0)}</td><td>${manNum(s.items[l] ? s.items[l].latest : 0)}</td>${L ? `<td>${manNum(L.items[l] ? L.items[l].amount : 0)}</td>` : ""}</tr>`;
    const total = (side, f) => labels.filter((l) => sideOf(l) === side).reduce((t, l) => t + f(l), 0);
    const foot = (side, name) => (labels.some((l) => sideOf(l) === side) ? `<tr><th scope="row">${name}</th><td>${manNum(total(side, (l) => (s.items[l] ? s.items[l].total : 0)))}</td><td>${manNum(total(side, (l) => (s.items[l] ? s.items[l].latest : 0)))}</td>${L ? `<td>${manNum(total(side, (l) => (L.items[l] ? L.items[l].amount : 0)))}</td>` : ""}</tr>` : "");
    const shareText = s.share === 1 ? "全額を本人の欄に入れている。" : s.share > 0 ? `${ratioText(s.share)}を本人の欄に入れている。` : "本人の欄には入れていない。";
    const period = s.years ? `本人が${s.fromAge}歳の年から${s.toAge}歳の年${s.toAge === res.age ? "(現在)" : ""}まで(${s.years}年分)` : `本人が${s.fromAge}歳の年から(現在までに当たる年はない)`;
    const d = s.deduction, SD = D.params.spouse_deduction;
    const deduction = d ? `<div><dt>配偶者控除で減った所得税(累計)</dt><dd>${man(d.incomeTax.total)}</dd></div><div><dt>同(直近1年)</dt><dd>${yenText(d.incomeTax.latest)}</dd></div>
        <div><dt>配偶者控除で減った住民税(累計)</dt><dd>${man(d.residentTax.total)}</dd></div><div><dt>同(直近1年)</dt><dd>${yenText(d.residentTax.latest)}</dd></div>` : "";
    return `<article class="card total" id="sec-spouse">
      <h3>配偶者</h3>
      <p class="caption">この欄は、扶養していた配偶者について計算した額を示す。${period}、収入のない配偶者を扶養していたとして計算した。配偶者の年齢は、本人と同じとみなした。${shareText}</p>
      ${labels.length ? `<div class="scroll"><table class="lifetable"><caption>${UNIT_NOTE}本人の欄に入れる割合をかける前の額。${L ? "「これから」は、これからの年の見込みで、各年の額に生存の割合をかけて足した額。" : ""}</caption><thead><tr><th scope="col">配偶者の分</th><th scope="col">累計</th><th scope="col">直近1年</th>${L ? '<th scope="col">これから</th>' : ""}</tr></thead><tbody>
        ${labels.map(row).join("")}</tbody><tfoot>${foot("received", "受け取った額の計")}${foot("paid", "渡した額の計")}</tfoot></table></div>` : ""}
      <dl>${deduction}
        <div><dt>${term("daisango", "第3号被保険者")}の期間(現在まで)</dt><dd>${s.pension.months}か月</dd></div>
        <div><dt>その期間の分の基礎年金(年額)</dt><dd>${manOne(s.pension.annual)}</dd></div>
        ${L ? `<div><dt>これからの期間を足した基礎年金(年額。${L.pension.startAge}歳から受け取るとする)</dt><dd>${manOne(L.pension.annual)}</dd></div>` : ""}</dl>
      ${d ? `<p class="note">${term("haigushakojo", "配偶者控除")}は、配偶者を扶養していた年のうち、本人に所得がある年(${d.years}年分)の、所得税と住民税の計算で、所得から引いた。入れる割合によらずに引く。減った税の分は、本人が国と自治体に渡した額から減っている。</p>` : ""}
      ${foldNotes("notes/spouse", [
        d ? `配偶者控除の額は、本人の所得で決まる(所得が${man(SD.income_tax[0][0])}以下の年は、所得税${man(SD.income_tax[0][1])}、住民税${man(SD.resident_tax[0][1])}。所得が${man(SD.income_tax[2][0])}を超える年は0円)。${SD.elderly_age}歳以上の年は、配偶者も同じ年齢とみなして、${SD.elderly_age}歳以上の配偶者の額(所得税${man(SD.elderly.income_tax[0][1])}、住民税${man(SD.elderly.resident_tax[0][1])})を使った。過去の年にも、現在の額を当てた。${res.lifetime && res.lifetime.years && s.continues ? "これからの年にも、扶養が続く年に引いている。" : ""}` : "",
        "配偶者の分として計算したのは、国と自治体の個人に切り分けられない支出の1人分と、本人と同じ年齢の平均の医療の給付である。本人の医療費の割合の入力は使っていない。個人に切り分けられない支出を仕事の所得に比例させて配る場合は、配偶者の仕事の所得が0なので、比例させる分は0になる。",
        `第3号被保険者は、会社員か公務員に扶養されている、20〜59歳の配偶者である。自分では保険料を払わずに、基礎年金の加入期間になる。この計算では、配偶者を扶養していた年のうち、本人が厚生年金に入っていた20〜59歳の年を、その期間とした。この期間の分の基礎年金は、年金の受給権を受け取りに入れた場合と、これからの年の見込みで計上する。`,
        "配偶者が払う消費税は、現在までの年には計上していない。消費の額は手取りの所得から出していて、配偶者には所得がないためである。世帯の消費にかかる消費税は、本人の手取りから計算した額に入っている。これからの年は、配偶者が受け取る年金の額に、本人と同じ消費の割合をかけて計算した。",
        `配偶者の介護の給付、配偶者が65歳から払う介護保険料と75歳から払う後期高齢者医療の保険料、遺族年金、住所から割り出した道路の費用の入れ替えは、入れていない。${res.lifetime ? "これからの年は、配偶者が本人と同じ割合で生きているとして計算した。" : ""}`,
      ])}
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
      <p class="caption">この欄は、入力した住所の周りの道路の長さから計算した、本人1人当たりの道路、水道管、下水道管、配電線の費用を示す。この期間の各年に、次の値を使った。区画 ${place.code}(2020年の人口 ${place.population.toLocaleString("ja-JP")}人)。${place.moved ? "住所の点は人が住んでいない区画にあったので、最も近い、人が住んでいる区画を使った。" : ""}</p>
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
      ${foldNotes(`notes/place/${place.code}`, [
        `規則: 住所から半径${P.radius_m / 1000}kmの道路を${P.step_m}mごとに区切り、各区間を、最も近い「人が住んでいる約500m四方の区画」に割り当てた。本人の区画に割り当たった市区町村道の長さを、区画の人口で割った。通過する車や、区画の外から来る人の利用は考えていない。`,
        `道路の費用 = 1人当たりの長さ × 市町村道の事業費の全国平均(1m当たり年${yenText(P.road_unit)}、${P.road_year}年度)。自治体の受け取りでは、平均の道路の費用と入れ替えた。${r.all ? `国道(1m当たり年${yenText(P.national_unit)})と都道府県道(同${yenText(P.pref_unit)})も、同じ規則で割り当てて入れ替えた。高速道路は入れていない。` : `国道と都道府県道は入れ替えていない${others ? `(この区画に割り当たった長さ: ${others})` : ""}。`}`,
        `水道管の費用 = 道路と同じ長さの水道管があるとみなし、1m当たり年${yenText(P.pipe_unit)}(更新の工事費${yenText(P.pipe_cost)} ÷ ${P.pipe_years}年)をかけた。水道は料金と公費の両方で賄われているので、公的部門の収支には入れていない。`,
        `下水道管の費用 = 道路と同じ長さの下水道管があるとみなし、1m当たり年${yenText(P.sewer_unit)}(更新の単価${yenText(P.sewer_cost)} ÷ ${P.sewer_years}年)をかけた。下水道も料金と公費の両方で賄われているので、収支には入れていない。下水道がない地域では合併処理浄化槽を使う。標準的な設置費用は${yenText(P.septic_cost)}(5人槽)で、個人が設置する場合はその${Math.round(P.septic_public_share * 100)}%が公費になる。`,
        `配電線(架空線)の建設費の目安 = 道路と同じ長さの配電線があるとみなし、1m当たり${yenText(P.power_unit)}(電柱と電線の整備費の目安、1km当たり約${P.power_per_km / 1e8}億円)をかけた。1年当たりの額ではなく、建設にかかる額である。電気は料金で賄われ、税は入っていないので、収支には入れていない。採算の取れない地域の配電の費用は、同じ電力会社の供給区域の利用者が、料金の中で負担している。配電線の年間の維持費は、公的な出典で確認できなかったので出していない。`,
      ])}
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
      <p class="caption">この表は、住んでいる市区町村が、目的ごとに1人当たりいくら支出しているかを、全国平均と並べる。市区町村の普通会計の決算額 ÷ 人口(${m.population.toLocaleString("ja-JP")}人)。都道府県の分は含まない。自治体の受け取りには、都道府県の分と合わせた指数(全国平均の${res.placeIndex.toFixed(2)}倍)を使った。</p>
      <div class="scroll"><table><thead><tr><th scope="col">目的</th><th scope="col">この市区町村</th><th scope="col">全国平均</th><th scope="col">比</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  }

  // 個人に切り分けられない支出の内訳の目安
  function commonCard(res) {
    const c = res.common;
    if (!c.total) return "";
    const d = res.commonBreakdown;
    return `<article class="card total" id="sec-common">
      <h3>個人に切り分けられない支出の内訳(目安)</h3>
      <p class="caption">この欄は、国と自治体から受け取ったとした「${term("kyotsu", "個人に切り分けられない支出")}」が、どの分野の支出かを示す。受け取ったとした額(累計 ${man(c.total)}、直近1年 ${man(c.latest)})を、公的部門の支出のうち個人への給付を除いた分(${D.allocation.functions_year}年度)の構成比で分けた。</p>
      <div class="scroll"><table>${shareHead("誰のための支出か")}<tbody>${groupBy(d, "target", TARGETS).map(([k, v]) => shareRow(k, v)).join("")}</tbody></table></div>
      <details data-k="common/functions"><summary>機能ごとの明細</summary>
        <p class="caption">機能の名前の下に、誰のための支出かの分類を書いた。</p>
        <div class="scroll"><table>${shareHead("支出の機能")}<tbody>
        ${d.slice().sort((a, b) => b.total - a.total).map((x) => functionRow(x, `${x.target}のため`)).join("")}</tbody></table></div></details>
      ${foldNotes("notes/common", ["この計算で使う「個人に切り分けられない支出」と、統計の機能別支出は、範囲が完全には一致しない。構成比を当てはめた目安である。"])}
      ${municipalTable(res)}
    </article>`;
  }

  function notes(res, input) {
    const L = [];
    const P = D.params, CP = P.care_premium_65_plus, LE = P.late_elderly_medical, NH = P.national_health_insurance;
    const ey = res.elderly.years, el = res.elderly.latest, other = peerName(res.age);
    L.push(`年齢は${res.age}歳。${res.age + 1}年分(0歳の年から現在の年まで)を合計した。`);
    const startText = `${res.startAge}歳(${input.startAge != null ? "入力した、働き始めた年齢" : "最終学歴から決めた、働き始めた年齢"})より前は0とした。`;
    const ih = historyUsed(res);
    if (ih) {
      const first = ih.used[0];
      L.push(`過去の年収は、入力した${ih.used.length}点(${ih.used.map((p) => `${p.age}歳の年に${manText(p.income)}`).join("、")})と、${anchorName(res)}(${ih.anchorAge}歳の年に${manText(ih.anchorIncome)})から出した。`
        + (ih.adjusted ? `入力した額は、その年と最新年(${ih.wageLatest}年)の賃金の指数の比で、今の賃金の水準の額に直した。` : "入力した額は、そのまま使った。")
        + `点と点の間の年は、年齢について直線で補った。${first.age}歳より前の年は、${first.age}歳の年の額に、賃金統計(${D.wage.year}年)の年齢別平均年収の比をかけた。${startText}`);
    } else {
      L.push(`過去の年収は、現在の額に賃金統計(${D.wage.year}年)の年齢別平均年収の比をかけて推計した。${startText}`);
    }
    if (res.company) {
      const c = res.company, id = `${esc(c.name)}(証券コード ${esc(c.code)}、${periodName(c.periodEnd)})`;
      L.push(c.used
        ? `勤め先の寄与は、${c.fromAge}歳の年から、${id}の労働分配率 ${pct(c.laborShare)}(${BASIS_NAMES[c.basis]})で計算した。${c.fromAge > res.startAge ? `それより前の年は、業種と規模の平均 ${pct(res.share)} で計算した。` : ""}直近の決算期の値を、その会社で働いた全期間と、これからの年に当てた。出典: ${COMPANY_CREDIT}(<a href="method.html#sec-4-5">計算方法の4.5</a>)。`
        : `${id}は、${BASIS_NAMES[c.basis]}の労働分配率を計算できない(${companyReason(c)})。勤め先の寄与は、業種と規模の平均 ${pct(res.share)} で計算した。`);
    }
    if (res.incomeHistory && res.incomeHistory.ignored.length) {
      L.push(`過去の年収の入力のうち、${res.incomeHistory.ignored.length}点は計算に使っていない(${res.incomeHistory.ignored.map((p) => `${p.age != null ? `${p.age}歳の行` : "年齢がない行"}: ${incomeIgnoredText(p.reason, res).replace(/。$/, "")}`).join("。")})。`);
    }
    if (res.history) {
      const h = res.history;
      L.push(`渡した額(税と社会保険料)と、給与、会社負担の社会保険料、寄与は、その年の制度で計算した。各年の名目の年収(今の水準の年収 × その年の賃金の指数 ÷ 最新年の指数)にその年の税率と保険料率を当て、出た額を消費者物価指数で現在の物価に直した。賃金の指数は${h.wageLatest}年まで、消費者物価指数は${h.cpiLatest}年までの値があり、それより後の年は最新年の値を使った。`);
      const careBefore = res.byAge.some((r) => r.age >= D.care.min_age && r.year < CP.since_year); // 介護保険の制度が始まる前に、40歳以上だった年がある
      const tableText = `過去の制度の表は${h.first}年からで${res.byAge.some((r) => r.regimeYear && r.regimeYear !== r.year && (r.base > 0 || Object.keys(r.national.paid).length)) ? `、${h.first - 1}年以前の年の税と保険料は${h.first}年の制度と指数で計算した` : "ある"}。国民健康保険、個人事業税、労災保険は現在の規則を使った。出典で確認できていない値は、最も近い確認済みの年の値で埋めている(<a href="method.html#sec-8-5">計算方法の8.5</a>、<a href="method.html#sec-15">15章</a>)。`;
      const rc = h.receipts;
      if (rc) {
        const firstYear = res.byAge[0].year;
        L.push(`受け取った額のうち、国と自治体の個人に切り分けられない支出、公立の小学校と中学校と高校の経費、医療の給付は、各年度の額を、消費者物価指数で現在の物価に直した額にした(<a href="method.html#sec-8-8">計算方法の8.8</a>)。${D.year}年は、現在の額を使った。`
          + (firstYear < rc.school[0] ? `値があるのは、国と自治体の額と医療の給付が${rc.central[0]}年から、学校の経費と都道府県の指数が${rc.school[0]}年度からである。それより前の年は、値がある最初の年の額を、その年の物価で直した額を使った。` : ""));
        L.push(`医療の給付は、年齢別の平均額(${rc.medicalBase}年度)に、その年度の保険の給付の水準の比(年齢構成の変化を除いた比)をかけた。`
          + (usedPlaces(res).some((p) => p.muni) ? "市区町村を選んだ期間は、その年度の都道府県の指数に、現在の市区町村の指数と都道府県の指数の比をかけた。公立の小学校と中学校の経費は、その年度の全国平均に、現在の市区町村の額と全国平均の比をかけた。" : "")
          + (usedPlaces(res).some((p) => p.road) ? "住所から割り出した道路の費用と、差し引く平均の道路の費用には、その年度の1人当たりの額と現在の額の比をかけた。" : ""));
        L.push(`大学への支出、私立の学校への補助、${careBefore ? `${CP.since_year}年からの` : ""}介護の給付、年金の受給権、保育所の公定価格、出産育児一時金は、現在の水準のままである。児童手当は、各年の制度で計算した。${careBefore ? `${CP.since_year - 1}年までの介護の給付は、計上していない。` : ""}${tableText}`);
      } else {
        L.push(`受け取りの側は、児童手当${careBefore ? `と、${CP.since_year - 1}年までの介護の給付(計上していない)` : ""}を除いて、現在の給付の水準のままである。${tableText}`);
      }
      if (ey.pensionIncome || ey.carePremium || ey.lateElderly || ey.nhiBeforeLateElderly) {
        L.push(`年金にかかる税の公的年金等控除、介護保険料(65歳以上)、後期高齢者医療の保険料は、過去の年にも現在の規則を使った(<a href="method.html#sec-8-6">計算方法の8.6</a>)。介護保険料(65歳以上)は${CP.since_year}年からの年に計上した。`
          + (ey.nhiBeforeLateElderly ? `${LE.since_year - 1}年までの75歳以上の年(${ey.nhiBeforeLateElderly}年分)は、後期高齢者医療の保険料の代わりに、国民健康保険の保険料を計算した。` : ""));
      }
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
    if (res.history && res.history.receipts) {
      // 受け取った額を各年の値にした場合: 各年度の全国平均の額に、その年度の場所の指数をかける
      L.push(used.length > 1
        ? `自治体の個人に切り分けられない支出は、各年度の全国平均の額に、その年に住んでいた場所の、その年度の指数をかけた。${used.map((p) => `${p.text}は${esc(p.name)}(現在の指数は全国平均の${p.index.toFixed(2)}倍)`).join("、")}。`
        : `自治体の個人に切り分けられない支出は、各年度の全国平均の額に、その年度の${esc(used[0].name)}の指数をかけた(現在の指数は全国平均の${used[0].index.toFixed(2)}倍)。`);
    } else {
      L.push(used.length > 1
        ? `自治体の個人に切り分けられない支出は、その年に住んでいた場所の1人当たりの額を使った。${used.map((p) => `${p.text}は${esc(p.name)}(全国平均の${p.index.toFixed(2)}倍)`).join("、")}。`
        : `自治体の個人に切り分けられない支出は、全期間に${esc(used[0].name)}の1人当たりの額を使った。`);
    }
    if (withRoad.length) {
      L.push(`住所から道路の長さを割り出した期間(${withRoad.map((p) => p.text).join("、")})は、個人に切り分けられない支出に入っている平均の道路の費用を引き、割り出した長さの費用を足した。`
        + (withRoad.length < used.length ? "それ以外の期間は、平均の道路の費用のままである。" : ""));
    }
    if (root.NC_SCHOOL && used.some((p) => p.muni)) {
      L.push(`公立の小学校と中学校の経費は、その年に住んでいた市区町村の児童生徒1人当たりの額(${root.NC_SCHOOL.year}年度)を使った。市区町村を選んでいない期間は全国平均を使った。`);
    }
    if (!input.filed) L.push("所得を申告していないので、所得税、住民税、個人事業税、社会保険料を0とした。"
      + (res.kind !== "self" && res.everWorked ? "勤めていた期間は、社会保険に加入していないとみなし、会社負担の社会保険料も0とした。寄与は、額面の給与から計算した。" : "")
      + (input.pension || res.age >= NH.not_working_with_income_ages[0] ? "年金にかかる税、介護保険料(65歳以上)、後期高齢者医療の保険料、働いていない年の国民健康保険も0とした。" : ""));
    if (res.kind === "self") L.push("付加価値の全額を事業の所得として、税と保険料を計算した。国民健康保険は横浜市の料率を使った。"
      + (ey.pensionIncome ? "年金を受けている年は、事業の所得に、公的年金等の雑所得(年金の受給額 − 公的年金等控除)を足した額を所得とした。" : ""));
    // 年金にかかる税、高齢の年の保険料。当てはまる人にだけ出す
    if (ey.pensionIncome) {
      const pn = el.pension;
      L.push(`年金の受給額の全額を、税がかかる公的年金等として扱った。受給額から公的年金等控除(年金の受給額から引ける額)を引いた額を所得に入れて、所得税、住民税、保険料を計算した(${ey.pensionIncome}年分)。`
        + (pn ? `直近1年は、受給額${yenText(pn.revenue)} − 公的年金等控除${yenText(pn.deduction)} = ${yenText(pn.income)}。` : "")
        + "遺族年金と障害年金は区別していない。");
    }
    if (ey.carePremium || ey.lateElderly) {
      L.push([ey.carePremium ? `65歳以上の年の介護保険料(${ey.carePremium}年分)は、全国平均の基準額(月額${yenText(CP.base_monthly_yen)})に、所得で決まる段階の割合をかけた` : "",
        ey.lateElderly ? `${LE.min_age}歳以上の年の後期高齢者医療の保険料(${ey.lateElderly}年分)は、全国平均の保険料率で計算した` : ""].filter(Boolean).join("。")
        + "。段階と、保険料の軽減は、本人1人の世帯として判定した。実際の額は、住んでいる市区町村や都道府県、同じ世帯の人の所得で変わる。");
    }
    if (ey.nhiNotWorking) {
      L.push(`働いていない年のうち、${NH.not_working_ages[0]}〜${NH.not_working_ages[1]}歳の年と、${NH.not_working_with_income_ages[0]}〜${NH.not_working_with_income_ages[1]}歳で所得がある年(合わせて${ey.nhiNotWorking}年分)に、国民健康保険の保険料を、横浜市の料率で計上した。家族の健康保険に入っている場合(保険料は0円)は区別していない。`);
    }
    if (ey.premiumsInput) {
      L.push(`「支払っている社会保険料」に入力した額を、働くのをやめた後の20歳以上の年(${ey.premiumsInput}年分)に計上した。その年には、国民健康保険、介護保険料(65歳以上)、後期高齢者医療の保険料を、式で計算していない。`);
    } else if (input.work === "none" && res.byAge.some((r) => r.age >= 20 && r.age < NH.not_working_with_income_ages[0] && !(r.base > 0))) {
      // 20〜59歳に、働いていない年がある人にだけ出す
      L.push(`${NH.not_working_with_income_ages[0] - 1}歳以下の働いていない年には、国民年金と国民健康保険の保険料を計上していない。「支払っている社会保険料」に額を入れると、その額を計上する。`);
    }
    if (res.consumption) {
      const cs = res.consumption, u = cs.latest, CS = root.NC_CONSUMPTION;
      const now = !u ? "直近1年は、手取りがないので、消費税を計上していない。"
        : u.kind === "income" ? `直近1年の消費の割合は${pct(u.propensity)}(${res.kind === "self" ? "付加価値" : "年収"}${u.withPension ? "と年金の合計" : ""}${manText(u.xMan * 10000)}の位置の値)、消費の額は${manText(u.spending)}。`
          : u.kind === "retired" ? `直近1年の消費の割合は${pct(u.propensity)}(世帯主が65歳以上の無職世帯の値)、消費の額は${manText(u.spending)}。`
            : `直近1年の消費の割合は${pct(u.propensity)}、消費の額は${manText(u.spending)}。`;
      L.push(cs.mode === "income"
        ? `消費税は、手取りに${term("shohiwariai", "消費の割合")}をかけた額から計算した。消費の割合は、家計調査(${cs.year}年)の、世帯主の収入の階級ごとの値を、各年の年収(今の賃金の水準の額${res.kind === "self" ? "。自営業は付加価値" : ""})の位置に当てた。働いていて年金も受け取っている年は、年収と年金の合計の位置に当てた。給与がなく年金を受け取っている年は、世帯主が65歳以上の無職世帯の値(${pct(cs.base * CS.retired[CS.rule.retired].ratio)})を使った。給与も年金もない年は、全員同じ値(${pct(cs.base)})を使った。${now}`
        : `消費税は、手取りに${term("shohiwariai", "消費の割合")}をかけた額から計算した。消費の割合は、全員に同じ値(${pct(cs.base)})を使った。${now}`);
    }
    if (res.funding) {
      const fd = res.funding;
      L.push(`受け取った額の財源は、各年に受け取った額を、その年の年度の公的部門の支出の財源の割合(${fd.sharesFirst}〜${fd.sharesLast}年度)で分けて、足した。`
        + (fd.yearsBefore ? `${fd.sharesFirst - 1}年以前の年(${fd.yearsBefore}年分)は${fd.sharesFirst}年度の割合を使った。` : "") + `${D.year}年は${fd.sharesLast}年度の割合を使った。`);
    }
    L.push(res.medical.ratio === 1
      ? `医療の給付は、各年齢の1人当たりの平均額(${D.medical.year}年度)。本人が実際に使った額ではない。`
      : `医療の給付は、各年齢の1人当たりの平均額(${D.medical.year}年度)の${ratioText(res.medical.ratio)}とした(入力値)。全期間に同じ割合を使った。${other}と、子どもの分には、平均額を使った。`);
    const cb = res.elderly.careBenefit;
    if (cb.total) {
      L.push(`介護の給付は、${D.care.min_age}歳からの各年に、その年齢の人口1人当たりの額(${D.care.year}年度)を計上した(累計${man(cb.total)}、直近1年${yenText(cb.latest)})。介護を受けていない人も含めた平均の額で、本人が実際に受けた額ではない。医療費の割合の入力は使っていない。`);
    }
    if (peerRetired(res.age)) {
      const pi = NC.peerInput(input);
      L.push(`比較の相手は、本人と同じ生まれ年と最終学歴で、${pi.stopAge - 1}歳の年まで平均的な会社員として働き(やめる直前の年収${man(pi.lastIncome)})、${pi.pension.startAge}歳の年から平均的な厚生年金(${peerPension()})を受けている人として計算した。住んでいる場所は全国平均とした。年金にかかる税、国民健康保険、介護保険料(65歳以上)、後期高齢者医療の保険料は、本人と同じ式で計算した。`);
    }
    if (res.spouse) {
      const s = res.spouse;
      L.push(`配偶者を扶養していた年(本人が${s.fromAge}歳の年から${s.toAge}歳の年まで、${s.years}年分)について、配偶者の分(国と自治体の個人に切り分けられない支出の1人分、同じ年齢の平均の医療の給付)を計算した。${s.share ? `このうち${ratioText(s.share)}を、本人の受け取った額に入れた。` : "本人の受け取った額には入れていない。"}${s.deduction ? `扶養していた年の所得税と住民税は、配偶者控除を引いて計算した(減った税は、累計${man(s.deduction.incomeTax.total + s.deduction.residentTax.total)})。` : ""}`);
    }
    if (res.lifetime && res.lifetime.years) {
      const lf = res.lifetime;
      L.push(`これからの年の見込みは、${lf.fromAge}歳の年から${lf.lastAge}歳の年までを、現在の制度と現在の物価で計算し、各年の額に、生存の割合(${esc(lf.table)}。性別は${SEX_NAMES[lf.sex]})をかけて足した。仕事: ${lifeWorkText(res)}。年金: ${lifePensionText(lf)}。`);
    }
    if (res.excise) {
      // 入力した項目ごとに、計上した年齢の範囲を書く。現在の年齢より後に始める入力は、計上した年がない
      const x = res.excise, a = x.annual, p = x.periods;
      const span = ([from, to]) => (to < from ? `${from}歳からの入力で、計上した年はない` : to === res.age ? `${from}歳から現在まで` : `${from}歳から${to}歳まで`);
      const used = [];
      if (a.cigarettes) used.push(`たばこ(年${Math.round(a.cigarettes).toLocaleString("ja-JP")}本)は${span(p.smoking)}`);
      if (a.liquorLitersTotal) used.push(`酒(年${a.liquorLitersTotal.toFixed(1)}リットル)は${span(p.drinking)}`);
      if (a.gasolineLiters || a.car) used.push(`${[a.gasolineLiters ? `ガソリン(年${Math.round(a.gasolineLiters).toLocaleString("ja-JP")}リットル)` : "", a.car ? "自動車" : ""].filter(Boolean).join("と")}は${span(p.driving)}`);
      L.push(`たばこ、酒、ガソリン、自動車にかかる税は、入力した現在の使い方が続いていたとして、${D.year}年の税額をかけた額を各年に計上した(${used.join("、")}。累計${man(x.total.total)}、直近1年${yenText(x.total.latest)})。`);
      L.push(`これらの税は、過去の年の制度を選んでも${D.year}年の額のままで、${other}と子どもの分には入れていない${a.car && a.car !== "kei" ? `。自動車重量税は、車両重量を${esc(a.assumedWeight)}と仮定した` : ""}。`);
    }
    return L;
  }

  // peer は比較の相手の計算結果。found は、住所から割り出した結果の配列。input.places と同じ並び(ない要素は null)。
  // opts.width は図の幅(px)。画面では、表示した後に、実際の幅で図を描き直す(redrawFigures)。
  function render(res, peer, input, found, opts) {
    const width = (opts && opts.width) || 340;
    const localNote = "自治体の支出の多くは国からの移転で賄われている。そのため自治体の収支は赤字に、国の収支は黒字に寄る。";
    const md = res.medical;
    const socialNote = md.ratio === 1 ? "" : `医療の給付は、同じ年齢の平均の${ratioText(md.ratio)}とした。平均の場合との差は累計${man(md.own.total - md.average.total, true)}、直近1年${man(md.own.latest - md.average.latest, true)}。`;
    const used = new Set(); // 内訳の表の中に出した、計算式の行
    const cards = [balanceCard(res, peer, "national", "", used), balanceCard(res, peer, "local", localNote, used),
      balanceCard(res, peer, "social", socialNote, used), workCard(res, peer, used)];
    const rest = res.steps.filter((x) => !used.has(x)); // どの項目にも出なかった式(あれば、計算の前提の欄に出す)
    const L = notes(res, input), children = childrenCard(res), common = commonCard(res), life = lifetimeCard(res, peer), spouse = spouseCard(res);
    // 並びの順: 要約、図、所属先ごと、これから、財源、行き先、仮定を変えた場合、子ども、配偶者、住所、前提
    const toc = [["sec-summary", "要約"], ["sec-figures", "図"], ["sec-ledgers", "所属先ごとの収支"], life && ["sec-lifetime", "これからの年の見込み"],
      res.funding && ["sec-funding", "受け取った額の財源"], ["sec-dest", "渡した額の行き先"], common && ["sec-common", "個人に切り分けられない支出の内訳"],
      ["sec-scenario", "仮定を変えた場合"], children && ["sec-children", "子ども"], spouse && ["sec-spouse", "配偶者"],
      ["sec-notes", "計算の前提"]].filter(Boolean);
    const places = usedPlaces(res).map((p) => placeCard(p.road, found && found[p.source], p.text)).join("");
    const byInput = [children && "子ども", spouse && "配偶者", places && "住所"].filter(Boolean);
    return `
      <nav class="toc" aria-label="結果の中の移動">${toc.map(([id, name]) => `<a href="#${id}">${name}</a>`).join("")}</nav>
      ${summaryCard(res, peer)}
      ${figureCards(res, width)}
      <h3 class="sub" id="sec-ledgers">所属先ごとの収支(現在まで)</h3>
      <p class="caption">国、自治体、社会保険、勤め先のそれぞれについて、${term("watashita", "渡した額")}、${term("uketori", "受け取り")}、${term("shushi", "収支")}と、その内訳を示す。${term("ruikei", "累計")}は0歳の年から現在の年まで、直近1年は${D.year}年の額。収支は「渡した額 − 受け取り」で、+は渡した額のほうが多く、−は受け取った額のほうが多い。公的な支出をどの欄に入れるかは、${term("saigo", "最後に支払った主体")}で決めている。</p>
      <div class="cards">${cards.join("")}</div>
      ${life}
      <h3 class="sub">受け取った額の財源と、渡した額の行き先</h3>
      <p class="caption">ここから下は、受け取った額がどの収入で賄われたかと、渡した額と受け取った額がどの分野の支出に当たるかを示す。</p>
      ${fundingCard(res, width)}
      ${destinationCard(res)}
      ${common}
      <h3 class="sub">${["仮定を変えた場合"].concat(byInput, ["計算の前提"]).join("、")}</h3>
      <p class="caption">ここから下は、選べる仮定を変えた場合の数字、${byInput.length ? "入力に応じて出る欄、" : ""}この結果に使った前提を示す。</p>
      ${scenarioCard(res, input)}
      ${children}
      ${spouse}
      ${places}
      <article class="card total" id="sec-notes">
        <h3>計算の前提</h3>
        <p class="caption">この欄は、この結果を出すのに使った期間、推計の方法、選んだ仮定を並べる。</p>
        <details data-k="notes/premise"><summary>前提の一覧(${L.length}件)</summary><ul class="plain">${L.map((x) => `<li>${x}</li>`).join("")}</ul></details>
        ${rest.length ? `<details data-k="notes/steps"><summary>そのほかの計算式(直近1年、${rest.length}件)</summary><div class="why-body"><ul>${rest.map(stepLine).join("")}</ul></div></details>` : ""}
      </article>`;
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

  // 過去の年収の1行(「何歳のとき」と「年収(万円)」の文字)を、計算に渡す点 { age, income(円) } にする。
  // 年齢か年収が空欄、数でない値、年収が負の値の行は null(計算に渡さない)。
  const incomePointOf = (ageText, incomeText) => {
    const a = parseFloat(ageText), v = parseFloat(incomeText);
    return Number.isFinite(a) && Number.isFinite(v) && v >= 0 ? { age: Math.round(a), income: Math.min(v, MAX_MAN_YEN) * 10000 } : null;
  };

  root.NCApp = { render, man, amount, parseChildren, medicalRatioOf, startAgeOf, incomePointOf, peerOf, MAX_MAN_YEN, MAX_QUANTITY, figureBars, figureAges, figureFunding, fundingByYear,
    lifetimeCard, spouseCard, lifeGroupSums, companySearch, companyBlock, companyReason, periodName };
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
    $("perCapitaIncome").textContent = `${D.allocation.work_income_year}年度は${yenText(D.allocation.work_income_per_capita)}`;
    $("peerPension").textContent = peerPension();
    // 公的部門の支出のうち、個人が払う税と保険料で賄われた割合
    // 消費の割合の、全員同じ値と、無職世帯の値
    const CS = root.NC_CONSUMPTION;
    $("consumptionBase").textContent = pct(D.public.consumption_propensity);
    $("consumptionYear").textContent = CS ? CS.year : D.public.consumption_propensity_year;
    $("consumptionRetired").textContent = CS ? pct(D.public.consumption_propensity * CS.retired[CS.rule.retired].ratio) : "値を読み込んでいない";
    const fund = D.allocation.funding, fundTotal = fund.items.reduce((t, f) => t + f.yen, 0);
    $("fundingShare").textContent = `${fund.year}年度は、支出の${pct(1 - fund.items.find((f) => f.key === "individual").yen / fundTotal)}`;
  }

  // ---------- 住んだ場所の行 ----------
  // 1行が1つの期間。行の中の部品は data-part の名前で取り出す。
  // 1行目は2か所に分けて置いている: 都道府県と市区町村は基本の入力(#place0)、住所は折りたたみの中(#place0extra)。
  // 2行目からは、折りたたみの中の #places に並ぶ。
  const placeRows = () => [$("place0")].concat(Array.from($("places").querySelectorAll(".place")));
  const part = (row, name) => row.querySelector(`[data-part="${name}"]`)
    || (row.id === "place0" ? $("place0extra").querySelector(`[data-part="${name}"]`) : null);
  // 押されたボタンがある行。1行目の住所の部品は #place0extra にあるので、1行目として扱う。
  const rowOfButton = (button) => { const el = button && button.closest(".place"); return el && el.id === "place0extra" ? $("place0") : el; };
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

  // ---------- 過去の年収の行 ----------
  // 1行が1つの年(年齢と、その年の年収)。行の中の部品は data-part の名前で取り出す。
  const incomeRows = () => Array.from($("incomeRows").querySelectorAll(".incomerow"));
  const rowPart = (row, name) => row.querySelector(`[data-part="${name}"]`);
  let incomeList = []; // 直近の readInput で計算に渡した行(input.incomeHistory と同じ並び)。各要素は { row, point }

  let placeList = []; // 直近の readInput で計算に渡した期間の一覧(input.places と同じ並び)

  // ---------- 勤め先の会社 ----------
  // 会社の一覧(site/company.json)は、会社を探す欄に初めて触れたときに読み込む。ページを開いたときには読み込まない。
  let companyStore = null;    // 読み込んだ一覧。読み込む前と、読み込めなかった場合は null
  let companyState = "idle";  // "idle"(読み込んでいない)、"loading"(読み込んでいる)、"ready"(読み込んだ)、"error"(読み込めなかった)
  function loadCompanies() {
    if (companyState === "loading" || companyState === "ready") return;
    companyState = "loading";
    fetch("company.json").then((r) => (r.ok ? r.json() : Promise.reject(new Error("読み込めなかった"))))
      .then((j) => {
        if (!j || !Array.isArray(j.keys) || !Array.isArray(j.rows)) throw new Error("形が違う");
        companyStore = j;
        companyState = "ready";
      })
      .catch(() => { companyStore = null; companyState = "error"; })
      .then(() => { showCompanyList(); update(); });
  }
  // 元データを更新した日(日本時間)
  const dateName = (iso) => {
    const t = Date.parse(iso);
    if (!Number.isFinite(t)) return "不明";
    const d = new Date(t + 9 * 3600 * 1000);
    return `${d.getUTCFullYear()}年${d.getUTCMonth() + 1}月${d.getUTCDate()}日`;
  };
  // 候補の一覧(20件まで)。文字を入れていない間と、一覧を読み込んでいない間は出さない
  const COMPANY_LIMIT = 20;
  function showCompanyList() {
    const box = $("companyList"), more = $("companyMore"), q = $("companyQuery").value;
    const found = companyState === "ready" ? companySearch(companyStore.rows, q, COMPANY_LIMIT) : { items: [], total: 0 };
    box.innerHTML = found.items.map((r) => `<li><button type="button" class="quiet" data-code="${esc(r[0])}">${esc(r[0])} ${esc(r[1])}</button></li>`).join("");
    box.hidden = !found.items.length;
    more.textContent = companyState !== "ready" || !searchKey(q) ? ""
      : !found.total ? "当てはまる会社がない。収録していない会社は選べない。"
      : found.total > found.items.length ? `当てはまる会社は${found.total}社。初めの${found.items.length}社を出している。文字を足すと、候補が減る。` : "";
  }
  // 会社を決める。code が空の文字なら、取り消す。証券コードは、画面に出さない欄(#companyCode)に入れる
  function chooseCompany(code) {
    const el = $("companyCode");
    el.value = code;
    $("companyQuery").value = "";
    showCompanyList();
    touched = true;
    el.dispatchEvent(new Event("input", { bubbles: true })); // 入力の欄が変わったときと同じ処理(計算と表示)をする
    (code ? $("companyClear") : $("companyQuery")).focus();
  }
  // 会社の欄の説明と、選んでいる会社の表示
  function showCompany(res) {
    const code = $("companyCode").value, c = res.company;
    const set = (el, text) => { if (el.textContent !== text) el.textContent = text; };
    set($("companyInfo"), companyState === "ready" ? `収録している会社は${companyStore.count}社。元データの更新日は${dateName(companyStore.updated)}。`
      : companyState === "loading" ? "会社の一覧を読み込んでいる。"
      : companyState === "error" ? "会社の一覧を読み込めなかったので、勤め先の寄与は、業種と規模の平均で計算している。"
      : "この欄に触れると、会社の一覧を読み込む。");
    $("companyChosen").hidden = !code;
    const row = code && companyStore ? companyStore.rows.find((r) => r[0] === code) : null;
    set($("companyName"), !code ? "" : row ? `${row[0]} ${row[1]}(${periodName(row[2])})` : `証券コード ${code}`);
    set($("companyStatus"), !code ? ""
      : res.kind !== "employee" ? "働き方が会社員でないので、会社の値は使わない。"
      : c && c.used ? `${BASIS_NAMES[c.basis]}の労働分配率 ${pct(c.laborShare)} を、${c.fromAge}歳の年から使っている。業種と規模の平均は ${pct(c.industryShare)}。`
      : c ? `${BASIS_NAMES[c.basis]}の労働分配率を計算できない(${companyReason(c)})。業種と規模の平均で計算している。`
      : companyState === "ready" ? "この証券コードは、収録している会社にない。業種と規模の平均で計算している。"
      : companyState === "error" ? "会社の一覧を読み込めなかったので、業種と規模の平均で計算している。"
      : "会社の一覧を読み込んでいる。");
  }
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
        history: $("history").value === "yes", spouseShare: parseFloat($("spouseShare").value) || 0, consumption: $("consumption").value,
        companyBasis: $("companyBasis").value },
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
    // 勤め先の会社(会社員だけ)。選んだ会社の証券コードと、その会社で働き始めた年齢(空欄なら渡さない)を渡す。
    // 会社の値は、読み込んだ一覧(site/company.json)から選んで渡す。読み込めていない間は渡さない(業種と規模の平均で計算する)。
    const companyCode = $("companyCode").value;
    if (work === "employee" && companyCode) {
      input.company = { code: companyCode };
      const from = blank("companyFrom");
      if (from != null) input.company.fromAge = Math.round(from);
      const row = companyStore && companyStore.rows.find((r) => r[0] === companyCode);
      if (row) input.companyData = NC.companyRow(companyStore, row);
    }
    if (work === "self") input.valueAdded = Math.max(0, yen("sales") - yen("purchases") - yen("expenses") - yen("depreciation"));
    if (work === "none") {
      if ($("stopAge").value !== "") input.stopAge = Math.round(num("stopAge"));
      input.lastIncome = yen("lastIncome");
      input.premiums = yen("premiums");
    }
    // 過去の年収(分かる年だけ)。年齢と年収の両方が入っている行だけを渡す。行がなければ、入力に足さない
    incomeList = incomeRows().map((row) => ({ row, point: incomePointOf(rowPart(row, "age").value, rowPart(row, "income").value) })).filter((x) => x.point);
    if (incomeList.length) input.incomeHistory = incomeList.map((x) => x.point);
    if (yen("pensionAnnual") > 0) input.pension = { annual: yen("pensionAnnual"), startAge: num("pensionStart") || 65 };
    // これからの年の見込み: 性別(生存の割合に使う)、仕事をやめる年齢、年金を受け取り始める年齢。空欄なら渡さない(初めの値で計算する)
    if ($("sex").value) input.sex = $("sex").value;
    const retire = blank("retireAge"), claim = blank("pensionAge");
    if (retire != null) input.retireAge = Math.round(retire);
    if (claim != null) input.pensionAge = Math.round(claim);
    // 配偶者: 扶養していた(している)場合に、本人が何歳から何歳までかを渡す。「何歳まで」が空欄なら、現在まで
    const spouseFrom = blank("spouseFrom"), spouseTo = blank("spouseTo");
    if ($("spouseDependent").checked && spouseFrom != null) {
      input.spouse = { dependent: true, fromAge: Math.round(spouseFrom) };
      if (spouseTo != null) input.spouse.toAge = Math.round(spouseTo);
    }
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
    const used = usedPlaces(res), last = used[used.length - 1], rows = placeRows();
    // 2件以上あるときは、1行目にも期間と「何歳から」を出す
    document.querySelector("form").classList.toggle("multi", rows.length > 1);
    $("placeLegend").textContent = rows.length > 1 ? "住んだ場所(1件目)" : "住んでいる場所";
    if (rows.length > 1) $("placesMore").open = true;
    rows.forEach((row, i) => {
      row.setAttribute("aria-label", `住んだ場所 ${i + 1}件目`);
      const k = placeList.findIndex((x) => x.row === row);
      const p = used.find((x) => x.source === k), from = fromAgeOf(row, i);
      const title = p ? p.text
        : from == null ? "「何歳から」を入れると、この行を計算に使う"
        : from > res.age ? `${from}歳から(現在の年齢の${res.age}歳より後なので、計算に使わない)`
        : `${from}歳から(同じ年齢から始まる行がほかにあるので、計算に使わない)`;
      const set = (el, text) => { if (el.textContent !== text) el.textContent = text; };
      set(part(row, "title"), title);
      if (i === 0) set($("place0period"), title);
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

  // 過去の年収の行ごとに、その行を計算に使ったかどうかを書く
  function showIncomeRows(res) {
    const ih = res.incomeHistory;
    incomeRows().forEach((row, i) => {
      row.setAttribute("aria-label", `過去の年収 ${i + 1}件目`);
      const k = incomeList.findIndex((x) => x.row === row);
      const used = ih && k >= 0 ? ih.used.find((p) => p.source === k) : null;
      const skipped = ih && k >= 0 ? ih.ignored.find((p) => p.source === k) : null;
      const text = used ? incomeUsedText(used, ih) : skipped ? incomeIgnoredText(skipped.reason, res) : "年齢と年収を入れると、この行を計算に使う。";
      const el = rowPart(row, "status");
      if (el.textContent !== text) el.textContent = text;
    });
  }

  // ---------- 結果の表示 ----------
  let figWidth = 340;        // 図の幅(px)。表示した後に、図を置く枠の幅を測って決める
  let shown = "";            // 直近に表示した結果の、入力の内容(同じ入力なら描き直さない)
  let current = null;        // 直近の計算結果(図の上に指やマウスを置いたときに使う)
  const opened = new Map();  // 結果の中の折りたたみと、内訳の項目を、開いているかどうか(名前 → 真偽)。入力を変えても保つ

  // 図を、置く枠の幅に合わせて描き直す
  function redrawFigures() {
    if (!current) return;
    // 図ごとに、置く枠の幅を測る。前に描いた幅と同じなら、描き直さない
    for (const el of $("result").querySelectorAll(".fig")) {
      const w = Math.floor(el.clientWidth);
      if (!w || Math.abs(w - Number(el.dataset.w || figWidth)) < 1) { if (w) el.dataset.w = w; continue; }
      el.dataset.w = w;
      el.innerHTML = el.dataset.fig === "bars" ? figureBars(current.res, w) : el.dataset.fig === "funding" ? figureFunding(w) : figureAges(current.res, w);
    }
    const first = $("result").querySelector(".fig");
    if (first && first.clientWidth) figWidth = Math.floor(first.clientWidth); // 次に結果を作るときの、初めの幅
  }
  // 内訳の項目の行を開く、閉じる
  function setItem(button, open) {
    button.setAttribute("aria-expanded", open ? "true" : "false");
    const detail = button.closest("tr").nextElementSibling;
    if (detail && detail.classList.contains("detail")) detail.hidden = !open;
  }
  // 覚えている開閉の状態を、描き直した結果に当てはめる
  function restoreOpened() {
    for (const el of $("result").querySelectorAll("details[data-k]")) if (opened.has(el.dataset.k)) el.open = opened.get(el.dataset.k);
    for (const el of $("result").querySelectorAll("button.why")) if (opened.get(el.dataset.k)) setItem(el, true);
  }
  // 図2と図3の上に指やマウスを置いた位置(年齢、年度)の数字を、図の下の行に出す
  function pointAge(e) {
    const svg = e.target.closest && e.target.closest("svg[data-chart]");
    if (!svg || !current) return;
    const box = svg.getBoundingClientRect(), scale = svg.viewBox.baseVal.width / box.width;
    const x = (e.clientX - box.left) * scale, n = Number(svg.dataset.n);
    const i = Math.max(0, Math.min(n - 1, Math.floor((x - Number(svg.dataset.left)) / Number(svg.dataset.step))));
    const cx = Number(svg.dataset.left) + (i + 0.5) * Number(svg.dataset.step);
    const out = svg.closest(".fig").parentNode.querySelector('.fig[data-fig="' + svg.closest(".fig").dataset.fig + '"] ~ [data-part="readout"]');
    if (svg.dataset.chart === "funding") {
      const mark = svg.querySelector(".mark");
      mark.setAttribute("x", cx - Number(svg.dataset.bw) / 2); mark.setAttribute("visibility", "visible");
      if (out) out.textContent = fundingReadout(i);
      return;
    }
    const cross = svg.querySelector(".cross");
    cross.setAttribute("x1", cx); cross.setAttribute("x2", cx); cross.setAttribute("visibility", "visible");
    if (out) out.textContent = ageReadout(current.res, i);
  }

  // 選べる仮定のそれぞれについて、選択肢ごとの公的部門の収支(累計)を、欄の下に書く
  function showEffects(res, input) {
    const withOption = (name, value) => (res.options[name] === value ? res
      : NC.compute(Object.assign({}, input, { options: Object.assign({}, res.options, { [name]: value }) }), { noLifetime: true }));
    // 選択肢ごとに1行。選んでいる行に「選択中」と書く
    const list = (id, name, read) => "今の入力での、公的部門の合計の収支(累計)" + Array.from($(id).options).map((o) => {
      const value = read(o.value), x = withOption(name, value);
      return `<br>「${esc(o.textContent)}」の場合: ${manText(x.publicBalance.total, true)}${res.options[name] === value ? "(選択中)" : ""}`;
    }).join("");
    $("fx-commonAlloc").innerHTML = list("commonAlloc", "commonAlloc", (v) => v);
    $("fx-childrenShare").innerHTML = res.children ? list("childrenShare", "childrenShare", (v) => parseFloat(v) || 0)
      : "子どもの生まれ年を入れていないので、どれを選んでも結果は変わらない。";
    $("fx-roadScope").innerHTML = res.places.some((p) => p.used && p.road) ? list("roadScope", "roadScope", (v) => v)
      : "住所から道路の長さを割り出していないので、どちらを選んでも結果は変わらない。";
    $("fx-pensionRights").innerHTML = input.pension ? "年金の受給額を入力しているので、どちらを選んでも結果は変わらない。"
      : list("pensionRights", "pensionRights", (v) => v === "yes");
    $("fx-history").innerHTML = list("history", "history", (v) => v === "yes");
    $("fx-consumption").innerHTML = root.NC_CONSUMPTION ? list("consumption", "consumption", (v) => v)
      : "年収の階級ごとの値を読み込んでいないので、どちらを選んでも、全員に同じ値を使う。";
    $("fx-spouseShare").innerHTML = res.spouse ? list("spouseShare", "spouseShare", (v) => parseFloat(v) || 0)
      : "配偶者を入力していないので、どれを選んでも結果は変わらない。";
    // 会社の値の出し方は、勤め先の寄与だけを変える。公的部門の収支は変わらない
    $("fx-companyBasis").innerHTML = !res.company ? "勤め先の会社を選んでいないので、どれを選んでも結果は変わらない。"
      : "今の入力での、勤め先の寄与(累計)。公的部門の収支は変わらない" + Array.from($("companyBasis").options).map((o) => {
        const x = withOption("companyBasis", o.value), c = x.company;
        return `<br>「${esc(o.textContent)}」の場合: ${manText(x.totals.work.paid.total)}(${c.used ? `${BASIS_NAMES[c.basis]}の労働分配率 ${pct(c.laborShare)}` : `${BASIS_NAMES[c.basis]}では計算できないので、業種と規模の平均 ${pct(c.industryShare)}`})${$("companyBasis").value === o.value ? "(選択中)" : ""}`;
      }).join("");
  }

  // くわしい入力の折りたたみの見出しに、初めの値から変えた欄があるかどうかを出す
  const initial = new Map(); // 欄 → 初めの値
  const valueOf = (el) => (el.type === "checkbox" ? String(el.checked) : el.value); // チェックの欄は、入っているかどうかを値とする
  function showChanged() {
    for (const box of document.querySelectorAll("form details[data-group]")) {
      const changed = box.dataset.group === "places"
        ? placeRows().length > 1 || placeRows().some((row) => part(row, "address").value.trim() !== "")
        : Array.from(box.querySelectorAll("input,select")).some((el) => initial.has(el) && initial.get(el) !== valueOf(el))
          || (box.dataset.group === "work" && incomeRows().length > 0);
      let mark = box.querySelector("summary .s-set");
      if (changed && !mark) {
        mark = document.createElement("span");
        mark.className = "s-set";
        mark.textContent = "入力あり";
        box.querySelector("summary .s-title").after(mark);
      } else if (!changed && mark) {
        mark.remove();
      }
    }
  }

  function update() {
    showFields();
    const input = readInput();
    const res = NC.compute(input), peer = peerOf(input, res);
    showPlaces(res);
    showIncomeRows(res);
    showCompany(res);
    // 会社を選んだ状態で、一覧をまだ読み込んでいない場合(入力を元に戻したときなど)は、読み込む
    if ($("companyCode").value && companyState === "idle") loadCompanies();
    current = { res };
    // 結果が前と同じなら、描き直さない(欄から出るときの change で描き直すと、そのとき押した行や折りたたみが反応しなくなる)
    const key = JSON.stringify([input, placeList.map((x) => (x.found ? [x.found.code, x.found.title] : null))]);
    if (key !== shown) {
      shown = key;
      $("result").innerHTML = render(res, peer, input, placeList.map((x) => x.found), { width: figWidth });
      redrawFigures();
      restoreOpened();
    }
    showEffects(res, input);
    showChanged();
    $("ageHint").textContent = `${D.year}年の年齢を${res.age}歳として、0歳の年から${res.age}歳の年までを計算する。`;
    const lf = res.lifetime, sp = res.spouse;
    $("lifeHint").textContent = !lf ? "" : !lf.years ? `現在の年齢(${res.age}歳)が${lf.lastAge}歳以上なので、これからの年は計算しない。`
      : `${lf.fromAge}歳の年から${lf.lastAge}歳の年までを計算する。仕事: ${lifeWorkText(res)}。年金: ${lifePensionText(lf)}。`;
    $("spouseHint").textContent = sp ? (sp.years ? `本人が${sp.fromAge}歳の年から${sp.toAge}歳の年${sp.toAge === res.age ? "(現在)" : ""}までの${sp.years}年分を、配偶者を扶養していた年として計算している。` : `本人が${sp.fromAge}歳の年からの入力で、現在までに当たる年がない。`)
      : $("spouseDependent").checked ? "「本人が何歳から」を入れると、計算に使う。" : "";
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

  // 過去の年収の行を足す。年齢と年収は空欄で始める。
  function addIncome() {
    const row = $("incomeTemplate").content.firstElementChild.cloneNode(true);
    $("incomeRows").appendChild(row);
    touched = true;
    update();
    rowPart(row, "age").focus();
  }

  // 過去の年収の行を消す。
  function removeIncome(row) {
    row.remove();
    touched = true;
    update();
    $("addIncome").focus();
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
    document.querySelector("fieldset.places").addEventListener("click", (e) => {
      const button = e.target.closest("button"), row = rowOfButton(button);
      if (!row) return;
      if (button.dataset.part === "lookup") lookupPlace(row);
      if (button.dataset.part === "remove") removePlace(row);
    });
    $("addIncome").addEventListener("click", addIncome);
    // 勤め先の会社: 欄に初めて触れたときに、一覧を読み込む。文字を入れると候補を出し、候補を押すと決まる
    // 読み込めなかった場合は、欄にもう一度入ったときに、読み込み直す
    $("companyQuery").addEventListener("focus", () => { if (companyState === "idle" || companyState === "error") loadCompanies(); showCompanyList(); });
    $("companyQuery").addEventListener("input", () => { if (companyState === "idle") loadCompanies(); showCompanyList(); });
    $("companyList").addEventListener("click", (e) => {
      const button = e.target.closest("button[data-code]");
      if (button) chooseCompany(button.dataset.code);
    });
    $("companyClear").addEventListener("click", () => chooseCompany(""));
    $("incomeRows").addEventListener("click", (e) => {
      const button = e.target.closest('button[data-part="remove"]');
      if (button) removeIncome(button.closest(".incomerow"));
    });
    $("dataYears").textContent =
      `国と自治体の支出は${D.public.years.sna_fiscal_year}年度、学校の経費と都道府県別の差は${D.public.years.local_detail_fiscal_year}年度、`
      + `労働分配率は${D.labor.years[0]}〜${D.labor.years[D.labor.years.length - 1]}年度の合算、賃金は${D.wage.year}年、医療費は${D.medical.year}年度、税率と保険料率は${D.year}年の値。`
      + `公的部門の支出の機能別の構成比は${D.allocation.functions_year}年度、人口1人当たりの仕事の所得は${D.allocation.work_income_year}年度、年金額は${D.year}年度の値。`;
    const gas = D.params.excise.gasoline;
    $("gasolineHint").textContent = `ガソリンの給油量が分からない場合の目安: 家計調査(2025年、二人以上の世帯)の平均は、1世帯当たり年${gas.household_average_liters_per_year}リットル。ガソリンの税は、車を持ち始めた年齢から計上する(車を持っていない場合も同じ)。自動車重量税は、排気量の区分ごとに仮定した車両重量で計算する。`;
    for (const el of document.querySelectorAll("form input, form select")) initial.set(el, valueOf(el));
    // 結果の中の操作: 内訳の項目を押すと計算式が開く。折りたたみの開閉を覚える。図2の上の指やマウスの位置を読む。
    const result = $("result");
    result.addEventListener("click", (e) => {
      if (e.target.closest("a")) return;
      const row = e.target.closest("tr.item"), button = row && row.querySelector("button.why");
      if (!button) return;
      const open = button.getAttribute("aria-expanded") !== "true";
      setItem(button, open);
      opened.set(button.dataset.k, open);
    });
    result.addEventListener("toggle", (e) => {
      if (e.target.dataset && e.target.dataset.k) opened.set(e.target.dataset.k, e.target.open);
    }, true);
    for (const ev of ["pointermove", "pointerdown"]) result.addEventListener(ev, pointAge);
    let timer = 0;
    root.addEventListener("resize", () => { clearTimeout(timer); timer = setTimeout(redrawFigures, 150); });
    update();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})(typeof window !== "undefined" ? window : globalThis);
