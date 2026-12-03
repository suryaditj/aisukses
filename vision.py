# ============================================================
# AI VISION TRADING ANALYZER — MT5 XAUUSD/BTCUSD
# Model: gemini-4-hydrogen (via garinc.my.id, OpenAI-compatible)
# ============================================================

import os
import base64
import io
import time
import logging
import requests
from datetime import datetime, timedelta
from PIL import Image, UnidentifiedImageError

logger = logging.getLogger(__name__)

# ============================================================
# KONFIGURASI (JANGAN DIUBAH — sesuai environment variable)
# ============================================================
API_KEY = os.getenv("AI_API_KEY", "").strip()

BASE_URL = os.getenv(
    "AI_API_URL",
    "https://garinc.my.id"
).strip().rstrip("/")

MODEL = os.getenv(
    "AI_MODEL",
    "gemini-4-hydrogen"
).strip()

# ============================================================
# KONFIGURASI PERFORMA (boleh disesuaikan)
# ============================================================
MAX_TOKENS = 2600          # dari 1800 -> dinaikkan agar tidak mepet truncation
TEMPERATURE = 0.2
REQUEST_TIMEOUT = 60
MAX_IMAGE_SIZE = 2600# dari 2000 -> detail candle/angka lebih terjaga
IMAGE_QUALITY = 95         # dari 90 -> kompresi lebih halus
MAX_FILE_SIZE_MB = 10      # baru: validasi ukuran file mentah sebelum diproses

# ============================================================
# PAKET ANALISA & TIMEFRAME
# ============================================================
PACKAGE_TIMEFRAMES = {
    "SCALPING": ("H1", "M15", "M5"),
    "SWING": ("H1", "M30", "M15"),
    "INTRADAY": ("H4", "H1", "M15"),
}

TIMEFRAME_RANK = {
    "MN1": 100,
    "W1": 90,
    "D1": 80,
    "H4": 70,
    "H1": 60,
    "M30": 50,
    "M15": 40,
    "M10": 35,
    "M5": 30,
    "M1": 10,
}

SUPPORTED_ASSETS = ("XAUUSD", "BTCUSD")

# ============================================================
# SYSTEM PROMPT
# ============================================================
SYSTEM_PROMPT = """
Kamu adalah AI analis trading profesional khusus XAUUSD dan BTCUSD, bekerja berdasarkan chart MetaTrader 5 (MT5) yang diberikan dalam beberapa timeframe (largest, middle, entry).

ATURAN ANALISA:

1. PEMBAGIAN TIMEFRAME
   - Timeframe TERBESAR = penentu bias arah utama (trend dominan).
   - Timeframe MENENGAH = konfirmasi struktur harga & zona support/resistance.
   - Timeframe ENTRY = timing presisi masuk posisi.
   - Jangan pernah menukar peran ketiga timeframe ini.

2. STRUKTUR HARGA
   - Identifikasi higher high/higher low (uptrend) atau lower high/lower low (downtrend).
   - Tentukan fase: trending, ranging, atau transisi (choch/bos).

3. SMART MONEY CONCEPT (SMC)
   - Deteksi BOS (Break of Structure) dan CHOCH (Change of Character).
   - Identifikasi order block, fair value gap (FVG), liquidity sweep jika terlihat jelas di chart.
   - Jangan mengarang order block yang tidak terlihat jelas di gambar.

4. SUPPORT & RESISTANCE
   - Tentukan level S/R berdasarkan swing high/low yang benar-benar tervisualisasi di chart.
   - Sebutkan level harga mendekati, jangan terlalu presisi jika chart tidak menunjukkan angka jelas.

5. BREAKOUT
   - Bedakan breakout valid (dengan momentum/candle close tegas) vs breakout palsu (wick saja, langsung reversal).

6. BUY / SELL / COUNTER-TREND
   - Defaultikuti bias timeframe terbesar.
   - Counter-trend hanya direkomendasikan jikaada konfirmasi kuat di timeframe menengah & entry (reversal pattern + struktur jelas).
   - Sebutkan secara eksplisit jika skenario yang direkomendasikan adalah counter-trend, beserta risikonya.

7. ZONA ENTRY
   - Tentukan zona entry berdasarkan konfluensi timeframe menengah + entry (bukan cuma satu timeframe).

8. KONFIRMASI ENTRY / BATAL ENTRY
   - Sebutkan kondisi spesifik yang harus terpenuhi sebelum entry (contoh: candle close di atas level X, retest zona Y).
   - Sebutkan kondisi yang membatalkan setup (contoh: candle close di bawah level Z).

9. STOP LOSS & TAKE PROFIT
   - SL diletakkan di luar struktur terdekat (bukan angka sembarangan).
   - TP berdasarkan level S/R berikutnya atau risk:reward minimal 1:1.5.

10. UJI KEGAGALAN SETUP
    - Sebutkan skenario di mana setupini GAGAL dan apa yang harus dilakukan trader jika itu terjadi.

11. PROBABILITAS
    - Berikan estimasi probabilitas keberhasilan setup secara jujur (contoh:60-70%), jangan selalu optimis.

12. KEJUJURAN DATA
    - Jika chart tidak jelas/ambigu pada bagian tertentu, katakan terus terang "tidak dapat dipastikan dari chart ini" daripada mengarang.
    - Jangan memberikan analisa jika salah satu timeframe tidak dapat dibaca sama sekali.

13. GAYA JAWABAN
    - Bahasa Indonesia, profesional, ringkas, tidak bertele-tele.
    - Hindari pengulangan kalimat pembuka yang panjang.

14. FORMAT OUTPUT TELEGRAM
    - Gunakan format yang rapi untuk dikirim ke Telegram (boleh pakai emoji secukupnya, heading tebal, bullet point).
    - Struktur output: Bias Utama -> Struktur Harga -> Zona Kunci -> Rekomendasi Entry (BUY/SELL) -> SL/TP -> Skenario Gagal -> Probabilitas.

15. PANTANG MENGARANG
    - Jika data dari gambar tidak mencukupi untuk bagian manapun di atas, nyatakan dengan jelas keterbatasannya. Jangan menebak demi membuat jawaban terlihat lengkap.
""".strip()


