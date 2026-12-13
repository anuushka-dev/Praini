import { mkdir, readFile, writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import { readCompiler } from "../compiler/modules.mjs";

const fromStudio = filename => new URL(filename, import.meta.url);
const seedFile = process.argv[2] ? resolve(process.argv[2]) : fromStudio(
  "../compiler/seed.js",
);
const [template, css, worker, app, example, seed, compilerSource] = await Promise.all([
  readFile(fromStudio("index.html"), "utf8"),
  readFile(fromStudio("styles.css"), "utf8"),
  readFile(fromStudio("worker.js"), "utf8"),
  readFile(fromStudio("app.js"), "utf8"),
  readFile(fromStudio("../examples/sum.prain"), "utf8"),
  readFile(seedFile, "utf8"),
  readCompiler(),
]);

const load = code => new Function(code + "\nreturn p_compile_core;")();
const bootstrap = load(seed);
const first = bootstrap(compilerSource);
const compiler = load(first)(compilerSource);
if (first !== compiler || load(compiler)(compilerSource) !== compiler) {
  throw new Error("The self-compiled Praini compiler disagrees with its seed.");
}
const jsonForScript = value => JSON.stringify(value).replaceAll("<", "\\u003c");

const html = template
  .replace("/* STUDIO_STYLES */", () => css)
  .replace("/* STUDIO_WORKER */", () => worker)
  .replace("/* STUDIO_APP */", () => app)
  .replace("STUDIO_EXAMPLE", () => jsonForScript(example))
  .replace("STUDIO_CORE_SOURCE", () => jsonForScript(compilerSource))
  .replace("STUDIO_COMPILER", () => jsonForScript(compiler));

await mkdir(fromStudio("../target/"), { recursive: true });
await Promise.all([
  writeFile(fromStudio("../target/praini-compiler.js"), compiler),
  writeFile(fromStudio("../target/prain-studio.html"), html),
]);
console.log("Praini compiled itself with identical output.");
console.log("Built target/praini-compiler.js and target/prain-studio.html");
