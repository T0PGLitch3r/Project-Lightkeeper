//! Puts app.manifest (the current look of buttons and lists, and real pixels on scaled screens) and the icon in the program.
use std::process::Command;

fn main() {
    println!("cargo:rerun-if-changed=app.manifest");
    println!("cargo:rerun-if-changed=assets/lightkeeper.ico");
    let here = std::env::var("CARGO_MANIFEST_DIR").unwrap();
    let out = std::env::var("OUT_DIR").unwrap();
    let icon = format!("1 ICON \"{here}/assets/lightkeeper.ico\"\n").replace('\\', "/");
    let rc = format!("{out}/app.rc");
    if std::env::var("CARGO_CFG_TARGET_ENV").unwrap() == "gnu" {
        // built on Linux, or with MinGW: windres makes both
        std::fs::write(&rc, format!("1 24 \"{here}/app.manifest\"\n{icon}")).unwrap();
        let done = Command::new("x86_64-w64-mingw32-windres").args([&rc, "-O", "coff", "-o", &format!("{out}/app.o")]).status();
        assert!(done.expect("windres is missing (mingw-w64)").success());
        println!("cargo:rustc-link-arg-bins={out}/app.o");
        return;
    }
    println!("cargo:rustc-link-arg-bins=/MANIFEST:EMBED");
    println!("cargo:rustc-link-arg-bins=/MANIFESTINPUT:{here}\\app.manifest");
    // The icon needs the resource compiler of LLVM or of the Windows SDK. Without one the program has no icon, and is the same otherwise.
    std::fs::write(&rc, icon).unwrap();
    let res = format!("{out}/app.res");
    let made = ["llvm-rc", "rc"].iter().any(|tool| Command::new(tool).args(["/FO", &res, &rc]).status().is_ok_and(|s| s.success()));
    if made {
        println!("cargo:rustc-link-arg-bins={res}");
    } else {
        println!("cargo:warning=no llvm-rc or rc on the path: lightkeeper.exe gets no icon");
    }
}
