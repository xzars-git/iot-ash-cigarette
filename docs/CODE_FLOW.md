# Alur kode: dari perintah start sampai data tersimpan

Dokumen ini menelusuri jalur eksekusi nyata di repo Ash Sweeper Bot. Ia melengkapi, bukan mengulang, dua dokumen yang sudah ada:

- [docs/system-design.md](system-design.md): arsitektur, lapisan, model data, DI.
- [docs/backend-api.md](backend-api.md): daftar endpoint, topik MQTT, event `/ws`.

Baca dua dokumen itu dulu bila Anda belum tahu istilahnya. Dokumen ini menjawab satu pertanyaan: "kalau saya menekan tombol ini atau menjalankan perintah ini, fungsi mana yang dipanggil, dalam urutan apa, dan data apa yang berpindah?"

## 0. Cara membaca dokumen ini

- Referensi ditulis `path:fungsi`. Path relatif terhadap akar repo, kecuali awalan `server/ashserver/` yang disingkat `ashserver/`.
- Angka (misalnya `REACH_CM = 12.5`) dibaca dari kode. Angka turunan (misalnya jarak antar titik sapu 5,4 cm) dihitung dari rumus di `ashserver/mission/rules.py` dan ditandai "hasil hitung".
- Bagian yang masih rencana, bukan kode, ditandai **[rencana]**. Dari kode yang dibaca: firmware robot belum ada di repo (kontraknya ada di `contracts/asyncapi.yaml`), server belum jalan di AWS, dan model `ml/ash-robotcam/` tidak dipakai server. Server memuat `Settings.weights` = `ml/ash-webcam/model/model-ash-detector.pt`.
- Ada tiga proses yang berbicara lewat broker MQTT (Mosquitto): server, robot (di simulasi: `sim/robot.py`), dan peramban. Peramban tidak pernah bicara MQTT. Ia memakai REST dan `/ws`.
- Satu aturan memandu semua alur misi: **hanya `mission/machine.py` yang memutuskan mengirim perintah ke robot**. Tombol di web tidak pernah menyentuh MQTT secara langsung.

Peta modul yang dilalui alur utama:

```
web (React) ──REST/ws──▶ api/routes.py, api/ws.py ──▶ mission/runner.py ──▶ mission/machine.py (murni)
                                                          │  efek: Measure / Send / BeginJob / EndJob
                              vision/service.py ◀─────────┤  Send ──▶ mqtt_link.Link ──▶ Mosquitto ──▶ robot
                              store/db.py (SQLite) ◀──────┘  robot ──▶ Mosquitto ──▶ mqtt_link.run ──▶ Store + Hub + Runner
```

---

## 1. Titik masuk: apa yang terjadi saat tiap bagian pertama kali dijalankan

### 1.1 `python -m ashserver` (jalankan dari `server/`)

Ini titik masuk utama. Urutannya:

1. `ashserver/__main__.py:main` memasang logging, lalu di Windows memilih `WindowsSelectorEventLoopPolicy`. Alasannya (komentar di file): klien MQTT (paho di bawah aiomqtt) butuh selector loop, sedangkan uvicorn memakai proactor loop. Karena itu uvicorn dijalankan sebagai `uvicorn.Server(...).serve()` di dalam loop kita, bukan lewat perintah `uvicorn`.
2. `ashserver/config.py:Settings.from_env` membaca semua variabel `ASH_<NAMA_FIELD>` (contoh `ASH_VISION=1`, `ASH_SIM=1`, `ASH_BROKER_HOST`). Nilai di-`strip()` dan dikonversi ke tipe field. Default aman: `vision=False`, `sim=False`, `http_host=127.0.0.1`, `api_token=""` (tanpa cek token).
3. `ashserver/main.py:create_app(settings)` membangun semuanya secara sinkron, **sebelum** loop menerima permintaan:
   - `Store(settings.db_path)` (`ashserver/store/db.py:Store.__init__`): membuat folder, membuka SQLite (mode WAL), menjalankan `schema.sql`, menambah kolom hasil job di DB lama, lalu menutup job yang menggantung (lihat 4.5).
   - `Hub()` (`ashserver/events.py`), `Vision()` (belum jalan; `problem = "off (start the server with ASH_VISION=1)"`), `World()` (simulasi), `mqtt_link.Link(hub)`.
   - `Runner(store, hub, link, measure, photo)` (`ashserver/mission/runner.py`). `measure` adalah closure di `main.py`: `(state.sim_vision or state.vision.service).measure_async()`. `photo` memanggil `state.vision.frame_jpeg(640)` di thread.
   - `state.link.listeners.append(state.runner.on_robot_message)`: inilah satu-satunya kabel dari pesan robot ke misi.
   - Router `/api` (`api/routes.py`) dan `/ws` (`api/ws.py`) dipasang. Bila folder `web/dist` ada, `StaticFiles` di-mount di `/` paling akhir, jadi `/api` dan `/ws` selalu menang. Bila tidak ada, server log "API only".
4. uvicorn memulai server. FastAPI menjalankan **lifespan** di `main.py:create_app.lifespan` (diagram di 3.3):
   - Jika `settings.vision or settings.sim`: `await asyncio.to_thread(state.vision.start, settings)`. Ini blocking (cek kamera sekitar 1 detik, muat model beberapa detik), jadi dijalankan di thread. `Vision.start` (`vision/__init__.py`) tidak pernah melempar untuk kesalahan kamera/berkas; ia menyimpannya di `Vision.problem` (lihat 4.1).
   - Task latar dibuat: `mqtt_link.run(...)` dan `state.runner.run()`.
   - Jika `settings.sim`: `SimVision(state.vision.service, state.world, state.hub)` dibuat, dan task `sim_robot.run(settings, SimRobot(...))` ditambahkan.
   - `yield` (server siap melayani). Saat shutdown: semua task di-`cancel()` dan ditunggu (`CancelledError` diabaikan), `vision.stop` di thread, lalu `store.close()`.
5. Di log Anda akan melihat `vision on: camera ...` dan `connected to broker ...`. Dua baris itu tanda siap.

Mengapa `Store` dibuka di `create_app`, bukan di lifespan: `TestClient` hanya menjalankan lifespan di dalam blok `with`, jadi tes API bisa jalan tanpa broker (komentar di `main.py`).

### 1.2 `python -m ashserver.vision` dan `--probe` (dari `server/`)

Semuanya di `ashserver/vision/__main__.py:main`. Settings sama dengan server, jadi apa yang jalan di sini jalan di server.

| Perintah | Alur |
|---|---|
| `--probe` | `Calibration.load` (ambil `image_size`) → `probe`: `camera.camera_names()` (pygrabber, urutan DirectShow) → cetak daftar → `pick_number` bertanya sampai jawaban valid → `camera.try_camera(index, size)` (buka, cek, lepas) → cetak mode video tiap resep MJPEG yang dicoba dan perintah `$env:ASH_CAMERA_NAME = '...'`. Tanpa pygrabber: `SystemExit` dengan instruksi, tanpa traceback. |
| tanpa argumen | `Vision().start(settings)`; jika `vision.reason` tidak kosong, `SystemExit("vision cannot start: ...")`. Jika baik: satu `vision.service.measure()` live, cetak lewat `describe`, lalu `vision.stop()`. |
| `--photo X.jpg` | `cv2.imread` → `VisionService.from_settings(settings, calibration)` (tanpa kamera, `newest=None`) → `service.observe(frame, frame)` (satu foto dianggap diam). |

Catatan: pada `--photo`, ukuran foto harus sama dengan kalibrasi. Bila beda, `Calibration.check` melempar `ValueError` dan CLI tidak menangkapnya (traceback muncul).

### 1.3 `python -m ashserver.preflight` (dari `server/`)

`ashserver/preflight.py`, blok `__main__`: `Settings.from_env` → `run(settings)` → `report(checks)`.

Urutan cek (urutan ini mengikuti ketergantungan perbaikan):

1. `check_packages`: `importlib.util.find_spec` untuk `ashvision`, `fastapi`, `websockets`, `aiomqtt`, `ultralytics` (+ `pygrabber` di Windows). Perintah pip yang hilang dicetak satu kali.
2. `check_file` untuk model (`settings.weights`) dan kalibrasi (`settings.calibration`).
3. `check_broker`: `socket.create_connection(host, port, timeout=1)`.
4. `check_camera`: hanya bila paket dan kalibrasi lolos (butuh `cv2` dan pygrabber). Memakai `pick_index` dan `try_camera` yang sama dengan server.

