import argparse
from pathlib import Path
from backend.core.backup import backup_database, restore_database
from backend.core.config import Settings
from backend.core.database import upgrade_database


def main():
    parser = argparse.ArgumentParser(description="Bebox RPG local administration")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-db")
    backup = commands.add_parser("backup-db")
    backup.add_argument("destination", type=Path)
    restore = commands.add_parser("restore-db", help="Recover a trusted backup into a new database file")
    restore.add_argument("source", type=Path)
    restore.add_argument("destination", type=Path)
    args = parser.parse_args()
    settings = Settings.from_env()
    if args.command == "init-db":
        upgrade_database(settings)
        print("Database schema initialized.")
    elif args.command == "restore-db":
        restore_database(args.source, args.destination)
        print("Database recovered to a new file. Set BEBOX_DATABASE before starting; pair screens and operator again.")
    else:
        backup_database(settings.database, args.destination)
        print("Database backup created.")


if __name__ == "__main__":
    main()
