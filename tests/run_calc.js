// 入力(JSON)を標準入力から読み、計算結果を JSON で出す。検算用。
require("../site/data.js");
require("../site/muni.js");
require("../site/school.js");
require("../site/history.js");
require("../site/receipts_history.js");
require("../site/lifetime.js");
require("../site/consumption.js");
require("../site/calc.js");
let text = "";
process.stdin.on("data", (c) => (text += c));
process.stdin.on("end", () => {
  const input = JSON.parse(text);
  // 会社ごとの値の検算用。input.companySite = { header, row } は、site/company.json と同じ形の見出しと1行。
  // NC.companyRow で会社の値に直し、input.companyData に入れる。input.companyInternal が true の場合は、
  // input.companyData の代わりに、NC.compute の2つ目の引数({ company })で渡す。
  let internal;
  if (input.companySite) {
    const row = globalThis.NC.companyRow(input.companySite.header, input.companySite.row);
    delete input.companySite;
    if (input.companyInternal) internal = { company: row }; else input.companyData = row;
    delete input.companyInternal;
  }
  process.stdout.write(JSON.stringify(globalThis.NC.compute(input, internal)));
});
