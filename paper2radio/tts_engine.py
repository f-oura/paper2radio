"""Text-to-speech engine module."""

import asyncio
import os
import re
import subprocess
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import edge_tts


class TTSProvider(str, Enum):
    """Available TTS providers."""

    EDGE = "edge"
    SAY = "say"
    OPENAI = "openai"


@dataclass
class VoiceConfig:
    """Voice configuration for TTS."""

    # Edge TTS voices
    edge_default: str = "ja-JP-NanamiNeural"
    edge_mc: str = "ja-JP-NanamiNeural"  # Female - MC/Host
    edge_expert: str = "ja-JP-KeitaNeural"  # Male - Expert

    # macOS say voices
    say_default: str = "Kyoko"
    say_mc: str = "Kyoko"
    say_expert: str = "Otoya"

    # OpenAI TTS voices
    openai_default: str = "nova"
    openai_mc: str = "nova"
    openai_expert: str = "onyx"


class BaseTTSEngine(ABC):
    """Abstract base class for TTS engines."""

    def __init__(self, speed: float = 1.0):
        self.speed = speed
        self.voice_config = VoiceConfig()

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        output_path: Path,
        voice: str | None = None,
    ) -> None:
        """Synthesize text to audio file."""
        pass

    @abstractmethod
    async def synthesize_dialogue(
        self,
        script: str,
        output_path: Path,
    ) -> None:
        """Synthesize dialogue script with multiple voices."""
        pass


