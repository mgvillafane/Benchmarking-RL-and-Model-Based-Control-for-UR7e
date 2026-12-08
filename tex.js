// stdin: JSON list of [tex, display]; stdout: JSON list of HTML
// \T{n}{...} marks a term: it becomes data-t="n", and site.js shows the terms in that order.
const katex = require("katex");
const opt = { throwOnError: true, output: "htmlAndMathml", trust: c => c.command === "\\htmlData", strict: c => c === "htmlExtension" ? "ignore" : "error" };
let s = ""; process.stdin.on("data", d => s += d).on("end", () => {
  process.stdout.write(JSON.stringify(JSON.parse(s).map(([t, d]) => katex.renderToString(t, { ...opt, displayMode: d, macros: { "\\T": "\\htmlData{t=#1}{#2}" } }))));
});
