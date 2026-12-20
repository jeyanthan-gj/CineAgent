"""
Initialize the CineAgent SQLite database (create all tables).

Usage:
    python init_db.py
"""
from backend.database import init_db


def main():
    init_db()
    print("Database initialized at data/cineagent.db")


if __name__ == "__main__":
    main()
