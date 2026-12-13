import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { readCompiler } from "../compiler/modules.mjs";

const read = path => readFile(new URL(path, import.meta.url), "utf8");
const [core, source, seed, stage, sample] = await Promise.all([
  read("../compiler/mula.prain"),
  readCompiler(),
  read("../compiler/seed.js"),
  read("../target/praini-compiler.js"),
  read("../examples/sum.prain"),
]);
const [compileCore, compile, convert, scripts] = new Function(
  stage + "\nreturn [p_compile_core, p_compile, p_lipyantara, p_lipyah];",
)();

function run(program) {
  const output = [];
  new Function("print", compile(program)[1])(value => output.push(String(value)));
  return output;
}

test("the shipped Praini compiler reproduces itself byte for byte", () => {
  assert.equal(compileCore(core), seed.replaceAll("\r\n", "\n"));
  assert.equal(compileCore(source), stage);
});

test("all writing systems produce identical Rust and preview code", () => {
  const program = [
    "# karma 12 and दर्शय are a comment",
    "sthapaya karma -1023456789 adhikarana uttara2;",
    "avartaya karma 2 {",
    "    sthapaya adhikarana uttara2 karma (yojaya karana 1 karma uttara2);",
    "}",
    "darshaya karma (vyavakalaya karana 3 karma uttara2);",
    "darshaya karma (gunaya karma 7 karana 6);",
    "darshaya karma (vibhaja karana 2 karma -7);",
  ].join("\n");
  const expected = compile(program);
  const executable = compile(program, "elf");
  for (const [index, [label]] of scripts.entries()) {
    const converted = convert(program, index);
    assert.equal(convert(converted, 0), program, label);
    assert.deepEqual(compile(converted), expected, label);
    assert.deepEqual(compile(converted, "elf"), executable, label);
    assert.deepEqual(run(converted), ["-1023456790", "42", "-3"], label);
    assert.throws(() => compile(convert("darshaya karma 9223372036854775808;", index)), /64-bit/, label);
  }
});

test("mixed scripts, native variable names, and decomposed diacritics work", () => {
  assert.deepEqual(run("स्थापय कर्म ২০ adhikaraṇa విలువ; દર્શય કર્મ (యోజయ కరణ ೨೨ कर्म విలువ);"), ["42"]);
  assert.deepEqual(run("darśaya karma (guṇaya karaṇa ६ karma ৭);".normalize("NFD")), ["42"]);
  assert.deepEqual(run("தர்ஶய கர்ம (குணய கர்ம ௭ கரண ௬);"), ["42"]);
  assert.deepEqual(run("দর্শয় কর্ম (গুণয় কর্ম ৭ করণ ৬);"), ["42"]);
  assert.deepEqual(run("darshaya karma -९২২૩੩୭௨౦೩൬८५४७७५८०८;"), ["-9223372036854775808"]);
  assert.throws(() => compile("# comment\r\nదర్శయ కర్మ ভুল;"), /2:12: unknown variable 'ভুল'/);
});

test("the self-compiled compiler runs Devanagari and ASCII programs", () => {
  assert.deepEqual(run(sample), ["5050"]);
  assert.deepEqual(run(
    "sthapaya karma 12 adhikarana a; sthapaya adhikarana b karma 3; " +
    "darshaya karma (yojaya karma a karana b); " +
    "darshaya karma (vyavakalaya karana b karma a); " +
    "darshaya karma (gunaya karma a karana b); " +
    "darshaya karma (vibhaja karana b karma a);",
  ), ["15", "9", "36", "4"]);
});

test("the self-compiled compiler diagnoses source and runtime errors", () => {
  assert.throws(() => compile("darshaya karma missing;"), /1:16: unknown variable 'missing'/);
  assert.throws(() => run("darshaya karma (vibhaja karma 2 karana 0);"), /division by zero/);
});
