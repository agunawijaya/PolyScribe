# Kontrak Format Output PolyScribe — v1

Status: **disetujui PM/Architect 2026-11-30; revisi 2026-12-01** (hasil review
Programmer desktop D1: celah akhir baris, warna, undo Pisahkan, layout .md, bahasa). Berlaku untuk desktop
(`agunawijaya/PolyScribe`) DAN mobile (`agunawijaya/PolyScribe-Mobile`).
Salinan identik ada di kedua repo, di `docs/OUTPUT_FORMAT.md`. Mengubah file ini
di satu repo tanpa repo lain = drift. Perubahan butuh keputusan user, lalu kedua
salinan diperbarui bersama dan nomor versi naik.

Ada tiga artefak per rekaman:

| Artefak | Peran | Ditulis ulang? |
|---|---|---|
| `<nama>.polyscribe.json` | **Sumber kebenaran.** Hasil mentah + nama pembicara | Hanya bagian `speakers` |
| `<nama>.txt` | Transkrip polos, format sejak v1 desktop | Ya, dirender ulang dari sidecar |
| `<nama>.md` | Transkrip ber-highlight warna per pembicara | Ya, dirender ulang dari sidecar |

Prinsipnya: **teks hasil ASR & label mentah diarization tidak pernah diubah**
setelah run selesai. Rename dan gabung pembicara hanya mengubah *pemetaan nama*.
Karena itu **semua rename dan gabung bisa di-undo kapan saja**.

---

## 1. Sidecar `<nama>.polyscribe.json`

Encoding UTF-8 (tanpa BOM). Contoh:

```json
{
  "format_version": 1,
  "audio_file": "Rapat-Direksi-2026-11-30.m4a",
  "created_at": "2026-11-30T14:05:11+04:00",
  "duration_s": 3735.4,
  "language": "auto",
  "asr_backend": "whispercpp-vulkan",
  "diarizer": "pyannote",
  "cancelled": false,
  "speakers": {
    "SPEAKER_00": { "name": "Budi" },
    "SPEAKER_01": { "name": null },
    "SPEAKER_02": { "name": "Budi" }
  },
  "entries": [
    { "type": "line", "start": 5.2,  "end": 11.8, "speaker": "SPEAKER_00", "text": "Selamat pagi semua." },
    { "type": "note", "text": "[00:47:37] === PERINGATAN: ..." },
    { "type": "line", "start": 12.0, "end": 15.1, "speaker": "SPEAKER_01", "text": "إن شاء الله" }
  ]
}
```

Aturan:
- `entries` disimpan **berurutan persis seperti urutan tulis di .txt**, termasuk
  baris `note` (penanda PERINGATAN loop, TANPA TEKS, dll). Isinya tidak pernah
  diubah setelah run selesai.
- `speaker` di `entries` selalu **label mentah** (`SPEAKER_00`, ...,
  `SPEAKER_??`). Tidak pernah diganti nama.
- `speakers.<label>.name`: `null` = belum diberi nama (dilewati).
- `speakers.<label>.name_before_merge` (opsional): nama label ini (boleh `null`)
  **tepat sebelum** ia masuk ke sebuah grup gabung. Diisi saat user
  mengonfirmasi gabung, untuk setiap anggota grup yang baru bergabung; dihapus
  saat Pisahkan. Dipakai Pisahkan untuk memulihkan kondisi pra-gabung secara
  persis.
- Run yang dihentikan (Stop) tetap menulis sidecar dengan `"cancelled": true`.
- Opsional: `"turns": [{"start": 5.0, "end": 11.9, "speaker": "SPEAKER_00"}, ...]`
  = turn diarization mentah (sesudah cleanup). Dipakai untuk memilih sampel yang
  tidak tumpang tindih. Bila tidak ada, pemilihan sampel memakai `entries` saja.
- Field tambahan boleh ditambah tanpa menaikkan versi asalkan pembaca lama
  mengabaikannya. Menghapus/mengubah arti field = naikkan `format_version`.

### Nama tampilan
```
nama_tampilan(label) = speakers[label].name  jika tidak null/kosong
                     = label                  jika null (mis. "SPEAKER_01")
```
Validasi nama saat disimpan: di-trim; panjang 1–40 karakter; **tidak boleh
mengandung `:` atau baris baru** (merusak format .txt). Nama kosong = `null`.

### Gabung (merge) pembicara
Dua label atau lebih yang **nama tampilannya sama** (dibandingkan setelah trim,
tidak peka huruf besar/kecil) = **satu orang**. Tidak ada field "merged_into";
gabung murni akibat nama yang sama.

- Gabung **tidak mengubah `entries`**. Baris berurutan milik orang yang sama
  TIDAK dilebur di .txt (tetap satu baris per entry). Renderer .md boleh
  mengelompokkannya secara visual (lihat §3).
- **Pisahkan** = setiap anggota grup kembali ke `name_before_merge`-nya. Hasilnya
  identik dengan kondisi sebelum gabung, kapan pun Pisahkan dilakukan, selama
  nama anggota tidak diubah sesudah gabung. Kalau nama grup diubah sesudah
  gabung, Pisahkan tetap memulihkan nama pra-gabung (nama baru grup hilang).
- **Urungkan** (satu tingkat) = kembali ke pemetaan sebelum simpan terakhir.
- Undo selalu mungkin tanpa memproses ulang audio, karena `entries` tidak pernah
  berubah.
