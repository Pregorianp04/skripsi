from flask import Flask, render_template, request, redirect, url_for, session, flash
import pandas as pd
import numpy as np
import sqlite3
import json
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

# Ranking default (jika user tidak mengubah)
DEFAULT_RANKS = {'C1': 1, 'C2': 2, 'C3': 3, 'C4': 4, 'C5': 5}

# =====================================
# BARU: PRESET KATEGORI PENGGUNAAN
# =====================================
# Preset spesifikasi & prioritas per kategori disusun berdasarkan
# panduan pembelian dari media/vendor terpercaya:
#   - Gaming        : Intel, "How to Pick the Best Gaming Laptop"
#                     (Core i7/Ryzen 7 ke atas, RAM 16 GB, SSD)
#   - Office        : Microsoft Windows Laptop Buying Guide
#                     (RAM 16 GB & SSD 512 GB sebagai baseline produktivitas)
#   - Pendidikan    : Best Buy / Cornell student laptop guide
#                     (Core i5/Ryzen 5, RAM 8 GB, SSD 256-512 GB)
#   - Entertainment : Intel "Best Laptop for Video Editing" & Lenovo
#                     (Core i7/Ryzen 7, RAM 16 GB, SSD >= 512 GB)
#
# Struktur:
#   ranks : urutan prioritas kriteria SAW (1 = paling penting)
#   prefs : preferensi spesifikasi awal (mengisi form CBF)

KATEGORI_PRESETS = {
    'gaming': {
        'label': 'Gaming',
        'ranks': {'C1': 5, 'C2': 1, 'C3': 2, 'C4': 4, 'C5': 3},
        'prefs': {
            'processor': 'Intel Core i7',
            'ram_range': '16-32',
            'storage_type': 'SSD',
            'storage_range': '512-1024',
        },
    },
    'office': {
        'label': 'Office / Perkantoran',
        'ranks': {'C1': 1, 'C2': 3, 'C3': 2, 'C4': 4, 'C5': 5},
        'prefs': {
            'processor': 'Intel Core i5',
            'ram_range': '8-16',
            'storage_type': 'SSD',
            'storage_range': '256-512',
        },
    },
    'pendidikan': {
        'label': 'Pendidikan / Pelajar',
        'ranks': {'C1': 1, 'C2': 2, 'C3': 3, 'C4': 4, 'C5': 5},
        'prefs': {
            'processor': 'Intel Core i5',
            'ram_range': '4-8',
            'storage_type': 'SSD',
            'storage_range': '256-512',
        },
    },
    'entertainment': {
        'label': 'Entertainment / Multimedia',
        'ranks': {'C1': 4, 'C2': 1, 'C3': 2, 'C4': 5, 'C5': 3},
        'prefs': {
            'processor': 'Intel Core i7',
            'ram_range': '16-32',
            'storage_type': 'SSD',
            'storage_range': '512-1024',
        },
    },
}

# =====================================
# HELPER DATABASE
# =====================================

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# =====================================
# HITUNG BOBOT DARI RANKING USER
# =====================================

def hitung_bobot(ranks):
    n = 5
    denom = n * (n + 1) / 2  # = 15
    W = np.array([
        (n + 1 - ranks['C1']) / denom,
        (n + 1 - ranks['C2']) / denom,
        (n + 1 - ranks['C3']) / denom,
        (n + 1 - ranks['C4']) / denom,
        (n + 1 - ranks['C5']) / denom,
    ])
    return W

# =====================================
# FUNGSI SAW
# =====================================

def hitung_saw(data, W):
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
                     ram_range=None, storage_range=None, budget=None,
                     ranks=None, weights=None):
    """
    weights: list/array 5 nilai (sudah dinormalisasi, sum≈1) — prioritas dari slider.
             Jika None, gunakan ranks untuk hitung_bobot().
    """
    if weights is not None:
        W = np.array(weights, dtype=float)
        s = W.sum()
        if s > 0:
            W = W / s          # pastikan sum=1.000
        else:
            W = hitung_bobot(DEFAULT_RANKS)
    else:
        if ranks is None:
            ranks = DEFAULT_RANKS
        W = hitung_bobot(ranks)

    data = df.copy()
    if budget:
        try:
            budget_val = int(float(budget))
            data = data[data['C1'] <= budget_val]
        except (ValueError, TypeError):
            pass

    if len(data) == 0:
        return [], W

    data = hitung_saw(data, W)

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
    return hasil.to_dict(orient='records'), W

# =====================================
# ROUTE UTAMA
# =====================================

