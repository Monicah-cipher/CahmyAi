from app.core.config import get_settings
from app.integrations.cloudflare import CloudflareImageProvider
from app.integrations.elevenlabs import ElevenLabsProvider
from app.integrations.gemini import GeminiProvider
from app.integrations.groq_provider import GroqProvider
from app.integrations.speech.local_espeak import LocalEspeakProvider
from app.integrations.images.demo import DemoImageProvider
from app.integrations.comfyui import ComfyUIProvider
from app.integrations.faster_whisper import FasterWhisperProvider
from app.integrations.ollama import OllamaProvider


class AIProviderRegistry:
    def __init__(self):
        self.gemini = GeminiProvider()
        self.groq = GroqProvider()
        self.cloudflare = CloudflareImageProvider()
        self.elevenlabs = ElevenLabsProvider()
        self.local_espeak = LocalEspeakProvider()
        self.local_demo = DemoImageProvider()
        self.ollama = OllamaProvider()
        self.faster_whisper = FasterWhisperProvider()
        self.comfyui = ComfyUIProvider()

    def statuses(self) -> list[dict]:
        settings = get_settings()
        statuses = [
            self.gemini.status().as_dict(),
            self.groq.status().as_dict(),
            self.cloudflare.status().as_dict(),
            self.elevenlabs.status().as_dict(),
            self.ollama.status().as_dict(),
            self.faster_whisper.status().as_dict(),
            self.comfyui.status().as_dict(),
            {
                "name": "local-espeak",
                "mode": "local",
                "configured": True,
                "available": True,
                "capabilities": ["text_to_speech"],
            },
            {
                "name": "local-demo",
                "mode": "mock",
                "configured": True,
                "available": True,
                "capabilities": ["decorative_image"],
            },
        ]
        return statuses

    def health(self) -> dict:
        statuses = self.statuses()
        settings = get_settings()
        return {
            "mode": settings.ai_mode,
            "providers": statuses,
            "available_provider_count": sum(1 for item in statuses if item["available"]),
        }


registry = AIProviderRegistry()
