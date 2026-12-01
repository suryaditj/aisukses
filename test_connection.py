
import os
import sys
import requests


# =========================================================
# CONFIGURATION
# =========================================================

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
AI_API_KEY = os.getenv("AI_API_KEY")
AI_API_URL = os.getenv("AI_API_URL", "").rstrip("/")
AI_MODEL = os.getenv("AI_MODEL", "claude-opus-5-5")

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_REPOSITORY = os.getenv("GITHUB_REPOSITORY")

TIMEOUT = 45

RESULTS = []


# =========================================================
# TEST RESULT
# =========================================================

def report(name, success, detail):

    status = "BERHASIL" if success else "GAGAL"

    print(f"\n[{status}] {name}")
    print(detail)

    RESULTS.append(success)


# =========================================================
# TELEGRAM CONNECTION
# =========================================================

def test_telegram():

    if not TELEGRAM_TOKEN:
        report(
            "TELEGRAM",
            False,
            "TELEGRAM_BOT_TOKEN belum tersedia."
        )
        return

    url = (
        f"https://api.telegram.org/"
        f"bot{TELEGRAM_TOKEN}/getMe"
    )

    try:

        response = requests.get(
            url,
            timeout=TIMEOUT
        )

        response.raise_for_status()

        data = response.json()

        if not data.get("ok"):
            raise RuntimeError("Telegram API tidak mengembalikan status OK.")

        bot = data["result"]

        report(
            "TELEGRAM",
            True,
            f"Nama bot: {bot.get('first_name')}\n"
            f"Username: @{bot.get('username')}\n"
            "Token Telegram valid."
        )

    except Exception as error:

        report(
            "TELEGRAM",
            False,
            f"Koneksi gagal: {error}"
        )


# =========================================================
# GITHUB CONNECTION
# =========================================================

def test_github():

    if not GITHUB_TOKEN or not GITHUB_REPOSITORY:

        report(
            "GITHUB",
            False,
            "GITHUB_TOKEN atau GITHUB_REPOSITORY belum tersedia."
        )
        return

    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    repo_url = (
        f"https://api.github.com/repos/"
        f"{GITHUB_REPOSITORY}"
    )

    state_url = (
        f"{repo_url}/contents/state.json"
    )

    try:

        repo_response = requests.get(
            repo_url,
            headers=headers,
            timeout=TIMEOUT
        )

        repo_response.raise_for_status()

        repo_data = repo_response.json()

        state_response = requests.get(
            state_url,
            headers=headers,
            timeout=TIMEOUT
        )

        if state_response.status_code == 200:

            state_detail = "state.json ditemukan."

        elif state_response.status_code == 404:

            state_detail = (
                "state.json belum tersedia. "
                "File akan dibuat saat sesi pertama disimpan."
            )

        else:

            state_response.raise_for_status()

        report(
            "GITHUB",
            True,
            f"Repository: {repo_data.get('full_name')}\n"
            f"Visibility: {'Private' if repo_data.get('private') else 'Public'}\n"
            f"{state_detail}"
        )

    except Exception as error:

        report(
            "GITHUB",
            False,
            f"Koneksi gagal: {error}"
        )


# =========================================================
# OLAGON AI GATEWAY CONNECTION
# =========================================================

def test_ai_gateway():

    if not AI_API_KEY or not AI_API_URL:

        report(
            "OLAGON AI",
            False,
            "AI_API_KEY atau AI_API_URL belum tersedia."
        )
        return

    if AI_API_URL.endswith("/v1/messages"):

        endpoint = AI_API_URL

    else:

        endpoint = AI_API_URL + "/v1/messages"

    headers = {
        "x-api-key": AI_API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    payload = {
        "model": AI_MODEL,
        "max_tokens": 100,
        "messages": [
            {
                "role": "user",
                "content": (
                    "Balas tepat dengan tulisan: "
                    "API BERHASIL"
                )
            }
        ],
    }

    try:

        response = requests.post(
            endpoint,
            headers=headers,
            json=payload,
            timeout=TIMEOUT
        )

        if not response.ok:

            detail = response.text[:1000]

            raise RuntimeError(
                f"HTTP {response.status_code}: {detail}"
            )

        data = response.json()

        text_blocks = [
            item.get("text", "")
            for item in data.get("content", [])
            if item.get("type") == "text"
        ]

        answer = "\n".join(text_blocks).strip()

        if not answer:

            raise RuntimeError(
                "Gateway merespons tetapi tidak memberikan teks."
            )

        report(
            "OLAGON AI",
            True,
            f"Endpoint: {endpoint}\n"
            f"Model: {AI_MODEL}\n"
            f"Respons AI: {answer}"
        )

    except Exception as error:

        report(
            "OLAGON AI",
            False,
            f"Koneksi atau pengujian model gagal: {error}"
        )


# =========================================================
# MAIN TEST
# =========================================================

def main():

    print("=" * 45)
    print("AI TRADING ANALYST - CONNECTION TEST")
    print("=" * 45)

    test_telegram()
    test_github()
    test_ai_gateway()

    print("\n" + "=" * 45)
    print("RINGKASAN PENGUJIAN")
    print("=" * 45)

    passed = sum(RESULTS)
    total = len(RESULTS)

    print(f"Berhasil: {passed}/{total}")
    print(f"Gagal: {total - passed}/{total}")

    if passed == total:

        print("\nSEMUA KONEKSI BERHASIL.")
        sys.exit(0)

    else:

        print("\nADA KONEKSI YANG BELUM BERHASIL.")
        sys.exit(1)


if __name__ == "__main__":
    main()
