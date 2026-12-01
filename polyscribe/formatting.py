"""Penulis .txt yang aman untuk teks Arab (RTL).

Format baris: `[hh:mm:ss] SPEAKER_00: teks`. Ditulis utf-8-sig (UTF-8 + BOM)
supaya Notepad Windows langsung mengenalinya sebagai UTF-8 — teks Arab tidak
jadi mojibake. Karakter Arab sudah membawa arah RTL-nya sendiri; kita TIDAK
membalik apa pun, biarkan viewer yang urus bidi.
"""

import json
import os
import re
from datetime import datetime
from pathlib import Path

from . import i18n
from . import speakers as spk
from .merge import MergedLine


# LRM (Left-to-Right Mark). Disisipkan setelah titik dua supaya di sebagian
# viewer, prefiks jam+label tidak "loncat" ke kanan saat teksnya Arab.
LRM = "‎"


def format_timestamp(seconds: float) -> str:
    """detik -> "hh:mm:ss" (jam ikut ditulis biar rekaman panjang tetap jelas)."""
    seconds = max(0, int(round(seconds)))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def format_span(seconds: float) -> str:
    """detik -> "8 mnt 31 dtk" — durasi untuk pesan peringatan, bukan timestamp."""
    m, s = divmod(max(0, int(round(seconds))), 60)
    return f"{m} mnt {s} dtk" if m else f"{s} dtk"


def format_line(line: MergedLine) -> str:
    ts = format_timestamp(line.start)
    return f"[{ts}] {line.speaker}:{LRM} {line.text}"


def render(lines: list[MergedLine]) -> str:
    return "\n".join(format_line(ln) for ln in lines) + ("\n" if lines else "")


def output_path_for(audio_path: str) -> Path:
    """Path .txt di sebelah file audio asli (nama sama, ekstensi .txt)."""
    p = Path(audio_path)
    return p.with_suffix(".txt")


def write_txt(lines: list[MergedLine], audio_path: str) -> str:
    """Tulis hasil di sebelah file audio asli. Kembalikan path .txt-nya."""
    out = output_path_for(audio_path)
    out.write_text(render(lines), encoding="utf-8-sig")
    return str(out)


# --- Sidecar & render ulang (docs/OUTPUT_FORMAT.md) ---------------------------

def sidecar_path_for(audio_path: str) -> Path:
    return output_path_for(audio_path).with_suffix(spk.SIDECAR_SUFFIX)


def md_path_for(audio_path: str) -> Path:
    return output_path_for(audio_path).with_suffix(".md")


def _write_atomic(path, content: str, encoding: str, newline=None) -> None:
    """Tulis ke .part lalu os.replace — file lama tak pernah setengah-tertimpa."""
    path = Path(path)
    part = path.with_suffix(path.suffix + ".part")
    with open(part, "w", encoding=encoding, newline=newline) as fh:
        fh.write(content)
    os.replace(part, path)


def render_txt_from_sidecar(data: dict) -> str:
    """Isi .txt dari sidecar, dengan nama tampilan menggantikan label mentah."""
    out = []
    for e in data["entries"]:
        if e["type"] == "note":
            out.append(e["text"])
        else:
            name = spk.display_name(e["speaker"], data["speakers"])
            out.append(format_line(MergedLine(e["start"], e["end"], name, e["text"])))
    return "".join(line + "\n" for line in out)


def _talk_time(seconds: float) -> str:
    # Di bawah semenit ditulis detik, supaya tak muncul "0 mnt".
    if seconds < 60:
        return i18n.t("md.seconds", value=int(seconds + 0.5))
    return i18n.t("md.minutes", value=int(seconds / 60 + 0.5))


# Awalan sintaks blok markdown menurut kontrak §3. Angka + "." / ")" hanya
# dihitung bila diikuti spasi atau akhir baris, supaya "3.5" tak tersentuh.
_MD_BLOCK_START = re.compile(r"^(?:[#\-*+>|]|\d+(?=[.)](?:\s|$))[.)])")


def _escape_md(text: str) -> str:
    """Tambah `\` di depan tanda sintaks blok. Untuk angka, backslash ditaruh di
    depan tanda bacanya (`1\. satu`), bukan di depan angka."""
    m = _MD_BLOCK_START.match(text)
    if not m:
        return text
    at = m.end() - 1 if m.group(0)[0].isdigit() else 0
    return text[:at] + "\\" + text[at:]


