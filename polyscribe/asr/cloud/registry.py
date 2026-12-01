"""Katalog provider cloud + factory.

Kenapa registry alih-alih if-else di selector: (a) GUI perlu iterate metadata
(nama, harga, kapabilitas) untuk membangun dropdown & kartu info; (b) menambah
provider = tambah satu entri, tak menyentuh selector di beberapa tempat.

Harga per jam sengaja diletakkan di sini SEBAGAI HINT — bukan billing engine.
Nilai = perkiraan tier pay-as-you-go per September 2026; user harus verifikasi
di situs vendor sebelum memilih. Perubahan harga vendor tak akan memecahkan
apa pun, cuma menampilkan hint yang basi.
"""

from dataclasses import dataclass, field
from typing import Callable, Optional

from ... import i18n


@dataclass
class ProviderInfo:
    """Metadata provider untuk GUI. Tak memuat state runtime."""
    key: str                              # slug utk keystore (mis. "deepgram")
    needs_key: bool = True                # False = provider gratis (no auth)
    has_diarization: bool = False         # kapabilitas provider (INFO)
    has_timestamps: bool = True           # kalau False, PolyScribe generate pseudo
    price_hint_per_hour_usd: float = 0.0  # 0 = gratis / tak tahu
    # --- batas keras per-request (2026-09-21) ---
    # max_size_mb: 0 = tak dibatasi (upload utuh); >0 = batas TOTAL yg dilihat
    # provider. Adapter dgn `auto_chunks=True` otomatis pecah, jadi batas ini
    # tetap tercapai per-chunk & user tak perlu khawatir soal ukuran total.
    max_size_mb: float = 0.0
    # max_duration_s: 0 = tak dibatasi. Kalau adapter chunk otomatis, ini batas
    # per-CHUNK; kalau tidak, ini batas TOTAL file.
    max_duration_s: float = 0.0
    # True = adapter kita pecah file besar otomatis (Groq/OpenAI); False = upload
    # utuh, batas keras = batas provider (Deepgram/AssemblyAI/Azure/Google Cloud).
    auto_chunks: bool = False

    # --- teks tampilan: ada di i18n.py supaya ikut bahasa UI ---
    def _text(self, name: str) -> str:
        key = f"provider.{self.key}.{name}"
        return i18n.t(key) if i18n.has(key) else ""

    @property
    def display_name(self) -> str:        # nama untuk dropdown UI
        return self._text("display_name")

    @property
    def languages(self) -> str:           # ringkas: "EN/AR/ID" dll
        return self._text("languages")

    @property
    def notes(self) -> str:               # 1-2 kalimat tradeoff
        return self._text("notes")

    @property
    def recommendation(self) -> str:      # mengapa user pilih ini
        return self._text("recommendation")

    @property
    def warn_notes(self) -> str:
        """Peringatan yang layak ditampilkan bahkan bila file sah (boleh kosong)."""
        return self._text("warn_notes")


