import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { performance } from "node:perf_hooks";

// Run the compiler actually bundled with Studio.
const page = await readFile(new URL("../target/prain-studio.html", import.meta.url), "utf8");
const compiler = JSON.parse(page.match(/id="studio-compiler"[^>]*>([\s\S]+?)<\/script>/)[1]);
const [compile, convert, scripts] = new Function(
  compiler + "\nreturn [p_compile, p_lipyantara, p_lipyah];",
)();

const operations = [
  ["yojaya", (a, b) => a + b],
  ["vyavakalaya", (a, b) => a - b],
  ["gunaya", (a, b) => a * b],
  ["vibhaja", (a, b) => a / b],
];
const signBit = 2n ** 63n;
const modulus = signBit * 2n;

// Reference arithmetic uses explicit modular reduction for signed 64-bit values.
function signed(value) {
  const remainder = value % modulus;
  if (remainder < -signBit) return remainder + modulus;
  if (remainder >= signBit) return remainder - modulus;
  return remainder;
}

let seed = 271828;
function random() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed;
}

function makeCase(index) {
  const [verb, calculate] = operations[index % operations.length];
  const edges = [-signBit, signBit - 1n, 0n, -1n, 1n];
  const start = index < 20
    ? edges[Math.floor(index / 4)]
    : signed((BigInt(random()) << 32n) + BigInt(random()));
  const operand = index < 20 ? -1n : BigInt((random() % 201) - 100) || 1n;
  const count = index < 20 ? 1 : (random() >>> 16) % 10 - 1;
  let expected = start;
  for (let i = 0; i < count; i++) expected = signed(calculate(expected, operand));

  const roles = Math.floor(index / 4) % 2
    ? `karana ${operand} karma x`
    : `karma x karana ${operand}`;
  const source = `sthapaya karma ${start} adhikarana x;
avartaya karma ${count} {
    sthapaya adhikarana x karma (${verb} ${roles});
}
darshaya karma x;`;
  return { source, expected };
}

const caseCount = 1000;
for (let index = 0; index < caseCount; index++) {
  const { source, expected } = makeCase(index);
  const reference = compile(source);
  for (const [script, [label]] of scripts.entries()) {
    const input = convert(source, script);
    const generated = compile(input);
    const context = `${label}, case ${index}\n${input}`;
    assert.deepEqual(generated, reference, context);
    const lines = [];
    new Function("print", generated[1])(value => lines.push(value));
    assert.deepEqual(lines, [expected], context);
  }
}
console.log(`${caseCount * scripts.length} runs matched the arithmetic reference and both code targets.`);

const invalidInputs = [
  ["darshaya karma (yojaya karma 1 karma 2);", /expected role 'karana'/],
  ["darshaya karma missing;", /unknown variable/],
  ["darshaya karma 9223372036854775808;", /64-bit range/],
  ["darshaya karma -9223372036854775809;", /64-bit range/],
  ["avartaya karma 2 { darshaya karma 1;", /close the repeat block/],
];
for (const [script, [label]] of scripts.entries()) {
  for (const [input, error] of invalidInputs) {
    assert.throws(() => compile(convert(input, script)), error, label);
  }
  const division = convert("darshaya karma (vibhaja karma 12 karana 0);", script);
  const execute = new Function("print", compile(division)[1]);
  assert.throws(() => execute(() => {}), /division by zero/, label);
}
console.log(`${invalidInputs.length * scripts.length} compile errors and ${scripts.length} runtime errors detected correctly.`);

const calculator = `sthapaya karma 12 adhikarana a;
sthapaya karma 3 adhikarana b;
darshaya karma (yojaya karma a karana b);
darshaya karma (vyavakalaya karma a karana b);
darshaya karma (gunaya karma a karana b);
darshaya karma (vibhaja karma a karana b);`;
const inputs = scripts.map(([label], script) => ({
  label, source: convert(calculator, script), timings: [],
}));

// Rotate the order each round. Only time the two-target compilation step.
const batchSize = 500;
const warmups = 2;
for (let round = -warmups; round < inputs.length; round++) {
  for (let index = 0; index < inputs.length; index++) {
    const item = inputs[(index + round + inputs.length) % inputs.length];
    const start = performance.now();
    for (let i = 0; i < batchSize; i++) compile(item.source);
    const microseconds = (performance.now() - start) * 1000 / batchSize;
    if (round >= 0) item.timings.push(microseconds);
  }
}
console.log("Calculator compilation in microseconds, median of 11 batches of 500 per script");
for (const { label, timings } of inputs) {
  timings.sort((a, b) => a - b);
  console.log(label.padEnd(12), timings[Math.floor(timings.length / 2)].toFixed(2));
}
