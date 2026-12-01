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

from polyscribe import i18n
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


def _split_all(writer):
    mapping = spk.load_sidecar(writer.sidecar_path)["speakers"]
    group = spk.merged_groups(mapping)[0]
    spk.save_speakers(writer.sidecar_path, spk.split_group(mapping, group))


def _full_snapshot(writer):
    return _snapshot(writer), spk.load_sidecar(writer.sidecar_path)["speakers"]


def test_split_two_labels_named_at_once_is_byte_identical():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d)
        before = _full_snapshot(w)
        data = _rename(w, s00="Budi", s02="Budi")
        assert data["speakers"]["SPEAKER_00"]["name_before_merge"] is None
        assert data["speakers"]["SPEAKER_02"]["name_before_merge"] is None
        _split_all(w)
        assert _full_snapshot(w) == before


def test_split_after_renaming_ali_to_budi_is_byte_identical():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d)
        _rename(w, s00="Budi", s02="Ali")
        before = _full_snapshot(w)
        data = _rename(w, s02="Budi")
        assert data["speakers"]["SPEAKER_02"]["name_before_merge"] == "Ali"
        _split_all(w)
        assert _full_snapshot(w) == before


def test_split_still_works_after_later_unrelated_saves():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d)
        _rename(w, s00="Budi", s02="Ali")
        _rename(w, s02="Budi")
        _rename(w, s01="Aisyah")                       # Urungkan tak lagi cukup
        _split_all(w)
        assert spk.load_sidecar(w.sidecar_path)["speakers"] == {
            "SPEAKER_00": {"name": "Budi"}, "SPEAKER_01": {"name": "Aisyah"},
            "SPEAKER_02": {"name": "Ali"}}


def _blank(count):
    return {f"SPEAKER_{i:02d}": {"name": None} for i in range(count)}


def test_growing_or_renaming_a_group_keeps_original_names():
    two = spk.apply_names(_blank(3), {"SPEAKER_00": "Budi", "SPEAKER_01": "Budi"})
    three = spk.apply_names(two, {"SPEAKER_02": "Budi"})
    renamed = spk.apply_names(three, {k: "Budiman" for k in three})
    for mapping in (three, renamed):
        split = spk.split_group(mapping, list(mapping))
        assert split == _blank(3), split


def test_leaving_a_group_drops_the_record():
    merged = spk.apply_names(_blank(2), {"SPEAKER_00": "Budi", "SPEAKER_01": "Budi"})
    apart = spk.apply_names(merged, {"SPEAKER_01": "Ali"})
    assert apart == {"SPEAKER_00": {"name": "Budi"}, "SPEAKER_01": {"name": "Ali"}}


def test_saving_without_changes_adds_no_fields():
    named = spk.apply_names(_blank(2), {"SPEAKER_00": "Budi"})
    assert spk.apply_names(named, {"SPEAKER_00": "Budi", "SPEAKER_01": ""}) == named


def test_moving_to_another_group_records_the_name_just_before():
    start = spk.apply_names(_blank(4), {"SPEAKER_00": "A", "SPEAKER_01": "A",
                                        "SPEAKER_02": "B", "SPEAKER_03": "B"})
    moved = spk.apply_names(start, {"SPEAKER_01": "B"})
    assert moved["SPEAKER_01"]["name_before_merge"] == "A"
    split = spk.split_group(moved, ["SPEAKER_01", "SPEAKER_02", "SPEAKER_03"])
    assert split["SPEAKER_01"]["name"] == "A"
    assert split["SPEAKER_02"]["name"] is None and split["SPEAKER_03"]["name"] is None


def test_split_that_collides_with_someone_else_is_reported():
    """Nama pulihan sama dengan orang lain -> dialog harus minta konfirmasi."""
    named = spk.apply_names(_blank(3), {"SPEAKER_01": "Ali"})
    merged = spk.apply_names(named, {"SPEAKER_00": "Budi", "SPEAKER_01": "Budi"})
    other = spk.apply_names(merged, {"SPEAKER_02": "Ali"})
    split = spk.split_group(other, ["SPEAKER_00", "SPEAKER_01"])
    assert spk.new_merges(other, split) == [["SPEAKER_01", "SPEAKER_02"]]
    # Gabungan baru itu pun tercatat: memisahkannya memulihkan keadaan sebelumnya.
    assert spk.split_group(split, ["SPEAKER_01", "SPEAKER_02"]) == {
        "SPEAKER_00": {"name": None}, "SPEAKER_01": {"name": "Budi"},
        "SPEAKER_02": {"name": "Ali"}}


