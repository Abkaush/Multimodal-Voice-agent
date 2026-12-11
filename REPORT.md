# Project Report: Real-Time Multimodal Voice Agent (`voice_agent_project`)

---

## 1) Problem Statement & Approach

Traditional turn-based voice assistants wait until a user finishes speaking, wait for a full model response, and render an entire audio reply before playing anything. This design adds noticeable response delay, floods context memory with redundant camera frames, and fails to cut off speech cleanly when a user interrupts mid-sentence.

To address this, the project uses an event-driven, real-time architecture over WebSockets (`ws://127.0.0.1:8000/ws`) with Python `asyncio`:
* **Continuous bidirectional streaming:** Microphone audio chunks (`16 kHz`, mono `int16`) and base64-encoded JPEG webcam frames arrive concurrently over a single socket while reply audio chunks stream back incrementally.
* **Selective visual buffering:** Incoming camera frames are downsampled and filtered by frame-to-frame difference so static or near-identical frames are dropped and only a small recent window is retained.
* **Immediate barge-in cancellation:** When new speech begins while audio is streaming, an event flag stops generation, drains queued audio chunks, cancels active reply work, and notifies the client to clear its playback buffer.

---

## 2) System Design & Key Modules

* **`phase1_vad.py` (Voice Activity Detector):** Evaluates incoming `16 kHz` mono `int16` audio slices using root-mean-square (RMS) energy and a hangover window to detect speech start, brief pauses, and turn completion (`speech_end`).
* **`phase2_vision.py` (Smart Camera Filter):** Resizes frames to `32x32` for fast comparison, ignores frames below a change threshold (`min_change=0.04`), and keeps at most `4` recent key frames (`max_frames=4`).
* **`phase3_pipeline.py` (Streaming Reply Pipeline):** Reads buffered visual frames at turn end and yields reply audio chunks incrementally rather than waiting to build a complete response.
* **`phase4_server.py` (FastAPI WebSocket Server):** Coordinates concurrent receive/send loops per connection, tracks turn state, streams binary audio chunks and JSON control events (`done`, `stop_audio`), and runs `barge_in()` on interruption.
* **`live_hardware_client.py` (Hardware Client):** Captures live microphone audio via `sounddevice` and webcam frames via OpenCV (`cv2`), sends them over WebSocket, logs `[CAM]`, `[AUDIO]`, `[EVENT]`, `[BARGE-IN]`, and `[TURN DONE]`, and exits cleanly on `Ctrl + C`.
* **`test_client.py`, `test_multiturn.py`, `benchmark.py` (Verification & Benchmarking):** Automated WebSocket clients that test first-chunk arrival time, barge-in stop time, multi-turn recovery, and latency metrics.
* **`requirements.txt`, `.gitignore`, `README.md`, `REPORT.md` (Packaging & Docs):** Dependency list, Git exclusion rules, quick-start guide, and technical report.

---

## 3) Experimental Results

Automated WebSocket verification against `phase4_server.py` was evaluated against target thresholds of `< 500 ms` for Time to First Audio Byte (TTFAB) and `< 150 ms` for barge-in stop latency:

| Metric / Scenario | Measured Result | Target Threshold | Status |
| :--- | :--- | :--- | :--- |
| **Time to First Audio Byte (TTFAB)** | `160.4–173.1 ms` | `< 500 ms` | Passed |
| **Barge-In Stop Latency (`stop_audio`)** | `1.0 ms` | `< 150 ms` | Passed |
| **Multi-Turn Recovery (`test_multiturn.py`)** | Normal turn -> barge-in -> normal turn completed cleanly | Zero unhandled server crashes or stuck state | Passed |
| **Live Hardware Stream (`live_hardware_client.py`)** | `[CAM]` frame sends, `[AUDIO]` chunks, `done`, `stop_audio`, and clean `Ctrl + C` exit verified | End-to-end local stream without tracebacks | Passed |

---

## 4) Current Scope & Next Steps

