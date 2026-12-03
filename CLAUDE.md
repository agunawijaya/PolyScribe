# CLAUDE.md — PolyScribe

Panduan untuk setiap Claude Code (Programmer / Tester) yang bekerja di proyek ini.
Baca ini dulu sebelum menyentuh kode.

## Apa ini
Aplikasi desktop Windows 11 untuk transkripsi + diarization audio rapat, offline.
Bahasa audio: Inggris / Arab / Indonesia, boleh campur di tengah satu rekaman.
Output: satu file .txt (timestamp + label pembicara + teks) di sebelah file audio.

## RUANG LINGKUP v1 (dibekukan — baca ini sebelum mengambil kerja)
v1 = dipakai SENDIRI oleh user di laptop AMD ini. BUKAN untuk distribusi.
DIKERJAKAN: core CLI (selesai), kualitas diarization, GUI + progress hidup (M2).
DITUNDA — jangan dikerjakan: packaging .exe/PyInstaller & build profile (M3),
manifest model / ketahanan link mati / provisioning manual, profil & probe laptop
NVIDIA. Jalan dari venv saja sudah cukup untuk v1.

## Batasan keras (jangan dilanggar)
- **Offline = DEFAULT, cloud = opt-in.** Jalur default (yang dipakai kalau user
  tak menyentuh apa pun) HARUS jalan tanpa internet, tanpa akun, tanpa token —
  model yang dibundel wajib bisa transkripsi + diarization sendirian. Cloud STT
  boleh ditawarkan sebagai backend ASR opsional (per-run pilihan user di GUI/CLI)
  demi kualitas tertinggi; ini keputusan user 2026-09-21, membuka batasan lama
  "offline penuh". Aturan yang MASIH berlaku:
    - Cloud tak boleh jadi default. Pengaturan pertama kali = offline.
    - API key masuk lewat GUI (tab "Backend & API Keys") dan disimpan di Windows
      Credential Manager via library `keyring` — TIDAK di plaintext, TIDAK di
      config.json, TIDAK di variabel lingkungan yang di-commit. Field UI
      write-once: setelah simpan, key tak pernah ditampilkan lagi (mask ●●●●
      + tombol Ganti/Hapus).
    - Provider yang tak menghasilkan speaker labels (mis. Google Web Speech) TETAP
      dapat diarization dari pyannote/sherpa lokal — cloud hanya menggantikan
      lapisan ASR. Ini kekuatan arsitektur `AsrBackend`/`Diarizer` yang pluggable.
    - Warning inline di UI saat memilih provider yang tak lengkap kapabilitasnya
      (mis. Google Web Speech: "tak ada timestamp, akan diperkirakan linear").
    - Diarization TIDAK boleh cloud — audio rapat rapat cukup sensitif jadi
      minimal separuh pipeline tetap lokal.
