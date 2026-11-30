"""Uji Kenali Pembicara: sidecar, rename, gabung/undo, sampel, dan .md.

File ditulis lewat penulis yang sama dengan pipeline (IncrementalTxtWriter),
jadi klaim "byte-identik" diuji pada byte di disk, bukan pada string di memori.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from polyscribe import speakers as spk
from polyscribe.merge import MergedLine
from polyscribe.formatting import (
    IncrementalTxtWriter, render_txt_from_sidecar, render_md_from_sidecar,
    write_txt_from_sidecar, sidecar_path_for, md_path_for,
)


ARABIC = "إن شاء الله، سنبدأ الاجتماع الآن. هل أنتم جاهزون؟"
NOTE = "[00:00:40] === PERINGATAN: kemungkinan loop ==="


def _run(folder, items=None, **meta):
    """Tiru satu run: tulis lewat writer lalu commit. Kembalikan writer-nya."""
    items = items or [
        MergedLine(5.2, 11.8, "SPEAKER_00", "Selamat pagi: semua."),
        MergedLine(12.0, 15.1, "SPEAKER_01", ARABIC),
        MergedLine(16.0, 22.0, "SPEAKER_02", "Agenda pertama SPEAKER_00 dulu."),
        NOTE,
        MergedLine(45.0, 50.0, "SPEAKER_01", "Setuju."),
    ]
    writer = IncrementalTxtWriter(os.path.join(folder, "rapat.m4a"))
    writer.meta = {"duration_s": 60.0, "language": "auto", **meta}
    for item in items:
        if isinstance(item, str):
            writer.write_note(item)
        else:
            writer.write_line(item)
    writer.close()
    return writer


def _snapshot(writer):
    return writer.path.read_bytes(), writer.md_path.read_bytes()


def _rename(writer, **names):
    data = spk.load_sidecar(writer.sidecar_path)
    typed = {f"SPEAKER_{k[1:]}": v for k, v in names.items()}   # s00="Budi"
    return spk.save_speakers(writer.sidecar_path,
                             spk.apply_names(data["speakers"], typed))


def test_ac_r1_render_without_rename_is_byte_identical():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d)
        original = w.path.read_bytes()
        copy = Path(d) / "ulang.txt"
        write_txt_from_sidecar(copy, spk.load_sidecar(w.sidecar_path))
        assert copy.read_bytes() == original
        # Simpan tanpa mengisi nama pun tak boleh mengubah satu byte.
        spk.save_speakers(w.sidecar_path,
                          spk.load_sidecar(w.sidecar_path)["speakers"])
        assert w.path.read_bytes() == original


def test_sidecar_fields_and_arabic_roundtrip():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d, cancelled=True)
        raw = w.sidecar_path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf")
        assert ARABIC.encode("utf-8") in raw          # bukan \uXXXX
        data = spk.load_sidecar(w.sidecar_path)
        assert data["format_version"] == 1 and data["audio_file"] == "rapat.m4a"
        assert data["cancelled"] is True
        assert list(data["speakers"]) == ["SPEAKER_00", "SPEAKER_01", "SPEAKER_02"]
        assert [e["type"] for e in data["entries"]] == \
            ["line", "line", "line", "note", "line"]
        assert data["entries"][1]["text"] == ARABIC
        assert not list(Path(d).glob("*.part"))


def test_reset_clears_entries_and_untouched_writer_keeps_old_files():
    with tempfile.TemporaryDirectory() as d:
        audio = os.path.join(d, "rapat.m4a")
        w = IncrementalTxtWriter(audio)
        w.write_line(MergedLine(0, 1, "SPEAKER_00", "versi streaming"))
        w.reset()
        w.write_line(MergedLine(0, 1, "SPEAKER_00", "versi word-level"))
        w.close()
        entries = spk.load_sidecar(sidecar_path_for(audio))["entries"]
        assert [e["text"] for e in entries] == ["versi word-level"]
        before = _snapshot(w), w.sidecar_path.read_bytes()
        IncrementalTxtWriter(audio).close()           # run tanpa satu baris pun
        assert (_snapshot(w), w.sidecar_path.read_bytes()) == before


def test_failed_sidecar_removes_stale_one_and_warns():
    with tempfile.TemporaryDirectory() as d:
        _run(d)
        w = IncrementalTxtWriter(os.path.join(d, "rapat.m4a"))
        w.meta = {"duration_s": object()}             # tak bisa di-JSON-kan
        w.write_line(MergedLine(0, 1, "SPEAKER_00", "run baru"))
        w.close()
        assert not w.sidecar_written and w.warnings
        assert not w.sidecar_path.exists()
        assert "run baru" in w.path.read_text(encoding="utf-8-sig")


def test_rename_changes_only_the_label():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d)
        before = w.path.read_bytes()
        entries = spk.load_sidecar(w.sidecar_path)["entries"]
        data = _rename(w, s01="  Aisyah ")
        after = w.path.read_bytes()
        assert after == before.replace(b"] SPEAKER_01:", b"] Aisyah:")
        assert after != before
        assert data["entries"] == entries
        assert "**Aisyah**" in w.md_path.read_text(encoding="utf-8")


def test_merge_then_split_is_byte_identical():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d)
        _rename(w, s00="Budi")
        before = _snapshot(w)
        data = _rename(w, s02="budi")                 # beda huruf besar/kecil
        assert spk.merged_groups(data["speakers"]) == [["SPEAKER_00", "SPEAKER_02"]]
        assert data["speakers"]["SPEAKER_02"]["name"] == "Budi"
        assert _snapshot(w) != before
        group = spk.merged_groups(data["speakers"])[0]
        spk.save_speakers(w.sidecar_path, spk.split_group(data["speakers"], group))
        assert _snapshot(w) == before


def test_undo_restores_previous_mapping_byte_identical():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d)
        _rename(w, s00="Budi", s02="Ali")
        before = _snapshot(w)
        _rename(w, s02="Budi")
        _rename(w, s02="Budi")                        # simpan ulang tanpa perubahan
        data = spk.undo_last_save(w.sidecar_path)
        assert _snapshot(w) == before
        assert spk.UNDO_KEY not in data               # hanya satu tingkat


def test_new_merges_only_reports_unconfirmed_ones():
    old = {f"SPEAKER_0{i}": {"name": None} for i in range(4)}
    one = spk.apply_names(old, {"SPEAKER_00": "Budi", "SPEAKER_02": "Budi"})
    assert spk.new_merges(old, one) == [["SPEAKER_00", "SPEAKER_02"]]
    assert spk.new_merges(one, one) == []
    two = spk.apply_names(one, {"SPEAKER_03": "BUDI"})
    assert spk.new_merges(one, two) == [["SPEAKER_00", "SPEAKER_02", "SPEAKER_03"]]
    assert spk.new_merges(two, one) == []             # mengecilkan grup: bukan gabung


def test_name_equal_to_raw_label_merges_and_can_still_be_split():
    old = {"SPEAKER_00": {"name": None}, "SPEAKER_01": {"name": None}}
    new = spk.apply_names(old, {"SPEAKER_00": "speaker_01"})
    assert spk.merged_groups(new) == [["SPEAKER_00", "SPEAKER_01"]]
    assert spk.merged_groups(spk.split_group(new, ["SPEAKER_00", "SPEAKER_01"])) == []


def test_name_validation():
    assert spk.validate_name("  Budi ") == "Budi"
    assert spk.validate_name("   ") is None
    assert spk.validate_name(None) is None
    assert spk.validate_name("x" * 40) == "x" * 40
    for bad in ("Budi: bos", "Bu\ndi", "Bu\rdi", "Bu di", "x" * 41):
        try:
            spk.validate_name(bad)
        except ValueError:
            continue
        raise AssertionError(f"seharusnya ditolak: {bad!r}")


def _sample_data(entries, turns=None, duration=90.0):
    data = {"duration_s": duration, "speakers": {"SPEAKER_00": {"name": None}},
            "entries": entries}
    if turns is not None:
        data["turns"] = turns
    return data


def _line(start, end, label="SPEAKER_00", text="halo"):
    return {"type": "line", "start": start, "end": end, "speaker": label,
            "text": text}


def test_pick_samples_one_longest_per_third():
    data = _sample_data([_line(0, 3), _line(5, 15), _line(35, 39), _line(40, 52),
                         _line(70, 73), _line(80, 81.5)])
    got = spk.pick_samples(data, "SPEAKER_00")
    assert [s.start for s in got] == [5, 40, 70]
    assert [s.end for s in got] == [13, 48, 73]       # klip maks 8 dtk


def test_pick_samples_fills_empty_thirds():
    data = _sample_data([_line(0, 3), _line(4, 10), _line(11, 15), _line(16, 18)])
    assert [s.start for s in spk.pick_samples(data, "SPEAKER_00")] == [0, 4, 11]


def test_pick_samples_skips_overlap_notes_and_short():
    entries = [
        _line(0, 5),                                  # tumpang tindih turn lain
        _line(10, 15),                                # tepat sebelum note
        {"type": "note", "text": NOTE},
        _line(20, 25),                                # tepat sesudah note
        _line(30, 31.9),                              # < 2 dtk
        _line(40, 45),                                # bersih
        _line(46, 52, label="SPEAKER_01"),            # label lain
    ]
    turns = [{"start": 4.0, "end": 6.0, "speaker": "SPEAKER_01"},
             {"start": 0.0, "end": 60.0, "speaker": "SPEAKER_00"},
             {"start": 45.0, "end": 52.0, "speaker": "SPEAKER_01"}]  # hanya bersentuhan
    got = spk.pick_samples(_sample_data(entries, turns), "SPEAKER_00")
    assert [s.start for s in got] == [40]
    # Tanpa turns, pemilihan memakai entries saja.
    got = spk.pick_samples(_sample_data(entries), "SPEAKER_00")
    assert [s.start for s in got] == [0, 40]


def test_snippet_cuts_at_word_boundary_keeps_arabic_order():
    long = " ".join([ARABIC] * 6)
    cut = spk.snippet(long)
    assert cut.endswith("…") and len(cut) <= 141
    assert long.startswith(cut[:-1]) and long[len(cut) - 1] == " "
    assert spk.snippet(ARABIC) == ARABIC


def test_md_structure_grouping_and_note_breaks_group():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d, items=[
            MergedLine(5, 11, "SPEAKER_00", "satu"),
            MergedLine(12, 15, "SPEAKER_00", "dua"),
            NOTE,
            MergedLine(41, 44, "SPEAKER_00", "tiga"),
            MergedLine(45, 57, "SPEAKER_01", ARABIC),
        ])
        raw = md_path_for(str(w.audio_path)).read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw
        date = spk.load_sidecar(w.sidecar_path)["created_at"][:10]
        assert raw.decode("utf-8") == (
            "# rapat\n\n"
            f"**Tanggal:** {date} · **Durasi:** 00:01:00 · **Pembicara:** 2\n\n"
            "| | Pembicara | Durasi bicara |\n|---|---|---|\n"
            "| 🔵 | **SPEAKER_00** | 12 dtk (50%) |\n"
            "| 🟢 | **SPEAKER_01** | 12 dtk (50%) |\n\n"
            "---\n\n"
            "🔵 **SPEAKER_00** · `00:00:05`\nsatu\n\n"
            "dua\n\n"
            f"> ⚠️ {NOTE}\n\n"
            "🔵 **SPEAKER_00** · `00:00:41`\ntiga\n\n"
            f"🟢 **SPEAKER_01** · `00:00:45`\n{ARABIC}\n")


def test_md_merged_person_color_percent_and_minutes():
    data = {
        "audio_file": "r.m4a", "created_at": "2026-11-30T14:05:11+04:00",
        "duration_s": 3735.4,
        "speakers": {"SPEAKER_00": {"name": None}, "SPEAKER_01": {"name": "Budi"},
                     "SPEAKER_02": {"name": None}, "SPEAKER_03": {"name": "Budi"}},
        "entries": [_line(0, 600, "SPEAKER_00"), _line(600, 900, "SPEAKER_01"),
                    _line(900, 1500, "SPEAKER_03"), _line(1500, 2000, "SPEAKER_02")],
    }
    md = render_md_from_sidecar(data)
    assert "**Pembicara:** 3" in md
    assert "| 🟢 | **Budi** | 15 mnt (45%) |" in md     # warna label terkecilnya
    assert "| 🟠 | **SPEAKER_02** | 8 mnt (25%) |" in md
    # SPEAKER_01 & SPEAKER_03 berurutan milik satu orang -> satu header saja.
    assert md.count("🟢 **Budi** · ") == 1


def test_palette_repeats_after_eight():
    mapping = {f"SPEAKER_{i:02d}": {"name": None} for i in range(10)}
    colors = spk.color_indexes(mapping)
    assert colors["SPEAKER_07"] == 7 and colors["SPEAKER_08"] == 0


def test_md_transcript_text_matches_txt():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d)
        _rename(w, s00="Budi", s02="Budi")
        md = w.md_path.read_text(encoding="utf-8")
        for e in spk.load_sidecar(w.sidecar_path)["entries"]:
            assert e["text"] in md
            assert e["text"] in w.path.read_text(encoding="utf-8-sig")


def test_txt_mismatch_is_detected():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d)
        assert spk.txt_matches_sidecar(w.sidecar_path)
        _rename(w, s00="Budi")
        assert spk.txt_matches_sidecar(w.sidecar_path)
        with open(w.path, "a", encoding="utf-8") as fh:
            fh.write("catatan tangan\n")
        assert not spk.txt_matches_sidecar(w.sidecar_path)


def test_load_sidecar_rejects_unknown_format():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "x.polyscribe.json"
        path.write_text(json.dumps({"format_version": 2}), encoding="utf-8")
        try:
            spk.load_sidecar(path)
        except ValueError:
            return
        raise AssertionError("format_version 2 seharusnya ditolak")


def test_pipeline_stop_writes_cancelled_sidecar():
    """transcribe_file asli (ASR & diarizer palsu): Stop di tengah tetap menulis
    sidecar bertanda cancelled, lengkap dengan turns, dan bisa di-rename."""
    import threading
    import wave
    from polyscribe import pipeline
    from polyscribe.asr.base import AsrSegment
    from polyscribe.config import Config
    from polyscribe.diarization.base import SpeakerTurn
    from polyscribe.progress import ProgressSink

    stop = threading.Event()

    class FakeAsr:
        name = "asr-palsu"

        def load(self):
            pass

        def transcribe(self, wav, sink, cancel_event):
            for i in range(6):
                if i == 4:
                    stop.set()
                yield AsrSegment(start=i * 5.0, end=i * 5.0 + 4, text=f"kalimat {i}.",
                                 words=None, language="en")

    class FakeDiarizer:
        name = "pyannote"

        def diarize(self, wav, sink, stereo_path=None):
            return [SpeakerTurn(i * 5.0, i * 5.0 + 4, f"x{i % 2}") for i in range(6)]

    class Sink(ProgressSink):
        def emit(self, event):
            pass

    patched = {"select_asr_backend": lambda caps, cfg: FakeAsr(),
               "select_diarizer": lambda cfg: FakeDiarizer(),
               "load_diarizer_with_fallback": lambda d, cfg, sink: d}
    originals = {k: getattr(pipeline, k) for k in patched}
    try:
        for key, value in patched.items():
            setattr(pipeline, key, value)
        with tempfile.TemporaryDirectory() as d:
            audio_path = os.path.join(d, "stop.wav")
            with wave.open(audio_path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(16000)
                w.writeframes(bytes(2 * 16000 * 30))
            res = pipeline.transcribe_file(audio_path, Config(), Sink(), stop)
            assert res.cancelled and res.sidecar_path and not res.output_warnings
            data = spk.load_sidecar(res.sidecar_path)
            assert data["cancelled"] is True and data["asr_backend"] == "asr-palsu"
            assert data["diarizer"] == "pyannote" and data["duration_s"] == 30.0
            assert len(data["turns"]) == 6
            assert set(data["speakers"]) <= {t["speaker"] for t in data["turns"]}
            lines = [e for e in data["entries"] if e["type"] == "line"]
            assert len(lines) == len(res.lines) > 0
            before = Path(res.txt_path).read_bytes()
            spk.save_speakers(res.sidecar_path, data["speakers"])
            assert Path(res.txt_path).read_bytes() == before
    finally:
        for key, value in originals.items():
            setattr(pipeline, key, value)


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:
            failed += 1
            print("FAIL", t.__name__, repr(e))
    print(f"\n{len(tests) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
