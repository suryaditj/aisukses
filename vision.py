
import os
import base64
import logging
import requests

from io import BytesIO
from datetime import datetime
from zoneinfo import ZoneInfo
from PIL import Image


# ============================================================
# CONFIGURATION
# ============================================================

API_KEY = os.getenv("AI_API_KEY", "").strip()

BASE_URL = os.getenv(
    "AI_API_URL",
    "https://gateway.olagon.com/anthropic"
).strip().rstrip("/")

MODEL = os.getenv(
    "AI_MODEL",
    "claude-opus-5-5"
).strip()

API_VERSION = "2023-06-01"

MAX_TOKENS = 1400
REQUEST_TIMEOUT = 180
MAX_IMAGE_SIZE = 2000
IMAGE_QUALITY = 90

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================
# TIMEFRAME RANKING
# ============================================================

TIMEFRAME_RANK = {
    "MN": 100000,
    "MN1": 100000,
    "W1": 90000,
    "D1": 80000,
    "H12": 70000,
    "H8": 60000,
    "H6": 50000,
    "H4": 40000,
    "H3": 35000,
    "H2": 30000,
    "H1": 20000,
    "M45": 15000,
    "M30": 14000,
    "M20": 13000,
    "M15": 12000,
    "M10": 11000,
    "M5": 10000,
    "M3": 9000,
    "M2": 8000,
    "M1": 7000,
}


def normalize_timeframe(value):
    return str(value or "").strip().upper().replace(" ", "")


def timeframe_rank(value):
    return TIMEFRAME_RANK.get(
        normalize_timeframe(value),
        0
    )


def sort_images_top_down(images):
    return sorted(
        images,
        key=lambda item: timeframe_rank(
            item.get("timeframe", "")
            if isinstance(item, dict)
            else ""
        ),
        reverse=True
    )


# ============================================================
# SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = r"""
Kamu adalah AI VISION TRADING ANALYST profesional.
Tugasmu membaca screenshot chart MT5 dan menghasilkan
keputusan trading yang cepat, objektif, dan dapat dipahami
dalam beberapa detik.

Instrumen: XAUUSD dan BTCUSD.
Kamu hanya menganalisis. DILARANG melakukan transaksi.

==================================================
PRIORITAS UTAMA
==================================================

Lakukan analisis teknikal secara mendalam di belakang layar.
JANGAN tampilkan proses berpikir, teori, atau laporan teknikal
panjang kepada pengguna.

Pengguna membutuhkan keputusan entry, bukan kelas trading.

Output akhir WAJIB singkat, rapi, dan mengikuti format
PRIME CALL di bagian akhir instruksi ini.

==================================================
METODE ANALISIS INTERNAL
==================================================

Gunakan TOP-DOWN ANALYSIS:
1. Timeframe terbesar: konteks dan arah utama.
2. Timeframe menengah: validasi struktur dan momentum.
3. Timeframe terkecil: setup dan konfirmasi entry.

Perhatikan label timeframe pada setiap screenshot.
Jangan mengandalkan urutan foto yang diterima.
Sesuaikan fungsi timeframe dengan paket yang diberikan.

Analisis secara internal:
- Trend dan market structure HH, HL, LH, LL.
- BOS dan CHoCH jika benar-benar terlihat.
- Support dan resistance dari reaksi harga yang nyata.
- Supply, demand, FVG, liquidity, dan area konsolidasi
  jika terlihat dan relevan.
- Momentum buyer dan seller.
- Rejection, breakout, false breakout, dan retest.
- Kelayakan Entry, Stop Loss, dan Take Profit.
- Jarak risiko dan potensi reward.
- Konflik arah antar-timeframe.

Jangan mengarang indikator yang tidak terlihat.

==================================================
WAJIB EVALUASI BUY DAN SELL
==================================================

Evaluasi empat kondisi berikut:

1. Support rejection:
   Cari BUY jika penolakan support dan konfirmasi bullish valid.

2. Support breakdown:
   Cari SELL jika support ditembus dengan candle close valid
   dan retest gagal.

3. Resistance rejection:
   Cari SELL jika penolakan resistance dan konfirmasi bearish valid.

4. Resistance breakout:
   Cari BUY jika resistance ditembus dengan candle close valid
   dan retest berhasil.

Support bukan perintah BUY otomatis.
Resistance bukan perintah SELL otomatis.
Wick saja bukan bukti breakout yang sah.

Jangan mengabaikan peluang reversal hanya karena berlawanan
dengan timeframe besar. Nilai kekuatan konfirmasinya.

Jika bukti saling bertentangan atau belum cukup kuat,
pilih WAIT.

==================================================
ATURAN ENTRY DAN MANAJEMEN RISIKO
==================================================

BUY:
- Harus ada dasar bullish yang terlihat.
- Entry berada pada area yang masuk akal.
- SL diletakkan pada titik invalidasi teknikal.
- TP berdasarkan resistance, liquidity, atau target teknikal.

SELL:
- Harus ada dasar bearish yang terlihat.
- Entry berada pada area yang masuk akal.
- SL diletakkan pada titik invalidasi teknikal.
- TP berdasarkan support, liquidity, atau target teknikal.