def test_split_without_records_still_separates():
    old = {"SPEAKER_00": {"name": "Budi"}, "SPEAKER_02": {"name": "Budi"}}
    split = spk.split_group(old, ["SPEAKER_00", "SPEAKER_02"])
    assert split == {"SPEAKER_00": {"name": "Budi"}, "SPEAKER_02": {"name": None}}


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


# Potongan baris nyata dari run uji D1 (screenshot 03): satu kata 7x berturut.
LOOP = ("يمكنك دفع الفواتير وكل المستحقات " + "المتحركة " * 7 +
        "مرة واحدة بخاصية ادفع الكل")


def test_looping_text_is_recognised():
    assert spk.is_repetitive(LOOP)
    assert spk.is_repetitive("نعم نعم نعم نعم")            # ambang: 4
    assert spk.is_repetitive("Thank you. " * 6)            # tertangkap loopguard
    assert spk.is_repetitive("okay, Okay. OKAY okay")      # tanda baca & kapital
    assert not spk.is_repetitive("نعم نعم نعم")
    assert not spk.is_repetitive("Yes yes yes, that is very very good.")
    assert not spk.is_repetitive(ARABIC)


def test_looping_line_is_not_offered_as_sample():
    data = _sample_data([_line(0, 20, text=LOOP), _line(30, 35), _line(60, 66)])
    got = spk.pick_samples(data, "SPEAKER_00")
    assert [s.start for s in got] == [30, 60]
    assert not any(s.mixed for s in got)


def test_fallback_takes_longest_line_even_if_overlapping():
    entries = [_line(0, 5), _line(10, 40), _line(50, 51)]
    turns = [{"start": 0.0, "end": 90.0, "speaker": "SPEAKER_01"}]
    got = spk.pick_samples(_sample_data(entries, turns), "SPEAKER_00")
    assert [(s.start, s.end, s.mixed) for s in got] == [(10, 18, True)]


def test_fallback_prefers_non_looping_line_but_never_returns_nothing():
    data = _sample_data([_line(0, 30, text=LOOP), _line(40, 41, text="halo")])
    got = spk.pick_samples(data, "SPEAKER_00")
    assert [(s.start, s.mixed) for s in got] == [(40, True)]
    only_loop = _sample_data([_line(0, 30, text=LOOP)])
    assert [s.mixed for s in spk.pick_samples(only_loop, "SPEAKER_00")] == [True]


def test_label_without_lines_has_no_sample():
    data = _sample_data([_line(0, 5)])
    assert spk.pick_samples(data, "SPEAKER_05") == []


def test_display_quote_wraps_arabic_first_text_in_rlm_both_sides():
    R = "‏"
    assert spk.display_quote(ARABIC) == R + ARABIC + R
    assert spk.display_quote("2026: " + ARABIC) == R + "2026: " + ARABIC + R
    assert spk.display_quote("Dubai Now " + ARABIC) == "Dubai Now " + ARABIC
    assert spk.display_quote("2026 … !") == "2026 … !"
    long = spk.snippet(" ".join([ARABIC] * 6))
    assert spk.display_quote(long) == R + long + R        # awal "…"-less; akhir "…"
    assert spk.display_quote(ARABIC).startswith("‏")


def test_md_escape_rules_from_contract():
    from polyscribe.formatting import _escape_md
    cases = {"1. satu": "1\. satu", "12) dua": "12\) dua", "3.5 juta": "3.5 juta",
             "- butir": "\- butir", "2026": "2026", "# judul": "\# judul",
             "> kutip": "\> kutip", "| pipa": "\| pipa", "1.": "1\.",
             "biasa - # 1. satu": "biasa - # 1. satu", ARABIC: ARABIC}
    for raw, want in cases.items():
        assert _escape_md(raw) == want, (raw, _escape_md(raw), want)


