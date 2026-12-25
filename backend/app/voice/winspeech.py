"""INSTANT voice: Windows' own speech recognition (built into Windows, works offline, nothing to download).
A small PowerShell program listens to the default microphone and prints every sentence it understands.
Less accurate than Whisper (especially names and accents) but it starts in about a second."""
import subprocess
import sys
import threading

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

_SCRIPT = r'''
[Console]::OutputEncoding=[Text.Encoding]::UTF8
try {
  Add-Type -AssemblyName System.Speech
  $rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine
  $rec.SetInputToDefaultAudioDevice()
  $rec.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
  Register-ObjectEvent -InputObject $rec -EventName SpeechRecognized -SourceIdentifier AiraSR | Out-Null
  $rec.RecognizeAsync([System.Speech.Recognition.RecognizeMode]::Multiple)
  [Console]::Out.WriteLine("READY"); [Console]::Out.Flush()
  while ($true) {
    $e = Wait-Event -SourceIdentifier AiraSR -Timeout 2
    if ($e) {
      $t = $e.SourceEventArgs.Result.Text
      Remove-Event -EventIdentifier $e.EventIdentifier
      if ($t) { [Console]::Out.WriteLine("R`t" + $t); [Console]::Out.Flush() }
    }
  }
} catch { [Console]::Out.WriteLine("ERR`t" + $_.Exception.Message); [Console]::Out.Flush() }
'''

NOT_INSTALLED = ("Windows speech recognition is not available. Open Settings > Time & language > Speech and add "
                 "English, or switch the voice engine to Whisper in Settings.")


class WinSpeech:
    def __init__(self, on_text, on_error):
        self.on_text = on_text
        self.on_error = on_error
        self._proc = None

    def start(self):
        self._proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", _SCRIPT],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW,
        )
        threading.Thread(target=self._read, args=(self._proc,), daemon=True).start()

    def _read(self, proc):
        for raw in proc.stdout:
            line = raw.decode("utf-8", "ignore").rstrip("\r\n")
            if line.startswith("R\t"):
                text = line[2:].strip()
                if text:
                    self.on_text(text)
            elif line.startswith("ERR\t"):
                self.on_error(NOT_INSTALLED + " (" + line[4:].strip()[:120] + ")")
                return

    def stop(self):
        if self._proc is not None and self._proc.poll() is None:
            self._proc.terminate()
        self._proc = None
