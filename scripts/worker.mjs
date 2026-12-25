import "./check-release.mjs";
import { cpSync, mkdirSync, readFileSync } from "node:fs";
const root = "node_modules/pdfjs-dist/";
const out =
  "public/pdfjs/" +
  JSON.parse(readFileSync(root + "package.json", "utf8")).version +
  "/";
mkdirSync(out, { recursive: true });
for (const path of [
  "legacy/build/pdf.worker.min.mjs",
  "cmaps",
  "standard_fonts",
  "wasm",
  "LICENSE",
]) {
  cpSync(root + path, out + path.split("/").pop(), { recursive: true });
}
cpSync("node_modules/@cantoo/pdf-lib/LICENSE.md", out + "pdf-lib-LICENSE.md");