### Current Scope
* The real-time WebSocket transport, energy/hangover voice activity detection, `32x32` pixel-change frame filtering (`min_change=0.04`, `max_frames=4`), chunked audio streaming, barge-in cancellation, hardware client, and automated test suite are implemented and verified.
* Reply audio generation in `phase3_pipeline.py` currently uses lightweight simulated/placeholder audio chunk streaming so latency and barge-in behavior can be tested deterministically without external API delays.

### Next Steps
* Connect `phase3_pipeline.py` to a live speech-to-text, vision-language, and streaming text-to-speech backend while keeping TTFAB and barge-in latency inside budget.
* Add real audio playback on the client side alongside buffer clearing on `stop_audio`.
* Expand automated tests to cover network drops, slow clients, and varying lighting or camera motion conditions.

---

## 5) How Things Work

1. **Audio & video enter over `/ws`:** The client sends binary `16 kHz` mono `int16` PCM audio chunks and JSON messages containing base64 JPEG camera frames.
2. **Voice detector tracks speech boundaries:** `SimpleVAD` checks each audio chunk's loudness and waits through a short hangover window before declaring a turn finished.
3. **Vision buffer keeps only meaningful updates:** `SmartFrameBuffer` compares a `32x32` version of each new frame against the last kept frame; small changes are skipped and older frames beyond `max_frames=4` are dropped.
4. **Reply streams in small pieces:** Once `speech_end` occurs, the pipeline reads the latest buffered frames and emits audio chunks one by one over the WebSocket, ending with `{"event": "done"}`.
5. **Barge-in cuts off active replies:** If speech starts again before `done` is sent, `barge_in()` flips the stop signal, clears unsent chunks, cancels the active reply task, and sends `{"event": "stop_audio"}` so the client drops buffered audio immediately.

---

## 6) What Are the Meaning of Technical Terms

* **WebSocket (`/ws`):** A persistent two-way network connection between client and server that lets both sides send audio, video frames, and status messages continuously without reopening a connection each time.
* **`asyncio`:** A Python concurrency model that runs multiple waiting tasks (reading mic input, sending camera frames, receiving replies, and handling interruptions) smoothly on one thread.
* **PCM16 (`16 kHz`, mono `int16`):** Uncompressed raw digital audio sampled `16,000` times per second (`16 kHz`), in a single channel (`mono`), stored as `16`-bit signed integers (`int16`).
* **RMS (Root Mean Square):** A measure of average signal loudness/energy computed from audio sample values.
* **VAD (Voice Activity Detector) & Hangover:** Logic that separates speech from silence; **hangover** keeps a "speaking" state active for a brief grace period across short pauses or breaths so sentences do not chop mid-thought.
* **TTFAB (Time to First Audio Byte):** The elapsed time from when a user finishes speaking (`speech_end`) until the first reply audio chunk arrives at the client.
* **Barge-In:** Interrupting the assistant with your voice while it is still generating or streaming a reply, forcing it to stop and listen to the new input.
* **Base64 JPEG:** A JPEG-compressed image encoded as plain ASCII text so it can be sent cleanly inside a JSON WebSocket message.

---

## 7) How Are They Combinedly Used, Step by Step

1. **Startup:** Uvicorn starts `phase4_server:app` on `127.0.0.1:8000`, and `live_hardware_client.py` opens a WebSocket connection to `ws://127.0.0.1:8000/ws` and starts three concurrent tasks: microphone sender, camera sender, and event receiver.
2. **Live camera feed:** Every interval, `live_hardware_client.py` grabs a webcam frame, encodes base64 JPEG, sends `{"type": "frame", "data": ...}`, and `phase4_server.py` passes it to `SmartFrameBuffer` (`32x32` diff check, `min_change=0.04`, `max_frames=4`).
3. **User speaks and pauses:** `live_hardware_client.py` streams `30 ms` (`480` samples / `960` bytes) PCM16 chunks; `SimpleVAD` detects `speech_start`, waits through brief silences using hangover, and emits `speech_end`.
4. **Streaming reply:** On `speech_end`, `phase4_server.py` starts a reply task using `phase3_pipeline.py` and the latest buffered frames, streaming binary audio chunks to `event_receiver` and finishing with `{"event": "done"}`.
5. **User interrupts mid-reply:** If `SimpleVAD` sees `speech_start` while a reply is active, `phase4_server.py` calls `barge_in()`, clears pending audio, cancels the active reply task, and sends `{"event": "stop_audio"}`; `event_receiver` clears its receive buffer and logs `[BARGE-IN]`.
6. **Next turn & shutdown:** The connection stays open for follow-up turns, and pressing `Ctrl + C` stops the client tasks cleanly without server crashes.