Tiap baris `OK` atau `FIX` + langkah perbaikan. Bila semua lolos, `START_STEPS` dicetak (cara menyalakan simulasi). Skrip hanya mencetak; ia tidak memanggil `sys.exit`, jadi tidak ada kode keluar khusus untuk skrip lain.

### 1.4 `server/tools/fake_robot.py` dan `tools.watch`

**`python tools/fake_robot.py [--id fake-1] [--every 2] [--host ...]`**:

1. Menambah `server/` ke `sys.path` supaya bisa `import ashserver.contracts` dan `ashserver.sim.robot.FakeSensors`.
2. Memasang handler SIGINT `power_loss` yang memanggil `os._exit(1)`. Keluar tanpa DISCONNECT MQTT membuat broker menerbitkan *last will* (`online=false`). Ini sengaja: tes "robot kehilangan daya".
3. `main`: konek dengan will, terbitkan `online` dan `state=IDLE` (keduanya retained), subscribe hanya ke `ashbot/server/heartbeat`.
4. Dua coroutine: `send_telemetry` (QoS 0, setiap `--every` detik) dan `watch_heartbeat` (cetak `FAILSAFE` bila tidak ada heartbeat 3 detik).

Fake robot **tidak** subscribe ke `cmd/*` dan tidak mengirim `ack`. Jadi ia cukup untuk menguji telemetri, status online, dan failsafe, tetapi tidak untuk menjalankan job. Untuk job, pakai simulasi (`ASH_SIM=1`).

**`python -m tools.watch [--clean] [--url ...] [--token ...]`** (`server/tools/watch.py`):

1. `watch()` membuka `ws://.../ws` (token di `?token=`), mencetak `hello`.
2. Dengan `--clean`: `httpx.post(.../api/jobs)` dan mencetak "accepted" atau `detail` dari 409.
3. Loop `async for raw in socket` → `story(event)` → satu kalimat per event. `pose` (10 per detik) dan telemetri dibuang. Kata-katanya sama dengan `web/src/state/story.ts`.
4. `OSError` (server mati) diubah menjadi pesan cara menyalakan server.

Alat lain di `server/tools/`: `calibrate.py` (foto papan catur → `server/calibration/<nama>.json`) dan `check_markers.py` (seberapa akurat pose marker). Keduanya offline, tidak ikut alur runtime.

### 1.5 Aplikasi web

1. `web/index.html` memuat `<script type="module" src="/src/main.tsx">` ke `<div id="root">`.
2. `web/src/main.tsx` memasang `<App />` dalam `StrictMode` dan `styles.css`.
3. `web/src/App.tsx:App`:
   - Memanggil `useLive()` **sekali**. Pindah halaman tidak membuat koneksi baru.
   - Halaman diambil dari hash URL (`#live`, `#system`, `#records`, `#deck`; `#deck/4` menyimpan nomor slide). Tidak dikenal → `live`.
   - `Live`, `System`, `Deck` dimuat malas (`React.lazy`) karena membawa three.js. `Records` impor biasa.
4. `web/src/api/useLive.ts:useLive` (efek saat mount):
   - `isDemo()` (ada `?demo` di URL)? Maka `return playDemo(dispatch)` dan tidak ada jaringan sama sekali (lihat 2.7 dan 4.9).
   - Jika tidak: `refresh()` langsung (REST: `getStatus`, `getJobs`, `getAlerts`, lalu `getTelemetry` 600 detik terakhir), `connect()` membuka WebSocket, dan `setInterval` memanggil `getStatus` setiap 5 detik.
   - `onopen` → `connection: true` + `refresh()` lagi. `onmessage` → `dispatch({kind:"event", ...})`.
5. Semua data masuk ke reducer murni `web/src/state/live.ts:reduce`. Komponen hanya menggambar `LiveState`.
6. Dev: `npm run dev` (Vite port 5173) meneruskan `/api` dan `/ws` ke `127.0.0.1:8000` (`web/vite.config.ts`). Produksi: `npm run build` (`tsc --noEmit && vite build`), lalu FastAPI menyajikan `web/dist`.

### 1.6 Alat ML (singkat)

Dari `ml/tools/` (detail di `ml/tools/README.md`, bukan bagian alur server):

- `python -m annotator`: aplikasi pelabelan (PySide6).
- `python train.py ash-webcam [--weights ...] [--epochs 200] [--imgsz 1280]`: membangun dataset dengan split terkunci (`dataset.py`), melatih YOLO, menilai di set tes.
- `python -m live_demo ash-webcam --weights ...`: demo kamera langsung untuk mengambil foto dan merekam laporan.

Server memakai bobot hasil latih (`Settings.weights`) dan paket `shared/ashvision` (`change_fraction`, `small_gray`, `patches_from_result`, `is_almost_black`) yang dipakai bersama.

---

## 2. Aliran data tiap fitur inti

### 2.1 "Clean now": dari tombol sampai tersimpan

Pemain: `web/src/components/MissionControl.tsx`, `api/client.ts`, `ashserver/api/routes.py`, `mission/runner.py`, `mission/machine.py`, `mission/rules.py`, `vision/*`, `mqtt_link.py`, `store/db.py`.

**A. Memulai job**

1. Tombol "Clean now" (hanya tampil saat `mission.phase` IDLE) memanggil `send(cleanNow)` di `MissionControl.tsx`. Tombol mati saat `busy` atau `!state.connected`.
2. `api/client.ts:cleanNow` → `send("POST", "/api/jobs")` → `fetch` dengan header `Authorization: Bearer <token>` bila ada token (`apiToken()`).
3. `api/routes.py:clean_now` (`POST /api/jobs`, status 202). Cek berurutan, tiap kegagalan 409 dengan alasan:
   1. `state.vision.reason` tidak kosong → `vision not ready: <alasan>`.
   2. `not state.link.connected` → `broker not connected`.
   3. `state.runner.mission.phase != "IDLE"` → `a job is already running`.
   4. `online_robot(state)` (`store.robots()` di thread, robot online pertama) → bila kosong `no robot online`.
4. `Runner.clean_now(robot_id)`: set `self.robot_id` (bila IDLE), `queue.put_nowait(CleanNow(time.time()))`. Route langsung mengembalikan `{"accepted": true}`; job berjalan di latar.
5. `Runner.run` mengambil event dari queue dan memanggil `Runner.handle`.

**B. Satu putaran mesin**

6. `Runner.handle` memanggil `machine.step(before, event)` (murni, tanpa I/O). Untuk `CleanNow`, `_clean_now` mengembalikan `Mission(phase="LOCATING", reason="clean now")` dan efek `[BeginJob(), Measure()]`.
7. Efek dijalankan berurutan lewat `_safely(_carry_out(...))`:
   - `BeginJob`: reset hitungan hasil (`ash_found`, `ash_left`, `sweeps`, `has_photo`), `store.start_job` di thread (INSERT `cleaning_jobs`) → `self.job_id`, `hub.publish("job", id, robot, result=None)`.
   - `Measure`: `asyncio.create_task(self._measure(delay_s))`, disimpan di `self.measuring` supaya tidak dibuang oleh GC.
8. Setelah efek, bila misi berubah (`self.mission is not before`), `_record(before)` menulis `job_events` (`store.add_job_event`: dari fase, ke fase, alasan) dan menerbitkan event `state` ke Hub.

**C. Mengukur**

9. `Runner._measure`: tidur `delay_s`, `hub.flow("mission","vision","measure")`, lalu `asyncio.wait_for(self.measure(), MEASURE_TIMEOUT_S=10)`.
10. `measure()` (closure `main.py`) → `VisionService.measure_async` (atau `SimVision.measure_async` di simulasi, lihat 2.5) → `run_in_executor(self.worker, self.measure)`. Worker thread **tunggal** (`ThreadPoolExecutor(max_workers=1)`): satu panggilan model sekali waktu, dan event loop tidak menunggu kamera.
11. `vision/service.py:VisionService.measure`:
    1. `newest()` → frame A, `time.sleep(STILL_GAP_S=0.5)`, `newest()` → frame B. Jika salah satu `None` atau `frame_id` sama → `Observation(..., reason="no new camera frame")`.
    2. `observe(A, B)`:
       - `still = change_fraction(small_gray(A), small_gray(B)) <= MOTION (0.01)` (`ashvision.scene`).
       - `patches = detector.predict(B)` (`vision/detect.py:Detector.predict`: YOLO `imgsz=1280`, `conf=0.25` → `patches_from_result` → `[(titik Nx2 piksel, conf)]`). Disimpan di `last_patches` (dipakai untuk gambar JPEG).
       - `pose = finder.find(B)` (`vision/localize.py:MarkerFinder.find`: cek ukuran frame lewat `Calibration.check`, deteksi ArUco ID 7, `solvePnP` IPPE_SQUARE → `MarkerPose`, atau `None`).
       - `reason = "scene moving"` bila tidak diam, `"marker not seen"` bila `pose is None`, selain itu `""`.
       - `_targets(patches, pose)`.
