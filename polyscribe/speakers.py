"""Kenali Pembicara: logika nama, gabung, undo, dan pemilihan sampel.

Kontraknya ada di docs/OUTPUT_FORMAT.md. Prinsip yang dijaga di sini: `entries`
di sidecar (teks + label mentah) TIDAK PERNAH diubah. Yang diubah hanya pemetaan
label -> nama, lalu .txt dan .md dirender ulang. Gabung terjadi semata karena dua
label punya nama tampilan yang sama, jadi selalu bisa dibatalkan.

Modul ini bebas Tkinter supaya bisa diuji tanpa jendela.
"""

import copy
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .i18n import t
from .loopguard import LoopDetector, _normalize, _repeat_run


SIDECAR_SUFFIX = ".polyscribe.json"
NAME_MAX_LEN = 40
# Field tambahan di sidecar (kontrak membolehkan): pemetaan sebelum simpan
# terakhir, supaya "Urungkan" tetap bisa sesudah dialog/aplikasi ditutup.
UNDO_KEY = "speakers_before_last_save"
# Kontrak §1: nama sebuah label tepat sebelum ia masuk grup gabung.
BEFORE_MERGE_KEY = "name_before_merge"

# Palet kontrak §3, indeks 0-7: (emoji untuk .md, warna kotak di GUI, nama warna).
PALETTE = [
    ("🔵", "#1f6feb", "biru"),
    ("🟢", "#2da44e", "hijau"),
    ("🟠", "#f0883e", "oranye"),
    ("🟣", "#8250df", "ungu"),
    ("🔴", "#d1242f", "merah"),
    ("🟡", "#f2cc0c", "kuning"),
    ("🟤", "#8b5a2b", "cokelat"),
    ("⚫", "#24292f", "abu gelap"),
]

# Aturan sampel (ARCHITECTURE.md mobile §5).
SAMPLE_MIN_S = 2.0
SAMPLE_CLIP_S = 8.0
SAMPLE_MAX_COUNT = 3
QUOTE_MAX_CHARS = 140
QUOTE_MIN_CHARS = 40
# Satu kata diulang berturut-turut sebanyak ini = loop halusinasi.
SAMPLE_WORD_REPEAT = 4
RLM = "\u200f"          # Right-to-Left Mark, hanya untuk teks di layar


# --- Nama & gabung -------------------------------------------------------------

def label_sort_key(label: str):
    """SPEAKER_02 sebelum SPEAKER_10; label tanpa nomor (SPEAKER_??) paling akhir."""
    m = re.search(r"(\d+)$", label)
    return (0, int(m.group(1)), label) if m else (1, 0, label)


def display_name(label: str, speakers: dict) -> str:
    name = (speakers.get(label) or {}).get("name")
    return name if name else label


def validate_name(name: str | None) -> str | None:
    """Rapikan nama yang diketik user. Kosong -> None (belum diberi nama).
    Melempar ValueError dengan pesan siap-tampil bila nama tak boleh dipakai."""
    cleaned = (name or "").strip()
    if not cleaned:
        return None
    if ":" in cleaned:
        raise ValueError(t("name.colon"))
    if len(cleaned.splitlines()) > 1:
        raise ValueError(t("name.newline"))
    if len(cleaned) > NAME_MAX_LEN:
        raise ValueError(t("name.too_long", length=len(cleaned), max=NAME_MAX_LEN))
    return cleaned


def _person_key(label: str, speakers: dict) -> str:
    return display_name(label, speakers).strip().casefold()


def groups(speakers: dict) -> list[list[str]]:
    """Daftar "orang": tiap orang = label-label yang nama tampilannya sama (tak
    peka huruf besar/kecil). Terurut menurut label terkecil tiap orang."""
    people: dict[str, list[str]] = {}
    for label in sorted(speakers, key=label_sort_key):
        people.setdefault(_person_key(label, speakers), []).append(label)
    return list(people.values())


def merged_groups(speakers: dict) -> list[list[str]]:
    return [g for g in groups(speakers) if len(g) > 1]


def raw_color_index(label: str) -> int:
    """Warna = nomor label mentah (SPEAKER_09 -> 1). Tanpa nomor -> ⚫."""
    m = re.search(r"(\d+)$", label)
    return int(m.group(1)) % len(PALETTE) if m else len(PALETTE) - 1


def color_indexes(speakers: dict) -> dict[str, int]:
    """label -> indeks PALETTE. Orang hasil gabung memakai warna label terkecilnya;
    karena warna tak bergantung urutan, gabung/pisah tak menggeser warna orang lain."""
    return {label: raw_color_index(group[0])
            for group in groups(speakers)
            for label in group}