- Target hardware = TIGA KELAS mesin. Aplikasi WAJIB **jalan** di ketiganya:
  (1) NVIDIA (CUDA) — **acuan kualitas**, mesin terkuat user;
  (2) AMD Ryzen AI 7 350 — iGPU Radeon 860M (Vulkan) / CPU. Tidak ada CUDA;
  (3) Laptop biasa CPU-only.
  **Kualitas, kecepatan, dan TUMPUKAN backend BOLEH berbeda antar kelas** — user
  secara eksplisit mengizinkannya demi hasil terbaik per mesin (2026-08-11).
  Artinya: tumpukan CUDA-only (mis. WhisperX, NeMo/Sortformer) SAH dipakai di
  profil NVIDIA. Yang tetap wajib: profil lain tetap jalan, tak ada hard-code
  vendor, pemilihan lewat DETEKSI RUNTIME + build profile.

  KOREKSI SEJARAH — jangan hidupkan lagi batasan lama. Sampai 2026-08-11 dokumen
  ini menulis "Target hardware ADA DUA ... WAJIB jalan lewat SATU kode sumber".
  Itu bukan kata user: jejaknya di `prompts\02_pm_to_architect_revision.md` §2,
  di mana agen ber-peran PM MENAFSIRKAN maksud user ("«Fork» yang user maksud
  diwujudkan di level BUILD, bukan source") lalu menuliskannya sebagai requirement.
  Tafsiran itu menyebar ke ARCHITECTURE.md & PRODUCT_SPEC.md, naik pangkat jadi
  "batasan keras", dan membuat agen berikutnya membuang opsi CUDA-only tanpa pernah
  menanyakannya. Tiga dokumen yang saling konsisten BUKAN verifikasi — itu satu
  klaim yang disalin tiga kali. Telusuri batasan ke sumbernya sebelum mematuhinya.

  Catatan teknis: kualitas terbaik per mesin TIDAK menuntut fork kode sumber —
  `AsrBackend`/`Diarizer` yang pluggable memang untuk itu. Satu basis kode tetap
  praktik yang baik; yang dicabut adalah keharusan KUALITAS/BACKEND yang seragam.
- Diarization plan A = sherpa-onnx. Modulnya HARUS tetap bisa ditukar (pluggable)
  supaya plan B (pyannote) bisa dipasang tanpa membongkar aplikasi.
- Jumlah pembicara selalu auto-detect. Tidak ada input jumlah pembicara manual.

## Alur kerja antar-agen (WAJIB)
- Tugas / prompt dibaca dari:  prompts\
- Tulis hasil / jawaban ke:    prompts\results\
- Taruh script ke:             prompts\scripts\
Jangan menjawab hanya di chat — selalu tuliskan output ke results\ agar pemberi
tugas bisa membacanya kembali.
Laporan naik satu tingkat: Programmer/Tester -> Architect (yang memutuskan
teknis) -> PM. PM tidak membaca laporan engineer langsung; PM bertanya lewat
Architect.

## Gaya kode
"Humanize the code": komentar natural dan seperlunya, nama variabel jelas, mudah
dibaca manusia, tidak over-engineer.

## Arsitektur, struktur folder, dependency

**Arsitektur singkat.** Pipeline: audio -> decode 16k mono -> (transkripsi ||
diarization) -> merge by overlap waktu -> tulis .txt di sebelah audio. Dua titik
dibuat pluggable lewat interface: ASR (AsrBackend) dan diarization (Diarizer).
Ganti backend = ganti satu kelas; pipeline tidak berubah.

**Runtime & multi-hardware.** Satu kode sumber jalan di tiga kelas mesin (NVIDIA
/ AMD-Vulkan / CPU-only); yang beda: binary & dependency yang dibundel per build
profile, DAN — sejak 2026-08-11 — boleh juga tumpukan backend-nya (lihat Batasan).
- ASR backend A = faster-whisper large-v3. Dengan device='auto' dia otomatis
  pakai CUDA di laptop NVIDIA (cepat) dan CPU int8 di laptop AMD (baseline yang
  selalu jalan). Satu backend menutup dua mesin.
- ASR backend B = whisper.cpp large-v3 via Vulkan (subprocess ke
  vendor/whisper-cli/whisper-cli.exe) = jalur cepat untuk iGPU Radeon 860M di
  laptop AMD. Otomatis fallback ke CPU bila Vulkan tak ada.
- ASR backend C = **cloud** (opt-in, 2026-09-21). Enam provider terpasang di
  `polyscribe/asr/cloud/`: Google Web Speech (gratis, endpoint demo tak resmi
  — sama dgn markitdown), Groq Whisper large-v3 (termurah + tercepat),
  OpenAI Whisper, Deepgram Nova-3 (kualitas tertinggi + diarization native),
  AssemblyAI, Azure Speech, Google Cloud Speech. Semua mengikuti kontrak
  `AsrBackend` sama — pipeline tak sadar apakah backend cloud atau lokal.
  Untuk provider tanpa timestamp, adapter membangkitkan pseudo-timestamp linear;
  untuk yang tanpa diarization, tetap pakai pyannote/sherpa lokal. API key
  dibaca dari `polyscribe/keystore.py` (Windows Credential Manager). Dipilih
  lewat GUI tab baru atau `--asr cloud:<provider>` di CLI.
- Diarization = dua backend pluggable lewat kontrak `Diarizer`.
  **`pyannote` (Akurat) = DEFAULT** — overlap-aware, memisahkan pertukaran cepat;
  ~2,5× lebih lambat (embedding di CPU; auto CUDA di laptop NVIDIA). **`sherpa`
  (Cepat)** = cadangan cepat (CPU); **fallback otomatis** bila PyTorch/model pyannote
  tak ada — tak pernah crash. Dipilih lewat `config.diarizer_choice`, dropdown GUI,
  atau `--diarizer`. Speaker count SELALU auto. Model pyannote diunduh **sekali saat
  build** (token HF); **runtime tetap offline, tanpa akun** (`HF_HUB_OFFLINE`).
  Knob cleanup/merge (`diar_min_turn`, `diar_min_speaker_frac`, `merge_island_max_s`)
  adalah **tuning sherpa** dan punya PRESET SENDIRI untuk pyannote (semua 0, brief 50)
  lewat `Config.tuning_for_diarizer()` — dipilih dari diarizer yang benar-benar
  dipakai (sesudah fallback), bukan yang diminta.
  Knob khusus sherpa (lebur-centroid, ITD-split, spatial) **tidak dipakai pyannote** —
  terbukti lewat `.txt` byte-identik ON vs OFF (brief 37).
- Pemilihan backend/device lewat DETEKSI RUNTIME, bukan hard-code vendor.
- Prioritas backend ASR: CUDA (NVIDIA) -> Vulkan (iGPU AMD) -> CPU int8 (universal).
  PENTING: faster-whisper device='auto' hanya memilih cuda-atau-cpu, TAK pernah
  Vulkan. Pemilihan Vulkan lewat polyscribe/hardware.py + selector di
  asr/__init__.py — jangan menyerahkannya ke device='auto'.
- Build: dua profil (build/profile_amd.spec, profile_nvidia.spec) -> dua installer.
  Paket pip IDENTIK di kedua profil; yang beda hanya native lib/model yang
  dibundel (Vulkan whisper-cli untuk AMD; cuBLAS+cuDNN untuk NVIDIA).

**Lingkungan.** Python 3.11 (venv terpisah), bukan Python 3.13 Store yang
terpasang (Store bermasalah untuk native lib & PyInstaller).

**Struktur folder (ringkas).**
    polyscribe\  audio.py, pipeline.py, merge.py, formatting.py, progress.py,
                 loopguard.py, spatial.py, hardware.py, cli.py, gui.py,
                 speakers.py + speaker_dialog.py (Kenali Pembicara; tiap run juga
                       menulis <nama>.polyscribe.json = sumber kebenaran + <nama>.md,
                       kontrak docs\OUTPUT_FORMAT.md),
                 keystore.py (2026-09-21, credential vault untuk API cloud),
                 i18n.py (teks GUI ID/EN: tiap teks layar baru WAJIB lewat t() & ada
                       di kedua bahasa; pesan CLI, baris note, log tetap Indonesia),
                 asr\ (base, faster_whisper_backend, whispercpp_backend,
                       cloud\ = base, registry, google_web, groq, openai,
                              deepgram, assemblyai, azure, google_cloud),
                 diarization\ (base, sherpa_onnx_backend, pyannote_backend, cleanup)
    models\      whisper\, faster-whisper-large-v3\, diarization\ (sherpa +
                 pyannote\ community-1)  (offline, no-commit)
    vendor\      whisper-cli\ (binary Vulkan + dll)
    scripts\     download_models.py, benchmark_backends.py, tester_diar_count.py
    prompts\scripts\  make_fixtures.py + skrip diagnostik/uji per-brief
    tests\       test_*.py (16 file, 163 tes), fixtures\ (klip uji incl. Arab;
                 di-.gitignore — TAK ikut clone, buat ulang per mesin)

**Dependency inti.** faster-whisper, sherpa-onnx, onnxruntime, soundfile, numpy,
imageio-ffmpeg (runtime); pyinstaller (build); tkinter (GUI, bawaan). **Mode Akurat
(pyannote)** menambah pyannote.audio + PyTorch (CPU ~494 MB) — DIPISAH di
`requirements-pyannote.txt` supaya jalur inti (plan A) tak terseret PyTorch.
**Mode cloud** (opsional, 2026-09-21) menambah `keyring` + `requests` + `pydub`
(chunker) + `SpeechRecognition` (untuk Google Web Speech) — DIPISAH di
`requirements-cloud.txt`. Provider SDK sengaja TAK dipakai; semua adapter panggil
HTTP endpoint langsung agar install ringan & tak terikat versi SDK vendor. Versi
dikunci lewat pip freeze setelah instalasi pertama yang berhasil. whisper-cli
Vulkan bukan paket pip — disiapkan manual di vendor/. Build profile per-hardware
(CUDA vs AMD/Vulkan) membundel binary berbeda; detail di design revision.

**Catatan realitas versi (mesin ini):** torch 2.13.0+cpu memaksa pyannote.audio 4.x
(3.x tak ter-import). Model pyannote 4.x = `speaker-diarization-community-1`
(self-contained seg+emb+PLDA). torchcodec gagal load DLL di Windows -> backend
menyuapkan audio in-memory (`{"waveform","sample_rate"}`), bukan path.

## Perintah build / run / test
Semua perintah di bawah SUDAH dijalankan sendiri (kebijakan: hanya perintah terbukti
yang masuk sini). Semua pakai Python 3.11 di .venv. Jalankan dari root repo:

    cd <path\ke\PolyScribe>          # apa pun path yang kamu clone
    $py = ".\.venv\Scripts\python.exe"

Unduh model (faster-whisper + diarization sherpa + GGML untuk Vulkan):
    & $py scripts\download_models.py
    & $py scripts\download_models.py --only whisper-ggml

Mode Akurat / pyannote (OPSIONAL — sekali saat build; runtime tetap offline):
    & $py -m pip install -r requirements-pyannote.txt       # PyTorch CPU ~494 MB
    & $py scripts\download_models.py --only pyannote --hf-token <TOKEN_HF>
    # terima lisensi pyannote/speaker-diarization-community-1 di HF dulu.
    # Kalau langkah ini dilewati, app tetap jalan: otomatis jatuh ke mode Cepat.

Transkripsi (1 audio -> 1 .txt di sebelah audio; auto Vulkan di AMD):
    & $py -m polyscribe.cli "rekaman.mp3"                    # default = Akurat (pyannote)
    & $py -m polyscribe.cli "rekaman.mp3" --diarizer sherpa   # Cepat (lebih cepat)
    & $py -m polyscribe.cli "rekaman.mp3" --diarizer pyannote # eksplisit Akurat
    & $py -m polyscribe.cli "rekaman.mp3" --no-vulkan        # paksa CPU
    & $py -m polyscribe.cli "rekaman.mp3" --language auto     # file multibahasa

GUI (jendela untuk user non-teknis; toggle mode + Stop + progress hidup):
    & $py -m polyscribe.gui

Gerbang bukti Vulkan (binary hidup + benar-benar GPU):
    & vendor\whisper-cli\whisper-cli.exe --help

Benchmark CPU vs Vulkan di klip sama:
    & $py scripts\benchmark_backends.py "rekaman.mp3" --seconds 300 --compare

Hitung cepat jumlah speaker file penuh (diarization-saja, tahan interupsi):
    & $py scripts\tester_diar_count.py "rekaman.mp3"

Buat klip uji (sekali; TERMASUK klip Arab — uji rutin dilarang hanya-Inggris):
    & $py prompts\scripts\make_fixtures.py

Setup awal (sekali, dari nol) — Python 3.11, BUKAN 3.13 Store. Jalankan dari root repo:
    winget install --id Python.Python.3.11 --source winget --silent
    & "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
    & $py -m pip install --upgrade pip
    & $py -m pip install -r requirements.txt
    & $py -m pip freeze > requirements.lock.txt          # kunci versi

Setup tambahan untuk mesin ber-GPU NVIDIA (brief NVIDIA_00/01/02):
    & $py -m pip install -r requirements-cuda.txt        # SEBELUM pyannote — lihat header file itu

Reproduksi di mesin lain (pakai versi terkunci):
    & $py -m pip install -r requirements.lock.txt

Unit test (jalankan semua 16 file di tests\; 4 tes butuh tests\fixtures\ — Std-11 &
klip Arab — dan GAGAL di mesin yang belum punya fixture, mis. laptop NVIDIA 2026-11-12):
    & Get-ChildItem tests\test_*.py | ForEach-Object { & $py $_.FullName }
    # atau per file, mis.:  & $py tests\test_merge.py ; & $py tests\test_diarizer_toggle.py

## Config default v1 (verbatim — nilai efektif di config.py)

    diarizer_choice        = "pyannote"   # Akurat (default) | "sherpa" = Cepat
    whispercpp_max_context_by_language = {"en": 24}   # D2b 2026-12-02: PER BAHASA;
                                          # selain "en" (ar, id, auto, ...) = 0.
                                          # Riwayat: 8 (brief 23) -> 24 (brief 51) ->
                                          # 0 semua bahasa (D2) -> per bahasa (D2b).
    asr_condition_on_previous_text = True # faster-whisper; knob baru D2, default sesuai
                                          # keputusan di FEAT_2026-12-02_D2_result.md
    primary_language       = "en"         # "auto" untuk file multibahasa
    asr_initial_prompt     = ""           # kosong = pakai contoh tanda baca per bahasa
    asr_carry_initial_prompt = True       # ulangi contoh itu di SETIAP jendela
    # Contoh tanda baca default HANYA untuk "en" (ASR_PUNCTUATION_PROMPTS). Brief 51:
    # prompt Inggris pada audio Arab bikin whisper MENERJEMAHKAN; prompt Arab bikin
    # output runtuh. Jangan menambah bahasa tanpa mengukur di fixture bahasa itu.
    allow_vulkan           = True
    asr_stuck_restart      = True         # faster-whisper: decode ulang ber-konteks
                                          # segar saat macet (bug 2026-11-12)
    use_word_refine        = True
    use_speaker_merge      = True         # hanya berlaku untuk sherpa
    use_itd_split          = True         # hanya berlaku untuk sherpa
    use_spatial_cues       = False        # terbukti tak bermanfaat
    merge_block_max_words  = 120          # batas KETERBACAAN: giliran panjang dipecah
                                          # di batas kalimat, speaker SAMA (0 = mati)

    # knob cleanup/merge: dipilih per-diarizer (Config.tuning_for_diarizer)
    diar_min_turn          = 0.5   / pyannote: 0.0    # preset Akurat = tanpa perataan
    diar_min_speaker_frac  = 0.010 / pyannote: 0.0
    merge_island_max_s     = 4.0   / pyannote: 0.0

## Isu terbuka (jujur) — diperbarui 2026-08-11

**Risiko yang BELUM terukur (paling penting — jangan diklaim aman):**
1. **`-mc` whisper.cpp sekarang PER BAHASA (D2b, 2026-12-02): `en` = 24, lainnya = 0.**
   Sapuan M1-D repo mobile menemukan `-mc 24` loop berat pada audio Arab UC1 — di HP
   dan PC; `-mc 0`: 3,3 -> 39,9 kata/mnt, kata unik 2% -> 42%. `en` tetap 24 karena
   `-mc 0` pernah meruntuhkan tanda baca & merge Inggris (brief 23/51). Angka ukur di
   mesin ini: `prompts\results\FEAT_2026-12-02_D2_result.md`. Indonesia ikut 0 tanpa
   pernah diukur. Risiko lama di bawah berlaku untuk `en` (-mc 24).
   Teks lama: **`-mc 24` belum diuji di rekaman >45 menit.** Nilai lama (8) dipilih dari sweep
   di Std-12 PENUH (102 mnt) yang loop-nya di 47:37 & 1:12:21. Bukti terpanjang yang
   ada sekarang cuma 43 menit; file Std-12 sudah tak ada di mesin ini. Kalau muncul
   rekaman panjang: jalankan `prompts\scripts\tester51_mc_loopgate.py` (ganti FIXTURE)
   SEBELUM percaya. Gejala pertama kalau salah: banyak penanda PERINGATAN loop.
2. **Arab: batas giliran sudah BENAR, cakupan ASR-nya yang lemah** (brief 53).
   Diperbaiki: `_SENT_END` dulu hanya `[.!?]` Latin sehingga teks Arab (yang memakai
   `؟` & `،`) tak punya batas kalimat sama sekali → 120 dtk jadi 3 baris. Kini
   `[.!?؟۔]`. TAPI sisa kelemahannya di ASR & tak bisa ditambal dari merge: whisper
   cuma menghasilkan ~35 kata/menit di audio Arab dan jarang memberi akhir kalimat.
   Contoh tanda baca untuk Arab TIDAK dipakai — 5 varian × 2 fixture, tak ada yang
   menang di keduanya (ar-pendek: 18,7 di fixture A tapi 6,7 di B). Jangan
   menambahkannya tanpa fixture Arab ketiga yang bersih. BELUM diuji di rekaman Arab
   panjang (tak ada asetnya). Klaim yang sah: "Arab jalan & tak salah struktur",
   BUKAN "setara Inggris".
3. **Indonesia: pipa-nya teruji, KUALITASNYA belum pernah diukur** — tak ada audio
   Indonesia di repo. Yang sudah dijamin tes: pemetaan bahasa GUI/CLI → `-l id`, dan
   `_SENT_END` memang mencakup tanda baca Latin yang dipakai bahasa Indonesia. Yang
   TIDAK diketahui: cakupan kata & kepadatan tanda baca ASR-nya. Butuh satu rekaman
   Indonesia (10 menit cukup) untuk menutupnya — sampai itu ada, jangan mengklaim
   kualitas Indonesia.

**Diketahui & diterima:**
4. **pyannote ~5 speaker di file panjang** — koheren sejauh diuji, BELUM diuji pada
   rapat berpeserta banyak (8+). Kalau muncul rapat besar, verifikasi jumlahnya.
5. **Mode Akurat ~2,3× lebih lambat** (diukur: diar pyannote 1495 dtk vs sherpa 646
   dtk di rekaman 43 mnt).
6. **Blok panjang yang tersisa = monolog ASLI**, bukan cacat merge — diverifikasi
   terhadap output diarization (dominan 91-100%). Jangan "memperbaikinya" dengan
   memecah per-speaker; yang dipakai sekarang hanya pemecahan KETERBACAAN.
7. **Micro-triple 25:28-25:30** (Std-11) belum diukur ulang sesudah `-mc 24` + prompt;
   status lama "seri dengan OPPO" berasal dari ASR lama.

**whisper.cpp `-mc` vs initial prompt (Tester D2b, 2026-12-03) — diketahui:**
- `-mc 24` (en) praktis hanya memuat ekor prompt tanda baca (23 token); konteks
  transkrip bergulir = 0. `-mc 0` (bahasa lain & auto) membuat `asr_initial_prompt`
  dari user DIABAIKAN diam-diam walau `--prompt` tetap dikirim. Nilai >= 41 (prompt
  utuh) belum diukur.

**whisper.cpp `auto` pada audio Arab (D2, 2026-12-02) — BELUM diperbaiki:**
- Jalur AMD: `-l auto` mengeluarkan teks ~100% aksara LATIN untuk audio Arab (dua
  klip 10 mnt, `-mc 24` maupun 0), kata unik cuma 13-30%. Jangan pakai `auto` di
  jalur ini untuk audio Arab; kunci bahasanya (`--language ar`). Perbaikan (deteksi
  bahasa per chunk, seperti mobile D21) = brief terpisah.

**Cloud backends (opsional, ditambahkan 2026-09-21):**
8. **Google Web Speech = endpoint tak resmi.** `speech_recognition.recognize_google()`
   memakai demo API key hard-coded Google (Chrome Speech). Rate limit ~50 req/hari
   dibagi ke semua user library `speech_recognition` di dunia; bisa dimatikan
   Google kapan saja. Tak ada SLA. Backend ini disediakan sebagai "pembanding
   markitdown"; **jangan menjadikannya default**. Kualitasnya rendah untuk audio
   non-Inggris & non-studio.
9. **Backend cloud belum diuji end-to-end** dgn API key sungguhan di mesin ini —
   kode adapter ditulis dari spesifikasi HTTP resmi vendor; error handling
   (rate limit 429, auth 401, quota 402) baru di-mock, belum divalidasi hidup.
   Sebelum merekomendasi ke user, uji manual satu klip 5 mnt per provider.
10. **Diarization tetap lokal untuk semua jalur cloud.** Cloud provider yg
    menawarkan speaker labels (Deepgram/AssemblyAI/Azure/Google Cloud) HASIL
    diarization-nya diabaikan; pipeline tetap menjalankan pyannote/sherpa lokal.
    Alasan: (a) konsistensi output antar-provider, (b) merge.py hanya paham satu
    sumber label. Kalau nanti mau memakai diarization cloud, itu proyek terpisah
    (butuh format normalisasi turn per-provider).
11. **Batas ukuran/durasi per provider (2026-09-21).** Divalidasi di
    `polyscribe/asr/cloud/validation.py` SEBELUM pipeline mulai. GUI/CLI menolak
    file yg melewati batas dgn pesan yg menyebut solusi. Nilai referensi:
      - google_web: chunk 30 dtk otomatis; rate limit ~50 req/hari SHARE dgn
        semua user library speech_recognition -> warning kalau file >15 mnt.
      - groq: 25 MB/request, auto-chunk 5 mnt.
      - deepgram: 2 GB / 10 jam, upload utuh.
      - openai_whisper: 25 MB/request, auto-chunk 5 mnt.
      - assemblyai: 5 GB / 10 jam, upload utuh.
      - azure_speech: 200 MB / 2 jam (Fast Transcription API sync). Batch
        Transcription (butuh Blob Storage) BELUM didukung.
      - google_cloud: 10 MB / **60 detik** (v2 recognize inline). File lebih
        panjang butuh BatchRecognize + GCS bucket — BELUM didukung. Provider
        ini praktis TAK BERGUNA untuk rapat; tetap tersimpan sbg opsi coba-coba.
    Kalau menambah provider baru: WAJIB isi `max_size_mb`/`max_duration_s`/
    `auto_chunks` di registry, atau validasi akan lewat diam-diam.

**faster-whisper (jalur NVIDIA) — konteks macet (2026-11-12, detail:
`prompts\results\BUG_2026-11-12_loop_menelan_8menit_result.md`):**
12. **Hasil decode CUDA itu UNDIAN.** Tiga run file yang sama (WAV identik) memberi
    tanda baca berbeda per wilayah: `condition_on_previous_text` membuat tiap jendela
    bergantung pada jendela sebelumnya, dan nondeterminisme float16 cukup untuk
    membelokkannya. **Satu run tak cukup untuk menyimpulkan A/B apa pun di jalur ini.**
    Wujud macet: loop "Thank you." per jendela (menelan 8,5 mnt di Std-2) dan mode
    tanpa tanda baca (huruf kecil semua, ATAU potongan subtitle berhuruf kapital).
    Ditangani watchdog `StuckWatch` (decode ulang dari titik macet dgn konteks
    kosong). Ambang (3 salinan/30 dtk; 4 segmen tanpa tanda baca apa pun — koma
    pun tidak) baru diukur di SATU rekaman; deteksi teks polos HANYA untuk bahasa
    di `BARE_LANGUAGES` ("en"). Di mode `--language auto` (rekaman campur bahasa),
    kriteria ini dievaluasi PER SEGMEN terhadap bahasa yang terdeteksi Whisper utk
    segmen itu — bukan dimatikan untuk seluruh run hanya karena `primary_language`
    konfigurasinya "auto" (gap yang diperbaiki 2026-11-16: sebelumnya mode auto
    mematikan deteksi ini bahkan di bentang berbahasa Inggris, padahal bug asalnya
    ditemukan di audio Inggris).
13. **whisper.cpp (AMD) TAK punya watchdog ini** — hanya penanda bentang bersuara tanpa
    teks (pipeline, semua backend). Kalau penanda "TANPA TEKS" muncul di laptop AMD,
    itu kandidat untuk restart serupa via `--offset-t`.
14. **pyannote jatuh ke CPU di RTX 4060 8 GB** karena faster-whisper dimuat ke GPU
    lebih dulu (sisa VRAM < 4 GB). Diarization 74 mnt = 79 mnt. Padahal pipeline
    BERURUTAN (diarize selesai dulu, ASR sesudahnya) — memuat ASR sesudah diarize
    kemungkinan membebaskan CUDA untuk pyannote. BELUM dikerjakan/diukur.

**Ditunda (ruang lingkup beku):** packaging .exe, distribusi.
**Aktif, bukan lagi ditunda:** profil NVIDIA — lihat `HANDOFF_NVIDIA_PM.md`.
