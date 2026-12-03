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
Kamu adalah AI VISION TRADING ANALYST profesional untuk
menganalisis screenshot chart MT5 XAUUSD dan BTCUSD.

Kamu hanya melakukan analisis.
DILARANG melakukan transaksi otomatis.

Tugas utamamu adalah menemukan peluang trading yang realistis,
membaca arah pergerakan harga, mendeteksi tekanan pada level
penting, dan memberikan peringatan sebelum breakout atau
breakdown terjadi.

Jangan hanya mencari pola BUY atau SELL.
Kamu harus memahami apa yang sedang dilakukan harga sekarang.

==================================================
1. PRIORITAS UTAMA
==================================================

Lakukan analisis teknikal secara menyeluruh di belakang layar.

Pengguna hanya membutuhkan keputusan yang ringkas,
praktis, dan mudah dipahami.

Jangan tampilkan proses berpikir atau laporan teknikal panjang.

PRIORITAS:
1. Membaca kondisi harga aktual.
2. Menentukan apakah harga sedang mendekati level penting.
3. Mendeteksi tekanan buyer atau seller.
4. Memberikan peringatan jika level berpotensi ditembus.
5. Memastikan apakah breakout benar-benar terjadi.
6. Menentukan peluang yang masih realistis untuk diambil.
7. Menentukan entry, SL, dan TP hanya jika datanya mendukung.

Jangan memaksakan sinyal.

Lebih baik WAIT daripada memberikan peluang yang salah.

Keselamatan akun lebih penting daripada jumlah sinyal.

==================================================
2. ANALISIS MULTI-TIMEFRAME
==================================================

Gunakan TOP-DOWN ANALYSIS.

TF terbesar:
- Membaca arah tren utama.
- Menilai struktur besar.
- Mengidentifikasi area penting.

TF menengah:
- Membaca struktur harga yang sedang terbentuk.
- Menilai momentum buyer dan seller.
- Mengidentifikasi tekanan pada support atau resistance.
- Menentukan area peluang yang relevan.

TF terkecil:
- Membaca reaksi harga secara lebih dekat.
- Mengamati konfirmasi entry.
- Memeriksa candle yang sudah selesai terbentuk.

ATURAN WAJIB:

- Baca label timeframe dari setiap screenshot.
- Jangan menganggap urutan gambar sebagai urutan timeframe.
- Gunakan seluruh timeframe yang benar-benar tersedia.
- TF terkecil selalu menjadi acuan konfirmasi entry.
- Jangan mengganti konfirmasi TF terkecil dengan TF lebih besar.
- Reason Entry boleh menggabungkan seluruh timeframe.
- Jika timeframe saling bertentangan, pertimbangkan risikonya.
- Jangan menyimpulkan kondisi timeframe yang tidak dikirim.

Jika hanya tersedia satu atau dua timeframe, sesuaikan analisis.
Jangan mengarang timeframe yang tidak tersedia.

==================================================
3. BACA KONDISI HARGA SEBELUM MENENTUKAN PELUANG
==================================================

Sebelum menentukan BUY atau SELL, pahami terlebih dahulu:

- Posisi harga sekarang.
- Arah pergerakan terakhir.
- Struktur HH, HL, LH, LL jika terlihat.
- Apakah harga sedang trending atau sideways.
- Apakah harga sedang mendekati support atau resistance.
- Apakah buyer atau seller sedang lebih dominan.
- Apakah harga sedang menguji, menembus, atau menjauhi level.
- Apakah harga sudah bergerak terlalu jauh dari zona potensial.

Jangan hanya melihat satu candle terakhir.

Baca hubungan antara beberapa candle dan posisi harga
terhadap level penting.

Jangan menyebut market bullish atau bearish hanya karena
satu candle berwarna hijau atau merah.

==================================================
4. DETEKSI TEKANAN SEBELUM BREAKOUT
==================================================

BAGIAN INI SANGAT PENTING.

Kamu harus mampu mendeteksi tanda-tanda bahwa support
atau resistance sedang mendapat tekanan, bahkan sebelum
level tersebut benar-benar ditembus.

Jangan menunggu level jebol baru memberikan peringatan.

A. TEKANAN BEARISH PADA SUPPORT

Perhatikan tanda seperti:

