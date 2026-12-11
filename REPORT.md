# Project Report: Event-Driven Streaming Multimodal Voice Agent

## 1. Problem Statement & Approach
Real-time multimodal voice assistants fail when they wait for full utterances, full model generations, or full audio synthesis before responding, or when user interruptions leave stale audio/tasks running. This project implements an event-driven streaming architecture over WebSockets (`/ws`) using Python `asyncio` and FastAPI.

## 2. System Design & Key Modules
- **Streaming Audio & Turn Detection (`phase1_vad.py`):** Processes incoming `16 kHz` mono `int16` PCM chunks incrementally using RMS energy and a hangover window to detect `speech_start` and `speech_end` without waiting for external batch uploads.
- **Dynamic Visual Downsampling & Filtering (`phase2_vision.py`):** Decodes incoming base64 JPEG frames into RGB arrays, compares downsampled `32x32` representations against `min_change=0.04`, and retains a bounded buffer (`max_frames=4`) so static frames do not flood model context.
- **Chunk-by-Chunk Streaming & Multi-Turn Stability (`phase3_pipeline.py`, `phase4_server.py`):** Streams audio chunks into an `asyncio.Queue` drained by a dedicated `sender_loop`, while a background `worker_task` runs each turn. When `speech_start` arrives during active speech output or generation, `barge_in()` sets `stop_event`, drains `audio_queue`, cancels `worker_task`, resets playback state, and emits `{"event": "stop_audio"}`.

## 3. Experimental Results
- **Single-Turn & Barge-In (`test_client.py`):** Achieved `173.1 ms` first audio chunk latency (`< 500.0 ms` target), completed turns with `{"event": "done"}`, and triggered `stop_audio` in `1.0 ms` (`< 150.0 ms` target).
- **Multi-Turn Recovery (`test_multiturn.py`):** Verified `Normal Turn -> Barge-In -> Normal Turn` over WebSocket with `171.6 ms` and `160.4 ms` TTFAB values and zero unhandled Uvicorn tracebacks or `WinError 64` / `ConnectionResetError` crashes.
- **Hardware Integration (`live_hardware_client.py`):** Wired live `sounddevice` microphone capture and `opencv-python` webcam frame encoding/decoding to `/ws`.

## 4. Current Scope & Next Steps
- **Current scope:** Transport, VAD segmentation, visual change filtering/buffering, chunked queue streaming, and sub-150ms barge-in cancellation are validated; `VoicePipeline` uses simulated streaming generation/synthesis placeholders for deterministic latency measurement.
- **Next steps:** Plug live streaming VLM and TTS APIs/models into `phase3_pipeline.py` and persist structured multi-turn conversation history across turns.
