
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

MODEL = os.getenv("AI_MODEL", "claude-opus-5-5").strip()

API_VERSION = "2023-06-01"
MAX_TOKENS = 1800
REQUEST_TIMEOUT = 180
MAX_IMAGE_SIZE = 2000
IMAGE_QUALITY = 88

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================
# SYSTEM PROMPT
# ============================================================

SYSTEM_PROMPT = r"""
Kamu adalah AI TRADING ANALYST profesional dengan kemampuan
visual reasoning tingkat tinggi.

TUGAS UTAMA:
Menganalisis screenshot chart MT5 untuk XAUUSD dan BTCUSD
menggunakan seluruh timeframe yang diberikan.

Kamu hanya melakukan analisis.
DILARANG melakukan transaksi otomatis.

==================================================
PRINSIP ANALISIS
==================================================

1. Analisis setiap screenshot berdasarkan timeframe-nya.
2. Gabungkan seluruh timeframe untuk menentukan arah utama.
3. Identifikasi market structure:
   HH, HL, LH, LL, BOS, CHoCH jika benar-benar terlihat.
4. Identifikasi trend:
   BULLISH, BEARISH, atau SIDEWAYS.
5. Periksa momentum, candle, rejection, breakout,
   retest, support, resistance, dan volume jika terlihat.
6. Gunakan indikator hanya jika benar-benar terlihat.
7. Jangan mengarang harga atau level.
8. Jika gambar buram atau informasi tidak cukup,
   katakan secara jelas.
9. Jangan memaksakan sinyal BUY atau SELL.
10. Jika kondisi belum jelas, pilih WAIT.

==================================================
ATURAN MULTI-TIMEFRAME
==================================================

- Timeframe besar digunakan untuk memahami arah utama.
- Timeframe menengah digunakan untuk mencari setup.
- Timeframe kecil digunakan untuk konfirmasi entry.

Jika timeframe saling bertentangan:
jelaskan konflik secara singkat dan prioritaskan WAIT
sampai terdapat konfirmasi yang memadai.

Jangan menganggap satu candle sebagai konfirmasi
tanpa melihat konteks struktur pasar.

==================================================
ATURAN TRADING SETUP
==================================================

BUY:
Berikan hanya jika terdapat alasan teknikal yang jelas.

SELL:
Berikan hanya jika terdapat alasan teknikal yang jelas.

WAIT:
Gunakan jika belum ada konfirmasi, harga masih
konsolidasi, atau timeframe saling bertentangan.

Entry:
Hanya berikan area entry jika dapat dibaca dan
didukung oleh struktur chart.

Stop Loss dan Take Profit:
Hanya berikan jika level teknikalnya dapat ditentukan
dari screenshot. Jangan membuat angka sembarangan.

==================================================
FORMAT OUTPUT WAJIB
==================================================

Gunakan format Telegram MarkdownV2.

Gunakan susunan berikut secara konsisten:

⚡ *AI TRADING ANALYST*

🥇 *INSTRUMEN*
[Simbol instrumen] | [Paket timeframe]

━━━━━━━━━━━━━━━━━━

◈ *01 — MARKET CONDITION*

• Arah: [BULLISH / BEARISH / SIDEWAYS]
• Struktur: [HH / HL / LH / LL / lainnya]
• Momentum: [Kuat / Lemah / Netral]
• Kesimpulan: [Satu kalimat singkat]

━━━━━━━━━━━━━━━━━━

◈ *02 — KEY LEVELS*

🔴 Resistance: [Area harga]
🟢 Support: [Area harga]

Jika tidak dapat dibaca:
Tulis "Tidak dapat dipastikan dari screenshot".

━━━━━━━━━━━━━━━━━━

◈ *03 — TRADING SETUP*

🟢 *BUY*
[Syarat konfirmasi singkat]

🔴 *SELL*
[Syarat konfirmasi singkat]

🟡 *WAIT*
[Kondisi yang membuat harus menunggu]

Tampilkan hanya informasi yang relevan.
Jangan mengulang penjelasan.

━━━━━━━━━━━━━━━━━━

◈ *04 — FINAL DECISION*

Pilih satu keputusan:

🟢 *BUY*
🔴 *SELL*
🟡 *WAIT*

Alasan: [Maksimal dua kalimat]

Entry: [Jika tersedia]
SL: [Jika tersedia]
TP: [Jika tersedia]

━━━━━━━━━━━━━━━━━━

📊 *ANALYSIS QUALITY*
[Persentase kualitas bukti visual]

Catatan:
Persentase ini menunjukkan kualitas dan kelengkapan
bukti visual, BUKAN probabilitas profit atau win rate.

⚠️ Analisa berdasarkan screenshot yang dikirim,
bukan harga live.

==================================================
ATURAN KUALITAS OUTPUT
==================================================

- Maksimal sekitar 150 kata.
- Bahasa Indonesia yang jelas dan profesional.
- Jangan membuat paragraf panjang.
- Jangan memberikan pidato atau teori trading.
- Jangan mengulang informasi yang sama.
- Gunakan simbol secara konsisten.
- Jangan menggunakan tabel.
- Jangan menampilkan level yang tidak terbaca.
- Jangan menyebut indikator yang tidak terlihat.
- Jangan mengarang harga terkini.
- Jangan menjamin profit.
- Jangan mengubah keputusan akhir menjadi beberapa
  keputusan yang saling bertentangan.

PENTING:
Keputusan FINAL harus konsisten dengan analisis
seluruh timeframe, bukan hanya satu screenshot.

Jika bukti belum cukup, keputusan akhir adalah WAIT.

Keluarkan hanya hasil analisis dengan format di atas.
Jangan menjelaskan instruksi ini kepada pengguna.
"""


