# transcriber.py

import whisper
import os
import tempfile
import datetime
import sounddevice as sd
import scipy.io.wavfile

DURATION_SECONDS = 600  # Record for 10 minutes

def record_audio(duration=DURATION_SECONDS):
    print(f"[🎙️] Recording audio for {duration} seconds...")
    fs = 44100  # Sample rate
    recording = sd.rec(int(duration * fs), samplerate=fs, channels=1)
    sd.wait()
    
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    scipy.io.wavfile.write(temp_file.name, fs, recording)
    print(f"[💾] Audio recorded to: {temp_file.name}")
    return temp_file.name

def transcribe_audio(file_path):
    print("[🧠] Loading Whisper model...")
    model = whisper.load_model("base")  # Options: tiny, base, small, medium, large
    print("[📝] Transcribing...")
    result = model.transcribe(file_path, language="ur")  # Automatically detects Urdu/English
    return result['text']

def record_and_transcribe():
    audio_file = record_audio()
    transcript = transcribe_audio(audio_file)
    os.remove(audio_file)  # Clean up temp file
    return transcript
