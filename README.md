# Ash Sweeper Bot

Robot kecil yang menjaga meja tetap bersih dari abu rokok. Webcam di atas meja melihat abu, model AI di PC
memutuskan ke mana robot harus pergi, dan robot 2WD (ESP32-S3) menyapu abu itu ke dustpan.

> **Keselamatan:** robot hanya menyapu **abu dingin**, tidak pernah rokok yang menyala.
> Robot memakai sel litium 18650, dan bara dekat sel litium berisiko kebakaran.

Dokumen ini berisi petunjuk penggunaan. Arsitektur, diagram, dan model data ada di
[docs/system-design.md](docs/system-design.md). Alur eksekusi langkah demi langkah ada di
[docs/CODE_FLOW.md](docs/CODE_FLOW.md). Alasan di balik setiap pilihan desain, dengan sumber, ada di
[docs/architecture.md](docs/architecture.md), dan setiap pekerjaan yang selesai tercatat di
[docs/progress-log.md](docs/progress-log.md).

## Daftar isi

1. [Ringkasan dan fitur utama](#1-ringkasan-dan-fitur-utama)
2. [Prasyarat dan versi dependensi](#2-prasyarat-dan-versi-dependensi)
3. [Instalasi dan konfigurasi](#3-instalasi-dan-konfigurasi)
4. [Menjalankan dan mem-build](#4-menjalankan-dan-mem-build)
5. [Peta repositori](#5-peta-repositori)
6. [Mengatasi masalah](#6-mengatasi-masalah)

## 1. Ringkasan dan fitur utama

Robot belum dirakit. Seluruh sistem di sekitarnya sudah berjalan, dan sebuah **robot virtual** memainkan peran
robot: ia terhubung ke broker MQTT seperti firmware nanti, dan membersihkan abu asli yang dilihat webcam.

```
Webcam ──▶ PC: YOLO menemukan abu ──▶ marker ArUco memberi posisi robot ──▶ rencana: putar + maju (cm)
                                                                                  │
                                                       MQTT  ashbot/<id>/cmd/goto │ cmd/sweep
                                                                                  ▼
                       Robot ESP32-S3: putar (gyro) ─▶ maju ─▶ sapu (servo) ─▶ lapor status
                       keselamatan ada di firmware: sensor tepi dan putusnya koneksi menghentikan motor
```

- **PC adalah otaknya**, karena hanya webcam yang melihat seluruh meja.
- **Robot hanya menjalankan perintah** dan menjaga dirinya sendiri, bahkan saat koneksi ke PC putus.

### Fitur utama

| Fitur | Isi | Hasil terukur |
|---|---|---|
| Deteksi abu | YOLO11n-seg, dilatih dengan foto meja sendiri (`ml/ash-webcam`) | presisi 0,97 pada foto webcam langsung; 0 dari 32 meja bersih salah terdeteksi |
| Lokalisasi | marker ArUco ID 7 (80 mm) + kalibrasi lensa C615 | 95% titik berjarak 50 cm meleset kurang dari 15 mm |
| Misi | mesin status murni: ukur, putar, maju paling jauh 15 cm, ukur lagi, sapu | aturan keselamatan diuji satu per satu (`server/tests/test_mission.py`) |
| Cakupan bercak | robot menyapu seluruh garis tepi bercak, dari tepi terdekat ke sisi lain, bukan hanya titik tengah | setiap titik contoh (kisi 1 cm) pada bercak berjarak paling jauh 3,8 cm dari satu titik sapu |
| Simulasi | robot virtual `sim-1` memakai kontrak MQTT yang sama dengan robot asli | satu pekerjaan penuh diuji tanpa perangkat keras |
| Server | FastAPI, MQTT (aiomqtt), SQLite, WebSocket `/ws` | API di [docs/backend-api.md](docs/backend-api.md) |
| Aplikasi web | **Live** (AR di atas gambar webcam), **How it works** (dunia 3D), **Insights** (riwayat menjadi angka), **Records** (riwayat pekerjaan), **Deck** (slide wawancara) | mode `?demo` berjalan tanpa server |
| Cek foto dari ponsel | foto meja dari ponsel diperiksa model abu yang sama; hanya bila ada abu, tombol **Start cleaning** muncul | pada foto ponsel yang tidak dipakai melatih: abu ditemukan di 75 dari 76 foto, 0 dari 24 meja bersih salah terdeteksi |
| Kontrak MQTT | satu file AsyncAPI, [contracts/asyncapi.yaml](contracts/asyncapi.yaml); server dan firmware mengikutinya | sebuah tes memeriksa kecocokannya dengan kode |

### Status

| Bagian | Keadaan |
|---|---|
| Rencana, arsitektur, daftar belanja | Selesai |
| Model abu (`ml/ash-webcam`), lokalisasi, server, misi, simulasi, aplikasi web | Selesai dan teruji |
| Uji dengan webcam asli di laptop | Sedang berjalan |
| Perangkat keras | 30 komponen dipesan 2026-12-16; belum dirakit |
| Firmware robot (FreeRTOS) | Belum dimulai |
| Model kamera robot (`ml/ash-robotcam`) | Belum dimulai |
| Server di cloud (AWS) | Rencana; saat ini server berjalan di PC |

## 2. Prasyarat dan versi dependensi

### Perangkat dan perangkat lunak

| Kebutuhan | Versi | Dipakai untuk |
|---|---|---|
| Windows | 10 atau 11 (dikembangkan di Windows 11) | seluruh proyek; pemilihan webcam lewat nama memakai `pygrabber`, khusus Windows |
| Python | 3.10 atau lebih baru (diuji dengan 3.10.11) | server, alat ML |
| Node.js | 20 atau lebih baru (diuji dengan 22.21.0) | aplikasi web |
| npm | ikut Node.js (diuji dengan 11.6.2) | aplikasi web |
| Mosquitto | versi terbaru dari <https://mosquitto.org/download/> | broker MQTT di port 1883; wajib untuk mode simulasi |
| Webcam Logitech C615, 1080p | | mode langsung; kalibrasi lensa dibuat untuk webcam ini |
| Marker ArUco ID 7 yang dicetak | [localization/print/aruco_id7_A4.pdf](localization/print) | posisi robot di meja |
| GPU | | **hanya** untuk melatih ulang model (`prelabel.py`, `train.py`) |
| Blender | 4.2 atau lebih baru (diuji dengan 5.3.1) | **opsional**: membangun ulang `robot.glb` dan `world.glb` |

Webcam lain butuh kalibrasi lensa baru (`server/tools/calibrate.py`, papan catur di
[localization/print](localization/print)). Linux dan macOS belum diuji.

### Dependensi Python

| Paket | Versi | Berkas | Dipakai oleh |
|---|---|---|---|
| `ashvision` | 0.1.0 (`pip install -e shared`) | `shared/pyproject.toml` | server dan alat ML |
| `fastapi` | >=0.115 | `server/requirements.txt` | server |
| `uvicorn` | >=0.30 | `server/requirements.txt` | server |
| `websockets` | >=12 | `server/requirements.txt` | `/ws`; tanpa paket ini data langsung tidak sampai ke halaman web |
| `aiomqtt` | 2.3.0 | `server/requirements.txt` | server |
| `pydantic` | >=2.7 | `server/requirements.txt` | server |
| `pyyaml` | >=6.0 | `server/requirements.txt` | server |
| `httpx` | >=0.27 | `server/requirements.txt` | alat `tools.watch` |
| `opencv-python-headless` | >=4.8 | `shared/pyproject.toml`, `server/requirements-vision.txt` | vision |
| `numpy` | tanpa batas | `shared/pyproject.toml`, `server/requirements-vision.txt` | vision |
| `ultralytics` | 8.3.227 (membawa torch) | `server/requirements-vision.txt`, `ml/tools/requirements-train.txt` | deteksi abu, pelatihan |
| `pillow` | >=10 | `server/requirements-vision.txt` | membaca ukuran foto dari header sebelum dibuka |
| `pygrabber` | 0.2, hanya Windows | `server/requirements-vision.txt` | memilih webcam lewat nama |
| `PySide6` | 6.12.1 | `ml/tools/requirements.txt` | aplikasi anotasi dan live demo |

### Dependensi aplikasi web

Versi dikunci di `web/package.json` dan `web/package-lock.json`.

| Paket | Versi |
|---|---|
| `react`, `react-dom` | 18.3.1 |
| `three` | 0.169.0 |
| `@react-three/fiber` | 8.17.10 |
| `@react-three/drei` | 9.122.0 |
| `vite` | 5.4.21 |
| `typescript` | 5.6.3 |
| `vitest` | 2.1.9 |

## 3. Instalasi dan konfigurasi

Semua perintah memakai PowerShell dan dijalankan dari akar repositori, kecuali bila tertulis lain.

### 3.1 Ambil kode

```powershell
git clone https://github.com/xzars-git/iot-ash-cigarette.git
cd iot-ash-cigarette
```

Model abu yang dipakai (`ml/ash-webcam/model/model-ash-detector.pt`, 6 MB) dan kalibrasi lensa ikut di
repositori, jadi `git pull` sudah cukup untuk memperbarui model. Foto dataset **tidak** ada di git.

### 3.2 Pasang dependensi Python

Gunakan lingkungan virtual agar paket tidak bercampur dengan sistem.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e shared
python -m pip install -r server/requirements.txt
python -m pip install -r server/requirements-vision.txt
```

`requirements-vision.txt` membawa torch dan berukuran besar. Lewati baris terakhir bila Anda hanya
menjalankan server tanpa vision (misalnya dengan robot tiruan).

Untuk alat ML (aplikasi anotasi, pelatihan):

```powershell
python -m pip install -r ml/tools/requirements.txt
python -m pip install -r ml/tools/requirements-train.txt
```

### 3.3 Pasang Mosquitto

Unduh pemasang Windows dari <https://mosquitto.org/download/> dan jalankan sebagai administrator. Setelah
terpasang, layanan **Mosquitto Broker** berjalan di port 1883. `winget` dan Chocolatey gagal di PC pengembang,
jadi pemasang resmi adalah jalur yang teruji.

### 3.4 Pasang dependensi aplikasi web

```powershell
cd web
npm ci
cd ..
```

`npm ci` memasang versi persis dari `package-lock.json` dan tidak mengubahnya.

### 3.5 Konfigurasi lingkungan

**Proyek ini tidak membaca file `.env`.** Server membaca variabel lingkungan berawalan `ASH_` satu kali saat
mulai ([server/ashserver/config.py](server/ashserver/config.py)). Variabel yang tidak diisi memakai nilai bawaan,
yang cocok untuk PC pengembangan. Aplikasi web tidak memakai variabel lingkungan.

Atur variabel di terminal yang sama dengan server, sebelum `python -m ashserver`:

```powershell
$env:ASH_SIM = '1'                      # PowerShell
```
```bat
set ASH_SIM=1                           & rem cmd (spasi sebelum & ikut terbaca; server memangkasnya)
```
```bash
export ASH_SIM=1                        # bash
```

Untuk menyimpan pengaturan, tulis skrip `.ps1` sendiri dan jangan commit isinya bila memuat token.

| Variabel | Bawaan | Arti |
|---|---|---|
| `ASH_BROKER_HOST` | `localhost` | alamat broker MQTT |
| `ASH_BROKER_PORT` | `1883` | port broker |
| `ASH_DB_PATH` | `data/ashserver.db` | berkas SQLite, relatif terhadap folder tempat server dijalankan (`server/`) |
| `ASH_HTTP_HOST` | `127.0.0.1` | alamat API. Ubah ke alamat LAN hanya setelah `ASH_API_TOKEN` diisi |
| `ASH_HTTP_PORT` | `8000` | port API dan aplikasi web |
| `ASH_WEB_DIST` | `web/dist` | folder hasil `npm run build` yang disajikan di `/` |
| `ASH_API_TOKEN` | kosong | token API. Kosong berarti tanpa pemeriksaan (hanya untuk pengembangan) |
| `ASH_HEARTBEAT_S` | `1.0` | jeda detak server; robot berhenti setelah 3 detik tanpa detak |
| `ASH_VISION` | `0` | `1` menyalakan vision: memuat torch dan membuka webcam |
| `ASH_SIM` | `0` | `1` menyalakan robot virtual; ikut menyalakan vision |
| `ASH_PATROL_MINUTES` | `0` | tiap sekian menit server memeriksa meja sendiri. `0` berarti mati. Bila ada abu, robot membersihkan sendiri (pekerjaan dengan pemicu `auto`), kecuali pekerjaan terakhir dihentikan atau gagal: itu hanya memunculkan peringatan |
| `ASH_PATROL_CLEAN` | `1` | `0` membuat patroli hanya memunculkan peringatan, tanpa menggerakkan robot |
| `ASH_CAMERA_IDLE_S` | `0` | webcam tidur (dilepas) setelah sekian detik tak ada yang meminta gambar; bangun lagi sekitar 1 detik saat dibutuhkan. `0` berarti selalu menyala. Halaman Live yang terbuka ikut meminta gambar, jadi menahan webcam tetap menyala |
| `ASH_CAMERA_NAME` | `C615` | nama webcam. Kosong berarti pakai `ASH_CAMERA_INDEX` |
| `ASH_CAMERA_INDEX` | `0` | nomor kamera. `python -m ashserver.vision --probe` menampilkan daftarnya |
| `ASH_WEIGHTS` | `ml/ash-webcam/model/model-ash-detector.pt` | bobot YOLO |
| `ASH_CALIBRATION` | `server/calibration/c615-1080p.json` | kalibrasi lensa |
| `ASH_CONF` | `0.25` | ambang keyakinan model |
| `ASH_IMGSZ` | `1280` | ukuran gambar masukan model; sama dengan ukuran saat pelatihan |
| `ASH_ROOF_HEIGHT_MM` | `0.0` | tinggi marker di atas meja. 0 selama marker tergeletak di meja |
| `ASH_MARKER_OFFSET_FORWARD_MM` | `0.0` | pusat marker ke pusat putar robot, ke depan |
| `ASH_MARKER_OFFSET_LEFT_MM` | `0.0` | sama, ke kiri |

Bila `ASH_API_TOKEN` diisi, kirim `Authorization: Bearer <token>` ke API. Untuk aplikasi web, buka sekali
`http://<host>:8000/?token=<token>`; browser mengingatnya.

### 3.6 Periksa semuanya sebelum mulai

Pasang C615 dan tutup aplikasi yang memakai webcam (termasuk OBS). Lalu:

```powershell
cd server
python -m ashserver.preflight
```

Perintah ini memeriksa lima hal berurutan: paket Python, berkas model, kalibrasi lensa, Mosquitto, dan webcam
(ditemukan lewat nama, MJPEG, minimal 15 fps). Setiap baris berisi `OK` atau `FIX` beserta perintah perbaikannya.
Perbaiki semua baris `FIX`, lalu jalankan lagi.

## 4. Menjalankan dan mem-build

### 4.1 Coba aplikasi web tanpa server (mode demo)

```powershell
cd web
npm run dev
```

Buka <http://localhost:5173/?demo>. Mode demo memutar ulang satu pekerjaan nyata dalam lingkaran. Tombol
**Clean now** dan **Stop** tidak berfungsi di sini karena tidak ada server.

### 4.2 Simulasi lengkap dengan webcam asli

1. Letakkan marker ArUco rata di meja, di tempat robot virtual "mulai". Seluruh marker, termasuk tepi putihnya,
   harus masuk ke gambar dan jauh dari pinggir. Taruh sedikit abu di gambar, dan jauhkan tangan.
2. Bangun aplikasi web sekali (lihat 4.4).
3. Jalankan server di terminal 1:

   ```powershell
   cd server
   $env:ASH_SIM = '1'
   python -m ashserver
   ```

   Tunggu baris `vision on` dan `connected to broker`.
4. Buka <http://127.0.0.1:8000/> dan tekan **Clean now** di halaman **Live**. Atau, di terminal 2, jalankan
   `python -m tools.watch --clean` dari folder `server/`; alat ini menekan tombol itu dan mencetak tiap langkah
   sebagai kalimat.
5. Tekan Ctrl-C di terminal 1 untuk berhenti. Tombol **Reset demo** di halaman **Live** mengembalikan robot ke
   marker untuk percobaan berikutnya.

Dua aturan khusus simulasi: marker hanya menentukan **posisi awal** robot, dan abu yang tersapu dianggap bersih
**secara virtual** (abu asli tetap di meja).

### 4.3 Server saja, dengan robot tiruan (tanpa vision)

Terminal 1, dari `server/`: `python -m ashserver`. Terminal 2, dari `server/`: `python tools/fake_robot.py`.
Buka <http://127.0.0.1:8000/api/status> (atau `/docs` untuk semua endpoint). Anda akan melihat `fake-1` dengan
status online. Hentikan server, dan robot tiruan mencetak `FAILSAFE` dalam kira-kira 3 detik.

### 4.4 Mem-build aplikasi web

```powershell
cd web
npm run build
```

`npm run build` menjalankan `tsc --noEmit` lalu `vite build`, dan menulis hasilnya ke `web/dist/`. Server
menyajikan folder itu di <http://127.0.0.1:8000/>. Tanpa hasil build, server hanya menyajikan API.
Jalankan build lagi setelah setiap `git pull` yang mengubah `web/`.

### 4.5 Memakai dari ponsel (aplikasi PWA)

Aplikasi web dapat dipasang di layar utama ponsel dan terbuka layar penuh. Server hanya mendengarkan `127.0.0.1`, jadi
pilih satu jalur:

| Jalur | Langkah | Bisa dipasang? |
|---|---|---|
| Wi-Fi yang sama | isi `ASH_API_TOKEN`, ubah `ASH_HTTP_HOST` ke alamat Wi-Fi PC, buka `http://<alamat>:8000/?token=<token>` di ponsel | tidak: alamat `http://` biasa tidak aman bagi browser, jadi tombol Install tidak muncul |
| Tailscale (juga dari luar rumah) | pasang Tailscale di PC dan ponsel (satu akun); di konsol admin, halaman **DNS**, nyalakan MagicDNS dan **Enable HTTPS**; di PC jalankan `tailscale serve --bg 8000`, lalu buka alamat `https://<pc>.<tailnet>.ts.net` yang dicetak. Matikan dengan `tailscale serve --https=443 off`. Nama PC masuk ke log publik sertifikat: beri nama yang netral lebih dulu. Jangan pakai Funnel (membuka aplikasi ke seluruh internet) | ya |
| Server di AWS | **(rencana)** | ya |

Dari ponsel, di halaman **Live**, **Check the desk** memotret meja: server memeriksa foto itu dengan model yang sama, dan tombol
**Start cleaning** hanya muncul bila ada abu (pekerjaan dicatat dengan pemicu `phone`).

Pasang: Android (Chrome) menu, **Install app**. iPhone (Safari) **Bagikan**, **Tambah ke Layar Utama**. Di iPhone, aplikasi
yang terpasang punya penyimpanan sendiri, jadi saat pertama kali dibuka ia meminta token akses: ketik sekali. Detail:
[web/README.md](web/README.md#on-a-phone-installable-app).

### 4.6 Menjalankan tes

| Bagian | Perintah | Folder |
|---|---|---|
| Server | `python -m unittest discover -s tests -t .` | `server/` |
| Aplikasi web | `npm test` dan `npm run build` (pemeriksaan tipe) | `web/` |
| Alat ML | `python -m unittest discover -s tests -t .` | `ml/tools/` |

Tes server tidak butuh broker, webcam, maupun robot. Tes alat ML butuh `pip install -e shared` lebih dulu.

### 4.7 Tugas lain

| Tugas | Perintah | Catatan |
|---|---|---|
| Ukur marker dan abu sekali, tanpa server | `python -m ashserver.vision` (dari `server/`) | `--probe` mendaftar kamera; `--photo X.jpg` memakai foto |
| Kalibrasi lensa baru | `python tools/calibrate.py <folder foto papan catur> --name c615-1080p` (dari `server/`) | lihat [server/README.md](server/README.md) |
| Aplikasi anotasi | `python -m annotator` (dari `ml/tools/`) | foto mentah harus ada di `Dataset Cigarattes Ash/` |
| Latih model | `python train.py ash-webcam` (dari `ml/tools/`) | butuh GPU dan foto dataset; lihat [ml/tools/README.md](ml/tools/README.md) |
| Gambar ikon aplikasi | `python web/scripts/make_icons.py` | menulis `web/public/icons/*.png` |
| Bangun ulang model 3D robot | `blender.exe --background --factory-startup --python models/robot/build_robot.py` | [models/robot/README.md](models/robot/README.md) |
| Perbarui gambar Deck | `python ml/tools/deck_figures.py` | butuh dataset dan folder `runs/`, yang tidak ada di git |

## 5. Peta repositori

```
iot-ash-cigarette/
├── README.md               dokumen ini
├── CLAUDE.md               aturan kode dan dokumentasi untuk setiap perubahan
├── docs/                   rencana, system-design (Indonesia), arsitektur, blueprint backend, API, daftar belanja, progress-log
├── contracts/asyncapi.yaml kontrak MQTT antara server dan robot (sumber kebenaran)
├── references/             datasheet offline (ESP32-S3, DRV8833, sensor) dan pinout
├── localization/print/     marker ArUco dan papan catur siap cetak
├── shared/                 paket ashvision: hitungan piksel untuk server dan alat ML
├── server/                 server PC: FastAPI, MQTT, SQLite, vision, misi, simulasi
├── web/                    aplikasi web: Live, How it works, Records, Deck
├── models/                 model 3D robot dan dunia, dibangun dengan skrip Blender
└── ml/                     satu folder per model AI, plus alat bersama
    ├── ash-webcam/         model 1: menemukan abu di seluruh meja
    ├── ash-robotcam/       model 2: memastikan titik sudah bersih (belum dimulai)
    └── tools/              anotator, dedupe, pelatihan, live demo
```

Folder `firmware/` (PlatformIO, robot) belum ada. Dokumentasi tiap bagian ada di README folder masing-masing:
[server](server/README.md), [web](web/README.md), [ml/tools](ml/tools/README.md),
[models/robot](models/robot/README.md).

## 6. Mengatasi masalah

| Gejala | Penyebab | Perbaikan |
|---|---|---|
| Halaman web kosong, `/ws` gagal | paket `websockets` belum terpasang | `python -m pip install -r server/requirements.txt` |
| Robot virtual tidak muncul, atau Live menampilkan "marker not seen" | marker terpotong, terlalu dekat tepi, atau tertutup; tanpa marker tidak ada posisi awal | letakkan seluruh marker dengan tepi putihnya di tengah gambar |
| Misi berhenti sementara dengan "scene moving" | gambar berubah, biasanya tangan di dalam gambar | jauhkan tangan; misi mengukur ulang tiap detik dan membatalkan pekerjaan setelah 30 detik |
| `vision not ready` | webcam tidak ditemukan atau dipakai aplikasi lain | tutup OBS dan live demo; jalankan `python -m ashserver.vision --probe` |
| `connection refused` ke port 1883 | layanan Mosquitto mati | jalankan layanan **Mosquitto Broker** di Windows |
| Halaman web tidak berubah setelah `git pull` | `web/dist` lama | `npm run build` di `web/` |

## Aturan kontribusi

Setiap perubahan mengikuti [CLAUDE.md](CLAUDE.md): pisahkan UI, logika, data, dan kode AI; berkas di bawah 300
baris; docstring di setiap modul dan fungsi publik; komentar menjelaskan *kenapa*; jangan blokir thread UI.
Setelah satu pekerjaan selesai, tambahkan entri di [docs/progress-log.md](docs/progress-log.md).
