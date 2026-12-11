# Real-Time Event-Driven Multimodal Voice Agent

An asyncio and FastAPI WebSocket pipeline that streams microphone PCM16 audio and camera frames, filters redundant visual frames before context ingestion, streams audio chunks incrementally, and cancels active generation and playback on mid-turn user interruption (barge-in).

## Architecture Overview

- phase1_vad.py: Streaming Voice Activity Detection (SimpleVAD) using RMS energy and hangover logic to emit speech_start and speech_end events.
- phase2_vision.py: Frame downsampling (32x32 comparison thumbnail), frame-diff filtering (min_change=0.04), and a bounded frame buffer (max_frames=4) to prevent context window bloat.
- phase3_pipeline.py: Streaming response and audio chunk producer with asyncio.Event (stop_event) cancellation support.
- phase4_server.py: FastAPI /ws WebSocket server coordinating vad, cam_buf, audio_queue, sender_loop, worker_task, and immediate barge_in() cleanup.
- test_client.py and test_multiturn.py: Automated single-turn, barge-in, and multi-turn recovery tests.
- live_hardware_client.py: Live sounddevice (16 kHz mono int16 PCM) and opencv-python (cv2) WebSocket client.

## Setup

1. Create and activate a virtual environment, then install dependencies from requirements.txt.

## Running the Server and Tests

1. Start the WebSocket server: python -m uvicorn phase4_server:app --host 127.0.0.1 --port 8000
2. Run test_client.py and test_multiturn.py in a second terminal.
3. Optionally run live_hardware_client.py for live microphone and webcam streaming.

## Measured Benchmarks

- Time to First Audio Byte (TTFAB): 160.4 ms to 173.1 ms (target less than 500.0 ms)
- Barge-In Stop Signal (stop_audio): 1.0 ms (target less than 150.0 ms)
