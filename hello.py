from flask import Flask, render_template, request
import pandas as pd
import numpy as np

app = Flask(__name__)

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
# LOAD & PREPARE DATASET
# =====================================

url_dataset = "https://drive.google.com/uc?id=1Ohn17wKVcz_0edNkbjFV_Z5ahuq8V6yr"
df = pd.read_csv(url_dataset)

# Konversi ke nilai numerik kriteria
df['C1'] = pd.to_numeric(df['Price'], errors='coerce')
df['C2'] = df['Processor_Group'].map(processor_score)
df['C3'] = df['RAM'].astype(str).str.extract(r'(\d+)')[0].astype(float)
df['C4'] = df['Storage_Type'].map(storage_score)
df['C5'] = pd.to_numeric(df['Storage_Size'], errors='coerce')

# Hapus baris yang ada nilai kosong di kriteria
df = df.dropna(subset=['C1', 'C2', 'C3', 'C4', 'C5'])

# Simpan nilai referensi dari SELURUH dataset untuk normalisasi SAW
C1_MIN = df['C1'].min()
C2_MAX = df['C2'].max()
C3_MAX = df['C3'].max()
C4_MAX = df['C4'].max()
C5_MAX = df['C5'].max()

# =====================================
# DROPDOWN DATA
# =====================================

processor_list = sorted(df['Processor_Group'].dropna().unique())
storage_type_list = sorted(df['Storage_Type'].dropna().unique())
ram_range_list  = ["4-8", "8-16", "16-32", "32+"]
storage_range_list = ["256-512", "512-1024", "1024+"]

RAM_MAP     = {"4-8": 8,   "8-16": 16,   "16-32": 32,  "32+": 64}
STORAGE_MAP = {"256-512": 512, "512-1024": 1024, "1024+": 2048}

# =====================================
# BOBOT SAW (dari jurnal)
# C1 Harga   : 0.28 (cost)
# C2 Processor: 0.22 (benefit)
# C3 RAM      : 0.17 (benefit)
# C4 Stor.Type: 0.17 (benefit)
# C5 Stor.Size: 0.16 (benefit)
# =====================================

W = np.array([0.28, 0.22, 0.17, 0.17, 0.16])

# =====================================
# FUNGSI SAW — dihitung dinamis
# Normalisasi pakai referensi seluruh dataset
# agar perbandingan antar laptop tetap valid
# =====================================

def hitung_saw(data):
    d = data.copy()
    r1 = C1_MIN / d['C1']      # cost  : min/xij
    r2 = d['C2'] / C2_MAX      # benefit: xij/max
    r3 = d['C3'] / C3_MAX
    r4 = d['C4'] / C4_MAX
    r5 = d['C5'] / C5_MAX
    d['SAW_Score'] = W[0]*r1 + W[1]*r2 + W[2]*r3 + W[3]*r4 + W[4]*r5
    return d

# =====================================
# FUNGSI CBF — Euclidean distance
#
# Hanya fitur yang user pilih yang dihitung.
# Fitur yang tidak dipilih diabaikan sepenuhnya.
#
# CBF_Score = 1 / (1 + euclidean_distance)
# → laptop paling mirip preferensi user → skor mendekati 1
# → laptop jauh dari preferensi user    → skor mendekati 0
# =====================================

def hitung_cbf(data, user_prefs):
    d = data.copy()

    # Tidak ada preferensi yang dipilih → semua laptop skor netral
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

    # Hard filter: hanya budget (constraint nyata, bukan preferensi)
    if budget:
        try:
            budget_val = int(float(budget))
            data = data[data['C1'] <= budget_val]
        except (ValueError, TypeError):
            pass

    if len(data) == 0:
        return []

    # SAW — menilai performa objektif berdasarkan bobot kriteria
    data = hitung_saw(data)

    # User profile untuk CBF — hanya dari input yang diisi user
    # Fitur yang tidak diisi TIDAK dimasukkan ke perhitungan CBF
    # sehingga tidak mempengaruhi hasil ranking
    user_prefs = {}
    if processor and processor in processor_score:
        user_prefs['C2'] = processor_score[processor]
    if ram_range and ram_range in RAM_MAP:
        user_prefs['C3'] = RAM_MAP[ram_range]
    if storage_type and storage_type in storage_score:
        user_prefs['C4'] = storage_score[storage_type]
    if storage_range and storage_range in STORAGE_MAP:
        user_prefs['C5'] = STORAGE_MAP[storage_range]

    # CBF — mengukur kedekatan laptop dengan preferensi user
    data = hitung_cbf(data, user_prefs)

    # Hybrid Score: SAW 60% + CBF 40%
    data['Hybrid_Score'] = 0.6 * data['SAW_Score'] + 0.4 * data['CBF_Score']

    hasil = (
        data
        .sort_values('Hybrid_Score', ascending=False)
        .head(10)
        .reset_index(drop=True)
    )
    hasil['Rank'] = hasil.index + 1

    return hasil.to_dict(orient='records')

# =====================================
# ROUTE
# =====================================

@app.route("/", methods=["GET", "POST"])
def index():
    recommendations = []

    if request.method == "POST":
        recommendations = recommend_laptop(
            processor    = request.form.get("processor") or None,
            storage_type = request.form.get("storage_type") or None,
            ram_range    = request.form.get("ram_range") or None,
            storage_range= request.form.get("storage_range") or None,
            budget       = request.form.get("budget") or None,
        )

    return render_template(
        "index.html",
        processor_list     = processor_list,
        storage_type_list  = storage_type_list,
        ram_range_list     = ram_range_list,
        storage_range_list = storage_range_list,
        recommendations    = recommendations,
    )

if __name__ == "__main__":
    app.run(debug=True)