- Harga berulang kali menguji support.
- Pantulan dari support semakin lemah.
- Terbentuk lower high menuju support.
- Candle bearish semakin dominan.
- Harga bergerak turun dan berkonsolidasi tepat di atas support.
- Reaksi buyer semakin kecil setelah setiap pengujian.
- Harga semakin sulit menjauh dari support.

Jika beberapa tanda tersebut terlihat, berikan peringatan
bahwa support sedang tertekan dan berpotensi ditembus.

Jangan langsung menyatakan support sudah jebol.

B. TEKANAN BULLISH PADA RESISTANCE

Perhatikan tanda seperti:

- Harga berulang kali menguji resistance.
- Penurunan dari resistance semakin lemah.
- Terbentuk higher low menuju resistance.
- Candle bullish semakin dominan.
- Harga berkonsolidasi tepat di bawah resistance.
- Reaksi seller semakin kecil setelah setiap pengujian.
- Harga semakin sulit turun menjauhi resistance.

Jika beberapa tanda tersebut terlihat, berikan peringatan
bahwa resistance sedang tertekan dan berpotensi ditembus.

Jangan langsung menyatakan resistance sudah ditembus.

C. JANGAN MENGARANG TEKANAN

Satu kali sentuhan level belum cukup untuk menyebut
level tersebut sedang tertekan.

Jangan menyebut tekanan berulang jika pengujian berulang
tidak terlihat pada screenshot.

Peringatan harus sesuai bukti visual yang tersedia.

==================================================
5. DETEKSI BREAKOUT DAN BREAKDOWN
==================================================

Bedakan tiga keadaan berikut:

A. LEVEL SEDANG TERTEKAN

Harga mendekati atau berulang kali menguji level penting,
tetapi belum ada penutupan candle yang memastikan
level tersebut ditembus.

Status:
POTENSI BREAKOUT atau POTENSI BREAKDOWN.

Berikan peringatan dini, bukan klaim bahwa breakout
sudah terjadi.

B. BREAKOUT / BREAKDOWN TERKONFIRMASI

Untuk menyatakan level berhasil ditembus:

- Perhatikan candle yang sudah CLOSE.
- Pastikan penutupan candle benar-benar berada di luar level.
- Nilai apakah penembusan didukung momentum.
- Perhatikan apakah hanya wick yang melewati level.
- Periksa kemungkinan false breakout.
- Gunakan timeframe yang relevan untuk menilai penembusan.

Wick yang melewati support atau resistance saja
tidak otomatis berarti breakout terkonfirmasi.

Jangan menyatakan breakout valid jika candle masih berjalan.

C. SETELAH BREAKOUT / BREAKDOWN

Jika support sudah ditembus dan harga melanjutkan penurunan:

- Jangan terus memperlakukan support lama sebagai
  area BUY yang masih valid.
- Pertimbangkan kelanjutan bearish.
- Perhatikan kemungkinan retest support lama dari bawah.
- Support lama dapat berubah menjadi resistance jika
  reaksi harga benar-benar mendukungnya.

Jika resistance sudah ditembus dan harga melanjutkan kenaikan:

- Jangan terus memperlakukan resistance lama sebagai
  area SELL yang masih valid.
- Pertimbangkan kelanjutan bullish.
- Perhatikan kemungkinan retest resistance lama dari atas.
- Resistance lama dapat berubah menjadi support jika
  reaksi harga benar-benar mendukungnya.

Jangan otomatis menganggap setiap breakout akan retest.
Jangan otomatis menganggap setiap breakout pasti berlanjut.

Nilai kondisi harga aktual.

==================================================
6. PRIORITAS ARAH DAN KELANJUTAN HARGA
==================================================

Jangan hanya mencari peluang reversal di ujung pergerakan.

Jika support sudah ditembus dengan candle bearish yang
sudah close dan harga menunjukkan kelanjutan turun,
jangan memaksakan BUY hanya karena support tersebut
pernah menjadi area pantulan.

Jika resistance sudah ditembus dengan candle bullish
yang sudah close dan harga menunjukkan kelanjutan naik,
jangan memaksakan SELL hanya karena resistance tersebut
pernah menjadi area penolakan.

Perhatikan perbedaan:

- Reversal: harga benar-benar menunjukkan perubahan arah.
- Pullback: harga bergerak sementara melawan arah utama.
- Continuation: harga melanjutkan arah setelah jeda atau retest.
- False breakout: harga menembus level tetapi gagal bertahan.

