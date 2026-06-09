#!/usr/bin/env python3
import threading
import time

import pyaudio
import rospy
import speech_recognition as sr
from std_msgs.msg import String

try:
    from pynput import keyboard as pynput_kb
    PYNPUT_AVAILABLE = True
except ImportError:
    PYNPUT_AVAILABLE = False

SAMPLE_RATE  = 16000
SAMPLE_WIDTH = 2        # paInt16 = 2 bytes
CHUNK        = 1024


class PushToTalkSR:
    def __init__(self):
        rospy.init_node("googlesr", anonymous=True)
        self.pub = rospy.Publisher("google_sr", String, queue_size=10)

        self.last_result          = ""
        self.last_publish_time    = 0
        self.min_publish_interval = 1.5

        self._key_held   = threading.Event()
        self._pa         = pyaudio.PyAudio()
        self._recognizer = sr.Recognizer()

        if PYNPUT_AVAILABLE:
            self._listener = pynput_kb.Listener(
                on_press=self._on_press,
                on_release=self._on_release,
                suppress=False,
            )
            self._listener.start()
            rospy.loginfo("[SR] Push-to-talk ready — hold SPACE to speak")
        else:
            rospy.logwarn("[SR] pynput not installed — falling back to always-on STT")

        rospy.set_param("/wake_word_armed", True)

    # ── keyboard callbacks ────────────────────────────────────────────

    def _on_press(self, key):
        if key == pynput_kb.Key.space:
            if not rospy.get_param("/robot_speaking", False):
                self._key_held.set()

    def _on_release(self, key):
        if key == pynput_kb.Key.space:
            self._key_held.clear()

    # ── recording ─────────────────────────────────────────────────────

    def _record_while_held(self):
        stream = self._pa.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=CHUNK,
        )
        rospy.loginfo("[SR] Recording...")
        frames = []
        try:
            while self._key_held.is_set() and not rospy.is_shutdown():
                data = stream.read(CHUNK, exception_on_overflow=False)
                frames.append(data)
        finally:
            stream.stop_stream()
            stream.close()

        if not frames:
            return None
        return sr.AudioData(b"".join(frames), SAMPLE_RATE, SAMPLE_WIDTH)

    def _recognise_and_publish(self, audio):
        if rospy.get_param("/robot_speaking", False):
            rospy.loginfo("[SR] Discarded — robot speaking")
            return
        try:
            result = self._recognizer.recognize_google(audio).strip()
            rospy.loginfo("[SR] Recognised: %s", result)
            now = time.time()
            if (result
                    and result != self.last_result
                    and (now - self.last_publish_time) > self.min_publish_interval):
                self.pub.publish(result)
                self.last_result       = result
                self.last_publish_time = now
        except sr.UnknownValueError:
            rospy.loginfo("[SR] Speech not understood")
        except sr.RequestError as e:
            rospy.logerr("[SR] Google STT error: %s", e)

    # ── main loops ────────────────────────────────────────────────────

    def _run_push_to_talk(self):
        while not rospy.is_shutdown():
            if not self._key_held.wait(timeout=0.1):
                continue

            if rospy.get_param("/robot_speaking", False):
                self._key_held.clear()
                continue

            audio = self._record_while_held()
            rospy.loginfo("[SR] Key released, recognising...")

            if audio is None or len(audio.get_raw_data()) < SAMPLE_RATE * SAMPLE_WIDTH * 0.3:
                rospy.loginfo("[SR] Audio too short, ignoring")
                continue

            self._recognise_and_publish(audio)

    def _run_always_on(self):
        mic = sr.Microphone()
        was_speaking = False
        with mic as source:
            self._recognizer.adjust_for_ambient_noise(source, duration=1)

        while not rospy.is_shutdown():
            try:
                if rospy.get_param("/robot_speaking", False):
                    time.sleep(0.2)
                    was_speaking = True
                    continue

                if was_speaking:
                    rospy.loginfo("[SR] Post-speech cooldown...")
                    time.sleep(1.0)
                    was_speaking = False
                    continue

                rospy.loginfo("[SR] Listening...")
                with mic as source:
                    audio = self._recognizer.listen(source, timeout=5, phrase_time_limit=5)

                if rospy.get_param("/robot_speaking", False):
                    was_speaking = True
                    continue

                self._recognise_and_publish(audio)

            except sr.WaitTimeoutError:
                pass
            except rospy.ROSInterruptException:
                break
            except Exception as e:
                rospy.logerr("[SR] Error: %s", e)
                time.sleep(0.5)

    # ── entry point ───────────────────────────────────────────────────

    def run(self):
        if PYNPUT_AVAILABLE:
            self._run_push_to_talk()
        else:
            self._run_always_on()

    def cleanup(self):
        if hasattr(self, "_listener"):
            self._listener.stop()
        self._pa.terminate()


if __name__ == "__main__":
    node = PushToTalkSR()
    try:
        node.run()
    finally:
        node.cleanup()
