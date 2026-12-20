//! Desktop shell (phase 5, step 5). Starts the local API as a sidecar on a free 127.0.0.1 port,
//! waits until it answers, then opens the web UI it serves. The sidecar is stopped when the app exits.

use std::net::{TcpListener, TcpStream};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::{Manager, RunEvent, WebviewUrl, WebviewWindowBuilder};
use tauri_plugin_shell::{process::CommandChild, ShellExt};

/// The running API process, kept so it can be stopped on exit.
struct Sidecar(Mutex<Option<CommandChild>>);

fn free_port() -> std::io::Result<u16> {
    Ok(TcpListener::bind("127.0.0.1:0")?.local_addr()?.port())
}

fn wait_for_api(port: u16, timeout: Duration) -> bool {
    let deadline = Instant::now() + timeout;
    while Instant::now() < deadline {
        if TcpStream::connect(("127.0.0.1", port)).is_ok() {
            return true;
        }
        std::thread::sleep(Duration::from_millis(150));
    }
    false
}

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            let resources = app.path().resource_dir()?;
            let port = free_port()?;
            let (_events, child) = app
                .shell()
                .sidecar("urdf2dt-api")?
                .env("URDF2DT_ROOT", resources.to_string_lossy().to_string())
                .args([
                    "--port",
                    &port.to_string(),
                    "--web-dist",
                    &resources.join("web").to_string_lossy().to_string(),
                ])
                .spawn()?;
            app.manage(Sidecar(Mutex::new(Some(child))));

            if !wait_for_api(port, Duration::from_secs(30)) {
                return Err("The local URDF2DT API did not start within 30 seconds.".into());
            }
            let url = tauri::Url::parse(&format!("http://127.0.0.1:{port}/"))?;
            WebviewWindowBuilder::new(app, "main", WebviewUrl::External(url))
                .title("URDF2DT")
                .inner_size(1280.0, 800.0)
                .min_inner_size(1024.0, 700.0)
                .build()?;
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building the URDF2DT desktop app")
        .run(|app, event| {
            if let RunEvent::Exit = event {
                if let Some(state) = app.try_state::<Sidecar>() {
                    if let Ok(mut slot) = state.0.lock() {
                        if let Some(child) = slot.take() {
                            let _ = child.kill();
                        }
                    }
                }
            }
        });
}
