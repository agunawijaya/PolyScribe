"""Uji watchdog macet faster-whisper (bug 2026-11-12, Standard recording 2).

Pola aslinya: model menghalusinasi "Thank you." di audio pelan awal file, lalu
konteks antar-jendela memperkuatnya — SATU "Thank you." per jendela 30 dtk selama
8,5 menit. Watchdog harus decode ulang dari akhir salinan pertama dengan konteks
segar, TANPA menyentuh backchannel wajar ("Yeah. Yeah.") yang berulang cepat.

Model faster-whisper diganti model palsu yang hasilnya bergantung pada titik
mulai decode (clip_timestamps) — jadi tes ini tak butuh GPU / model sungguhan.
"""

import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from polyscribe.asr.faster_whisper_backend import FasterWhisperBackend, StuckWatch
from polyscribe.progress import NullSink


def _seg(start, end, text, language="en"):
    words = text.split()
    step = (end - start) / max(len(words), 1)
    return SimpleNamespace(
        start=start, end=end, text=" " + text, language=language,
        words=[SimpleNamespace(start=start + i * step, end=start + (i + 1) * step,
                               word=" " + w) for i, w in enumerate(words)])


class _FakeModel:
    """Kembalikan segmen dari `script(start)`; catat titik mulai tiap decode."""

    def __init__(self, script):
        self.script = script
        self.calls = []

    def transcribe(self, path, **kwargs):
        clip = kwargs.get("clip_timestamps", "0")
        start = 0.0 if clip == "0" else float(clip[0])
        self.calls.append(start)
        return iter(self.script(start)), SimpleNamespace(duration=600.0, language="en")


def _backend(script, **attrs):
    be = FasterWhisperBackend("tak-dipakai")
    be._model = _FakeModel(script)
    be.vad_filter = False
    for k, v in attrs.items():
        setattr(be, k, v)
    return be


# Bentuk persis bug-nya: dari 0 macet "Thank you." per jendela; dari 29.98 (konteks
# segar) ucapan aslinya keluar.
_LOOP = [_seg(28.58, 29.98, "Thank you."), _seg(30.00, 31.90, "Thank you."),
         _seg(89.90, 89.96, "Thank you."), _seg(114.36, 117.16, "Thank you."),
         _seg(131.22, 134.02, "Thank you.")]
_REAL = [_seg(33.0, 34.0, "Yeah, okay."), _seg(36.0, 38.0, "So, can I have a look?"),
         _seg(52.0, 54.0, "That's your screen."), _seg(540.0, 552.0, "Actually, it's quite interesting.")]


def _bug_script(start):
    if start == 0.0:
        return [_seg(5.0, 8.0, "Okay, let's start.")] + _LOOP
    return [s for s in _REAL if s.start >= start]


def test_stuck_loop_restarts_with_fresh_context():
    be = _backend(_bug_script)
    out = [s.text for s in be.transcribe("x.wav", NullSink())]
    assert be._model.calls == [0.0, 29.98], be._model.calls
    assert be.restart_points == [29.98]
    # Salinan pertama tetap (bisa saja ucapan asli), salinan lain dibuang, dan
    # ucapan yang tadinya tertutup loop sekarang keluar.
    assert out == ["Okay, let's start.", "Thank you.", "Yeah, okay.",
                   "So, can I have a look?", "That's your screen.",
                   "Actually, it's quite interesting."], out
    # refine_segments (jalur output final) melihat hasil yang sama.
    assert [s.text for s in be.refine_segments()] == out


def test_output_stays_in_time_order_across_restart():
    be = _backend(_bug_script)
    starts = [s.start for s in be.transcribe("x.wav", NullSink())]
    assert starts == sorted(starts), starts


def test_quick_backchannels_are_not_a_loop():
    """"Yeah." berulang cepat = ucapan wajar: tak boleh restart, tak boleh hilang."""
    segs = [_seg(10.0 + i, 10.5 + i, "Yeah.") for i in range(5)]
    segs += [_seg(20.0, 23.0, "So the shelf number is five.")]
    be = _backend(lambda start: segs)
    out = [s.text for s in be.transcribe("x.wav", NullSink())]
    assert be._model.calls == [0.0]
    assert out == ["Yeah."] * 5 + ["So the shelf number is five."]


