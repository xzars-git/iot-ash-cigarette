# Panduan pengembangan

Panduan ini untuk orang yang mengubah kode Ash Sweeper Bot. Isinya tiga bagian dengan tujuan berbeda.

| Bagian | Jenis | Gunakan saat |
|---|---|---|
| [1. Inventaris fitur dan antarmuka](#1-inventaris-fitur-dan-antarmuka) | referensi | Anda mencari apa yang sudah ada dan di mana |
| [2. Konvensi kode](#2-konvensi-kode) | referensi | Anda menulis atau meninjau kode |
| [3. Cara menambah fitur baru](#3-cara-menambah-fitur-baru) | panduan langkah | Anda menambah endpoint, pesan, halaman, atau tabel |

Dokumen lain: cara menjalankan di [README.md](../README.md), arsitektur di [system-design.md](system-design.md),
API lengkap di [backend-api.md](backend-api.md), aturan wajib di [CLAUDE.md](../CLAUDE.md).

Semua angka di sini benar pada commit yang memuatnya. Setiap tabel menyebut perintah yang membuat ulang isinya.

## 1. Inventaris fitur dan antarmuka

### 1.1 Fitur

Kolom **Keadaan**: `jalan` berarti ada kode dan tes; `rencana` berarti belum ada kode.

| Fitur | Lokasi | Keadaan |
|---|---|---|
| Deteksi abu (YOLO11n-seg, run 5) | `server/ashserver/vision/detect.py`, `ml/ash-webcam/` | jalan |
| Lokalisasi marker ArUco ID 7, piksel ke titik meja | `vision/localize.py` | jalan |
| Rencana cakupan: titik sapu di seluruh bercak | `vision/coverage.py` | jalan |
| Pengukuran dua bingkai, deteksi gerak, `Observation` | `vision/service.py` | jalan |
| Kamera dipilih lewat nama, pembaca satu bingkai terbaru | `vision/camera.py`, `vision/__init__.py` | jalan |
| Mesin status misi (murni) dan aturan keselamatan | `mission/machine.py`, `mission/rules.py` | jalan |
| Pelaksana misi: antrean, efek, pencatatan | `mission/runner.py` | jalan |
| Sambungan MQTT, detak server, last will | `mqtt_link.py`, `contracts.py` | jalan |
| Penyimpanan SQLite (robot, telemetri, pekerjaan, peringatan) | `store/db.py`, `store/schema.sql` | jalan |
| Siaran peristiwa langsung | `events.py`, `api/ws.py` | jalan |
| REST API dan token | `api/routes.py` | jalan |
| Simulasi: robot virtual, dunia, penglihatan tiruan | `sim/` (`ASH_SIM=1`) | jalan |
| Daftar periksa sebelum mulai | `preflight.py` | jalan |
| Alat: kalibrasi lensa, cek marker, robot tiruan, pemantau | `server/tools/` | jalan |
| Halaman **Live**: AR di atas webcam, tombol misi, sensor | `web/src/pages/Live.tsx`, `ar/`, `components/` | jalan |
| Halaman **How it works**: dunia 3D, klik untuk memperbesar | `pages/System.tsx`, `scene/` | jalan |
| Halaman **Records**: pekerjaan dengan foto sebelum, peringatan | `pages/Records.tsx` | jalan |
| Halaman **Deck**: slide wawancara | `pages/Deck.tsx`, `deck/` | jalan |
| Mode `?demo` tanpa server | `web/src/demo/` | jalan |
| Patroli: tiap N menit server memeriksa meja sendiri, lalu membersihkan atau memberi peringatan; webcam tidur bila tak dipakai | `server/ashserver/patrol.py`, `vision/camera.py` (`tend`), `vision/__init__.py` (`keep_camera`), `ASH_PATROL_MINUTES`, `ASH_CAMERA_IDLE_S` | jalan, mati secara bawaan, belum dicoba di C615 sungguhan |
| Ulang tayang alarm gas: kamera simpul sensor merekam 5 detik di sekitar alarm gas (3 detik sebelum, 2 sesudah), server menyimpan, halaman Records memutarnya | `firmware/iot-ash` (`CameraSource`, `ClipRecorder`, `ClipUpload`), `server/ashserver/clips.py`, `api/routes.py` (`/api/clips`), `web/src/components/ClipPlayer.tsx` | server dan web jalan; firmware dikompilasi, belum dicoba di papan |
| Halaman Insights: riwayat pekerjaan menjadi angka (tingkat selesai, abu dibersihkan per hari, waktu per sapuan, baterai per pekerjaan, udara per jam) | `server/ashserver/store/insights.py`, `store/db.py`, `api/routes.py` (`/api/insights`), `web/src/pages/Insights.tsx` | jalan |
| Cek foto meja dari ponsel: model abu yang sama memeriksa satu foto, lalu **Start cleaning** | `server/ashserver/vision/photo.py`, `api/routes.py` (`/api/check`), `web/src/components/DeskCheck.tsx` | jalan |
| Aplikasi PWA di ponsel: manifest, ikon, service worker, isian token | `web/public/`, `web/src/components/TokenPrompt.tsx` | jalan |
| Aplikasi anotasi, dedupe, pelatihan, live demo | `ml/tools/` | jalan |
| Model 3D robot dan dunia dari skrip Blender | `models/` | jalan |
| Firmware robot (FreeRTOS: keselamatan, gerak, komunikasi, sensor) | `firmware/` | **rencana** |
| Model kamera robot (cek titik sudah bersih) | `ml/ash-robotcam/` | **rencana** |
| Server di AWS | | **rencana** |

### 1.2 Rute REST

Semua rute ada di `server/ashserver/api/routes.py`, di bawah awalan `/api`. Setiap rute meminta token bila
`ASH_API_TOKEN` diisi (`Authorization: Bearer <token>`). Perintah ini menghitung rute: `grep -c "@router" server/ashserver/api/routes.py`
(16 rute REST).

| Metode | Path | Parameter | Jawaban sukses | Galat |
|---|---|---|---|---|
| GET | `/api/status` | | `server_time`, `broker`, `vision`, `mission`, `sim`, `robots` | 401 |
| GET | `/api/telemetry` | `robot` (wajib), `since`, `limit` 1 sampai 10000 | `{"robot", "rows"}` | 401, 422 |
| GET | `/api/jobs` | `limit` 1 sampai 500, bawaan 20 | `{"jobs"}` terbaru dahulu | 401, 422 |
| POST | `/api/jobs` | `trigger` `manual` (bawaan) atau `phone` | 202 `{"accepted": true}` | 409: vision belum siap, broker putus, pekerjaan sedang berjalan, foto sedang dicek, tidak ada robot online; 422 untuk trigger lain |
| POST | `/api/check` | badan: foto JPEG atau PNG | `{"ash", "patches", "best_conf", "photo"}`: foto dengan garis abu, base64 | 409: vision belum siap, pekerjaan berjalan, foto lain sedang dicek; 400: kosong, tak terbaca, terlalu kecil; 413: lebih dari 8 MB atau 50 megapiksel |
| GET | `/api/jobs/{job_id}/photo.jpg` | | JPEG foto sebelum | 404 bila tidak ada foto |
| POST | `/api/stop` | | 202 `{"accepted": true}` | 409 bila tidak ada robot online |
| GET | `/api/insights` | `source` `all` (bawaan), `real` atau `sim`; `days` 1 sampai 365 (30); `tz` detik dari UTC | angka riwayat: `jobs`, `ash`, `speed`, `by_trigger`, `failures`, `per_day`, `battery`, `air` | 401, 422 |
| POST | `/api/clips` | `node`, `fps`, `trigger_frame`, `gas`; badan: bingkai JPEG berawalan panjang 4 byte | `201 {"id"}` | 400 bukan klip, 401, 413 lebih dari 12 MB, 422 |
| GET | `/api/clips` | `limit` 1 sampai 200 | `{"clips"}` terbaru dahulu, tanpa gambar | 401, 422 |
| GET | `/api/clips/{id}/data` | | byte klip (format sama) | 401, 404 |
| GET | `/api/alerts` | `limit` 1 sampai 500 | `{"alerts"}` terbaru dahulu | 401, 422 |
| GET | `/api/frame.jpg` | `width` 160 sampai 3840 | JPEG gambar webcam dengan garis bercak, tidak di-cache | 503: vision belum siap, belum ada gambar |
| GET | `/api/camera` | | `size`, `k`, `rotation`, `tvec`, `roof_mm` | 503: vision belum siap, marker belum terlihat |
| GET | `/api/map` | | simulasi: pose, `swept`, `ash`; di luar simulasi `{"sim": false}` | 401 |
| POST | `/api/sim/reset` | | `{"reset": true}` | 409 di luar simulasi atau saat ada pekerjaan |

Perintah (`POST /api/jobs`, `/api/stop`) masuk ke misi, tidak pernah langsung ke MQTT. Dokumentasi interaktif ada di
`http://127.0.0.1:8000/docs` saat server berjalan.

### 1.3 WebSocket `/ws` dan berkas statis

| Path | Isi |
|---|---|
| `/ws?token=...` | pesan pertama `{"type": "hello", "mission", "sim"}`, lalu setiap peristiwa dari `Hub` |
| `/` | aplikasi web dari `web/dist` bila ada; tanpa build hanya API |

Jenis peristiwa `/ws` (dibuat di `events.py`; diterbitkan oleh `mission/runner.py`, `mqtt_link.py`, `sim/robot.py`, `sim/vision.py`, dan `api/routes.py`):

| `type` | Bidang | Diterbitkan oleh |
|---|---|---|
| `flow` | `source`, `target`, `label`, `robot`, `payload` | `Hub.flow` (nama bagian harus ada di `events.NODES`) |
| `state` | `previous`, `phase`, `reason`, `job_id`, `robot_id`, `steps` | `Runner._record` |
| `observation` | `still`, `marker_seen`, `reason`, `patches`, `targets` | `Runner._measure` |
| `job` | `id`, `robot`, `result`, `reason`, hasil bila selesai | `Runner._carry_out`, `Runner._end_job` |
| `alert` | `text` | `Runner._end_job` |
| `world`, `pose` | pose, titik tersapu, titik abu | simulasi |

### 1.4 Topik MQTT

Awalan `ashbot/{robotId}/`. Kontrak lengkap: [contracts/asyncapi.yaml](../contracts/asyncapi.yaml). Model: `server/ashserver/contracts.py`.

| Akhiran topik | Arah | Model |
|---|---|---|
| `telemetry`, `state`, `online`, `event`, `ack` | robot → server | `Telemetry`, `State`, `Online`, `Event`, `Ack` |
| `cmd/goto`, `cmd/sweep`, `cmd/stop` | server → robot | `Goto`, `Sweep`, `Stop` |
| `ashbot/server/heartbeat`, `ashbot/server/online` | server → semua | `Heartbeat`, `ServerOnline` |

### 1.5 Perintah dan skrip

| Perintah | Folder | Fungsi |
|---|---|---|
| `python -m ashserver` | `server/` | menjalankan server |
| `python -m ashserver.preflight` | `server/` | daftar periksa |
| `python -m ashserver.vision [--probe] [--photo X.jpg]` | `server/` | mengukur sekali; mendaftar kamera |
| `python tools/fake_robot.py [--id] [--every] [--host] [--port]` | `server/` | robot tiruan |
| `python -m tools.watch [--clean] [--url] [--token]` | `server/` | pemantau cerita pekerjaan |
| `python tools/calibrate.py <folder> --name <nama>` | `server/` | kalibrasi lensa |
| `python -m tools.check_markers <folder>` | `server/` | cek marker pada foto |
| `python -m unittest discover -s tests -t .` | `server/` dan `ml/tools/` | tes Python |
| `npm run dev`, `npm run build`, `npm test` | `web/` | pengembangan, build, tes |
| `python -m annotator`, `dedupe.py`, `train.py`, `prelabel.py`, `tune_conf.py`, `synth.py`, `python -m live_demo` | `ml/tools/` | alat ML |
| `python ml/tools/deck_figures.py` | akar | gambar untuk Deck |
| `blender --background --factory-startup --python models/robot/build_robot.py` | akar | membangun `robot.glb` |

Variabel lingkungan `ASH_*` ada di [README.md](../README.md#35-konfigurasi-lingkungan) dan `server/ashserver/config.py`.

### 1.6 Peta tes

Perintah: `ls server/tests | grep -c "^test_"` dan `find web/src -name "*.test.ts"` (server: 187 tes dalam 18 berkas; web: 87 tes dalam 14 berkas).

| Area | Berkas tes | Memeriksa |
|---|---|---|
| Kontrak | `test_contracts.py` | `contracts.py` cocok dengan `asyncapi.yaml` |
| Misi | `test_mission.py`, `test_runner.py` | setiap aturan keselamatan; pelaksana dengan basis data yang gagal |
| Vision | `test_vision.py`, `test_localize.py`, `test_coverage.py`, `test_camera.py`, `test_calibrate.py`, `test_check_markers.py` | titik meja, cakupan semua bentuk, kamera |
| Simulasi | `test_sim.py` | dunia, `SimVision`, satu pekerjaan penuh |
| API | `test_api.py`, `test_link_and_store.py`, `test_config.py`, `test_preflight.py`, `test_watch.py` | rute, token, penyimpanan, pengaturan |
| Web | `state/*.test.ts`, `ar/projection.test.ts`, `scene/*.test.ts`, `deck/slides.test.ts`, `demo/script.test.ts` | reducer, proyeksi, model 3D, isi Deck, mode demo |

## 2. Konvensi kode

Aturan wajib ada di [CLAUDE.md](../CLAUDE.md). Bagian ini mencatat aturan itu dan pola yang kode lakukan.

### 2.1 Aturan wajib dari CLAUDE.md

| Aturan | Batas | Periksa |
|---|---|---|
| Ukuran berkas | 200 sampai 300 baris; lebih dari itu, pecah dahulu | `wc -l server/ashserver/*.py server/ashserver/*/*.py web/src/*/*.ts web/src/*/*.tsx` |
| Ukuran fungsi | sekitar 30 sampai 40 baris, satu tugas | tinjau saat PR |
| Pisahkan tampilan, state, logika, data, dan AI | satu modul, satu tanggung jawab | lihat [system-design.md](system-design.md#3-struktur-folder-dan-tanggung-jawab) |
| Jangan blokir thread utama | kerja berat di thread pekerja atau proses lain | |
| Docstring modul | tujuan, posisi dalam arsitektur, alur data | |
| Docstring fungsi dan kelas publik | tujuan, masukan, keluaran, dan alasan | |
| Komentar | menjelaskan **kenapa**, bukan apa | |
| Kode tidak dipotong | tulis bagian lengkap, jangan `# ... existing code ...` | |
| README per folder | cara pasang dan menjalankan | |
| Catatan kemajuan | setiap pekerjaan selesai menambah entri di `docs/progress-log.md` | |

### 2.2 Python (server, ML, alat)

Tidak ada pemformat atau linter yang dikonfigurasi. Gaya berikut diikuti di seluruh kode.

- **Penamaan.** `snake_case` untuk fungsi dan variabel, `PascalCase` untuk kelas, `HURUF_BESAR` untuk konstanta.
  Satuan masuk ke nama: `dist_cm`, `turn_deg`, `roof_height_mm`, `ACK_TIMEOUT_S`.
- **Judul modul.** Satu docstring di awal berkas dengan blok `Where it sits` (diagram ASCII alur data) dan, bila perlu,
  `Why`. Sekitar 26 modul server memakai pola ini. Salin gaya `mqtt_link.py` atau `events.py`.
- **Panjang baris.** Sekitar 120 karakter.
- **Tipe data.** Status yang berpindah antar bagian memakai `@dataclass(frozen=True)`. Pesan dari luar divalidasi dengan
  pydantic (`contracts.py`). Pengaturan dibaca satu kali oleh `Settings.from_env()` dan diberikan, tidak dibaca dari
  `os.environ` di modul lain.
- **Asyncio.** Kode yang menunggu tidak boleh memblokir event loop. Panggilan `Store` selalu lewat `asyncio.to_thread`.
  Kamera dan model berjalan di thread sendiri (`VisionService.worker`, satu thread).
- **Batas kepercayaan.** Pesan MQTT yang rusak dicatat dan dibuang, tidak pernah dilempar ke loop (`apply_message`).
- **Galat.** Tangkap jenis yang Anda tahu dan beri alasan yang dibaca manusia, seperti `Vision.problem` atau `detail`
  pada `HTTPException`. Jangan menelan galat tanpa log.
- **Penyederhanaan sadar.** Beri komentar `# ponytail: <batas>, <jalan keluar>` agar batas yang diketahui tidak hilang.
- **Pencatatan.** `log = logging.getLogger(__name__)` di tingkat modul.
- **Impor.** Lapisan bawah tidak mengimpor lapisan atas (lihat diagram di [system-design.md](system-design.md#22-modul-server-dan-arah-ketergantungan)).
- **Tes.** `unittest`, berkas `tests/test_<modul>.py`. Pakai pengganti kecil (`FakeLink`, `StillCamera`, `Store(":memory:")`),
  bukan broker, webcam, atau robot sungguhan.

### 2.3 TypeScript dan React (web)

`tsconfig.json` memakai `strict`, `noUnusedLocals`, dan `noUnusedParameters`. `npm run build` menjalankan `tsc --noEmit` lebih dahulu,
jadi galat tipe menghentikan build.

- **Penamaan.** `camelCase` untuk fungsi dan variabel, `PascalCase` untuk komponen. Bidang JSON dari server tetap `snake_case`
  (`dist_cm`) karena `api/types.ts` mencerminkan API.
- **Judul berkas.** Komentar blok di awal: tujuan dan baris `Data flow:` seperti `state/live.ts`.
- **State.** Aturan ada di fungsi murni (`reduce`, `outcome.ts`, `story.ts`), komponen hanya menggambar. Tidak ada pustaka state
  dan tidak ada context. `useLive()` dipanggil sekali di `App.tsx`.
- **Waktu dan acak.** Fungsi murni menerima waktu sebagai argumen (`action.at`), supaya tes tidak butuh jam.
- **Halaman berat.** Halaman yang membawa three.js dimuat malas (`lazy`) di `App.tsx`.
- **Gaya.** Token warna di `styles.css`. Satu tombol utama pada satu waktu. Tanpa kartu dan bayangan, radius 4px. Huruf
  mono (`.num`) hanya untuk nilai yang diukur. Kelas `.label` dicadangkan untuk label 3D; teks kecil memakai `.caption`.
  Aturan lengkap: [web/DESIGN.md](../web/DESIGN.md).
- **Tes.** Vitest, berkas `*.test.ts` di samping kode. Tes murni, tanpa server dan tanpa browser.

### 2.4 Kontrak, satuan, dan keselamatan

- **Satu sumber kebenaran.** `contracts/asyncapi.yaml` menentukan topik dan isi pesan. Ubah YAML dan `contracts.py` bersama;
  `test_contracts.py` gagal bila keduanya berbeda.
- **Satu pengirim perintah.** Hanya `Runner` yang mengirim ke robot. Rute API dan aplikasi web tidak pernah menerbitkan ke MQTT.
- **Tanda dan satuan.** `turn_deg > 0` berarti kiri. Jarak dalam cm, kecuali `localize.py` yang bekerja dalam mm di dalam.
  Kerangka koordinat: [system-design.md](system-design.md#55-kerangka-koordinat).
- **Angka keselamatan.** Semua ada di `mission/rules.py` dengan satu komentar tentang alasan. Setiap perubahan butuh tes di `test_mission.py`.

### 2.5 Git dan dokumentasi

- **Pesan commit.** Satu baris dalam bahasa Inggris, kalimat perintah yang menyebut hasilnya, tanpa awalan. Contoh dari riwayat:
  `Robot cleans the whole ash patch: coverage planning, spot by spot`. Badan commit menjelaskan alasan.
- **Satu pekerjaan, satu commit, lalu dorong.** Tulis entri di `docs/progress-log.md` untuk pekerjaan itu:
  Plan, Actual (dengan hash commit), Result (angka), Drift (kenapa berbeda), Next.
- **Jangan commit** foto dataset, arsip zip, atau bobot model selain `ml/ash-webcam/model/*.pt` (lihat `.gitignore`).
- **Tinjau setelah mengubah kode.** Proyek ini memakai tinjauan kualitas (pstack thermo-nuclear) pada setiap perubahan kode,
  dan hasilnya dicatat di progress log. Aturan ini dijalankan pemilik proyek di sesi kerjanya, belum ada di CI.

## 3. Cara menambah fitur baru

Setiap panduan memakai pola yang sudah ada. Buka berkas contoh yang disebut, salin bentuknya, lalu jalankan tes di bagian **Periksa**.

### 3.1 Menambah endpoint REST

1. Tambahkan fungsi di `server/ashserver/api/routes.py` dengan `@router.get(...)` atau `@router.post(...)`. Token sudah
   berlaku lewat `router = APIRouter(..., dependencies=[Depends(require_token)])`.
2. Ambil layanan dari `request.app.state` (`store`, `runner`, `vision`, `link`, `hub`, `settings`). Jangan buat objek baru.
3. Panggil `Store` lewat `await asyncio.to_thread(request.app.state.store.<metode>, ...)`.
4. Kembalikan galat dengan alasan: `raise HTTPException(status_code=409, detail="<alasan yang bisa dibaca>")`.
5. Bila endpoint memberi perintah, panggil `Runner` (`clean_now`, `stop`), bukan `Link`.
6. Tambahkan tes di `server/tests/test_api.py`: `create_app(Settings(db_path=..., api_token="secret"))` dan `TestClient`.
7. Di web, tambahkan tipe di `web/src/api/types.ts` dan pemanggil di `web/src/api/client.ts`.
8. Perbarui tabel di [backend-api.md](backend-api.md) dan inventaris di bagian 1.2 dokumen ini.

**Periksa:** `cd server; python -m unittest tests.test_api`, lalu buka `http://127.0.0.1:8000/docs`.

### 3.2 Menambah pesan MQTT

1. Tulis kanal dan skema di `contracts/asyncapi.yaml`.
2. Tambahkan model pydantic di `server/ashserver/contracts.py` yang mewarisi `Payload`, dan daftarkan di
   `ROBOT_TO_SERVER` atau `SERVER_TO_ROBOT`.
3. Pesan robot ke server: tangani di `apply_message` (`mqtt_link.py`) dan, bila misi harus tahu, teruskan lewat
   `Runner.on_robot_message`. Pesan server ke robot: kirim dari `Runner` lewat `Link.send`.
4. Tambahkan tes di `test_link_and_store.py` atau `test_mission.py`.
5. Catat di [backend-blueprint.md](backend-blueprint.md) bagian 6.

**Periksa:** `cd server; python -m unittest tests.test_contracts tests.test_link_and_store`. `test_contracts` gagal bila
bidang YAML dan model berbeda.

### 3.3 Menambah pengaturan

1. Tambahkan bidang ke `Settings` di `server/ashserver/config.py` dengan tipe dan nilai bawaan. Tipe menentukan konversi:
   `bool` menerima `1`, `true`, `yes`.
2. Berikan nilainya ke modul lewat parameter. Jangan baca `os.environ` di modul lain.
3. Tambahkan tes di `test_config.py`.
4. Tambahkan baris di tabel variabel di [README.md](../README.md#35-konfigurasi-lingkungan).

Variabelnya otomatis menjadi `ASH_<NAMA_BIDANG_HURUF_BESAR>`.

### 3.4 Menambah atau mengubah aturan misi

1. Tulis angkanya di `server/ashserver/mission/rules.py` dengan komentar tentang alasan dan sumbernya.
2. Tulis logikanya di `mission/machine.py` sebagai fungsi murni. Jangan menambah I/O, jam, atau variabel global.
3. Bila perlu efek baru, tambahkan jenisnya di `machine.py` dan jalankan di `Runner._carry_out`.
4. Tulis tes di `tests/test_mission.py` dengan `step(mission, event)`. Satu aturan, satu tes.

**Periksa:** `cd server; python -m unittest tests.test_mission tests.test_sim`. `test_sim` menjalankan satu pekerjaan penuh.

### 3.5 Menambah tabel atau kolom

1. Tabel baru: tambahkan `CREATE TABLE IF NOT EXISTS` ke `server/ashserver/store/schema.sql`.
2. Kolom baru pada tabel yang sudah ada: tambahkan juga ke `JOB_RESULT_COLUMNS` (atau tabel serupa) di `store/db.py`.
   `CREATE TABLE IF NOT EXISTS` melewati tabel yang sudah ada, jadi basis data lama hanya mendapat kolom lewat `ALTER TABLE`.
3. Tulis metode di `Store` dengan `with self.lock, self.conn:`. Panggil dari kode async lewat `asyncio.to_thread`.
4. Tulis tes dengan `Store(":memory:")`.
5. Catat di [backend-api.md](backend-api.md).

**Periksa:** `cd server; python -m unittest tests.test_link_and_store tests.test_runner`.

### 3.6 Menambah peristiwa langsung (`/ws`) dan menampilkannya

1. Server: `hub.publish("<jenis>", ...)`. Untuk pesan antar-bagian pakai `hub.flow(source, target, label, ...)`;
   kedua nama harus ada di `events.NODES`, atau muncul `ValueError`.
2. Web: tambahkan bentuknya ke `LiveEvent` di `web/src/api/types.ts`.
3. Tangani di `reduce()` di `web/src/state/live.ts` (dan `state/scene.ts` bila untuk 3D). Fungsi tetap murni.
4. Tambahkan kalimat untuk log langkah di `state/story.ts` bila perlu.
5. Tulis tes di `state/live.test.ts`.
6. Perbarui tabel `/ws` di [backend-api.md](backend-api.md).

**Periksa:** `cd web; npm test`.

### 3.7 Menambah halaman web

1. Buat `web/src/pages/<Nama>.tsx`. Halaman menerima `state` lewat props dan hanya menyusun komponen.
2. Daftarkan di `PAGES` dan di blok render di `web/src/App.tsx`. Halaman dengan three.js dimuat dengan `lazy(() => import(...))`.
3. Taruh potongan tampilan di `components/`, dan aturan di `state/` sebagai fungsi murni dengan tes.
4. Ikuti [web/DESIGN.md](../web/DESIGN.md): token warna, satu tombol utama, tanpa kartu.
5. Periksa pada lebar 800 px dan 375 px: tidak boleh ada gulir ke samping.

**Periksa:** `cd web; npm run build; npm test`, lalu buka `http://localhost:5173/?demo#<nama>`.

### 3.8 Menambah slide Deck

1. Tambahkan objek `Slide` di `web/src/deck/slides.ts` (urutan pembangunan) atau `web/src/deck/fields.ts` (bidang keahlian).
   Bentuknya ada di `web/src/deck/types.ts`.
2. Beri satu gambar sisi kanan: `picture`, `chart`, `flow`, `bars`, `table`, `attempts`, `facts`, atau `shot` (3D).
   `slides.test.ts` gagal bila slide tidak punya satu pun.
3. Setiap `Choice.why` harus lebih panjang dari 20 karakter; paling banyak 5 slide boleh memakai `shot`.
4. Gambar nyata dibuat oleh `python ml/tools/deck_figures.py` ke `web/public/deck/`. Berkasnya harus ikut di git.
5. Angka di slide harus berasal dari `docs/progress-log.md` atau README model. Perbarui keduanya bersama.

**Periksa:** `cd web; npm test`, lalu buka `http://localhost:5173/?demo#deck/<nomor>`.

### 3.9 Menambah model AI baru

1. Buat `ml/<nama>/model.json` dengan `name`, `purpose`, `classes`, dan `raw_dirs`. Salin `ml/ash-webcam/model.json`.
2. Taruh foto mentah di luar git (folder di `raw_dirs`), lalu jalankan `python dedupe.py <nama>` dari `ml/tools/`.
3. Beri label dengan `python -m annotator` (pilih model di bagian atas).
4. Latih dengan `python train.py <nama>`. Pembagian train, val, dan test dikunci di `data/split.csv`; sesi `val-` dan `test-` selalu ke val dan test.
5. Tulis `ml/<nama>/README.md`: data, hasil, dan model yang dipilih. Simpan bobot yang dipakai di `ml/<nama>/model/`.

**Periksa:** `cd ml/tools; python -m unittest discover -s tests -t .` (butuh `pip install -e ../../shared`).

### 3.10 Menambah bagian robot pada model 3D

1. Tambahkan bagian di skrip `models/robot/` (`parts_frame.py`, `parts_top.py`, `sweeper.py`, atau `details.py`).
2. Bangun ulang: `blender --background --factory-startup --python models/robot/build_robot.py`.
3. Bila bagian itu perlu callout di x-ray, tambahkan ke `PARTS` di `web/src/scene/parts.ts`.
4. Bila bagian itu bergerak, beri nama simpul yang dikenali (`wheel_L`, `wheel_R`, `broom_arm`, `broom_flap`) dan gerakkan di `scene/Robot.tsx`.

**Periksa:** `cd web; npm test`. `scene/model.test.ts` gagal bila nama atau kotak bagian hilang dari `robot.glb`.

### 3.11 Menambah alat bantu atau skrip

1. Buat `server/tools/<nama>.py`. Mulai dengan docstring: tujuan, blok `Where it sits`, dan baris `Usage (from server/):`.
2. Pakai `argparse`. Bila dijalankan sebagai skrip, tambahkan `sys.path.insert(0, str(Path(__file__).resolve().parents[1]))`
   seperti `tools/fake_robot.py`.
3. Tulis tes di `server/tests/test_<nama>.py` untuk bagian yang murni (seperti `test_watch.py`).
4. Tambahkan baris di inventaris bagian 1.5 dan di README folder.

### 3.12 Menutup pekerjaan

Lakukan setelah fitur apa pun selesai.

1. Jalankan semua tes: `cd server; python -m unittest discover -s tests -t .`, lalu `cd web; npm test; npm run build`.
2. Periksa ukuran berkas dan fungsi (bagian 2.1).
3. Perbarui dokumen yang menyebut hal yang Anda ubah: README folder, `backend-api.md`, dan dokumen ini.
4. Tambahkan entri ke `docs/progress-log.md`.
5. Commit dengan satu baris perintah, lalu dorong.
