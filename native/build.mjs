// One-time bridge from the existing Praini seed to the first native ELF.
import { readFile, mkdir, writeFile, chmod } from "node:fs/promises";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const path = name => fileURLToPath(new URL("../" + name, import.meta.url));
const read = async name => (await readFile(path(name), "utf8")).replaceAll("\r\n", "\n");
const seed = new Function(await read("compiler/seed.js") + "\nreturn p_compile_core;")();

// Export Studio's canonical names and accepted aliases as native string tables.
const dictionary = new Function(seed(await read("compiler/lipi.prain")) + "\nreturn p_shabdah;")();
for (const [name, value] of [...dictionary]) dictionary.set(name.normalize("NFD"), value);
// Bucket by UTF-8 byte length. Each record is the word and one printable
// tag byte (A + token number). ASCII entries precede non-ASCII entries.
const buckets = [];
for (const [word, token] of dictionary) {
  const size = Buffer.byteLength(word);
  if (size < 5) throw Error("Update the minimum keyword length in native/pada.prain");
  while (buckets.length <= size) buckets.push("");
  const record = word + String.fromCharCode(65 + token);
  if (word.charCodeAt(0) < 128) buckets[size] = record + buckets[size];
  else buckets[size] += record;
}
const table = "nirdhara rupani = suchi(" + buckets.length + ");\n" +
  "rupani.sandhaya(" + buckets.map(s => JSON.stringify(s)).join(",") + ");";

const parts = await Promise.all([
  "compiler/bytes.prain", "compiler/elf.prain", "native/yantra.prain", "native/pada.prain",
  "native/mula.prain", "native/vakya.prain", "native/rvlink.prain", "native/rvelf.prain",
  "native/rv32i.prain", "native/pico2.prain", "native/praini.prain",
].map(read));
const source = [table, ...parts].join("\n");
const octets = Buffer.from(source).toString("latin1");
if (octets.length > 131072) throw Error("Native compiler source exceeds 128 KiB");
const compile = new Function("p_pathagraha", "p_phalalekha", "p_doshaya", "p_suchi", seed(octets));
let binary;
compile(() => octets, bytes => { binary = Buffer.from(bytes); },
  (line, message) => { throw Error(message + line + "  " + source.split("\n")[line - 1]); },
  (size, width = 8) => {
    if (!Number.isInteger(size) || size < 0 || size > 262144) throw Error("Invalid capacity");
    if (![1, 4, 8].includes(width)) throw Error("Invalid element width");
    return [];
  });
await mkdir(path("target"), { recursive: true });
await writeFile(path("target/praini.prain"), source);
await writeFile(path("target/praini"), binary);
await chmod(path("target/praini"), 0o755);
console.log("Bootstrapped target/praini (" + binary.length + " bytes) from target/praini.prain");

// The board kit can still build a restricted entry point that rejects
// non-Pico programs. Regular compilation uses the same Pico 2 emitter.
if (process.argv.includes("--pico2")) {
  const board = [table, ...parts.slice(0, -1), await read("native/pico2_only.prain")].join("\n");
  await writeFile(path("target/praini-pico2.prain"), board);
}

if (process.argv.includes("--check")) {
  const [tool, ...args] = process.platform === "win32"
    ? ["wsl.exe", "-d", "Ubuntu", "--exec", "python3"] : ["python3"];
  const run = (...params) => execFileSync(tool, [...args, "-B", ...params], {
    cwd: path("."), stdio: "inherit",
  });
  run("tests/native_bootstrap.py", ...(process.argv.includes("--external") ? ["--external"] : []));
  for (const name of ["gpio", "linked", "crystal"]) {
    run("native/sim.py", "examples/" + name + ".prain");
  }
}
