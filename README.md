# Real-Time Multimodal Voice Agent (`voice_agent_project`)

A real-time, two-way voice and camera assistant pipeline over WebSockets that listens to speech, filters camera frames, streams audio replies piece by piece, and stops playback immediately when interrupted.

---

## 1) What Each File Does

### Core App Files
* **`phase1_vad.py` (Voice Detector):** Listens to microphone audio in small slices and detects when you start talking, pause briefly, or finish a turn.
* **`phase2_vision.py` (Smart Camera Filter):** Shrinks incoming camera frames, skips frames that barely changed, and keeps only a few recent frames in memory.
* **`phase3_pipeline.py` (Reply Generator):** Grabs the latest saved camera frames when you finish speaking and streams audio reply chunks back piece by piece.
* **`phase4_server.py` (Main Server & Stop Button):** Keeps the live WebSocket connection open, sends outgoing audio chunks, and triggers an immediate stop when you interrupt mid-reply.

### Test & Hardware Client Files
* **`live_hardware_client.py` (Real Mic & Camera Client):** Connects your live microphone and webcam to the server so you can speak, move in front of the camera, interrupt live replies, and exit cleanly.
* **`test_client.py` (Speed & Stop Check):** Runs an automated check for first-reply speed and interruption stop speed.
* **`test_multiturn.py` (Back-and-Forth Check):** Tests a normal turn, a mid-reply interruption, and another normal turn to verify clean recovery.
* **`benchmark.py` (Performance Measurer):** Runs timed checks to collect response and stop speed measurements.

### Setup & Documentation Files
* **`requirements.txt` (Package List):** Lists the Python packages required to run the project.
* **`.gitignore` (Clean-Up Filter):** Excludes temporary, cache, and local environment folders from Git commits.
* **`README.md` (Project Guide):** Explains the files, setup and run steps, expected outputs, how to verify it works, and the tech stack.
* **`REPORT.md` (Project Report):** Documents system behavior, benchmark results, current scope, and next steps.

---

## 2) How Someone Is Supposed to Run It (With Steps)

1. **Open the project folder in PowerShell:**
       cd "G:\Abhay.m Backup 20-11-26\IIT B\4th YEAR\1st Sem\TopCoder\voice_agent_project"

2. **Create and activate a virtual environment (if not already set up):**
       python -m venv .venv
       .\.venv\Scripts\Activate.ps1

3. **Install dependencies:**
       pip install -r requirements.txt

4. **Start the server in Terminal 1:**
       python -m uvicorn phase4_server:app --host 127.0.0.1 --port 8000

5. **Run automated checks or the live hardware client in Terminal 2** (with `.venv` activated):
   * Speed & stop check: `python .\test_client.py`
   * Multi-turn recovery check: `python .\test_multiturn.py`
   * Live mic & webcam client: `python .\live_hardware_client.py`

---

## 3) What Output to Look For & How to Load It

### How to Load / Start the System
* **Server:** Load `phase4_server:app` through `uvicorn` on `127.0.0.1:8000` (connects over WebSocket at `ws://127.0.0.1:8000/ws`).
* **Clients & tests:** Run `test_client.py`, `test_multiturn.py`, `benchmark.py`, or `live_hardware_client.py` directly with Python while the server is running.

### What Output to Look For
* **Server startup (Terminal 1):** Uvicorn starts cleanly on `[http://127.0.0.1:8000](http://127.0.0.1:8000)` with no import errors or crash tracebacks.
* **Automated tests (`test_client.py` & `test_multiturn.py`):** First audio chunk arrives quickly (`~160.4–173.1 ms` measured, well under `500 ms`), interruption stop triggers quickly (`~1.0 ms` measured, well under `150 ms`), and turns complete cleanly.
* **Live hardware client (`live_hardware_client.py`):**
  * Connection banner appears on startup.
  * `[CAM] Sent ... camera frames` appears as webcam frames are sent.
  * `[AUDIO] First chunk ...` and `[AUDIO] Chunk #... arriving...` appear after you speak and pause.
  * `[EVENT] {'event': 'done'}` and `[TURN DONE] ...` appear when a reply finishes normally.
  * `[EVENT] {'event': 'stop_audio'}` and `[BARGE-IN] ... playback buffer cleared.` appear when you speak over an active reply.
  * Pressing `Ctrl + C` prints `Exited cleanly.`.

---

## 4) How a Person Would Know It's Working

* **Fast first reply:** After you speak and pause, audio chunks begin arriving almost right away (`~160–173 ms` in tests) instead of making you wait for a long full reply first.
* **Camera frames flow without stalling:** Moving in front of the webcam produces `[CAM]` send updates in `live_hardware_client.py` while voice turns continue smoothly.
* **Instant interruption:** Speaking while reply chunks are coming in triggers `stop_audio` and clears the client buffer right away (`~1.0 ms` stop latency in tests), and a follow-up turn still works afterward.
* **Clean server logs:** Terminal 1 stays free of unhandled crashes, socket errors, or tracebacks during turns, interruptions, and `Ctrl + C` shutdown.

---

## 5) The Tech Stack Used

* **Language & Runtime:** Python with `asyncio` for concurrent handling of audio, video, and reply streaming.
* **Web Server & Real-Time Transport:** FastAPI, Uvicorn, and WebSockets (`/ws`).
* **Audio Capture & Voice Detection:** Raw `16 kHz` mono `int16` audio chunks, energy-based voice activity detection with hangover (`phase1_vad.py`), and `sounddevice` in `live_hardware_client.py`.
* **Camera & Vision Filtering:** OpenCV (`opencv-python`) for webcam capture and JPEG encoding, paired with downsampled frame-change filtering and a bounded recent-frame buffer (`phase2_vision.py`).
* **Testing & Documentation:** Automated test and benchmark scripts (`test_client.py`, `test_multiturn.py`, `benchmark.py`), `requirements.txt`, `README.md`, `REPORT.md`, and Git.