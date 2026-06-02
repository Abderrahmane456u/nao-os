import sys
import os
import subprocess
import threading
import time

# Ensure UTF-8 output on Windows
os.environ.setdefault("PYTHONUTF8", "1")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Colors for terminal output
CYAN = "\033[96m"
MAGENTA = "\033[95m"
RESET = "\033[0m"
BOLD = "\033[1m"
GREEN = "\033[92m"
RED = "\033[91m"

def stream_output(process, prefix, color):
    """Reads stdout of a subprocess and prints with a colored prefix."""
    try:
        for line in iter(process.stdout.readline, ""):
            if not line:
                break
            clean_line = line.strip()
            if clean_line:
                print(f"{color}{prefix}{RESET} {clean_line}")
    except Exception as e:
        print(f"{color}{prefix}{RESET} Error reading log stream: {e}")

def main():
    print(f"\n{CYAN}{BOLD}============================================================{RESET}")
    print(f"{CYAN}{BOLD}  NAO-OS & ENVEE-AGENTS Unified Launcher{RESET}")
    print(f"{CYAN}{BOLD}============================================================{RESET}\n")

    # Define absolute paths
    nao_dir = r"c:\Users\LENONO\OneDrive\Bureau\assistant\nao-os"
    envee_dir = r"c:\Users\LENONO\envee-agents"

    # Command lines
    nao_cmd = [sys.executable, "dashboard/server.py"]
    envee_cmd = [sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

    print(f"  * Starting {CYAN}NAO-OS{RESET} on http://localhost:5000...")
    print(f"  * Starting {MAGENTA}Envee-Agents{RESET} on http://localhost:8000...")
    print(f"  * Press {RED}{BOLD}Ctrl+C{RESET} to stop both servers.\n")

    p_nao = None
    p_envee = None

    try:
        # Start NAO-OS
        p_nao = subprocess.Popen(
            nao_cmd,
            cwd=nao_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace"
        )

        # Start Envee-Agents
        p_envee = subprocess.Popen(
            envee_cmd,
            cwd=envee_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace"
        )

        # Launch background threads to stream output
        t_nao = threading.Thread(target=stream_output, args=(p_nao, "[NAO-OS]", CYAN), daemon=True)
        t_envee = threading.Thread(target=stream_output, args=(p_envee, "[ENVEE] ", MAGENTA), daemon=True)

        t_nao.start()
        t_envee.start()

        # Keep main thread alive
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print(f"\n\n  {RED}[Shutting down both servers...]{RESET}")
    finally:
        # Clean termination
        for p in (p_nao, p_envee):
            if p:
                try:
                    p.terminate()
                    p.wait(timeout=2)
                except Exception:
                    try:
                        p.kill()
                    except Exception:
                        pass
        print(f"  {GREEN}Shutdown complete. Both servers terminated cleanly.{RESET}\n")

if __name__ == "__main__":
    main()
