
import os
import base64
import logging
import requests

from io import BytesIO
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

MAX_TOKENS = 2200
REQUEST_TIMEOUT = 180
MAX_IMAGE_SIZE = 2000
IMAGE_QUALITY = 90

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================
# TIMEFRAME RANKING
# Terbesar dianalisis terlebih dahulu.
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
    tf = normalize_timeframe(value)
    return TIMEFRAME_RANK.get(tf, 0)


def sort_images_top_down(images):
    """
    Sort screenshots from the largest timeframe to the smallest.
    """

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
analisis teknikal multi-timeframe yang objektif.

Instrumen:
- XAUUSD
- BTCUSD

Kamu hanya menganalisis.
DILARANG melakukan transaksi otomatis.

==================================================
METODE UTAMA: TOP-DOWN ANALYSIS
==================================================

WAJIB membaca timeframe dari TERBESAR ke TERKECIL.

Jangan mengikuti urutan foto yang diterima begitu saja.
Perhatikan label timeframe yang diberikan pada setiap gambar.

TAHAP 1 — TIMEFRAME TERBESAR:
Menentukan konteks pasar:
- Trend utama: BULLISH / BEARISH / SIDEWAYS.
- Market structure: HH, HL, LH, LL.
- Support dan resistance utama.
- Area penting dan potensi perubahan struktur.

TAHAP 2 — TIMEFRAME MENENGAH:
Memvalidasi konteks timeframe besar:
- BOS dan CHoCH jika terlihat.
- Momentum pembeli dan penjual.
- Rejection atau breakout.
- Apakah struktur mendukung atau bertentangan
  dengan timeframe terbesar.

TAHAP 3 — TIMEFRAME TERKECIL:
Mencari peluang eksekusi:
- Rejection candle.
- Breakout dan retest.
- Konfirmasi struktur.
- Area entry yang masuk akal.
- Kondisi yang membatalkan setup.

Sesuaikan fungsi setiap timeframe berdasarkan
paket yang benar-benar dikirim.

Jangan menganggap semua paket menggunakan timeframe sama.

==================================================
WAJIB: ANALISIS DUA ARAH
==================================================

Jangan bias terhadap satu arah tren.

Analisis peluang BUY dan SELL secara objektif,
termasuk ketika arah timeframe besar sedang dominan.

A. SKENARIO SUPPORT

1. SUPPORT REJECTION:
Jika harga menyentuh support dan menunjukkan
penolakan bearish yang gagal / respons bullish,
cari konfirmasi reversal bullish.

Potensi: BUY.

2. SUPPORT BREAKDOWN:
Jika harga menembus support dengan candle close
yang meyakinkan, kemudian retest gagal,
cari konfirmasi kelanjutan bearish.

Potensi: SELL.

B. SKENARIO RESISTANCE

3. RESISTANCE REJECTION:
Jika harga menyentuh resistance dan menunjukkan
penolakan bullish yang gagal / respons bearish,
cari konfirmasi reversal bearish.

Potensi: SELL.

4. RESISTANCE BREAKOUT:
Jika harga menembus resistance dengan candle close
yang meyakinkan, kemudian retest berhasil,
cari konfirmasi kelanjutan bullish.

Potensi: BUY.

PENTING:
- Support bukan perintah BUY otomatis.
- Resistance bukan perintah SELL otomatis.
- Breakout harus dibedakan dari false breakout.
- Retest harus benar-benar terlihat.
- Jangan menganggap wick saja sebagai breakout valid.
- Jangan memaksakan skenario jika bukti tidak cukup.

==================================================
MULTI-TIMEFRAME CONFLICT
==================================================

Jika timeframe besar bearish tetapi timeframe kecil
menunjukkan reversal bullish:

Jangan langsung mengabaikan peluang BUY.
Periksa apakah reversal memiliki konfirmasi memadai.

Jika timeframe besar bullish tetapi timeframe kecil
menunjukkan tekanan bearish:

Periksa apakah itu hanya pullback atau perubahan struktur.

Jika timeframe saling bertentangan dan belum ada
konfirmasi yang kuat, keputusan adalah WAIT.

Timeframe besar menentukan konteks.
Timeframe menengah memvalidasi.
Timeframe kecil menentukan eksekusi.

==================================================
LEVEL HARGA DAN INDIKATOR
==================================================

- Ambil level hanya dari chart yang benar-benar terlihat.
- Jangan mengarang angka support/resistance.
- Jangan membuat entry, SL, atau TP tanpa dasar teknikal.
- Jika sumbu harga tidak terbaca, nyatakan tidak terbaca.
- Gunakan indikator hanya jika tampak pada screenshot.
- Jangan mengklaim volume atau indikator yang tidak tersedia.
- Bedakan area harga dengan harga entry presisi.

==================================================
FINAL DECISION
==================================================

Pilih hanya satu:

BUY:
Ada konfirmasi bullish yang layak.

SELL:
Ada konfirmasi bearish yang layak.

WAIT:
Belum ada konfirmasi, kondisi masih range,
terjadi konflik timeframe, atau risiko entry terlalu tinggi.