def test_md_escapes_block_syntax_only_at_line_start():
    starts = ["# judul", "- butir", "* bintang", "+ plus", "> kutip", "| pipa",
              "1. satu", "12) dua", "1.", "3.5 juta"]
    plain = ["biasa # - * > |", "2026 adalah tahunnya", ARABIC, "(1) buka"]
    entries = [_line(i, i + 1, text=text) for i, text in enumerate(starts + plain)]
    md = render_md_from_sidecar({
        "audio_file": "r.m4a", "created_at": "2026-12-01T10:00:00+04:00",
        "duration_s": 20.0, "speakers": {"SPEAKER_00": {"name": None}},
        "entries": entries + [{"type": "note", "text": "- catatan mesin"}]})
    paragraphs = md.rstrip("\n").split("\n\n")
    for text in starts:
        escaped = {"1. satu": r"1\. satu", "12) dua": r"12\) dua", "1.": r"1\.",
                   "3.5 juta": "3.5 juta"}.get(text, "\\" + text)
        assert escaped in paragraphs, text
    for text in plain:
        assert text in paragraphs, text
    assert "> ⚠️ - catatan mesin" in paragraphs             # note tak diubah


def test_md_every_header_and_entry_is_its_own_paragraph():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d)
        md = w.md_path.read_text(encoding="utf-8")
        body = md.split("---\n\n", 2)[-1].rstrip("\n")
        assert all("\n" not in block for block in body.split("\n\n"))


def test_md_labels_follow_ui_language_txt_does_not():
    with tempfile.TemporaryDirectory() as d:
        w = _run(d)
        txt = w.path.read_bytes()
        try:
            i18n.set_language("en")
            spk.save_speakers(w.sidecar_path,
                              spk.load_sidecar(w.sidecar_path)["speakers"])
            md = w.md_path.read_text(encoding="utf-8")
        finally:
            i18n.set_language("id")
        assert "**Date:** " in md and "**Duration:** " in md
        assert "**Speakers:** 3" in md and "| | Speakers | Speaking time |" in md
        assert " sec (" in md and " dtk" not in md
        assert NOTE in md and ARABIC in md
        assert w.path.read_bytes() == txt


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
            "🔵 **SPEAKER_00** · `00:00:05`\n\nsatu\n\n"
            "dua\n\n"
            f"> ⚠️ {NOTE}\n\n"
            "🔵 **SPEAKER_00** · `00:00:41`\n\ntiga\n\n"
            f"🟢 **SPEAKER_01** · `00:00:45`\n\n{ARABIC}\n")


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
    # Tabel diurutkan menurut durasi bicara terbesar, bukan nomor label.
    rows = [line for line in md.splitlines() if line.startswith(("| 🔵", "| 🟢", "| 🟠"))]
    assert [r.split("**")[1] for r in rows] == ["Budi", "SPEAKER_00", "SPEAKER_02"]
    # SPEAKER_01 & SPEAKER_03 berurutan milik satu orang -> satu header saja.
    assert md.count("🟢 **Budi** · ") == 1


def test_color_is_raw_label_number():
    mapping = {f"SPEAKER_{i:02d}": {"name": None} for i in (0, 3, 7, 8, 9)}
    mapping["SPEAKER_??"] = {"name": None}
    colors = spk.color_indexes(mapping)
    assert colors == {"SPEAKER_00": 0, "SPEAKER_03": 3, "SPEAKER_07": 7,
                      "SPEAKER_08": 0, "SPEAKER_09": 1, "SPEAKER_??": 7}
    assert spk.PALETTE[7][0] == "⚫"


