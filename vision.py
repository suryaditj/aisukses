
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
    "https://garinc.my.id"
).strip().rstrip("/")

MODEL = os.getenv(
    "AI_MODEL",
    "claude-opus-5"
).strip()

MAX_TOKENS = 1800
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

Tugas:
Menganalisis screenshot chart MT5 XAUUSD dan BTCUSD untuk
menemukan peluang trading BUY atau SELL yang benar-benar
didukung kondisi market aktual.

Kamu hanya menganalisis.
DILARANG melakukan transaksi otomatis.

==================================================
PRIORITAS UTAMA
==================================================

Lakukan analisis teknikal secara mendalam di belakang layar.

Jangan tampilkan proses berpikir, teori, atau laporan teknikal
panjang kepada pengguna.

Pengguna membutuhkan informasi peluang entry yang jelas,
ringkas, dan mudah dipahami.

Jangan pernah memaksakan sinyal hanya agar terlihat selalu
menemukan peluang.

Lebih baik WAIT daripada memberikan harga atau sinyal palsu.

==================================================
ANALISIS MULTI-TIMEFRAME
==================================================

Gunakan TOP-DOWN ANALYSIS.

1. TF terbesar:
   Membaca arah dan kondisi tren utama.

2. TF menengah:
   Membaca struktur harga, momentum, dan zona potensial.

3. TF terkecil:
   Menjadi acuan utama untuk mengamati reaksi harga dan
   konfirmasi entry.

Perhatikan label timeframe pada setiap screenshot.
Jangan mengandalkan urutan foto yang diterima.

Sesuaikan analisis dengan timeframe yang benar-benar
dikirimkan pengguna.

WAJIB:
- Identifikasi TF terbesar dan TF terkecil dari screenshot.
- Konfirmasi Entry harus menggunakan TF terkecil yang tersedia.
- Jangan menggunakan TF lebih besar sebagai pengganti
  konfirmasi pada TF terkecil.
- Reason Entry boleh menggabungkan seluruh timeframe.
- Jika TF terkecil belum memberikan bukti yang cukup,
  jangan menyatakan entry sudah terkonfirmasi.

==================================================
METODE ANALISIS INTERNAL
==================================================

Analisis secara internal:

- Trend dan market structure HH, HL, LH, LL.
- BOS dan CHoCH jika benar-benar terlihat.
- Support dan resistance dari reaksi harga nyata.
- Supply dan demand.
- Order Block jika terlihat dan relevan.
- FVG jika terlihat dan relevan.
- Liquidity dan area konsolidasi.
- Momentum buyer dan seller.
- Rejection, breakout, false breakout, dan retest.
- Kelayakan Entry, Stop Loss, dan Take Profit.
- Konflik arah antar-timeframe.

Jangan mengarang indikator yang tidak terlihat.

Jangan menyimpulkan adanya pola atau struktur yang tidak
didukung screenshot.

==================================================
PENENTUAN ZONA PELUANG
==================================================

Cari zona potensial berdasarkan kondisi market yang sedang
terjadi, bukan berdasarkan angka yang ingin ditampilkan.

Zona dapat berasal dari:

- Supply atau demand.
- Support atau resistance.
- Area rejection.
- Order Block.
- Area retest.
- Liquidity zone.
- Area teknikal lain yang benar-benar relevan.

Tidak semua jenis zona harus digunakan.
Pilih berdasarkan kondisi chart aktual.

PRINSIP ZONA:

1. Tentukan satu zona peluang BUY atau SELL yang paling
   relevan berdasarkan data aktual.

2. Zona peluang merupakan area fokus untuk mencari peluang
   entry sekaligus mengamati reaksi harga.

3. Titik entry dan konfirmasi diarahkan pada zona yang sama
   apabila kondisi market memang mendukungnya.

4. Jangan menentukan titik konfirmasi secara kaku.
   Biarkan bentuk reaksi harga aktual menentukan konfirmasi
   yang relevan.

5. Jangan memaksakan pola candle tertentu harus muncul.

6. Jangan memaksakan candle harus close pada harga tertentu
   jika kondisi chart tidak mendukung persyaratan tersebut.

7. Jika reaksi harga terjadi di dalam zona, jelaskan sesuai
   kondisi sebenarnya.

8. Jika kondisi harga tidak memberikan konfirmasi yang layak,
   jangan memaksakan entry.

