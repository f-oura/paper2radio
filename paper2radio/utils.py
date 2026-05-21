"""Utility functions for paper2radio."""

import json
import re
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any


def sanitize_filename(name: str, max_length: int = 50) -> str:
    """Sanitize a string for use as a filename.

    Args:
        name: The original string.
        max_length: Maximum length of the output filename.

    Returns:
        A sanitized filename-safe string.
    """
    # Remove or replace invalid characters
    sanitized = re.sub(r'[<>:"/\\|?*]', "", name)
    # Replace spaces and other whitespace with underscores
    sanitized = re.sub(r"\s+", "_", sanitized)
    # Remove leading/trailing underscores and dots
    sanitized = sanitized.strip("_.")
    # Truncate to max length
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length].rstrip("_")
    # Fallback if empty
    if not sanitized:
        sanitized = "untitled"
    return sanitized


def generate_output_paths(
    title: str,
    output_dir: Path,
) -> tuple[Path, Path, Path]:
    """Generate output file paths based on title and date.

    Args:
        title: Paper title.
        output_dir: Output directory.

    Returns:
        Tuple of (audio_path, script_path, metadata_path).
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    sanitized_title = sanitize_filename(title)
    date_str = datetime.now().strftime("%Y%m%d")
    base_name = f"{sanitized_title}_{date_str}"

    audio_path = output_dir / f"{base_name}_radio.mp3"
    script_path = output_dir / f"{base_name}_script.md"
    metadata_path = output_dir / f"{base_name}_meta.json"

    return audio_path, script_path, metadata_path


def save_script(script: str, path: Path) -> None:
    """Save script to a markdown file.

    Args:
        script: The script content.
        path: Output file path.
    """
    path.write_text(script, encoding="utf-8")


def save_metadata(
    metadata: dict[str, Any],
    path: Path,
) -> None:
    """Save metadata to a JSON file.

    Args:
        metadata: Metadata dictionary.
        path: Output file path.
    """
    path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def create_metadata(
    title: str,
    pdf_path: str,
    llm_provider: str,
    tts_provider: str,
    length: str,
    is_dialogue: bool,
    output_lang: str,
) -> dict[str, Any]:
    """Create metadata dictionary.

    Args:
        title: Paper title.
        pdf_path: Path to the source PDF.
        llm_provider: LLM provider used.
        tts_provider: TTS provider used.
        length: Script length setting.
        is_dialogue: Whether dialogue mode was used.
        output_lang: Output language.

    Returns:
        Metadata dictionary.
    """
    return {
        "title": title,
        "source_pdf": str(pdf_path),
        "generated_at": datetime.now().isoformat(),
        "settings": {
            "llm_provider": llm_provider,
            "tts_provider": tts_provider,
            "length": length,
            "dialogue_mode": is_dialogue,
            "output_language": output_lang,
        },
    }


class ProgressIndicator:
    """Simple progress indicator for console output."""

    def __init__(self, total_steps: int = 3):
        self.total_steps = total_steps
        self.current_step = 0

    def step(self, message: str) -> None:
        """Display progress for a step.

        Args:
            message: Progress message to display.
        """
        self.current_step += 1
        print(
            f"[{self.current_step}/{self.total_steps}] {message}",
            file=sys.stderr,
        )

    def done(self, message: str = "Complete!") -> None:
        """Display completion message.

        Args:
            message: Completion message.
        """
        print(f"\n{message}", file=sys.stderr)


@contextmanager
def progress_context(message: str):
    """Context manager for displaying progress.

    Args:
        message: Progress message to display.

    Example:
        with progress_context("Processing PDF"):
            # do something
    """
    print(f"  {message}...", end="", flush=True, file=sys.stderr)
    try:
        yield
        print(" done", file=sys.stderr)
    except Exception:
        print(" failed", file=sys.stderr)
        raise
