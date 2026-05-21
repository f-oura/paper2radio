"""CLI entry point for paper2radio."""

import argparse
import asyncio
import sys
from pathlib import Path

from . import __version__
from .pdf_parser import extract_text_from_pdf
from .script_generator import (
    GeneratedScript,
    LLMProvider,
    ScriptLength,
    generate_script,
    get_llm_client,
)
from .tts_engine import (
    TTSProvider,
    get_tts_engine,
    synthesize_script,
)
from .utils import (
    ProgressIndicator,
    create_metadata,
    generate_output_paths,
    save_metadata,
    save_script,
)


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Convert academic papers to radio-style audio.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s paper.pdf
  %(prog)s paper.pdf -o ./output/
  %(prog)s paper.pdf --llm anthropic --tts edge
  %(prog)s paper.pdf --dialogue --length detailed
        """,
    )

    parser.add_argument(
        "pdf",
        type=Path,
        help="Path to the PDF file",
    )

    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("./output"),
        help="Output directory (default: ./output)",
    )

    parser.add_argument(
        "--llm",
        type=str,
        choices=["ollama", "anthropic", "openai"],
        default="ollama",
        help="LLM provider (default: ollama)",
    )

    parser.add_argument(
        "--llm-model",
        type=str,
        default=None,
        help="LLM model name (default depends on provider)",
    )

    parser.add_argument(
        "--tts",
        type=str,
        choices=["edge", "say", "openai"],
        default="edge",
        help="TTS provider (default: edge)",
    )

    parser.add_argument(
        "--length",
        type=str,
        choices=["short", "normal", "detailed"],
        default="normal",
        help="Script length (default: normal)",
    )

    parser.add_argument(
        "--dialogue",
        action="store_true",
        help="Generate dialogue-style script with two speakers",
    )

    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="Speech speed (default: 1.0)",
    )

    parser.add_argument(
        "--output-lang",
        type=str,
        choices=["ja", "en"],
        default="ja",
        help="Output language (default: ja)",
    )

    parser.add_argument(
        "--script-only",
        action="store_true",
        help="Generate script only (no audio)",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    return parser.parse_args()


async def main_async(args: argparse.Namespace) -> int:
    """Async main function."""
    progress = ProgressIndicator(total_steps=3 if not args.script_only else 2)

    # Step 1: Parse PDF
    progress.step("Parsing PDF")
    try:
        content = extract_text_from_pdf(args.pdf)
        if not content.text.strip():
            print("Error: Could not extract text from PDF", file=sys.stderr)
            return 1
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    # Step 2: Generate script
    progress.step("Generating script")
    try:
        llm_provider = LLMProvider(args.llm)
        llm_client = get_llm_client(llm_provider, model=args.llm_model)

        script_length = ScriptLength(args.length)
        generated = generate_script(
            content=content,
            client=llm_client,
            length=script_length,
            dialogue=args.dialogue,
            output_lang=args.output_lang,
        )
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Error generating script: {e}", file=sys.stderr)
        return 1

    # Generate output paths
    audio_path, script_path, metadata_path = generate_output_paths(
        title=generated.title,
        output_dir=args.output,
    )

    # Save script
    save_script(generated.script, script_path)
    print(f"Script saved: {script_path}", file=sys.stderr)

    # Step 3: Synthesize audio (if not script-only)
    if not args.script_only:
        progress.step("Synthesizing audio")
        try:
            tts_provider = TTSProvider(args.tts)
            tts_engine = get_tts_engine(tts_provider, speed=args.speed)

            await synthesize_script(
                script=generated.script,
                output_path=audio_path,
                engine=tts_engine,
                is_dialogue=args.dialogue,
            )
            print(f"Audio saved: {audio_path}", file=sys.stderr)
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        except Exception as e:
            print(f"Error synthesizing audio: {e}", file=sys.stderr)
            return 1

    # Save metadata
    metadata = create_metadata(
        title=generated.title,
        pdf_path=str(args.pdf.absolute()),
        llm_provider=args.llm,
        tts_provider=args.tts,
        length=args.length,
        is_dialogue=args.dialogue,
        output_lang=args.output_lang,
    )
    save_metadata(metadata, metadata_path)

    progress.done("Processing complete!")
    return 0


def main() -> int:
    """Main entry point."""
    args = parse_args()
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
