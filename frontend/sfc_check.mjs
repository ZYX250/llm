import { readFileSync } from "fs";
import { createRequire } from "module";

const files = process.argv.slice(2);
const require = createRequire(files[0]); // 从第一个 .vue 文件位置向上解析 node_modules
const { parse, compileTemplate } = require("@vue/compiler-sfc");

let fail = 0;
for (const f of files) {
  const src = readFileSync(f, "utf8");
  const { descriptor, errors } = parse(src, { filename: f });
  if (errors && errors.length) {
    console.error("PARSE ERROR", f);
    errors.forEach((e) => console.error("  " + (e.message || e)));
    fail++;
    continue;
  }
  if (descriptor.template) {
    const r = compileTemplate({
      source: descriptor.template.content,
      filename: f,
      id: "x",
    });
    if (r.errors && r.errors.length) {
      console.error("TEMPLATE ERROR", f);
      r.errors.forEach((e) => console.error("  " + (e.message || e)));
      fail++;
      continue;
    }
  }
  console.log("SFC OK", f);
}
process.exit(fail ? 1 : 0);