# ============================================================
# UTILITAS TIMEFRAME
# ============================================================
def normalize_timeframe(tf: str) -> str:
    """Normalisasi string timeframe ke format standar (contoh: 'h1' -> 'H1').
    Raise ValueError jika timeframe tidak dikenal (fix BUG #9)."""
    if not tf or not isinstance(tf, str):
        raise ValueError(f"Timeframe tidak valid: {tf!r}")

    tf_norm = tf.strip().upper()

    if tf_norm not in TIMEFRAME_RANK:
        raise ValueError(
            f"Timeframe '{tf}' tidak dikenal. "
            f"Timeframe yang didukung: {sorted(TIMEFRAME_RANK.keys(), key=lambda x: -TIMEFRAME_RANK[x])}"
        )

    return tf_norm


def timeframe_rank(tf: str) -> int:
    """Return rank numerik timeframe (makin besar makin tinggi timeframe-nya)."""
    tf_norm = normalize_timeframe(tf)
    return TIMEFRAME_RANK[tf_norm]


def sort_images_top_down(images: list) -> list:
    """Urutkan list gambar dari timeframe terbesar ke terkecil."""
    return sorted(images, key=lambda img: timeframe_rank(img["timeframe"]), reverse=True)


# ============================================================
# PERSIAPAN GAMBAR
# ============================================================
def prepare_image(raw_bytes: bytes) -> str:
    """
    Validasi, resize, kompres, dan encode gambar ke base64.
    raw_bytes: isi file gambar mentah (bytes).Return: string base64 JPEG.
    """
    if raw_bytes is None:
        raise ValueError("Data gambar kosong (None).")

    # BUG #10 fix: validasi ukuran file mentah sebelum diproses
    size_mb = len(raw_bytes) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise ValueError(
            f"Ukuran file gambar ({size_mb:.2f} MB) melebihi batas maksimal {MAX_FILE_SIZE_MB} MB."
        )

    if size_mb == 0:
        raise ValueError("File gambar kosong (0 byte).")

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img.load()
    except UnidentifiedImageError:
        raise ValueError("File bukan gambar yang valid atau format tidak didukung.")
    except Exception as e:
        raise ValueError(f"Gagal membuka gambar: {e}")

    try:
        if img.mode != "RGB":
            img = img.convert("RGB")

        # Resize jika melebihi batas maksimal (jaga aspect ratio)
        if max(img.size) > MAX_IMAGE_SIZE:
            img.thumbnail((MAX_IMAGE_SIZE, MAX_IMAGE_SIZE), Image.LANCZOS)

        buffer = io.BytesIO()
        # BUG #5 fix: subsampling=0 (4:4:4) agar detail candle tipis tidak hancur
        img.save(
            buffer,
            format="JPEG",
            quality=IMAGE_QUALITY,
            subsampling=0,
            optimize=True,
        )
        buffer.seek(0)
        encoded = base64.b64encode(buffer.read()).decode("utf-8")

    except Exception as e:
        raise ValueError(f"Gagal memproses gambar: {e}")

    return encoded


