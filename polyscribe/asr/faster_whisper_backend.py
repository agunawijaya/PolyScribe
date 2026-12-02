"""Backend ASR A — faster-whisper large-v3 (baseline).

Ini backend yang selalu jalan: CPU int8 di mana pun, atau CUDA float16 kalau
mesinnya NVIDIA. Word-level timestamp aktif supaya merge bisa per kata.

Catatan penting (dari rancangan): JANGAN kunci `language`. large-v3 punya
kemampuan code-switching bawaan; kita biarkan bahasa dideteksi otomatis per
segmen supaya rekaman campur EN/AR/ID tertranskripsi apa adanya.
"""

import re
from typing import Iterator

from .base import AsrBackend, AsrSegment, Word
from ..progress import ProgressEvent


# --- Watchdog "macet" (bug 2026-11-12, Standard recording 2) ---
# faster-whisper memakai teks jendela sebelumnya sebagai konteks jendela berikutnya
# (condition_on_previous_text). Di rekaman itu model menghalusinasi "Thank you." di
# audio pelan awal file, lalu konteks itu memperkuat diri: SATU "Thank you." per
# jendela 30 dtk dari 00:28 sampai 09:00 — 8,5 menit ucapan tak pernah keluar. Tak
# ada fallback temperature yang terpicu karena keluaran itu "yakin".
#
# Mematikan konteks memang mencegahnya, tapi memangkas tanda baca akhir kalimat dari
# 15,0 jadi 7,9 per 100 kata di wilayah yang sama — dan merger bergantung pada tanda
# baca. Jadi konteks tetap menyala; kita hanya MENDETEKSI macet lalu decode ulang
# dari titik itu dengan konteks segar (clip_timestamps). Klip yang mulai di 00:25
# terbukti bersih: 177 segmen, tanpa loop.
#
# Mekanisme yang sama punya wujud lain: mode TANPA TANDA BACA yang juga memperkuat
# diri lewat konteks — huruf kecil semua ("so for example in their one year they
# had"), atau potongan gaya subtitle berhuruf kapital ("So it makes sure when you
# create this It's like you receive a report The AI"). Di beberapa run file yang
# sama ia muncul di tempat berbeda: undian nondeterminisme CUDA. Merger memotong
# kalimat pada tanda baca, jadi mode ini merusak atribusi speaker.
# Ciri pembedanya: segmen tanpa tanda baca APA PUN — koma pun tidak. Potongan yang
# diakhiri koma ("following up on the,") itu gaya wajar, bukan runtuh. Ukuran:
# run sehat 177 segmen -> 2 segmen polos, 0 deret >= 4; baseline 1479 segmen -> hanya
# tiga episode runtuh (20:18, 30:38, 56:16) yang terdeteksi, deret berkoma tidak.
# HANYA untuk "en" (yang diukur): whisper jarang memberi tanda baca di audio Arab,
# jadi di sana kriteria ini akan memicu restart terus-menerus.
#
# Mode --language auto (rekaman campur, mis. EN/AR bercampur): primary_language
# yang dikonfigurasi adalah "auto", bukan salah satu BARE_LANGUAGES, jadi gating
# versi lama ("primary_language in BARE_LANGUAGES") mematikan deteksi ini untuk
# SELURUH run — termasuk bentang berbahasa Inggris di dalamnya, padahal bug asal
# mekanisme ini (Std-2) ditemukan di audio Inggris. Tiap AsrSegment sudah membawa
# bahasa yang terdeteksi PER SEGMEN (lihat info.language di _to_segment), jadi di
# mode auto kriteria bare-check dievaluasi per segmen terhadap bahasa itu, bukan
# sekali per run — bentang Arab tetap dikecualikan, bentang Inggris tetap terjaga.
STUCK_REPEATS = 3           # salinan teks identik berturut-turut...
STUCK_MIN_SPREAD_S = 30.0   # ...yang menyebar lintas jendela (bukan "Yeah. Yeah." cepat)
BARE_RUN = 4                # segmen polos (tanpa tanda baca) berturut-turut = mode runtuh
BARE_LANGUAGES = ("en",)
# Batas restart sebanding durasi: di file 74 mnt itu restart yang memang perlu ada
# 20 (bergerombol di wilayah sulit, mis. 6x di 58:13-60:17) dan batas tetap 20
# habis di 64:11 — 10 menit terakhir tak terkoreksi. Terminasi sendiri sudah
# dijamin MIN_ADVANCE_S; batas ini hanya mengekang biaya decode ulang.
RESTARTS_PER_HOUR = 40
MIN_RESTARTS = 10
MIN_ADVANCE_S = 5.0         # restart wajib maju sejauh ini; kalau decode segar pun
                            # langsung macet lagi di titik yang sama, terima apa adanya