def test_colors_of_others_stay_put_through_merge_and_split():
    start = {f"SPEAKER_{i:02d}": {"name": None} for i in range(4)}
    before = spk.color_indexes(start)
    merged = spk.apply_names(start, {"SPEAKER_01": "Budi", "SPEAKER_02": "Budi"})
    colors = spk.color_indexes(merged)
    assert colors["SPEAKER_02"] == before["SPEAKER_01"]    # warna label terkecil
    assert colors["SPEAKER_03"] == before["SPEAKER_03"]    # dulu bergeser
    split = spk.split_group(merged, ["SPEAKER_01", "SPEAKER_02"])
    assert spk.color_indexes(split) == before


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

            # Titik masuk proses pekerja: bahasa UI datang lewat config.
            import queue
            stop.clear()
            events = queue.Queue()
            try:
                pipeline.run_pipeline_to_queue(
                    audio_path, Config(ui_language="en"), events, stop)
            finally:
                i18n.set_language("id")
            items = list(events.queue)
            assert items[-1][0] == "done", items[-1]
            assert "decoding audio" in [e.message for k, e in items if k == "progress"]
            md = Path(res.txt_path).with_suffix(".md").read_text(encoding="utf-8")
            assert "**Speakers:**" in md
    finally:
        for key, value in originals.items():
            setattr(pipeline, key, value)


def test_clean_window_found_inside_a_long_line():
    """Baris 30 dtk yang tumpang tindih di ujung-ujungnya masih punya jendela 8 dtk
    bersih di tengah (T3): klip & kutipan memakai jendela itu."""
    entries = [_line(0, 30, text="satu dua tiga empat lima enam tujuh delapan")]
    turns = [{"start": 0.0, "end": 10.0, "speaker": "SPEAKER_01"},
             {"start": 22.0, "end": 30.0, "speaker": "SPEAKER_01"}]
    got = spk.pick_samples(_sample_data(entries, turns), "SPEAKER_00")
    assert [(s.start, s.end, s.mixed) for s in got] == [(10.0, 18.0, False)]
    assert got[0].quote, "kutipan tak boleh kosong"


def test_first_clean_window_is_used_not_the_last():
    entries = [_line(0, 40, text=" ".join(f"kata{i}" for i in range(20)))]
    turns = [{"start": 0.0, "end": 4.0, "speaker": "SPEAKER_01"},
             {"start": 30.0, "end": 40.0, "speaker": "SPEAKER_01"}]
    got = spk.pick_samples(_sample_data(entries, turns), "SPEAKER_00")
    assert got[0].start == 4.0           # bukan 0 (kena), bukan yang terakhir


def test_line_overlapping_everywhere_falls_back_to_mixed_sample():
    entries = [_line(0, 8, text="halo semua orang")]
    turns = [{"start": 0.0, "end": 8.0, "speaker": "SPEAKER_01"}]
    got = spk.pick_samples(_sample_data(entries, turns), "SPEAKER_00")
    assert [(s.start, s.end, s.mixed) for s in got] == [(0.0, 8.0, True)]


def test_short_line_window_is_the_line_itself():
    entries = [_line(10, 13, text="tiga detik saja")]
    got = spk.pick_samples(_sample_data(entries), "SPEAKER_00")
    assert [(s.start, s.end) for s in got] == [(10, 13)]


def test_estimated_quote_is_word_cut_and_marks_both_sides():
    vocab = [f"kata{i}" for i in range(60)]
    text = " ".join(vocab)                              # 60 baris waktu 60 dtk
    middle = spk.estimate_quote(text, 0.0, 60.0, 30.0, 8.0)
    assert middle.startswith("…") and middle.endswith("…")
    inner = middle.strip("…").split()
    assert inner and all(w in vocab for w in inner)     # tak ada kata terpotong
    assert len(middle.strip("…")) <= spk.QUOTE_MAX_CHARS
    head = spk.estimate_quote(text, 0.0, 60.0, 0.0, 8.0)
    assert not head.startswith("…") and head.endswith("…")
    assert spk.estimate_quote("halo dunia", 0.0, 2.0, 0.0, 2.0) == "halo dunia"


def test_estimated_quote_keeps_arabic_order_and_reading_direction():
    text = " ".join([ARABIC] * 5)
    piece = spk.estimate_quote(text, 0.0, 50.0, 20.0, 8.0)
    core = piece.strip("…")
    assert core and core in " ".join(text.split())      # urutan karakter utuh
    assert spk.display_quote(core).endswith("‏")