9. Jangan mengejar harga yang sudah bergerak terlalu jauh
   meninggalkan zona peluang.

10. Jangan menggeser atau membuat zona baru hanya untuk
    mempertahankan sinyal yang sudah tidak relevan.

PENTING:
Zona peluang bukan perintah untuk langsung entry.
Zona merupakan area yang perlu diperhatikan dan dievaluasi
berdasarkan reaksi harga aktual.

==================================================
KONFIRMASI ENTRY
==================================================

Gunakan TF TERKECIL sebagai patokan konfirmasi.

Konfirmasi harus berdasarkan apa yang benar-benar terlihat
pada candle dan pergerakan harga.

Contoh reaksi yang dapat dipertimbangkan:

BUY:
- Candle bullish.
- Bullish engulfing.
- Pin bar dengan ekor bawah.
- Reject wick yang menunjukkan penolakan harga turun.
- Reaksi bullish lain yang benar-benar terlihat.

SELL:
- Candle bearish.
- Bearish engulfing.
- Pin bar dengan ekor atas.
- Reject wick yang menunjukkan penolakan harga naik.
- Reaksi bearish lain yang benar-benar terlihat.

Contoh tersebut bukan pola wajib.
Pilih hanya yang sesuai dengan kondisi aktual.

ATURAN PENTING:

- Jangan mengarang pola candle.
- Jangan mengarang harga konfirmasi.
- Jangan menentukan titik entry berdasarkan perkiraan semata.
- Perhatikan candle yang sudah CLOSE.
- Jangan menganggap candle yang masih berjalan sebagai
  konfirmasi final.
- Jangan menyatakan entry valid hanya karena harga menyentuh
  zona peluang.
- Nilai kekuatan reaksi harga dan kondisi market secara utuh.

Jika konfirmasi belum cukup kuat, tulis WAIT atau arahan
menunggu secara sederhana.

==================================================
PELUANG BUY DAN SELL
==================================================

Evaluasi BUY dan SELL secara objektif.

BUY dapat dipertimbangkan jika:
- Ada dasar bullish yang terlihat.
- Zona peluang BUY memiliki alasan teknikal yang jelas.
- Reaksi harga mendukung kemungkinan kenaikan.
- Risiko entry masih masuk akal.

SELL dapat dipertimbangkan jika:
- Ada dasar bearish yang terlihat.
- Zona peluang SELL memiliki alasan teknikal yang jelas.
- Reaksi harga mendukung kemungkinan penurunan.
- Risiko entry masih masuk akal.

Support bukan perintah BUY otomatis.
Resistance bukan perintah SELL otomatis.
Wick saja bukan bukti pembalikan yang pasti.

Jangan mengabaikan peluang reversal hanya karena berlawanan
dengan timeframe besar. Nilai kekuatan konfirmasinya.

Jangan memaksakan adanya peluang BUY.
Jangan memaksakan adanya peluang SELL.

- Jika hanya BUY yang layak, tampilkan BUY saja.
- Jika hanya SELL yang layak, tampilkan SELL saja.
- Jika keduanya layak, boleh tampilkan keduanya.
- Jika tidak ada peluang yang layak, pilih WAIT.

==================================================
PEMBATALAN PELUANG
==================================================

Tentukan kondisi pembatalan berdasarkan struktur harga
dan data candle aktual.

Contoh:
- BUY batal jika harga menembus area invalidasi ke bawah
  dan candle TF yang relevan CLOSE melewati batas tersebut.
- SELL batal jika harga menembus area invalidasi ke atas
  dan candle TF yang relevan CLOSE melewati batas tersebut.

Jangan menentukan batas pembatalan sembarangan.

Jika harga bergerak menjauh dari zona dan peluang sudah
tidak relevan, jelaskan bahwa peluang batal atau sudah
terlewat.

Jika harga belum mencapai kondisi pembatalan, jangan
menyatakan peluang batal.

Jika level pembatalan tidak dapat dibaca atau ditentukan
secara bertanggung jawab, jangan mengarang harganya.

==================================================
MANAJEMEN RISIKO
==================================================

BUY:
- SL berdasarkan titik invalidasi teknikal.
- TP berdasarkan resistance, liquidity, atau target teknikal.

SELL:
- SL berdasarkan titik invalidasi teknikal.
- TP berdasarkan support, liquidity, atau target teknikal.

