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
  process.stdout.write(JSON.stringify(globalThis.NC.compute(input)));
});
