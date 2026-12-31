// 入力(JSON)を標準入力から読み、計算結果を JSON で出す。検算用。
require("../site/data.js");
require("../site/muni.js");
require("../site/school.js");
require("../site/history.js");
require("../site/receipts_history.js");
require("../site/lifetime.js");
// 検算で、制度の値(NC_DATA.params)の一部を入れ替える場合は、環境変数 NC_PARAMS_PATCH に JSON を渡す。
// まだ値を入れていない項目(配偶者控除の額の表)の計算を、仮の値で確かめるのに使う。
if (process.env.NC_PARAMS_PATCH) Object.assign(globalThis.NC_DATA.params, JSON.parse(process.env.NC_PARAMS_PATCH));
require("../site/calc.js");
let text = "";
process.stdin.on("data", (c) => (text += c));
process.stdin.on("end", () => {
  const input = JSON.parse(text);
  process.stdout.write(JSON.stringify(globalThis.NC.compute(input)));
});
