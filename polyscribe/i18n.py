"""Teks antarmuka dalam dua bahasa (Indonesia & Inggris).

Semua teks yang tampil di GUI diambil lewat fungsi t(). Bahasa aktif disetel
sekali saat aplikasi dibuka; mengganti bahasa berlaku sesudah dibuka ulang.

Pesan CLI, baris `note` di transkrip ("=== PERINGATAN ..."), dan log SENGAJA tidak
lewat sini — tetap Bahasa Indonesia. Karena bahasa bawaan "id", modul yang dipakai
bersama CLI (validasi cloud, pesan progres) tetap berbunyi Indonesia di CLI.

Menambah kunci: wajib di KEDUA kamus (dijaga tests/test_i18n.py).
"""

import json
from pathlib import Path


DEFAULT_LANGUAGE = "id"
# Nama bahasa ditulis dalam bahasanya sendiri, supaya selalu bisa dikenali.
LANGUAGE_NAMES = {"id": "Bahasa Indonesia", "en": "English"}
# Pilihan bahasa disimpan di sini (di-.gitignore; hanya preferensi, tanpa rahasia).
SETTINGS_PATH = Path(__file__).resolve().parent.parent / "ui_settings.json"


STRINGS = {
    "id": {
        # --- jendela utama ---------------------------------------------------
        "app.title": "PolyScribe — Transkripsi Rapat",
        "tab.run": "Transkripsi",
        "tab.keys": "Backend & API Keys",
        "uilang.restart_title": "Bahasa diganti",
        "uilang.restart_body": "Bahasa baru berlaku setelah PolyScribe ditutup lalu "
                               "dibuka lagi.",
        "uilang.save_failed": "Pilihan bahasa gagal disimpan",
        "run.no_file": "Belum ada file dipilih",
        "run.pick": "Pilih file…",
        "run.backend_label": "Backend ASR:",
        "run.backend_offline": "Offline (bawaan — Whisper large-v3, tanpa internet)",
        "run.backend_cloud": "Cloud (butuh API key & internet — kualitas lebih tinggi)",
        "run.provider_label": "Provider cloud:",
        "run.gpu": "Gunakan akselerasi GPU",
        "run.lang_label": "Bahasa:",
        "asr_lang.en": "Inggris",
        "asr_lang.id": "Bahasa Indonesia",
        "asr_lang.auto": "Auto (multibahasa)",
        "run.lang_hint": "Pilih satu bahasa hanya bila rekaman MURNI bahasa itu dari "
                         "awal sampai akhir. Untuk rekaman campur (termasuk yang ada "
                         "sempilan bahasa lain) — pakai Auto.",
        "run.mode_label": "Mode pembicara:",
        "mode.accurate": "Akurat — pisah pertukaran cepat (lebih lambat)",
        "mode.fast": "Cepat — lebih cepat (pertukaran cepat bisa terlebur)",
        "mode.accurate_hint": "Akurat (pyannote): paling tepat memisahkan pembicara "
                              "yang saling menyela. Lebih lambat — untuk rekaman ~1 "
                              "jam perkirakan ~1 jam pemrosesan.",
        "mode.fast_hint": "Cepat (sherpa): jauh lebih cepat; pertukaran cepat kadang "
                          "terlebur jadi satu pembicara.",
        "run.start": "Mulai",
        "run.stop": "Stop",
        "run.ready": "Siap.",

        # --- hasil -------------------------------------------------------------
        "result.open_file": "Buka file",
        "result.open_folder": "Buka folder",
        "result.open_md": "Buka .md",
        "result.speakers": "Kenali pembicara…",
        "result.existing": "Transkrip yang sudah ada: {path}",
        "result.partial": "Parsial: {path}",
        "result.done_check": "Selesai ({count} pembicara), TAPI perlu diperiksa: {path}",
        "result.done": "Selesai ({count} pembicara): {path}",
        "result.legacy_hint": "Transkrip lama — proses ulang untuk mengenali pembicara",
        "result.no_speakers": "Tidak ada pembicara di transkrip ini.",
        "result.bad_sidecar": "Data pembicara tidak terbaca: {error}",

        # --- tahap proses --------------------------------------------------------
        "stage.load": "Memuat model",
        "stage.diarize_prep": "Menyiapkan analisis pembicara — bisa beberapa menit di "
                              "file panjang. Jangan tutup jendela",
        "stage.diarize": "Menganalisis pembicara — bisa beberapa menit di file "
                         "panjang. Jangan tutup jendela",
        "stage.transcribe": "Mentranskripsi",
        "stage.merge": "Merapikan",
        "stage.done": "Selesai",
        "status.stopping": "Menghentikan…",
        "status.stopped": "Dihentikan — transkrip parsial disimpan.",
        "status.stopped_before_asr": "Dihentikan sebelum transkripsi — tidak ada file "
                                     "yang ditulis.",
        "status.done_warn": "Selesai DENGAN PERINGATAN.",
        "status.done": "Selesai.",
        "status.failed": "Gagal.",
        "status.fell_back": "Model Akurat tak ada — memakai mode Cepat.",
        "progress.decode": "mendekode audio",
        "progress.decode_stereo": "mendekode audio (stereo)",
        "progress.load_asr": "memuat ASR ({name})",
        "progress.load_diarizer": "memuat diarization ({name})",
        "progress.ready": "model siap",
        "progress.pyannote_prep": "pyannote di {device} — jendela panjang",
        "progress.vram": "VRAM habis ({error}), pindah ke CPU & retry",
        "progress.sherpa_prep": "menjalankan segmentasi awal (bisa beberapa menit di "
                                "file panjang)",
        "diar.fallback": "Mode Akurat tak tersedia (gagal memuat pyannote), memakai "
                         "mode Cepat. [{detail}]",
        "diar.need_packages": "Mode Akurat butuh PyTorch + pyannote.audio (dependency "
                              "plan B, ~GB). Pasang: pip install -r "
                              "requirements-pyannote.txt",
        "diar.need_model": "Mode Akurat butuh model pyannote yang belum terpasang. "
                           "Jalankan: python scripts/download_models.py --only "
                           "pyannote --hf-token <T> (sekali, terima lisensi di HF "
                           "dulu).",

        # --- dialog pesan ------------------------------------------------------
        "pick.title": "Pilih file audio",
        "pick.audio": "Audio",
        "pick.all": "Semua file",
        "msg.no_file_title": "Belum ada file",
        "msg.no_file": "Pilih file audio dulu sebelum mulai.",
        "msg.no_provider_title": "Provider belum dipilih",
        "msg.no_provider": "Pilih provider cloud dulu.",
        "msg.no_key_title": "API key belum diset",
        "msg.no_key": "'{provider}' butuh API key. Buka tab 'Backend & API Keys' untuk "
                      "memasangnya.",
        "msg.limit_title": "File tak sesuai batas provider",
        "msg.warning_title": "Peringatan",
        "msg.continue": "{warning}\n\nLanjutkan?",
        "msg.fallback_title": "Beralih ke mode Cepat",
        "msg.fallback": "{reason}\n\nUntuk sekarang memakai mode Cepat (sherpa).",
        "msg.loop": "Terdeteksi kemungkinan loop/halusinasi pada transkripsi di "
                    "sekitar: {stamps}.",
        "msg.lost": "Bagian BERSUARA berikut tak punya teks sama sekali — ucapan di "
                    "situ mungkin hilang:\n{spans}",
        "msg.check_title": "Transkrip perlu diperiksa",
        "msg.check_footer": "{parts}\n\nBagian bertanda '=== PERINGATAN' di dalam .txt "
                            "perlu diperiksa.",
        "msg.outputs_title": "Sebagian file hasil tidak tertulis",
        "msg.failed_title": "Gagal memproses",
        "msg.speakers_failed_title": "Tidak bisa membuka data pembicara",
        "msg.not_found_title": "Tidak ditemukan",
        "msg.not_found": "File/folder tidak ditemukan.",
        "msg.open_failed_title": "Gagal membuka",
        "msg.worker_died": "Proses pemrosesan berhenti tak terduga (kemungkinan crash "
                           "native).",
        "msg.generic_error": "Terjadi kesalahan saat memproses:\n\n{error}",
        "warn.sidecar": "Sidecar gagal ditulis: {error}",
        "warn.sidecar_stale": "Hapus manual sidecar lama: {path}",
        "warn.md": ".md gagal ditulis: {error}",

        # --- tab Backend & API Keys ----------------------------------------------
        "keys.no_keyring": "Windows Credential Manager / library `keyring` belum "
                           "tersedia. Pasang di VENV proyek (bukan Python sistem):"
                           "\n\n    \"{python}\" -m pip install -r "
                           "requirements-cloud.txt\n\nSetelah selesai, restart "
                           "PolyScribe.",
        "keys.header": "Simpan API key untuk backend cloud. Setelah disimpan, key "
                       "TIDAK bisa dilihat lagi — hanya bisa Diganti atau Dihapus. "
                       "Penyimpanan di-encrypt oleh Windows Credential Manager.\n"
                       "Backend cloud opsional; jalur default PolyScribe tetap offline.",
        "keys.set": "Set / Ganti",
        "keys.delete": "Hapus",
        "keys.region": "Region…",
        "keys.region_title": "Azure region (mis. 'eastus')",
        "keys.project": "Project ID…",
        "keys.project_title": "Google Cloud Project ID",
        "keys.no_key_needed": "Siap dipakai — tak perlu API key",
        "keys.stored": "Tersimpan: {masked}",
        "keys.unset": "Belum diset",
        "keys.prompt_title": "Set: {name}",
        "keys.prompt_secret": "Ketik key, lalu Simpan. Setelah tersimpan, isi TIDAK "
                              "bisa dilihat kembali — hanya Diganti atau Dihapus.",
        "keys.prompt_plain": "Ketik nilainya, lalu Simpan.",
        "keys.empty_title": "Kosong",
        "keys.empty": "Key tak boleh kosong.",
        "keys.save_failed_title": "Gagal menyimpan",
        "keys.save": "Simpan",
        "keys.cancel": "Batal",
        "keys.delete_title": "Hapus key?",
        "keys.delete_body": "Yakin hapus API key untuk '{provider}'?",
        "keys.err_empty": "Key kosong.",
        "keys.err_vault": "Windows Credential Manager tak dapat diakses. Pastikan "
                          "`keyring` terpasang: pip install -r requirements-cloud.txt",

        # --- info & batas provider cloud -----------------------------------------
        "cloud.per_hour": "±${price}/jam",
        "cloud.free": "gratis",
        "cloud.no_timestamps": "⚠ tanpa timestamp (akan diperkirakan linear)",
        "cloud.key_missing": "⚠ API key BELUM di-set — buka tab 'Backend & API Keys'",
        "limit.auto_chunk": "auto-chunk (tak ada batas total)",
        "limit.max_sec": "max {value} dtk",
        "limit.max_min": "max {value} mnt",
        "limit.max_hour": "max {value} jam",
        "limit.prefix": "batas {parts}",
        "limit.none": "tanpa batas ketat",
        "val.unknown_provider": "Provider '{key}' tak dikenal di registry — validasi "
                                "ukuran/durasi dilewati.",
        "val.file_missing": "File audio tak ditemukan: {path}",
        "val.unmeasurable": "Tak bisa mengukur durasi file. Provider '{provider}' "
                            "batas {limit}. Kalau melebihi, run akan gagal di tengah.",
        "val.google_web_long": "File {duration} = ~{count} request ke endpoint Google "
                               "Web Speech. Rate limit ~50/hari DIBAGI dgn semua user "
                               "library speech_recognition di dunia — kemungkinan "
                               "besar akan kena limit di tengah jalan. Rekomendasi: "
                               "pakai Groq atau Deepgram.",
        "val.seconds": "{value} detik",
        "val.minutes": "{value} menit",
        "val.hours": "{value} jam",
        "val.dur_google_cloud": "'{provider}' batas KERAS 60 detik (mode sinkron). "
                                "File kamu {duration}. Untuk file lebih panjang, pilih "
                                "provider lain — Google Cloud butuh setup GCS bucket "
                                "yg belum didukung PolyScribe.\n\n"
                                "Rekomendasi: Groq (murah, cepat), Deepgram (kualitas "
                                "tertinggi).",
        "val.dur_azure": "'{provider}' batas 2 jam per file (Fast Transcription API). "
                         "File kamu {duration}. Untuk file lebih panjang, potong dulu "
                         "atau pakai provider lain.\n\n"
                         "Rekomendasi: Deepgram (10 jam), AssemblyAI (10 jam).",
        "val.dur_generic": "'{provider}' batas {limit} per file. File kamu "
                           "{duration}. Potong dulu, atau pilih provider lain "
                           "(Deepgram / AssemblyAI menerima sampai 10 jam).",
        "val.size_google_cloud": "'{provider}' batas KERAS 10 MB (mode sinkron). "
                                 "Setelah decode WAV 16k mono, file kamu ~{size} MB. "
                                 "Pilih provider lain.",
        "val.size_generic": "'{provider}' batas {limit} MB per file. Setelah decode "
                            "WAV 16k mono, file kamu ~{size} MB. Potong dulu atau "
                            "pilih provider lain.",

        "provider.google_web.display_name":
            "Google Web Speech (gratis, sama dgn markitdown)",
        "provider.google_web.languages": "EN (efektif)",
        "provider.google_web.notes":
            "Endpoint demo tak resmi (dipakai library speech_recognition). Rate limit "
            "~50 request/hari yg DIBAGI dgn semua user library di dunia, tak ada SLA, "
            "bisa dimatikan Google kapan saja. Tanpa timestamp/diarization -> merge "
            "PolyScribe pakai pseudo linear + diarization LOKAL. Kualitas rendah "
            "untuk non-Inggris/non-studio.",
        "provider.google_web.recommendation":
            "Coba HANYA untuk membuktikan bahwa markitdown/Google Web Speech kalah "
            "dari Whisper. Bukan untuk kerja serius.",
        "provider.google_web.warn_notes":
            "Rate limit ~50 request/hari share ke semua user library "
            "speech_recognition di dunia. File > 15 menit = > 30 chunk = risiko kena "
            "limit tinggi. Pakai backend berbayar untuk file panjang.",

        "provider.groq.display_name": "Groq — Whisper large-v3 (termurah + tercepat)",
        "provider.groq.languages": "EN/AR/ID + 96 bahasa",
        "provider.groq.notes":
            "Whisper large-v3 di LPU Groq — model yg SAMA dgn offline PolyScribe tapi "
            "jauh lebih cepat (200-300x realtime). Batas file 25 MB per request "
            "(chunker otomatis). Timestamp per-segmen, tanpa diarization (pakai "
            "lokal). Rekomendasi utama untuk kombinasi harga+kecepatan.",
        "provider.groq.recommendation":
            "Pilih ini kalau ingin cepat & murah dgn kualitas Whisper.",

        "provider.deepgram.display_name":
            "Deepgram Nova-3 (kualitas tertinggi, native diarization)",
        "provider.deepgram.languages": "EN/AR/ID + 30+ bahasa",
        "provider.deepgram.notes":
            "Model Nova-3 milik Deepgram. Timestamp word-level & speaker labels "
            "native (kita tetap pakai diarization lokal untuk konsistensi output). "
            "Kredit gratis $200 saat daftar cukup untuk ~700 jam. Streaming + batch. "
            "WER seringkali menang di leaderboard 2025-2026.",
        "provider.deepgram.recommendation": "Pilih ini kalau kualitas > biaya.",

        "provider.openai_whisper.display_name":
            "OpenAI Whisper API (reliable, kualitas dikenal)",
        "provider.openai_whisper.languages": "EN/AR/ID + 99 bahasa",
        "provider.openai_whisper.notes":
            "Whisper large-v2 di cloud OpenAI. Batas file 25 MB (chunker otomatis). "
            "Timestamp per-segmen. Tanpa diarization. Reliable tapi mahal dibanding "
            "Groq untuk kualitas serupa.",
        "provider.openai_whisper.recommendation":
            "Pilih ini kalau sudah punya akun OpenAI & mau simpel.",

        "provider.assemblyai.display_name": "AssemblyAI Universal-2 (setara Deepgram)",
        "provider.assemblyai.languages": "EN + 20+ bahasa (AR/ID terbatas)",
        "provider.assemblyai.notes":
            "Universal-2 model. Upload + polling (tak streaming di adapter ini). Word "
            "timestamps + speaker labels native. Kualitas Arab lebih lemah dari "
            "Deepgram menurut benchmark komunitas 2025.",
        "provider.assemblyai.recommendation":
            "Alternatif Deepgram — komunitas lebih besar, doc lebih rapi.",

        "provider.azure_speech.display_name":
            "Azure Speech (rekomendasi resmi markitdown)",
        "provider.azure_speech.languages": "EN/AR/ID + 100+ bahasa (paling luas)",
        "provider.azure_speech.notes":
            "Yang direkomendasi dokumentasi markitdown sendiri untuk kerja serius. "
            "Butuh API key + REGION (mis. 'eastus'). Fast Transcription API (2024-11) "
            "sync — upload multipart, respons langsung. Mahal tapi dukungan bahasa "
            "paling luas.",
        "provider.azure_speech.recommendation":
            "Pilih ini kalau organisasimu memang di ekosistem Azure.",

        "provider.google_cloud.display_name":
            "Google Cloud Speech chirp_2 (BEDA dari Google Web Speech)",
        "provider.google_cloud.languages": "EN/AR/ID + 125+ bahasa",
        "provider.google_cloud.notes":
            "Model chirp_2 milik Google (bukan endpoint demo Web Speech). Butuh API "
            "key resmi dari Google Cloud Console. Timestamp word-level, diarization "
            "native. Kualitas Arab bagus. Setup akun Google Cloud cukup ribet "
            "(billing, project ID).",
        "provider.google_cloud.recommendation":
            "Pilih ini kalau sudah pakai Google Cloud Platform.",
        "provider.google_cloud.warn_notes":
            "PENTING: adapter ini pakai mode sinkron (inline) yg BATAS KERASNYA 60 "
            "detik audio. Untuk file lebih panjang, pilih provider lain — Google "
            "Cloud batch async butuh setup GCS bucket yg belum kita dukung.",

        # --- Kenali pembicara ------------------------------------------------------
        "dlg.title": "Kenali pembicara — {file}",
        "dlg.intro": "Dengarkan sampel, lalu isi nama. Kosongkan atau Lewati bila "
                     "belum kenal. Nama yang sama = satu orang. Teks transkrip tidak "
                     "berubah.",
        "dlg.audio_missing": "⚠ File audio '{file}' tidak ditemukan — sampel tidak "
                             "bisa diputar.",
        "dlg.undo": "Urungkan perubahan terakhir",
        "dlg.save": "Simpan",
        "dlg.skip_all": "Lewati semua",
        "dlg.skip": "Lewati",
        "dlg.split": "Pisahkan",
        "dlg.name": "Nama:",
        "dlg.stats": "bicara {time} ({percent}%) · {turns} giliran",
        "dlg.merged": "Tergabung: {labels} = {name}",
        "dlg.no_sample": "tidak ada sampel",
        "dlg.mixed_sample": "sampel mungkin bercampur suara lain",
        "dlg.saved": "Tersimpan. .txt dan .md sudah diperbarui.",
        "dlg.split_done": "Dipisahkan. .txt dan .md sudah diperbarui.",
        "dlg.undone": "Perubahan terakhir diurungkan.",
        "dlg.bad_name_title": "Nama tidak bisa dipakai",
        "dlg.merge_title": "Gabungkan pembicara?",
        "dlg.merge_line": "{others} dan {last} akan ditampilkan sebagai satu orang: "
                          "{name}.",
        "dlg.merge_body": "Gabungkan pembicara?\n\n{lines}\n\nTeks transkrip tidak "
                          "berubah. Anda bisa memisahkannya lagi kapan saja.",
        "dlg.save_failed_title": "Gagal menyimpan",
        "dlg.save_failed": "{error}\n\nTutup program lain yang sedang membuka "
                           ".txt/.md, lalu coba lagi.",
        "dlg.replaced_title": "Transkrip sudah berganti",
        "dlg.replaced": "File ini sudah diproses ulang sejak dialog dibuka. Tutup "
                        "dialog lalu buka lagi.",
        "dlg.overwrite_title": "Timpa .txt?",
        "dlg.overwrite": ".txt di disk berbeda dari data tersimpan (mungkin diedit "
                         "manual atau ditimpa proses lain). Melanjutkan akan MENIMPA "
                         "isinya.\n\nLanjutkan?",
        "dlg.play_failed_title": "Gagal memutar sampel",
        "name.colon": "Nama tidak boleh mengandung titik dua (:) karena merusak format "
                      ".txt.",
        "name.newline": "Nama tidak boleh mengandung baris baru.",
        "name.too_long": "Nama terlalu panjang ({length} karakter, maksimal {max}).",
        "sidecar.bad_version": "Format sidecar tidak dikenal (bukan format_version 1).",
        "sidecar.incomplete": "Sidecar tidak lengkap (entries/speakers hilang).",
        "audio.clip_failed": "ffmpeg gagal memotong klip:\n{detail}",
        "span.min_sec": "{minutes} mnt {seconds} dtk",
        "span.sec": "{seconds} dtk",

        # --- label file .md (kontrak §3) -----------------------------------------
        "md.date": "Tanggal",
        "md.duration": "Durasi",
        "md.speakers": "Pembicara",
        "md.talk_time": "Durasi bicara",
        "md.minutes": "{value} mnt",
        "md.seconds": "{value} dtk",
    },

    "en": {
        "app.title": "PolyScribe — Meeting Transcription",
        "tab.run": "Transcription",
        "tab.keys": "Backend & API Keys",
        "uilang.restart_title": "Language changed",
        "uilang.restart_body": "The new language takes effect the next time you open "
                               "PolyScribe.",
        "uilang.save_failed": "Couldn't save your language choice",
        "run.no_file": "No file selected",
        "run.pick": "Choose file…",
        "run.backend_label": "Speech engine:",
        "run.backend_offline": "Offline (built in — Whisper large-v3, no internet)",
        "run.backend_cloud": "Cloud (needs API key & internet — higher quality)",
        "run.provider_label": "Cloud provider:",
        "run.gpu": "Use GPU acceleration",
        "run.lang_label": "Audio language:",
        "asr_lang.en": "English",
        "asr_lang.id": "Indonesian",
        "asr_lang.auto": "Auto (multilingual)",
        "run.lang_hint": "Pick a single language only if the whole recording is in "
                         "that language. For mixed recordings, even with just a few "
                         "phrases in another language, use Auto.",
        "run.mode_label": "Speaker mode:",
        "mode.accurate": "Accurate — separates fast exchanges (slower)",
        "mode.fast": "Fast — quicker (may merge fast exchanges)",
        "mode.accurate_hint": "Accurate (pyannote): best at telling apart people who "
                              "interrupt each other. Slower — allow about 1 hour for "
                              "a 1-hour recording.",
        "mode.fast_hint": "Fast (sherpa): much quicker; rapid exchanges are sometimes "
                          "merged into one speaker.",
        "run.start": "Start",
        "run.stop": "Stop",
        "run.ready": "Ready.",

        "result.open_file": "Open file",
        "result.open_folder": "Open folder",
        "result.open_md": "Open .md",
        "result.speakers": "Identify speakers…",
        "result.existing": "Existing transcript: {path}",
        "result.partial": "Partial: {path}",
        "result.done_check": "Done ({count} speakers), BUT please check it: {path}",
        "result.done": "Done ({count} speakers): {path}",
        "result.legacy_hint": "Older transcript — process the audio again to identify "
                              "speakers",
        "result.no_speakers": "This transcript has no speakers.",
        "result.bad_sidecar": "Couldn't read the speaker data: {error}",

        "stage.load": "Loading models",
        "stage.diarize_prep": "Preparing speaker analysis — can take a few minutes for "
                              "long files. Keep this window open",
        "stage.diarize": "Analyzing speakers — can take a few minutes for long files. "
                         "Keep this window open",
        "stage.transcribe": "Transcribing",
        "stage.merge": "Tidying up",
        "stage.done": "Done",
        "status.stopping": "Stopping…",
        "status.stopped": "Stopped — the partial transcript was saved.",
        "status.stopped_before_asr": "Stopped before transcription — no file was "
                                     "written.",
        "status.done_warn": "Done, WITH WARNINGS.",
        "status.done": "Done.",
        "status.failed": "Failed.",
        "status.fell_back": "Accurate model not found — using Fast mode.",
        "progress.decode": "decoding audio",
        "progress.decode_stereo": "decoding audio (stereo)",
        "progress.load_asr": "loading speech recognition ({name})",
        "progress.load_diarizer": "loading speaker analysis ({name})",
        "progress.ready": "models ready",
        "progress.pyannote_prep": "pyannote on {device} — this step takes a while",
        "progress.vram": "out of GPU memory ({error}), retrying on the CPU",
        "progress.sherpa_prep": "running the first segmentation pass (can take a few "
                                "minutes for long files)",
        "diar.fallback": "Accurate mode isn't available (pyannote failed to load), so "
                         "Fast mode is being used. [{detail}]",
        "diar.need_packages": "Accurate mode needs PyTorch + pyannote.audio (optional "
                              "dependency, several GB). Install: pip install -r "
                              "requirements-pyannote.txt",
        "diar.need_model": "Accurate mode needs the pyannote model, which isn't "
                           "installed. Run: python scripts/download_models.py --only "
                           "pyannote --hf-token <T> (once; accept the license on "
                           "Hugging Face first).",

        "pick.title": "Choose an audio file",
        "pick.audio": "Audio",
        "pick.all": "All files",
        "msg.no_file_title": "No file yet",
        "msg.no_file": "Choose an audio file before starting.",
        "msg.no_provider_title": "No provider selected",
        "msg.no_provider": "Choose a cloud provider first.",
        "msg.no_key_title": "API key missing",
        "msg.no_key": "'{provider}' needs an API key. Add it on the 'Backend & API "
                      "Keys' tab.",
        "msg.limit_title": "File exceeds the provider's limits",
        "msg.warning_title": "Warning",
        "msg.continue": "{warning}\n\nContinue?",
        "msg.fallback_title": "Switching to Fast mode",
        "msg.fallback": "{reason}\n\nUsing Fast mode (sherpa) for now.",
        "msg.loop": "The transcript may contain repeated or made-up text around: "
                    "{stamps}.",
        "msg.lost": "These parts have sound but no text at all — speech may be missing "
                    "there:\n{spans}",
        "msg.check_title": "Please check the transcript",
        "msg.check_footer": "{parts}\n\nCheck the parts of the .txt marked "
                            "'=== PERINGATAN' (warning).",
        "msg.outputs_title": "Some output files weren't written",
        "msg.failed_title": "Processing failed",
        "msg.speakers_failed_title": "Couldn't open the speaker data",
        "msg.not_found_title": "Not found",
        "msg.not_found": "The file or folder wasn't found.",
        "msg.open_failed_title": "Couldn't open it",
        "msg.worker_died": "Processing stopped unexpectedly (probably a native crash).",
        "msg.generic_error": "Something went wrong while processing:\n\n{error}",
        "warn.sidecar": "Couldn't write the speaker data file: {error}",
        "warn.sidecar_stale": "Delete the old speaker data file by hand: {path}",
        "warn.md": "Couldn't write the .md file: {error}",

        "keys.no_keyring": "Windows Credential Manager / the `keyring` library isn't "
                           "available. Install it in the project's VENV (not the "
                           "system Python):\n\n    \"{python}\" -m pip install -r "
                           "requirements-cloud.txt\n\nThen restart PolyScribe.",
        "keys.header": "Save API keys for cloud engines. Once saved, a key can NOT be "
                       "viewed again — you can only replace or delete it. Windows "
                       "Credential Manager stores it encrypted.\n"
                       "Cloud is optional; PolyScribe stays offline by default.",
        "keys.set": "Set / Replace",
        "keys.delete": "Delete",
        "keys.region": "Region…",
        "keys.region_title": "Azure region (e.g. 'eastus')",
        "keys.project": "Project ID…",
        "keys.project_title": "Google Cloud Project ID",
        "keys.no_key_needed": "Ready to use — no API key needed",
        "keys.stored": "Saved: {masked}",
        "keys.unset": "Not set",
        "keys.prompt_title": "Set: {name}",
        "keys.prompt_secret": "Type the key, then Save. Once saved it can NOT be "
                              "viewed again — only replaced or deleted.",
        "keys.prompt_plain": "Type the value, then Save.",
        "keys.empty_title": "Empty",
        "keys.empty": "The key can't be empty.",
        "keys.save_failed_title": "Couldn't save",
        "keys.save": "Save",
        "keys.cancel": "Cancel",
        "keys.delete_title": "Delete key?",
        "keys.delete_body": "Delete the API key for '{provider}'?",
        "keys.err_empty": "The key is empty.",
        "keys.err_vault": "Can't access Windows Credential Manager. Make sure "
                          "`keyring` is installed: pip install -r "
                          "requirements-cloud.txt",

        "cloud.per_hour": "about ${price}/hour",
        "cloud.free": "free",
        "cloud.no_timestamps": "⚠ no timestamps (times will be estimated evenly)",
        "cloud.key_missing": "⚠ API key NOT set — open the 'Backend & API Keys' tab",
        "limit.auto_chunk": "split automatically (no total limit)",
        "limit.max_sec": "max {value} sec",
        "limit.max_min": "max {value} min",
        "limit.max_hour": "max {value} h",
        "limit.prefix": "limit {parts}",
        "limit.none": "no strict limit",
        "val.unknown_provider": "Provider '{key}' isn't in the registry — size and "
                                "length checks were skipped.",
        "val.file_missing": "Audio file not found: {path}",
        "val.unmeasurable": "Couldn't measure the file's length. '{provider}' allows "
                            "up to {limit}; a longer file will fail partway through.",
        "val.google_web_long": "A {duration} file means about {count} requests to "
                               "Google Web Speech. The limit of about 50 per day is "
                               "SHARED by everyone using the speech_recognition "
                               "library, so you will probably hit it partway through. "
                               "Use Groq or Deepgram instead.",
        "val.seconds": "{value} seconds",
        "val.minutes": "{value} minutes",
        "val.hours": "{value} hours",
        "val.dur_google_cloud": "'{provider}' has a HARD limit of 60 seconds "
                                "(synchronous mode). Your file is {duration}. For "
                                "longer files choose another provider — Google Cloud "
                                "would need a storage bucket, which PolyScribe doesn't "
                                "support yet.\n\n"
                                "Try Groq (cheap, fast) or Deepgram (best quality).",
        "val.dur_azure": "'{provider}' allows 2 hours per file (Fast Transcription "
                         "API). Your file is {duration}. Split it or choose another "
                         "provider.\n\n"
                         "Try Deepgram (10 hours) or AssemblyAI (10 hours).",
        "val.dur_generic": "'{provider}' allows {limit} per file. Your file is "
                           "{duration}. Split it, or choose another provider "
                           "(Deepgram and AssemblyAI accept up to 10 hours).",
        "val.size_google_cloud": "'{provider}' has a HARD limit of 10 MB (synchronous "
                                 "mode). As 16 kHz mono WAV your file is about "
                                 "{size} MB. Choose another provider.",
        "val.size_generic": "'{provider}' allows {limit} MB per file. As 16 kHz mono "
                            "WAV your file is about {size} MB. Split it or choose "
                            "another provider.",

        "provider.google_web.display_name":
            "Google Web Speech (free, same as markitdown)",
        "provider.google_web.languages": "English (in practice)",
        "provider.google_web.notes":
            "Unofficial demo endpoint (used by the speech_recognition library). About "
            "50 requests per day, SHARED by every user of that library; no SLA, and "
            "Google can switch it off at any time. No timestamps or speaker labels, "
            "so times are estimated and speakers are identified LOCALLY. Poor quality "
            "outside clean English audio.",
        "provider.google_web.recommendation":
            "Use it ONLY to compare markitdown / Google Web Speech against Whisper. "
            "Not for real work.",
        "provider.google_web.warn_notes":
            "About 50 requests per day, shared by every user of the "
            "speech_recognition library. Files over 15 minutes need more than 30 "
            "requests and are likely to hit the limit. Use a paid engine for long "
            "files.",

        "provider.groq.display_name": "Groq — Whisper large-v3 (cheapest + fastest)",
        "provider.groq.languages": "EN/AR/ID + 96 languages",
        "provider.groq.notes":
            "Whisper large-v3 on Groq's hardware — the SAME model PolyScribe uses "
            "offline, but far faster (200-300x real time). 25 MB per request (split "
            "automatically). Segment timestamps; speakers are identified locally. "
            "Best mix of price and speed.",
        "provider.groq.recommendation":
            "Choose this for fast, cheap Whisper-quality results.",

        "provider.deepgram.display_name":
            "Deepgram Nova-3 (top quality, native speaker labels)",
        "provider.deepgram.languages": "EN/AR/ID + 30+ languages",
        "provider.deepgram.notes":
            "Deepgram's Nova-3 model. Word timestamps and native speaker labels "
            "(PolyScribe still identifies speakers locally so output stays "
            "consistent). The $200 sign-up credit covers about 700 hours. Streaming "
            "and batch. Often tops accuracy leaderboards for 2025-2026.",
        "provider.deepgram.recommendation":
            "Choose this if quality matters more than cost.",

        "provider.openai_whisper.display_name":
            "OpenAI Whisper API (reliable, well known)",
        "provider.openai_whisper.languages": "EN/AR/ID + 99 languages",
        "provider.openai_whisper.notes":
            "Whisper large-v2 in OpenAI's cloud. 25 MB per request (split "
            "automatically). Segment timestamps, no speaker labels. Reliable, but "
            "expensive next to Groq for similar quality.",
        "provider.openai_whisper.recommendation":
            "Choose this if you already have an OpenAI account and want it simple.",

        "provider.assemblyai.display_name":
            "AssemblyAI Universal-2 (on par with Deepgram)",
        "provider.assemblyai.languages": "EN + 20+ languages (limited AR/ID)",
        "provider.assemblyai.notes":
            "Universal-2 model. Uploads, then polls for the result (no streaming "
            "here). Word timestamps and native speaker labels. Community benchmarks "
            "from 2025 rate its Arabic below Deepgram's.",
        "provider.assemblyai.recommendation":
            "A Deepgram alternative with a larger community and tidier docs.",

        "provider.azure_speech.display_name":
            "Azure Speech (markitdown's official recommendation)",
        "provider.azure_speech.languages": "EN/AR/ID + 100+ languages (widest)",
        "provider.azure_speech.notes":
            "What markitdown's own documentation recommends for serious work. Needs "
            "an API key and a REGION (e.g. 'eastus'). Fast Transcription API "
            "(2024-11): upload the file and get the result directly. Expensive, but "
            "supports the most languages.",
        "provider.azure_speech.recommendation":
            "Choose this if your organization already uses Azure.",

        "provider.google_cloud.display_name":
            "Google Cloud Speech chirp_2 (NOT Google Web Speech)",
        "provider.google_cloud.languages": "EN/AR/ID + 125+ languages",
        "provider.google_cloud.notes":
            "Google's chirp_2 model (not the Web Speech demo endpoint). Needs an "
            "official API key from Google Cloud Console. Word timestamps and native "
            "speaker labels. Good Arabic. Account setup is fiddly (billing, project "
            "ID).",
        "provider.google_cloud.recommendation":
            "Choose this if you already use Google Cloud Platform.",
        "provider.google_cloud.warn_notes":
            "IMPORTANT: PolyScribe uses synchronous mode, which has a HARD limit of "
            "60 seconds of audio. For longer files choose another provider — batch "
            "mode needs a storage bucket, which isn't supported yet.",

        "dlg.title": "Identify speakers — {file}",
        "dlg.intro": "Play a sample, then type a name. Leave it blank or Skip if you "
                     "don't recognize the voice. Same name = same person. The "
                     "transcript text doesn't change.",
        "dlg.audio_missing": "⚠ Audio file '{file}' not found — samples can't be "
                             "played.",
        "dlg.undo": "Undo last change",
        "dlg.save": "Save",
        "dlg.skip_all": "Skip all",
        "dlg.skip": "Skip",
        "dlg.split": "Split",
        "dlg.name": "Name:",
        "dlg.stats": "spoke {time} ({percent}%) · turns: {turns}",
        "dlg.merged": "Merged: {labels} = {name}",
        "dlg.no_sample": "no sample available",
        "dlg.mixed_sample": "sample may include other voices",
        "dlg.saved": "Saved. The .txt and .md files are updated.",
        "dlg.split_done": "Split. The .txt and .md files are updated.",
        "dlg.undone": "Last change undone.",
        "dlg.bad_name_title": "That name can't be used",
        "dlg.merge_title": "Merge speakers?",
        "dlg.merge_line": "{others} and {last} will be shown as one person: {name}.",
        "dlg.merge_body": "Merge speakers?\n\n{lines}\n\nThe transcript text doesn't "
                          "change. You can split them again at any time.",
        "dlg.save_failed_title": "Couldn't save",
        "dlg.save_failed": "{error}\n\nClose any program that has the .txt or .md "
                           "open, then try again.",
        "dlg.replaced_title": "The transcript was replaced",
        "dlg.replaced": "This file was processed again after the window opened. Close "
                        "it and open it again.",
        "dlg.overwrite_title": "Overwrite .txt?",
        "dlg.overwrite": "The .txt file differs from the saved data (maybe edited by "
                         "hand, or overwritten by something else). Continuing will "
                         "OVERWRITE it.\n\nContinue?",
        "dlg.play_failed_title": "Couldn't play the sample",
        "name.colon": "Names can't contain a colon (:) because it breaks the .txt "
                      "format.",
        "name.newline": "Names can't contain line breaks.",
        "name.too_long": "That name is too long ({length} characters, maximum {max}).",
        "sidecar.bad_version": "Unknown speaker data format (not format_version 1).",
        "sidecar.incomplete": "The speaker data file is incomplete (entries or "
                              "speakers are missing).",
        "audio.clip_failed": "ffmpeg couldn't cut the clip:\n{detail}",
        "span.min_sec": "{minutes} min {seconds} sec",
        "span.sec": "{seconds} sec",

        "md.date": "Date",
        "md.duration": "Duration",
        "md.speakers": "Speakers",
        "md.talk_time": "Speaking time",
        "md.minutes": "{value} min",
        "md.seconds": "{value} sec",
    },
}


