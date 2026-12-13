const byId = id => document.getElementById(id);
const source = byId("source");
const output = byId("output");
const diagnostic = byId("diagnostic");
const rustCode = byId("rust-code");
const statusLabel = byId("status");
const runButton = byId("run");
const tabs = [...document.querySelectorAll('[role="tab"]')];
const exampleSources = {
  calculator: `sthapaya karma 12 adhikarana a;
sthapaya karma 3 adhikarana b;

darshaya karma (yojaya karma a karana b);
darshaya karma (vyavakalaya karma a karana b);
darshaya karma (gunaya karma a karana b);
darshaya karma (vibhaja karma a karana b);
`,
  sum: JSON.parse(byId("studio-example").textContent),
  roles: `# Named roles set operand order even when karana appears first.
sthapaya adhikarana answer karma (vyavakalaya karana 8 karma 50);
darshaya karma answer;
`,
};
const compiler = JSON.parse(byId("studio-compiler").textContent);
const workerUrl = URL.createObjectURL(new Blob(
  [compiler, "\n", byId("studio-worker").textContent], { type: "text/javascript" },
));
const [scripts, convert, compile, keywords] = new Function(
  compiler + "\nreturn [p_lipyah, p_lipyantara, p_compile, p_shabdah];",
)();
const scriptSelect = byId("script");
scripts.forEach(([name], index) => scriptSelect.add(new Option(name, index)));
byId("compiler-code").textContent = JSON.parse(byId("studio-compiler-source").textContent);

const emptyRust = "Run the preview to see the Rust translation.";
let activeRun;
let previewWorker;
let binaryUrl;
let executable;
let radix = 2;

function buildBinary() {
  const download = byId("download");
  const error = byId("binary-error");
  if (binaryUrl) URL.revokeObjectURL(binaryUrl);
  binaryUrl = undefined;
  executable = undefined;
  download.hidden = true;
  download.removeAttribute("href");
  error.hidden = true;
  byId("binary-scroll").scrollTop = 0;
  try {
    if (new TextEncoder().encode(source.value).length > 65536) {
      throw new Error("The editor accepts up to 64 KiB of UTF-8 source.");
    }
    const bytes = Uint8Array.from(compile(source.value, "elf"));
    const header = new DataView(bytes.buffer);
    const address = Number(header.getBigUint64(24, true));
    const offset = address - Number(header.getBigUint64(80, true));
    const code = bytes.subarray(offset, offset + 512);
    executable = { address, code };
    byId("binary-info").textContent = bytes.length + " bytes · ELF";
    byId("binary-detail").textContent = bytes.length - offset > code.length
      ? "First 512 bytes from entry" : "Entry 0x" + address.toString(16).toUpperCase();
    binaryUrl = URL.createObjectURL(new Blob([bytes], { type: "application/octet-stream" }));
    download.href = binaryUrl;
    download.hidden = false;
  } catch (failure) {
    byId("binary-info").textContent = "Build failed";
    byId("binary-detail").textContent = "Check the source location above";
    error.textContent = failure.message;
    error.hidden = false;
  }
  renderBytes();
}

function renderBytes() {
  const table = byId("binary-code");
  byId("byte-table").hidden = !executable;
  table.replaceChildren();
  if (!executable || byId("binary-panel").hidden) return;

  const { address, code } = executable;
  const binary = radix === 2;
  const perRow = binary ? 4 : 8;
  table.dataset.format = binary ? "binary" : "hex";
  byId("byte-heading").textContent = binary ? "Binary bytes" : "Hex bytes";
  const fragment = document.createDocumentFragment();
  for (let offset = 0; offset < code.length; offset += perRow) {
    const row = document.createElement("div");
    row.className = "byte-row";
    const location = document.createElement("span");
    location.className = "address";
    location.textContent = (address + offset).toString(16).toUpperCase().padStart(8, "0");
    const group = document.createElement("span");
    group.className = "byte-group";
    for (const byte of code.subarray(offset, offset + perRow)) {
      const cell = document.createElement("span");
      const hex = byte.toString(16).toUpperCase().padStart(2, "0");
      cell.textContent = binary ? byte.toString(2).padStart(8, "0") : hex;
      cell.title = "0x" + hex + " · " + byte + " decimal";
      group.append(cell);
    }
    row.append(location, group);
    fragment.append(row);
  }
  table.append(fragment);
}

for (const [id, base] of [["bits", 2], ["hex", 16]]) {
  byId(id).addEventListener("click", () => {
    if (radix === base) return;
    radix = base;
    byId("bits").setAttribute("aria-pressed", String(radix === 2));
    byId("hex").setAttribute("aria-pressed", String(radix === 16));
    byId("binary-scroll").scrollTop = 0;
    renderBytes();
  });
}

function syncScroll() {
  byId("numbers").style.transform = "translateY(-" + source.scrollTop + "px)";
  byId("highlight").style.transform =
    "translate(" + (-source.scrollLeft) + "px, " + (-source.scrollTop) + "px)";
}

function updateCursor() {
  const prefix = source.value.slice(0, source.selectionStart);
  const line = prefix.split("\n").length;
  const column = Array.from(prefix.slice(prefix.lastIndexOf("\n") + 1)).length + 1;
  byId("cursor-position").textContent = "Ln " + line + ", Col " + column;
}