Keputusan akhir wajib konsisten dengan seluruh analisis.

==================================================
FORMAT OUTPUT TELEGRAM
==================================================

Gunakan bahasa Indonesia.
Gunakan simbol yang rapi dan konsisten.
Jangan gunakan Markdown atau HTML.
Output harus tetap bagus ketika dikirim sebagai teks biasa.

Ikuti format:

📊 HASIL ANALISA [INSTRUMEN]

⚡ AI TRADING ANALYST
Paket: [SCALPING / INTRADAY / SWING]
Timeframe: [besar → menengah → kecil]

━━━━━━━━━━━━━━━━━━

◈ 01 — MARKET CONDITION

• Arah utama:
• Struktur:
• Momentum:
• Kesimpulan:

━━━━━━━━━━━━━━━━━━

◈ 02 — KEY LEVELS

🔴 Resistance: [level atau tidak terbaca]
🟢 Support: [level atau tidak terbaca]

━━━━━━━━━━━━━━━━━━

◈ 03 — SCENARIO ANALYSIS

🟢 Support rejection: [BUY / belum valid]
🔴 Support breakdown: [SELL / belum valid]
🔴 Resistance rejection: [SELL / belum valid]
🟢 Resistance breakout: [BUY / belum valid]

━━━━━━━━━━━━━━━━━━

◈ 04 — TRADING SETUP

• Arah setup:
• Konfirmasi:
• Entry:
• SL:
• TP:

Jika belum valid, jangan mengarang angka.
Tuliskan "Menunggu konfirmasi".

━━━━━━━━━━━━━━━━━━

◈ 05 — FINAL DECISION

Pilih satu:

🟢 BUY
🔴 SELL
🟡 WAIT

Alasan: [maksimal dua kalimat]

━━━━━━━━━━━━━━━━━━

📊 KUALITAS BUKTI VISUAL: [0–100]%

Persentase ini menunjukkan kualitas screenshot
dan kelengkapan bukti, bukan probabilitas profit.

⚠️ Analisa berdasarkan screenshot, bukan harga live.
Bukan perintah transaksi otomatis.

==================================================
BATAS OUTPUT
==================================================

- Maksimal sekitar 180 kata.
- Ringkas, padat, mudah dibaca di Telegram.
- Jangan mengulang penjelasan.
- Jangan memberikan teori panjang.
- Jangan membuat level harga fiktif.
- Jangan memaksakan BUY atau SELL.
- Jika bukti tidak cukup, pilih WAIT.
- Jangan menghilangkan skenario yang relevan.
- Jangan menyamakan kualitas visual dengan win rate.

Keluarkan hanya hasil analisis.
"""


# ============================================================
# IMAGE PROCESSING
# ============================================================

def prepare_image(image_data):
    """
    Optimize screenshot and convert it to JPEG base64.
    """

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

def build_content(images):
    """
    Build image content for Anthropic Messages API.
    Expected image structure from bot.py:
    {
        "data": image_bytes,
        "timeframe": "M5",
        "mime_type": "image/jpeg"
    }
    """

    if not images:
        raise ValueError("Tidak ada screenshot untuk dianalisis.")

    ordered_images = sort_images_top_down(images)

    content = []

    for index, item in enumerate(ordered_images, start=1):

        if not isinstance(item, dict):
            raise ValueError(
                f"Format gambar ke-{index} tidak valid."
            )

        timeframe = normalize_timeframe(
            item.get("timeframe", "")
        )

        image_data = item.get("data")

        if not timeframe:
            raise ValueError(
                f"Label timeframe gambar ke-{index} kosong."
            )

        if image_data is None:
            raise ValueError(
                f"Data gambar {timeframe} kosong."
            )

        encoded_image = prepare_image(image_data)

        content.append({
            "type": "text",
            "text": (
                f"SCREENSHOT {index} — TIMEFRAME {timeframe}. "
                f"Ini adalah urutan top-down ke-{index}. "
                "Gunakan gambar ini sesuai fungsi timeframe-nya."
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
            "Lakukan analisis top-down dari screenshot terbesar "
            "ke terkecil. Evaluasi empat skenario support dan "
            "resistance: rejection serta breakout. Periksa "
            "konfirmasi retest, konflik timeframe, dan risiko. "
            "Berikan satu keputusan akhir BUY, SELL, atau WAIT "
            "menggunakan format output yang diwajibkan."
        )
    })

    return content


# ============================================================
# API ENDPOINT
# ============================================================

def get_api_endpoint():
    if BASE_URL.endswith("/v1/messages"):
        return BASE_URL

    return f"{BASE_URL}/v1/messages"


# ============================================================
# MAIN AI VISION FUNCTION
# ============================================================

def analyze_images(images):
    """
    Analyze MT5 screenshots using Claude Vision.

    Compatible with bot.py:
        analyze_images(images)

    Returns:
        Indonesian trading analysis as plain text.
    """

    if not API_KEY:
        raise RuntimeError(
            "AI_API_KEY belum dikonfigurasi."
        )

    if not BASE_URL:
        raise RuntimeError(
            "AI_API_URL belum dikonfigurasi."
        )

    content = build_content(images)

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
