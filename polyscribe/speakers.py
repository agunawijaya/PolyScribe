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
from dataclasses import dataclass
from pathlib import Path


SIDECAR_SUFFIX = ".polyscribe.json"
NAME_MAX_LEN = 40
# Field tambahan di sidecar (kontrak membolehkan): pemetaan sebelum simpan
# terakhir, supaya "Urungkan" tetap bisa sesudah dialog/aplikasi ditutup.
UNDO_KEY = "speakers_before_last_save"

# Palet kontrak §3: (emoji untuk .md, warna kotak di GUI, nama warna).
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
        raise ValueError("Nama tidak boleh mengandung titik dua (:) karena "
                         "merusak format .txt.")
    if len(cleaned.splitlines()) > 1:
        raise ValueError("Nama tidak boleh mengandung baris baru.")
    if len(cleaned) > NAME_MAX_LEN:
        raise ValueError(f"Nama terlalu panjang ({len(cleaned)} karakter, "
                         f"maksimal {NAME_MAX_LEN}).")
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


def color_indexes(speakers: dict) -> dict[str, int]:
    """label -> indeks PALETTE. Warna milik ORANG: urut menurut label terkecil
    tiap orang, orang ke-9 dst. mengulang. Orang hasil gabung otomatis memakai
    warna label terkecilnya."""
    return {label: i % len(PALETTE)
            for i, group in enumerate(groups(speakers))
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
    return new


def new_merges(old: dict, new: dict) -> list[list[str]]:
    """Grup di `new` yang menyatukan label yang di `old` belum satu orang."""
    before = [set(g) for g in merged_groups(old)]
    return [g for g in merged_groups(new)
            if not any(set(g) <= b for b in before)]


def split_group(speakers: dict, group: list[str]) -> dict:
    """"Pisahkan": kosongkan nama semua anggota kecuali label terkecil."""
    new = copy.deepcopy(speakers)
    members = sorted(group, key=label_sort_key)
    for label in members[1:]:
        new[label]["name"] = None
    # Kasus pinggir: nama grup = label mentah anggota lain (mis. SPEAKER_00 diberi
    # nama "SPEAKER_01"). Mengosongkan anggota saja tak memisahkan apa pun.
    if any(set(g) & set(members[1:]) and members[0] in g for g in merged_groups(new)):
        new[members[0]]["name"] = None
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


def snippet(text: str, limit: int = QUOTE_MAX_CHARS) -> str:
    """Potong di batas kata. Urutan karakter tak disentuh (penting untuk Arab)."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit + 1]
    cut = cut.rsplit(" ", 1)[0] if " " in cut else text[:limit]
    return cut.rstrip() + "…"


def _sample_candidates(data: dict, label: str) -> list[dict]:
    entries = data["entries"]
    other_turns = [t for t in data.get("turns") or [] if t["speaker"] != label]
    found = []
    for i, e in enumerate(entries):
        if e["type"] != "line" or e["speaker"] != label:
            continue
        if e["end"] - e["start"] < SAMPLE_MIN_S:
            continue
        neighbours = entries[max(0, i - 1):i] + entries[i + 1:i + 2]
        if any(n["type"] == "note" for n in neighbours):
            continue
        if any(min(e["end"], t["end"]) > max(e["start"], t["start"])
               for t in other_turns):
            continue
        found.append(e)
    return found


def pick_samples(data: dict, label: str) -> list[Sample]:
    """Maksimal 3 sampel: yang terpanjang dari tiap sepertiga rekaman; sepertiga
    yang kosong diisi kandidat terpanjang yang tersisa. Terurut waktu."""
    candidates = _sample_candidates(data, label)
    if not candidates:
        return []
    duration = data.get("duration_s") or max(e["end"] for e in _line_entries(data))
    third = duration / 3.0

    def length(e):
        return e["end"] - e["start"]

    chosen = []
    for k in range(3):
        inside = [e for e in candidates
                  if (min(2, int(e["start"] // third)) if third > 0 else 0) == k]
        if inside:
            chosen.append(max(inside, key=length))
    for e in sorted(candidates, key=length, reverse=True):
        if len(chosen) >= SAMPLE_MAX_COUNT:
            break
        if e not in chosen:
            chosen.append(e)

    return [Sample(start=e["start"], end=min(e["end"], e["start"] + SAMPLE_CLIP_S),
                   quote=snippet(e["text"]))
            for e in sorted(chosen, key=lambda e: e["start"])]


# --- Baca & simpan sidecar ------------------------------------------------------

def load_sidecar(path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("format_version") != 1:
        raise ValueError("Format sidecar tidak dikenal (bukan format_version 1).")
    if not isinstance(data.get("entries"), list) or \
            not isinstance(data.get("speakers"), dict):
        raise ValueError("Sidecar tidak lengkap (entries/speakers hilang).")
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