@app.route("/", methods=["GET", "POST"])
def index():
    recommendations = []
    bobot_display   = None
    bobot_slider_vals = None
    current_ranks   = DEFAULT_RANKS.copy()

    # Nilai form default (kosong) — diisi ulang setelah POST agar dropdown tidak reset
    form_values = {
        'processor'   : '',
        'ram_range'   : '',
        'storage_type': '',
        'storage_range': '',
        'budget'      : '',
        'kategori'    : '',   # BARU: kategori penggunaan yang dipilih
    }

    if request.method == "POST":
        # Simpan nilai filter yang dikirim user agar template bisa me-restore pilihan
        form_values = {
            'processor'    : request.form.get('processor',    ''),
            'ram_range'    : request.form.get('ram_range',    ''),
            'storage_type' : request.form.get('storage_type', ''),
            'storage_range': request.form.get('storage_range',''),
            'budget'       : request.form.get('budget',       ''),
            'kategori'     : request.form.get('kategori',     ''),  # BARU
        }

        # ── Cek apakah ada custom weights dari slider ──────────────────────
        raw_w = []
        has_custom_weights = False
        for i in range(1, 6):
            v_str = request.form.get(f'w_c{i}', '').strip()
            if v_str:
                has_custom_weights = True
            try:
                raw_w.append(max(0.001, float(v_str or 0)))
            except ValueError:
                raw_w.append(0.001)

        if has_custom_weights and sum(raw_w) > 0:
            # Mode slider: pakai custom weights, normalisasi
            total_raw = sum(raw_w)
            custom_weights = [v / total_raw for v in raw_w]

            recommendations, W = recommend_laptop(
                processor     = form_values['processor']     or None,
                storage_type  = form_values['storage_type']  or None,
                ram_range     = form_values['ram_range']     or None,
                storage_range = form_values['storage_range'] or None,
                budget        = form_values['budget']        or None,
                weights       = custom_weights,
            )
            bobot_slider_vals = {f'w_c{i+1}': max(1, int(round(raw_w[i]))) for i in range(5)}

        else:
            # Mode drag-and-drop priority cards: pakai ranks
            try:
                ranks = {
                    'C1': int(request.form.get("rank_c1", 1)),
                    'C2': int(request.form.get("rank_c2", 2)),
                    'C3': int(request.form.get("rank_c3", 3)),
                    'C4': int(request.form.get("rank_c4", 4)),
                    'C5': int(request.form.get("rank_c5", 5)),
                }
            except (ValueError, TypeError):
                ranks = DEFAULT_RANKS.copy()

            if len(set(ranks.values())) != 5:
                flash("Setiap kriteria harus memiliki urutan prioritas yang berbeda (1-5).", "error")
                return render_template(
                    "index.html",
                    processor_list     = processor_list,
                    storage_type_list  = storage_type_list,
                    ram_range_list     = ram_range_list,
                    storage_range_list = storage_range_list,
                    kategori_presets   = KATEGORI_PRESETS,
                    kategori_presets_json = json.dumps(KATEGORI_PRESETS),
                    recommendations    = [],
                    bobot_display      = None,
                    bobot_slider_vals  = None,
                    current_ranks      = ranks,
                    form_values        = form_values,
                    user               = session.get("username"),
                )

            current_ranks = ranks

            recommendations, W = recommend_laptop(
                processor     = form_values['processor']     or None,
                storage_type  = form_values['storage_type']  or None,
                ram_range     = form_values['ram_range']     or None,
                storage_range = form_values['storage_range'] or None,
                budget        = form_values['budget']        or None,
                ranks         = ranks,
            )
            # Derive slider values dari W yang dihitung (untuk init slider pertama kali)
            bobot_slider_vals = {f'w_c{i+1}': max(1, round(float(W[i]) * 100)) for i in range(5)}

        bobot_display = {
            'Harga'            : round(float(W[0]), 3),
            'Prosesor'         : round(float(W[1]), 3),
            'RAM'              : round(float(W[2]), 3),
            'Storage Type'     : round(float(W[3]), 3),
            'Kapasitas Storage': round(float(W[4]), 3),
        }

    return render_template(
        "index.html",
        processor_list     = processor_list,
        storage_type_list  = storage_type_list,
        ram_range_list     = ram_range_list,
        storage_range_list = storage_range_list,
        kategori_presets   = KATEGORI_PRESETS,
        kategori_presets_json = json.dumps(KATEGORI_PRESETS),
        recommendations    = recommendations,
        bobot_display      = bobot_display,
        bobot_slider_vals  = bobot_slider_vals if bobot_display else None,
        current_ranks      = current_ranks,
        form_values        = form_values,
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