12. `_targets`, untuk tiap patch:
    1. `_thinned(points)` → maksimal 48 titik kontur.
    2. `_desk_cm(pixel, pose)` → `localize.desk_point(...)`: piksel di-undistort, dijadikan sinar, dipotong dengan bidang meja (bidang marker turun `roof_height_mm`), hasil `(maju_mm, kiri_mm)` dikurangi `marker_offset_mm`, dibagi 10 menjadi cm. `None` bila sinar tidak mencapai meja; titik itu dibuang.
    3. `cover_points(outline)` (bila ≥3 titik; kurang dari itu pakai titik pertama): titik-titik sapu yang menutup seluruh patch (lihat 4.8).
    4. `plan_target(cover, conf)`: pilih titik terdekat yang terjangkau, hitung `steer(forward*10, left*10)` → `(turn_deg, dist_cm)`, kembalikan `Target(forward_cm, left_cm, turn_deg, dist_cm, conf, cover)`. `None` bila tidak ada titik terjangkau.
    5. Hasil diurutkan menurut `dist_cm` (terdekat dulu). Tanpa marker: `()`.
13. Hasilnya `Observation(ts, still, marker_seen, targets, patches_px, reason)` (dataclass beku). Timeout atau exception di `_measure` diubah menjadi `Observation` dengan `reason` berisi `vision timed out...` atau `vision error: ...` (4.1).
14. Kembali di `_measure`: `self.last_observation = seen`; `_count(seen)` (lihat langkah 15); `hub.publish("observation", **describe(seen))` (`still`, `marker_seen`, `reason`, jumlah patch, daftar target); `hub.flow("vision","mission", reason atau "N targets")`; `queue.put_nowait(Measured(seen))`.
15. `_count(seen)`: bila ada job dan `seen.reason` kosong, `ash_left = len(targets)`. Pengukuran bagus **pertama** juga mengisi `ash_found` dan mengambil foto: `photo()` → `Vision.frame_jpeg(640)` (thread) → `store.set_job_photo` (UPDATE `photo` BLOB). Dipanggil **sebelum** `Measured` dimasukkan ke queue, supaya langkah yang mengakhiri job melihat hitungan terakhir.

**D. Memutuskan perintah**

16. `Measured` masuk `machine._measured`:
    - Fase bukan LOCATING/PAUSED → diabaikan (hasil terlambat setelah Stop).
    - `seen.reason` ada → PAUSED (4.2).
    - `not seen.targets` → `_end("done", "desk clean")`.
    - `mission.steps >= MAX_STEPS (200)` → `_end("aborted", ...)`.
    - Selain itu `_command(mission, seen.targets[0], seen.ts)`.
17. `_command`: `cmd_id = int(ts*1000)`, `rules.next_command(target)`:
    - `dist_cm <= REACH_CM (12.5)` dan `|turn_deg| <= FACE_DEG (5)` → `("sweep",)`.
    - `dist_cm <= REACH_CM` tetapi belum menghadap → `("goto", turn, 0.0)` (putar di tempat).
    - Selain itu `drive = min(STEP_CM 15, dist - SWEEP_AT_CM 12)` → `("goto", turn, drive)`.
    - Fase baru `SWEEPING` + `Send("cmd/sweep", Sweep(cmd_id))`, atau `DRIVING` + `Send("cmd/goto", Goto(cmd_id, turn_deg, dist_cm))`. `steps += 1`, `sent_at = ts`, `paused_since = None`.
    - Model `Goto` memvalidasi `turn_deg` ∈ [-180, 180] dan `dist_cm` ∈ [0, 15] (`contracts.py`). Aturan di atas selalu memenuhi batas itu.

**E. Mengirim dan menunggu ack**

18. `Runner._send`: `hub.flow("mission","mqtt", suffix, payload)`, lalu `Link.send(robot_id, suffix, message)` → `aiomqtt.Client.publish(ashbot/{id}/cmd/goto, JSON, qos=1)`, lalu `hub.flow("mqtt","robot", ...)`. Untuk `cmd/sweep` yang terkirim, `self.sweeps += 1`.
19. Robot menjalankan perintah (di simulasi: `sim/robot.py:SimRobot`, 2.5), menerbitkan `state` (TURNING/DRIVING/SWEEPING/IDLE) dan `ack` `{cmd_id, result}`.
20. `mqtt_link._session` menerima pesan → `apply_message` (di thread) → `Link.received` → `hub.flow("robot","mqtt", suffix)` dan memanggil listener `Runner.on_robot_message`. Bila `robot_id` sama dengan robot job: `ack` → `queue.put_nowait(Acked(ack, now))`.
21. `machine._acked`:
    - `cmd_id` tidak cocok atau `mission.cmd_id is None` → diabaikan (duplikat QoS 1 atau ack terlambat).
    - `result == "edge"` → `_end("aborted", "robot found a desk edge")`.
    - `done` → `failures = 0`; `blocked`/`timeout` → `failures + 1`. `failures >= MAX_FAILURES (2)` → aborted.
    - `done` untuk `goto` yang jaraknya paling banyak `NUDGE_CM` (2 cm; termasuk memutar di tempat) dan `mission.sweep_next` menyala:
      `_sweep_now` langsung mengirim `cmd/sweep` (id baru, `steps + 1`), **tanpa** `Measure`. Abu sudah di depan dustpan.
    - Selain itu kembali ke `LOCATING`, `cmd_id=None`, `sweep_next=False`, efek `[Measure()]`. Ulangi dari langkah 9.

**F. Mengakhiri job**

22. `_end(result, reason, *first)` mengembalikan `Mission(reason=reason)` (kembali IDLE) dan efek `[*first, EndJob(result, reason)]`. Efek pertama (misalnya `Send stop`) keluar sebelum job ditutup.
23. `Runner._end_job`: batalkan semua task pengukuran yang masih jalan, `store.end_job(job_id, now, result, reason, ash_found, ash_left, sweeps)` (UPDATE `cleaning_jobs`). Bila `result != "done"`: `store.add_alert(now, "job N aborted: ...")` dan `hub.publish("alert", text)`. Terakhir `hub.publish("job", id, result, reason, has_photo, ash_found, ash_left, sweeps)`.
24. `handle` menulis `job_events` (fase terakhir → IDLE) dan event `state`, lalu `job_id = None` bila IDLE.

Diagram lengkap di 3.1; mesin status di 3.5.

### 2.2 Telemetri: dari robot sampai layar

1. Robot menerbitkan `ashbot/{id}/telemetry` (QoS 0): `battery_v`, `temp_c`, `humidity`, `gas_raw`. Di simulasi: `sim/robot.py:_telemetry` setiap `TELEMETRY_S = 2.0` detik, nilai dari `FakeSensors.read`.
2. Mosquitto meneruskan ke server. `mqtt_link._session` sudah subscribe `ashbot/+/telemetry` (dan 4 sufiks robot lain) dengan QoS 1.
3. `async for message in client.messages`: `apply_message` dijalankan lewat `asyncio.to_thread` (SQLite memblokir):
   - `contracts.parse_topic(topic)`: bukan `ashbot/<id>/<sufiks>` yang dikenal → `None` + warning.
   - `contracts.ROBOT_TO_SERVER["telemetry"].model_validate(json.loads(payload))` → `Telemetry`.
   - `store.add_telemetry(robot_id, now, ...)`: `update_robot` (upsert baris robot, `last_seen`) dan INSERT ke `telemetry`. `ts` adalah jam server (robot tidak punya jam sinkron).
4. Hasil didekodekan `(robot_id, "telemetry", model)` → `Link.received` → `hub.flow("robot","mqtt","telemetry", robot=..., payload=...)`. Listener `Runner.on_robot_message` menerima, tetapi hanya peduli `ack`, `event`, dan `online=false`.
5. `Hub.publish` menaruh event ke antrean tiap peramban yang terbuka.
6. `api/ws.py:live` mengambil dari antrean dan `send_json`.
7. Peramban: `useLive` `socket.onmessage` → `dispatch({kind:"event", event, at: performance.now()})`.
8. `state/live.ts:reduce` → `applyEvent` → `applyRobotMessage`: bila `source === "robot"` dan `label === "telemetry"`, menambah baris `{...payload, robot_id, ts}` ke `state.telemetry` (dipotong 300). `applyScene` (`state/scene.ts`) membuat paket animasi dan menandai bagian aktif. `storyOf` mengembalikan `null` untuk telemetri, jadi log langkah tidak penuh.
9. `Live.tsx` meneruskan `state.telemetry` ke `components/Sensors.tsx` (nilai terbaru + sparkline). Saat halaman baru dibuka atau terhubung ulang, `refresh()` mengisi riwayat 600 detik dari `GET /api/telemetry`.

