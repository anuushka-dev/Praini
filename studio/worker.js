self.onmessage = ({ data: { source } }) => {
  const start = performance.now();
  const lines = [];
  let rust = "";
  let error = "";
  let status = "Compiler unavailable";

  try {
    if (new TextEncoder().encode(source).length > 65536) {
      status = "Compile error";
      throw new Error("The editor accepts up to 64 KiB of UTF-8 source.");
    }

    status = "Compile error";
    const [generatedRust, program] = p_compile(source);
    rust = generatedRust;

    status = "Runtime error";
    // The compiler emits only fixed syntax, numbered bindings, and integer literals.
    new Function("print", program)(value => {
      if (lines.length >= 1000) throw new Error("Preview stopped at 1,000 output lines.");
      lines.push(String(value));
    });
    status = "Finished";
  } catch (failure) {
    error = failure.message;
  }

  self.postMessage({ lines, rust, error, status, elapsed: performance.now() - start });
};