def test_held_copies_released_at_end_of_stream():
    """Salinan yang masih ditahan saat aliran habis tetap dikeluarkan."""
    segs = [_seg(10.0, 11.0, "Thank you."), _seg(12.0, 13.0, "Thank you.")]
    be = _backend(lambda start: segs)
    out = [s.text for s in be.transcribe("x.wav", NullSink())]
    assert out == ["Thank you.", "Thank you."]


def test_disabled_watchdog_keeps_old_behaviour():
    be = _backend(_bug_script, stuck_restart=False)
    out = [s.text for s in be.transcribe("x.wav", NullSink())]
    assert be._model.calls == [0.0]
    assert out.count("Thank you.") == len(_LOOP)


def test_vad_disables_restart():
    """faster-whisper mengabaikan VAD begitu clip_timestamps dipakai — jadi dengan
    VAD menyala watchdog tak boleh restart (diam-diam mematikan VAD)."""
    be = _backend(_bug_script)
    be.vad_filter = True
    list(be.transcribe("x.wav", NullSink()))
    assert be._model.calls == [0.0]


def test_restarts_always_advance_and_terminate():
    """Model yang tetap macet sesudah restart: tiap restart wajib maju, dan
    prosesnya selesai (tak boleh berputar selamanya di titik yang sama)."""
    def always_loops(start):
        return [s for s in _LOOP if s.start >= start]
    be = _backend(always_loops)
    out = list(be.transcribe("x.wav", NullSink()))
    assert be.restart_points == sorted(set(be.restart_points)), be.restart_points
    assert len(be._model.calls) <= 1 + len(_LOOP)
    assert out, "harus tetap mengeluarkan sesuatu"


# Mode tanpa tanda baca seperti yang muncul di 07:53 run watchdog pertama: huruf kecil,
# tanpa tanda baca. Decode segar dari awal deret itu kembali bertanda baca.
_FLAT = [_seg(473.0, 478.0, "so for example in their one year they had engagement"),
         _seg(478.0, 482.0, "review and you will receive that engagement and then"),
         _seg(482.0, 484.0, "during your certification cycle"),
         _seg(484.0, 494.0, "yeah fantastic report and there is a like an assessment"),
         _seg(494.0, 500.0, "the at this time because press is our certification")]
_FIXED = [_seg(473.0, 478.0, "So for example, in their one year, they had engagement."),
          _seg(478.0, 482.0, "We will review and receive that engagement report.")]


def _flat_script(start):
    if start == 0.0:
        return [_seg(460.0, 473.0, "So, every time they have an engagement, they submit it.")] + _FLAT
    return [s for s in _FIXED if s.start >= start]


def test_flat_mode_restarts_from_first_flat_segment():
    be = _backend(_flat_script)
    out = [s.text for s in be.transcribe("x.wav", NullSink())]
    assert be._model.calls == [0.0, 473.0], be._model.calls
    assert out == ["So, every time they have an engagement, they submit it.",
                   "So for example, in their one year, they had engagement.",
                   "We will review and receive that engagement report."], out


def test_short_flat_stretch_is_kept():
    """Beberapa segmen polos lalu kembali normal = bukan mode runtuh."""
    segs = _FLAT[:3] + [_seg(490.0, 494.0, "Yes, that is correct.")]
    be = _backend(lambda start: segs)
    out = [s.text for s in be.transcribe("x.wav", NullSink())]
    assert be._model.calls == [0.0]
    assert out == [s.text.strip() for s in segs]


def test_flat_again_right_after_restart_is_accepted():
    """Decode segar yang LANGSUNG polos lagi di titik yang sama: terima apa adanya,
    jangan berputar restart di tempat."""
    def stubborn(start):
        if start == 0.0:
            return [_seg(460.0, 473.0, "Okay, let's go.")] + _FLAT
        return [s for s in _FLAT if s.start >= start]
    be = _backend(stubborn)
    out = [s.text for s in be.transcribe("x.wav", NullSink())]
    assert be._model.calls == [0.0, 473.0], be._model.calls
    assert out == ["Okay, let's go."] + [s.text.strip() for s in _FLAT]