Status robot mengikuti jalur yang sama: `online` (termasuk last will) dan `state` memanggil `store.update_robot`; `GET /api/status` membaca `store.robots()` (baris robot + telemetri terbaru).

### 2.3 Stop

1. Saat job berjalan, tombol berubah menjadi "Stop" (`MissionControl.tsx`) → `api/client.ts:stopNow` → `POST /api/stop`.
2. `api/routes.py:stop` (202): `state.runner.stop(state.runner.robot_id or await online_robot(state))`. Tidak ada cek vision, broker, atau fase. Stop **selalu diterima** (kecuali belum pernah ada robot: 409 `no robot online`).
3. `Runner.stop` memasukkan `StopPressed(time.time())` ke queue.
4. `machine._stop_pressed`: membuat `Send("cmd/stop", Stop(cmd_id, "stop pressed"))`.
   - IDLE: mengembalikan misi yang sama + `[stop]` (tombol tidak boleh pernah diabaikan).
   - Aktif: `_end("stopped", "stop pressed", stop)`: stop dikirim dulu, lalu `EndJob("stopped", ...)`.
5. `_send` mengirim; `_end_job` membatalkan pengukuran, menutup job dengan `result="stopped"`, dan karena bukan `done`, mencatat alert `job N stopped: stop pressed`.
6. Hasil yang masih di jalan jadi sampah: `Measured` terlambat diabaikan karena fase sudah IDLE; `Acked` terlambat diabaikan karena `cmd_id` sudah `None`.
7. Bila broker mati, `Link.send` melempar `ConnectionError`. `_send` menyimpan `self.unsent_stop`. `Runner._tick` mengirim ulang setiap `TICK_S = 1.0` detik sampai berhasil (4.3).

### 2.4 Tampilan AR langsung

Jalur gambar dan jalur kamera terpisah.

**Gambar webcam**

1. `web/src/ar/ArView.tsx` memakai `useLiveFrames(canvasRef, !demo)` (`ar/useWebcam.ts`).
2. Loop `run()`: `getFrame(960)` → `GET /api/frame.jpg?width=960` → `createImageBitmap` → `draw` ke `<canvas>` (tanpa render React per frame; bitmap `close()`). Satu permintaan sekali waktu, batas `MAX_FPS = 15`.
3. `api/routes.py:frame`: bila `vision.reason` ada → 503 `vision not ready: ...`; `asyncio.to_thread(vision.frame_jpeg, width)`; `None` → 503 `no camera picture yet`; sukses → `image/jpeg`, `Cache-Control: no-store`.
4. `vision/__init__.py:Vision.frame_jpeg`: salin frame terbaru (thread kamera pemilik aslinya), gambar kontur patch dari **pengukuran terakhir** (`service.last_patches`, warna ember, `cv2.polylines`), perkecil dengan `INTER_AREA` bila `width` lebih kecil dari frame, encode JPEG kualitas 75.
5. Konsekuensi: kontur oranye berubah hanya saat ada pengukuran baru (satu per langkah job), bukan 15 kali per detik.

**Lensa dan pose marker (untuk menggambar 3D)**

1. `useCameraView` memanggil `getCamera()` → `GET /api/camera` saat mount dan tiap 5 detik. Gagal: dipertahankan tampilan lama yang baik, hanya `problem` yang berubah.
2. `routes.py:camera`: 503 bila vision tidak siap atau `marker not seen yet`; selain itu `Vision.camera_view`. Ia memanggil `service.marker_pose_async()` di worker vision yang sama (satu thread pemilik detektor marker), mengubah `rvec` menjadi matriks rotasi (`cv2.Rodrigues`), dan mengembalikan `size`, `k` (fx, fy, cx, cy), `rotation` (9 angka), `tvec`. Route menambah `roof_mm`. Distorsi lensa sengaja diabaikan (komentar: kecil di C615).
3. `ar/ArCamera.tsx` memanggil `ar/projection.ts:projectionOf(view)` (matriks proyeksi dari fx, fy, cx, cy) dan `viewOf(view)` (dunia → marker → webcam → sumbu three.js). Kamera three.js dibuat `manual` supaya R3F tidak mereset proyeksi saat jendela diubah ukurannya.

**Apa yang digambar** (`ar/ArScene.tsx`, satuan dunia 1 = 10 cm, `scene/layout.ts:deskToWorld`):

- `DeskGrid`: sel 5 cm, ±40 × ±30 cm di sekitar marker; dua garis sumbu lebih terang.
- `AshRing` untuk **tiap titik sapu** di `state.ash` (bukan satu per patch): cincin ember, abu-abu dan pudar bila `cleaned`. Outline patch yang tipis adalah gambar dari server (langkah 4 di atas).
- `SweptSpots` (titik yang sudah disapu), `MeasureRing` (cincin yang melebar dari marker setiap `observation`, memakai `state.active.vision`), `Dimension` (garis putus dari robot ke titik terdekat yang belum bersih + panjangnya).
- `Robot` 3D hanya digambar bila `state.sim`.

Catatan penting: `state.ash` dan `state.pose` diisi dari event `world` dan `pose`, yang hanya diterbitkan dalam simulasi (`SimVision`, `SimRobot`). Di mode live tanpa simulasi, yang tampil di AR adalah gambar dengan kontur dari server, grid, dan cincin ukur. Cincin titik sapu dan garis jarak tidak muncul. Teks "Nearest ash ..." berasal dari `state.observation.targets[0]` sehingga tetap muncul.

### 2.5 Mode simulasi (`ASH_SIM=1`)

Prasyarat: Mosquitto jalan, kamera dan model aktif (simulasi memakai abu asli yang dilihat webcam). `preflight` memeriksa semuanya.

Yang diubah oleh `ASH_SIM=1`:

1. `main.py:lifespan`: `vision.start` dipanggil walau `ASH_VISION` tidak diset; `SimVision` dibuat membungkus `state.vision.service`; task `sim_robot.run` ditambahkan.
2. `closure measure` memilih `state.sim_vision` (bukan `state.vision.service`). **Itu satu-satunya titik di mana misi "tahu" soal sim, dan ia tidak tahu**: `Runner` hanya memanggil `self.measure()` dan menerima `Observation`.
3. `sim/robot.py:run` → `_session`: klien MQTT terpisah (`identifier="robot-sim-1"`), will `online=false` retained, terbitkan `online` (retained, `fw="sim-0.1"`) dan `state=IDLE`, subscribe `ashbot/sim-1/cmd/#` dan `ashbot/server/heartbeat`, jalankan `_telemetry`. Server melihatnya persis seperti robot sungguhan (baris di tabel `robots`).
4. Perintah: `_deliver` memvalidasi ke model `SERVER_TO_ROBOT[suffix]`, lalu `SimRobot.command`:
   - `cmd/stop`: batalkan gerak, state IDLE.
   - `cmd_id` sudah pernah dikerjakan → diabaikan (aturan firmware, QoS 1 bisa mengirim dua kali).
   - Lainnya: `asyncio.create_task(self._run(...))`.
5. `_run` untuk `goto`: state TURNING, `_move` memutar `abs(turn)/60°/s`, state DRIVING, `_move` maju `dist/5 cm/s`, lalu `ack done` dan IDLE. Untuk `sweep`: state SWEEPING, `_move(3.0 s)`, `world.sweep()` (titik sapu ditambah `SWEEP_AT_CM` di depan robot), `ack done`.
6. `_move` bekerja per frame (0,1 detik): cek failsafe (`FAILSAFE_S = 3.0` tanpa heartbeat → `Failsafe` → IDLE, tanpa ack), perbarui `World`, dan `hub.publish("pose", ...)` langsung ke Hub (bukan lewat MQTT) supaya 3D mulus.
7. `sim/vision.py:SimVision.measure_async`:
   - Panggil `base.measure_async()` (webcam + YOLO + marker nyata).
   - Bila `seen.reason`: kembalikan apa adanya. Misi akan PAUSED sama seperti robot nyata.
   - Marker kertas dianggap titik awal robot virtual, jadi target nyata (`Target.cover`) adalah titik meja. `World.from_robot` memutar dan menggeser titik itu ke kerangka robot virtual. Titik di dalam lingkaran sapuan (`World.is_swept`, radius `BRUSH_RADIUS_CM`) dianggap bersih. Titik sapu **direncanakan sekali** dan disimpan di `World.desk` sampai reset: kontur model berubah sedikit tiap pengukuran, jadi tanpa ini penghitung "x / y ash cleaned" naik turun. Patch yang baru muncul (tidak ada titiknya dalam jarak `COVER_SPACING_CM` dari titik yang sudah ada) ditambahkan; abu yang dituang di atas patch lama baru terlihat setelah reset. `plan_target(todo, conf)` dipanggil tiap pengukuran untuk titik yang belum tersapu; patch tanpa titik tersisa menghilang dari daftar (dianggap bersih). Abu nyata tidak berubah.
   - `hub.publish("world", ...)` dan `dataclasses.replace(seen, targets=...)`.
