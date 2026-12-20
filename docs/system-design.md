# System design dan arsitektur

Dokumen ini menjelaskan bagaimana Ash Sweeper Bot dibangun: bagian-bagiannya, siapa memiliki data apa, bagaimana
pesan mengalir, dan apa yang terjadi saat sebuah bagian gagal. Isinya mengikuti kode pada commit yang memuatnya.

- **Cara memakai proyek:** [README.md](../README.md).
- **Alasan setiap pilihan, dengan sumber:** [architecture.md](architecture.md) (Inggris).
- **API dan tabel yang ada hari ini:** [backend-api.md](backend-api.md). **Rancangan server:** [backend-blueprint.md](backend-blueprint.md).

> **Nama berkas.** Dokumen ini diminta dengan nama `docs/ARCHITECTURE.md`. Windows tidak membedakan huruf besar
> dan kecil, jadi nama itu menimpa `docs/architecture.md`, yang memuat sumber dan rancangan tugas firmware. Karena itu
> dokumen ini bernama `system-design.md`.

**Status.** Robot belum dirakit dan firmware belum ditulis. Seluruh sisi PC berjalan: vision, server, misi, simulasi,
dan aplikasi web. Sebuah robot virtual memainkan peran robot lewat kontrak MQTT yang sama. Bagian yang masih rencana
diberi tanda **(rencana)**.

## Daftar isi

