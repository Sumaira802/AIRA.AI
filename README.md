# AIRA.AI - laptop (Windows)

## 1. Copy the new files
- Backend: delete the OLD `backend\app` folder, copy the new `backend\app` folder in its place.
  Also copy run.py and the three requirements*.txt files.
  KEEP your `venv311` folder and `aira.db`.
- Frontend: replace everything inside `frontend\lib` with the new `frontend\lib` folder.

## 2. Backend (terminal 1)
    cd D:\FYP\aira\backend
    venv311\Scripts\activate
    pip install -r requirements.txt -r requirements-extras.txt -r requirements-voice.txt
    python run.py

## 3. Frontend (terminal 2)
    cd D:\FYP\aira\frontend
    flutter run -d windows

## Voice: nothing to download any more
AIRA now starts with Windows' own speech recognition (instant, offline, no download).
The accurate Whisper model downloads in the background; when it is ready AIRA switches to it by itself.
Settings > Voice > Voice engine:  Auto (default)  |  Instant (Windows)  |  Whisper.
Choose "Instant (Windows)" if you never want the download.
Needs Windows speech language: Settings > Time & language > Speech (English).

## 3b. Optional: get the accurate Whisper model faster
: download the speech model with a visible progress bar (stop the backend first)
    cd D:\FYP\aira\backend
    venv311\Scripts\activate
    python -m app.voice.download_model fast
(about 330 MB, internet needed once. After that AIRA is fully offline and listens within seconds.)

## 4. If the voice does not hear you: microphone test (stop the backend first with Ctrl+C)
    cd D:\FYP\aira\backend
    venv311\Scripts\activate
    python -m app.voice.mic_test
It lists every microphone, records 6 seconds, tells you how loud you were and what Whisper heard.
Then put the number in the app: Settings > Voice > Microphone number.

## 5. Your own documents (offline search)
Put PDF / Word / text files in  Documents\AIRA\knowledge , then say:
  "index my documents"   then   "ask my documents about firewalls"

## Optional: a natural AI voice (Piper, offline)
    cd D:\FYP\aira\backend
    venv311\Scripts\activate
    pip install piper-tts
    mkdir models\piper
    cd models\piper
    python -m piper.download_voices en_US-amy-medium

## If the Whisper download is too slow (internet): copy the model by hand
Open https://huggingface.co/Systran/faster-distil-whisper-small.en/tree/main in a browser (or any computer with fast internet),
download ALL the files in the list, and put them in:
    D:\FYP\aira\backend\models\local\distil-small.en\
(the folder must contain model.bin). AIRA then uses it with no internet at all.

## Study tab (teacher + assignments): needs the free local AI (Ollama)
1. Install Ollama from https://ollama.com
2. Open a terminal and run:   ollama pull qwen2.5:3b        (about 2 GB, once; later it works offline)
   Smarter but slower:         ollama pull qwen2.5:7b       (then choose it in Settings > Local AI)
3. Restart the backend and run the app.
Voice: "explain binary search step by step", "do this assignment" (attach files with the paperclip first, or copy the text).

## No online API anywhere
AIRA does not use any cloud API, key or online voice. The AI (Ollama) runs on this laptop; its address 127.0.0.1 is your own computer.
Internet is used only for: the one-time downloads (Ollama model, Whisper model, optional voices) and for the websites you ask for
(YouTube, WhatsApp Web / Desktop, search pages).

## Speed tips (the AI runs on your laptop processor)
- The AI model is loaded when the backend starts, so the first question is not slow any more.
- Assignment: choose Length "Short" for the fastest result, or turn on "Type it live" (it types while the AI is still writing).
- A smaller model is faster:  ollama pull qwen2.5:1.5b   then choose it in Settings > Local AI.  A bigger one (qwen2.5:7b) is smarter (also in Urdu) but slower.
- Close heavy programs (Chrome with many tabs). With an NVIDIA graphics card Ollama uses it by itself and is 5 to 10 times faster.
- Screen reading (click ..., WhatsApp) keeps Windows OCR loaded, so each look at the screen is much quicker than before.

## Urdu and other languages by voice (all offline)
Windows has no Urdu voice. For Urdu, Hindi, Arabic, Chinese... install the small free offline voice eSpeak NG once:
https://github.com/espeak-ng/espeak-ng/releases   (the .msi file, about 10 MB).
If the AI writes in English letters (English or Roman Urdu) the normal English voice reads it. The text is always shown.
Small AI models are weak in Urdu: for good Urdu use  ollama pull qwen2.5:7b.

## Teacher board
Under every step: "Explain again (easier)" and "Again from here". "Again from start" repeats the whole lesson without asking the AI again.
Voice: "explain step 3 again", "explain again from step 3", "start again", "stop teaching".

## Phone (Android): control AIRA on your laptop over Wi-Fi ("PC Remote")
The phone app is a remote control: the microphone, the voice, Word and every action stay on the laptop.
1. Laptop, once (administrator PowerShell):
   netsh advfirewall firewall add rule name="AIRA phone" dir=in action=allow protocol=TCP localport=8000 profile=private
2. Laptop, every time you want the phone to connect:   python run.py --lan
   It prints the PC address (for example 192.168.1.5:8000) and a PIN. Without --lan only the laptop can connect.
3. Build the APK, once, in the frontend folder:
   powershell -ExecutionPolicy Bypass -File .\android_setup.ps1
   flutter build apk --release
   Copy build\app\outputs\flutter-apk\app-release.apk to the phone and install it.
4. On the phone: on the splash or login screen tap "PC address", enter the address and the PIN, Save.
The phone and the laptop must be on the same Wi-Fi (a "Private" network in Windows).