# Wujud kedua mode runtuh, dari transkrip ulang Std-2 menit 40-50: potongan gaya
# subtitle berhuruf kapital tanpa tanda baca sama sekali.
_TITLE = [_seg(2385.0, 2388.0, "So it makes sure when you create this"),
          _seg(2388.0, 2391.0, "It's like you receive a report"),
          _seg(2391.0, 2394.0, "The AI already done the validation"),
          _seg(2394.0, 2395.0, "Okay"),
          _seg(2395.0, 2396.0, "Done")]


def test_title_case_bare_mode_also_restarts():
    def script(start):
        if start == 0.0:
            return [_seg(2380.0, 2385.0, "This can be automated, right?")] + _TITLE
        return [_seg(2385.0, 2391.0, "So it makes sure, when you create this, that it's valid.")]
    be = _backend(script)
    out = [s.text for s in be.transcribe("x.wav", NullSink())]
    assert be._model.calls == [0.0, 2385.0], be._model.calls
    assert out[-1] == "So it makes sure, when you create this, that it's valid."


def test_comma_fragments_are_not_bare():
    """Potongan yang diakhiri koma = gaya wajar (baseline 16:13), bukan runtuh."""
    segs = [_seg(973.0 + 2 * i, 974.5 + 2 * i, t) for i, t in enumerate(
        ["Because, yeah,", "following up on the,", "further to the question,",
         "from the point of Robert,", "actually,", "it would be good, again,"])]
    be = _backend(lambda start: segs)
    list(be.transcribe("x.wav", NullSink()))
    assert be._model.calls == [0.0]


def test_bare_check_only_for_english():
    """Whisper jarang memberi tanda baca di audio Arab — di luar "en" (yang diukur)
    deteksi teks polos dimatikan; deteksi loop tetap jalan."""
    be = _backend(_flat_script, primary_language="ar")
    list(be.transcribe("x.wav", NullSink()))
    assert be._model.calls == [0.0]
    be = _backend(_bug_script, primary_language="ar")
    list(be.transcribe("x.wav", NullSink()))
    assert be._model.calls == [0.0, 29.98]


def test_auto_mode_bare_check_applies_per_segment_language():
    """Rekaman campur (--language auto): bentang Inggris polos tetap memicu
    restart (sama seperti primary_language="en"), karena bare-check dievaluasi
    per segmen terhadap bahasa yang terdeteksi, bukan dimatikan untuk seluruh
    run hanya karena primary_language konfigurasinya "auto"."""
    be = _backend(_flat_script, primary_language="auto")
    out = [s.text for s in be.transcribe("x.wav", NullSink())]
    assert be._model.calls == [0.0, 473.0], be._model.calls
    assert out[-2:] == [s.text.strip() for s in _FIXED]


def test_auto_mode_bare_check_skips_non_bare_languages():
    """Bentang polos dalam bahasa Arab (terdeteksi per segmen) TIDAK memicu
    restart meski primary_language="auto" — alasan yang sama dengan
    test_bare_check_only_for_english, hanya dievaluasi per segmen di mode ini."""
    flat_ar = [_seg(s.start, s.end, s.text.strip(), language="ar") for s in _FLAT]

    def script(start):
        if start == 0.0:
            return [_seg(460.0, 473.0, "So, every time they have an engagement, they submit it.")] + flat_ar
        return [s for s in _FIXED if s.start >= start]

    be = _backend(script, primary_language="auto")
    list(be.transcribe("x.wav", NullSink()))
    assert be._model.calls == [0.0]


def test_stuckwatch_needs_spread_across_windows():
    w = StuckWatch()
    first = SimpleNamespace(start=0.0, end=1.0, text="Thank you.")
    assert w.feed(first) == ([first], None)
    assert w.feed(SimpleNamespace(start=1.5, end=2.0, text="Thank you.")) == ([], None)
    # Salinan ketiga, tapi masih berdempetan -> belum macet.
    assert w.feed(SimpleNamespace(start=3.0, end=4.0, text="thank you")) == ([], None)
    # Salinan berikutnya sudah >= 30 dtk dari salinan pertama -> macet di akhir salinan 1.
    assert w.feed(SimpleNamespace(start=45.0, end=46.0, text="Thank you!"))[1] == 1.0


if __name__ == "__main__":
    import traceback
    passed = failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
                passed += 1
            except Exception:
                print(f"FAIL {name}")
                traceback.print_exc()
                failed += 1
    print(f"\n{passed} passed, {failed} failed")
    raise SystemExit(1 if failed else 0)
