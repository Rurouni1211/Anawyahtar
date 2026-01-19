import pyttsx3

e = pyttsx3.init("sapi5")
e.setProperty("volume", 1.0)
e.setProperty("rate", 180)
print("voices:", len(e.getProperty("voices") or []))
e.say("Jarvis online. This is a test.")
e.runAndWait()
print("done")
