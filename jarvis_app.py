import tkinter as tk
import queue
import sounddevice as sd
import vosk
import json
import threading
import subprocess
import requests
import numpy as np
import time

# ---------------- MODEL ----------------
MODEL_PATH = r"D:\jarvis\model"   # Your Indian model

vosk_model = vosk.Model(MODEL_PATH)

q = queue.Queue()
running = False
is_speaking = False

# ---------------- SPEAK ----------------
def speak(text):
    global is_speaking
    print("Jarvis:", text)
    app.after(0, lambda: output_text.set("Jarvis: " + text))

    safe_text = text.replace('"', '').replace("'", "")
    is_speaking = True

    command = f'''
    Add-Type -AssemblyName System.Speech;
    $speak = New-Object System.Speech.Synthesis.SpeechSynthesizer;
    $speak.Speak("{safe_text}");
    '''
    subprocess.Popen(["powershell", "-Command", command], creationflags=subprocess.CREATE_NO_WINDOW)

    threading.Timer(5, lambda: globals().update(is_speaking=False)).start()

# ---------------- AI ----------------
def ask_ai(prompt):
    try:
        response = requests.post(
            "http://127.0.0.1:11434/api/generate",
            json={"model": "phi3", "prompt": prompt, "stream": False},
            timeout=60
        )
        data = response.json()
        return data.get("response", "").strip()
    except Exception as e:
        print("AI ERROR:", e)
        return "Sorry, AI is not responding right now. Check if Ollama is running."

def process_ai(command):
    speak("Hmm...")
    reply = ask_ai(command)
    print("AI:", reply)
    speak(reply)

# ---------------- MIC ----------------
def callback(indata, frames, time_info, status):
    q.put(bytes(indata))

# ---------------- LISTEN (Best Tuned Vosk) ----------------
def listen():
    global running, is_speaking

    with sd.RawInputStream(
        samplerate=16000,
        blocksize=8000,
        dtype='int16',
        channels=1,
        callback=callback,
        device=2          # ← Change to 36 if using Noise Buds
    ):
        rec = vosk.KaldiRecognizer(vosk_model, 16000)
        speak("Jarvis ready with Indian model")

        partial_text = ""
        last_speech_time = time.time()
        MIN_VOLUME = 1200          # ← Increased for your mic (best value for you)

        while running:
            try:
                data = q.get(timeout=0.1)
            except queue.Empty:
                continue

            if is_speaking:
                continue

            audio_np = np.frombuffer(data, dtype=np.int16)
            volume = np.abs(audio_np).mean()

            if int(time.time()) % 2 == 0 and volume > 100:
                print(f"Volume: {volume:.1f}")

            if volume < MIN_VOLUME:
                if partial_text and (time.time() - last_speech_time > 1.8):
                    command = partial_text.strip()
                    if command:
                        print("You:", command)
                        app.after(0, lambda c=command: user_text.set("You: " + c))
                        threading.Thread(target=process_ai, args=(command,), daemon=True).start()
                    partial_text = ""
                continue

            last_speech_time = time.time()

            if rec.AcceptWaveform(data):
                result = json.loads(rec.Result())
                command = result.get("text", "").strip()
                if command:
                    print("You:", command)
                    app.after(0, lambda c=command: user_text.set("You: " + c))
                    handle_command(command)
                    partial_text = ""
            else:
                partial = json.loads(rec.PartialResult()).get("partial", "").strip()
                if partial:
                    partial_text = partial
                    print("Listening:", partial)

# ---------------- HANDLE COMMAND ----------------
def handle_command(command):
    lower = command.lower()
    if "stop" in lower or "exit" in lower:
        speak("Stopping Jarvis")
        global running
        running = False
    elif "youtube" in lower:
        speak("Opening YouTube")
        subprocess.Popen("start https://youtube.com", shell=True)
    elif "google" in lower:
        speak("Opening Google")
        subprocess.Popen("start https://google.com", shell=True)
    else:
        threading.Thread(target=process_ai, args=(command,), daemon=True).start()

# ---------------- START ----------------
def start_jarvis():
    global running
    if not running:
        running = True
        threading.Thread(target=listen, daemon=True).start()

# ---------------- GUI ----------------
app = tk.Tk()
app.title("Jarvis AI - Vosk Indian")
app.geometry("520x400")

user_text = tk.StringVar(value="You: Speak now...")
output_text = tk.StringVar(value="Jarvis: Ready")

tk.Label(app, text="Jarvis Assistant (Vosk Indian Model)", font=("Arial", 16, "bold")).pack(pady=12)
tk.Label(app, textvariable=user_text, fg="blue").pack(pady=8)
tk.Label(app, textvariable=output_text, fg="green").pack(pady=8)

tk.Button(app, text="Start Jarvis", command=start_jarvis, bg="#4CAF50", fg="white", width=22).pack(pady=15)
tk.Button(app, text="Stop Jarvis", command=lambda: globals().update(running=False), bg="#f44336", fg="white", width=22).pack(pady=5)

app.mainloop()