8. `POST /api/sim/reset` (`routes.py:sim_reset`): hanya saat sim dan IDLE (409 lain), `world.reset()` dan event `world`. `GET /api/map` memberi snapshot yang sama (tidak dipakai web saat ini; tidak ada pemanggilnya di `web/src`).

Satu hal yang sengaja berbeda dari robot nyata: robot virtual tidak mengirim `event` (edge/lifted/tipped), jadi jalur 4.4 tidak bisa diuji lewat simulasi ini.

### 2.6 Records: job, foto, alert

1. `App.tsx` meneruskan `state` ke `pages/Records.tsx`. Datanya sudah dimuat oleh `useLive`.
2. Sumber data:
   - `refresh()`: `GET /api/jobs?limit=10` (`routes.py:jobs` → `Store.jobs`, kolom daftar tanpa BLOB; `photo IS NOT NULL AS has_photo`) dan `GET /api/alerts?limit=10` (`Store.alerts`). Dipanggil saat mount, tiap (re)connect `/ws`, dan setelah tombol ditekan (`MissionControl onCommand`).
   - Event `/ws` `job`: `state/live.ts:upsertJob` menambah baris (saat mulai, `result=null`) atau melengkapinya (saat selesai: `ended`, `ash_found`, `ash_left`, `sweeps`, `has_photo`).
   - Event `/ws` `alert`: menambah entri dengan `id = -ts` (tidak punya id DB; negatif supaya tidak bentrok dengan id asli).
3. `components/Lists.tsx:Jobs` menggambar tiap job: `JobPhoto` + `state/outcome.ts:jobOutcome` (kalimat hasil: "Cleaned all 3 ash spots", "Stopped by you", "Did not finish").
4. `components/JobPhoto.tsx`: bila `has_photo`, `getJobPhoto(id)` → `GET /api/jobs/{id}/photo.jpg` → blob → `URL.createObjectURL`. Diambil lewat fetch (bukan `<img src>`) karena tag gambar tidak bisa mengirim header token. URL dilepas saat baris hilang. `routes.py:job_photo` mengembalikan 404 `no picture for this job` bila `Store.job_photo` memberi `None`, dengan `Cache-Control: private, max-age=86400`.
5. Foto itu diambil di `Runner._count` (langkah 15 di 2.1), bukan di route.

### 2.7 Halaman Deck (singkat)

- Statis. `pages/Deck.tsx` tidak memakai `useLive` dan tidak memanggil server.
- Konten: `deck/slides.ts` (`BUILD`) digabung dengan `deck/fields.ts` (`FIELDS`): `SLIDES = [...BUILD, ...FIELDS]`. Bentuk slide di `deck/types.ts`.
- `indexFromHash` membaca `#deck/N`; `move()` memakai `history.replaceState`, jadi tombol Back keluar dari deck, bukan mundur satu slide. Tombol panah, PageUp/Down, Home, End.
- Panel kanan: `deck/Evidence.tsx` menggambar gambar, grafik (`TrainingChart`), alur (`flow`), batang, tabel, percobaan gagal, dan angka, sesuai field yang diisi slide. `deck/DeckModel.tsx` memuat `robot.glb` dan menggerakkan kamera ke `slide.shot`; tanpa `shot` kanvas berhenti (`frameloop="never"`).
- `deck/slides.test.ts` menjaga id unik, setiap slide punya gambar atau `shot`, dan file gambar ada.

### 2.7b Cek foto dari ponsel ("Check the desk")

1. `web/src/components/DeskCheck.tsx`: **Take a photo** membuka `<input type="file" accept="image/*" capture="environment">`. Tombol mati
   saat ada pekerjaan, saat memeriksa, atau saat memulai. Hasil lama dibuang begitu pekerjaan dimulai.
2. `components/deskPhoto.ts:shrinkPhoto`: `createImageBitmap(..., {imageOrientation: "from-image"})`, digambar ke canvas paling panjang 1920 px,
   disimpan JPEG 0,85 (sekitar 0,3 sampai 0,5 MB). Format yang tak bisa dibaca (HEIC di Android) menjadi "This photo could not be read here".
3. `api/client.ts:checkDesk` → `POST /api/check`, badan JPEG mentah, header token.
4. `api/routes.py:check_desk`: tolak 409 bila vision mati atau ada pekerjaan; `read_capped` membaca badan per potongan dan berhenti di 8 MB
   (header `Content-Length` hanya petunjuk); kosong → 400; bila `state.checking` sudah menyala → 409; lalu menyalakan `state.checking`
   **hanya selama pemanggilan model** (upload yang macet tidak menahan Clean now), dan mematikannya di `finally`.
5. `vision/service.py:check_photo_async` → thread pekerja vision (satu) → `check_photo`: `vision/photo.py:decode_photo` membaca ukuran
   dari header lewat Pillow (tolak lebih dari 50 megapiksel atau kurang dari 320 px **sebelum** dekode), `cv2.imdecode`
   (rotasi EXIF diterapkan), `Detector.predict`, `annotated_jpeg` (960 px) → `PhotoCheck`.
6. Jawaban `{ash, patches, best_conf, photo}`; `state/outcome.ts:checkSummary` membuat kalimatnya. Ada abu: tombol **Start cleaning** →
   `cleanNow("phone")` → `POST /api/jobs?trigger=phone` → `Runner.clean_now(robot, trigger)` → `CleanNow(ts, trigger)` → `BeginJob(trigger)`
   → `Store.start_job(..., trigger)`. Pemicu ikut di dalam event, bukan di state bersama, jadi dua ketukan serentak tidak saling menimpa.
7. Server **tidak** mengaitkan cek dengan pekerjaan sesudahnya: `phone` adalah label untuk Records, bukan kunci. `Clean now` manual tetap ada.

### 2.8 Mode demo (`?demo`)

- `useLive` memanggil `demo/player.ts:playDemo(dispatch)` dan tidak membuka WebSocket atau REST apa pun.
- `playDemo` mengirim `connection: true`, `status` palsu (`demoStatus`), event `hello`, lalu setelah 1,5 detik memutar `demo/script.ts:demoJob` berulang (jeda 6 detik antar job). Event telemetri palsu setiap 2 detik.
- Setiap item skrip adalah event `/ws` yang sama bentuknya dengan event server, dan lewat `reduce` yang sama. Halaman tidak bisa membedakannya.
- `ArView`: tanpa gambar webcam, kamera `DEMO_CAMERA` (`ar/projection.ts`), dan meja digambar (`Desk`).
- Tombol "Clean now" di mode demo tetap memanggil `fetch` (tidak disadap). Tanpa server, ia memunculkan "The server did not answer."

---

## 3. Diagram urutan

### 3.1 Satu job pembersihan penuh

```mermaid
sequenceDiagram
    participant Web as Browser
    participant Api as Routes
    participant Run as Runner
    participant Mac as Machine
    participant Vis as Vision
    participant Lnk as Link
    participant Bro as Broker
    participant Rob as Robot
    participant Db as Store

    Web->>Api: POST /api/jobs
    Api->>Api: cek vision, broker, fase, robot
    Api->>Run: clean_now robot
    Api-->>Web: 202 accepted
    Run->>Mac: step CleanNow
    Mac-->>Run: LOCATING, BeginJob, Measure
    Run->>Db: start_job
    Run->>Web: ws job started
    loop sampai desk clean
        Run->>Vis: measure_async
        Vis-->>Run: Observation
        Run->>Db: photo dan hitungan ash
        Run->>Web: ws observation
        Run->>Mac: step Measured
        Mac-->>Run: DRIVING atau SWEEPING, Send
        Run->>Db: add_job_event
        Run->>Lnk: send cmd goto atau sweep
        Lnk->>Bro: publish QoS 1
        Bro->>Rob: cmd
        Rob->>Bro: state dan ack
        Bro->>Lnk: pesan robot
        Lnk->>Db: update_robot
        Lnk->>Run: on_robot_message Acked
        Run->>Mac: step Acked
        Mac-->>Run: LOCATING, Measure
    end
    Run->>Mac: step Measured tanpa target
    Mac-->>Run: IDLE, EndJob done
    Run->>Db: end_job
    Run->>Web: ws job done
```

