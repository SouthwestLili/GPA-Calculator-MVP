"""
PDF Extraction Module
Extracts text and tables from transcript PDFs

"""

import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
from enum import Enum

logger = logging.getLogger(__name__)


class ExtractionConfidence(Enum):
    """Confidence levels for extraction quality"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    FAILED = "failed"


@dataclass
class ExtractionResult:
    """Result of PDF text extraction"""
    text: str
    pages: List[str]
    tables: List[List[List[str]]]
    confidence: ExtractionConfidence
    warnings: List[str] = field(default_factory=list)
    page_count: int = 0
    has_tables: bool = False

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "page_count": self.page_count,
            "confidence": self.confidence.value,
            "warnings": self.warnings,
            "has_tables": self.has_tables
        }


class PDFExtractor:
    """
    Extracts text content from PDF transcripts.
    Supports machine-readable PDFs with text layers.
    """

    def __init__(self):
        self.supported_extensions = ['.pdf']

    def extract(self, pdf_path: str) -> ExtractionResult:
        """
        Extract text from a PDF file.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            ExtractionResult containing extracted text and metadata
        """
        path = Path(pdf_path)
        warnings = []

        # Validate file
        if not path.exists():
            return ExtractionResult(
                text="",
                pages=[],
                tables=[],
                confidence=ExtractionConfidence.FAILED,
                warnings=[f"File not found: {pdf_path}"]
            )

        if path.suffix.lower() not in self.supported_extensions:
            return ExtractionResult(
                text="",
                pages=[],
                tables=[],
                confidence=ExtractionConfidence.FAILED,
                warnings=[f"Unsupported file type: {path.suffix}"]
            )

        try:
            import pdfplumber
        except ImportError:
            return ExtractionResult(
                text="",
                pages=[],
                tables=[],
                confidence=ExtractionConfidence.FAILED,
                warnings=["pdfplumber not installed. Run: pip install pdfplumber"]
            )

        pages_text = []
        all_tables = []

        try:
            with pdfplumber.open(pdf_path) as pdf:
                page_count = len(pdf.pages)

                for i, page in enumerate(pdf.pages):
                    # Extract text
                    page_text = page.extract_text() or ""
                    pages_text.append(page_text)

                    # Extract tables if present
                    tables = page.extract_tables()
                    if tables:
                        all_tables.extend(tables)

                    # Check for potential issues
                    if not page_text.strip():
                        warnings.append(f"Page {i+1} has no extractable text (may be scanned/image)")

            # Combine all text
            full_text = "\n\n".join(pages_text)

            # Determine confidence
            confidence = self._assess_confidence(full_text, pages_text, warnings)

            return ExtractionResult(
                text=full_text,
                pages=pages_text,
                tables=all_tables,
                confidence=confidence,
                warnings=warnings,
                page_count=page_count,
                has_tables=len(all_tables) > 0
            )

        except Exception as e:
            logger.error(f"PDF extraction failed: {e}")
            return ExtractionResult(
                text="",
                pages=[],
                tables=[],
                confidence=ExtractionConfidence.FAILED,
                warnings=[f"Extraction failed: {str(e)}"]
            )

    def _assess_confidence(
        self,
        full_text: str,
        pages: List[str],
        warnings: List[str]
    ) -> ExtractionConfidence:
        """Assess the quality/confidence of the extraction"""

        if not full_text.strip():
            return ExtractionConfidence.FAILED

        # Check for indicators of good extraction
        text_length = len(full_text)
        non_empty_pages = sum(1 for p in pages if p.strip())
        total_pages = len(pages)

        # Very short text is suspicious
        if text_length < 100:
            return ExtractionConfidence.LOW

        # If many pages are empty, likely scanned PDF
        if total_pages > 0 and non_empty_pages / total_pages < 0.5:
            return ExtractionConfidence.LOW

        # Check for course-like patterns (basic validation)
        import re
        course_pattern = r'[A-Z]{2,4}\s*\d{3,4}'
        grade_pattern = r'\b[A-F][+-]?\b|\b\d{2,3}%?\b'

        has_courses = bool(re.search(course_pattern, full_text))
        has_grades = bool(re.search(grade_pattern, full_text))

        if has_courses and has_grades:
            if len(warnings) == 0:
                return ExtractionConfidence.HIGH
            else:
                return ExtractionConfidence.MEDIUM
        elif has_courses or has_grades:
            return ExtractionConfidence.MEDIUM
        else:
            return ExtractionConfidence.LOW


def extract_from_pdf(pdf_path: str) -> ExtractionResult:
    """Convenience function to extract text from PDF"""
    extractor = PDFExtractor()
    return extractor.extract(pdf_path)