def render_md_from_sidecar(data: dict) -> str:
    """Isi .md sesuai kontrak §3. Label mengikuti bahasa UI yang sedang aktif."""
    mapping = data["speakers"]
    colors = spk.color_indexes(mapping)
    stats = spk.speaker_stats(data)
    people = spk.groups(mapping)
    total = sum(s["duration_s"] for s in stats.values())

    def emoji(label):
        return spk.PALETTE[colors[label]][0]

    blocks = [
        f"# {Path(data['audio_file']).stem}",
        f"**{i18n.t('md.date')}:** {data['created_at'][:10]} · "
        f"**{i18n.t('md.duration')}:** {format_timestamp(data['duration_s'])} · "
        f"**{i18n.t('md.speakers')}:** {len(people)}",
    ]

    table = [f"| | {i18n.t('md.speakers')} | {i18n.t('md.talk_time')} |",
             "|---|---|---|"]
    talk = [sum(stats[label]["duration_s"] for label in group) for group in people]
    # Terlama bicara di atas; seri -> label terkecil dulu (urutan `people`).
    for i in sorted(range(len(people)), key=lambda i: -talk[i]):
        first = people[i][0]
        percent = int(100.0 * talk[i] / total + 0.5) if total > 0 else 0
        name = spk.display_name(first, mapping).replace("|", "\\|")
        table.append(f"| {emoji(first)} | **{name}** | "
                     f"{_talk_time(talk[i])} ({percent}%) |")
    blocks += ["\n".join(table), "---"]

    # Entry berurutan milik orang yang sama berbagi satu header. Header dan tiap
    # entry jadi blok sendiri (dipisah baris kosong) = paragraf sendiri.
    person_of = {label: i for i, group in enumerate(people) for label in group}
    current = None
    for e in data["entries"]:
        if e["type"] == "note":
            blocks.append(f"> ⚠️ {e['text']}")
            current = None
            continue
        person = person_of[e["speaker"]]
        if person != current:
            first = people[person][0]
            blocks.append(f"{emoji(first)} **{spk.display_name(first, mapping)}** · "
                          f"`{format_timestamp(e['start'])}`")
            current = person
        blocks.append(_escape_md(e["text"]))

    return "\n\n".join(blocks) + "\n"


def write_sidecar(path, data: dict) -> None:
    _write_atomic(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                  encoding="utf-8")


def write_txt_from_sidecar(path, data: dict) -> None:
    # newline=None sama dengan penulis .txt saat run (CRLF di Windows), supaya
    # render ulang tanpa rename byte-identik dengan hasil run.
    _write_atomic(path, render_txt_from_sidecar(data), encoding="utf-8-sig")


def write_md_from_sidecar(path, data: dict) -> None:
    _write_atomic(path, render_md_from_sidecar(data), encoding="utf-8",
                  newline="\n")