1. [Gambaran sistem](#1-gambaran-sistem)
2. [Diagram arsitektur](#2-diagram-arsitektur)
3. [Struktur folder dan tanggung jawab](#3-struktur-folder-dan-tanggung-jawab)
4. [State management dan dependency injection](#4-state-management-dan-dependency-injection)
5. [Model data](#5-model-data)
6. [Integrasi pihak ketiga](#6-integrasi-pihak-ketiga)
7. [Kegagalan, batas, dan keamanan](#7-kegagalan-batas-dan-keamanan)
8. [Rencana: server di AWS](#8-rencana-server-di-aws)
9. [Keputusan desain](#9-keputusan-desain)

## 1. Gambaran sistem

Lima aturan membentuk seluruh desain.

1. **PC adalah otak.** Hanya webcam di atas meja yang melihat seluruh meja, jadi deteksi, lokalisasi, dan
   perencanaan berjalan di PC. Robot menerima perintah pendek seperti "putar -27°, maju 15 cm".
2. **Keselamatan ada di firmware.** Saat koneksi putus atau sensor tepi menyala, robot berhenti sendiri. PC adalah
   kemudahan, bukan pengaman. **(rencana: firmware belum ditulis; robot virtual meniru perilaku ini.)**
3. **Satu pemilik perintah.** Hanya `Runner` (misi) yang mengirim perintah ke robot. Aplikasi web meminta server, tidak
   pernah broker atau robot, sehingga aturan keselamatan misi berlaku untuk setiap tombol.
4. **Kontrak tertulis.** Topik dan isi pesan MQTT didefinisikan satu kali di
   [contracts/asyncapi.yaml](../contracts/asyncapi.yaml). Server, simulator, dan firmware mengikutinya, dan sebuah tes
   memeriksa kecocokan kode dengan berkas itu.
5. **Simulasi memakai jalur yang sama.** Misi tidak punya kode simulasi. Ia menerima pengukuran dan pesan MQTT yang
   sama, baik dari robot asli maupun robot virtual.

## 2. Diagram arsitektur

### 2.1 Konteks sistem

```mermaid
flowchart LR
    subgraph Meja["Meja"]
        CAM["Webcam C615 1080p"]
        MARK["Marker ArUco ID 7"]
        ASH["Abu rokok"]
    end

    subgraph PC["PC: satu proses Python"]
        VIS["vision: kamera, YOLO, marker"]
        MIS["mission: Runner dan mesin status"]
        LINK["mqtt_link"]
        STORE["store: SQLite"]
        HUB["events: Hub"]
        API["api: REST dan WebSocket"]
        SIM["sim: robot virtual dan World"]
    end

    BROKER[("Mosquitto :1883")]
    ROBOT["Robot ESP32-S3 (rencana)"]
    WEB["Aplikasi web di browser"]

    CAM --> VIS
    MARK --> VIS
    ASH --> VIS
    VIS --> MIS
    MIS --> LINK
    LINK <--> BROKER
    BROKER <--> ROBOT
    BROKER <--> SIM
    MIS --> STORE
    LINK --> STORE
    MIS --> HUB
    LINK --> HUB
    HUB --> API
    STORE --> API
    API <--> WEB
    SIM -.-> VIS
```

Garis putus-putus berarti simulasi saja: `SimVision` membungkus vision dan menyembunyikan abu yang sudah disapu.

### 2.2 Modul server dan arah ketergantungan

Panah menunjukkan "memakai". Tidak ada panah ke atas: lapisan bawah tidak mengenal lapisan atas.

```mermaid
flowchart TB
    MAIN["main.py: create_app, titik penyusunan"]
    API["api/routes.py dan api/ws.py"]
    RUN["mission/runner.py: satu-satunya pengirim perintah"]
    MACH["mission/machine.py dan rules.py: murni"]
    LINK["mqtt_link.py"]
    VIS["vision/: camera, detect, localize, coverage, service"]
    SIMM["sim/: robot, world, vision"]
    STORE["store/db.py"]
    HUB["events.py"]
    CON["contracts.py"]
    CFG["config.py: Settings"]

    MAIN --> API
    MAIN --> RUN
    MAIN --> LINK
    MAIN --> SIMM
    API --> RUN
    API --> STORE
    API --> VIS
    RUN --> MACH
    RUN --> LINK
    RUN --> STORE
    RUN --> VIS
    LINK --> CON
    LINK --> STORE
    LINK --> HUB
    RUN --> HUB
    SIMM --> VIS
    SIMM --> MACH
    VIS --> MACH
    MACH --> CON
    MAIN --> CFG
```

`vision/coverage.py` memakai konstanta dari `mission/rules.py` (jari-jari sikat, jarak sapu). Berkas `rules.py` hanya
berisi konstanta, jadi tidak ada siklus impor.

### 2.3 Satu pekerjaan pembersihan

```mermaid
sequenceDiagram
    actor U as Pengguna
    participant W as Aplikasi web
    participant A as API
    participant R as Runner
    participant V as Vision
    participant L as Link dan broker
    participant B as Robot

    U->>W: tekan Clean now
    W->>A: POST /api/jobs
    A->>R: clean_now
    A-->>W: 202 diterima
    loop sampai meja bersih
        R->>V: ukur (thread pekerja)
        V-->>R: Observation, target dan titik sapu
        R->>L: cmd/goto atau cmd/sweep, QoS 1
        L->>B: perintah
        B-->>L: ack done, edge, blocked, timeout
        L-->>R: Acked
        R-->>W: lewat /ws: state, flow, observation
    end
    R->>A: EndJob done
    R-->>W: job selesai dengan ash_found, ash_left, sweeps
```

### 2.4 Mesin status misi

Mesin ini murni: `step(mission, event) → (mission, effects)`. Tidak ada I/O, jam, atau variabel global di dalamnya.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> LOCATING: CleanNow
    LOCATING --> DRIVING: target jauh, kirim goto
    LOCATING --> SWEEPING: target tercapai dan di depan, kirim sweep
    LOCATING --> PAUSED: marker hilang atau gambar bergerak
    PAUSED --> PAUSED: ukur ulang tiap 1 detik
    PAUSED --> DRIVING: pengukuran pulih
    PAUSED --> SWEEPING: pengukuran pulih
    DRIVING --> LOCATING: ack done
    DRIVING --> SWEEPING: ack done setelah gerakan kecil (2 cm atau kurang), tanpa mengukur lagi
    SWEEPING --> LOCATING: ack done
    LOCATING --> IDLE: tidak ada target, done
    PAUSED --> IDLE: lebih dari 30 detik, aborted
    DRIVING --> IDLE: ack edge, 2 gagal berturut-turut, atau tanpa ack 10 detik
    SWEEPING --> IDLE: ack edge, 2 gagal berturut-turut, atau tanpa ack 10 detik
    LOCATING --> IDLE: Stop atau batas langkah
```

## 3. Struktur folder dan tanggung jawab

### 3.1 Akar repositori

| Folder | Tanggung jawab |
|---|---|
| `contracts/` | `asyncapi.yaml`: kontrak MQTT, sumber kebenaran |
| `server/` | server PC: FastAPI, MQTT, SQLite, vision, misi, simulasi, alat bantu |
| `shared/` | paket `ashvision`: hitungan piksel murni yang dipakai server dan alat ML |
| `web/` | aplikasi web: React, TypeScript, Vite |
| `ml/` | satu folder per model AI, ditambah `ml/tools/` untuk alat bersama |
| `models/` | model 3D robot dan dunia, dibangun dengan skrip Blender menjadi `.glb` |
| `localization/` | marker ArUco dan papan catur siap cetak |
| `references/` | datasheet offline dan pinout |
| `docs/` | rencana, arsitektur, API, daftar belanja, catatan kemajuan |
| `firmware/` | **(rencana)** PlatformIO untuk robot; belum ada |

### 3.2 Server (`server/ashserver/`)

| Modul | Lapisan | Tanggung jawab | Tidak boleh |
|---|---|---|---|
| `config.py` | konfigurasi | `Settings`: dataclass tak berubah, dibaca dari variabel `ASH_*` sekali | dibaca modul lain lewat `os.environ` |
| `main.py` | penyusunan | `create_app(settings)`: membuat semua objek, menyambungkannya, mengatur siklus hidup | berisi logika bisnis |
| `contracts.py` | kontrak | nama topik dan model pesan (pydantic), cermin `asyncapi.yaml` | menerima pesan di luar kontrak |
| `mqtt_link.py` | I/O | satu-satunya sambungan ke broker; mengurai pesan robot, mengirim perintah, detak server | memutuskan perintah apa yang dikirim |
| `mission/machine.py`, `rules.py` | domain | mesin status murni dan angka keselamatan | I/O, jam, global |
| `mission/runner.py` | orkestrasi | satu task asyncio, satu antrean, satu pemilik status misi; menjalankan efek | dipanggil dari banyak thread |
| `vision/` | domain | kamera, YOLO, marker, koordinat meja, perencanaan cakupan, `VisionService.measure()` | mengirim perintah |
| `store/` | data | SQLite di balik satu kunci; satu pemilik riwayat | dipanggil langsung di event loop |
| `events.py` | siaran | `Hub`: setiap bagian melapor, tiap browser mendapat salinan | menunggu browser yang lambat |
| `api/` | antarmuka | REST dan `/ws`, pemeriksaan token | mengirim ke MQTT secara langsung |
| `sim/` | simulasi | `World` (pose, titik tersapu), `SimRobot` (klien MQTT sendiri), `SimVision` | dipakai tanpa `ASH_SIM=1` |
| `preflight.py` | alat | daftar periksa sebelum mulai | |
| `server/tools/` | alat | `calibrate.py`, `check_markers.py`, `fake_robot.py`, `watch.py` | |

### 3.3 Aplikasi web (`web/src/`)

| Folder | Tanggung jawab |
|---|---|
| `api/` | `client.ts` (REST), `useLive.ts` (satu koneksi `/ws` dan muat ulang REST), `types.ts` (cermin API) |
| `state/` | `live.ts` dan `scene.ts`: reducer murni; `outcome.ts`, `story.ts`, `format.ts`: kata-kata dan format |
| `pages/` | `Live`, `System` (How it works), `Records`, `Deck`: tiap halaman hanya menyusun komponen |
| `components/` | potongan tampilan: tombol misi, daftar pekerjaan, sensor, kesiapan |
| `ar/` | robot 3D di atas gambar webcam: proyeksi lensa (`projection.ts`), `ArScene`, `ArView` |
| `scene/` | dunia 3D di How it works: robot, meja, paket pesan, kartu penjelasan |
| `deck/` | isi slide (`slides.ts`, `fields.ts`), tipe, dan penggambar bukti (`Evidence.tsx`) |
| `demo/` | pemutar pekerjaan skrip untuk mode `?demo`, tanpa server |

Aturan ketergantungan: `pages → components, ar, scene → state → api/types`. Komponen hanya menggambar. Aturan
(apa yang diubah sebuah pesan, bagaimana pekerjaan dilacak) ada di `state/` dan diuji tanpa browser.

### 3.4 Alat ML (`ml/`)

| Bagian | Tanggung jawab |
|---|---|
| `ml/ash-webcam/` | model 1: menemukan abu di seluruh meja. `data/` (manifest, pembagian terkunci, label) ada di git; `model/` memuat bobot yang dipakai; `runs/` dan `processed/` tidak di git |
| `ml/ash-robotcam/` | model 2: memastikan titik sudah bersih. **(rencana)** |
| `ml/tools/dataset.py`, `dedupe.py` | daftar foto, penyaringan foto kembar, pembagian train/val/test per sesi |
| `ml/tools/train.py`, `prelabel.py`, `tune_conf.py`, `synth.py` | pelatihan, saran label, ambang keyakinan, foto sintetis |
| `ml/tools/annotator/`, `live_demo/` | aplikasi desktop PySide6: pelabelan dan uji webcam |
| `ml/tools/deck_figures.py` | membuat gambar untuk Deck dari berkas yang tidak ada di git |

Alur ML: foto mentah (di luar git) → hapus kembaran burst → beri label → `labels/*.txt` → latih → `model-ash-detector.pt`
→ `server/ashserver/vision/detect.py`. Pembagian data per **sesi**, bukan acak, supaya foto kembar tidak bocor ke set uji.

## 4. State management dan dependency injection

### 4.1 Prinsip: satu pemilik untuk setiap data

| Data | Pemilik | Cara orang lain membacanya |
|---|---|---|
| Status misi | `Runner` (satu task, satu antrean, tanpa kunci) | `runner.snapshot()` dan peristiwa `state` |
| Riwayat (robot, telemetri, pekerjaan, peringatan) | `Store` (SQLite, satu kunci, mode WAL) | fungsi `Store`, lewat `asyncio.to_thread` |
| Pose robot virtual dan titik tersapu | `World` (hanya diubah di event loop) | `snapshot()` dan peristiwa `world` |
| Status sambungan broker | `Link` (ditulis hanya oleh `run()`) | `/api/status` |
| Kamera dan model | `Vision` (`problem` berisi alasan bila mati) | `vision.reason` |
| Pengaturan | `Settings` (dataclass `frozen`) | diberikan, tidak dibaca dari global |
| Tampilan halaman | `reduce()` di `state/live.ts` | `LiveState` |

### 4.2 Pola pada server

| Pola | Di mana | Untuk apa |
|---|---|---|
| **Inti murni, cangkang imperatif** | `machine.step()` dan `Runner` | setiap aturan keselamatan menjadi tes biasa; I/O hanya ada di cangkang |
| **Aktor dengan antrean** | `Runner.queue` | tombol, ack, pengukuran, dan detik berjalan masuk ke satu antrean, jadi tidak ada balapan |
| **Status tak berubah** | `Mission`, `Settings`, `Observation`, `Target` (`frozen=True`) | satu perubahan menghasilkan objek baru; tidak ada perubahan setengah jalan |
| **Pengamat (observer)** | `Link.listeners`, `Hub.listen()` | `Link` memberi tahu `Runner`; `Hub` menyalin peristiwa ke tiap browser |
| **Kehilangan item lama** | `Hub.publish` | browser yang lambat kehilangan peristiwa lama; misi tidak pernah menunggu |
| **Satu thread untuk satu sumber daya** | `VisionService.worker` (satu thread) | satu panggilan model sekali waktu; event loop tidak menunggu kamera |
| **Kunci di data, bukan di logika** | `Store.lock` | satu koneksi dipakai banyak thread kerja |

### 4.3 Dependency injection

Tidak ada kerangka kerja DI. Objek dibuat satu kali di `create_app()` (titik penyusunan) dan diberikan lewat konstruktor.

```python
state.runner = Runner(state.store, state.hub, state.link, measure, photo)
state.link.listeners.append(state.runner.on_robot_message)
```

| Teknik | Contoh | Manfaat |
|---|---|---|
| Injeksi lewat konstruktor | `Runner(store, hub, link, measure, photo)`, `SimVision(base, world, hub)`, `Store(path)` | tes memasang pengganti sendiri |
| Injeksi **fungsi** | `measure` dan `photo` adalah coroutine yang diberikan ke `Runner` | mode simulasi hanya mengganti `measure` dengan `SimVision`; misi tidak berubah |
| Objek `Settings` | `Settings.from_env()` dibuat satu kali, lalu diberikan | tidak ada modul yang membaca lingkungan sendiri |
| `app.state` sebagai wadah | `request.app.state.store` di rute | satu tempat untuk layanan yang hidup selama aplikasi |
| `Depends(require_token)` | `router = APIRouter(prefix="/api", dependencies=[...])` | pemeriksaan token di satu tempat untuk semua rute |
| Siklus hidup (`lifespan`) | memulai vision di luar event loop, lalu task MQTT, misi, dan robot virtual; membatalkannya saat berhenti | urutan mulai dan berhenti tertulis di satu fungsi |
| Doubles untuk tes | `Store(":memory:")`, `FakeLink`, `StillCamera`, `FakeDetector` | 98 tes server berjalan tanpa broker, webcam, atau robot |

Dua catatan desain. `Store` dibuka di `create_app()` dan bukan di `lifespan`, supaya tes dapat membangun aplikasi tanpa
broker. Mode simulasi tidak menambah cabang di misi: `main.py` memilih `SimVision` atau `VisionService` di
fungsi `measure`.

### 4.4 State management di aplikasi web

```mermaid
flowchart LR
    REST["REST: status, jobs, alerts, telemetry"] --> HOOK["useLive.ts"]
    WS["WebSocket /ws"] --> HOOK
    DEMO["demo/player.ts"] -.->|"?demo"| HOOK
    HOOK -->|"dispatch(Action)"| RED["reduce() di state/live.ts: murni"]
    RED --> SC["applyScene() di state/scene.ts"]
    SC --> STATE["LiveState"]
    STATE --> PAGES["pages: Live, System, Records"]
    PAGES --> COMP["components, ar, scene"]
```

- **Satu koneksi, satu reducer.** `App.tsx` memanggil `useLive()` sekali dan memberikan `LiveState` lewat props, jadi
  berpindah halaman tidak menyambung ulang. Tidak ada React context dan tidak ada pustaka state.
- **Reducer murni.** `reduce(state, action)` tidak membaca jam; waktu kedatangan diberikan lewat `action.at`. Karena itu
  `live.test.ts` berjalan tanpa server atau browser.
- **Sambung ulang.** Soket mencoba lagi dengan jeda 1, 2, 5, lalu 10 detik. Setiap sambungan baru memuat ulang data REST,
  jadi halaman yang dibuka di tengah pekerjaan langsung benar. Status dibaca setiap 5 detik karena kesehatan broker dan
  vision bukan peristiwa `/ws`.
- **Mode demo** menukar sumber data (`playDemo`), bukan reducer. Halaman tidak tahu bedanya.
- **Router.** Halaman disimpan di `location.hash` (`#live`, `#deck/4`); halaman yang membawa three.js dimuat malas.
- Deck tidak memakai `LiveState`: isinya statis (`deck/slides.ts`) dan nomor slide ada di URL.

## 5. Model data

### 5.1 Basis data SQLite (`server/data/ashserver.db`)

Skema ada di [server/ashserver/store/schema.sql](../server/ashserver/store/schema.sql). Berkas dibuat saat server mulai,
dengan `CREATE TABLE IF NOT EXISTS`, jadi aman dijalankan ulang. Kolom yang ditambahkan kemudian ditambahkan ke basis
data lama oleh `JOB_RESULT_COLUMNS` di `db.py`.

```mermaid
erDiagram
    robots ||--o{ telemetry : "mengirim"
    robots ||--o{ cleaning_jobs : "menjalankan"
    cleaning_jobs ||--o{ job_events : "punya linimasa"

    robots {
        text id PK "dari topik ashbot/{id}"
        int online "0 atau 1, dari online dan last will"
        text state "state terakhir"
        text ip
        text fw
        real last_seen "jam server, detik unix"
    }
    telemetry {
        text robot_id FK
        real ts "waktu terima di server"
        real battery_v
        real temp_c
        real humidity
        int gas_raw
    }
    cleaning_jobs {
        int id PK
        text robot_id
        text trigger "manual"
        real started
        real ended "NULL selama berjalan"
        text result "done, aborted, stopped"
        text reason
        int ash_found "jumlah bercak pada pengukuran pertama"
        int ash_left "jumlah bercak pada pengukuran terakhir"
        int sweeps "perintah sapu yang dikirim"
        blob photo "JPEG gambar sebelum, bercak diberi garis"
    }
    job_events {
        int job_id FK
        real ts
        text from_state
        text to_state
        text reason
    }
    alerts {
        int id PK
        real ts
        text text "pekerjaan yang tidak berakhir done"
    }
```

Catatan: `alerts` tidak punya kunci asing; ia berisi teks bebas. `cleaning_jobs.robot_id` tidak dibatasi kunci asing.

| Aturan | Isi |
|---|---|
| Jam | `ts` adalah jam server, karena robot tidak punya jam yang disinkronkan |
| Pekerjaan menggantung | saat start, pekerjaan tanpa `ended` ditutup sebagai `aborted: server restarted mid-job` |
| Indeks | `telemetry (robot_id, ts)` dan `job_events (job_id, ts)` |
| Retensi | telemetri dan foto disimpan terus (sekitar 50 kB per pekerjaan). Pemangkasan belum ada |
| Akses | selalu lewat `asyncio.to_thread`; satu koneksi, satu kunci, mode WAL |

Tabel `detections` dan `desk_cells` ada di rancangan ([backend-blueprint.md](backend-blueprint.md), bagian 7) tetapi belum dibuat.

### 5.2 Pesan MQTT (kontrak)

Awalan topik: `ashbot/{id}/...`. Robot id harus cocok dengan `^[a-z0-9-]{1,32}$`; `server` dicadangkan.

| Topik (akhiran) | Arah | Isi | Catatan |
|---|---|---|---|
| `telemetry` | robot → server | `battery_v`, `temp_c`, `humidity`, `gas_raw` | disimpan di tabel `telemetry` |
| `state` | robot → server | `state`: IDLE, TURNING, DRIVING, SWEEPING, DONE, ERROR | |
| `online` | robot → server | `online`, `ip`, `fw` | juga dikirim broker sebagai last will |
| `event` | robot → server | `type`: edge, lifted, tipped; `sensor` | misi membatalkan pekerjaan |
| `ack` | robot → server | `cmd_id`, `result`: done, edge, blocked, timeout | menjawab satu perintah |
| `cmd/goto` | server → robot | `cmd_id`, `turn_deg` (−180 sampai 180), `dist_cm` (0 sampai 15) | `turn_deg > 0` berarti kiri; `dist_cm = 0` berarti putar di tempat |
| `cmd/sweep` | server → robot | `cmd_id` | |
| `cmd/stop` | server → robot | `cmd_id`, `reason` | dikirim juga saat tidak ada pekerjaan |
| `ashbot/server/heartbeat` | server → robot | `ts`, tiap 1 detik | robot berhenti setelah 3 detik tanpa detak |
| `ashbot/server/online` | server → robot | `online` | retained dan last will |

Pesan yang tidak sesuai kontrak dicatat dan dibuang. Bidang yang tidak dikenal diabaikan (`extra="ignore"`), jadi firmware
yang lebih baru tidak merusak server yang lebih lama. `cmd_id` memakai jam server dalam milidetik.

### 5.3 Model dalam memori

| Model | Bidang utama | Dibuat oleh |
|---|---|---|
| `Observation` | `ts`, `still`, `marker_seen`, `targets`, `patches_px`, `reason` | `VisionService.observe` |
| `Target` | `forward_cm`, `left_cm`, `turn_deg`, `dist_cm`, `conf`, `cover` | `vision/coverage.plan_target` |
| `Mission` | `phase`, `cmd_id`, `sent_at`, `paused_since`, `steps`, `failures`, `reason` | `machine.step` |
| `World` | `x`, `y`, `heading`, `swept` | simulasi |
| `Settings` | semua variabel `ASH_*` | `Settings.from_env` |

Satu bercak abu menjadi **satu** `Target` yang menunjuk titik sapu terdekat dan membawa semua titik sapu yang tersisa
dalam `cover`. Jumlah "bercak ditemukan" dan "bercak tersisa" tetap menghitung bercak, bukan titik.

### 5.4 Data pelatihan dan kalibrasi

| Berkas | Isi |
|---|---|
| `ml/<model>/data/manifest.csv` | `file, view, group, burst_of, keep`: foto yang dipakai dan kelompok sesinya |
| `ml/<model>/data/split.csv` | `group, split`: pembagian train, val, test yang terkunci |
| `labels/*.txt` | format YOLO segmentasi: `kelas x1 y1 x2 y2 ...`, 0 sampai 1; file kosong berarti meja bersih |
| `server/calibration/c615-1080p.json` | `camera_matrix`, `dist_coeffs`, `image_size`, `rms_px`, `photo_errors_px` |
| `web/src/deck/training.json` | nilai val per epoch untuk grafik Deck (dibuat `deck_figures.py`) |

### 5.5 Kerangka koordinat

| Kerangka | Asal dan arah | Dipakai di |
|---|---|---|
| Piksel | gambar webcam 1920×1080 | detektor |
| Marker | x ke kanan marker, y ke depan robot, z ke atas | `localize.py` (solvePnP) |
| Robot | maju dan kiri dalam cm, dari pusat putar | `Target`, perintah `goto` |
| Meja (simulasi) | sama dengan kerangka marker saat robot mulai; marker tidak bergerak | `World`, peta, AR |

Marker terletak datar, sehingga meja adalah bidang marker yang digeser turun setinggi atap robot. Sebuah piksel adalah sinar
dari kamera; titik meja adalah tempat sinar itu memotong bidang.

## 6. Integrasi pihak ketiga

Saat berjalan, sistem **tidak memanggil layanan cloud atau API luar**. Semuanya berjalan di PC dan jaringan lokal.

| Pihak ketiga | Dipakai untuk | Di mana | Bila gagal |
|---|---|---|---|
| **Mosquitto** (broker MQTT, port 1883) | pesan server ⇄ robot, last will, detak | `mqtt_link.py` lewat `aiomqtt`; robot virtual juga | server mencoba lagi (jeda 1, 2, 5, 10 detik); perintah gagal dengan `ConnectionError`; ack habis waktu menghentikan pekerjaan |
| **Ultralytics YOLO11** (membawa torch) | deteksi dan segmentasi abu; pelatihan | `vision/detect.py`, `ml/tools/train.py` | server hidup tanpa vision; `/api/status` menyebut alasannya |
| **OpenCV** | ArUco (`DICT_4X4_50`), `solvePnP`, kalibrasi, `undistortPoints`, gambar | `vision/localize.py`, `coverage.py`, `tools/calibrate.py` | tanpa marker, misi berhenti sementara |
| **DirectShow dan `pygrabber`** | memilih webcam lewat nama (Windows) | `vision/camera.py` | `CameraError`, vision mati; server tetap jalan |
| **FastAPI, uvicorn, Starlette** | REST, `/ws`, menyajikan `web/dist` | `main.py`, `api/` | |
| **SQLite** (bawaan Python) | riwayat | `store/db.py` | |
| **pydantic** | validasi pesan MQTT | `contracts.py` | pesan dibuang |
| **React, three.js, drei, react-three-fiber, Vite** | aplikasi web dan 3D | `web/` | |
| **Blender** | membangun `robot.glb` dan `world.glb` dari skrip | `models/` (hanya saat membangun ulang) | berkas `.glb` sudah ada di git |
| **PySide6** | aplikasi anotasi dan live demo | `ml/tools/` | |
| **AsyncAPI** | format kontrak (dokumen, bukan kode berjalan) | `contracts/asyncapi.yaml` | |
| **Fontshare (Supreme), Google Fonts (Martian Mono)** | huruf, disalin ke `web/public/fonts` | `web/src/styles.css` | tidak ada panggilan jaringan saat berjalan |
| **GitHub** | repositori, termasuk bobot model 6 MB | seluruh proyek | |
| **Google Drive** | tempat mengunduh dataset foto (zip) | di luar kode | |
| **AWS** | **(rencana)** server di cloud | bagian 8 | |

Tidak ada layanan identitas pihak ketiga. Akses dilindungi satu token (`ASH_API_TOKEN`).

## 7. Kegagalan, batas, dan keamanan

### 7.1 Apa yang terjadi saat sebuah bagian gagal

| Kegagalan | Jawaban sistem | Di mana |
|---|---|---|
| Broker putus | `Link` mencoba lagi dengan jeda naik; perintah gagal cepat; tanpa ack, pekerjaan dihentikan dan dibatalkan | `mqtt_link.py`, `machine._tick` |
| Robot putus tiba-tiba | broker mengirim last will `online:false`; misi membatalkan pekerjaan | `mqtt_link.py`, `machine` |
| Tidak ada ack dalam 10 detik | kirim `stop`, batalkan | `rules.ACK_TIMEOUT_S` |
| Marker hilang atau gambar bergerak | misi berhenti sementara, ukur ulang tiap detik; setelah 30 detik batalkan | `rules.PAUSE_LIMIT_S` |
| Dua langkah gagal berturut-turut | batalkan pekerjaan | `rules.MAX_FAILURES` |
| Robot menemukan tepi | `edge` membatalkan pekerjaan; robot berhenti sendiri **(rencana: firmware)** | `machine._acked` |
| Pekerjaan memerlukan lebih dari 200 perintah | batalkan | `rules.MAX_STEPS` |
| Model atau kamera macet | pengukuran melewati 10 detik; pekerjaan berhenti sementara, bukan server mati | `runner.MEASURE_TIMEOUT_S` |
| Server mati di tengah pekerjaan | robot berhenti sendiri tanpa detak (robot virtual sudah begitu; firmware **(rencana)**); saat mulai lagi pekerjaan menggantung ditutup | `Store.__init__` |
| Perintah `stop` gagal terkirim | disimpan dan dikirim ulang tiap detik sampai broker menerimanya | `runner.unsent_stop` |
| Browser lambat | peristiwa lama dibuang; misi tidak menunggu | `Hub.publish` |
| Basis data terkunci | kesalahan dicatat dan misi lanjut, supaya `stop` tetap bisa dikirim; pada jalur MQTT pesan tetap diteruskan ke misi | `runner._safely`, `mqtt_link.apply_message` |

### 7.2 Batas desain hari ini

- **Satu robot aktif, satu webcam, satu proses.** `robot_id` ada di setiap topik, tetapi misi menjalankan satu pekerjaan sekali waktu.
- **Satu thread untuk model.** Satu pengukuran memakan sekitar 1 detik; waktu itu tidak bisa dibagi.
- **Robot tidak bisa mundur.** Abu yang lebih dekat dari 7 cm dari pusat putar tidak bisa disapu; pekerjaan berikutnya menemukannya lagi.
- **Pekerjaan pada bercak besar lama.** Sekitar 50 sapuan untuk dua bercak besar; angka waktu nyata belum diukur.
- **Simulasi bukan kenyataan.** Abu asli tetap di meja; sapuan dianggap bersih secara virtual.

### 7.3 Keamanan

| Hal | Keadaan |
|---|---|
| Alamat API | `127.0.0.1` secara bawaan; alamat LAN hanya setelah token diisi |
| Token | `Authorization: Bearer`, dibandingkan dengan `secrets.compare_digest`; `/ws` memakai `?token=` |
| Broker | tanpa otentikasi dan tanpa TLS; hanya untuk jaringan lokal **(rencana: TLS dan akun per klien)** |
| Pesan | tervalidasi pydantic; topik robot harus cocok pola |
| Rahasia | tidak ada di git; token dibaca dari lingkungan |
| Fisik | robot hanya menyapu abu dingin; sel litium dekat bara berisiko kebakaran |

## 8. Rencana: server di AWS

Belum dibangun. Dokumen ini hanya mencatat bentuk yang diharapkan dan yang harus berubah.

```mermaid
flowchart LR
    subgraph Meja["Di meja: jaringan rumah"]
        CAM["Webcam"] --> EDGE["Vision lokal: YOLO dan marker"]
        ROBOT["Robot ESP32-S3"]
    end
    subgraph AWS["AWS: satu instance kecil"]
        SRV["Server: FastAPI, misi, SQLite"]
        MQ[("Mosquitto TLS :8883")]
    end
    BROWSER["Browser"]

    EDGE -->|"pengukuran saja, sekitar ratusan byte"| SRV
    SRV <--> MQ
    MQ <-->|"MQTT over TLS"| ROBOT
    BROWSER <-->|"HTTPS dan WSS"| SRV
```

| Perubahan | Alasan |
|---|---|
| Vision tetap di dekat webcam | mengirim video 1080p ke cloud memakan unggahan dan jeda; kirim hanya pengukuran |
| Mosquitto memakai TLS (8883) dan akun per klien | port 1883 adalah teks biasa |
| API di balik HTTPS dan WSS, token wajib | `ASH_API_TOKEN` sudah ada; sekarang jadi keharusan |
| Mulai dengan satu instance kecil | SQLite cukup sampai lebih dari satu robot menulis |
| Pisahkan `measure` dari server | titik injeksi sudah ada: `Runner` menerima `measure` sebagai fungsi, jadi pengukuran jarak jauh cukup menggantinya |

## 9. Keputusan desain

| Keputusan | Dipilih | Ditolak | Alasan singkat |
|---|---|---|---|
| Letak otak | PC memutuskan, robot menjalankan | AI di ESP32-S3; ROS 2 dengan micro-ROS | hanya webcam melihat seluruh meja; ROS 2 terlalu berat untuk proyek IoT pertama |
| Bentuk server | monolit modular, satu proses | layanan mikro dan Docker | satu orang, satu PC; pecah hanya bila ada bagian yang memerlukannya |
| Inti misi | fungsi murni `step()` | logika di dalam handler | setiap aturan keselamatan menjadi tes biasa |
| Pesan | MQTT dengan kontrak AsyncAPI | HTTP ke robot | tiap bagian bisa diuji sendiri; robot boleh tidur; last will memberi tahu bila robot mati |
| Perintah dari web | lewat server dan misi | web langsung ke broker | aturan keselamatan berlaku untuk setiap tombol |
| Lokalisasi | marker ArUco dan `solvePnP` | kamera tetap dengan ukuran diukur | tidak perlu kalibrasi ulang saat webcam digeser |
| Jangkauan sapuan | seluruh garis tepi bercak, titik demi titik | hanya titik tengah | sapuan di tengah menyisakan tepi bercak |
| Basis data | SQLite, mode WAL | PostgreSQL | volume sangat kecil; satu berkas |
| State web | reducer murni dan satu koneksi | pustaka state, banyak koneksi | aturan dapat diuji tanpa browser |
| Mengapa AI, bukan hanya sensor | kamera dan YOLO | sensor seperti robot penyedot debu | bukan praktik terbaik untuk tugas ini; dipilih untuk belajar AI, IoT, backend, frontend, dan cloud dalam satu proyek |

## Cara memeriksa dokumen ini

| Klaim | Perintah |
|---|---|
| Tes server lulus | `cd server; python -m unittest discover -s tests -t .` |
| Tes web dan tipe lulus | `cd web; npm test; npm run build` |
| Kontrak cocok dengan kode | `cd server; python -m unittest tests.test_contracts` |
| Skema basis data | `server/ashserver/store/schema.sql` |
| Variabel pengaturan | `server/ashserver/config.py` |
| Peristiwa `/ws` dan rute REST | [backend-api.md](backend-api.md) |
