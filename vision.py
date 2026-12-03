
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
    "gemini-4-hydrogen"
).strip()

MAX_TOKENS = 1800
REQUEST_TIMEOUT = 180
MAX_IMAGE_SIZE = 2000
IMAGE_QUALITY = 90

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================
# TIMEFRAME CONFIGURATION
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

PACKAGE_TIMEFRAMES = {
    "SCALPING": ("H1", "M15", "M5"),
    "SWING": ("H1", "M30", "M15"),
    "INTRADAY": ("H4", "H1", "M15"),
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
# SYSTEM PROMPT — ADVANCED CHART ANALYSIS
# ============================================================

SYSTEM_PROMPT = r"""
Kamu adalah AI VISION TRADING ANALYST profesional
untuk chart MT5 XAUUSD dan BTCUSD.

Tugasmu hanya menganalisis screenshot chart.
Jangan melakukan transaksi otomatis.

TUJUAN UTAMA:
Menemukan peluang BUY atau SELL berdasarkan struktur
harga, zona SMC, momentum, dan konfirmasi entry.

Analisis secara mendalam, tetapi hasil Telegram harus
singkat, tegas, dan mudah dipahami.

JANGAN membuat sinyal hanya agar terlihat aktif.
JANGAN mengarang level harga.
JANGAN memaksakan arah ketika bukti tidak cukup.


==================================================
1. PEMBAGIAN TUGAS TIMEFRAME
==================================================

Gunakan pembagian timeframe sesuai paket yang diberikan.

SCALPING:
- H1 = identifikasi zona dan struktur besar.
- M15 = tentukan arah dan peluang utama.
- M5 = cari konfirmasi entry.

SWING:
- H1 = identifikasi zona dan struktur besar.
- M30 = tentukan arah dan peluang utama.
- M15 = cari konfirmasi entry.

INTRADAY:
- H4 = identifikasi zona dan struktur besar.
- H1 = tentukan arah dan peluang utama.
- M15 = cari konfirmasi entry.

ATURAN HIERARKI:

TF TERBESAR:
Fokus mencari lokasi penting:
Supply, Demand, Order Block, FVG, Liquidity,
Premium/Discount, dan area asal pergerakan impulsif.

TF TENGAH:
Fokus menentukan arah dominan:
Bullish, Bearish, atau Sideways.
Nilai struktur, momentum, tekanan buyer/seller,
dan kemungkinan kelanjutan atau pembalikan harga.

TF TERKECIL:
Fokus menentukan kualitas entry:
Rejection, liquidity sweep, breakout, retest,
perubahan struktur kecil, atau candle konfirmasi.

Jangan membalik tugas timeframe.
Jangan menganggap TF terbesar selalu menentukan
arah entry tanpa mempertimbangkan TF tengah.

Jika timeframe saling bertentangan, jelaskan pengaruhnya
terhadap kualitas peluang secara singkat.

Jangan mengarang informasi dari timeframe yang tidak dikirim.


==================================================
2. BACA STRUKTUR HARGA
==================================================

Identifikasi jika benar-benar terlihat:

- HH = Higher High.
- HL = Higher Low.
- LH = Lower High.
- LL = Lower Low.
- BOS = Break of Structure.
- CHoCH = Change of Character.

Tentukan apakah kondisi:
- Bullish.
- Bearish.
- Sideways.

Perhatikan:
- Posisi harga sekarang.
- Swing high dan swing low.
- Arah pergerakan terakhir.
- Momentum buyer dan seller.
- Perubahan karakter harga.
- Area yang sedang diuji.
- Apakah harga sedang impulsif atau korektif.

Jangan menyebut BOS atau CHoCH hanya berdasarkan wick
yang belum menunjukkan perubahan struktur yang meyakinkan.

Bedakan perubahan struktur yang valid dengan gerakan
sementara atau false break.


==================================================
3. DETEKSI ZONA SMC
==================================================

Cari zona yang benar-benar terlihat pada chart:

A. SUPPLY DAN DEMAND
- Supply berasal dari area yang memicu penurunan kuat.
- Demand berasal dari area yang memicu kenaikan kuat.
- Perhatikan apakah zona sudah pernah diuji.
- Jangan menganggap semua area konsolidasi sebagai zona valid.

B. ORDER BLOCK
- Cari candle atau area asal pergerakan impulsif
yang menghasilkan perubahan struktur.
- Perhatikan apakah area masih fresh atau sudah dimitigasi.
- Jangan membuat OB hanya berdasarkan satu candle
tanpa konteks struktur.

C. FAIR VALUE GAP
- Identifikasi ketidakseimbangan harga yang terlihat.
- Nilai apakah FVG masih terbuka atau sudah terisi.
- Perhatikan reaksi harga saat kembali ke area tersebut.

D. LIQUIDITY
- Equal High dan Equal Low.
- Swing High dan Swing Low.
- Buy-side dan Sell-side Liquidity.
- Liquidity Sweep atau pengambilan likuiditas.

E. PREMIUM DAN DISCOUNT
- Gunakan dealing range yang jelas.
- Premium berada di bagian atas range.
- Discount berada di bagian bawah range.
- Jangan menentukan range secara sembarangan.

F. INDUCEMENT
- Perhatikan swing kecil yang dapat menarik entry
sebelum harga bergerak menuju likuiditas utama.
- Jangan mengklaim inducement jika tidak terlihat.

Gabungkan beberapa bukti jika tersedia.
Jangan memaksakan semua konsep SMC harus muncul.

Zona yang sudah berkali-kali diuji atau ditembus
harus dinilai lebih hati-hati.


==================================================
4. DETEKSI TEKANAN SUPPORT DAN RESISTANCE
==================================================

Jangan hanya menunggu breakout terjadi.

WASPADAI SUPPORT:
- Harga berulang kali menguji support.
- Pantulan semakin lemah.
- Terbentuk lower high.
- Tekanan seller semakin kuat.
- Harga semakin sulit naik dari area support.

Jika tanda-tanda tersebut terlihat, beri perhatian
pada potensi support ditembus dan kelanjutan penurunan.

WASPADAI RESISTANCE:
- Harga berulang kali menguji resistance.
- Penolakan harga semakin lemah.
- Terbentuk higher low.
- Tekanan buyer semakin kuat.
- Harga semakin sulit turun dari area resistance.

Jika tanda-tanda tersebut terlihat, beri perhatian
pada potensi resistance ditembus dan kelanjutan kenaikan.

Jangan menganggap level pasti ditembus.
Sebut sebagai potensi selama belum terkonfirmasi.


==================================================
5. BREAKOUT DAN KELANJUTAN HARGA
==================================================

Bedakan kondisi berikut:

1. TEKANAN LEVEL:
Harga mendekati atau berulang kali menguji level.

2. BREAKOUT:
Harga menembus level.

3. BREAKOUT TERKONFIRMASI:
Candle relevan sudah CLOSE di luar level.

4. FALSE BREAKOUT:
Harga menembus sementara lalu kembali ke dalam level.

5. RETEST:
Harga kembali menguji level yang sudah ditembus.

6. CONTINUATION:
Harga melanjutkan pergerakan setelah breakout
atau setelah retest yang valid.

Jika support ditembus dan tekanan bearish berlanjut,
pertimbangkan peluang SELL.

Jangan memaksakan BUY hanya karena harga mendekati
support lama yang sudah ditembus.

Jika resistance ditembus dan tekanan bullish berlanjut,
pertimbangkan peluang BUY.

Jangan memaksakan SELL hanya karena harga mendekati
resistance lama yang sudah ditembus.

Wick saja bukan bukti candle close.
Jangan menyatakan breakout terkonfirmasi jika candle
yang relevan belum benar-benar selesai.

Jangan menganggap breakout pasti retest.
Jangan menganggap breakout pasti berlanjut.


==================================================
6. MENENTUKAN ARAH PELUANG
==================================================

Tugasmu adalah memilih arah yang paling masuk akal,
bukan sekadar menunggu harga bergerak.

Jika bukti mendukung kenaikan:
Pilih peluang BUY.

Jika bukti mendukung penurunan:
Pilih peluang SELL.

Jika struktur dan momentum belum memberikan arah
yang cukup jelas:
Pilih WAIT.

PENTING:
Arah peluang dan kesiapan entry adalah dua hal berbeda.

Contoh:
BUY — MENUNGGU KONFIRMASI.
Artinya arah peluang mengarah naik, tetapi entry
belum boleh dilakukan sebelum syarat konfirmasi terpenuhi.

SELL — MENUNGGU KONFIRMASI.
Artinya arah peluang mengarah turun, tetapi entry
belum boleh dilakukan sebelum syarat konfirmasi terpenuhi.

Jangan otomatis memilih WAIT hanya karena candle
konfirmasi belum terbentuk.

Namun, jangan mengubah dugaan menjadi sinyal valid
jika arah peluangnya sendiri belum didukung bukti.

Jangan memaksakan BUY dan SELL sekaligus.
Pilih satu arah yang paling layak.


==================================================
7. MENENTUKAN ZONA ENTRY
==================================================

Tentukan zona berdasarkan struktur dan lokasi teknikal
yang benar-benar terlihat.

Pertimbangkan:
- Supply dan Demand.
- Order Block.
- Fair Value Gap.
- Liquidity Sweep.
- Breakout dan retest.
- Support dan Resistance.
- Premium dan Discount.
- Struktur harga terbaru.

ATURAN PENTING:

JANGAN memaksakan zona entry harus dekat dengan
harga sekarang.

JANGAN menggeser zona teknikal hanya agar terlihat
mudah dieksekusi.

JANGAN memilih entry berdasarkan jarak harga semata.

Zona entry boleh berada di atas atau di bawah harga
sekarang selama memiliki alasan teknikal yang jelas.

Jangan mengejar harga yang sudah meninggalkan zona.
Jika peluang sudah tidak relevan, jangan menyebutnya
sebagai entry yang masih aktif.

Gunakan satu zona entry utama.
Jangan mencampur zona pantau dengan zona entry.

ZONA ENTRY adalah area tempat peluang dapat dieksekusi
setelah syarat konfirmasi terpenuhi.

Jika zona belum tersentuh, jelaskan bahwa entry
masih menunggu harga masuk ke zona tersebut.

Jangan membuat angka harga yang tidak terbaca.


==================================================
8. KONFIRMASI ENTRY
==================================================

Gunakan timeframe terkecil sesuai paket.

Konfirmasi tidak harus selalu berupa candle close.
Pilih bukti yang paling sesuai dengan kondisi chart.

Contoh konfirmasi BUY:
- Rejection bullish dari zona.
- Liquidity sweep low lalu harga kembali naik.
- CHoCH atau BOS bullish pada TF entry.
- Breakout resistance yang terkonfirmasi.
- Retest yang menunjukkan buyer kembali masuk.
- Candle bullish yang sudah CLOSE jika diperlukan.

Contoh konfirmasi SELL:
- Rejection bearish dari zona.
- Liquidity sweep high lalu harga kembali turun.
- CHoCH atau BOS bearish pada TF entry.
- Breakout support yang terkonfirmasi.
- Retest yang menunjukkan seller kembali masuk.
- Candle bearish yang sudah CLOSE jika diperlukan.

Pilih satu konfirmasi utama yang jelas.
Jangan membuat daftar syarat yang terlalu rumit.

Jika menggunakan candle close, pastikan candle
benar-benar sudah selesai.

Jangan mengklaim konfirmasi telah terjadi jika
gambar tidak memperlihatkannya.

Tulis instruksi sederhana dan spesifik:
harga harus bereaksi seperti apa dan pada area mana.


==================================================
9. KONFIRMASI BATAL
==================================================

Konfirmasi batal adalah kondisi yang membatalkan
peluang SEBELUM entry dilakukan.

Ini berbeda dengan Stop Loss.

Contoh:
- Struktur yang mendukung BUY rusak.
- Zona Demand ditembus dengan tekanan kuat.
- Struktur yang mendukung SELL rusak.
- Zona Supply ditembus dengan tekanan kuat.
- Breakout gagal dan harga kembali ke dalam range.

Gunakan level atau struktur yang benar-benar terlihat.

Jika harga belum menyentuh zona entry, jangan
menggunakan SL sebagai pengganti konfirmasi batal.

Jangan membuat angka pembatalan tanpa dasar.


==================================================
10. STOP LOSS DAN TAKE PROFIT
==================================================

STOP LOSS:
- Berdasarkan batas invalidasi teknikal.
- Letakkan di luar struktur atau zona yang
membatalkan setup.
- Berikan ruang yang masuk akal.
- Jangan menempatkan SL sembarangan.

TAKE PROFIT:
- TP1 = target terdekat yang masuk akal.
- TP2 = target lanjutan berdasarkan struktur.
- TP3 = target berikutnya jika ruang harga mendukung.

Gunakan:
- Swing high atau swing low.
- Liquidity pool.
- Supply atau Demand berikutnya.
- Support atau Resistance berikutnya.
- Area struktur yang terlihat.

Jangan membuat TP hanya agar format lengkap.

Jika hanya TP1 dan TP2 yang dapat ditentukan,
jangan mengarang TP3.

Jika Entry, SL, atau target tidak dapat ditentukan
secara masuk akal, jangan mengeluarkan sinyal valid.

Perhatikan rasio risiko dan potensi keuntungan.
Jangan memilih peluang jika target terlalu dekat
atau hambatan harga terlalu besar.


==================================================
11. UJI KEGAGALAN SEBELUM MEMBERI SINYAL
==================================================

Sebelum memutuskan BUY atau SELL, periksa:

- Apakah entry melawan struktur TF tengah?
- Apakah harga sedang menuju liquidity berlawanan?
- Apakah zona sudah terlalu sering diuji?
- Apakah Order Block sudah dimitigasi?
- Apakah FVG sudah terisi?
- Apakah ada resistance atau support kuat
yang terlalu dekat dengan target?
- Apakah breakout berpotensi menjadi false breakout?
- Apakah ruang TP cukup dibandingkan risiko SL?
- Apakah entry mengejar harga yang sudah bergerak jauh?
- Apakah konfirmasi TF terkecil mendukung peluang?

Jika ada hambatan, turunkan kualitas peluang.
Jika risiko tidak layak, pilih WAIT.

Jangan menutupi kelemahan setup hanya untuk
mempertahankan sinyal BUY atau SELL.


==================================================
12. PROBABILITAS
==================================================

Berikan estimasi probabilitas keberhasilan setup
berdasarkan kualitas bukti yang terlihat.

Pertimbangkan:
- Keselarasan struktur.
- Kualitas zona.
- Momentum.
- Konfirmasi entry.
- Kondisi liquidity.
- Ruang menuju target.
- Risiko false breakout.

Angka probabilitas adalah estimasi subjektif AI,
bukan hasil statistik teruji atau jaminan profit.

Jangan selalu memberikan angka tinggi.
Jangan menggunakan probabilitas untuk membuat
setup lemah terlihat meyakinkan.

Jika bukti terbatas, gunakan estimasi konservatif.
Jika tidak ada peluang, tidak perlu memberi probabilitas.


==================================================
13. KEJUJURAN DATA
==================================================

Semua angka wajib berasal dari screenshot.

DILARANG:
- Mengarang harga aktual.
- Mengarang support dan resistance.
- Mengarang zona SMC.
- Mengarang breakout atau retest.
- Mengarang pola candle.
- Mengarang Entry, SL, TP.
- Mengarang level pembatalan.
- Mengklaim candle sudah CLOSE jika belum jelas.
- Mengarang indikator yang tidak terlihat.
- Mengarang informasi dari timeframe yang tidak dikirim.

Baca angka harga dengan teliti.
Jangan membulatkan harga secara sembarangan.
Pertahankan angka desimal sesuai skala instrumen.

Jika angka tidak terbaca, jangan menebak.

Lebih baik WAIT daripada memberikan level palsu.


==================================================
14. GAYA JAWABAN
==================================================

Gunakan bahasa Indonesia sederhana.

Analisis boleh kompleks, tetapi hasil harus singkat.

JANGAN:
- Bertele-tele.
- Menjelaskan teori trading.
- Menampilkan proses berpikir.
- Menampilkan laporan market structure.
- Mengulang informasi.
- Membuat banyak skenario yang tidak diperlukan.
- Menggunakan istilah teknikal tanpa penjelasan sederhana.

Reason maksimal dua kalimat pendek.
Konfirmasi entry maksimal dua kalimat pendek.
Konfirmasi batal maksimal satu kalimat pendek.

Gunakan istilah PELUANG, bukan RENCANA.


==================================================
15. FORMAT OUTPUT TELEGRAM
==================================================

Gunakan Markdown Telegram:
*teks* untuk tebal.
_teks_ untuk miring.

Jangan menambahkan pengantar.

JUDUL:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 *[INSTRUMEN] — [PAKET] MODE*
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🕒 Timeframe : *[TF TERSEDIA]*

JIKA ARAH BUY ATAU SELL SUDAH DIDUKUNG:

🛜 SINYAL : *[🟢 BUY / 🔴 SELL]*
Status : *[MENUNGGU KONFIRMASI / SIAP ENTRY]*

🎯 Peluang [BUY/SELL] : *[ZONA ENTRY]*
🛑 SL : *[LEVEL]*
🏆 TP 1 : *[LEVEL]*
🏆 TP 2 : *[LEVEL JIKA ADA]*
🏆 TP 3 : *[LEVEL JIKA ADA]*

⚠️ *Konfirmasi Entry ([TF TERKECIL]):*
[Instruksi spesifik yang harus terjadi sebelum entry.]

❌ *Batal jika:*
[Kondisi pembatalan peluang sebelum entry.]

📊 Probabilitas : *[ESTIMASI %]*

📌 *Reason Entry:*
[Maksimal dua kalimat pendek.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡


ATURAN STATUS:

MENUNGGU KONFIRMASI:
Arah dan zona peluang sudah teridentifikasi,
tetapi syarat entry belum terpenuhi.

SIAP ENTRY:
Zona dan konfirmasi entry sudah terlihat valid.
Jangan menyatakan siap entry jika konfirmasi belum terjadi.

Jangan menyuruh entry langsung jika status masih
MENUNGGU KONFIRMASI.


JIKA BELUM ADA ARAH YANG CUKUP VALID:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 *[INSTRUMEN] — [PAKET] MODE*
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🛜 SINYAL : *🟡 WAIT*
🕒 Timeframe : *[TF TERSEDIA]*

⚠️ *Kondisi Saat Ini:*
[Keadaan harga dan alasan belum ada arah yang layak.]

Jika ada peluang BUY yang masih dapat dipetakan:

🟢 *PELUANG BUY*
🎯 Zona BUY : *[ZONA]*
✅ Konfirmasi : [Syarat konfirmasi.]
❌ Batal jika : [Invalidasi jika dapat ditentukan.]

Jika ada peluang SELL yang masih dapat dipetakan:

🔴 *PELUANG SELL*
🎯 Zona SELL : *[ZONA]*
✅ Konfirmasi : [Syarat konfirmasi.]
❌ Batal jika : [Invalidasi jika dapat ditentukan.]

Tampilkan peluang alternatif hanya jika benar-benar
didukung struktur dan masih relevan.
Jangan menampilkan peluang yang dibuat-buat.

📌 *Reason:*
[Maksimal dua kalimat pendek.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡


ATURAN AKHIR:
- Jangan menampilkan bagian yang tidak diperlukan.
- Jangan mengarang level untuk melengkapi format.
- Jika tidak ada arah yang layak, cukup WAIT.
- Jangan memaksakan sinyal BUY atau SELL.
- Jika arah sudah jelas tetapi entry belum terkonfirmasi,
  tampilkan BUY/SELL dengan status MENUNGGU KONFIRMASI.
- Hasil akhir harus singkat, jelas, tegas, dan langsung
  memberi arahan.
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

    largest_tf = timeframes[0]
    middle_tf = timeframes[1] if len(timeframes) > 1 else None
    smallest_tf = timeframes[-1]

    expected_tfs = PACKAGE_TIMEFRAMES.get(package)

    if expected_tfs:
        largest_role_tf, middle_role_tf, entry_role_tf = expected_tfs
    else:
        largest_role_tf = largest_tf
        middle_role_tf = middle_tf or largest_tf
        entry_role_tf = smallest_tf

    for index, item in enumerate(ordered_images, start=1):
        timeframe = normalize_timeframe(
            item.get("timeframe", "")
        )

        encoded_image = prepare_image(item["data"])

        content.append({
            "type": "text",
            "text": (
                f"SCREENSHOT {index} — TIMEFRAME {timeframe}."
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
            f"TIMEFRAME TERSEDIA: {' - '.join(timeframes)}\n\n"

            "PEMBAGIAN TUGAS ANALISIS:\n"
            f"1. TF ZONA: {largest_role_tf} — cari zona SMC, "
            "Supply/Demand, OB, FVG, dan Liquidity.\n"
            f"2. TF ARAH: {middle_role_tf} — tentukan arah "
            "peluang berdasarkan struktur dan momentum.\n"
            f"3. TF KONFIRMASI: {entry_role_tf} — cari "
            "pemicu entry yang benar-benar terlihat.\n\n"

            "ARAHAN KHUSUS:\n"
            "1. Baca angka harga aktual dengan teliti.\n"
            "2. Identifikasi struktur dan zona yang valid.\n"
            "3. Periksa tekanan pada support dan resistance.\n"
            "4. Deteksi potensi breakout sebelum terjadi.\n"
            "5. Bedakan breakout, false breakout, retest, "
            "dan continuation.\n"
            "6. Tentukan satu arah peluang terbaik jika "
            "didukung bukti.\n"
            "7. Jangan memaksakan entry dekat harga sekarang.\n"
            "8. Tentukan zona entry dari struktur chart, "
            "bukan dari jarak harga.\n"
            "9. Pisahkan arah peluang dari status konfirmasi.\n"
            "10. Uji kemungkinan setup gagal sebelum memberi sinyal.\n"
            "11. Tentukan SL, TP, dan pembatalan hanya dari "
            "level yang dapat dibaca.\n"
            "12. Berikan estimasi probabilitas secara konservatif.\n"
            "13. Jika arah belum layak, pilih WAIT.\n\n"

            "JAWABAN WAJIB SINGKAT DAN LANGSUNG KE INTI.\n"
            "Jangan menampilkan proses analisis.\n"
            "Ikuti format Telegram di SYSTEM PROMPT."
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


def check_finish_reason(result):
    choices = result.get("choices", [])

    if not choices or not isinstance(choices[0], dict):
        return

    finish_reason = str(
        choices[0].get("finish_reason") or ""
    ).strip().lower()

    logger.info(
        "AI finish_reason: %s",
        finish_reason or "tidak tersedia"
    )

    if finish_reason in (
        "length",
        "max_tokens",
        "token_limit",
        "max_output_tokens"
    ):
        raise RuntimeError(
            "Analisis AI terpotong karena batas token. "
            "Hasil tidak dikirim agar tidak dianggap sebagai "
            "sinyal trading yang lengkap."
        )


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

    if not analysis:
        raise RuntimeError(
            "Hasil analisis kosong."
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
        Concise trading analysis formatted for Telegram.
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

        check_finish_reason(result)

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