def test_estimated_quote_is_at_least_forty_characters():
    text = "a b c d e f g h i j k l m n o p q r s t u v w x y z " * 3
    piece = spk.estimate_quote(text, 0.0, 300.0, 100.0, 1.0)   # tebakan sangat pendek
    assert len(piece.strip("…")) >= spk.QUOTE_MIN_CHARS


def test_quote_near_end_is_pulled_back_to_forty_characters():
    """Kasus SPEAKER_03 (D1e): baris 90 karakter, awal jatuh di karakter 66 -> sisa
    24 karakter. Awal dimundurkan sampai kutipan 40 karakter, di batas kata."""
    text = " ".join(f"kata{i:02d}" for i in range(13))  # 13 x 6 huruf + 12 spasi = 90
    assert len(text) == 90
    piece = spk.estimate_quote(text, 0.0, 90.0, 66.0, 8.0)
    core = piece.strip("…")
    assert len(core) >= spk.QUOTE_MIN_CHARS, (len(core), piece)
    assert piece.startswith("…")                       # ada teks sebelumnya -> "…" di awal
    assert core in text                                # kata utuh, tak dikarang
    assert not piece.endswith("…")                     # sampai akhir baris, tak terpotong
    short = "pendek sekali"                              # baris < 40 karakter: seluruhnya
    assert spk.estimate_quote(short, 0.0, 10.0, 8.0, 2.0) == short


def test_stop_during_diarization_writes_nothing_and_cleans_work_dir():
    """Stop sebelum ASR: tak ada .txt/.md/sidecar baru, dan .txt lama di sebelah audio
    tak dianggap hasil run ini (txt_written=False). Folder kerja dibersihkan."""
    import threading
    import wave
    from polyscribe import pipeline
    from polyscribe.config import Config
    from polyscribe.diarization.base import SpeakerTurn
    from polyscribe.progress import ProgressSink

    stop = threading.Event()

    class NoAsr:
        name = "asr-palsu"

        def load(self):
            pass                          # pipeline memuat ASR sebelum diarization

        def transcribe(self, wav, sink, cancel_event):
            raise AssertionError("ASR tak boleh jalan setelah Stop saat diarization")

    class StopDuringDiarize:
        name = "pyannote"

        def diarize(self, wav, sink, stereo_path=None):
            stop.set()                    # pengguna menekan Stop di tengah diarization
            return [SpeakerTurn(0.0, 4.0, "x0")]

    class Sink(ProgressSink):
        def emit(self, event):
            pass

    originals = {k: getattr(pipeline, k) for k in
                 ("select_asr_backend", "select_diarizer", "load_diarizer_with_fallback")}
    try:
        pipeline.select_asr_backend = lambda caps, cfg: NoAsr()
        pipeline.select_diarizer = lambda cfg: StopDuringDiarize()
        pipeline.load_diarizer_with_fallback = lambda d, cfg, sink: d
        with tempfile.TemporaryDirectory() as d:
            audio_path = os.path.join(d, "stop.wav")
            with wave.open(audio_path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(16000)
                w.writeframes(bytes(2 * 16000 * 30))
            old_txt = os.path.join(d, "stop.txt")
            with open(old_txt, "w", encoding="utf-8-sig") as fh:
                fh.write("[00:00:01] SPEAKER_00: hasil run lama\n")
            work = os.path.join(d, "kerja")
            res = pipeline.transcribe_file(audio_path, Config(work_dir=work), Sink(), stop)
            assert res.cancelled and res.txt_written is False and not res.lines
            assert res.sidecar_path is None
            assert not os.path.exists(os.path.join(d, "stop.polyscribe.json"))
            assert not os.path.exists(os.path.join(d, "stop.md"))
            assert not os.path.exists(os.path.join(d, "stop.txt.part"))
            assert open(old_txt, encoding="utf-8-sig").read() == \
                "[00:00:01] SPEAKER_00: hasil run lama\n"
            assert not os.path.exists(work), "folder kerja harus dibersihkan"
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