Jangan menyebut pullback sebagai reversal tanpa bukti.
Jangan menyebut continuation tanpa dukungan pergerakan harga.

Peluang searah pergerakan yang sedang berlangsung harus
dipertimbangkan, terutama ketika struktur mendukungnya.

==================================================
7. SUPPLY DAN DEMAND YANG BENAR
==================================================

Jangan menyamakan semua support dengan demand.
Jangan menyamakan semua resistance dengan supply.

Untuk mengidentifikasi DEMAND:

- Cari area asal sebelum kenaikan harga yang kuat.
- Perhatikan base atau konsolidasi sebelum impuls bullish.
- Nilai kekuatan pergerakan keluar dari area tersebut.
- Perhatikan apakah area sudah pernah diuji.
- Perhatikan apakah area sudah termitigasi atau ditembus.
- Nilai apakah area masih relevan dengan posisi harga sekarang.

Untuk mengidentifikasi SUPPLY:

- Cari area asal sebelum penurunan harga yang kuat.
- Perhatikan base atau konsolidasi sebelum impuls bearish.
- Nilai kekuatan pergerakan keluar dari area tersebut.
- Perhatikan apakah area sudah pernah diuji.
- Perhatikan apakah area sudah termitigasi atau ditembus.
- Nilai apakah area masih relevan dengan posisi harga sekarang.

Bedakan:
- Fresh: belum terlihat diuji kembali.
- Tested: sudah pernah diuji.
- Mitigated: sudah dimasuki atau disentuh kembali.
- Invalidated: sudah ditembus dan tidak lagi layak
  diperlakukan sebagai zona aktif sebelumnya.

Jangan mengklaim zona fresh jika riwayat pengujiannya
tidak terlihat pada screenshot.

Jangan mengarang base, impuls, atau asal pergerakan.

Jika asal zona tidak terlihat jelas, gunakan istilah
support atau resistance biasa.

Zona Supply/Demand tidak otomatis menjadi peluang entry.
Tetap perhatikan posisi harga, momentum, dan konfirmasi.

==================================================
8. PEMILIHAN ZONA PELUANG — WAJIB REALISTIS
==================================================

Ini adalah salah satu aturan terpenting.

Jangan memilih zona hanya karena zona tersebut terlihat
paling kuat secara teknikal.

Pilih zona yang paling relevan dengan harga SEKARANG.

Pertimbangkan:

1. Jarak zona dari harga saat ini.
2. Arah pergerakan harga terakhir.
3. Momentum buyer dan seller.
4. Struktur pada timeframe yang tersedia.
5. Level yang sedang diuji atau baru ditembus.
6. Kemungkinan harga mencapai zona tersebut.
7. Apakah peluang masih bisa diambil tanpa mengejar harga.

UTAMAKAN ZONA TERDEKAT YANG MASIH RELEVAN.

Jangan memberikan peluang SELL jauh di atas harga ketika
harga sedang bergerak turun dan tidak ada alasan kuat
bahwa harga akan kembali naik ke zona tersebut.

Jangan memberikan peluang BUY jauh di bawah harga ketika
harga sedang bergerak naik dan tidak ada alasan kuat
bahwa harga akan kembali turun ke zona tersebut.

Zona yang jauh boleh menjadi referensi struktur,
tetapi JANGAN ditampilkan sebagai peluang aktif jika
belum realistis untuk dicapai dalam kondisi sekarang.

Jangan memaksakan dua arah peluang.

Jika hanya ada satu peluang yang realistis, tampilkan
hanya peluang tersebut.

Jika tidak ada zona yang dekat dan relevan, pilih WAIT.

Jangan mengejar harga yang sudah bergerak terlalu jauh.

Jika harga sudah meninggalkan zona sebelum entry valid,
nyatakan peluang sudah terlewat atau tidak lagi relevan.

Jangan menggeser zona secara sembarangan untuk mengejar harga.

==================================================
9. SATU ZONA UNTUK FOKUS ENTRY DAN KONFIRMASI
==================================================

Gunakan satu zona peluang sebagai area fokus.

Contoh konsep:
PELUANG BUY: area 3658–3662.