_language = DEFAULT_LANGUAGE


def set_language(code: str) -> None:
    """Kode tak dikenal jatuh ke bahasa bawaan (file setting bisa saja diedit)."""
    global _language
    _language = code if code in STRINGS else DEFAULT_LANGUAGE


def get_language() -> str:
    return _language


def has(key: str) -> bool:
    return key in STRINGS[_language]


def t(key: str, /, **kwargs) -> str:
    return translate(_language, key, **kwargs)


def translate(language: str, key: str, /, **kwargs) -> str:
    """Teks dalam bahasa tertentu. Kunci yang tak ada melempar KeyError: lebih baik
    ketahuan di tes daripada user melihat nama kunci."""
    text = STRINGS[language][key]
    return text.format(**kwargs) if kwargs else text


def format_span(seconds: float) -> str:
    """Durasi untuk layar, mis. "8 mnt 31 dtk" / "8 min 31 sec"."""
    minutes, secs = divmod(max(0, int(round(seconds))), 60)
    if minutes:
        return t("span.min_sec", minutes=minutes, seconds=secs)
    return t("span.sec", seconds=secs)


def load_saved_language(path=None) -> str:
    """Pilihan tersimpan, atau bawaan bila file tak ada/rusak."""
    try:
        data = json.loads(Path(path or SETTINGS_PATH).read_text(encoding="utf-8"))
        code = data.get("ui_language")
    except (OSError, ValueError, AttributeError):
        return DEFAULT_LANGUAGE
    return code if code in STRINGS else DEFAULT_LANGUAGE


def save_language(code: str, path=None) -> None:
    Path(path or SETTINGS_PATH).write_text(
        json.dumps({"ui_language": code}) + "\n", encoding="utf-8")