class EdgeTTSEngine(BaseTTSEngine):
    """Edge TTS engine."""

    async def synthesize(
        self,
        text: str,
        output_path: Path,
        voice: str | None = None,
    ) -> None:
        voice = voice or self.voice_config.edge_default
        rate = f"+{int((self.speed - 1) * 100)}%" if self.speed > 1 else "+0%"

        communicate = edge_tts.Communicate(text, voice, rate=rate)
        await communicate.save(str(output_path))

    async def synthesize_dialogue(
        self,
        script: str,
        output_path: Path,
    ) -> None:
        """Synthesize dialogue with MC and Expert voices."""
        segments = self._parse_dialogue(script)

        if not segments:
            # Fallback to monologue if parsing fails
            await self.synthesize(script, output_path)
            return

        # Create temp files for each segment
        temp_files = []
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir_path = Path(temp_dir)

            for i, (speaker, text) in enumerate(segments):
                if speaker == "MC":
                    voice = self.voice_config.edge_mc
                else:
                    voice = self.voice_config.edge_expert

                temp_file = temp_dir_path / f"segment_{i:04d}.mp3"
                await self.synthesize(text, temp_file, voice)
                temp_files.append(temp_file)

            # Concatenate all segments using ffmpeg
            await self._concat_audio_files(temp_files, output_path)

    def _parse_dialogue(self, script: str) -> list[tuple[str, str]]:
        """Parse dialogue script into segments."""
        segments = []
        # Pattern to match 【MC】 or 【解説者】 followed by text
        pattern = r"【(MC|解説者)】[:\s]*(.+?)(?=【(?:MC|解説者)】|$)"
        matches = re.findall(pattern, script, re.DOTALL)

        for speaker, text in matches:
            text = text.strip()
            if text:
                segments.append((speaker, text))

        return segments

    async def _concat_audio_files(
        self,
        files: list[Path],
        output_path: Path,
    ) -> None:
        """Concatenate audio files using ffmpeg."""
        if not files:
            return

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False
        ) as f:
            for file in files:
                f.write(f"file '{file}'\n")
            list_file = f.name

        try:
            process = await asyncio.create_subprocess_exec(
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                list_file,
                "-c",
                "copy",
                str(output_path),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await process.wait()
        finally:
            os.unlink(list_file)


class MacOSSayEngine(BaseTTSEngine):
    """macOS say command TTS engine."""

    async def synthesize(
        self,
        text: str,
        output_path: Path,
        voice: str | None = None,
    ) -> None:
        voice = voice or self.voice_config.say_default
        rate = int(180 * self.speed)  # Default rate is around 180

        # Use say to create AIFF, then convert to MP3 with ffmpeg
        with tempfile.NamedTemporaryFile(suffix=".aiff", delete=False) as f:
            aiff_path = f.name

        try:
            # Run say command
            process = await asyncio.create_subprocess_exec(
                "say",
                "-v",
                voice,
                "-r",
                str(rate),
                "-o",
                aiff_path,
                text,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await process.wait()

            # Convert to MP3
            process = await asyncio.create_subprocess_exec(
                "ffmpeg",
                "-y",
                "-i",
                aiff_path,
                "-acodec",
                "libmp3lame",
                "-q:a",
                "2",
                str(output_path),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await process.wait()
        finally:
            if os.path.exists(aiff_path):
                os.unlink(aiff_path)

    async def synthesize_dialogue(
        self,
        script: str,
        output_path: Path,
    ) -> None:
        """Synthesize dialogue with multiple voices."""
        segments = self._parse_dialogue(script)

        if not segments:
            await self.synthesize(script, output_path)
            return

        temp_files = []
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir_path = Path(temp_dir)

            for i, (speaker, text) in enumerate(segments):
                if speaker == "MC":
                    voice = self.voice_config.say_mc
                else:
                    voice = self.voice_config.say_expert

                temp_file = temp_dir_path / f"segment_{i:04d}.mp3"
                await self.synthesize(text, temp_file, voice)
                temp_files.append(temp_file)

            await self._concat_audio_files(temp_files, output_path)

    def _parse_dialogue(self, script: str) -> list[tuple[str, str]]:
        """Parse dialogue script into segments."""
        segments = []
        pattern = r"【(MC|解説者)】[:\s]*(.+?)(?=【(?:MC|解説者)】|$)"
        matches = re.findall(pattern, script, re.DOTALL)

        for speaker, text in matches:
            text = text.strip()
            if text:
                segments.append((speaker, text))

        return segments

    async def _concat_audio_files(
        self,
        files: list[Path],
        output_path: Path,
    ) -> None:
        """Concatenate audio files using ffmpeg."""
        if not files:
            return

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False
        ) as f:
            for file in files:
                f.write(f"file '{file}'\n")
            list_file = f.name

        try:
            process = await asyncio.create_subprocess_exec(
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                list_file,
                "-c",
                "copy",
                str(output_path),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await process.wait()
        finally:
            os.unlink(list_file)


class OpenAITTSEngine(BaseTTSEngine):
    """OpenAI TTS engine."""

    def __init__(self, speed: float = 1.0):
        super().__init__(speed)
        self.api_key = os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY environment variable not set")

    async def synthesize(
        self,
        text: str,
        output_path: Path,
        voice: str | None = None,
    ) -> None:
        import openai

        voice = voice or self.voice_config.openai_default
        client = openai.OpenAI(api_key=self.api_key)

        # OpenAI TTS speed range: 0.25 to 4.0
        speed = max(0.25, min(4.0, self.speed))

        response = client.audio.speech.create(
            model="tts-1",
            voice=voice,
            input=text,
            speed=speed,
        )

        response.stream_to_file(str(output_path))

    async def synthesize_dialogue(
        self,
        script: str,
        output_path: Path,
    ) -> None:
        """Synthesize dialogue with multiple voices."""
        segments = self._parse_dialogue(script)

        if not segments:
            await self.synthesize(script, output_path)
            return

        temp_files = []
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir_path = Path(temp_dir)

            for i, (speaker, text) in enumerate(segments):
                if speaker == "MC":
                    voice = self.voice_config.openai_mc
                else:
                    voice = self.voice_config.openai_expert

                temp_file = temp_dir_path / f"segment_{i:04d}.mp3"
                await self.synthesize(text, temp_file, voice)
                temp_files.append(temp_file)

            await self._concat_audio_files(temp_files, output_path)

    def _parse_dialogue(self, script: str) -> list[tuple[str, str]]:
        """Parse dialogue script into segments."""
        segments = []
        pattern = r"【(MC|解説者)】[:\s]*(.+?)(?=【(?:MC|解説者)】|$)"
        matches = re.findall(pattern, script, re.DOTALL)

        for speaker, text in matches:
            text = text.strip()
            if text:
                segments.append((speaker, text))

        return segments

    async def _concat_audio_files(
        self,
        files: list[Path],
        output_path: Path,
    ) -> None:
        """Concatenate audio files using ffmpeg."""
        if not files:
            return

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False
        ) as f:
            for file in files:
                f.write(f"file '{file}'\n")
            list_file = f.name

        try:
            process = await asyncio.create_subprocess_exec(
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                list_file,
                "-c",
                "copy",
                str(output_path),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await process.wait()
        finally:
            os.unlink(list_file)


def get_tts_engine(
    provider: TTSProvider,
    speed: float = 1.0,
) -> BaseTTSEngine:
    """Factory function to get TTS engine by provider."""
    if provider == TTSProvider.EDGE:
        return EdgeTTSEngine(speed=speed)
    elif provider == TTSProvider.SAY:
        return MacOSSayEngine(speed=speed)
    elif provider == TTSProvider.OPENAI:
        return OpenAITTSEngine(speed=speed)
    else:
        raise ValueError(f"Unknown TTS provider: {provider}")


async def synthesize_script(
    script: str,
    output_path: Path,
    engine: BaseTTSEngine,
    is_dialogue: bool = False,
) -> None:
    """Synthesize script to audio file.

    Args:
        script: The script text to synthesize.
        output_path: Path for the output audio file.
        engine: TTS engine to use.
        is_dialogue: If True, use dialogue mode with multiple voices.
    """
    if is_dialogue:
        await engine.synthesize_dialogue(script, output_path)
    else:
        await engine.synthesize(script, output_path)