---

## 8) What Did I Learn

* **Streaming beats waiting:** Sending audio in small chunks keeps initial response times around `160.4–173.1 ms` instead of blocking on a full response first.
* **Lightweight filtering protects real-time loops:** Downsampling to `32x32` and capping buffered frames at `4` keeps vision handling fast and bounded while frames arrive continuously.
* **Barge-in needs coordinated state:** Stopping playback cleanly requires more than just ignoring incoming text—it requires setting a stop flag, clearing queued chunks, cancelling the in-flight task, and notifying the client (`1.0 ms` stop latency in tests).
* **Separating core modules from hardware/test clients makes debugging easier:** Testing logic first with `test_client.py` and `test_multiturn.py` isolates timing and state bugs before adding real microphone and webcam hardware via `live_hardware_client.py`.

---

## 9) How to Improve the Project

* **Plug in real AI models:** Replace placeholder streaming in `phase3_pipeline.py` with streaming speech recognition, a multimodal/language model that inspects the `4` buffered frames, and low-latency streaming text-to-speech.
* **Add live speaker playback & echo handling:** Play incoming PCM16 chunks through `sounddevice` on the client and add acoustic echo cancellation / input gating so speaker audio does not accidentally re-trigger `SimpleVAD` as barge-in.
* **Make thresholds configurable:** Expose VAD energy/hangover thresholds, camera FPS, and `SmartFrameBuffer` (`min_change`, `max_frames`) via environment variables or config settings.
* **Add reconnect and error telemetry:** Handle transient WebSocket disconnects gracefully and log per-turn timing metrics automatically.

---

## 10) How Can a Person Test When They Want to Test & How Will They Check the Output

### Steps to Test
1. Open PowerShell in the `voice_agent_project` folder and activate `.venv`:
       cd "G:\Abhay.m Backup 20-11-26\IIT B\4th YEAR\1st Sem\TopCoder\voice_agent_project"
       .\.venv\Scripts\Activate.ps1
2. Start the server in **Terminal 1**:
       python -m uvicorn phase4_server:app --host 127.0.0.1 --port 8000
3. In **Terminal 2** (with `.venv` activated), run one or more of the following:
   * Automated speed & barge-in test: `python .\test_client.py`
   * Automated multi-turn test: `python .\test_multiturn.py`
   * Benchmark script: `python .\benchmark.py`
   * Live microphone & webcam test: `python .\live_hardware_client.py` (move in front of the camera, speak and pause for a normal turn, speak while chunks arrive to barge in, do another turn, then press `Ctrl + C`).

### How to Check the Output
* **Terminal 1 (Server):** Confirm Uvicorn starts on `http://127.0.0.1:8000` and stays free of Python tracebacks or unhandled socket crashes during tests, barge-ins, and `Ctrl + C`.
* **Automated tests (`test_client.py`, `test_multiturn.py`, `benchmark.py`):** Confirm TTFAB stays around `160.4–173.1 ms` (`< 500 ms`), barge-in stop stays around `1.0 ms` (`< 150 ms`), and multi-turn runs finish cleanly.
* **Live hardware client (`live_hardware_client.py`):** Look for `[CAM] Sent ... camera frames` when moving in front of the camera, `[AUDIO] First chunk ...` and `[AUDIO] Chunk #... arriving...` after speaking and pausing, `[EVENT] {'event': 'done'}` and `[TURN DONE] ...` on normal completion, `[EVENT] {'event': 'stop_audio'}` and `[BARGE-IN] ... playback buffer cleared.` when interrupting mid-stream, and `Exited cleanly.` after `Ctrl + C`.