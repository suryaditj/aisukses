
import os
import json
import base64
import time
import requests

GITHUB_TOKEN = os.environ["GITHUB_TOKEN"]
GITHUB_REPOSITORY = os.environ["GITHUB_REPOSITORY"]

FILE_PATH = "state.json"

API_URL = (
    f"https://api.github.com/repos/"
    f"{GITHUB_REPOSITORY}/contents/{FILE_PATH}"
)

HEADERS = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}


def load_sessions():
    response = requests.get(
        API_URL,
        headers=HEADERS,
        timeout=30
    )

    if response.status_code == 404:
        return {}

    response.raise_for_status()

    decoded = base64.b64decode(
        response.json()["content"]
    )

    return json.loads(decoded.decode("utf-8"))


def save_sessions(sessions):
    content = json.dumps(
        sessions,
        ensure_ascii=False,
        indent=2
    )

    encoded = base64.b64encode(
        content.encode("utf-8")
    ).decode("utf-8")

    for attempt in range(5):
        current = requests.get(
            API_URL,
            headers=HEADERS,
            timeout=30
        )

        payload = {
            "message": "Update bot sessions",
            "content": encoded,
        }

        if current.status_code == 200:
            payload["sha"] = current.json()["sha"]
        elif current.status_code != 404:
            current.raise_for_status()

        response = requests.put(
            API_URL,
            headers=HEADERS,
            json=payload,
            timeout=30
        )

        if response.status_code in (200, 201):
            return True

        if response.status_code not in (409, 422):
            response.raise_for_status()

        time.sleep(1 + attempt)

    raise RuntimeError("Gagal menyimpan sesi setelah 5 percobaan.")