def _norm(text: str) -> str:
    return re.sub(r"[^\w\s]", "", text.lower()).strip()


def _is_bare(text: str) -> bool:
    """Gejala mode runtuh: segmen tanpa tanda baca apa pun (Latin maupun Arab)."""
    return bool(text.strip()) and not re.search(r"[.,!?;:،؛؟۔]", text)


class StuckWatch:
    """Tahan segmen mencurigakan sampai jelas apakah decoder macet.

    Dua deret yang ditahan:
      - salinan identik dari segmen terakhir yang sudah keluar ("Thank you." per
        jendela). Macet bila salinannya menyebar >= STUCK_MIN_SPREAD_S; restart
        dari akhir salinan PERTAMA (yang sudah keluar, bisa saja ucapan asli).
      - segmen polos tanpa tanda baca (hanya bila check_bare). Macet bila
        BARE_RUN berturut-turut; restart dari awal segmen polos pertama.
    Begitu segmen biasa datang, semua tahanan dilepas — ucapan berulang/polos
    yang wajar tetap keluar utuh, hanya tertunda. Saat macet, tahanan dibuang
    bersama objek ini (pemanggil membuat StuckWatch baru untuk decode ulang).
    """

    def __init__(self, check_bare=True):
        # True/False = keputusan tetap untuk seluruh run (bahasa primary_language
        # terkunci, jadi tiap segmen pasti bahasa itu). "auto" = evaluasi per
        # segmen terhadap BARE_LANGUAGES (dipakai saat primary_language="auto").
        self.check_bare = check_bare
        self.anchor = None      # segmen terakhir yang sudah dilepas
        self.held = []
        self.reason = ""        # keterangan macet terakhir, untuk pesan progres

    def _bare_checkable(self, seg):
        if self.check_bare == "auto":
            return getattr(seg, "language", "") in BARE_LANGUAGES
        return bool(self.check_bare)

    def feed(self, seg):
        """-> (segmen yang siap dikeluarkan, titik restart atau None)."""
        self.held.append(seg)
        anchor_key = _norm(self.anchor.text) if self.anchor is not None else ""
        if anchor_key and all(_norm(s.text) == anchor_key for s in self.held):
            if (len(self.held) + 1 >= STUCK_REPEATS
                    and seg.start - self.anchor.end >= STUCK_MIN_SPREAD_S):
                self.reason = f"mengulang '{self.anchor.text}'"
                return [], self.anchor.end
            return [], None
        if all(_is_bare(s.text) and self._bare_checkable(s) for s in self.held):
            if len(self.held) >= BARE_RUN:
                self.reason = "teks tanpa tanda baca"
                return [], self.held[0].start
            return [], None
        ready, self.held = self.held, []
        self.anchor = ready[-1]
        return ready, None

    def release(self):
        """Lepas salinan tahanan — aliran habis, atau restart ditolak."""
        ready, self.held = self.held, []
        return ready


