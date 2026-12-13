use prain::compile;

#[test]
fn roles_determine_operand_order() {
    let reordered = "sthapaya adhikarana answer karma (vyavakalaya karana 8 karma 50);\n\
                     darshaya karma answer;";
    let canonical = "sthapaya karma (vyavakalaya karma 50 karana 8) adhikarana answer;\n\
                     darshaya karma answer;";
    let rust = compile(reordered).unwrap();
    assert_eq!(rust, compile(canonical).unwrap());
    assert!(rust.contains("i64::wrapping_sub(50i64, 8i64)"));
}

#[test]
fn devanagari_and_ascii_emit_the_same_rust() {
    let devanagari = "स्थापय अधिकरण योग कर्म -९२२३३७२०३६८५४७७५८०८। दर्शय कर्म योग।";
    let ascii = "sthapaya adhikarana sum karma -9223372036854775808; darshaya karma sum;";
    assert_eq!(compile(devanagari).unwrap(), compile(ascii).unwrap());
}

#[test]
fn rejects_duplicate_roles_at_the_second_label() {
    let error = compile("# comment\r\nदर्शय कर्म (योजय कर्म १ कर्म २)।").unwrap_err();
    assert_eq!(error.to_string(), "2:25: expected role 'karana'");
}

#[test]
fn loop_assignments_can_update_outer_variables() {
    let rust = compile("sthapaya karma 0 adhikarana x;\n\
                        avartaya karma 3 { sthapaya karma (yojaya karma x karana 2) adhikarana x; }\n\
                        darshaya karma x;").unwrap();
    assert!(rust.contains("v0 = i64::wrapping_add(v0, 2i64);"));
    assert!(rust.contains("writeln!(out, \"{}\", v0)?;"));
}

#[test]
fn rejects_reading_a_loop_local_outside_its_block() {
    let error = compile(
        "avartaya karma 1 { sthapaya karma 42 adhikarana local; }\n\
                         darshaya karma local;",
    )
    .unwrap_err();
    assert_eq!(error.to_string(), "2:16: unknown variable 'local'");
}

#[test]
fn rejects_out_of_range_numbers_in_both_scripts() {
    for value in ["9223372036854775808", "-९२२३३७२०३६८५४७७५८०९"]
    {
        let error = compile(&format!("darshaya karma {value};")).unwrap_err();
        assert_eq!(
            error.to_string(),
            "1:16: integer is outside the signed 64-bit range"
        );
    }
}
