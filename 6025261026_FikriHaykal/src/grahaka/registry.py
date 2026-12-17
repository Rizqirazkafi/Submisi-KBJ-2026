"""Receiver command registry."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Spec:
    name: str
    short: str
    long: str
    example: str


SPECS = [
    Spec("doctor", "Cek token dan koneksi", "getMe tanpa mencetak token.", "grahaka doctor"),
    Spec("serve", "Jalankan FastAPI", "Host dan port bisa diganti.", "grahaka serve --host 127.0.0.1 --port 8000"),
    Spec("bot", "Jalankan bot", "polling untuk laptop, webhook bersama serve.", "grahaka bot --mode polling"),
    Spec("webhook set", "Pasang webhook", "URL HTTPS publik.", "grahaka webhook set https://example.ngrok.io"),
    Spec("webhook info", "Info webhook", "Hasil getWebhookInfo.", "grahaka webhook info"),
    Spec("webhook delete", "Hapus webhook", "Kembali ke polling.", "grahaka webhook delete"),
    Spec(
        "fetch",
        "Unduh file Telegram",
        "Debugging getFile. Stego disimpan ke data/bot_stegiano/ seperti bot; stiker biasa tidak disimpan.",
        "grahaka fetch <file_id>",
    ),
    Spec("commands", "Daftar perintah", "Ringkasan CLI penerima.", "grahaka commands"),
    Spec("docs generate", "Point at the docs", "Command details live in README.md.", "grahaka docs generate"),
]


def help_text(name: str) -> str:
    for spec in SPECS:
        if spec.name == name:
            return f"{spec.long}\n\nContoh:\n  {spec.example}"
    return name
