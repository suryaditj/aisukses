
import os
import json
import base64
import time
import logging
import requests


# =========================================================
# CONFIGURATION
# =========================================================

GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]

GITHUB_REPOSITORY = os.environ["GITHUB_REPOSITORY"]

FILE_PATH = "state.json"

GITHUB_API = (
    f"https://api.github.com/repos/"
    f"{GITHUB_REPOSITORY}/contents/{FILE_PATH}"
)

HEADERS = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}

TIMEOUT = 30
MAX_RETRIES = 5

logger = logging.getLogger(__name__)


# =========================================================
# HTTP SESSION
# =========================================================

HTTP = requests.Session()
HTTP.headers.update(HEADERS)


# =========================================================
# LOAD STATE FROM GITHUB
# =========================================================

def load_sessions():
    """
    Mengambil state.json dari repository GitHub.

    Jika file belum tersedia, kembalikan dictionary kosong.
    """

    response = HTTP.get(
        GITHUB_API,
        timeout=TIMEOUT
    )

    if response.status_code == 404:
        logger.info(
            "state.json belum tersedia. Menggunakan sesi kosong."
        )
        return {}

    response.raise_for_status()

    try:
        result = response.json()

        encoded_content = result.get("content", "")

        if not encoded_content:
            return {}

        decoded_content = base64.b64decode(
            encoded_content
        )

        sessions = json.loads(
            decoded_content.decode("utf-8")
        )

        if not isinstance(sessions, dict):
            raise ValueError(
                "Format state.json harus berupa JSON object."
            )

        return sessions

    except Exception as error:

        logger.exception(
            "Gagal membaca state.json"
        )

        raise RuntimeError(
            f"Gagal memproses state.json: {error}"
        ) from error


# =========================================================
# SAVE STATE TO GITHUB
# =========================================================

def save_sessions(sessions):
    """
    Menyimpan seluruh sesi ke state.json.

    Mengambil SHA terbaru sebelum setiap percobaan
    untuk menangani konflik GitHub Contents API.
    """

    if not isinstance(sessions, dict):
        raise TypeError(
            "sessions harus berupa dictionary."
        )

    content = json.dumps(
        sessions,
        ensure_ascii=False,
        indent=2
    )

    encoded_content = base64.b64encode(
        content.encode("utf-8")
    ).decode("utf-8")

    for attempt in range(MAX_RETRIES):

        current = HTTP.get(
            GITHUB_API,
            timeout=TIMEOUT
        )

        payload = {
            "message": "Update AI Trading Analyst sessions",
            "content": encoded_content,
        }

        if current.status_code == 200:

            current_data = current.json()

            payload["sha"] = current_data["sha"]

        elif current.status_code != 404:

            current.raise_for_status()

        response = HTTP.put(
            GITHUB_API,
            json=payload,
            timeout=TIMEOUT
        )

        if response.status_code in (200, 201):

            logger.info(
                "Sesi berhasil disimpan ke GitHub."
            )

            return True

        if response.status_code not in (409, 422):

            logger.error(
                "GitHub save error: HTTP %s - %s",
                response.status_code,
                response.text[:1000]
            )

            response.raise_for_status()

        logger.warning(
            "Konflik penyimpanan GitHub. Percobaan %s/%s",
            attempt + 1,
            MAX_RETRIES
        )

        if attempt < MAX_RETRIES - 1:
            time.sleep(1 + attempt)

    raise RuntimeError(
        "Gagal menyimpan sesi ke GitHub setelah "
        f"{MAX_RETRIES} percobaan."
    )


# =========================================================
# STORAGE HEALTH CHECK
# =========================================================

def check_storage():
    """
    Memeriksa apakah GitHub API dapat diakses
    dan repository dapat dibaca.
    """

    try:

        sessions = load_sessions()

        logger.info(
            "GitHub storage aktif. Jumlah sesi: %s",
            len(sessions)
        )

        return True

    except Exception:

        logger.exception(
            "Pemeriksaan GitHub storage gagal."
        )

        return False