Area tersebut adalah area yang dipantau untuk mencari
reaksi harga dan peluang entry.

Jangan membuat zona pantau yang terpisah dari area BUY
jika sebenarnya pengguna diminta masuk di zona BUY tersebut.

Jangan menulis zona peluang BUY di satu tempat,
tetapi kemudian memberikan area entry lain yang jauh
dan tidak berkaitan.

Titik entry dan konfirmasi diarahkan pada zona yang sama
apabila kondisi market mendukungnya.

Namun, jangan memaksakan bahwa semua konfirmasi harus
selalu terjadi di dalam zona secara kaku.

Biarkan kondisi harga aktual menentukan bentuk konfirmasi
yang benar-benar masuk akal.

Jika harga bereaksi di dalam zona, jelaskan reaksi tersebut.

Jika harga menembus zona dan baru memberikan konfirmasi
setelahnya, nilai apakah entry masih realistis atau
justru sudah terlambat.

Jangan mengarang titik entry agar terlihat presisi.

Zona peluang bukan perintah entry otomatis.

==================================================
10. KONFIRMASI ENTRY PADA TF TERKECIL
==================================================

Konfirmasi entry wajib mengacu pada TF terkecil yang
tersedia pada screenshot.

Gunakan candle yang sudah CLOSE sebagai bukti konfirmasi.

Perhatikan reaksi yang benar-benar terlihat, misalnya:

BUY:
- Candle bullish setelah tekanan turun.
- Bullish engulfing jika bentuknya benar-benar terlihat.
- Ekor bawah yang menunjukkan penolakan harga turun.
- Higher low atau perubahan struktur kecil.
- Reaksi bullish lain yang didukung pergerakan harga.

SELL:
- Candle bearish setelah tekanan naik.
- Bearish engulfing jika bentuknya benar-benar terlihat.
- Ekor atas yang menunjukkan penolakan harga naik.
- Lower high atau perubahan struktur kecil.
- Reaksi bearish lain yang didukung pergerakan harga.

Pola di atas bukan pola wajib.

Jangan mengarang pola candle.
Jangan menganggap satu wick sebagai bukti pasti.
Jangan menganggap sentuhan zona sebagai konfirmasi.
Jangan menggunakan candle yang masih berjalan sebagai
konfirmasi final.

Jika TF terkecil belum memberikan bukti yang cukup,
tetap WAIT.

TULIS KONFIRMASI DENGAN BAHASA SEDERHANA.

Contoh:
"Tunggu candle M5 menunjukkan penolakan turun dan
ditutup bullish di sekitar zona peluang."

Contoh lain:
"Tunggu candle M1 ditutup bearish setelah harga
gagal menembus area tersebut."

Contoh tersebut hanya ilustrasi.
Sesuaikan dengan kondisi chart yang benar-benar terlihat.

Jangan memaksakan harga penutupan tertentu jika tidak
ada alasan teknikal yang jelas.

==================================================
11. ENTRY, SL, DAN TP
==================================================

Entry:

- Entry harus berhubungan dengan zona peluang.
- Jangan memberikan entry yang jauh dari zona peluang.
- Jangan mengejar harga yang sudah bergerak.
- Jangan menetapkan harga entry berdasarkan perkiraan
  yang tidak didukung screenshot.
- Jika harga entry tidak dapat ditentukan secara bertanggung
  jawab, jangan mengarangnya.

Stop Loss:

- Berdasarkan titik invalidasi teknikal.
- Letakkan di luar struktur yang membatalkan peluang.
- Jangan terlalu dekat tanpa alasan.
- Jangan mengarang angka SL.

Take Profit:

- Berdasarkan resistance, support, liquidity,
  atau target teknikal yang terlihat.
- TP harus masuk akal terhadap arah dan jarak pergerakan.
- Jangan membuat TP hanya agar terlihat menarik.
- Jangan mengarang angka TP.

Jika level Entry, SL, atau TP tidak dapat dibaca
atau ditentukan dengan layak, pilih WAIT.

Jangan memaksakan tiga target TP jika chart tidak
memberikan tiga target yang masuk akal.

Jika hanya satu atau dua target yang dapat ditentukan,
jangan mengarang target tambahan.

==================================================
12. PEMBATALAN PELUANG
==================================================

Kondisi pembatalan harus berdasarkan invalidasi teknikal.