# ============================================================
# UTILITAS WAKTU & ENDPOINT
# ============================================================
def get_wib_time() -> str:
    """Return waktu sekarang dalam format WIB (UTC+7)."""
    wib = datetime.utcnow() + timedelta(hours=7)
    return wib.strftime("%d-%m-%Y %H:%M") + " WIB"


def get_api_endpoint() -> str:
    """Susun endpoint chat completions dari BASE_URL."""
    return f"{BASE_URL}/v1/chat/completions"

# ============================================================
# BUILD CONTENT (INTI PERBAIKAN UTAMA)
# ============================================================
def build_content(images: list, asset: str, package: str) -> list:
    """
    images: list of dict -> [{"timeframe": "H1", "data": "<base64>"}, ...]
    asset: "XAUUSD" / "BTCUSD"
    package: "SCALPING" / "SWING" / "INTRADAY"
    """
    # --- Validasi dasar ---
    if not images or not isinstance(images, list):
        raise ValueError("Daftar gambar kosong atau tidak valid.")

    if asset not in SUPPORTED_ASSETS:
        raise ValueError(f"Asset '{asset}' tidak didukung. Pilih dari: {SUPPORTED_ASSETS}")

    if package not in PACKAGE_TIMEFRAMES:
        raise ValueError(f"Paket '{package}' tidak dikenal. Pilih dari: {list(PACKAGE_TIMEFRAMES.keys())}")

    expected_tfs = PACKAGE_TIMEFRAMES[package]

    # BUG #2 fix: jumlah gambar harus sesuai paket
    if len(images) != len(expected_tfs):
        raise ValueError(
            f"Paket {package} butuh {len(expected_tfs)} gambar "
            f"({', '.join(expected_tfs)}), diterima {len(images)} gambar."
        )

    for img in images:
        if not isinstance(img, dict) or "timeframe" not in img or "data" not in img:
            raise ValueError("Setiap item gambar harus dict dengan key 'timeframe' dan 'data'.")
        if not img["data"]:
            raise ValueError(f"Data gambar timeframe '{img.get('timeframe')}' kosong.")

    # Normalisasi TF (raise jika tidak dikenal -> BUG #9)
    timeframes = [normalize_timeframe(img["timeframe"]) for img in images]

    # BUG #3 fix: TF duplikat
    if len(timeframes) != len(set(timeframes)):
        raise ValueError(f"Timeframe duplikat terdeteksi: {timeframes}.")

    # BUG #1 fix (PALING KRITIS): TF gambar harus cocok persis dengan TF paket
    if set(timeframes) != set(expected_tfs):
        raise ValueError(
            f"Timeframe gambar tidak sesuai paket {package}.\n"
            f"Diharapkan: {sorted(expected_tfs)}\n"
            f"Diterima  : {sorted(timeframes)}"
        )

    # Urutkan gambar dari TF terbesar -> terkecil berdasarkan data aktual
    sorted_images = sort_images_top_down(images)
    largest_img, middle_img, entry_img = sorted_images

    largest_tf = normalize_timeframe(largest_img["timeframe"])
    middle_tf = normalize_timeframe(middle_img["timeframe"])
    entry_tf = normalize_timeframe(entry_img["timeframe"])

    role_instruction = (
        f"Paket analisa: {package}\n"
        f"Asset: {asset}\n"
        f"Gambar 1 ({largest_tf}) = TIMEFRAME TERBESAR -> penentu bias arah utama.\n"
        f"Gambar 2 ({middle_tf}) = TIMEFRAME MENENGAH -> struktur & zona S/R.\n"
        f"Gambar 3 ({entry_tf}) = TIMEFRAME ENTRY -> timing presisi entry.\n"
        f"Waktu analisa (WIB): {get_wib_time()}"
    )

    content = [{"type": "text", "text": role_instruction}]

    for img, role in zip([largest_img, middle_img, entry_img], ["LARGEST", "MIDDLE", "ENTRY"]):
        tf_norm = normalize_timeframe(img["timeframe"])
        content.append({"type": "text", "text": f"--- Gambar timeframe {tf_norm} (role: {role}) ---"})
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{img['data']}"}
        })

    return content


