#![cfg(all(target_os = "linux", target_arch = "x86_64"))]

use std::{fs, process::Command};

#[test]
fn linux_cli_builds_and_runs_machine_code_without_rustc() {
    let dir = std::env::temp_dir().join(format!("praini-test-{}", std::process::id()));
    fs::create_dir(&dir).unwrap();
    let source = dir.join("case.prain");
    let binary = dir.join("case");
    fs::write(
        &source,
        "\
        sthapaya karma 2 adhikarana n;
        avartaya karma n {
            sthapaya karma 0 adhikarana n;
            avartaya karma 2 {
                darshaya karma (vyavakalaya karana (gunaya karma 3 karana 4) karma 5);
            }
        }
        avartaya karma -1 { darshaya karma 99; }
        darshaya karma (yojaya karma 9223372036854775807 karana 1);
        darshaya karma (vibhaja karma -9223372036854775808 karana -1);
        darshaya karma (vibhaja karana 2 karma -7);
        दर्शय कर्म ०।
        darshaya karma (vibhaja karma 1 karana 0);
    ",
    )
    .unwrap();
    let built = Command::new(env!("CARGO_BIN_EXE_prain"))
        .env("RUSTC", dir.join("missing-rustc"))
        .arg(&source)
        .output()
        .unwrap();
    assert!(
        built.status.success(),
        "{}",
        String::from_utf8_lossy(&built.stderr)
    );
    let result = Command::new(&binary).output().unwrap();
    fs::remove_file(source).unwrap();
    fs::remove_file(binary).unwrap();
    fs::remove_dir(dir).unwrap();
    assert_eq!(result.status.code(), Some(1));
    assert_eq!(
        result.stdout,
        b"-7\n-7\n-7\n-7\n-9223372036854775808\n-9223372036854775808\n-3\n0\n"
    );
    assert_eq!(result.stderr, b"runtime error: division by zero\n");
}