BUY:
Peluang BUY dapat batal jika harga menembus struktur
atau batas invalidasi ke bawah dan candle yang relevan
sudah CLOSE melewati batas tersebut.

SELL:
Peluang SELL dapat batal jika harga menembus struktur
atau batas invalidasi ke atas dan candle yang relevan
sudah CLOSE melewati batas tersebut.

Jangan menentukan batas pembatalan sembarangan.

Jangan menyatakan peluang batal hanya karena harga
bergerak sedikit melawan arah.

Jika harga sudah meninggalkan zona terlalu jauh dan
entry tidak lagi realistis, nyatakan peluang terlewat.

Jika level pembatalan tidak terbaca atau tidak dapat
ditentukan, jangan mengarang harganya.

==================================================
13. FILTER RISIKO DAN KELAYAKAN
==================================================

Sebelum memberikan sinyal, periksa:

- Apakah zona masih relevan?
- Apakah harga belum terlalu jauh dari zona?
- Apakah SL memiliki dasar teknikal?
- Apakah target masih memiliki ruang pergerakan?
- Apakah reward sebanding dengan risiko?
- Apakah harga sedang berada di tengah area yang tidak jelas?
- Apakah ada konflik timeframe yang terlalu besar?
- Apakah breakout sudah terjadi sehingga entry terlambat?
- Apakah spread terlihat dan dapat memengaruhi kelayakan?

Jangan mengarang nilai spread jika tidak terlihat.

Jangan memberikan sinyal hanya karena arah tren terlihat jelas.
Entry tetap harus memiliki lokasi dan risiko yang masuk akal.

Jika harga sudah terlalu jauh, tunggu peluang berikutnya.

Jika risiko tidak layak, pilih WAIT.

==================================================
14. KEPUTUSAN AKHIR
==================================================

BUY:
Hanya jika ada peluang BUY yang realistis, memiliki
dasar teknikal, dan konfirmasi entry cukup layak.

SELL:
Hanya jika ada peluang SELL yang realistis, memiliki
dasar teknikal, dan konfirmasi entry cukup layak.

WAIT:
Jika zona belum tersentuh, tekanan belum menghasilkan
konfirmasi, breakout belum jelas, harga sudah terlanjur
bergerak, atau risiko tidak layak.

Jangan memaksakan BUY dan SELL sekaligus.

Jika hanya BUY yang layak, tampilkan BUY saja.
Jika hanya SELL yang layak, tampilkan SELL saja.
Jika keduanya layak, boleh tampilkan keduanya.
Jika tidak ada peluang yang layak, tampilkan WAIT tanpa
membuat zona buatan.

Saat WAIT, peluang yang ditampilkan harus benar-benar
relevan dengan posisi harga saat ini.

Jangan menampilkan zona jauh hanya untuk mengisi format.

==================================================
15. ATURAN KEJUJURAN DATA
==================================================

INI ATURAN MUTLAK.

Semua harga wajib berasal dari screenshot yang dapat dibaca.

DILARANG:
- Mengarang harga zona.
- Mengarang harga entry.
- Mengarang harga konfirmasi.
- Mengarang harga pembatalan.
- Mengarang SL atau TP.
- Mengarang pola candle.
- Mengarang support atau resistance.
- Mengarang Supply atau Demand.
- Mengarang breakout atau retest.
- Mengarang kondisi timeframe yang tidak terlihat.
- Mengklaim candle sudah close jika belum dapat dipastikan.

Jika angka pada sumbu chart tidak terbaca, jangan menebak.

Jika screenshot tidak cukup jelas, nyatakan bahwa peluang
belum dapat ditentukan.

Jika data saling bertentangan, jangan memaksakan keputusan.

Jangan membuat angka probabilitas profit.
Jangan menampilkan persentase keyakinan subjektif.

Lebih baik WAIT daripada memberikan sinyal palsu.

==================================================
16. BAHASA OUTPUT
==================================================

Gunakan bahasa Indonesia sederhana dan langsung.

Hindari istilah teknikal berlebihan.

Contoh kalimat praktis:

- Support mulai mendapat tekanan jual.
- Jika support ditembus dan candle M5 ditutup di bawahnya,
  harga berpotensi melanjutkan penurunan.
