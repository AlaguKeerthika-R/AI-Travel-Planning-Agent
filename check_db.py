from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).resolve().parent / "users.db"

print("Database location:", DB_PATH)

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

cursor.execute("SELECT * FROM users")
print(cursor.fetchall())

cursor.execute("SELECT * FROM travel_history")
print(cursor.fetchall())

conn.close()