def apply_names(speakers: dict, typed: dict[str, str | None]) -> dict:
    """Pemetaan baru dari isian user (tidak mengubah `speakers` asli).

    Ejaan anggota satu orang diseragamkan mengikuti label terkecil: "budi" dan
    "Budi" memang digabung, jadi di .txt pun harus tampil satu ejaan."""
    new = copy.deepcopy(speakers)
    for label, raw in typed.items():
        new.setdefault(label, {})["name"] = validate_name(raw)
    for group in merged_groups(new):
        spelling = display_name(group[0], new)
        for label in group:
            if new[label].get("name"):
                new[label]["name"] = spelling
    _track_merge_origins(speakers, new)
    return new


def _track_merge_origins(old: dict, new: dict) -> None:
    """Isi/hapus `name_before_merge` di `new` setelah pemetaan berubah dari `old`.

    Label yang baru masuk sebuah grup mencatat namanya tepat sebelum perubahan ini.
    Label yang tetap bersama teman segrupnya mempertahankan catatan lamanya (grup
    yang bertambah anggota atau berganti nama masih bisa dipisah ke awal). Label
    yang tak lagi tergabung tak butuh catatan."""
    old_group = {label: set(g) for g in merged_groups(old) for label in g}
    new_group = {label: set(g) for g in merged_groups(new) for label in g}
    for label, info in new.items():
        if label not in new_group:
            info.pop(BEFORE_MERGE_KEY, None)
            continue
        companions = old_group.get(label, set()) - {label}
        if companions & new_group[label]:
            continue
        info[BEFORE_MERGE_KEY] = (old.get(label) or {}).get("name")


def new_merges(old: dict, new: dict) -> list[list[str]]:
    """Grup di `new` yang menyatukan label yang di `old` belum satu orang."""
    before = [set(g) for g in merged_groups(old)]
    return [g for g in merged_groups(new)
            if not any(set(g) <= b for b in before)]


def split_group(speakers: dict, group: list[str]) -> dict:
    """"Pisahkan": tiap anggota kembali ke nama sebelum digabung.

    Kalau sementara itu nama pulihan sama dengan orang lain, hasilnya gabungan
    baru; dialog memeriksanya lewat new_merges() dan meminta konfirmasi."""
    new = copy.deepcopy(speakers)
    members = sorted(group, key=label_sort_key)
    recorded = [label for label in members if BEFORE_MERGE_KEY in new[label]]
    if recorded:
        for label in recorded:
            new[label]["name"] = new[label].pop(BEFORE_MERGE_KEY)
    else:
        # Gabungan tanpa catatan (sidecar dibuat sebelum field ini ada): kosongkan
        # semua kecuali label terkecil.
        for label in members[1:]:
            new[label]["name"] = None
        # Nama grup = label mentah anggota lain (mis. SPEAKER_00 dinamai
        # "SPEAKER_01") -> label terkecil juga harus dikosongkan.
        if any(set(g) & set(members[1:]) and members[0] in g
               for g in merged_groups(new)):
            new[members[0]]["name"] = None
    _track_merge_origins(speakers, new)
    return new


# --- Statistik & sampel ---------------------------------------------------------

def _line_entries(data: dict) -> list[dict]:
    return [e for e in data["entries"] if e["type"] == "line"]


def speaker_stats(data: dict) -> dict[str, dict]:
    """label -> {"duration_s", "percent", "turns"}. Persen terhadap total durasi
    BICARA semua orang, bukan durasi rekaman. "turns" = jumlah baris transkrip."""
    stats = {label: {"duration_s": 0.0, "percent": 0.0, "turns": 0}
             for label in data["speakers"]}
    for e in _line_entries(data):
        s = stats.setdefault(e["speaker"], {"duration_s": 0.0, "percent": 0.0,
                                            "turns": 0})
        s["duration_s"] += max(0.0, e["end"] - e["start"])
        s["turns"] += 1
    total = sum(s["duration_s"] for s in stats.values())
    if total > 0:
        for s in stats.values():
            s["percent"] = 100.0 * s["duration_s"] / total
    return stats


@dataclass
class Sample:
    start: float        # detik, awal klip
    end: float          # detik, akhir klip (maks start + 8)
    quote: str
    mixed: bool = False  # sampel cadangan: mungkin bercampur suara lain


