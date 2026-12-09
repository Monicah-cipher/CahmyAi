import shutil
import subprocess


class LocalEspeakProvider:
    name = "local-espeak"
    voices = {
        "English (US)": "en-us",
        "English (UK)": "en-gb",
        "English": "en",
    }

    def generate_speech(self, text: str, voice: str, speed: int, pitch: int = 50, word_gap: int = 10) -> bytes:
        executable = shutil.which("espeak-ng")
        if executable is None:
            raise FileNotFoundError("espeak-ng is not installed")
        if voice not in self.voices.values():
            raise ValueError("Unsupported voice")
        if not 80 <= speed <= 250:
            raise ValueError("Speech speed must be between 80 and 250")
        result = subprocess.run(
            [
                executable,
                "--stdout",
                "-v",
                voice,
                "-s",
                str(speed),
                "-p",
                str(pitch),
                "-g",
                str(word_gap),
                "-k",
                "2",
                "-z",
                "--stdin",
            ],
            input=text.encode("utf-8"),
            check=True,
            capture_output=True,
            timeout=30,
        )
        if not result.stdout.startswith(b"RIFF") or result.stdout[8:12] != b"WAVE":
            raise RuntimeError("The speech engine returned an invalid WAV file")

        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:
            return result.stdout
        polished = subprocess.run(
            [
                ffmpeg,
                "-v",
                "error",
                "-i",
                "pipe:0",
                "-af",
                "highpass=f=70,lowpass=f=11000,afftdn=nf=-20,loudnorm=I=-16:LRA=7:TP=-1.5",
                "-ar",
                "44100",
                "-c:a",
                "pcm_s16le",
                "-f",
                "wav",
                "pipe:1",
            ],
            input=result.stdout,
            check=True,
            capture_output=True,
            timeout=30,
        )
        return polished.stdout
