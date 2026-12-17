import sqlite3

DATABASE = "manufacturing.db"


def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables():

    conn = get_db_connection()

    # =========================
    # MACHINES TABLE
    # =========================
    conn.execute("""
        CREATE TABLE IF NOT EXISTS machines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            status TEXT NOT NULL,
            temperature REAL NOT NULL,
            vibration REAL NOT NULL,
            power REAL NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # =========================
    # MACHINE HISTORY TABLE
    # =========================
    conn.execute("""
        CREATE TABLE IF NOT EXISTS machine_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            machine_id INTEGER NOT NULL,
            temperature REAL NOT NULL,
            vibration REAL NOT NULL,
            power REAL NOT NULL DEFAULT 0,
            recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (machine_id)
                REFERENCES machines(id)
                ON DELETE CASCADE
        )
    """)

    conn.commit()
    conn.close()