# Registry disusun urut rekomendasi: bebas biaya dulu (buat coba-coba), lalu
# murah-cepat, lalu premium. Tidak alfabetis — urutan ini yg tampil di dropdown.
_PROVIDERS: list[ProviderInfo] = [
    ProviderInfo(
        key="google_web",
        needs_key=False,
        has_diarization=False,
        has_timestamps=False,
        price_hint_per_hour_usd=0.0,
        # Chunk 30 dtk otomatis; batas per-chunk ~1 mnt sebelum timeout.
        auto_chunks=True,
        max_duration_s=0,   # per-chunk 30 dtk aman; total bebas
        max_size_mb=0,
    ),
    ProviderInfo(
        key="groq",
        needs_key=True,
        has_diarization=False,
        has_timestamps=True,
        price_hint_per_hour_usd=0.04,
        # Chunk 5 mnt otomatis (WAV 16k mono ~1.9 MB/mnt = 9.6 MB, aman < 25 MB).
        auto_chunks=True,
        max_size_mb=25.0,     # batas Groq per request; chunker pastikan chunk < ini
        max_duration_s=0,     # per-chunk 5 mnt aman; total bebas
    ),
    ProviderInfo(
        key="deepgram",
        needs_key=True,
        has_diarization=True,
        has_timestamps=True,
        price_hint_per_hour_usd=0.26,
        # Upload utuh, batas resmi Deepgram: 2 GB / 10 jam per file.
        auto_chunks=False,
        max_size_mb=2048.0,
        max_duration_s=36000.0,   # 10 jam
    ),
    ProviderInfo(
        key="openai_whisper",
        needs_key=True,
        has_diarization=False,
        has_timestamps=True,
        price_hint_per_hour_usd=0.36,
        auto_chunks=True,
        max_size_mb=25.0,
        max_duration_s=0,
    ),
    ProviderInfo(
        key="assemblyai",
        needs_key=True,
        has_diarization=True,
        has_timestamps=True,
        price_hint_per_hour_usd=0.37,
        # Batas resmi AssemblyAI: 5 GB / 10 jam per file.
        auto_chunks=False,
        max_size_mb=5120.0,
        max_duration_s=36000.0,
    ),
    ProviderInfo(
        key="azure_speech",
        needs_key=True,
        has_diarization=True,
        has_timestamps=True,
        price_hint_per_hour_usd=1.00,
        # Fast Transcription API: 200 MB / 2 jam per request.
        # Untuk file lebih besar butuh Batch Transcription (perlu Blob Storage) —
        # tak diimplementasi di adapter ini.
        auto_chunks=False,
        max_size_mb=200.0,
        max_duration_s=7200.0,    # 2 jam
    ),
    ProviderInfo(
        key="google_cloud",
        needs_key=True,
        has_diarization=True,
        has_timestamps=True,
        price_hint_per_hour_usd=0.96,
        # Batas KERAS API v2 recognize inline: 10 MB body / 60 dtk audio.
        # Untuk file lebih panjang HARUS pakai BatchRecognize + GCS URI —
        # tak diimplementasi (butuh Cloud Storage bucket + auth ADC).
        auto_chunks=False,
        max_size_mb=10.0,
        max_duration_s=60.0,
    ),
]

_PROVIDER_MAP = {p.key: p for p in _PROVIDERS}


def list_providers() -> list[ProviderInfo]:
    """Semua provider terdaftar, urutan rekomendasi (bukan alfabet)."""
    return list(_PROVIDERS)


def get_provider_info(key: str) -> Optional[ProviderInfo]:
    return _PROVIDER_MAP.get(key)


def build_backend(key: str, config):
    """Factory: instansiasi backend dari nama provider.

    Import ditunda ke sini supaya `import polyscribe` tak menyeret paket cloud
    (mis. speech_recognition) kalau tak dipakai. Kalau modul adapter gagal
    di-import (dep hilang), lempar RuntimeError dgn pesan yg jelas."""
    if key not in _PROVIDER_MAP:
        raise ValueError(f"Provider cloud tak dikenal: {key}")
    try:
        if key == "google_web":
            from .google_web import GoogleWebSpeechBackend
            return GoogleWebSpeechBackend(config)
        if key == "groq":
            from .groq import GroqWhisperBackend
            return GroqWhisperBackend(config)
        if key == "deepgram":
            from .deepgram import DeepgramNovaBackend
            return DeepgramNovaBackend(config)
        if key == "openai_whisper":
            from .openai_whisper import OpenAIWhisperBackend
            return OpenAIWhisperBackend(config)
        if key == "assemblyai":
            from .assemblyai import AssemblyAIBackend
            return AssemblyAIBackend(config)
        if key == "azure_speech":
            from .azure_speech import AzureSpeechBackend
            return AzureSpeechBackend(config)
        if key == "google_cloud":
            from .google_cloud import GoogleCloudSpeechBackend
            return GoogleCloudSpeechBackend(config)
    except ImportError as e:
        raise RuntimeError(
            f"Backend cloud '{key}' butuh dependency tambahan. "
            f"Jalankan: pip install -r requirements-cloud.txt\n\nDetail: {e}"
        )
    raise ValueError(f"Provider terdaftar tapi factory belum diimplementasi: {key}")


__all__ = ["ProviderInfo", "list_providers", "get_provider_info", "build_backend"]