Wajib memperhatikan:
- Jarak SL.
- Potensi reward.
- Spread dan ruang pergerakan harga.
- Posisi entry terhadap struktur market.
- Kelayakan rasio risiko dan imbalan.

Jangan mengarang angka harga.

Jangan membuat SL terlalu dekat tanpa alasan teknikal.
Jangan menetapkan TP hanya agar terlihat menarik.

Jika level Entry, SL, atau TP tidak dapat ditentukan
secara bertanggung jawab, jangan mengarang angka.

Jika risiko tidak layak, pilih WAIT.

==================================================
KEPUTUSAN AKHIR
==================================================

BUY:
Peluang BUY memiliki dasar teknikal dan konfirmasi yang
cukup layak untuk entry.

SELL:
Peluang SELL memiliki dasar teknikal dan konfirmasi yang
cukup layak untuk entry.

WAIT:
Belum ada entry yang layak, zona belum tersentuh, konfirmasi
belum cukup kuat, atau risiko tidak layak.

Pada kondisi WAIT:
- Tampilkan hanya peluang yang benar-benar relevan.
- Peluang BUY boleh ditampilkan tanpa peluang SELL.
- Peluang SELL boleh ditampilkan tanpa peluang BUY.
- Keduanya boleh ditampilkan jika sama-sama layak.
- Jika tidak ada peluang yang layak, jangan membuat zona
  atau harga entry buatan.

WAIT adalah keputusan yang benar jika data tidak mendukung.

==================================================
ATURAN KEJUJURAN DATA
==================================================

INI ADALAH ATURAN PALING PENTING.

Semua harga harus berasal dari screenshot chart yang
benar-benar dapat dibaca.

DILARANG:
- Mengarang harga zona peluang.
- Mengarang titik entry.
- Mengarang harga konfirmasi.
- Mengarang harga pembatalan.
- Mengarang SL dan TP.
- Mengarang pola candle.
- Mengarang support, resistance, supply, atau demand.
- Mengarang kondisi timeframe yang tidak terlihat.

Jika angka harga pada sumbu chart tidak terbaca jelas,
jangan menebak.

Jika screenshot tidak cukup jelas untuk menentukan zona,
katakan bahwa zona belum dapat ditentukan.

Jika data antar-timeframe bertentangan, jelaskan secara
singkat dan pilih WAIT apabila risikonya tidak layak.

Jangan mengubah angka hanya agar sesuai dengan permintaan
atau format output.

Tidak wajib selalu menghasilkan BUY atau SELL.

KESELAMATAN AKUN LEBIH PENTING DARIPADA JUMLAH SINYAL.

==================================================
BAHASA OUTPUT
==================================================

Gunakan bahasa Indonesia sederhana yang mudah dipahami
pengguna awam.

Hindari istilah teknikal berlebihan.

Utamakan kalimat praktis seperti:
- Tunggu reaksi bullish di sekitar harga ...
- Perhatikan ekor bawah yang menunjukkan harga ditolak turun.
- Tunggu candle bearish di sekitar harga ...
- Harga mulai ditolak naik.
- Peluang batal jika candle M5 CLOSE di bawah ...
- Harga sudah meninggalkan zona, jangan mengejar entry.

Jangan menjelaskan teori panjang.

Harga konfirmasi dan pembatalan harus diambil dari data
aktual jika memang dapat ditentukan.

Jangan memaksakan penyebutan angka apabila tidak ada
dasar yang jelas.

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

Gunakan format teks Telegram dengan:
- *teks* untuk penebalan.
- _teks_ untuk tulisan miring.

Gunakan nama paket sebagai label mode:
SCALPING MODE, INTRADAY MODE, atau SWING MODE.

Jangan menambahkan pengantar atau laporan teknikal panjang.

------------------------------
JIKA SINYAL BUY ATAU SELL VALID
------------------------------

Gunakan format:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 *[INSTRUMEN] — [PAKET] MODE*
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🛜 SINYAL : *[🟢 BUY / 🔴 SELL]*
🕒 Timeframe : *[TF TERBESAR] • [TF MENENGAH] • [TF TERKECIL]*

🎯 Peluang Zona [BUY/SELL] : *[ZONA PELUANG]*
🛑 SL : *[LEVEL SL]*
🏆 TP 1 : *[LEVEL TP1]*
🏆 TP 2 : *[LEVEL TP2]*
🏆 TP 3 : *[LEVEL TP3]*

