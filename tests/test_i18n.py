"""Uji teks dua bahasa: tak ada kunci yatim, placeholder cocok, GUI jalan di EN."""

import os
import re
import string
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from polyscribe import i18n
from polyscribe.asr.cloud import list_providers


def _fields(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_every_key_exists_in_both_languages():
    ids, ens = set(i18n.STRINGS["id"]), set(i18n.STRINGS["en"])
    assert set(i18n.STRINGS) == set(i18n.LANGUAGE_NAMES) == {"id", "en"}
    assert not ids ^ ens, f"kunci yatim: {sorted(ids ^ ens)}"


def test_no_empty_text_and_placeholders_match():
    for key, text in i18n.STRINGS["id"].items():
        other = i18n.STRINGS["en"][key]
        assert text.strip() and other.strip(), key
        assert _fields(text) == _fields(other), (key, _fields(text), _fields(other))


def test_every_text_can_be_formatted():
    """Tiap placeholder benar-benar bisa diisi lewat t() (mis. {key} tak boleh
    bertabrakan dengan nama parameter t)."""
    try:
        for language in ("id", "en"):
            i18n.set_language(language)
            for key, text in i18n.STRINGS[language].items():
                filled = i18n.t(key, **{name: "x" for name in _fields(text)})
                assert not _fields(filled), (language, key)
    finally:
        i18n.set_language("id")


def test_keys_used_in_code_exist():
    """Tangkap salah ketik kunci sebelum jadi KeyError di layar user."""
    pattern = re.compile(r'(?<![\w.])(?:i18n\.)?t\(\s*"([a-z_0-9.]+)"')
    used = set()
    for path in (ROOT / "polyscribe").rglob("*.py"):
        used |= set(pattern.findall(path.read_text(encoding="utf-8")))
    assert len(used) > 100, len(used)                  # regex masih bekerja
    missing = used - set(i18n.STRINGS["id"])
    assert not missing, sorted(missing)


def test_dynamic_keys_exist():
    """Kunci yang disusun saat jalan (tak terlihat oleh pencarian di atas)."""
    from polyscribe import gui

    keys = [f"asr_lang.{code}" for code in gui.ASR_LANG_CODES]
    keys += [k for base in gui.MODE_TEXT_KEY.values() for k in (base, base + "_hint")]
    keys += [f"stage.{s}" for s in
             ("load", "diarize_prep", "diarize", "transcribe", "merge", "done")]
    keys += ["keys.prompt_secret", "keys.prompt_plain", "val.dur_google_cloud",
             "val.dur_azure", "val.dur_generic", "val.size_google_cloud",
             "val.size_generic"]
    for key in keys:
        assert key in i18n.STRINGS["id"], key


def test_every_provider_has_texts():
    try:
        for language in ("id", "en"):
            i18n.set_language(language)
            for p in list_providers():
                for field in ("display_name", "languages", "notes", "recommendation"):
                    assert getattr(p, field), (language, p.key, field)
    finally:
        i18n.set_language("id")


def test_language_is_saved_and_bad_files_fall_back():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "ui_settings.json")
        assert i18n.load_saved_language(path) == "id"          # belum ada file
        i18n.save_language("en", path)
        assert i18n.load_saved_language(path) == "en"
        for junk in ("bukan json", "[]", '{"ui_language": "fr"}'):
            Path(path).write_text(junk, encoding="utf-8")
            assert i18n.load_saved_language(path) == "id", junk
    try:
        i18n.set_language("fr")
        assert i18n.get_language() == "id"
    finally:
        i18n.set_language("id")


def test_cli_facing_messages_stay_indonesian_by_default():
    from polyscribe.asr.cloud import validate_audio

    assert i18n.get_language() == "id"
    assert "tak ditemukan" in validate_audio("groq", "tidak-ada.mp3").error


def test_english_gui_builds_and_maps_choices():
    try:
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
    except Exception as e:
        print(f"  SKIP GUI (Tk tak tersedia: {type(e).__name__})")
        return
    from polyscribe import gui

    try:
        i18n.set_language("en")
        app = gui.PolyScribeApp(root)
        assert app.ui_lang_combo.get() == "English"
        assert str(app.start_btn.cget("text")) == "Start"
        for label, code in (("English", "en"), ("Indonesian", "id"),
                            ("Auto (multilingual)", "auto")):
            app.lang_var.set(label)
            assert app._build_config().primary_language == code, label
        assert app._build_config().ui_language == "en"
        assert app.mode_var.get() == "Accurate — separates fast exchanges (slower)"
        assert app._build_config().diarizer_choice == "pyannote"
        app.mode_var.set(app.mode_labels["sherpa"])
        app._update_mode_hint()
        assert app._build_config().diarizer_choice == "sherpa"
        assert str(app.mode_hint.cget("text")).startswith("Fast (sherpa)")
        # Cloud terpilih tetap dikenali memakai label Inggris.
        app.backend_var.set(app.backend_cloud)
        app._on_backend_changed()
        assert app._build_config().asr_backend == "cloud"
    finally:
        i18n.set_language("id")
        root.destroy()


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
