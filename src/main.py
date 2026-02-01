"""
GPA Calculator - Main Entry Point
Orchestrates the complete GPA calculation pipeline

"""

import json
import logging
import argparse
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
from dataclasses import dataclass, field

from .pdf_extractor import PDFExtractor, ExtractionResult, ExtractionConfidence
from .course_parser import CourseParser, ParseResult
from .gpa_calculator import GPACalculator, GPAResult

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class ProcessingResult:
    """Complete result of processing a transcript"""
    success: bool
    pdf_path: str
    extraction: Optional[Dict[str, Any]] = None
    parsing: Optional[Dict[str, Any]] = None
    gpa_result: Optional[Dict[str, Any]] = None
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    processing_time: Optional[float] = None
    requires_manual_review: bool = False
    review_reasons: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "pdf_path": self.pdf_path,
            "processing_time_seconds": self.processing_time,
            "requires_manual_review": self.requires_manual_review,
            "review_reasons": self.review_reasons,
            "errors": self.errors,
            "warnings": self.warnings,
            "extraction": self.extraction,
            "parsing": self.parsing,
            "gpa_result": self.gpa_result
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


class TranscriptProcessor:
    """
    Main processor that orchestrates the complete GPA calculation pipeline.

    Pipeline:
    1. Extract text from PDF
    2. Parse courses from text
    3. Convert grades to Carleton scale
    4. Calculate GPA with breakdown
    """

    def __init__(
        self,
        grade_config_path: Optional[str] = None,
        parser_config_path: Optional[str] = None
    ):
        self.pdf_extractor = PDFExtractor()
        self.course_parser = CourseParser(parser_config_path)
        self.gpa_calculator = GPACalculator(grade_config_path)

    def process(
        self,
        pdf_path: str,
        grade_system: str = "auto",
        percentage_system: str = "canadian_percentage"
    ) -> ProcessingResult:
        """
        Process a transcript PDF and compute GPA.

        Args:
            pdf_path: Path to the transcript PDF
            grade_system: Grading system to use for conversion
            percentage_system: Percentage scale to use

        Returns:
            ProcessingResult with complete analysis
        """
        import time
        start_time = time.time()

        result = ProcessingResult(
            success=False,
            pdf_path=pdf_path
        )

        # Step 1: Extract text from PDF
        logger.info(f"Extracting text from: {pdf_path}")
        extraction = self.pdf_extractor.extract(pdf_path)
        result.extraction = extraction.to_dict()

        if extraction.confidence == ExtractionConfidence.FAILED:
            result.errors.append("PDF extraction failed")
            result.errors.extend(extraction.warnings)
            result.processing_time = time.time() - start_time
            return result

        if extraction.confidence == ExtractionConfidence.LOW:
            result.warnings.append("PDF extraction quality is low - results may be incomplete")
            result.requires_manual_review = True
            result.review_reasons.append("Low extraction confidence")

        result.warnings.extend(extraction.warnings)

        # Step 2: Parse courses from extracted text
        logger.info("Parsing courses from extracted text")
        parse_result = self.course_parser.parse(extraction.text)
        result.parsing = parse_result.to_dict()

        if len(parse_result.courses) == 0:
            result.errors.append("No courses could be parsed from the transcript")
            result.processing_time = time.time() - start_time
            return result

        result.warnings.extend(parse_result.warnings)

        # Step 3: Calculate GPA
        logger.info("Calculating GPA")
        gpa_result = self.gpa_calculator.calculate(
            parse_result.courses,
            grade_system=grade_system,
            percentage_system=percentage_system
        )
        result.gpa_result = gpa_result.to_dict()

        result.warnings.extend(gpa_result.warnings)

        # Determine overall success and review requirements
        result.success = True

        if not gpa_result.calculation_complete:
            result.requires_manual_review = True
            result.review_reasons.append("GPA calculation incomplete")

        if len(gpa_result.courses_needing_review) > 0:
            result.requires_manual_review = True
            result.review_reasons.append(
                f"{len(gpa_result.courses_needing_review)} courses need manual review"
            )

        result.processing_time = time.time() - start_time
        logger.info(f"Processing complete in {result.processing_time:.2f}s")

        return result

    def process_and_report(
        self,
        pdf_path: str,
        output_format: str = "summary",
        grade_system: str = "auto",
        percentage_system: str = "canadian_percentage"
    ) -> str:
        """
        Process transcript and return formatted report.

        Args:
            pdf_path: Path to transcript PDF
            output_format: 'summary', 'json', or 'full'
            grade_system: Grading system for conversion
            percentage_system: Percentage scale for conversion

        Returns:
            Formatted report string
        """
        result = self.process(pdf_path, grade_system, percentage_system)

        if output_format == "json":
            return result.to_json()

        elif output_format == "summary":
            if result.success and result.gpa_result:
                # Rebuild GPAResult object for summary
                gpa = GPAResult(
                    gpa=result.gpa_result.get("gpa"),
                    total_credits=result.gpa_result.get("total_credits", 0),
                    total_weighted_points=result.gpa_result.get("total_weighted_points", 0),
                    included_courses=[],
                    excluded_courses=[],
                    courses_needing_review=[],
                    warnings=result.warnings,
                    calculation_complete=not result.requires_manual_review
                )
                return gpa.get_summary()
            else:
                return f"Processing failed:\n" + "\n".join(result.errors)

        else:  # full
            return result.to_json(indent=2)


def main():
    """Command line interface for GPA Calculator"""
    parser = argparse.ArgumentParser(
        description="GPA Calculator - Compute GPA from transcript PDFs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m gpa_calculator.src.main transcript.pdf
  python -m gpa_calculator.src.main transcript.pdf --format json
  python -m gpa_calculator.src.main transcript.pdf --percentage-system us_percentage

Output Formats:
  summary - Human-readable summary (default)
  json    - Structured JSON output
  full    - Complete JSON with all details
        """
    )

    parser.add_argument(
        "pdf_path",
        help="Path to the transcript PDF file"
    )

    parser.add_argument(
        "--format", "-f",
        choices=["summary", "json", "full"],
        default="summary",
        help="Output format (default: summary)"
    )

    parser.add_argument(
        "--grade-system", "-g",
        default="auto",
        help="Grading system to use (default: auto)"
    )

    parser.add_argument(
        "--percentage-system", "-p",
        default="canadian_percentage",
        help="Percentage conversion system (default: canadian_percentage)"
    )

    parser.add_argument(
        "--output", "-o",
        help="Output file path (default: stdout)"
    )

    parser.add_argument(
        "--grade-config",
        help="Path to grade conversion config file"
    )

    parser.add_argument(
        "--parser-config",
        help="Path to parser patterns config file"
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Process transcript
    processor = TranscriptProcessor(
        grade_config_path=args.grade_config,
        parser_config_path=args.parser_config
    )

    output = processor.process_and_report(
        args.pdf_path,
        output_format=args.format,
        grade_system=args.grade_system,
        percentage_system=args.percentage_system
    )

    # Output results
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(output)
        print(f"Results written to: {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()
