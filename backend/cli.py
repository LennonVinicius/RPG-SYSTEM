import argparse
from backend.core.config import Settings
from backend.core.database import upgrade_database


def main():
    parser = argparse.ArgumentParser(description="Bebox RPG local administration")
    parser.add_argument("command", choices=["init-db"])
    parser.parse_args()
    upgrade_database(Settings.from_env())
    print("Database schema initialized.")


if __name__ == "__main__":
    main()