// Keep the editable textarea and the colored text on the same baseline.
function highlight() {
  const fragment = document.createDocumentFragment();
  const tokens = /#[^\r\n\u2028\u2029]*|[\p{Alphabetic}_][\p{Alphabetic}\p{Mark}\p{Number}_\u200c\u200d]*|-?\p{Decimal_Number}+/gu;
  let end = 0;
  for (const match of source.value.matchAll(tokens)) {
    const word = match[0];
    const key = keywords.get(word.normalize());
    let color;
    if (word.startsWith("#")) color = "comment";
    else if (key) color = key < 5 ? "role" : "verb";
    else if (/^-?\p{Decimal_Number}/u.test(word)) color = "number";
    else continue;
    fragment.append(source.value.slice(end, match.index));
    const span = document.createElement("span");
    span.className = color;
    span.textContent = word;
    fragment.append(span);
    end = match.index + word.length;
  }
  fragment.append(source.value.slice(end) + "\n");
  byId("highlight").replaceChildren(fragment);
}

function updateEditor() {
  if (activeRun) stopRun("Preview stopped.", "ready");
  const lines = source.value.split("\n").length;
  byId("numbers").textContent = Array.from({ length: lines }, (_, index) => index + 1).join("\n");
  byId("line-count").textContent = lines + (lines === 1 ? " line" : " lines");
  highlight();
  updateCursor();
  syncScroll();
  buildBinary();
  rustCode.textContent = emptyRust;
  diagnostic.hidden = true;
  output.textContent = "Run preview to see the output of your edits.";
  output.classList.add("muted");
  showStatus("Edited", "ready");
}

function selectTab(tab) {
  for (const candidate of tabs) {
    const selected = candidate === tab;
    candidate.setAttribute("aria-selected", String(selected));
    candidate.tabIndex = selected ? 0 : -1;
    byId(candidate.getAttribute("aria-controls")).hidden = !selected;
  }
  if (tab === byId("binary-tab")) renderBytes();
}

function showStatus(message, state) {
  statusLabel.textContent = message;
  statusLabel.dataset.state = state;
}

function endRun() {
  clearTimeout(activeRun.timeout);
  activeRun = undefined;
  byId("run-label").textContent = "Run preview";
  delete runButton.dataset.running;
}

function stopRun(message, state) {
  previewWorker.terminate();
  previewWorker = undefined;
  endRun();
  output.textContent = message;
  showStatus(state === "error" ? "Time limit reached" : "Stopped", state);
}

function runSource() {
  previewWorker ??= new Worker(workerUrl);
  const worker = previewWorker;
  output.classList.remove("muted");
  output.textContent = "";
  byId("output-panel").scrollTop = 0;
  diagnostic.hidden = true;
  rustCode.textContent = emptyRust;
  showStatus("Running", "busy");
  byId("run-label").textContent = "Stop";
  runButton.dataset.running = "";

  const timeout = setTimeout(() => stopRun("The preview stopped after 3 seconds.", "error"), 3000);
  activeRun = { worker, timeout };
  worker.onmessage = ({ data }) => {
    if (activeRun?.worker !== worker) return;
    endRun();
    output.textContent = data.lines.join("\n") || (data.error ? "" : "No output.");
    diagnostic.hidden = !data.error;
    diagnostic.textContent = data.error;
    if (data.rust) rustCode.textContent = data.rust;
    showStatus(data.error ? data.status : `Preview complete · ${data.elapsed.toFixed(1)} ms`,
      data.error ? "error" : "success");
  };
  worker.onerror = () => {
    if (activeRun?.worker !== worker) return;
    worker.terminate();
    previewWorker = undefined;
    endRun();
    diagnostic.hidden = false;
    diagnostic.textContent = "The browser could not start the compiler worker.";
    showStatus("Compiler unavailable", "error");
  };
  worker.postMessage({ source: source.value });
}

function loadExample() {
  const name = byId("examples").value;
  source.value = exampleSources[name];
  source.setSelectionRange(0, 0);
  source.scrollTop = 0;
  source.scrollLeft = 0;
  scriptSelect.value = name === "sum" ? "2" : "0";
  selectTab(tabs[0]);
  updateEditor();
  runSource();
}

scriptSelect.addEventListener("change", () => {
  const hasPreview = statusLabel.dataset.state === "success";
  source.value = convert(source.value, Number(scriptSelect.value));
  source.setSelectionRange(0, 0);
  source.scrollTop = 0;
  source.scrollLeft = 0;
  updateEditor();
  if (hasPreview) runSource();
});

byId("examples").addEventListener("change", loadExample);
source.addEventListener("input", () => {
  scriptSelect.value = "";
  updateEditor();
});
source.addEventListener("scroll", syncScroll);
document.addEventListener("selectionchange", updateCursor);
byId("help").addEventListener("click", () => byId("guide").showModal());

runButton.addEventListener("click", () => {
  if (activeRun) stopRun("The preview was stopped.", "ready");
  else runSource();
});
document.addEventListener("keydown", event => {
  if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
    event.preventDefault();
    if (!activeRun) runSource();
  }
});
for (const tab of tabs) {
  tab.addEventListener("click", () => selectTab(tab));
  tab.addEventListener("keydown", event => {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    event.preventDefault();
    const direction = event.key === "ArrowRight" ? 1 : -1;
    const next = tabs[(tabs.indexOf(tab) + direction + tabs.length) % tabs.length];
    selectTab(next);
    next.focus();
  });
}

if (navigator.userAgent.includes("Mac")) {
  byId("shortcut").textContent = "⌘ ↵";
  byId("keys").textContent = "Cmd + Enter";
}
loadExample();