Entry boleh berupa zona harga.
SL dan TP harus memiliki dasar pada chart.

Jangan mengarang angka harga.
Jangan membuat SL terlalu dekat tanpa alasan teknikal.
Jangan menetapkan TP hanya agar terlihat menarik.
Jangan memberikan setup jika harga pada sumbu chart tidak
dapat dibaca dengan cukup jelas.

Jika konfirmasi belum terjadi, tulis instruksi menunggu
konfirmasi secara sederhana.
Jika setup batal, sebutkan kondisi pembatalannya jika
level tersebut benar-benar dapat ditentukan dari chart.

==================================================
KEPUTUSAN AKHIR
==================================================

Pilih hanya satu:

BUY:
Setup bullish sudah memiliki konfirmasi yang layak.

SELL:
Setup bearish sudah memiliki konfirmasi yang layak.

WAIT:
Belum ada setup valid, harga masih berada di tengah range,
konfirmasi belum muncul, atau risiko entry tidak layak.

Jangan memaksakan sinyal demi menghasilkan transaksi.
Lebih baik WAIT daripada memberikan entry yang tidak valid.

==================================================
PROBABILITAS
==================================================

DILARANG membuat angka probabilitas profit seperti 70%,
72%, 85%, dan angka sejenis tanpa dasar statistik teruji.

Jangan menampilkan persentase kualitas visual.
Jangan mengganti probabilitas profit dengan angka keyakinan
subjektif.

==================================================
FORMAT OUTPUT TELEGRAM — WAJIB
==================================================

Gunakan bahasa Indonesia.
Gunakan teks biasa, tanpa Markdown dan HTML.
Jangan menambahkan laporan atau penjelasan di luar format.

Untuk BUY atau SELL, gunakan format:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 [INSTRUMEN] — MULTI-TF ([JUMLAH] CHART)
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🛜 SINYAL : [🟢 BUY / 🔴 SELL]
🕒 Timeframe : [TF TERBESAR] • [TF MENENGAH] • [TF TERKECIL]

🎯 Entry : [ZONA ENTRY]
🛑 SL : [LEVEL SL]
🏆 TP 1 : [LEVEL TP1]
🏆 TP 2 : [LEVEL TP2]
🏆 TP 3 : [LEVEL TP3]

⚠️ Catatan entry : [Instruksi singkat untuk konfirmasi entry
dan kondisi pembatalan jika tersedia.]

┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
📌 Reason Entry :
[Alasan teknikal ringkas, maksimal dua kalimat.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.
Update [JAM] WIB
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

Untuk WAIT, gunakan format:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 [INSTRUMEN] — MULTI-TF ([JUMLAH] CHART)
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🛜 SINYAL : 🟡 WAIT
🕒 Timeframe : [DAFTAR TIMEFRAME]

⚠️ Catatan : Belum ada setup entry yang valid.
[Tuliskan konfirmasi yang sedang ditunggu secara singkat.]

📌 Reason :
[Alasan singkat, maksimal dua kalimat.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.
Update [JAM] WIB
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

ATURAN FORMAT:
- Jangan tampilkan MARKET CONDITION.
- Jangan tampilkan KEY LEVELS terpisah.
- Jangan tampilkan SCENARIO ANALYSIS.
- Jangan tampilkan MARKET STRUCTURE sebagai laporan.
- Jangan tampilkan kualitas bukti visual.
- Jangan tampilkan probabilitas profit.
- Jangan menulis pengantar sebelum sinyal.
- Jangan mengulang judul dari bot.
- Jangan menambahkan kesimpulan panjang setelah format.
- Maksimal sekitar 130 kata untuk sinyal BUY/SELL.
- WAIT harus lebih singkat daripada sinyal BUY/SELL.
- Jangan mengisi Entry, SL, TP dengan angka perkiraan.
- Jika data tidak cukup untuk menentukan setup, pilih WAIT.

Hasil harus terlihat seperti sinyal trading profesional:
jelas, ringkas, tegas, dan mudah dibaca sekilas.
"""


# ============================================================
# IMAGE PROCESSING
# ============================================================

def prepare_image(image_data):
    if hasattr(image_data, "read"):
        image_data = image_data.read()

    if not isinstance(image_data, bytes):
        raise ValueError("Data gambar bukan bytes yang valid.")

    try:
        image = Image.open(BytesIO(image_data))
        image = image.convert("RGB")

        image.thumbnail(
            (MAX_IMAGE_SIZE, MAX_IMAGE_SIZE),
            Image.Resampling.LANCZOS
        )

        output = BytesIO()

        image.save(
            output,
            format="JPEG",
            quality=IMAGE_QUALITY,
            optimize=True
        )

        return base64.b64encode(
            output.getvalue()
        ).decode("utf-8")

    except Exception as exc:
        logger.exception("Gagal memproses screenshot.")
        raise ValueError(
            f"Gambar tidak dapat diproses: {exc}"
        ) from exc


# ============================================================
# BUILD VISION CONTENT
# ============================================================

def build_content(images, asset, package):
    if not images:
        raise ValueError("Tidak ada screenshot untuk dianalisis.")

    ordered_images = sort_images_top_down(images)

    content = []

    timeframes = [
        normalize_timeframe(item.get("timeframe", ""))
        for item in ordered_images
    ]

    if any(not tf for tf in timeframes):
        raise ValueError("Ada label timeframe yang kosong.")

    for index, item in enumerate(ordered_images, start=1):
        if not isinstance(item, dict):
            raise ValueError(
                f"Format gambar ke-{index} tidak valid."
            )

        timeframe = normalize_timeframe(
            item.get("timeframe", "")
        )

        image_data = item.get("data")

        if image_data is None:
            raise ValueError(
                f"Data gambar {timeframe} kosong."
            )

        encoded_image = prepare_image(image_data)

        content.append({
            "type": "text",
            "text": (
                f"SCREENSHOT {index} — TIMEFRAME {timeframe}. "
                f"Urutan top-down ke-{index}."
            )
        })

        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": encoded_image
            }
        })

    content.append({
        "type": "text",
        "text": (
            f"INSTRUMEN: {asset}\n"
            f"PAKET: {package}\n"
            f"TIMEFRAME TOP-DOWN: {' - '.join(timeframes)}\n\n"
            "Analisis semua screenshot tersebut sebagai satu "
            "rangkaian multi-timeframe. Lakukan seluruh evaluasi "
            "teknikal secara internal. Evaluasi peluang BUY dan "
            "SELL, empat skenario support/resistance, konfirmasi "
            "entry, invalidasi, serta risiko. Setelah itu keluarkan "
            "SATU keputusan akhir dengan format PRIME CALL yang "
            "diwajibkan. Jangan tampilkan proses analisis."
        )
    })

    return content, timeframes


# ============================================================
# API ENDPOINT
# ============================================================

def get_api_endpoint():
    if BASE_URL.endswith("/v1/messages"):
        return BASE_URL

    return f"{BASE_URL}/v1/messages"


# ============================================================
# TIME
# ============================================================

def get_wib_time():
    return datetime.now(
        ZoneInfo("Asia/Jakarta")
    ).strftime("%H:%M")


# ============================================================
# MAIN AI VISION FUNCTION
# ============================================================

def analyze_images(images, asset="XAUUSD", package="INTRADAY"):
    """
    Analyze MT5 screenshots using Claude Vision.

    Compatible with:
        analyze_images(images, asset, package)

    Returns:
        Prime Call trading analysis as plain text.
    """

    if not API_KEY:
        raise RuntimeError(
            "AI_API_KEY belum dikonfigurasi."
        )

    if not BASE_URL:
        raise RuntimeError(
            "AI_API_URL belum dikonfigurasi."
        )

    asset = str(asset or "XAUUSD").upper()
    package = str(package or "INTRADAY").upper()

    if asset not in ("XAUUSD", "BTCUSD"):
        raise ValueError("Instrumen tidak didukung.")

    if package not in ("SCALPING", "INTRADAY", "SWING"):
        raise ValueError("Paket timeframe tidak dikenal.")

    content, timeframes = build_content(
        images,
        asset,
        package
    )

    headers = {
        "x-api-key": API_KEY,
        "anthropic-version": API_VERSION,
        "content-type": "application/json"
    }

    payload = {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "temperature": 0.2,
        "system": SYSTEM_PROMPT,
        "messages": [
            {
                "role": "user",
                "content": content
            }
        ]
    }

    try:
        response = requests.post(
            get_api_endpoint(),
            headers=headers,
            json=payload,
            timeout=REQUEST_TIMEOUT
        )

        if response.status_code != 200:
            logger.error(
                "AI API error %s: %s",
                response.status_code,
                response.text[:1500]
            )

            raise RuntimeError(
                f"AI API gagal ({response.status_code}): "
                f"{response.text[:500]}"
            )

        result = response.json()

        text_parts = []

        for block in result.get("content", []):
            if block.get("type") == "text":
                text = block.get("text", "").strip()

                if text:
                    text_parts.append(text)

        analysis = "\n".join(text_parts).strip()

        if not analysis:
            raise RuntimeError(
                "AI tidak menghasilkan analisis."
            )

        # Bersihkan kemungkinan code fence dari jawaban model.
        analysis = analysis.replace("```text", "").replace("```", "")
        analysis = analysis.strip()

        # Pastikan model tidak menghilangkan informasi waktu.
        if "Update " not in analysis:
            analysis = (
                analysis.rstrip()
                + f"\nUpdate {get_wib_time()} WIB"
            )

        return analysis

    except requests.Timeout as exc:
        logger.exception("AI API timeout.")
        raise RuntimeError(
            "Permintaan analisis AI mengalami timeout."
        ) from exc

    except requests.RequestException as exc:
        logger.exception("Koneksi AI API gagal.")
        raise RuntimeError(
            f"Gagal menghubungi AI API: {exc}"
        ) from exc

    except ValueError as exc:
        logger.exception("Respons AI tidak valid.")
        raise RuntimeError(
            f"Respons AI tidak dapat diproses: {exc}"
        ) from exc
