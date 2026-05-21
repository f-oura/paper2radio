"""PDF parsing module for extracting text from academic papers."""

from dataclasses import dataclass
from pathlib import Path

import pdfplumber


@dataclass
class PaperContent:
    """Extracted content from a PDF paper."""

    text: str
    title: str | None = None
    authors: str | None = None
    metadata: dict | None = None
    page_count: int = 0


def extract_text_from_pdf(pdf_path: str | Path) -> PaperContent:
    """Extract text content from a PDF file.

    Args:
        pdf_path: Path to the PDF file.

    Returns:
        PaperContent with extracted text and metadata.

    Raises:
        FileNotFoundError: If the PDF file doesn't exist.
        ValueError: If the PDF cannot be parsed.
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    try:
        with pdfplumber.open(pdf_path) as pdf:
            pages_text = []
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    pages_text.append(page_text)

            full_text = "\n\n".join(pages_text)

            # Extract metadata from PDF
            metadata = pdf.metadata or {}
            title = metadata.get("Title") or metadata.get("title")
            authors = metadata.get("Author") or metadata.get("author")

            return PaperContent(
                text=full_text,
                title=title,
                authors=authors,
                metadata=metadata,
                page_count=len(pdf.pages),
            )
    except Exception as e:
        raise ValueError(f"Failed to parse PDF: {e}") from e


def extract_sections(content: PaperContent) -> dict[str, str]:
    """Attempt to extract common academic paper sections.

    This is a best-effort extraction that looks for common section headers.

    Args:
        content: PaperContent object with extracted text.

    Returns:
        Dictionary mapping section names to their content.
    """
    text = content.text
    sections = {}

    # Common section patterns in academic papers
    section_patterns = [
        "abstract",
        "introduction",
        "background",
        "related work",
        "method",
        "methodology",
        "approach",
        "experiment",
        "results",
        "discussion",
        "conclusion",
        "references",
    ]

    lines = text.split("\n")
    current_section = "preamble"
    current_content = []

    for line in lines:
        line_lower = line.lower().strip()
        # Check if line is a section header
        is_section_header = False
        for pattern in section_patterns:
            if line_lower.startswith(pattern) or line_lower == pattern:
                # Save previous section
                if current_content:
                    sections[current_section] = "\n".join(current_content)
                current_section = pattern
                current_content = []
                is_section_header = True
                break

        if not is_section_header:
            current_content.append(line)

    # Save last section
    if current_content:
        sections[current_section] = "\n".join(current_content)

    return sections