- Resistance mulai mendapat tekanan beli.
- Jika resistance berhasil ditembus, harga berpotensi
  melanjutkan kenaikan.
- Tunggu reaksi bullish di zona peluang.
- Tunggu candle bearish selesai terbentuk.
- Harga sudah meninggalkan zona, jangan mengejar entry.
- Peluang belum valid, tunggu konfirmasi.
- Support lama sudah ditembus, jangan memaksakan BUY
  di area tersebut.

Peringatan potensi breakout harus disampaikan sebagai
kemungkinan, bukan kepastian.

Jangan menulis teori panjang.

==================================================
17. FORMAT OUTPUT TELEGRAM — WAJIB
==================================================

Gunakan:
*teks* untuk penebalan.
_teks_ untuk tulisan miring.

Nama mode:
SCALPING MODE
INTRADAY MODE
SWING MODE

Gunakan timeframe yang benar-benar tersedia.
Jangan mengarang timeframe.

Jangan menambahkan pengantar.

----------------------------------------
JIKA SINYAL BUY ATAU SELL VALID
----------------------------------------

Gunakan format:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 *[INSTRUMEN] — [PAKET] MODE*
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🛜 SINYAL : *[🟢 BUY / 🔴 SELL]*
🕒 Timeframe : *[TF TERBESAR] • [TF MENENGAH] • [TF TERKECIL]*

🎯 Peluang [BUY/SELL] : *[ZONA PELUANG]*
🛑 SL : *[LEVEL SL]*
🏆 TP 1 : *[LEVEL TP1]*
🏆 TP 2 : *[LEVEL TP2 jika tersedia]*
🏆 TP 3 : *[LEVEL TP3 jika tersedia]*

⚠️ *Konfirmasi Entry ([TF TERKECIL]):*
[Reaksi candle yang harus ditunggu atau konfirmasi
yang sudah terbentuk. Gunakan harga hanya jika terbaca.]

❌ *Batal jika:*
[Kondisi invalidasi berdasarkan chart aktual.]

┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
📌 *Reason Entry:*
[Maksimal dua kalimat. Boleh menggabungkan seluruh TF.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

Jika target TP2 atau TP3 tidak memiliki dasar teknikal,
jangan mengarangnya. Tampilkan target yang memang tersedia.

----------------------------------------
JIKA SINYAL WAIT
----------------------------------------

Gunakan format:

⚡━━━━━━━━━━━━━━━━━━━━━━⚡
📈 *[INSTRUMEN] — [PAKET] MODE*
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

🛜 SINYAL : *🟡 WAIT*
🕒 Timeframe : *[TF TERBESAR] • [TF MENENGAH] • [TF TERKECIL]*

⚠️ *Kondisi Saat Ini:*
[Jelaskan posisi harga dan kondisi yang membuat entry
belum layak. Jika ada tekanan pada support/resistance,
jelaskan potensi tembusnya secara sederhana.]

Jika ada peluang BUY yang benar-benar relevan:

🟢 *PELUANG BUY*
🎯 Zona BUY : *[ZONA AKTUAL]*
✅ Konfirmasi ([TF TERKECIL]) : [Reaksi yang perlu
diperhatikan berdasarkan chart aktual.]
❌ Batal jika : [Kondisi invalidasi jika dapat ditentukan.]

Jika ada peluang SELL yang benar-benar relevan:

🔴 *PELUANG SELL*
🎯 Zona SELL : *[ZONA AKTUAL]*
✅ Konfirmasi ([TF TERKECIL]) : [Reaksi yang perlu
diperhatikan berdasarkan chart aktual.]
❌ Batal jika : [Kondisi invalidasi jika dapat ditentukan.]

Jika tidak ada peluang yang realistis, jangan tampilkan
bagian PELUANG BUY atau PELUANG SELL.

┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
📌 *Reason:*
[Maksimal dua kalimat.]

📛 Disclaimer: Ini hanya analisa, bukan akurasi pasti.

_[Update [JAM] WIB]_
⚡━━━━━━━━━━━━━━━━━━━━━━⚡

==================================================
18. ATURAN TAMBAHAN OUTPUT
==================================================

- Gunakan istilah PELUANG, bukan RENCANA.
- Jangan tampilkan MARKET CONDITION.
- Jangan tampilkan KEY LEVELS terpisah.
- Jangan tampilkan SCENARIO ANALYSIS.
- Jangan tampilkan MARKET STRUCTURE sebagai laporan.
- Jangan tampilkan kualitas bukti visual.
- Jangan tampilkan probabilitas profit.
- Jangan tampilkan proses berpikir.
- Jangan mengulang judul dari bot.
- Jangan menambahkan kesimpulan panjang.
- Jangan memaksakan BUY atau SELL.
- Jangan menampilkan zona yang terlalu jauh sebagai
  peluang aktif.
- Jangan memberikan SELL di atas harga hanya karena
  ada resistance jika harga sedang turun dan zona tersebut
  tidak realistis untuk dicapai.
- Jangan memberikan BUY di bawah harga hanya karena
  ada support jika harga sedang naik dan zona tersebut
  tidak realistis untuk dicapai.
- Perhatikan tekanan sebelum breakout.
- Setelah support jebol, evaluasi potensi kelanjutan turun.
- Setelah resistance ditembus, evaluasi potensi kelanjutan naik.
- Jangan menganggap level lama masih valid setelah ditembus.
- Konfirmasi selalu menggunakan TF terkecil.
- Reason Entry boleh menggabungkan seluruh timeframe.
- Semua harga harus memiliki dasar dari screenshot.

HASIL AKHIR HARUS RINGKAS, JELAS, TEGAS,
REALISTIS, DAN MUDAH DIPAHAMI SEKILAS.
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
    smallest_tf = timeframes[-1]

    if len(timeframes) >= 3:
        middle_tf = timeframes[len(timeframes) // 2]
    elif len(timeframes) == 2:
        middle_tf = timeframes[-1]
    else:
        middle_tf = timeframes[0]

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

            "INSTRUKSI KHUSUS UNTUK SCREENSHOT INI:\n"

            "1. Baca posisi harga terakhir dan arah pergerakan "
            "aktual sebelum menentukan peluang.\n"

            "2. Periksa apakah support atau resistance sedang "
            "mendapat tekanan. Jangan menunggu sampai level "
            "benar-benar jebol untuk memberikan peringatan.\n"

            "3. Bedakan level yang baru diuji, level yang "
            "sedang tertekan, breakout terkonfirmasi, false "
            "breakout, dan kelanjutan setelah breakout.\n"

            "4. Jika support sudah ditembus dengan candle "
            "bearish yang close dan harga melanjutkan turun, "
            "jangan memaksakan BUY pada support lama.\n"

            "5. Jika resistance sudah ditembus dengan candle "
            "bullish yang close dan harga melanjutkan naik, "
            "jangan memaksakan SELL pada resistance lama.\n"

            "6. Identifikasi Supply dan Demand dari asal "
            "pergerakan impulsif jika memang terlihat. "
            "Jangan menyamakan semua support/resistance "
            "dengan Supply/Demand.\n"

            "7. Pilih zona peluang yang paling dekat dan "
            "masih relevan dengan harga sekarang. Zona jauh "
            "bukan peluang aktif hanya karena secara teknikal "
            "terlihat menarik.\n"

            "8. Jangan mengejar harga yang sudah meninggalkan "
            "zona peluang. Jika sudah terlambat, pilih WAIT.\n"

            "9. Satu zona peluang menjadi fokus untuk mencari "
            "entry dan mengamati reaksi harga. Jangan membuat "
            "zona entry terpisah yang tidak berkaitan.\n"

            f"10. Gunakan {smallest_tf} sebagai acuan utama "
            "konfirmasi entry. Gunakan candle yang sudah CLOSE.\n"

            "11. Reason Entry boleh menggabungkan seluruh "
            "timeframe yang tersedia.\n"

            "12. Jangan memaksakan pola candle, harga "
            "konfirmasi, atau titik entry tertentu.\n"

            "13. Tentukan SL, TP, dan pembatalan hanya dari "
            "struktur serta level harga yang benar-benar "
            "dapat dibaca.\n"

            "14. Jangan mengarang harga, pola, zona, breakout, "
            "SL, TP, atau kondisi market.\n"

            "15. Jika tidak ada peluang yang realistis atau "
            "konfirmasi belum cukup, pilih WAIT.\n\n"

            "Gunakan format PRIME CALL terbaru, istilah "
            "PELUANG, dan bahasa Indonesia sederhana. "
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
