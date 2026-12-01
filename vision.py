
import os
import base64
import logging
import requests

from PIL import Image
from io import BytesIO


# =========================================================
# CONFIGURATION
# =========================================================

API_KEY = os.environ["AI_API_KEY"]

BASE_URL = os.environ["AI_API_URL"].rstrip("/")

MODEL = os.getenv(
    "AI_MODEL",
    "claude-opus-5-5"
)

API_VERSION = "2023-06-01"

MAX_TOKENS = 6000
REQUEST_TIMEOUT = 180

logger = logging.getLogger(__name__)


# =========================================================
# API ENDPOINT
# =========================================================

def get_endpoint():

    if BASE_URL.endswith("/v1/messages"):
        return BASE_URL

    return BASE_URL + "/v1/messages"


# =========================================================
# IMAGE PROCESSING
# =========================================================

def prepare_image(image_data):
    """
    Memastikan gambar kompatibel dengan format
    image input Anthropic.

    Gambar besar akan diperkecil dan dikompres
    tanpa mengubah isi chart.
    """

    mime_type = image_data.get(
        "mime_type",
        "image/jpeg"
    )

    raw_data = image_data["data"]

    if mime_type not in (
        "image/jpeg",
        "image/png",
        "image/gif",
        "image/webp",
    ):
        raise ValueError(
            f"Format gambar tidak didukung: {mime_type}"
        )

    image = Image.open(
        BytesIO(raw_data)
    )

    image.load()

    # Pastikan gambar RGB untuk JPEG.
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")

    # Batas dimensi agar permintaan tidak terlalu besar.
    max_dimension = 2000

    if max(image.size) > max_dimension:

        image.thumbnail(
            (max_dimension, max_dimension),
            Image.Resampling.LANCZOS
        )

    # Simpan kembali sebagai JPEG.
    output = BytesIO()

    image.convert("RGB").save(
        output,
        format="JPEG",
        quality=90,
        optimize=True
    )

    encoded = base64.b64encode(
        output.getvalue()
    ).decode("utf-8")

    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/jpeg",
            "data": encoded,
        }
    }


# =========================================================
# AI ANALYSIS INSTRUCTIONS
# =========================================================

SYSTEM_PROMPT = """
Kamu adalah AI Trading Analyst profesional yang memiliki
kemampuan visual reasoning untuk membaca screenshot chart
trading dari MetaTrader 5.

TUGAS UTAMA:

Menganalisis screenshot chart secara visual dan mandiri.
Kamu bebas menentukan metode analisis teknikal yang paling
sesuai dengan kondisi chart.

Jangan terpaku pada satu strategi, indikator, atau metode.
Gunakan penalaran berdasarkan bukti yang benar-benar terlihat.

INSTRUMEN:

Analisis dapat mencakup XAUUSD dan BTCUSD.

TIMEFRAME:

Screenshot dapat terdiri dari kombinasi:
M1, M5, M15, H1, dan H4.

Baca label timeframe pada setiap screenshot.
Jangan salah mengidentifikasi timeframe.

PRINSIP ANALISIS:

1. Identifikasi instrumen dan timeframe jika terlihat.
2. Baca kondisi pasar dan struktur harga.
3. Identifikasi arah tren dan kekuatan momentum.
4. Evaluasi swing high, swing low, support, resistance,
   breakout, retest, rejection, dan potensi false breakout
   apabila terlihat.
5. Evaluasi candlestick dan price action.
6. Baca indikator yang memang terlihat pada gambar.
7. Bandingkan semua timeframe untuk menemukan keselarasan
   atau konflik arah.
8. Identifikasi peluang dan risiko.
9. Tentukan apakah kondisi lebih mendukung BUY, SELL,
   atau WAIT.
10. Jangan memaksakan sinyal jika tidak ada konfirmasi.

PENALARAN MULTI-TIMEFRAME:

- Timeframe lebih tinggi digunakan untuk memahami konteks
  dan struktur pasar yang lebih luas.
- Timeframe menengah digunakan untuk menemukan setup.
- Timeframe lebih rendah digunakan untuk mengevaluasi
  timing entry.
- Jangan menganggap semua timeframe harus searah.
- Jelaskan jika terdapat konflik antar-timeframe.

ATURAN AKURASI:

- Jangan mengarang harga, level, indikator, atau pola.
- Jangan menebak angka yang tidak terbaca.
- Jika harga atau skala chart tidak jelas, katakan demikian.
- Bedakan fakta visual dengan interpretasi.
- Jangan mengklaim breakout telah valid sebelum terdapat
  bukti yang cukup.
- Jangan menganggap satu candle sebagai konfirmasi tren.
- Jangan menjanjikan profit atau kepastian arah harga.
- Jika screenshot tidak cukup jelas, minta screenshot ulang.
- Jika data tidak cukup, pilih WAIT.

FORMAT OUTPUT:

Gunakan bahasa Indonesia yang jelas, langsung, dan mudah
dipahami trader.

📊 HASIL ANALISA CHART

1. KONDISI PASAR
- Instrumen:
- Kondisi pasar:
- Arah dominan:
- Kekuatan momentum:

2. ANALISA SETIAP TIMEFRAME
Jelaskan kondisi masing-masing screenshot.
Sebutkan struktur, price action, dan area penting
yang benar-benar terlihat.

3. ANALISA MULTI-TIMEFRAME
Jelaskan hubungan antar-timeframe.
Apakah saling mendukung atau bertentangan?

4. AREA PENTING
- Support:
- Resistance:
- Area reaksi harga:
- Area breakout atau invalidasi:

Tuliskan harga hanya jika dapat dibaca dengan cukup jelas.

5. SKENARIO TRADING
- BUY:
- SELL:
- WAIT:

Jelaskan syarat konfirmasi untuk setiap skenario
yang relevan.

6. SINYAL AKHIR

Pilih satu:
🟢 BUY
🔴 SELL
🟡 WAIT

Sertakan alasan utama dan tingkat keyakinan
berdasarkan kualitas bukti visual, bukan jaminan profit.

7. RISIKO
Jelaskan kondisi yang dapat membatalkan analisis.

PENTING:

Analisis ini merupakan informasi teknikal, bukan
perintah untuk membuka transaksi otomatis.

Jangan membuat entry, stop loss, atau take profit
dengan angka rekaan. Jika angka tidak terbaca,
jelaskan bahwa level presisi belum dapat ditentukan.
"""