class IncrementalTxtWriter:
    """Penulis .txt yang meng-append baris begitu final — bukan sekali tulis di
    akhir. Kalau run panjang terputus (mesin sleep/di-kill), transkrip parsial
    tetap ada di disk. Encoding tetap utf-8-sig (BOM di baris pertama).

    Dua pengaman kehilangan data (brief 17 #1):
      1. **Lazy open** — file BARU disentuh saat baris pertama benar-benar siap.
         Kalau run mati sebelum ada baris, `.txt` LAMA (hasil transkrip sebelumnya)
         tetap utuh; kita tak pernah membuka mode "w" yang mengosongkannya.
      2. **Tulis ke `.txt.part` lalu rename atomik** ke `.txt` saat close().
         `os.replace` di Windows atomik → hasil lama tak pernah setengah-tertimpa,
         dan bila run di-kill, transkrip parsial masih bisa diselamatkan dari
         file `.part` yang tertinggal.
    """

    def __init__(self, audio_path: str):
        self.path = output_path_for(audio_path)
        self.part_path = self.path.with_suffix(self.path.suffix + ".part")
        self._fh = None   # dibuka malas di write_line pertama

        # Bahan sidecar: salinan apa yang ditulis ke .txt, dalam urutan tulis.
        # Pipeline melengkapi `meta` (durasi, bahasa, backend, turns, cancelled).
        self.audio_path = audio_path
        self.sidecar_path = sidecar_path_for(audio_path)
        self.md_path = md_path_for(audio_path)
        self.meta: dict = {}
        self.entries: list[dict] = []
        self.created_at = datetime.now().astimezone().isoformat(timespec="seconds")
        self.sidecar_written = False
        self.warnings: list[str] = []   # sidecar/.md gagal ditulis

    def _ensure_open(self) -> None:
        if self._fh is None:
            # utf-8-sig menaruh BOM otomatis saat file dibuka untuk ditulis.
            self._fh = open(self.part_path, "w", encoding="utf-8-sig")

    def write_line(self, line: MergedLine) -> None:
        self._ensure_open()
        self._fh.write(format_line(line) + "\n")
        self._fh.flush()   # pastikan sampai ke disk tiap baris
        # float() karena sebagian backend memberi angka numpy (tak bisa di-JSON-kan)
        self.entries.append({"type": "line", "start": float(line.start),
                             "end": float(line.end), "speaker": line.speaker,
                             "text": line.text})

    def write_note(self, text: str) -> None:
        """Tulis satu baris mentah (bukan baris transkrip) — mis. peringatan loop.
        Ikut mekanisme lazy-open + commit yang sama."""
        self._ensure_open()
        self._fh.write(text + "\n")
        self._fh.flush()
        self.entries.append({"type": "note", "text": text})

    def reset(self) -> None:
        """Buang isi .part streaming untuk ditulis ULANG dengan hasil word-level
        (brief 27). Dipanggil HANYA setelah run ASR selesai normal — jadi tak ada
        risiko interupsi lagi; re-merge di memori itu cepat. .txt LAMA tetap tak
        tersentuh (belum pernah commit). Tutup & hapus .part; write berikutnya
        lazy-open .part baru (BOM utuh)."""
        if self._fh is not None and not self._fh.closed:
            self._fh.close()
        self._fh = None
        self.entries = []
        try:
            self.part_path.unlink()
        except FileNotFoundError:
            pass

    def close(self) -> None:
        """Commit: tutup lalu rename atomik .part -> .txt.

        Dipakai pada selesai normal DAN batal rapi (Stop) — di kedua kasus isi
        .part valid sampai titik henti, jadi layak jadi .txt. Kalau belum pernah
        menulis apa pun, tak melakukan apa-apa (.txt lama utuh)."""
        if self._fh is None:
            return
        if not self._fh.closed:
            self._fh.close()
        # Baru sekarang .txt lama tergantikan, dan hanya oleh hasil lengkap-sampai-
        # titik-henti. Rename di Windows atomik.
        os.replace(self.part_path, self.path)
        self._write_companions()

    def _sidecar_data(self) -> dict:
        lines = [e for e in self.entries if e["type"] == "line"]
        labels = sorted({e["speaker"] for e in lines}, key=spk.label_sort_key)
        data = {
            "format_version": 1,
            "audio_file": Path(self.audio_path).name,
            "created_at": self.created_at,
            "duration_s": max((e["end"] for e in lines), default=0.0),
            "language": None,
            "asr_backend": None,
            "diarizer": None,
            "cancelled": False,
        }
        data.update(self.meta)
        data["speakers"] = {label: {"name": None} for label in labels}
        data["entries"] = self.entries
        return data

    def _write_companions(self) -> None:
        """Sidecar + .md di sebelah .txt. Kegagalan di sini tidak menggagalkan
        run (.txt sudah aman), tapi dicatat supaya user diberi tahu."""
        try:
            data = self._sidecar_data()
            write_sidecar(self.sidecar_path, data)
            self.sidecar_written = True
        except (OSError, TypeError, ValueError) as e:
            self.warnings.append(i18n.t("warn.sidecar", error=e))
            # Sidecar lama sudah tak cocok dengan .txt baru. Kalau dibiarkan,
            # rename nanti menimpa .txt baru dengan transkrip lama.
            try:
                self.sidecar_path.unlink(missing_ok=True)
            except OSError:
                self.warnings.append(i18n.t("warn.sidecar_stale",
                                            path=self.sidecar_path))
            return
        try:
            write_md_from_sidecar(self.md_path, data)
        except (OSError, KeyError, ValueError) as e:
            self.warnings.append(i18n.t("warn.md", error=e))

    def discard(self) -> None:
        """Batal-karena-error: tutup handle TANPA rename.

        .txt lama (hasil bagus sebelumnya) dibiarkan utuh; file .part yang berisi
        parsial ditinggalkan supaya masih bisa diselamatkan manual bila perlu."""
        if self._fh is not None and not self._fh.closed:
            self._fh.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        # Keluar normal -> commit; keluar karena exception -> jangan timpa .txt.
        if exc and exc[0] is not None:
            self.discard()
        else:
            self.close()