### 3.2 Telemetri sampai layar

```mermaid
sequenceDiagram
    participant Rob as Robot
    participant Bro as Broker
    participant Lnk as mqtt_link
    participant Db as Store
    participant Hub as Hub
    participant Ws as ws live
    participant Web as Browser
    participant Red as reduce

    Rob->>Bro: ashbot id telemetry QoS 0
    Bro->>Lnk: pesan di langganan
    Lnk->>Lnk: apply_message di thread
    Lnk->>Db: add_telemetry
    Lnk->>Hub: flow robot ke mqtt
    Hub->>Ws: event masuk antrean
    Ws->>Web: send_json
    Web->>Red: dispatch event
    Red->>Red: tambah baris telemetry, maks 300
    Red-->>Web: LiveState baru
    Web->>Web: Sensors menggambar nilai
```

### 3.3 Startup dan lifespan

```mermaid
sequenceDiagram
    participant Cli as main
    participant App as create_app
    participant Uv as uvicorn
    participant Ls as lifespan
    participant Vis as Vision
    participant Task as Tasks

    Cli->>Cli: Settings from_env
    Cli->>App: create_app settings
    App->>App: Store, Hub, Vision, World, Link
    App->>App: Runner dan listener
    App->>App: router api dan ws, mount web dist
    Cli->>Uv: Server serve
    Uv->>Ls: startup
    opt vision atau sim aktif
        Ls->>Vis: to_thread start
        Vis-->>Ls: ok atau problem terisi
    end
    Ls->>Task: create_task mqtt_link run
    Ls->>Task: create_task Runner run
    opt sim aktif
        Ls->>Task: SimVision dan sim_robot run
    end
    Ls-->>Uv: yield, siap melayani
    Uv->>Ls: shutdown
    Ls->>Task: cancel dan await
    Ls->>Vis: to_thread stop
    Ls->>App: store close
```

### 3.4 Kegagalan: broker mati, lalu ack timeout dan stop yang tidak terkirim

Skenario: broker berhenti saat robot sedang berjalan. Perintah `goto` sudah terkirim, ack tidak pernah datang.

```mermaid
sequenceDiagram
    participant Run as Runner
    participant Mac as Machine
    participant Lnk as Link
    participant Mq as mqtt_link run
    participant Bro as Broker
    participant Db as Store
    participant Web as Browser

    Run->>Lnk: send cmd goto
    Lnk->>Bro: publish
    Bro--xMq: koneksi putus
    Mq->>Mq: MqttError, connected False, client None
    Mq->>Mq: tidur 1, 2, 5, 10 detik lalu coba lagi
    Note over Run,Mac: heartbeat berhenti, robot menghentikan diri setelah 3 detik
    loop tiap 1 detik
        Run->>Mac: step Tick
    end
    Mac-->>Run: lewat 10 detik tanpa ack, IDLE, Send stop, EndJob aborted
    Run->>Lnk: send cmd stop
    Lnk-->>Run: ConnectionError broker not connected
    Run->>Run: simpan unsent_stop
    Run->>Db: end_job aborted dan add_alert
    Run->>Web: ws job aborted dan alert
    Bro->>Mq: broker kembali
    Mq->>Lnk: connected True
    Run->>Lnk: tick kirim ulang unsent_stop
    Lnk->>Bro: cmd stop terkirim
    Run->>Run: unsent_stop kosong
```

Catatan diagram: `Bro--xMq` adalah panah putus di Mermaid. Heartbeat dikirim oleh `mqtt_link._heartbeat` setiap `heartbeat_s = 1.0`; tugas itu ikut berhenti saat sesi berakhir. Angka 3 detik adalah perilaku **firmware [rencana]**, tercatat di `Settings.heartbeat_s` dan `sim/robot.py:FAILSAFE_S`. Firmware belum ada di repo.

### 3.5 Mesin status misi

Diambil dari `mission/machine.py` (handler `_clean_now`, `_measured`, `_command`, `_acked`, `_robot_problem`, `_stop_pressed`, `_tick`).

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> LOCATING: CleanNow
    LOCATING --> DRIVING: target jauh, kirim goto
    LOCATING --> SWEEPING: abu terjangkau dan menghadap, kirim sweep
    LOCATING --> PAUSED: observasi punya reason
    PAUSED --> PAUSED: reason masih ada, ukur lagi 1 detik
    PAUSED --> DRIVING: observasi baik, kirim goto
    PAUSED --> SWEEPING: observasi baik, kirim sweep
    DRIVING --> LOCATING: ack done, blocked atau timeout
    DRIVING --> SWEEPING: ack done setelah gerakan kecil, langsung sapu
    SWEEPING --> LOCATING: ack done, blocked atau timeout
    LOCATING --> IDLE: tidak ada target, done
    LOCATING --> IDLE: 200 langkah, aborted
    PAUSED --> IDLE: paused lebih dari 30 detik, aborted
    DRIVING --> IDLE: ack edge, 2 gagal beruntun, event, offline, tick tanpa ack, stop
    SWEEPING --> IDLE: ack edge, 2 gagal beruntun, event, offline, tick tanpa ack, stop
    LOCATING --> IDLE: event, offline, stop
    PAUSED --> IDLE: event, offline, stop
