# Jupiter Tour Guide Robot — `jupiter_chat_bridge`

JungleBot: listens to speech, sees through a USB camera, answers with an LLM
(cloud OpenAI or local Ollama), and speaks back with Google TTS.

> In **every** new terminal, run this first:
> ```bash
> source /opt/ros/noetic/setup.bash
> source ~/catkin_ws/devel/setup.bash
> ```

---

## Option A — One launch (cloud, recommended)

**Terminal 1** — everything
```bash
export OPENAI_API_KEY="your-api-key-here"
roslaunch jupiter_chat_bridge start.launch
```

---

## Option B — Manual nodes (cloud / OpenAI)

**Terminal 1** — ROS master
```bash
roscore
```

**Terminal 2** — camera
```bash
roslaunch jupiter_chat_bridge usb_cam_headless.launch
```

**Terminal 3** — speech recognition
```bash
rosrun jupiter_chat_bridge google_sr.py
```

**Terminal 4** — vision router
```bash
export OPENAI_API_KEY="your-api-key-here"
rosrun jupiter_chat_bridge vision_intent_node.py
```

**Terminal 5** — chat bridge
```bash
export OPENAI_API_KEY="your-api-key-here"
rosrun jupiter_chat_bridge chat_bridge_node.py
```

**Terminal 6** — text-to-speech
```bash
rosrun jupiter_chat_bridge google_tts.py
```

**Terminal 7** — dashboard
```bash
rosrun jupiter_chat_bridge robot_dashboard.py
```

---

## Option C — Offline (local Ollama)

> First make sure Ollama is running: `ollama serve` with `ollama pull llama3.2:1b` done.

**Terminal 1** — ROS master
```bash
roscore
```

**Terminal 2** — speech recognition
```bash
rosrun jupiter_chat_bridge google_sr.py
```

**Terminal 3** — chat bridge (local)
```bash
rosrun jupiter_chat_bridge chat_bridge_local_node.py
```

**Terminal 4** — text-to-speech
```bash
rosrun jupiter_chat_bridge google_tts.py
```