def snippet(text: str, limit: int = QUOTE_MAX_CHARS) -> str:
    """Potong di batas kata. Urutan karakter tak disentuh (penting untuk Arab)."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit + 1]
    cut = cut.rsplit(" ", 1)[0] if " " in cut else text[:limit]
    return cut.rstrip() + "…"


def display_quote(quote: str) -> str:
    """Kutipan untuk LAYAR. Yang huruf kuat pertamanya Arab diapit RLM di awal dan
    di akhir: `…` di awal/akhir adalah karakter netral, dan tanpa RLM Tk menaruhnya
    di sisi yang keliru. Tak pernah dipakai untuk sidecar, .txt, atau .md."""
    for ch in quote:
        direction = unicodedata.bidirectional(ch)
        if direction in ("L", "R", "AL"):
            return RLM + quote + RLM if direction == "AL" else quote
    return quote


def is_repetitive(text: str) -> bool:
    """True bila teks berbau loop halusinasi, dinilai dengan alat loopguard.

    Detektornya saja tak cukup untuk satu baris: ambangnya (frasa >= 2 kata diulang
    6x) meloloskan satu kata yang diulang 7x, yang nyata terjadi di rekaman uji."""
    if LoopDetector().feed(text):
        return True
    words = [_normalize(w) for w in text.split()]
    words = [w for w in words if w]
    return any(_repeat_run(words, i, 1, 1)[1] >= SAMPLE_WORD_REPEAT
               for i in range(len(words)))


def _clean_window_start(entry: dict, other_turns: list[dict]):
    """Awal jendela klip (maks 8 dtk) yang tak tumpang tindih turn label lain.

    Jendela dicari di DALAM baris: mulai dari awal baris, geser per 1 dtk, dan
    akhir baris juga dicoba. Dipakai jendela bersih pertama. None = tak ada.
    (Dulu tumpang tindih dicek untuk seluruh baris, padahal klip hanya 8 dtk.)"""
    width = min(SAMPLE_CLIP_S, _length(entry))
    last = entry["end"] - width
    starts = [entry["start"] + k for k in range(int(last - entry["start"]) + 1)]
    for t0 in starts + [last]:
        window_end = t0 + width
        if not any(min(window_end, turn["end"]) > max(t0, turn["start"])
                   for turn in other_turns):
            return t0
    return None


def estimate_quote(text: str, line_start: float, line_dur: float,
                   t0: float, width: float) -> str:
    """PERKIRAAN teks yang jatuh di jendela [t0, t0+width] dari sebuah baris.

    Posisi dan panjang karakter dihitung proporsional terhadap waktu:
        awal  = len(teks) * (t0 - start) / durasi
        panjang = len(teks) * width / durasi   (min 40, maks 140 karakter)
    Ini tebakan, bukan penyelarasan kata: sidecar tidak membawa word-level
    timestamp dan kontraknya tak berubah. Potongan dipotong di batas kata, dan
    `…` ditulis di sisi yang terpotong. Urutan karakter tak disentuh (penting untuk Arab)."""
    text = " ".join(text.split())
    n = len(text)
    if n == 0 or line_dur <= 0:
        return ""
    a = int(n * (t0 - line_start) / line_dur)
    a = min(max(a, 0), n)
    if n - a < QUOTE_MIN_CHARS:             # sisa dari awal terlalu pendek -> mundur
        a = max(0, n - QUOTE_MIN_CHARS)
        if a > 0 and text[a - 1] != " ":    # mundur ke awal kata, bukan ke tengah kata
            space = text.rfind(" ", 0, a)
            a = space + 1 if space != -1 else 0
    length = int(round(n * width / line_dur))
    length = min(QUOTE_MAX_CHARS, max(QUOTE_MIN_CHARS, length))
    b = min(n, a + length)
    if a > 0 and text[a - 1] != " ":        # awal jatuh di tengah kata -> maju ke spasi
        space = text.find(" ", a, b)
        if space != -1:
            a = space + 1
    if b < n:                               # akhir jatuh di tengah kata -> mundur ke spasi
        space = text.rfind(" ", a, b)
        if space > a:
            b = space
    if b < n and b - a < QUOTE_MIN_CHARS:   # terlalu pendek setelah dipotong -> maju ke spasi
        space = text.find(" ", a + QUOTE_MIN_CHARS)
        b = space if space != -1 else n
    piece = text[a:b].strip()
    if a > 0:
        piece = "…" + piece
    if b < n:
        piece = piece + "…"
    return piece


def _window_candidates(data: dict, label: str) -> list[tuple[dict, float]]:
    """Baris label yang lolos saringan, beserta awal jendela bersihnya."""
    entries = data["entries"]
    other_turns = [turn for turn in data.get("turns") or []
                   if turn["speaker"] != label]
    found = []
    for i, e in enumerate(entries):
        if e["type"] != "line" or e["speaker"] != label:
            continue
        if _length(e) < SAMPLE_MIN_S:
            continue
        neighbours = entries[max(0, i - 1):i] + entries[i + 1:i + 2]
        if any(n["type"] == "note" for n in neighbours):
            continue
        if is_repetitive(e["text"]):
            continue
        t0 = _clean_window_start(e, other_turns)
        if t0 is not None:
            found.append((e, t0))
    return found


def _length(entry: dict) -> float:
    return entry["end"] - entry["start"]


def _to_sample(entry: dict, t0: float, mixed: bool = False) -> Sample:
    width = min(SAMPLE_CLIP_S, _length(entry))
    return Sample(start=t0, end=t0 + width,
                  quote=estimate_quote(entry["text"], entry["start"],
                                       _length(entry), t0, width),
                  mixed=mixed)


def pick_samples(data: dict, label: str) -> list[Sample]:
    """Maksimal 3 sampel: dari tiap sepertiga rekaman, baris terpanjang yang punya
    jendela bersih; sepertiga kosong diisi kandidat terpanjang yang tersisa.
    Terurut waktu.

    Tanpa kandidat bersih: satu sampel cadangan (baris terpanjang label itu, jendela
    dari awal baris), ditandai `mixed`. Daftar kosong hanya bila label tak punya
    baris sama sekali."""
    candidates = _window_candidates(data, label)
    if not candidates:
        own = [e for e in _line_entries(data) if e["speaker"] == label]
        if not own:
            return []
        usable = [e for e in own if not is_repetitive(e["text"])] or own
        best = max(usable, key=_length)
        return [_to_sample(best, best["start"], mixed=True)]

    duration = data.get("duration_s") or max(e["end"] for e in _line_entries(data))
    third = duration / 3.0

    def bucket(t0):
        return min(2, int(t0 // third)) if third > 0 else 0

    chosen: list[tuple[dict, float]] = []
    for k in range(3):
        inside = [c for c in candidates if bucket(c[1]) == k]
        if inside:
            chosen.append(max(inside, key=lambda c: _length(c[0])))
    for c in sorted(candidates, key=lambda c: _length(c[0]), reverse=True):
        if len(chosen) >= SAMPLE_MAX_COUNT:
            break
        if not any(c[0] is e for e, _ in chosen):
            chosen.append(c)

    return [_to_sample(e, t0) for e, t0 in sorted(chosen, key=lambda c: c[1])]


# --- Baca & simpan sidecar ------------------------------------------------------

def load_sidecar(path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("format_version") != 1:
        raise ValueError(t("sidecar.bad_version"))
    if not isinstance(data.get("entries"), list) or \
            not isinstance(data.get("speakers"), dict):
        raise ValueError(t("sidecar.incomplete"))
    return data


def sibling_path(sidecar_path, suffix: str) -> Path:
    """"x.polyscribe.json" -> "x.txt" / "x.md" di folder yang sama."""
    p = Path(sidecar_path)
    return p.with_name(p.name[:-len(SIDECAR_SUFFIX)] + suffix)


def txt_matches_sidecar(sidecar_path) -> bool:
    """False bila .txt di disk bukan hasil render sidecar ini — mis. diedit
    tangan, atau ditimpa run lain. Menyimpan nama akan menimpanya, jadi UI harus
    bertanya dulu."""
    from .formatting import render_txt_from_sidecar

    txt = sibling_path(sidecar_path, ".txt")
    if not txt.exists():
        return True
    data = load_sidecar(sidecar_path)
    on_disk = txt.read_text(encoding="utf-8-sig", errors="replace")
    candidates = [data["speakers"]]
    if data.get(UNDO_KEY):
        # Simpan yang terputus di tengah (sidecar sudah baru, .txt masih lama).
        candidates.append(data[UNDO_KEY])
    return any(on_disk == render_txt_from_sidecar({**data, "speakers": s})
               for s in candidates)


def write_outputs(sidecar_path, data: dict) -> None:
    """Sidecar dulu (sumber kebenaran), lalu .txt dan .md. Semuanya atomik."""
    from . import formatting

    formatting.write_sidecar(sidecar_path, data)
    formatting.write_txt_from_sidecar(sibling_path(sidecar_path, ".txt"), data)
    formatting.write_md_from_sidecar(sibling_path(sidecar_path, ".md"), data)


def save_speakers(sidecar_path, new_speakers: dict) -> dict:
    """Simpan pemetaan nama baru. Hanya `speakers` (+ catatan undo) yang berubah.
    Simpan tanpa perubahan tidak menimpa catatan undo."""
    data = load_sidecar(sidecar_path)
    if new_speakers != data["speakers"]:
        data[UNDO_KEY] = data["speakers"]
        data["speakers"] = new_speakers
    write_outputs(sidecar_path, data)
    return data


def undo_last_save(sidecar_path) -> dict:
    """Pulihkan pemetaan sebelum simpan terakhir (satu tingkat)."""
    data = load_sidecar(sidecar_path)
    previous = data.pop(UNDO_KEY, None)
    if previous is not None:
        data["speakers"] = previous
        write_outputs(sidecar_path, data)
    return data
