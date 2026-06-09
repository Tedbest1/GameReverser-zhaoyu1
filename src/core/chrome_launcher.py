"""Auto-detect and launch Chrome with remote debugging enabled."""
import os
import sys
import platform
import subprocess
import tempfile
import time
import socket
from typing import Optional, Tuple


def find_chrome() -> Optional[str]:
    """Find Chrome executable on the system."""
    system = platform.system()

    if system == "Windows":
        candidates = []
        for env_var in ["PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"]:
            base = os.environ.get(env_var, "")
            if base:
                candidates.append(os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"))
        # Also check registry via where
        try:
            result = subprocess.run(["where", "chrome"], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                for line in result.stdout.strip().split("\n"):
                    if line.strip():
                        candidates.insert(0, line.strip())
        except Exception:
            pass
        for c in candidates:
            if os.path.isfile(c):
                return c

    elif system == "Darwin":
        candidates = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            os.path.expanduser("~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
        ]
        for c in candidates:
            if os.path.isfile(c):
                return c

    else:  # Linux
        candidates = [
            "/usr/bin/google-chrome",
            "/usr/bin/google-chrome-stable",
            "/usr/bin/chromium-browser",
            "/usr/bin/chromium",
            "/snap/bin/chromium",
        ]
        for c in candidates:
            if os.path.isfile(c):
                return c
        # Try which
        try:
            result = subprocess.run(["which", "google-chrome"], capture_output=True, text=True, timeout=5)
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
        except Exception:
            pass

    return None


def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def find_available_port(start: int = 9222, end: int = 9230) -> int:
    for port in range(start, end + 1):
        if not is_port_in_use(port):
            return port
    raise RuntimeError(f"No available port in range {start}-{end}")


def launch_chrome(
    chrome_path: Optional[str] = None,
    port: int = 9222,
    mobile: bool = True,
    url: str = "about:blank",
) -> Tuple[subprocess.Popen, int]:
    """Launch Chrome with remote debugging.

    Returns (process, actual_port).
    """
    if chrome_path is None:
        chrome_path = find_chrome()
    if chrome_path is None:
        raise FileNotFoundError(
            "Chrome not found. Please install Chrome or specify path with --chrome-path."
        )

    # Find an available port
    if is_port_in_use(port):
        port = find_available_port(port)

    # Create isolated user-data-dir
    user_data_dir = os.path.join(tempfile.gettempdir(), f"game_reverser_chrome_{port}")
    os.makedirs(user_data_dir, exist_ok=True)

    window_size = "430,932" if mobile else "1920,1080"

    args = [
        chrome_path,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={user_data_dir}",
        f"--window-size={window_size}",
        "--no-first-run",
        "--disable-default-apps",
        "--disable-extensions",
        "--disable-translate",
        "--disable-background-networking",
        url,
    ]

    if mobile:
        # mobile emulation via devtools is set after connecting via CDP
        pass

    proc = subprocess.Popen(
        args,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Wait for debugger port to be ready
    for _ in range(30):
        if is_port_in_use(port):
            return proc, port
        time.sleep(0.5)

    raise TimeoutError(f"Chrome did not open debugging port {port} within 15s")