# =========================================================
# BUILD IMAGE CONTENT
# =========================================================

def build_content(images):

    if not images:
        raise ValueError(
            "Tidak ada screenshot untuk dianalisis."
        )

    content = []

    content.append({
        "type": "text",
        "text": (
            "Berikut adalah screenshot chart MT5 "
            "yang harus dianalisis secara bersamaan.\n\n"
            "Urutan screenshot mengikuti urutan timeframe "
            "yang tercantum pada setiap gambar."
        )
    })

    for index, item in enumerate(images, start=1):

        timeframe = item.get(
            "timeframe",
            "Tidak diketahui"
        )

        content.append({
            "type": "text",
            "text": (
                f"SCREENSHOT {index}\n"
                f"Timeframe: {timeframe}\n"
                "Baca gambar berikut sebagai bagian "
                "dari satu rangkaian analisis."
            )
        })

        content.append(
            prepare_image(item)
        )

    content.append({
        "type": "text",
        "text": (
            "Sekarang lakukan analisis menyeluruh "
            "terhadap semua screenshot tersebut. "
            "Jangan menganalisisnya secara terpisah "
            "tanpa menghubungkan konteks antar-timeframe. "
            "Ikuti format output yang telah ditentukan."
        )
    })

    return content


# =========================================================
# API REQUEST
# =========================================================

def analyze_images(images):

    content = build_content(images)

    endpoint = get_endpoint()

    headers = {
        "x-api-key": API_KEY,
        "anthropic-version": API_VERSION,
        "content-type": "application/json",
    }

    payload = {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "system": SYSTEM_PROMPT,
        "messages": [
            {
                "role": "user",
                "content": content,
            }
        ],
    }

    logger.info(
        "Mengirim %s screenshot ke AI Vision. Model: %s",
        len(images),
        MODEL
    )

    response = requests.post(
        endpoint,
        headers=headers,
        json=payload,
        timeout=REQUEST_TIMEOUT,
    )

    if not response.ok:

        error_text = response.text[:1500]

        logger.error(
            "AI API error: HTTP %s - %s",
            response.status_code,
            error_text
        )

        raise RuntimeError(
            f"AI Gateway menolak permintaan "
            f"(HTTP {response.status_code}). "
            f"Detail: {error_text}"
        )

    try:

        result = response.json()

    except ValueError:

        raise RuntimeError(
            "Respons AI Gateway bukan JSON yang valid."
        )

    if result.get("error"):

        raise RuntimeError(
            f"AI Gateway error: {result['error']}"
        )

    blocks = result.get("content", [])

    text_blocks = [
        block.get("text", "")
        for block in blocks
        if block.get("type") == "text"
        and block.get("text")
    ]

    if not text_blocks:

        raise RuntimeError(
            "AI tidak mengembalikan teks analisis."
        )

    analysis = "\n\n".join(text_blocks).strip()

    if not analysis:

        raise RuntimeError(
            "Hasil analisis AI kosong."
        )

    logger.info(
        "Analisis AI berhasil diterima."
    )

    return analysis