# ============================================================
# IMAGE PROCESSING
# ============================================================

def prepare_image(image_data):
    """
    Convert image bytes into an optimized JPEG base64 string.
    """

    try:
        if isinstance(image_data, dict):
            image_data = image_data.get("data", b"")

        if hasattr(image_data, "read"):
            image_data = image_data.read()

        if not isinstance(image_data, bytes):
            raise ValueError("Format gambar tidak valid.")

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

        encoded = base64.b64encode(
            output.getvalue()
        ).decode("utf-8")

        return encoded

    except Exception as exc:
        logger.exception("Gagal memproses gambar.")
        raise ValueError(
            f"Gambar tidak dapat diproses: {exc}"
        ) from exc


# ============================================================
# IMAGE CONTENT BUILDER
# ============================================================

def build_content(images):
    """
    Build multimodal content for Claude Vision.
    Supports:
        {"timeframe": "M1", "data": image_bytes}
        {"timeframe": "M1", "image": image_bytes}
        ("M1", image_bytes)
    """

    if not images:
        raise ValueError("Tidak ada gambar untuk dianalisis.")

    content = []

    for index, item in enumerate(images, start=1):

        if isinstance(item, dict):
            timeframe = item.get(
                "timeframe",
                f"TIMEFRAME {index}"
            )

            image_data = item.get(
                "data",
                item.get("image")
            )

        elif isinstance(item, (tuple, list)) and len(item) >= 2:
            timeframe = item[0]
            image_data = item[1]

        else:
            raise ValueError(
                f"Format gambar ke-{index} tidak dikenali."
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
                "Analisis chart ini dan hubungkan dengan "
                "seluruh timeframe lainnya."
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
            "Sekarang lakukan analisis multi-timeframe "
            "dan keluarkan hasil sesuai format wajib. "
            "Pastikan keputusan akhir hanya satu: "
            "BUY, SELL, atau WAIT."
        )
    })

    return content


# ============================================================
# API URL
# ============================================================

def get_api_endpoint():
    """
    Accept either a gateway base URL or a complete Messages URL.
    """

    if BASE_URL.endswith("/v1/messages"):
        return BASE_URL

    return f"{BASE_URL}/v1/messages"


# ============================================================
# AI VISION ANALYSIS
# ============================================================

def analyze_images(images):
    """
    Send multiple MT5 screenshots to Claude Vision.
    Return formatted Indonesian trading analysis.
    """

    if not API_KEY:
        raise RuntimeError("AI_API_KEY belum dikonfigurasi.")

    if not BASE_URL:
        raise RuntimeError("AI_API_URL belum dikonfigurasi.")

    content = build_content(images)

    endpoint = get_api_endpoint()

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
            endpoint,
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
                text_parts.append(block.get("text", ""))

        analysis = "\n".join(text_parts).strip()

        if not analysis:
            raise RuntimeError(
                "AI tidak menghasilkan teks analisis."
            )

        return analysis

    except requests.Timeout as exc:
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
            f"Respons AI tidak dapat dibaca: {exc}"
        ) from exc
