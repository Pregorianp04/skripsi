import sqlite3
import pandas as pd

# =====================================
# BUAT DATABASE SQLITE
# Jalankan script ini SEKALI SAJA
# untuk inisialisasi database.db
# =====================================

DB_PATH = "database.db"
CSV_URL = "https://drive.google.com/uc?id=1Ohn17wKVcz_0edNkbjFV_Z5ahuq8V6yr"

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# =====================================
# TABEL 1: laptops
# =====================================
cursor.execute("""
CREATE TABLE IF NOT EXISTS laptops (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    Product         TEXT,
    Price           REAL,
    Processor       TEXT,
    Processor_Group TEXT,
    RAM             TEXT,
    Storage_Type    TEXT,
    Storage_Size    REAL
)
""")

# =====================================
# TABEL 2: users (untuk login)
# =====================================
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL
)
""")

# =====================================
# TABEL 3: ratings (dari user yang login)
# =====================================
cursor.execute("""
CREATE TABLE IF NOT EXISTS ratings (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER,
    p1_accuracy     INTEGER,
    p2_usefulness   INTEGER,
    p3_transparency INTEGER,
    p4_ease_of_use  INTEGER,
    p5_information  INTEGER,
    p6_satisfaction INTEGER,
    p7_use_intention INTEGER,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (user_id) REFERENCES users(id)
)
""")

# =====================================
# IMPORT DATA LAPTOP DARI CSV
# =====================================
print("Mengunduh dataset...")
df = pd.read_csv(CSV_URL)

# Hapus data lama kalau ada
cursor.execute("DELETE FROM laptops")

# Insert semua baris
df.to_sql("laptops", conn, if_exists="append", index=False)

print(f"Berhasil import {len(df)} data laptop ke database.db")
print(f"Tabel: laptops, users, ratings")

conn.commit()
conn.close()