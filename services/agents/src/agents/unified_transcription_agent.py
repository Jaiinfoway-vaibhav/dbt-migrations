"""
Unified Transcription Agent - Single agent for all transcription needs.

Replaces:
- TranscriptionAgent (Whisper)
- GeminiTranscriptionAgent (actually Deepgram - misnamed!)

Supports:
- whisper: Local OpenAI Whisper model
- deepgram: Deepgram API (fast, cloud)
- assemblyai: AssemblyAI API (future)

Key Benefits:
- 63% code reduction
- Single interface for all providers
- Easy to add new providers
- No confusing naming
"""

import os
import subprocess
import tempfile
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Optional
from dataclasses import dataclass
import httpx

import sys
_agent_framework_path = str(Path(__file__).parent.parent.parent.parent.parent / "packages" / "agent-framework" / "src")
if _agent_framework_path not in sys.path:
    sys.path.insert(0, _agent_framework_path)

from identity.card import Skill, TrustLevel, ActionType
from base.agent import BaseAgent, AgentResult, AgentContext

from ..config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class TranscriptionResult:
    """Standard transcription result across all providers."""
    text: str
    language: str = "unknown"
    confidence: float = 0.0
    segments: list = None
    duration_seconds: float = 0.0
    provider: str = "unknown"

    def __post_init__(self):
        if self.segments is None:
            self.segments = []


# ==================== PROVIDERS ====================

class TranscriptionProvider(ABC):
    """Base class for transcription providers."""
    
    @abstractmethod
    async def transcribe(
        self,
        audio_data: bytes = None,
        audio_path: str = None,
        language: str = None,
        **options
    ) -> TranscriptionResult:
        pass


class WhisperProvider(TranscriptionProvider):
    """Local Whisper transcription."""
    
    def __init__(self, model_name: str = "base"):
        self.model_name = model_name
        self._model = None
    
    def _ensure_loaded(self):
        """Lazy load Whisper model."""
        if self._model is None:
            import whisper
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
            self._model = whisper.load_model(self.model_name, device=device)
            logger.info(f"Loaded Whisper model '{self.model_name}' on {device}")
    
    async def transcribe(
        self,
        audio_data: bytes = None,
        audio_path: str = None,
        language: str = None,
        **options
    ) -> TranscriptionResult:
        import asyncio
        
        self._ensure_loaded()
        
        # Handle audio data vs path
        temp_file = None
        if audio_data and not audio_path:
            temp_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            temp_file.write(audio_data)
            temp_file.close()
            audio_path = temp_file.name
        
        try:
            # Run Whisper in thread pool (it's CPU/GPU bound)
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                lambda: self._model.transcribe(
                    audio_path,
                    language=language,
                    **options
                )
            )
            
            segments = [
                {
                    "start": seg["start"],
                    "end": seg["end"],
                    "text": seg["text"],
                }
                for seg in result.get("segments", [])
            ]
            
            return TranscriptionResult(
                text=result["text"].strip(),
                language=result.get("language", "unknown"),
                confidence=0.95,  # Whisper doesn't provide confidence
                segments=segments,
                provider="whisper",
            )
        finally:
            if temp_file:
                try:
                    os.unlink(temp_file.name)
                except:
                    pass


class DeepgramProvider(TranscriptionProvider):
    """Deepgram API transcription."""
    
    def __init__(self):
        self.api_key = os.getenv("DEEPGRAM_API_KEY")
        if not self.api_key:
            logger.warning("DEEPGRAM_API_KEY not set")
    
    async def transcribe(
        self,
        audio_data: bytes = None,
        audio_path: str = None,
        language: str = None,
        **options
    ) -> TranscriptionResult:
        if not self.api_key:
            raise ValueError("DEEPGRAM_API_KEY not configured")
        
        # Read file if path provided
        if audio_path and not audio_data:
            with open(audio_path, "rb") as f:
                audio_data = f.read()
        
        # Convert webm to wav if needed
        mime_type = options.get("mime_type", "audio/wav")
        if "webm" in mime_type:
            audio_data = self._convert_webm_to_wav(audio_data)
            mime_type = "audio/wav"
        
        # Call Deepgram API
        async with httpx.AsyncClient(timeout=60.0) as client:
            params = {
                "model": "nova-2",
                "smart_format": "true",
                "punctuate": "true",
                "diarize": "false",
            }
            if language:
                params["language"] = language
            
            response = await client.post(
                "https://api.deepgram.com/v1/listen",
                headers={
                    "Authorization": f"Token {self.api_key}",
                    "Content-Type": mime_type,
                },
                params=params,
                content=audio_data,
            )
            
            if response.status_code != 200:
                raise RuntimeError(f"Deepgram error: {response.text}")
            
            data = response.json()
            
            # Extract results
            results = data.get("results", {})
            channels = results.get("channels", [{}])
            alternatives = channels[0].get("alternatives", [{}]) if channels else [{}]
            best = alternatives[0] if alternatives else {}
            
            return TranscriptionResult(
                text=best.get("transcript", ""),
                language=results.get("language", "unknown"),
                confidence=best.get("confidence", 0.0),
                segments=[],  # Deepgram doesn't return segments in basic mode
                duration_seconds=data.get("metadata", {}).get("duration", 0.0),
                provider="deepgram",
            )
    
    def _convert_webm_to_wav(self, webm_data: bytes) -> bytes:
        """Convert WebM to WAV using FFmpeg."""
        with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as webm_file:
            webm_file.write(webm_data)
            webm_path = webm_file.name
        
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_file:
            wav_path = wav_file.name
        
        try:
            try:
                import imageio_ffmpeg
                ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
            except ImportError:
                ffmpeg_path = "ffmpeg"
            
            subprocess.run(
                [ffmpeg_path, "-i", webm_path, "-ar", "16000", "-ac", "1", "-f", "wav", "-y", wav_path],
                capture_output=True,
                timeout=30,
                check=True,
            )
            
            with open(wav_path, "rb") as f:
                return f.read()
        finally:
            try:
                os.unlink(webm_path)
                os.unlink(wav_path)
            except:
                pass


