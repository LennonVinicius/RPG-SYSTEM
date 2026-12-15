"""Cross-platform developer commands. Run from any working directory."""
import argparse
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def run(*args):
    subprocess.run([str(PYTHON), *args], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description="Bebox RPG development")
    parser.add_argument("command", choices=["setup", "init-db", "test", "start", "backup-db", "restore-db"])
    parser.add_argument("destination", nargs="?")
    parser.add_argument("restored_destination", nargs="?")
    args = parser.parse_args()
    if args.restored_destination and args.command != "restore-db":
        parser.error("Unexpected second path")
    if args.command == "setup":
        if sys.version_info[:2] != (3, 13):
            parser.error("Use Python 3.13 to create the environment")
        if not PYTHON.exists():
            venv.EnvBuilder(with_pip=True).create(ENV)
        run("-m", "pip", "install", "-r", "requirements-dev.txt", "-c", "constraints-py313.txt")
        run("-m", "pip", "check")
        return
    if not PYTHON.exists():
        parser.error("Run scripts/dev.py setup first")
    if args.command == "init-db":
        run("-m", "backend.cli", "init-db")
    elif args.command == "test":
        run("-m", "pytest", "-q")
    elif args.command == "start":
        run("-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000")
    elif args.command == "restore-db":
        if not args.destination or not args.restored_destination:
            parser.error("Provide backup source and NEW restored destination")
        run("-m", "backend.cli", "restore-db", str(Path(args.destination).absolute()), str(Path(args.restored_destination).absolute()))
    else:
        if not args.destination:
            parser.error("Provide a backup destination")
        run("-m", "backend.cli", "backup-db", str(Path(args.destination).absolute()))


if __name__ == "__main__":
    main()