- UI **wajib** menampilkan peringatan sebelum gabung terjadi (teks di
  `PRODUCT_SPEC` §Rename), dan menyebut bahwa gabung bisa dibatalkan.

---

## 2. `.txt` (tidak berubah dari desktop v1)

```
[hh:mm:ss] <nama_tampilan>:‎ teks
```
- `‎` = LRM (U+200E) tepat setelah titik dua, seperti `formatting.py` desktop.
- Baris `note` ditulis verbatim di posisinya.
- Encoding **UTF-8 dengan BOM** (utf-8-sig), akhir baris **CRLF**, di kedua
  platform (perilaku desktop sejak v1), supaya golden file desktop vs mobile bisa
  dibandingkan byte-per-byte.
- Sebelum diberi nama apa pun, .txt hasil render ulang dari sidecar harus
  **byte-identik** dengan .txt hasil run aslinya. (Ini tes regresi wajib.)

---

## 3. `.md` (baru)

Markdown tidak punya warna teks standar. `<span style="color:…">` dihapus oleh
GitHub dan banyak viewer, jadi **tidak dipakai**. Warna dibawa oleh **emoji
lingkaran berwarna** + nama tebal, yang tampil di semua viewer (GitHub, Obsidian,
Notion, WhatsApp preview, Gmail).

Palet: `🔵 🟢 🟠 🟣 🔴 🟡 🟤 ⚫` (indeks 0–7).
**Warna = nomor label mentah**: `SPEAKER_03` → indeks 3, `SPEAKER_09` → indeks 1
(mod 8), `SPEAKER_??` → ⚫. Orang hasil gabung memakai warna label terkecilnya.
Dengan aturan ini gabung/pisah tidak pernah mengubah warna orang lain. Aplikasi (UI) memakai warna yang sama dengan
emoji ini supaya kartu pembicara, transkrip, dan file .md konsisten.

Struktur:

```markdown
# Rapat-Direksi-2026-11-30

**Tanggal:** 2026-11-30 · **Durasi:** 01:02:15 · **Pembicara:** 3

| | Pembicara | Durasi bicara |
|---|---|---|
| 🔵 | **Budi** | 22 mnt (35%) |
| 🟢 | **SPEAKER_01** | 18 mnt (29%) |
| 🟠 | **Aisyah** | 9 mnt (14%) |

---

🔵 **Budi** · `00:00:05`

Selamat pagi semua. Kita mulai dari agenda pertama.

🟢 **SPEAKER_01** · `00:00:12`

إن شاء الله

> ⚠️ [00:47:37] === PERINGATAN: ...
```

Aturan:
- Entry `line` berurutan milik **orang yang sama** dikelompokkan di bawah satu
  header (`emoji **nama** · `hh:mm:ss``), timestamp = entry pertama kelompok.
  **Satu baris kosong** antara header dan teks, dan antara setiap entry — setiap
  entry jadi paragraf sendiri (CommonMark menggabung baris tanpa baris kosong).
- Entry `note` ditulis sebagai blockquote `> ⚠️ …` dan memutus kelompok.
- Teks Arab diletakkan di barisnya sendiri (tidak satu baris dengan header),
  supaya bidi viewer tidak membalik urutan header.
- Encoding UTF-8 **tanpa** BOM, akhir baris **LF**.
- Tabel pembicara diurutkan menurut durasi bicara terbesar (sama dengan urutan
  kartu di dialog Kenali Pembicara).
- Durasi bicara: ≥ 60 dtk → menit dibulatkan ke terdekat (`22 mnt`); < 60 dtk →
  `45 dtk`. Persen dibulatkan ke bilangan bulat.
- "Jumlah giliran" (di UI) = jumlah entry `line` milik orang itu.
- Teks transkrip di-escape bila baris diawali sintaks markdown blok:
  - `#`, `-`, `*`, `+`, `>`, `|` → `\` di depan karakter itu (`\- butir`);
  - angka diikuti `.` atau `)` **lalu spasi atau akhir baris** → `\` di depan
    tanda bacanya, bukan di depan angka (`1\. satu`, `12\) dua`). `3.5 juta`
    tidak disentuh.
  Teks lain tidak diubah. (CommonMark hanya meng-escape tanda baca; `\` di depan
  angka akan tampil apa adanya — temuan D1b.)
- **Bahasa label** (`Tanggal/Date`, `Durasi/Duration`, `Pembicara/Speakers`,
  `Durasi bicara/Speaking time`, `mnt/min`, `dtk/sec`) mengikuti bahasa UI saat
  file ditulis (ID atau EN). Teks transkrip & baris `note` tidak diterjemahkan.
- Durasi bicara = jumlah `end - start` entry milik orang itu; persen terhadap
  total durasi bicara semua orang (bukan durasi rekaman).

---

## 3a. File terjemahan (mobile, D18)
`<nama>.<kode bahasa>.txt` / `.md` (mis. `rapat.id.txt`) memakai format §2/§3
persis, dengan teks per entry diganti terjemahannya; timestamp, nama, dan baris
`note` tidak berubah. Sidecar tidak menyimpan terjemahan.

## 4. Golden files
Set kecil pasangan (audio, sidecar, .txt, .md) dari desktop menjadi acuan uji
untuk mobile. Audio tidak di-commit (privasi); lokasinya dicatat di
`prompts/results/` masing-masing repo. Wajib termasuk satu rekaman berisi Arab.
