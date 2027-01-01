fn main() {
    tauri_build::build();
    if std::env::var("TARGET").as_deref() == Ok("x86_64-pc-windows-gnu") {
        omit_duplicate_manifest();
    }
}

// Tauri already embeds its own manifest. Some MinGW GCC drivers also
// append default-manifest.o. Preserve the rest of this driver's endfiles.
fn omit_duplicate_manifest() {
    use std::{env, fs, path::PathBuf, process::Command};
    const DEFAULT: &str = "%{!shared:%:if-exists(default-manifest.o%s)}";
    let Some(driver) = env::var_os("RUSTC_LINKER") else { return };
    if !driver.to_string_lossy().to_ascii_lowercase().ends_with("gcc.exe") {
        return;
    }
    let output = Command::new(driver).arg("-dumpspecs").output().expect("read GCC specs");
    assert!(output.status.success(), "could not inspect GCC endfiles");
    let specs = String::from_utf8(output.stdout).expect("GCC specs encoding");
    let mut lines = specs.lines();
    if let Some(line) = lines.find(|l| *l == "*endfile:").and_then(|_| lines.next()) {
        if line.contains(DEFAULT) {
            let file = PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("tauri.specs");
            fs::write(&file, format!("*endfile:\n{}\n\n",line.replace(DEFAULT, "")))
                .expect("write local GCC specs");
            println!("cargo:rustc-link-arg=-specs={}",file.display());
        }
    }
}
