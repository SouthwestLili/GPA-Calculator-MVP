"""
Course Parser Module
Parses extracted text to identify courses, grades, and credits

"""

import re
import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum

import yaml

logger = logging.getLogger(__name__)


class ParseConfidence(Enum):
    """Confidence level for parsed course data"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    MANUAL_REVIEW = "manual_review"


@dataclass
class ParsedCourse:
    """Represents a single parsed course"""
    course_code: str
    title: str
    credits: Optional[float]
    grade: str
    raw_text: str
    confidence: ParseConfidence
    review_reasons: List[str] = field(default_factory=list)
    line_number: Optional[int] = None

    def to_dict(self) -> dict:
        return {
            "course_code": self.course_code,
            "title": self.title,
            "credits": self.credits,
            "grade": self.grade,
            "confidence": self.confidence.value,
            "review_reasons": self.review_reasons,
            "raw_text": self.raw_text
        }

    def needs_review(self) -> bool:
        return self.confidence == ParseConfidence.MANUAL_REVIEW or len(self.review_reasons) > 0


@dataclass
class ParseResult:
    """Result of parsing a transcript"""
    courses: List[ParsedCourse]
    unparsed_lines: List[str]
    warnings: List[str]
    detected_format: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "courses": [c.to_dict() for c in self.courses],
            "unparsed_lines_count": len(self.unparsed_lines),
            "warnings": self.warnings,
            "detected_format": self.detected_format,
            "total_courses": len(self.courses),
            "courses_needing_review": sum(1 for c in self.courses if c.needs_review())
        }


class CourseParser:
    """
    Parses transcript text to extract course information.
    Uses configurable patterns for flexibility.
    """

    def __init__(self, config_path: Optional[str] = None):
        self.config = self._load_config(config_path)
        self.patterns = self._compile_patterns()

    def _load_config(self, config_path: Optional[str]) -> dict:
        """Load parser configuration from YAML file"""
        if config_path is None:
            # Default config path relative to this file
            config_path = Path(__file__).parent.parent / "config" / "parser_patterns.yaml"

        try:
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning(f"Config file not found: {config_path}, using defaults")
            return self._default_config()

    def _default_config(self) -> dict:
        """Return default configuration if file not found"""
        return {
            "course_patterns": {
                "standard_format": {
                    "pattern": r'(?P<code>[A-Z]{2,4}\s*\d{3,4}[A-Z]?)\s+(?P<title>[\w\s\-\&\:]+?)\s+(?P<credits>\d+\.?\d*)\s+(?P<grade>[A-Z][+-]?|\d{1,3}%?)',
                    "priority": 1
                }
            },
            "ignore_patterns": [r"^\s*$", r"^Page \d+", r"^-+$"]
        }

    def _compile_patterns(self) -> List[tuple]:
        """Compile regex patterns from config"""
        patterns = []
        course_patterns = self.config.get("course_patterns", {})

        for name, pattern_config in course_patterns.items():
            try:
                compiled = re.compile(pattern_config["pattern"], re.IGNORECASE)
                priority = pattern_config.get("priority", 99)
                patterns.append((name, compiled, priority))
            except re.error as e:
                logger.error(f"Invalid regex pattern '{name}': {e}")

        # Sort by priority
        patterns.sort(key=lambda x: x[2])
        return patterns

    def parse(self, text: str) -> ParseResult:
        """
        Parse transcript text to extract courses.

        Args:
            text: Extracted text from transcript PDF

        Returns:
            ParseResult containing parsed courses and metadata
        """
        courses = []
        unparsed = []
        warnings = []
        detected_format = None

        lines = text.split('\n')
        ignore_patterns = [re.compile(p) for p in self.config.get("ignore_patterns", [])]

        for line_num, line in enumerate(lines, 1):
            line = line.strip()

            # Skip empty or ignorable lines
            if not line or any(p.match(line) for p in ignore_patterns):
                continue

            # Try to parse as a course
            parsed_course = self._parse_line(line, line_num)

            if parsed_course:
                courses.append(parsed_course)
                if detected_format is None and parsed_course.confidence in [ParseConfidence.HIGH, ParseConfidence.MEDIUM]:
                    detected_format = "standard"
            else:
                # Check if line might contain course info but wasn't parsed
                if self._might_be_course(line):
                    unparsed.append(line)

        # Post-processing validation
        courses, additional_warnings = self._validate_courses(courses)
        warnings.extend(additional_warnings)

        if len(unparsed) > 5:
            warnings.append(f"{len(unparsed)} lines potentially contain course data but could not be parsed")

        return ParseResult(
            courses=courses,
            unparsed_lines=unparsed,
            warnings=warnings,
            detected_format=detected_format
        )

    def _parse_line(self, line: str, line_num: int) -> Optional[ParsedCourse]:
        """Attempt to parse a single line as a course"""

        for pattern_name, pattern, _ in self.patterns:
            match = pattern.search(line)
            if match:
                groups = match.groupdict()

                # Extract fields
                code = groups.get('code', groups.get('dept', '') + groups.get('number', ''))
                code = self._normalize_code(code)

                title = groups.get('title', '').strip()
                title = self._normalize_title(title)

                credits_str = groups.get('credits', '')
                credits = self._parse_credits(credits_str)

                grade = groups.get('grade', '').strip().upper()
                grade = self._normalize_grade(grade)

                # Assess confidence and review needs
                confidence, review_reasons = self._assess_parse_quality(
                    code, title, credits, grade, line
                )

                return ParsedCourse(
                    course_code=code,
                    title=title,
                    credits=credits,
                    grade=grade,
                    raw_text=line,
                    confidence=confidence,
                    review_reasons=review_reasons,
                    line_number=line_num
                )

        return None

    def _normalize_code(self, code: str) -> str:
        """Normalize course code format"""
        code = code.strip().upper()
        # Remove extra spaces
        code = re.sub(r'\s+', ' ', code)
        return code

    def _normalize_title(self, title: str) -> str:
        """Normalize course title"""
        title = title.strip()
        # Remove multiple spaces
        title = re.sub(r'\s+', ' ', title)
        # Title case
        title = title.title()
        return title

    def _normalize_grade(self, grade: str) -> str:
        """Normalize grade format"""
        grade = grade.strip().upper()
        # Remove % if present for percentages
        if grade.endswith('%'):
            grade = grade[:-1]
        return grade

    def _parse_credits(self, credits_str: str) -> Optional[float]:
        """Parse credits string to float"""
        if not credits_str:
            return None
        try:
            return float(credits_str)
        except ValueError:
            return None

    def _might_be_course(self, line: str) -> bool:
        """Check if a line might contain course information"""
        # Look for course-code-like patterns
        has_code = bool(re.search(r'[A-Z]{2,4}\s*\d{3,4}', line, re.IGNORECASE))
        has_grade = bool(re.search(r'\b[A-F][+-]?\b|\b\d{2,3}\b', line))
        return has_code or has_grade

    def _assess_parse_quality(
        self,
        code: str,
        title: str,
        credits: Optional[float],
        grade: str,
        raw_line: str
    ) -> tuple:
        """Assess the quality of a parsed course and identify review needs"""

        review_reasons = []

        # Check course code
        if not code or len(code) < 4:
            review_reasons.append("Course code appears incomplete or invalid")

        # Check title
        if not title or len(title) < 3:
            review_reasons.append("Course title is missing or too short")

        # Check credits
        if credits is None:
            review_reasons.append("Credits could not be determined")
        elif credits <= 0 or credits > 12:
            review_reasons.append(f"Unusual credit value: {credits}")

        # Check grade
        if not grade:
            review_reasons.append("Grade is missing")
        elif not self._is_valid_grade(grade):
            review_reasons.append(f"Unrecognized grade format: {grade}")

        # Determine confidence
        if len(review_reasons) == 0:
            confidence = ParseConfidence.HIGH
        elif len(review_reasons) == 1:
            confidence = ParseConfidence.MEDIUM
        elif len(review_reasons) <= 2:
            confidence = ParseConfidence.LOW
        else:
            confidence = ParseConfidence.MANUAL_REVIEW

        return confidence, review_reasons

    def _is_valid_grade(self, grade: str) -> bool:
        """Check if grade matches known formats"""
        # Letter grades
        if re.match(r'^[A-F][+-]?$', grade):
            return True
        # Percentage (0-100)
        try:
            val = float(grade)
            return 0 <= val <= 100
        except ValueError:
            pass
        # Common pass/fail grades
        if grade in ['P', 'F', 'CR', 'NC', 'W', 'WD', 'AU', 'I', 'IP', 'TR', 'S', 'U']:
            return True
        return False

    def _validate_courses(self, courses: List[ParsedCourse]) -> tuple:
        """Validate and clean up parsed courses"""
        warnings = []

        # Check for duplicates
        seen_codes = {}
        for course in courses:
            if course.course_code in seen_codes:
                course.review_reasons.append("Possible duplicate course")
                if course.confidence == ParseConfidence.HIGH:
                    course.confidence = ParseConfidence.MEDIUM
            else:
                seen_codes[course.course_code] = course

        # Check for reasonable number of courses
        if len(courses) == 0:
            warnings.append("No courses could be parsed from the transcript")
        elif len(courses) < 3:
            warnings.append("Very few courses parsed - transcript may not have been fully extracted")

        return courses, warnings


def parse_transcript(text: str, config_path: Optional[str] = None) -> ParseResult:
    """Convenience function to parse transcript text"""
    parser = CourseParser(config_path)
    return parser.parse(text)
