mod self_hosted;

use std::{error::Error, fmt};

#[derive(Debug)]
pub struct CompileError(String);

impl fmt::Display for CompileError {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        out.write_str(&self.0)
    }
}

impl Error for CompileError {}

/// Run the Praini-written compiler and return standalone Rust source.
pub fn compile(source: &str) -> Result<String, CompileError> {
    self_hosted::compile(source, "0").map_err(CompileError)
}

/// Run the Praini-written compiler and return browser-executable source.
pub fn compile_javascript(source: &str) -> Result<String, CompileError> {
    self_hosted::compile(source, "1").map_err(CompileError)
}

/// Generate an x86-64 Linux executable directly from the Praini syntax tree.
pub fn compile_elf(source: &str) -> Result<Vec<u8>, CompileError> {
    self_hosted::emit(source, "elf").map_err(CompileError)
}

/// Build the seed needed for the first self-compilation.
pub fn compiler_seed() -> Result<String, String> {
    self_hosted::seed()
}