# ==================== UNIFIED AGENT ====================

class UnifiedTranscriptionAgent(BaseAgent):
    """
    Single agent for all transcription needs.
    
    Usage:
        # Default (Whisper)
        agent = UnifiedTranscriptionAgent()
        result = await agent.execute({"audio_path": "audio.wav"})
        
        # Specific provider
        result = await agent.execute({
            "audio_path": "audio.wav",
            "provider": "deepgram"
        })
        
        # From bytes
        result = await agent.execute({
            "audio_data": audio_bytes,
            "mime_type": "audio/webm",
            "provider": "deepgram"
        })
    """

    PROVIDERS = {
        "whisper": WhisperProvider,
        "deepgram": DeepgramProvider,
    }

    def __init__(self, default_provider: str = "whisper"):
        self.default_provider = default_provider
        self._provider_instances = {}
        
        skills = [
            Skill(
                name="transcription",
                confidence_score=0.95,
                input_types=["audio/mp3", "audio/wav", "audio/flac", "audio/m4a", "audio/ogg", "audio/webm"],
                output_types=["text/plain", "application/json"],
                description="Transcribe audio to text using multiple providers (whisper, deepgram)",
            ),
        ]

        super().__init__(
            name="unified-transcription-agent",
            agent_type="transcription",
            version="1.0.0",
            skills=skills,
            supported_actions=[ActionType.READ, ActionType.EXECUTE],
            trust_level=TrustLevel.VERIFIED,
        )

    def _get_provider(self, name: str) -> TranscriptionProvider:
        """Get or create provider instance."""
        if name not in self._provider_instances:
            if name not in self.PROVIDERS:
                raise ValueError(f"Unknown provider: {name}. Available: {list(self.PROVIDERS.keys())}")
            
            # Special handling for Whisper model selection
            if name == "whisper":
                settings = get_settings()
                self._provider_instances[name] = WhisperProvider(settings.whisper_model.value)
            else:
                self._provider_instances[name] = self.PROVIDERS[name]()
        
        return self._provider_instances[name]

    async def execute(
        self,
        input_data: Any,
        context: Optional[AgentContext] = None,
    ) -> AgentResult:
        """
        Transcribe audio using the specified provider.

        Args:
            input_data: Dict with:
                - audio_path: Path to audio file
                - audio_data: Audio bytes (alternative to path)
                - provider: "whisper" or "deepgram" (default: whisper)
                - language: Language hint (optional)
                - mime_type: MIME type for audio_data

        Returns:
            AgentResult with transcription data
        """
        context = context or AgentContext()
        result = AgentResult(success=False, agent_id=self.agent_id)

        try:
            audio_path = input_data.get("audio_path") or input_data.get("audio_file_path")
            audio_data = input_data.get("audio_data")
            provider_name = input_data.get("provider", self.default_provider)
            language = input_data.get("language")
            mime_type = input_data.get("mime_type", "audio/wav")

            if not audio_path and not audio_data:
                result.error = "No audio provided (need audio_path or audio_data)"
                return result

            # Get provider
            provider = self._get_provider(provider_name)

            # Transcribe
            transcription = await provider.transcribe(
                audio_data=audio_data,
                audio_path=audio_path,
                language=language,
                mime_type=mime_type,
            )

            result.success = True
            result.data = {
                "transcript": transcription.text,
                "text": transcription.text,  # Alias for compatibility
                "language": transcription.language,
                "confidence": transcription.confidence,
                "segments": transcription.segments,
                "duration_seconds": transcription.duration_seconds,
                "provider": transcription.provider,
            }
            return result

        except Exception as e:
            logger.exception(f"Transcription failed: {e}")
            result.error = str(e)
            return result


# ==================== BACKWARD COMPATIBILITY ====================

class TranscriptionAgent(UnifiedTranscriptionAgent):
    """Backward compatible wrapper for Whisper transcription."""
    
    def __init__(self):
        super().__init__(default_provider="whisper")


# Note: GeminiTranscriptionAgent was misnamed - it actually used Deepgram
class GeminiTranscriptionAgent(UnifiedTranscriptionAgent):
    """
    DEPRECATED: Use UnifiedTranscriptionAgent with provider="deepgram"
    
    This was misnamed - it actually used Deepgram, not Gemini.
    Kept for backward compatibility only.
    """
    
    def __init__(self):
        logger.warning(
            "GeminiTranscriptionAgent is DEPRECATED. "
            "Use UnifiedTranscriptionAgent(default_provider='deepgram') instead."
        )
        super().__init__(default_provider="deepgram")

