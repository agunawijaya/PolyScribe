"""Dialog "Kenali pembicara" (tk.Toplevel, non-blocking).

Hanya tampilan; aturan nama/gabung/undo/sampel ada di speakers.py. Dialog ini
cuma membaca sidecar dan memotong klip pendek, jadi aman di thread UI.
"""

import shutil
import tempfile
import tkinter as tk
import winsound
from pathlib import Path
from tkinter import messagebox, ttk

from . import audio, speakers
from .formatting import format_timestamp
from .i18n import format_span, t


QUOTE_WRAP_PX = 540      # harus muat di kartu pada lebar jendela awal 760 px


class SpeakerDialog:
    def __init__(self, parent, sidecar_path, on_saved=None):
        self.sidecar_path = Path(sidecar_path)
        self.on_saved = on_saved
        self.data = speakers.load_sidecar(self.sidecar_path)
        # Sidecar mencatat nama file audionya; audio ada di sebelahnya.
        self.audio_path = self.sidecar_path.with_name(self.data["audio_file"])
        self._clip_dir = Path(tempfile.mkdtemp(prefix="polyscribe_klip_"))
        self._closed = False
        self.name_vars: dict[str, tk.StringVar] = {}

        self.win = tk.Toplevel(parent)
        self.win.title(t("dlg.title", file=self.data["audio_file"]))
        height = min(760, self.win.winfo_screenheight() - 120)
        self.win.geometry(f"760x{height}")
        self.win.minsize(640, 420)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        # Aplikasi utama ditutup -> protocol di atas tak terpanggil, <Destroy> iya.
        self.win.bind("<Destroy>", self._on_destroy)
        self._build()
        self._fill_cards()

    # --- Susunan -------------------------------------------------------------
    def _build(self):
        outer = ttk.Frame(self.win, padding=10)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(1, weight=1)

        intro = t("dlg.intro")
        if not self.audio_path.exists():
            intro += "\n" + t("dlg.audio_missing", file=self.data["audio_file"])
        ttk.Label(outer, text=intro, wraplength=700, justify="left").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

        self.canvas = tk.Canvas(outer, highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(outer, orient="vertical", command=self.canvas.yview)
        scroll.grid(row=1, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.cards = ttk.Frame(self.canvas)
        cards_id = self.canvas.create_window((0, 0), window=self.cards, anchor="nw")
        self.cards.bind("<Configure>", lambda _e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(
            cards_id, width=e.width))
        self.win.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(
            -1 if e.delta > 0 else 1, "units"))

        self.status = ttk.Label(outer, text="", foreground="dark green",
                                wraplength=700)
        self.status.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))

        bottom = ttk.Frame(outer)
        bottom.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.undo_btn = ttk.Button(bottom, text=t("dlg.undo"), command=self.on_undo)
        self.undo_btn.pack(side="left")
        ttk.Button(bottom, text=t("dlg.save"), command=self.on_save).pack(side="right")
        ttk.Button(bottom, text=t("dlg.skip_all"), command=self.close).pack(
            side="right", padx=(0, 8))

    def _fill_cards(self, keep_typed: dict | None = None):
        """(Ulang) bangun kartu. keep_typed = isian belum tersimpan yang harus
        bertahan sesudah Pisahkan/Urungkan."""
        for child in self.cards.winfo_children():
            child.destroy()
        self.name_vars = {}
        self.cards.columnconfigure(0, weight=1)

        mapping = self.data["speakers"]
        colors = speakers.color_indexes(mapping)
        stats = speakers.speaker_stats(self.data)
        group_of = {label: g for g in speakers.merged_groups(mapping) for label in g}
        order = sorted(mapping, key=lambda l: (-stats[l]["duration_s"],
                                               speakers.label_sort_key(l)))
        for row, label in enumerate(order):
            self._build_card(row, label, stats[label],
                             speakers.PALETTE[colors[label]], group_of.get(label))
        for label, value in (keep_typed or {}).items():
            self.name_vars[label].set(value)

        has_undo = bool(self.data.get(speakers.UNDO_KEY))
        self.undo_btn.config(state="normal" if has_undo else "disabled")

    def _build_card(self, row, label, stat, color, group):
        card = ttk.Frame(self.cards, padding=8, relief="solid", borderwidth=1)
        card.grid(row=row, column=0, sticky="ew", pady=(0, 8), padx=(0, 4))
        card.columnconfigure(1, weight=1)

        head = ttk.Frame(card)
        head.grid(row=0, column=0, columnspan=2, sticky="w")
        tk.Frame(head, width=16, height=16, background=color[1]).pack(side="left")
        ttk.Label(head, text=label, font=("Segoe UI", 10, "bold")).pack(
            side="left", padx=(6, 10))
        ttk.Label(head, foreground="gray30",
                  text=t("dlg.stats", time=format_span(stat["duration_s"]),
                         percent=f"{stat['percent']:.0f}", turns=stat["turns"])).pack(
            side="left")

        next_row = 1
        if group:
            merged = ttk.Frame(card)
            merged.grid(row=next_row, column=0, columnspan=2, sticky="w", pady=(4, 0))
            name = speakers.display_name(group[0], self.data["speakers"])
            ttk.Label(merged, text=t("dlg.merged", labels=", ".join(group),
                                     name=name)).pack(side="left")
            ttk.Button(merged, text=t("dlg.split"),
                       command=lambda g=group: self.on_split(g)).pack(
                side="left", padx=(8, 0))
            next_row += 1

        samples = speakers.pick_samples(self.data, label)
        if not samples:
            ttk.Label(card, foreground="gray40", text=t("dlg.no_sample")).grid(
                row=next_row, column=0, columnspan=2, sticky="w", pady=(4, 0))
            next_row += 1
        for sample in samples:
            play = ttk.Button(card, width=12,
                              text=f"▶ {format_timestamp(sample.start)}",
                              command=lambda s=sample: self.play(s))
            play.grid(row=next_row, column=0, sticky="nw", pady=(4, 0))
            if not self.audio_path.exists():
                play.config(state="disabled")
            # Urutan Arab (bidi) diurus Windows, string jangan dibalik. RLM hanya
            # ditambahkan pada salinan yang tampil di layar.
            ttk.Label(card, text=speakers.display_quote(sample.quote),
                      wraplength=QUOTE_WRAP_PX, justify="left").grid(
                row=next_row, column=1, sticky="w", padx=(8, 0), pady=(4, 0))
            next_row += 1
            if sample.mixed:
                ttk.Label(card, text=t("dlg.mixed_sample"), foreground="gray40",
                          font=("Segoe UI", 8, "italic")).grid(
                    row=next_row, column=1, sticky="w", padx=(8, 0))
                next_row += 1

        entry_row = ttk.Frame(card)
        entry_row.grid(row=next_row, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(entry_row, text=t("dlg.name")).pack(side="left")
        var = tk.StringVar(value=self.data["speakers"][label].get("name") or "")
        self.name_vars[label] = var
        ttk.Entry(entry_row, textvariable=var, width=36).pack(side="left", padx=(6, 8))
        # Lewati = label ini tampil sebagai label asli (berlaku saat Simpan).
        ttk.Button(entry_row, text=t("dlg.skip"),
                   command=lambda v=var: v.set("")).pack(side="left")

    # --- Aksi ----------------------------------------------------------------
    def on_save(self):
        typed = {label: var.get() for label, var in self.name_vars.items()}
        for label, value in typed.items():
            try:
                speakers.validate_name(value)
            except ValueError as e:
                messagebox.showerror(t("dlg.bad_name_title"), f"{label}: {e}",
                                     parent=self.win)
                return
        old = self.data["speakers"]
        new = speakers.apply_names(old, typed)
        merges = speakers.new_merges(old, new)
        if merges and not self._confirm_merge(merges, new):
            return                      # Tidak = tidak ada yang disimpan
        self._commit(lambda: speakers.save_speakers(self.sidecar_path, new),
                     t("dlg.saved"))

    def _confirm_merge(self, merges, new) -> bool:
        lines = [t("dlg.merge_line", others=", ".join(group[:-1]), last=group[-1],
                   name=speakers.display_name(group[0], new))
                 for group in merges]
        # Default "Tidak": Enter tanpa berpikir tak boleh menggabung.
        return messagebox.askyesno(
            t("dlg.merge_title"), t("dlg.merge_body", lines="\n".join(lines)),
            default=messagebox.NO, parent=self.win)

    def on_split(self, group):
        old = self.data["speakers"]
        new = speakers.split_group(old, group)
        # Nama pulihan bisa bertabrakan dengan orang lain -> tetap minta izin.
        merges = speakers.new_merges(old, new)
        if merges and not self._confirm_merge(merges, new):
            return
        self._commit(lambda: speakers.save_speakers(self.sidecar_path, new),
                     t("dlg.split_done"), keep_unsaved=True)

    def on_undo(self):
        self._commit(lambda: speakers.undo_last_save(self.sidecar_path),
                     t("dlg.undone"), keep_unsaved=True)

    def _commit(self, write, message, keep_unsaved=False):
        try:
            if not self._safe_to_overwrite():
                return
            before = self.data["speakers"]
            unsaved = {
                label: var.get() for label, var in self.name_vars.items()
                if var.get() != (before[label].get("name") or "")
            } if keep_unsaved else {}
            self.data = write()
        except (OSError, ValueError, KeyError) as e:
            messagebox.showerror(t("dlg.save_failed_title"),
                                 t("dlg.save_failed", error=e), parent=self.win)
            return
        # Isian yang labelnya ikut diubah aksi ini tidak dipertahankan.
        unsaved = {k: v for k, v in unsaved.items()
                   if self.data["speakers"][k].get("name") == before[k].get("name")}
        self._fill_cards(keep_typed=unsaved)
        self.status.config(text=message)
        if self.on_saved:
            self.on_saved()

    def _safe_to_overwrite(self) -> bool:
        current = speakers.load_sidecar(self.sidecar_path)
        if current.get("created_at") != self.data.get("created_at"):
            messagebox.showwarning(t("dlg.replaced_title"), t("dlg.replaced"),
                                   parent=self.win)
            return False
        if speakers.txt_matches_sidecar(self.sidecar_path):
            return True
        return messagebox.askyesno(t("dlg.overwrite_title"), t("dlg.overwrite"),
                                   icon="warning", default="no", parent=self.win)

    # --- Putar sampel ---------------------------------------------------------
    def play(self, sample):
        self.stop_audio()
        # Satu file per potongan, jadi klik ulang tak perlu memotong lagi.
        clip = self._clip_dir / f"{int(sample.start * 1000)}.wav"
        try:
            if not clip.exists():
                audio.cut_clip_16k_mono(str(self.audio_path), sample.start,
                                        sample.end, str(clip))
            winsound.PlaySound(str(clip), winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception as e:       # ffmpeg / perangkat audio: laporkan, jangan mati
            messagebox.showerror(t("dlg.play_failed_title"), str(e), parent=self.win)

    def stop_audio(self):
        try:
            winsound.PlaySound(None, 0)
        except RuntimeError:
            pass

    # --- Tutup ---------------------------------------------------------------
    def is_open(self) -> bool:
        return not self._closed

    def focus(self):
        self.win.deiconify()
        self.win.lift()
        self.win.focus_force()

    def close(self):
        if not self._closed:
            self.win.destroy()          # -> _on_destroy membereskan sisanya

    def _on_destroy(self, event):
        if event.widget is not self.win or self._closed:
            return
        self._closed = True
        self.stop_audio()
        shutil.rmtree(self._clip_dir, ignore_errors=True)
