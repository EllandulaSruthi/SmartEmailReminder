from plyer import notification
import pyttsx3
import time


class Notifier:

    def __init__(self):
        self.engine = pyttsx3.init()

        self.engine.setProperty(
            "rate",
            180
        )

        self.engine.setProperty(
            "volume",
            1.0
        )

        voices = self.engine.getProperty(
            "voices"
        )

        if voices:
            self.engine.setProperty(
                "voice",
                voices[0].id
            )

    def notify(self, title, message):

        # Keep Windows notification text short.
        # This prevents the Plyer 64-character error.
        short_title = str(title)[:60]
        short_message = str(message)[:250]

        try:

            notification.notify(
                title=short_title,
                message=short_message,
                timeout=10
            )

        except Exception as e:

            print(
                f"[Notification error] {e}"
            )

        # Speak only the reminder.
        try:

            self.engine.stop()

            self.engine.say(
                str(message)
            )

            self.engine.runAndWait()

        except Exception as e:

            print(
                f"[Voice error] {e}"
            )

        time.sleep(1)