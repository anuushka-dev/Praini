use std::{
    env, fs,
    io::{self, Write},
    path::{Path, PathBuf},
    process::{Command, ExitCode, Stdio},
};

const USAGE: &str = "Usage: prain <source.prain> [-o <executable>]
       prain --emit-elf <source.prain> -o <linux-x86_64-executable>
       prain --emit-rust <source.prain>
       prain --compiler-seed <output.js>";

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("{error}");
            ExitCode::FAILURE
        }
    }
}

fn run() -> Result<(), String> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    let (source, output, direct) = match args.as_slice() {
        [flag] if flag == "--help" || flag == "-h" => {
            println!("{USAGE}");
            return Ok(());
        }
        [flag, output] if flag == "--compiler-seed" => {
            return fs::write(output, prain::compiler_seed()?).map_err(|error| error.to_string());
        }
        [flag, source] if flag == "--emit-rust" => (Path::new(source), None, false),
        [flag, source, option, output] if flag == "--emit-elf" && option == "-o" => {
            (Path::new(source), Some(PathBuf::from(output)), true)
        }
        [source, flag, output] if flag == "-o" => {
            (Path::new(source), Some(PathBuf::from(output)), false)
        }
        [source] if !source.to_string_lossy().starts_with('-') => {
            let source = Path::new(source);
            let mut output = source.to_path_buf();
            output.set_extension(env::consts::EXE_EXTENSION);
            (source, Some(output), false)
        }
        _ => return Err(USAGE.into()),
    };

    let text =
        fs::read_to_string(source).map_err(|error| format!("{}: {error}", source.display()))?;
    let diagnostic = |error| format!("{}:{error}", source.display());
    if let Some(output) = output {
        if let Ok(existing) = output.canonicalize() {
            if source.canonicalize().is_ok_and(|path| path == existing) {
                return Err(format!(
                    "{}: output would overwrite the source file",
                    output.display()
                ));
            }
        }
        if direct || cfg!(all(target_os = "linux", target_arch = "x86_64")) {
            let binary = prain::compile_elf(&text).map_err(diagnostic)?;
            return write_executable(&output, &binary)
                .map_err(|error| format!("{}: {error}", output.display()));
        }
        build_native(&prain::compile(&text).map_err(diagnostic)?, &output)
    } else {
        let rust = prain::compile(&text).map_err(diagnostic)?;
        io::stdout()
            .lock()
            .write_all(rust.as_bytes())
            .map_err(|error| error.to_string())
    }
}

fn write_executable(output: &Path, binary: &[u8]) -> io::Result<()> {
    let temp = output.with_file_name(format!(".prain-{}.tmp", std::process::id()));
    let mut options = fs::OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o755);
    }
    let mut file = options.open(&temp)?;
    let written = file.write_all(binary);
    drop(file);
    let result = written.and_then(|()| fs::rename(&temp, output));
    if result.is_err() {
        let _ = fs::remove_file(&temp);
    }
    result
}

fn build_native(rust: &str, output: &Path) -> Result<(), String> {
    let rustc = env::var_os("RUSTC").unwrap_or_else(|| "rustc".into());
    let mut child = Command::new(&rustc)
        .args([
            "--crate-name",
            "prain_program",
            "--edition=2021",
            "-C",
            "opt-level=3",
            "-o",
        ])
        .arg(output)
        .arg("-")
        .stdin(Stdio::piped())
        .spawn()
        .map_err(|error| format!("could not start {}: {error}", Path::new(&rustc).display()))?;
    let written = child.stdin.take().unwrap().write_all(rust.as_bytes());
    let status = child
        .wait()
        .map_err(|error| format!("could not wait for rustc: {error}"))?;
    if !status.success() {
        return Err(format!("native build failed ({status})"));
    }
    written.map_err(|error| format!("could not send generated Rust to rustc: {error}"))
}
