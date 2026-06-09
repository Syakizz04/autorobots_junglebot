#!/usr/bin/env python
import rospy
from std_msgs.msg import String
from gtts import gTTS
import os


def callback(data):
    # Display received input
    rospy.loginfo("Input: %s", data.data)

    text = data.data
    fname = "/tmp/jungle_speech.mp3"

    try:
        # announce we are speaking so recogniser can mute
        rospy.set_param("/robot_speaking", True)

        tts = gTTS(text, lang='en')
        # Save audio and play (blocking)
        tts.save(fname)
        os.system(f"mpg321 {fname} > /dev/null 2>&1")

    except Exception as e:
        rospy.logerr(f"TTS playback error: {e}")

    finally:
        # cleanup and clear speaking flag
        try:
            if os.path.exists(fname):
                os.remove(fname)
        except Exception:
            pass
        rospy.set_param("/robot_speaking", False)


def googletts():
    rospy.init_node('googletts', anonymous=True)

    # ensure flag is cleared at startup
    rospy.set_param("/robot_speaking", False)

    rospy.Subscriber("gtts_input", String, callback)

    rospy.spin()


if __name__ == '__main__':
    googletts()
