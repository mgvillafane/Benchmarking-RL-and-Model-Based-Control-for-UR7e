// stdin: JSON list of [tex, display]; stdout: JSON list of HTML
const katex = require("katex");
let s = ""; process.stdin.on("data", d => s += d).on("end", () => {
  process.stdout.write(JSON.stringify(JSON.parse(s).map(([t, d]) => katex.renderToString(t, { displayMode: d, throwOnError: true, output: "htmlAndMathml", strict: "error" }))));
});
