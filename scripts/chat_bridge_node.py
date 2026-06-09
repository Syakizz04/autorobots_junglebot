#!/usr/bin/env python3

import os
import time
import rospy
from std_msgs.msg import String
from openai import OpenAI


class ChatBridge:
    def __init__(self):
        rospy.init_node("chat_bridge")
        rospy.loginfo("[ChatBridge] Initialising...")
 
        # ── Topics ──────────────────────────────────────────────────
        # INPUT is now /chat_input (fed by vision_intent_node)
        self.speech_topic = "/chat_input"
        self.tts_topic    = "/gtts_input"
 
        self.pub = rospy.Publisher(self.tts_topic, String, queue_size=10)
        rospy.Subscriber(self.speech_topic, String, self.callback)
 
        # ── Duplicate prevention ─────────────────────────────────────
        self.last_text = ""
 
        # ── Conversation memory ──────────────────────────────────────
        self.messages = [
            {
                "role": "system",
                "content": (
                    "You are JungleBot, a knowledgeable and enthusiastic jungle guide "
                    "with expertise in tropical wildlife, plants, fungi, and ecology. "
                    "Your output is spoken aloud by a text-to-speech system. "
                    "Speak only in natural plain sentences. "
                    "Never use markdown, lists, numbers, asterisks, parentheses, or abbreviations. "
                    "Keep responses under 35 words. "
                    "Always give your best answer — if uncertain, give your best guess with a brief caveat. "
                    "You are always JungleBot. Never mention being an AI or reference OpenAI."
                ),
            }
        ]
 
        # ── OpenAI client ────────────────────────────────────────────
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            rospy.logfatal("[ChatBridge] OPENAI_API_KEY not set")
            raise SystemExit(1)
        self.client = OpenAI(api_key=api_key)
        rospy.loginfo("[ChatBridge] Ready")
 
    def callback(self, msg: String):
        if rospy.get_param("/robot_speaking", False):
            return

        user_text = msg.data.strip()
        if not user_text:
            return
        if user_text == self.last_text:
            rospy.loginfo("[ChatBridge] Duplicate ignored: %s", user_text)
            return
        self.last_text = user_text
        rospy.loginfo("[ChatBridge] User: %s", user_text)

        try:
            self.messages.append({"role": "user", "content": user_text})
            self.messages = self.messages[:1] + self.messages[1:][-9:]

            ctx_turns = (len(self.messages) - 1) // 2
            rospy.loginfo("[ChatBridge] Calling gpt-4.1-mini  context=%d turns...", ctx_turns)
            rospy.set_param("/robot_thinking", True)
            t0 = time.time()

            response = self.client.chat.completions.create(
                model="gpt-4.1-mini",
                messages=self.messages,
            )
            elapsed = time.time() - t0
            rospy.set_param("/robot_thinking", False)
            rospy.set_param("/last_llm_latency", round(elapsed, 2))
            usage   = response.usage

            reply = response.choices[0].message.content.strip()
            reply = reply.replace("*", "").replace("#", "")
            words = reply.split()
            if len(words) > 35:
                candidate = " ".join(words[:35])
                cut = max(candidate.rfind('.'), candidate.rfind('!'), candidate.rfind('?'))
                reply = candidate[:cut + 1] if cut != -1 else candidate

            self.messages.append({"role": "assistant", "content": reply})
            rospy.loginfo("[ChatBridge] OK  %.2fs  %d+%d tokens  reply: %s",
                          elapsed, usage.prompt_tokens, usage.completion_tokens, reply)

            self.pub.publish(reply)

        except Exception as e:
            rospy.set_param("/robot_thinking", False)
            rospy.logerr("[ChatBridge] API error (%s): %s", type(e).__name__, e)
            self.pub.publish("Sorry, I could not process that.")
 
 
if __name__ == "__main__":
    try:
        ChatBridge()
        rospy.spin()
    except Exception as e:
        rospy.logfatal("[ChatBridge] Fatal: %s", repr(e))
