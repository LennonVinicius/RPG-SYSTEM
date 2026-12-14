import argparse
from pathlib import Path
from backend.core.backup import backup_database
from backend.core.config import Settings
from backend.core.database import upgrade_database


def main():
    parser = argparse.ArgumentParser(description="Bebox RPG local administration")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-db")
    backup = commands.add_parser("backup-db")
    backup.add_argument("destination", type=Path)
    args = parser.parse_args()
    settings = Settings.from_env()
    if args.command == "init-db":
        upgrade_database(settings)
        print("Database schema initialized.")
    else:
        backup_database(settings.database, args.destination)
        print("Database backup created.")


if __name__ == "__main__":
    main()
