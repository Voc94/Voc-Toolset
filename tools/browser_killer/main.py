import subprocess

BROWSER_PROCESSES = [
    "chrome.exe",
    "msedge.exe",
    "firefox.exe",
    "brave.exe",
    "opera.exe",
    "opera_browser.exe",
    "vivaldi.exe",
    "chromium.exe",
    "waterfox.exe",
]

def list_processes() -> str:
    """Return the text output of tasklist."""
    try:
        proc = subprocess.run(
            ["tasklist"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            shell=True
        )
        return proc.stdout.lower()
    except Exception:
        return ""

def kill_process(name: str):
    """Kill a Windows process by exact EXE name."""
    subprocess.run(
        ["taskkill", "/F", "/IM", name, "/T"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        shell=True
    )

def main():
    print("[Browser Killer] 🌙 Checking running browsers...\n")

    running = []
    tasklist_txt = list_processes()

    for exe in BROWSER_PROCESSES:
        if exe.lower() in tasklist_txt:
            running.append(exe)

    if not running:
        print("[Browser Killer] ⚠️ No supported browsers are running.")
        print("✨ Done.")
        return

    print(f"[Browser Killer] ✅ Found running browsers:")
    for exe in running:
        print(f"    • {exe}")

    print("\n[Browser Killer] 🔪 Terminating processes...\n")

    for exe in running:
        kill_process(exe)
        print(f"    ✅ Killed {exe}")

    print("\n✨ All browsers terminated.\n")

if __name__ == "__main__":
    main()