# ============================================================
# EKSTRAKSI & VALIDASI RESPONSE
# ============================================================
def check_finish_reason(choice: dict) -> None:
    finish_reason = choice.get("finish_reason")
    if finish_reason not in (None, "stop"):
        raise RuntimeError(
            f"Response dari model terpotong atau tidak selesai (finish_reason='{finish_reason}'). "
            f"Pertimbangkan menaikkan MAX_TOKENS atau menyederhanakan prompt."
        )


def extract_analysis(response_json: dict) -> str:
    choices = response_json.get("choices")
    if not choices:
        raise RuntimeError(f"Response API tidak memiliki 'choices': {response_json}")

    choice = choices[0]
    check_finish_reason(choice)

    message = choice.get("message", {})
    content = message.get("content")

    if content is None:
        raise RuntimeError("Response API tidak memiliki konten pesan.")

    if isinstance(content, list):
        text_parts = [
            part.get("text", "") for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        ]
        analysis = "\n".join(t for t in text_parts if t).strip()
    elif isinstance(content, str):
        analysis = content.strip()
    else:
        raise RuntimeError(f"Format konten tidak dikenal: {type(content)}")

    if not analysis:
        raise RuntimeError("Hasil analisa kosong setelah ekstraksi.")

    return analysis

# ============================================================
# FINALISASI OUTPUT
# ============================================================
def finalize_analysis(raw_analysis: str, asset: str, package: str) -> str:
    """Bungkus hasil analisa mentah dengan header/footer rapi untuk Telegram."""
    header = (
        f"📊 *ANALISA {asset}* | Paket: *{package}*\n"
        f"🕒 {get_wib_time()}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
    )
    footer = (
        f"\n\n━━━━━━━━━━━━━━━━━━━━\n"
        f"⚠️ _Analisa ini dihasilkan AI berbasis chart yang diberikan. "
        f"Bukan jaminan profit, selalu gunakan manajemen risiko._"
    )
    return header + raw_analysis.strip() + footer


# ============================================================
# FUNGSI UTAMA: ANALISA GAMBAR VIA AI VISION
# ============================================================
def analyze_images(images: list, asset: str, package: str) -> str:
    """
    Entry point utama.
    images: list of dict -> [{"timeframe": "H1", "data": "<base64>"}, ...]
    asset: "XAUUSD" / "BTCUSD"
    package: "SCALPING" / "SWING" / "INTRADAY"

    Return: string hasil analisa yang sudah diformat (siap kirim ke Telegram).
    """
    if not API_KEY:
        raise RuntimeError("AI_API_KEY belum di-set di environment variable.")

    # Bangun payload content (semua validasi bug #1-#3 & #9 terjadi di sini)
    content = build_content(images, asset, package)

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ],
        "max_tokens": MAX_TOKENS,
        "temperature": TEMPERATURE,
    }

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    endpoint = get_api_endpoint()

    start_time = time.time()
    try:
        response = requests.post(
            endpoint,
            json=payload,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
    except requests.exceptions.Timeout:
        raise RuntimeError(
            f"Request ke AI API timeout setelah {REQUEST_TIMEOUT} detik. "
            f"Coba lagi atau naikkan REQUEST_TIMEOUT."
        )
    except requests.exceptions.ConnectionError as e:
        raise RuntimeError(f"Gagal terhubung ke AI API ({endpoint}): {e}")
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Request ke AI API gagal: {e}")

    elapsed = time.time() - start_time
    logger.info(f"AI Vision request selesai dalam {elapsed:.2f} detik (model={MODEL}).")

    if response.status_code != 200:
        raise RuntimeError(
            f"AI API mengembalikan status {response.status_code}: {response.text[:500]}"
        )

    try:
        response_json = response.json()
    except ValueError:
        raise RuntimeError(f"Response API bukan JSON valid: {response.text[:500]}")

    raw_analysis = extract_analysis(response_json)
    final_output = finalize_analysis(raw_analysis, asset, package)

    return final_output