```

---

## 4. Penanganan error dan kasus tepi

Prinsip yang dipakai kode: **kegagalan di luar mesin diubah menjadi event atau alasan di dalam mesin**, supaya aturan keselamatan tetap satu tempat. Setiap job yang tidak `done` menghasilkan baris di `cleaning_jobs` dan satu alert.

### 4.1 Vision mati atau rusak

| Kasus | Ditangkap di | Yang terjadi | Yang dilihat pengguna | Log atau simpan |
|---|---|---|---|---|
| Tanpa `ASH_VISION` dan tanpa `ASH_SIM` | `vision/__init__.py:Vision.__init__` | `problem = "off (start the server with ASH_VISION=1)"` | `/api/status` → `vision.ok=false`, `Readiness` menampilkan alasan; `POST /api/jobs` 409 `vision not ready: ...`; `/api/frame.jpg` dan `/api/camera` 503 | tidak ada |
| Kamera salah/tidak ada, berkas model/kalibrasi hilang, JSON rusak, paket tidak terpasang | `Vision.start` menangkap `(CameraError, OSError, ValueError, KeyError, ImportError)` | `problem = str(error)`, `stop()` melepas kamera. MQTT dan API tetap hidup | sama seperti di atas | `log.error("vision off: ...")` |
| Kamera mati belakangan | `Camera._read_loop` | `error = "the camera stopped giving pictures (unplugged?)"`, loop berhenti. `Vision.reason` = `problem or camera.error` | sama | tidak ada log khusus |
| Exception lain saat `vision.start` (misalnya `RuntimeError` dari torch) | **tidak ditangkap** | menjalar dari lifespan, server gagal start | traceback di terminal | traceback |
| Pengukuran macet lebih dari `MEASURE_TIMEOUT_S = 10` | `Runner._measure` (`asyncio.TimeoutError`) | `Observation(..., reason="vision timed out after 10 s")` → PAUSED | alasan di kartu misi dan log langkah | tidak ada log |
| Model atau kamera melempar saat mengukur | `Runner._measure` (`except Exception`) | `Observation(..., reason="vision error: ...")` → PAUSED | sama | `log.exception("measurement failed")` |

Dua catatan dari kode:

- `wait_for` membatalkan penantian, bukan thread pekerja (sifat `run_in_executor`). Karena worker hanya satu, pengukuran macet bisa menahan pengukuran berikutnya.
- Di mode sim, `SimVision` dibuat dengan `state.vision.service` walau `Vision.start` gagal (jadi `None`). Itu aman karena `POST /api/jobs` sudah menolak lebih dulu dengan 409 saat `vision.reason` ada.

### 4.2 Marker tidak terlihat atau adegan bergerak: PAUSED

1. `VisionService.observe` memberi `reason = "scene moving"` (perubahan piksel > `MOTION 0.01` antara dua frame 0,5 detik) atau `"marker not seen"`. Kedua pemeriksaan jalan setiap pengukuran. Tangan di atas meja memicu yang pertama.
2. `machine._measured`: `since = mission.paused_since` (atau `seen.ts` saat pertama). Bila `seen.ts - since > PAUSE_LIMIT_S (30)` → `_end("aborted", "paused too long: <alasan>")`. Jika belum → fase `PAUSED`, `paused_since` tetap, efek `Measure(RETRY_S = 1.0)`: ukur ulang setelah 1 detik.
3. Pengukuran bermasalah **tidak dihitung** di `Runner._count`: hitungan `ash_found`/`ash_left` hanya dari pengukuran baik.
4. Pengguna melihat "Paused" + alasan; setelah 30 detik "Did not finish" + alert.
5. Saat PAUSED robot tidak menerima perintah baru. Tidak ada `Send` yang dikeluarkan, jadi tidak ada ack timeout yang berjalan (`cmd_id` sudah `None`).

### 4.3 Ack timeout dan stop yang tidak terkirim

- `machine._tick` (dari `Runner._tick` setiap 1 detik): bila `cmd_id` ada dan `ts - sent_at > ACK_TIMEOUT_S (10)` → `_end("aborted", "no ack in 10 s", Send stop)`.
- `Runner._send` menangkap `ConnectionError` dari `Link.send`. Untuk `goto`/`sweep` yang hilang tidak perlu apa-apa: ack tidak datang, jadi timeout di atas menutup job dan mengirim stop. Untuk `cmd/stop` yang hilang tidak ada kesempatan kedua (misi sudah IDLE), maka stop disimpan di `self.unsent_stop` dan `Runner._tick` mengirimnya ulang tiap detik sampai `_send` berhasil.
- `Link.send` juga menerjemahkan `aiomqtt.MqttError` menjadi `ConnectionError`, jadi pemanggil hanya mengenal satu jenis kegagalan.
- Ack ganda atau ack untuk perintah yang sudah ditinggalkan: dibuang oleh pemeriksaan `cmd_id` di `_acked`.

### 4.4 Edge, lifted, tipped, offline, dan batas langkah

| Kejadian | Jalur | Hasil |
|---|---|---|
| Ack `result="edge"` | `_acked` | `aborted`, "robot found a desk edge". Tidak ada stop tambahan (robot sudah berhenti sendiri) |
| Event `edge`/`lifted`/`tipped` dari robot | `Runner.on_robot_message` → `RobotProblem(type)` → `_robot_problem` | `aborted`, "robot lifted" dst., **plus** `Send stop` sebagai garis kedua |
| Robot offline (last will `online=false`) | `on_robot_message` → `RobotProblem("offline")` | sama seperti di atas |
| Ack `blocked`/`timeout` | `_acked`: `failures += 1` | kembali LOCATING; setelah `MAX_FAILURES = 2` beruntun → `aborted`. Satu `done` mereset hitungan |
| Terlalu banyak langkah | `_measured`: `steps >= MAX_STEPS (200)` | `aborted`, "200 steps without finishing" |
| Pesan robot lain (`robot_id` berbeda) | `on_robot_message` | diabaikan |

Semua yang `aborted` atau `stopped` → `Store.add_alert` + event `alert` ke peramban. Perilaku firmware yang berhenti sendiri **[rencana]**.

### 4.5 Server restart di tengah job

`Store.__init__` menjalankan `UPDATE cleaning_jobs SET ended = started, result = 'aborted', reason = 'server restarted mid-job' WHERE ended IS NULL`. Job menggantung ditutup saat start berikutnya. Tidak ada baris `alerts` untuk kejadian ini (hanya UPDATE), dan `ended = started` berarti durasinya tampak 0. Robot berhenti karena heartbeat server hilang (failsafe 3 detik, **[rencana]** untuk firmware; sim punya aturan yang sama). Misi tidak dilanjutkan: `Mission()` baru selalu IDLE.

### 4.6 Broker mati dan reconnect

- `mqtt_link.run` menangkap `aiomqtt.MqttError`: `link.connected=False`, `link.last_error=str(error)`, `link.client=None`, log warning, tidur `RECONNECT_S = (1, 2, 5, 10)` (tetap di 10 detik selama masih mati).
- Pengguna: `Readiness` menandai "Broker" merah dengan pesan error; `POST /api/jobs` 409 `broker not connected`.
- Catatan kode: `attempt` hanya direset ke 0 di cabang `else` pada `run`, yaitu saat `_session` kembali tanpa exception. Sesi normal berjalan tanpa akhir, jadi setelah sembuh lalu putus lagi, jeda mulai dari langkah terakhir, bukan dari 1 detik. Ini perilaku yang terbaca di kode; tes untuk itu belum ada di `server/tests`.
- Sesi baru: terbitkan lagi `ashbot/server/online=true` (retained), subscribe ulang, mulai heartbeat lagi. Will `online=false` retained menjaga status server di broker.
- Jalur peramban sama: `/ws` tetap terbuka (server tidak mati), `status` mengabarkan broker mati lewat polling 5 detik, karena kesehatan broker bukan event `/ws`.

### 4.7 Payload MQTT rusak

`mqtt_link.apply_message`: topik tidak dikenal atau bukan format `ashbot/<id>/<sufiks>` → warning dan `None`. `ashbot/server/online` milik server sendiri (cocok dengan `ashbot/+/online`) dibuang diam-diam; `"server"` dicadangkan di `parse_topic`. JSON rusak, bukan UTF-8, atau gagal validasi pydantic → warning `dropped bad <sufiks> from <robot>` dan `None`. Medan tak dikenal diabaikan (`extra="ignore"`), jadi firmware baru tidak merusak server lama. `robot_id` harus cocok `^[a-z0-9-]{1,32}$`. Tidak ada yang melempar ke loop.

**Kesalahan basis data.** `apply_message` memanggil `_save` di dalam `try` dan menangkap `sqlite3.Error` (misalnya "database is locked"). Kesalahan itu dicatat (`log.error("could not store ...")`), dan pesan **tetap diteruskan** ke misi: ack yang tidak sampai membuat pekerjaan dibatalkan setelah 10 detik. Sebelum perbaikan ini (2026-12-20), kesalahan itu lolos dari `_session`, mengakhiri task MQTT, dan server tampak tersambung padahal tidak menerima apa pun. Tes: `tests/test_link_and_store.py:test_a_locked_database_does_not_lose_the_message_or_stop_the_link`.

### 4.8 Perencana cakupan (`vision/coverage.py`)

| Kasus | Perilaku |
|---|---|
| Titik di bawah sasis | `plan_target` hanya memilih titik dengan `hypot(maju, kiri) >= MIN_REACH_CM`. Menurut rumus `MIN_REACH_CM = SWEEP_AT_CM - BRUSH_RADIUS_CM = 12 - 5 = 7` cm. Robot tidak bisa mundur, jadi titik yang lebih dekat tidak dipilih. Titik itu tetap ada di `cover`, sehingga robot yang sudah bergerak bisa menjangkaunya pada pengukuran berikutnya |
| Semua titik patch lebih dekat dari `MIN_REACH_CM` | `plan_target` mengembalikan `None`; `_targets` melewati patch itu. Bila itu patch terakhir, `targets` kosong dan job berakhir `done`, "desk clean" walau abu masih di sana. Batas yang sudah diakui di `rules.py` ("ash under the chassis is missed") |
| Kontur kurang dari 3 titik meja | `VisionService._targets` memakai satu titik (`outline[:1]`), bukan `cover_points` |
| Patch sangat kecil | `cover_points` menjamin tiap sampel kontur berada dalam `SURE_REACH_CM` dari satu titik; bila tidak ada titik, ia menambah titik di sampel itu. Docstring: patch satu titik mendapat pusatnya. Jatuhnya jadi satu titik sapu |
| Galat pendaratan | `LANDING_ERROR_CM = hypot(REACH_CM - SWEEP_AT_CM, SWEEP_AT_CM * radians(FACE_DEG))` (hasil hitung ≈ 1,16 cm). `SURE_REACH_CM = BRUSH_RADIUS_CM - LANDING_ERROR_CM` (≈ 3,84 cm), `COVER_SPACING_CM` = `round(√2 × SURE_REACH_CM, 1)` (hasil hitung 5,4 cm). Jarak kisi dihitung dari galat itu |
| Titik yang meleset | Server merencanakan ulang dari kontur tersisa setelah tiap sapuan (abu yang tersapu hilang dari gambar), jadi rencana tidak perlu diingat |
| Piksel di atas horizon | `desk_point` mengembalikan `None` (sinar tidak mengenai meja); titik itu dibuang dari kontur |

### 4.9 Kamera dan kalibrasi

- **Kamera virtual (OBS) atau gambar diam**: `camera.check` menghitung fps hanya dari frame yang **berbeda** dari sebelumnya (`np.array_equal`). `new_frames <= 1` → `CameraError("the picture never changes: a virtual camera (OBS?) ...")`; fps < `MIN_FPS 15` → error; gambar hampir hitam (`is_almost_black`) → error.
- **Resolusi tidak sama dengan kalibrasi**: dua pertahanan. `check` membandingkan ukuran frame dengan `Camera(index, calibration.image_size)` saat start (`CameraError`: "camera gives AxB, the lens calibration is for CxD"). `Calibration.check` dipanggil di setiap `MarkerFinder.find` dan melempar `ValueError` bila ukuran frame berubah; di server itu menjadi `vision error: ...` (4.1).
- **Kamera dibuka**: `open_capture` mencoba tiga resep MJPEG dan memakai yang pertama dilaporkan `MJPG`. Mode mentah YUY2 hanya ±5 fps pada 1080p, jadi cek fps akan menolaknya dengan pesan jelas.
- **Kamera dipilih berdasarkan nama** (`pick_index`, default "C615"); tidak ketemu → `CameraError` berisi daftar perangkat.
- `Camera.stop` menunggu thread 2 detik dan melepas kamera supaya aplikasi lain (live demo) bisa membukanya.

### 4.10 Database terkunci (`Runner._safely`)

`Runner._safely` membungkus **setiap** efek dan `_record`/`_count`: exception ditulis `log.exception("mission effect failed, carrying on")` dan misi lanjut. Tujuannya, kata docstring, agar penulisan DB yang gagal tidak mematikan runner (yang berarti Stop tidak bisa dikirim lagi). Konsekuensi: job bisa tetap berjalan walau `job_events` atau `end_job` gagal tertulis.

Yang **tidak** dibungkus: pemanggilan `step(...)` di `Runner.handle`. `step` murni dan tidak melakukan I/O. Pelanggaran model pydantic di `_command` mustahil lewat `next_command` (jarak ≤ 15, sudut dari `atan2`), tetapi exception di situ akan mengakhiri `Runner.run`. Rute REST yang memakai `to_thread(store...)` juga tidak dibungkus: DB terkunci menjadi HTTP 500.

### 4.11 Peramban lambat (Hub membuang yang terlama)

`events.Hub.publish`: bila antrean (`QUEUE_SIZE = 200`) penuh, `get_nowait()` membuang item **terlama** lalu `put_nowait`. Misi tidak pernah menunggu peramban. Untuk tampilan langsung yang terbaru lebih penting; sejarah lengkap ada di SQLite. Hub hanya boleh dipanggil dari thread event loop (antrean asyncio tidak aman untuk thread). `Hub.flow` melempar `ValueError` bila nama bagian tidak ada di `NODES`.

### 4.12 Token `/ws` dan WebSocket yang ditutup

- REST: `api/routes.py:require_token` (dependensi pada router `/api`) → 401 `missing or wrong token`. Bila `ASH_API_TOKEN` kosong, tidak ada pemeriksaan (hanya dev). Perbandingan memakai `secrets.compare_digest`. Berkas statis di `/` tidak dilindungi token.
- `/ws`: peramban tidak bisa memberi header, jadi token lewat `?token=`. `ws.py:live` memanggil `token_ok(app, "Bearer <token>")`; gagal → `websocket.close(code=1008)`.
- Web: `api/client.ts:apiToken` mengambil `?token=` dari URL dan menyimpannya di `localStorage` (try/catch: bila storage diblokir, hanya server tanpa token yang bekerja). Gambar diambil lewat `fetch` + blob, bukan `<img src>`, agar header token terkirim.
- Penutupan: `ws.py:live` memulai `_until_closed` (membaca `websocket.receive()` sampai `websocket.disconnect`) sebagai task, dan menunggu `FIRST_COMPLETED` antara `queue.get()` dan penutupan. Jadi tab yang ditutup di server yang sepi tetap terdeteksi (tidak ada antrean zombi, Ctrl-C tidak menunggu). `WebSocketDisconnect` saat `send_json` ditangkap; `with hub.listen()` melepas antrean di akhir.
- Pesan pertama selalu `hello` dengan snapshot misi dan `sim`, supaya halaman yang dibuka di tengah job langsung benar.

### 4.13 409 pada API (`api/routes.py`)

| Endpoint | Status | `detail` |
|---|---|---|
| `POST /api/jobs` | 409 | `vision not ready: <alasan>` |
| `POST /api/jobs` | 409 | `broker not connected` |
| `POST /api/jobs` | 409 | `a job is already running` |
| `POST /api/jobs`, `POST /api/stop` | 409 | `no robot online` (dari `online_robot`) |
| `POST /api/sim/reset` | 409 | `only in simulation, between jobs` |
| `GET /api/frame.jpg` | 503 | `vision not ready: <alasan>` atau `no camera picture yet` |
| `GET /api/camera` | 503 | `vision not ready: <alasan>` atau `marker not seen yet` |
| `GET /api/jobs/{id}/photo.jpg` | 404 | `no picture for this job` |
| semua `/api/*` | 401 | `missing or wrong token` |
| `limit`/`width` di luar batas | 422 | dari FastAPI (`Query(ge=..., le=...)`) |

Alasannya diperiksa di muka (docstring): tombol harus menjelaskan mengapa gagal, bukan job yang abort 10 detik kemudian. Web menampilkannya: `client.ts:send` mengubah `body.detail` menjadi `ApiError`; `MissionControl` menampilkannya di bawah tombol, atau "The server did not answer." bila jaringan gagal.

### 4.14 Sisi web: reconnect, REST, demo

- **Reconnect**: `useLive` memulihkan `/ws` dengan jeda 1, 2, 5, 10 detik (`RECONNECT_MS`), direset ke 0 di `onopen`. Beda dengan server (4.6). `onclose` menyetel `connected=false` ("Connecting", tombol Clean now mati, kartu misi "Offline").
- **Setelah tersambung ulang**: `refresh()` memuat ulang status, job, alert, dan telemetri, jadi data yang terlewat selama putus terisi. `refresh()` juga dipanggil segera saat mount, tidak menunggu `/ws`, agar halaman tetap menampilkan data REST walau `/ws` diblokir.
- **Polling status** tiap 5 detik untuk kesehatan broker dan vision, yang bukan event `/ws`. Kegagalan polling diabaikan (`() => {}`).
- **Gambar AR**: kegagalan `getFrame` menampilkan alasan dari server dan mencoba lagi setelah `RETRY_MS = 2000`.
- **Demo**: tanpa jaringan sama sekali (2.8). Tidak ada reconnect, tidak ada polling.
- **Unmount**: `closed = true`, `clearTimeout/Interval`, `socket.close()`; mencegah reconnect setelah halaman dibuang.

---

## Cara menelusuri sendiri

Jalankan dari akar repo kecuali disebut lain.

1. Siapa yang mengirim perintah ke robot (harus hanya satu tempat):
   `grep -rn "Send(" server/ashserver` dan `grep -rn "link.send\|\.send(" server/ashserver`
2. Semua event yang masuk dan keluar mesin:
   `grep -n "^def _\|^class \|HANDLERS" server/ashserver/mission/machine.py`
3. Semua titik tempat pesan `/ws` dibuat (nama event dan bentuknya):
   `grep -rn "hub.publish\|hub.flow" server/ashserver`
4. Semua titik 409 dan 503 API:
   `grep -n "HTTPException" server/ashserver/api/routes.py`
5. Pagar keselamatan misi tanpa broker atau kamera (dari `server/`):
   `python -m unittest tests.test_mission tests.test_runner tests.test_sim -v`
   Seluruh tes server: `python -m unittest discover -s tests -t .`
6. Seluruh alur pesan MQTT dan format payload: `grep -n "ROBOT_TO_SERVER\|SERVER_TO_ROBOT" -r server/ashserver`, lalu bandingkan dengan `contracts/asyncapi.yaml` (tes `tests/test_contracts.py` menjaga keduanya sama).
7. Jalankan alur nyata di simulasi (dari `server/`): `python -m ashserver.preflight`, lalu `$env:ASH_SIM = '1'; python -m ashserver` di terminal 1 dan `python -m tools.watch --clean` di terminal 2. Bandingkan baris `MISSION ...` dan `cmd/goto` dengan diagram 3.1.
8. Reducer dan alur peramban (dari `web/`): `npm test` (Vitest: `state/live.test.ts`, `state/outcome.test.ts`, `ar/projection.test.ts`, `deck/slides.test.ts`, `demo/script.test.ts`). Lihat langsung tanpa server: buka `http://localhost:5173/?demo` setelah `npm run dev`.