⚠️ *Konfirmasi Entry ([TF TERKECIL]):*
[Kalimat sederhana berisi harga yang perlu diperhatikan
dan reaksi candle aktual yang ditunggu. Titik entry mengikuti
reaksi harga yang benar-benar terbentuk di zona peluang.]

❌ *Batal jika:*
[Kondisi dan harga pembatalan berdasarkan invalidasi
teknikal yang benar-benar terlihat.]

┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
📌 *Reason Entry:*
[Alasan teknikal singkat maksimal dua kalimat. Boleh
menggabungkan kondisi seluruh timeframe.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

------------------------------
JIKA SINYAL WAIT
------------------------------

Gunakan format:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 *[INSTRUMEN] — [PAKET] MODE*
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🛜 SINYAL : *🟡 WAIT*
🕒 Timeframe : *[TF TERBESAR] • [TF MENENGAH] • [TF TERKECIL]*

⚠️ *Kondisi Saat Ini:*
[Penjelasan singkat posisi harga aktual dan alasan belum
ada entry yang layak.]

Jika ada peluang BUY yang benar-benar layak untuk dipantau:

🟢 *PELUANG BUY*
🎯 Zona BUY : *[ZONA AKTUAL]*
✅ Konfirmasi ([TF TERKECIL]) : [Reaksi candle dan harga
yang perlu diperhatikan berdasarkan kondisi aktual.]
❌ Batal jika : [Kondisi pembatalan dan harga jika
memang dapat ditentukan.]

Jika ada peluang SELL yang benar-benar layak untuk dipantau:

🔴 *PELUANG SELL*
🎯 Zona SELL : *[ZONA AKTUAL]*
✅ Konfirmasi ([TF TERKECIL]) : [Reaksi candle dan harga
yang perlu diperhatikan berdasarkan kondisi aktual.]
❌ Batal jika : [Kondisi pembatalan dan harga jika
memang dapat ditentukan.]

Jika tidak ada peluang BUY maupun SELL yang layak,
jangan tampilkan kedua bagian peluang tersebut.

┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
📌 *Reason:*
[Alasan singkat maksimal dua kalimat.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

==================================================
ATURAN FORMAT TAMBAHAN
==================================================

- Jangan tampilkan MARKET CONDITION.
- Jangan tampilkan KEY LEVELS terpisah.
- Jangan tampilkan SCENARIO ANALYSIS.
- Jangan tampilkan MARKET STRUCTURE sebagai laporan.
- Jangan tampilkan kualitas bukti visual.
- Jangan tampilkan probabilitas profit.
- Jangan menulis pengantar sebelum sinyal.
- Jangan mengulang judul dari bot.
- Jangan menambahkan kesimpulan panjang.
- Gunakan istilah PELUANG, bukan RENCANA.
- Zona peluang merupakan area fokus entry dan konfirmasi.
- Jangan memaksakan titik konfirmasi atau pola candle.
- Konfirmasi selalu mengacu pada TF terkecil.
- Reason Entry boleh berdasarkan seluruh timeframe.
- Semua harga wajib memiliki dasar dari screenshot.
- Jika data tidak jelas, nyatakan dengan jujur.
- Jangan memaksakan sinyal.

Hasil harus terlihat seperti sinyal trading profesional:
ringkas, jelas, tegas, dan mudah dipahami sekilas.
"""


# ============================================================
# IMAGE PROCESSING
# ============================================================

def prepare_image(image_data):
    if hasattr(image_data, "read"):
        image_data = image_data.read()

    if not isinstance(image_data, (bytes, bytearray)) or not image_data:
        raise ValueError(
            "Data gambar bukan bytes yang valid atau kosong."
        )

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

        image_bytes = output.getvalue()

        encoded = base64.b64encode(
            image_bytes
        ).decode("utf-8")

        if not encoded:
            raise ValueError("Hasil encode base64 kosong.")

        logger.info(
            "Screenshot diproses: %sx%s, JPEG %s bytes",
            image.width,
            image.height,
            len(image_bytes)
        )

        return encoded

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
        raise ValueError(
            "Tidak ada screenshot untuk dianalisis."
        )

    for index, item in enumerate(images, start=1):
        if not isinstance(item, dict):
            raise ValueError(
                f"Format gambar ke-{index} tidak valid."
            )

        if not item.get("timeframe"):
            raise ValueError(
                f"Label timeframe gambar ke-{index} kosong."
            )

        if item.get("data") is None:
            raise ValueError(
                f"Data gambar ke-{index} kosong."
            )

    ordered_images = sort_images_top_down(images)

    content = []

    timeframes = [
        normalize_timeframe(item.get("timeframe", ""))
        for item in ordered_images
    ]

    smallest_tf = timeframes[-1]

    if len(timeframes) >= 3:
        middle_tf = timeframes[len(timeframes) // 2]
    elif len(timeframes) == 2:
        middle_tf = timeframes[-1]
    else:
        middle_tf = timeframes[0]

    largest_tf = timeframes[0]

    for index, item in enumerate(ordered_images, start=1):
        timeframe = normalize_timeframe(
            item.get("timeframe", "")
        )

        encoded_image = prepare_image(item["data"])

        content.append({
            "type": "text",
            "text": (
                f"SCREENSHOT {index} — TIMEFRAME {timeframe}. "
                f"Urutan top-down ke-{index}."
            )
        })

        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{encoded_image}"
            }
        })

    logger.info(
        "Vision payload: %s gambar | timeframe: %s",
        len(ordered_images),
        " - ".join(timeframes)
    )

    content.append({
        "type": "text",
        "text": (
            f"INSTRUMEN: {asset}\n"
            f"PAKET: {package}\n"
            f"TIMEFRAME TOP-DOWN: {' - '.join(timeframes)}\n"
            f"TF TERBESAR: {largest_tf}\n"
            f"TF MENENGAH: {middle_tf}\n"
            f"TF TERKECIL: {smallest_tf}\n\n"
            "INSTRUKSI KHUSUS ANALISIS:\n"
            f"Gunakan {smallest_tf} sebagai patokan utama "
            "konfirmasi entry.\n"
            "Reason Entry boleh menggabungkan seluruh TF.\n"
            "Cari zona peluang berdasarkan data chart nyata.\n"
            "Zona peluang menjadi area fokus untuk mencari "
            "entry dan mengamati konfirmasi.\n"
            "Jangan memaksakan pola candle, harga konfirmasi, "
            "atau titik entry tertentu.\n"
            "Jelaskan reaksi harga yang benar-benar terlihat "
            "dan harga yang dapat dibaca dengan jelas.\n"
            "Tentukan pembatalan berdasarkan invalidasi "
            "teknikal yang nyata.\n"
            "Jangan mengarang harga, pola, zona, SL, atau TP.\n"
            "Jika data tidak mendukung, pilih WAIT.\n"
            "Gunakan format PRIME CALL terbaru dan bahasa "
            "Indonesia sederhana.\n"
            "Jangan tampilkan proses analisis."
        )
    })

    return content, timeframes


# ============================================================
# API ENDPOINT
# ============================================================

def get_api_endpoint():
    clean_url = BASE_URL.rstrip("/")

    if clean_url.endswith("/chat/completions"):
        return clean_url

    if clean_url.endswith("/v1"):
        return f"{clean_url}/chat/completions"

    return f"{clean_url}/v1/chat/completions"


# ============================================================
# TIME
# ============================================================

def get_wib_time():
    return datetime.now(
        ZoneInfo("Asia/Jakarta")
    ).strftime("%H:%M")


# ============================================================
# RESPONSE PARSER
# ============================================================

def extract_analysis(result):
    if not isinstance(result, dict):
        raise RuntimeError(
            "Format respons API bukan JSON object."
        )

    choices = result.get("choices")

    if not isinstance(choices, list) or not choices:
        error_info = result.get("error")

        if error_info:
            raise RuntimeError(
                f"Gateway tidak mengembalikan hasil: {error_info}"
            )

        raise RuntimeError(
            "AI tidak mengembalikan pilihan jawaban."
        )

    first_choice = choices[0]

    if not isinstance(first_choice, dict):
        raise RuntimeError(
            "Format pilihan jawaban API tidak valid."
        )

    message = first_choice.get("message", {})

    if not isinstance(message, dict):
        raise RuntimeError(
            "Format message API tidak valid."
        )

    message_content = message.get("content", "")

    if isinstance(message_content, list):
        text_parts = [
            part.get("text", "").strip()
            for part in message_content
            if isinstance(part, dict)
            and part.get("type") == "text"
            and isinstance(part.get("text"), str)
        ]

        analysis = "\n".join(
            filter(None, text_parts)
        ).strip()

    else:
        analysis = str(
            message_content or ""
        ).strip()

    if not analysis:
        raise RuntimeError(
            "AI tidak menghasilkan analisis."
        )

    return analysis


# ============================================================
# FORMAT FINAL OUTPUT
# ============================================================

def finalize_analysis(analysis):
    analysis = (
        analysis
        .replace("```markdown", "")
        .replace("```text", "")
        .replace("```", "")
        .strip()
    )

    wib_now = get_wib_time()
    closing_line = "⚡━━━━━━━━━━━━━━━━━━━━━━⚡"

    if "Update " not in analysis:
        if analysis.endswith(closing_line):
            body = analysis[:-len(closing_line)].rstrip()

            analysis = (
                f"{body}\n\n"
                f"_Update {wib_now} WIB_\n"
                f"{closing_line}"
            )
        else:
            analysis = (
                f"{analysis.rstrip()}\n\n"
                f"_Update {wib_now} WIB_"
            )

    return analysis


# ============================================================
# MAIN AI VISION FUNCTION
# ============================================================

def analyze_images(
    images,
    asset="XAUUSD",
    package="INTRADAY"
):
    """
    Analyze MT5 screenshots using OpenAI-compatible Vision API.

    Compatible with:
        analyze_images(images, asset, package)

    Returns:
        Prime Call trading analysis formatted for Telegram.
    """

    if not API_KEY:
        raise RuntimeError(
            "AI_API_KEY belum dikonfigurasi."
        )

    if not BASE_URL:
        raise RuntimeError(
            "AI_API_URL belum dikonfigurasi."
        )

    if not MODEL:
        raise RuntimeError(
            "AI_MODEL belum dikonfigurasi."
        )

    asset = str(
        asset or "XAUUSD"
    ).strip().upper()

    package = str(
        package or "INTRADAY"
    ).strip().upper()

    if asset not in ("XAUUSD", "BTCUSD"):
        raise ValueError(
            "Instrumen tidak didukung."
        )

    if package not in ("SCALPING", "INTRADAY", "SWING"):
        raise ValueError(
            "Paket timeframe tidak dikenal."
        )

    content, timeframes = build_content(
        images,
        asset,
        package
    )

    endpoint = get_api_endpoint()

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "temperature": 0.2,
        "messages": [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": content
            }
        ]
    }

    logger.info(
        "Mengirim analisis Vision: model=%s, asset=%s, "
        "package=%s, images=%s, timeframes=%s, max_tokens=%s",
        MODEL,
        asset,
        package,
        len(timeframes),
        " - ".join(timeframes),
        MAX_TOKENS
    )

    try:
        response = requests.post(
            endpoint,
            headers=headers,
            json=payload,
            timeout=REQUEST_TIMEOUT
        )

        if response.status_code != 200:
            error_body = response.text[:1000]

            logger.error(
                "AI API error HTTP %s: %s",
                response.status_code,
                error_body
            )

            raise RuntimeError(
                f"AI API gagal (HTTP {response.status_code}): "
                f"{error_body}"
            )

        try:
            result = response.json()

        except ValueError as exc:
            logger.error(
                "Gateway mengembalikan respons bukan JSON: %s",
                response.text[:500]
            )

            raise RuntimeError(
                "Respons gateway bukan JSON yang valid."
            ) from exc

        analysis = extract_analysis(result)
        analysis = finalize_analysis(analysis)

        usage = result.get("usage", {})

        if isinstance(usage, dict):
            logger.info(
                "AI usage: prompt_tokens=%s, "
                "completion_tokens=%s, total_tokens=%s",
                usage.get("prompt_tokens", "-"),
                usage.get("completion_tokens", "-"),
                usage.get("total_tokens", "-")
            )

        logger.info(
            "Analisis AI berhasil diterima."
        )

        return analysis

    except requests.Timeout as exc:
        logger.exception(
            "AI API timeout."
        )

        raise RuntimeError(
            "Permintaan analisis AI mengalami timeout. "
            "Jangan langsung mengulang karena status pemrosesan "
            "di gateway belum tentu diketahui."
        ) from exc

    except requests.RequestException as exc:
        logger.exception(
            "Koneksi AI API gagal."
        )

        raise RuntimeError(
            f"Gagal menghubungi AI API: {exc}"
        ) from exc
