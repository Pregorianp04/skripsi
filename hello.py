from flask import Flask, render_template, request, redirect, url_for, session, flash
import pandas as pd
import numpy as np
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "laptoproc_secret_key_2024"

# =====================================
# SCORING
# =====================================

processor_score = {
    'Intel Pentium': 1, 'Intel Celeron': 1, 'Intel N4020': 1,
    'Intel N305': 2,
    'Intel Core i3': 3, 'AMD Ryzen 3': 3,
    'Intel Core i5': 4, 'AMD Ryzen 5': 4,
    'Intel Core i7': 5, 'AMD Ryzen 7': 5,
    'Intel Core i9': 6, 'AMD Ryzen 9': 6,
    'Intel Core Ultra 5': 7, 'Apple M1': 7,
    'Intel Core Ultra 7': 8, 'Apple M2': 8,
    'Intel Core Ultra 9': 9, 'Apple M3': 9,
    'Apple M4': 10, 'Apple M4 Pro': 10,
}

storage_score = {'HDD': 1, 'SSD': 2}

# =====================================
# LOAD & PREPARE DATASET DARI SQLITE
# =====================================

DB_PATH = "database.db"

conn = sqlite3.connect(DB_PATH)
df = pd.read_sql_query("SELECT * FROM laptops", conn)
conn.close()

df['C1'] = pd.to_numeric(df['Price'], errors='coerce')
df['C2'] = df['Processor_Group'].map(processor_score)
df['C3'] = df['RAM'].astype(str).str.extract(r'(\d+)')[0].astype(float)
df['C4'] = df['Storage_Type'].map(storage_score)
df['C5'] = pd.to_numeric(df['Storage_Size'], errors='coerce')
df = df.dropna(subset=['C1', 'C2', 'C3', 'C4', 'C5'])

C1_MIN = df['C1'].min()
C2_MAX = df['C2'].max()
C3_MAX = df['C3'].max()
C4_MAX = df['C4'].max()
C5_MAX = df['C5'].max()

# =====================================
# DROPDOWN DATA
# =====================================

processor_list     = sorted(df['Processor_Group'].dropna().unique())
storage_type_list  = sorted(df['Storage_Type'].dropna().unique())
ram_range_list     = ["4-8", "8-16", "16-32", "32+"]
storage_range_list = ["256-512", "512-1024", "1024+"]

RAM_MAP     = {"4-8": 8,   "8-16": 16,   "16-32": 32,  "32+": 64}
STORAGE_MAP = {"256-512": 512, "512-1024": 1024, "1024+": 2048}

W = np.array([0.28, 0.22, 0.17, 0.17, 0.16])

# =====================================
# HELPER DATABASE
# =====================================

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# =====================================
# FUNGSI SAW
# =====================================

def hitung_saw(data):
    d = data.copy()
    r1 = C1_MIN / d['C1']
    r2 = d['C2'] / C2_MAX
    r3 = d['C3'] / C3_MAX
    r4 = d['C4'] / C4_MAX
    r5 = d['C5'] / C5_MAX
    d['SAW_Score'] = W[0]*r1 + W[1]*r2 + W[2]*r3 + W[3]*r4 + W[4]*r5
    return d

# =====================================
# FUNGSI CBF
# =====================================

def hitung_cbf(data, user_prefs):
    d = data.copy()
    if not user_prefs:
        d['CBF_Score'] = 1.0
        return d
    max_map = {'C2': C2_MAX, 'C3': C3_MAX, 'C4': C4_MAX, 'C5': C5_MAX}
    squared_dist = np.zeros(len(d))
    for feat, user_val in user_prefs.items():
        item_norm = d[feat].values / max_map[feat]
        user_norm = user_val / max_map[feat]
        squared_dist += (item_norm - user_norm) ** 2
    distance = np.sqrt(squared_dist)
    d['CBF_Score'] = 1 / (1 + distance)
    return d

# =====================================
# FUNGSI REKOMENDASI
# =====================================

def recommend_laptop(processor=None, storage_type=None,
                     ram_range=None, storage_range=None, budget=None):
    data = df.copy()
    if budget:
        try:
            budget_val = int(float(budget))
            data = data[data['C1'] <= budget_val]
        except (ValueError, TypeError):
            pass
    if len(data) == 0:
        return []
    data = hitung_saw(data)
    user_prefs = {}
    if processor and processor in processor_score:
        user_prefs['C2'] = processor_score[processor]
    if ram_range and ram_range in RAM_MAP:
        user_prefs['C3'] = RAM_MAP[ram_range]
    if storage_type and storage_type in storage_score:
        user_prefs['C4'] = storage_score[storage_type]
    if storage_range and storage_range in STORAGE_MAP:
        user_prefs['C5'] = STORAGE_MAP[storage_range]
    data = hitung_cbf(data, user_prefs)
    data['Hybrid_Score'] = 0.6 * data['SAW_Score'] + 0.4 * data['CBF_Score']
    hasil = (
        data.sort_values('Hybrid_Score', ascending=False)
        .head(10).reset_index(drop=True)
    )
    hasil['Rank'] = hasil.index + 1
    return hasil.to_dict(orient='records')

# =====================================
# ROUTE UTAMA
# =====================================

@app.route("/", methods=["GET", "POST"])
def index():
    recommendations = []
    if request.method == "POST":
        recommendations = recommend_laptop(
            processor     = request.form.get("processor")     or None,
            storage_type  = request.form.get("storage_type")  or None,
            ram_range     = request.form.get("ram_range")     or None,
            storage_range = request.form.get("storage_range") or None,
            budget        = request.form.get("budget")        or None,
        )
    return render_template(
        "index.html",
        processor_list     = processor_list,
        storage_type_list  = storage_type_list,
        ram_range_list     = ram_range_list,
        storage_range_list = storage_range_list,
        recommendations    = recommendations,
        user               = session.get("username"),
    )

# =====================================
# ROUTE REGISTER
# =====================================

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if not username or not password:
            flash("Username dan password wajib diisi.", "error")
            return render_template("register.html")

        hashed = generate_password_hash(password, method='pbkdf2:sha256')
        try:
            conn = get_db()
            conn.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                         (username, hashed))
            conn.commit()
            conn.close()
            flash("Registrasi berhasil! Silakan login.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username sudah digunakan.", "error")
            return render_template("register.html")

    return render_template("register.html")

# =====================================
# ROUTE LOGIN
# =====================================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username = ?",
                            (username,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"]  = user["id"]
            session["username"] = user["username"]
            flash(f"Selamat datang, {username}!", "success")
            return redirect(url_for("index"))
        else:
            flash("Username atau password salah.", "error")

    return render_template("login.html")

# =====================================
# ROUTE LOGOUT
# =====================================

@app.route("/logout")
def logout():
    session.clear()
    flash("Kamu telah logout.", "info")
    return redirect(url_for("index"))

# =====================================
# MAIN
# =====================================

if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5001)