# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this package is

`jupiter_chat_bridge` is a ROS Noetic package for a jungle tour-guide robot ("JungleBot"). It wires together speech recognition, an LLM (cloud OpenAI or local Ollama), optional camera-based vision, and text-to-speech into a pipeline of ROS nodes.

## Environment setup (required in every terminal)

```bash
source /opt/ros/noetic/setup.bash
source ~/catkin_ws/devel/setup.bash
```

## Build

```bash
cd ~/catkin_ws
catkin_make
```

All scripts in `scripts/` are Python 3 and do not require compilation, but `catkin_make` is needed after package changes.

## Running

**Cloud mode (one command):**
```bash
export OPENAI_API_KEY="..."
roslaunch jupiter_chat_bridge start.launch
```

**Local/offline mode (Ollama — requires `ollama serve` with `llama3.2:1b` pulled):**
```bash
roscore &
rosrun jupiter_chat_bridge google_sr.py
rosrun jupiter_chat_bridge chat_bridge_local_node.py
rosrun jupiter_chat_bridge google_tts.py
```

Individual nodes can also be run with `rosrun jupiter_chat_bridge <script>.py`.

## Architecture

### Node pipeline (cloud mode)

```
Microphone
  → google_sr.py          (Google STT → publishes /google_sr)
  → vision_intent_node.py (intent router — subscribes /google_sr)
      ├─ visual query?  → gpt-4o-mini + camera frame → /gtts_input
      └─ text query?    → /chat_input
  → chat_bridge_node.py   (subscribes /chat_input → gpt-4.1-mini → /gtts_input)
  → google_tts.py         (subscribes /gtts_input → gTTS + mpg321 playback)
  → robot_dashboard.py    (PyQt5 GUI — subscribes all topics, read-only)
```

### Key ROS topics

| Topic | Type | Purpose |
|---|---|---|
| `/google_sr` | `std_msgs/String` | Raw STT output; also re-published by `chat_bridge_node` so the dashboard shows user speech |
| `/chat_input` | `std_msgs/String` | Text queries forwarded to the chat LLM |
| `/gtts_input` | `std_msgs/String` | Text to be spoken by TTS |
| `/usb_cam/image_raw` | `sensor_msgs/Image` | Camera feed (from `usb_cam` node) |
| `/vision_snapshot` | `sensor_msgs/Image` | Single frame captured at moment of visual query |

### Global ROS parameter

`/robot_speaking` (bool) — acts as a mute gate. Set to `True` by any node that is about to produce audio; `google_sr.py` skips listening while it is `True`. All nodes that publish to `/gtts_input` set this param before publishing and clear it after a 0.5 s delay. `google_tts.py` also sets/clears it around actual playback.

### Intent routing in `vision_intent_node.py`

Two-stage classification:
1. Keyword match against `VISUAL_KEYWORDS` list.
2. If no keyword match, DistilBERT zero-shot classifier (`typeform/distilbert-base-uncased-mnli`) with threshold `ZS_THRESHOLD = 0.70`. Classifier loads asynchronously on startup; keyword-only mode is active until it is ready.

Visual queries trigger `_vision_pipeline()` in a daemon thread: captures a JPEG from the latest camera frame, base64-encodes it, sends to `gpt-4o-mini` with `detail: low`, and publishes directly to `/gtts_input` (bypassing `chat_bridge_node`).

### Conversation memory

`chat_bridge_node.py` and `chat_bridge_local_node.py` keep a rolling window of the last 10 messages (`self.messages[-10:]`) including the system prompt, so context is maintained within a session.

### Duplicate suppression

All subscriber callbacks store `self.last_text` and silently drop repeated identical inputs. `google_sr.py` additionally enforces a `min_publish_interval = 1.5 s` between publishes.

### Local mode (`chat_bridge_local_node.py`)

Uses the OpenAI SDK pointed at `http://localhost:11434/v1` with `api_key="ollama"` (ignored by Ollama). Subscribes directly to `/google_sr` instead of `/chat_input` — it does not integrate with the vision pipeline. No `OPENAI_API_KEY` needed.

## External dependencies (Python)

- `openai` — cloud LLM and vision API
- `speech_recognition` — Google STT (`sr.Recognizer`, `sr.Microphone`)
- `gtts` — Google Text-to-Speech synthesis
- `cv2`, `cv_bridge` — camera frame handling
- `transformers` — DistilBERT zero-shot classifier
- `PyQt5`, `psutil` — dashboard GUI and system metrics
- `mpg321` — system binary used by `google_tts.py` to play audio

## USB camera

The `start.launch` defaults to `/dev/video2` with YUYV format at 640×480. Adjust `video_device` in `launch/start.launch` for a different device index.