class FasterWhisperBackend(AsrBackend):
    name = "faster-whisper"

    def __init__(self, model_dir, device="cpu", compute_type="int8",
                 primary_language="en"):
        self.model_dir = str(model_dir)
        self.device = device
        self.compute_type = compute_type
        # "en" -> kunci ke English (stabil di awal file); "auto" -> deteksi penuh.
        self.primary_language = primary_language
        self._model = None
        # Cache untuk refine_segments() — dipakai pipeline._remerge_wordlevel
        # SETELAH stream selesai NORMAL. Sebelum brief ini, faster-whisper TAK
        # punya method ini (cuma whispercpp yg punya) — akibatnya jalur presisi
        # word-level tak pernah dipakai di NVIDIA, atribusi speaker jatuh ke
        # streaming yg mengelompokkan per-KALIMAT saja. Word-timestamp sudah
        # dikumpulkan (word_timestamps=True), tinggal expose ke pipeline.
        self._cached_segments: list = []
        self._completed_ok: bool = False

    def load(self) -> None:
        # Import ditunda ke sini supaya `import polyscribe` tidak menyeret
        # ctranslate2 kalau backend ini tak jadi dipakai.
        from faster_whisper import WhisperModel

        # local_files_only=True: wajib offline, tak boleh menyentuh jaringan.
        self._model = WhisperModel(
            self.model_dir,
            device=self.device,
            compute_type=self.compute_type,
            local_files_only=True,
        )

    def transcribe(self, wav_16k_mono_path: str, progress,
                   cancel_event=None) -> Iterator[AsrSegment]:
        if self._model is None:
            self.load()

        # Reset cache tiap run — kalau backend dipakai ulang untuk file berbeda,
        # jangan bocor segmen file sebelumnya ke refine_segments().
        self._cached_segments = []
        self._completed_ok = False

        # PENTING: `multilingual=True` membuat Whisper mendeteksi bahasa ulang
        # PER-WINDOW dan MENGABAIKAN `language` — itu sebabnya pembukaan English
        # Gulf tertebak Melayu walau language="en". Jadi:
        #   - "auto"  -> language=None + multilingual=True  (deteksi penuh,
        #                code-switching bebas; untuk file multibahasa spt SIRA)
        #   - "en"/lain -> language=<kode> + multilingual=False  (kunci bahasa,
        #                stabil di awal file)
        if self.primary_language == "auto":
            lang, multilingual = None, True
        else:
            lang, multilingual = self.primary_language, False

        # Knob VAD & initial_prompt di-inject dari luar (config -> selector). Default
        # backward-compatible: vad_filter=True + tak ada prompt. Bug user 2026-08:
        # audio dgn overlap tinggi + VAD kadang bikin Whisper tak beri titik ->
        # merger kita gagal potong kalimat -> paragraf raksasa. Set vad_filter=False
        # via config.vad_filter untuk uji. initial_prompt = contoh terpunctuasi ->
        # Whisper cenderung ikut pola output tsb.
        vad = bool(getattr(self, "vad_filter", True))
        init_prompt = getattr(self, "initial_prompt", "") or None

        # Watchdog macet hanya tanpa VAD: faster-whisper mengabaikan vad_filter begitu
        # clip_timestamps dipakai, jadi restart akan diam-diam mematikan VAD.
        watch_enabled = bool(getattr(self, "stuck_restart", True)) and not vad
        self.restart_points = []
        restart_at = 0.0

        while True:
            # word_timestamps=True -> tiap segmen bawa daftar kata dgn start/end.
            # clip_timestamps=[t] = mulai decode di t dengan konteks KOSONG;
            # timestamp keluaran tetap absolut terhadap file.
            segments, info = self._model.transcribe(
                wav_16k_mono_path,
                language=lang,
                multilingual=multilingual,
                word_timestamps=True,
                vad_filter=vad,
                initial_prompt=init_prompt,
                condition_on_previous_text=bool(getattr(self, "condition_on_previous_text", True)),
                clip_timestamps=[restart_at] if restart_at else "0",
            )
            total = float(getattr(info, "duration", 0.0)) or 0.0
            max_restarts = max(MIN_RESTARTS, int(RESTARTS_PER_HOUR * total / 3600))
            if self.primary_language == "auto":
                check_bare = "auto"            # evaluasi per segmen (lihat catatan di atas)
            else:
                check_bare = self.primary_language in BARE_LANGUAGES
            watch = StuckWatch(check_bare=check_bare)
            stuck_at = None

            for seg in segments:
                # Batal kooperatif: cek sebelum memproses tiap segmen. GeneratorExit
                # saat pemanggil berhenti menarik juga menghentikan iterasi CTranslate2.
                if cancel_event is not None and cancel_event.is_set():
                    return

                ready, stuck_at = watch.feed(self._to_segment(seg, info))
                if stuck_at is not None:
                    if (watch_enabled and len(self.restart_points) < max_restarts
                            and stuck_at >= restart_at + MIN_ADVANCE_S):
                        break
                    stuck_at = None
                    ready = watch.release()
                for out in ready:
                    self._publish(out, total, progress)
                    yield out

            if stuck_at is None:
                for out in watch.release():
                    self._publish(out, total, progress)
                    yield out
                break

            # Macet: buang tahanan, decode ulang dari titik restart. Import di sini:
            # formatting -> merge -> asr di tingkat modul akan melingkar.
            from ..formatting import format_timestamp
            self.restart_points.append(stuck_at)
            restart_at = stuck_at
            progress.emit(ProgressEvent(
                stage="transcribe",
                fraction=min(max(stuck_at / total, 0.0), 1.0) if total else 0.0,
                message=f"ASR macet di {format_timestamp(stuck_at)} ({watch.reason}) — "
                        "decode ulang dari situ dengan konteks segar",
                text_snippet=f"(ASR macet: {watch.reason} — decode ulang dari "
                             f"{format_timestamp(stuck_at)})",
            ))

        # Loop natural exit (tak di-cancel) -> tandai selesai. Kalau pemanggil break
        # atau generator di-GC di tengah, kode ini TAK jalan -> _completed_ok tetap
        # False -> refine_segments() kembalikan None -> tak ada re-merge, streaming
        # output yg sudah di-commit tetap dipakai (ketahanan interupsi terjaga).
        self._completed_ok = True

    @staticmethod
    def _to_segment(seg, info) -> AsrSegment:
        words = [Word(start=w.start, end=w.end, text=w.word) for w in (seg.words or [])]
        return AsrSegment(
            start=seg.start,
            end=seg.end,
            text=seg.text.strip(),
            language=getattr(seg, "language", None) or info.language or "",
            words=words,
        )

    def _publish(self, out: AsrSegment, total: float, progress) -> None:
        # Simpan salinan untuk refine_segments() akhir-run. AsrSegment adalah
        # dataclass; simpan referensi cukup — tak diubah setelah yield.
        self._cached_segments.append(out)

        # Progress mengikuti posisi waktu audio yang sudah ditranskripsi.
        frac = (out.end / total) if total else 0.0
        progress.emit(ProgressEvent(
            stage="transcribe",
            fraction=min(max(frac, 0.0), 1.0),
            message="transkripsi",
            text_snippet=out.text,
        ))

    def refine_segments(self):
        """Kembalikan semua segmen ASR (dgn word timestamp) untuk re-merge akhir-run.

        Kontrak sama dgn WhisperCppVulkanBackend.refine_segments(): dipanggil
        pipeline SETELAH stream selesai NORMAL. Kalau run dibatalkan/gagal di
        tengah, kembalikan None -> pipeline pakai output streaming yg sudah
        di-commit. Teks TIDAK berubah (decode sama), yang berubah cuma presisi
        penempatan: `_remerge_wordlevel` bisa alokasikan tiap kalimat ke speaker
        yg tepat via word-level overlap, tak lagi terjebak dominan-per-segmen.
        """
        if not self._completed_ok or not self._cached_segments:
            return None
        return list(self._cached_segments)
