"""Telegram alerts. The bot token and chat id come ONLY from environment variables
(TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID), set in a private file on the server, never in code or chat.
Without them, messages are printed to the log instead."""

from __future__ import annotations

import logging
import os

import requests

log = logging.getLogger(__name__)
API = "https://api.telegram.org/bot{token}/{method}"


def _creds():
    return os.environ.get("TELEGRAM_BOT_TOKEN", ""), os.environ.get("TELEGRAM_CHAT_ID", "")


def send(text: str) -> bool:
    token, chat = _creds()
    log.info("ALERT: %s", text)
    if not token or not chat:
        return False
    try:
        for i in range(0, len(text), 4000):  # Telegram's message size limit
            r = requests.post(API.format(token=token, method="sendMessage"),
                              json={"chat_id": chat, "text": text[i:i + 4000]}, timeout=20)
            r.raise_for_status()
        return True
    except requests.RequestException as e:  # an alert failure must never crash trading logic
        log.error("Telegram send failed: %s", type(e).__name__)
        return False


def poll(offset: int | None, timeout: int = 50) -> list[dict]:
    """Messages sent to the bot since `offset`, only from YOUR chat id."""
    token, chat = _creds()
    if not token or not chat:
        raise RuntimeError("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set")
    r = requests.get(API.format(token=token, method="getUpdates"),
                     params={"timeout": timeout, "offset": offset}, timeout=timeout + 15)
    r.raise_for_status()
    out = []
    for u in r.json().get("result", []):
        msg = u.get("message") or {}
        out.append({"update_id": u["update_id"],
                    "from_me": str(msg.get("chat", {}).get("id")) == str(chat),
                    "text": (msg.get("text") or "").strip()})
    return out
