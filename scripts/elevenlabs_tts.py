#!/usr/bin/env python3
import os
import time
import rospy
from std_msgs.msg import String
from elevenlabs.client import ElevenLabs

AUDIO_TMP = "/tmp/junglebot_speech.mp3"

client = None


def callback(data):
    text = data.data.strip()
    if not text:
        return

    rospy.loginfo("[ElevenLabsTTS] Speaking (%d chars): %s", len(text), text)
    try:
        rospy.set_param("/robot_speaking", True)

        voice_id = rospy.get_param("~voice_id", "JBFqnCBsd6RMkjVDRZzb")  # George
        rospy.loginfo("[ElevenLabsTTS] Calling eleven_turbo_v2  voice=%s...", voice_id)
        t0 = time.time()

        audio_chunks = client.text_to_speech.convert(
            voice_id=voice_id,
            text=text,
            model_id="eleven_turbo_v2",
        )

        with open(AUDIO_TMP, "wb") as f:
            for chunk in audio_chunks:
                f.write(chunk)

        file_bytes = os.path.getsize(AUDIO_TMP)
        gen_elapsed = time.time() - t0
        rospy.loginfo("[ElevenLabsTTS] Generated in %.2fs  %d bytes, playing...",
                      gen_elapsed, file_bytes)

        ret = os.system(f"mpg321 {AUDIO_TMP} > /dev/null 2>&1")
        if ret != 0:
            rospy.logwarn("[ElevenLabsTTS] mpg321 exited with code %d", ret)
        rospy.loginfo("[ElevenLabsTTS] Playback done  total=%.2fs", time.time() - t0)

    except Exception as e:
        rospy.logerr("[ElevenLabsTTS] API error (%s): %s", type(e).__name__, e)

    finally:
        try:
            if os.path.exists(AUDIO_TMP):
                os.remove(AUDIO_TMP)
        except Exception:
            pass
        rospy.set_param("/robot_speaking", False)


def main():
    global client

    rospy.init_node("elevenlabs_tts", anonymous=True)

    api_key = os.getenv("ELEVENLABS_API_KEY")
    if not api_key:
        rospy.logfatal("[ElevenLabsTTS] ELEVENLABS_API_KEY not set in environment")
        raise SystemExit(1)

    client = ElevenLabs(api_key=api_key)
    rospy.set_param("/robot_speaking", False)
    rospy.Subscriber("gtts_input", String, callback)
    rospy.loginfo("[ElevenLabsTTS] Ready  voice=%s  model=eleven_turbo_v2",
                  rospy.get_param("~voice_id", "JBFqnCBsd6RMkjVDRZzb"))
    rospy.spin()


if __name__ == "__main__":
    main()
