"""
Grade Converter Module
Converts grades from various systems to Carleton 12-point scale

"""

import re
import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, Dict, List, Any
from enum import Enum

import yaml

logger = logging.getLogger(__name__)


class ConversionConfidence(Enum):
    """Confidence level for grade conversion"""
    EXACT = "exact"           # Direct mapping found
    INFERRED = "inferred"     # Reasonable inference made
    UNCERTAIN = "uncertain"   # Best guess, needs review
    FAILED = "failed"         # Could not convert


@dataclass
class ConvertedGrade:
    """Result of converting a single grade"""
    original_grade: str
    carleton_points: Optional[float]
    carleton_letter: Optional[str]
    confidence: ConversionConfidence
    conversion_method: str
    notes: List[str] = field(default_factory=list)
    is_excluded: bool = False
    exclusion_reason: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "original_grade": self.original_grade,
            "carleton_points": self.carleton_points,
            "carleton_letter": self.carleton_letter,
            "confidence": self.confidence.value,
            "conversion_method": self.conversion_method,
            "notes": self.notes,
            "is_excluded": self.is_excluded,
            "exclusion_reason": self.exclusion_reason
        }


class GradeConverter:
    """
    Converts grades from various grading systems to Carleton 12-point scale.
    Supports letter grades, percentages, and various institutional formats.
    """

    def __init__(self, config_path: Optional[str] = None):
        self.config = self._load_config(config_path)
        self._build_lookup_tables()

    def _load_config(self, config_path: Optional[str]) -> dict:
        """Load grade conversion configuration"""
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config" / "grade_scales.yaml"

        try:
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning(f"Config file not found: {config_path}, using defaults")
            return self._default_config()

    def _default_config(self) -> dict:
        """Default configuration if file not found"""
        return {
            "letter_grade_systems": {
                "standard_letter": {
                    "conversion_to_carleton": {
                        "A+": 12, "A": 11, "A-": 10,
                        "B+": 9, "B": 8, "B-": 7,
                        "C+": 6, "C": 5, "C-": 4,
                        "D+": 3, "D": 2, "D-": 1,
                        "F": 0
                    }
                }
            },
            "percentage_systems": {
                "canadian_percentage": {
                    "ranges": [
                        {"min": 90, "max": 100, "carleton": 12},
                        {"min": 85, "max": 89, "carleton": 11},
                        {"min": 80, "max": 84, "carleton": 10},
                        {"min": 77, "max": 79, "carleton": 9},
                        {"min": 73, "max": 76, "carleton": 8},
                        {"min": 70, "max": 72, "carleton": 7},
                        {"min": 67, "max": 69, "carleton": 6},
                        {"min": 63, "max": 66, "carleton": 5},
                        {"min": 60, "max": 62, "carleton": 4},
                        {"min": 57, "max": 59, "carleton": 3},
                        {"min": 53, "max": 56, "carleton": 2},
                        {"min": 50, "max": 52, "carleton": 1},
                        {"min": 0, "max": 49, "carleton": 0}
                    ]
                }
            },
            "excluded_grades": ["P", "CR", "NC", "W", "WD", "AU", "I", "IP", "TR", "S", "U"],
            "review_required_grades": ["I", "IP", "NR"]
        }

    def _build_lookup_tables(self):
        """Build efficient lookup tables from config"""
        # Letter grade lookup
        self.letter_lookup = {}
        letter_systems = self.config.get("letter_grade_systems", {})
        for system_name, system_config in letter_systems.items():
            conversions = system_config.get("conversion_to_carleton", {})
            for grade, points in conversions.items():
                # Use first system's values as default
                if grade.upper() not in self.letter_lookup:
                    self.letter_lookup[grade.upper()] = points

        # Carleton reference for reverse lookup
        self.carleton_scale = self.config.get("carleton_12_point", {}).get("grades", {})
        if not self.carleton_scale:
            self.carleton_scale = {
                "A+": 12, "A": 11, "A-": 10,
                "B+": 9, "B": 8, "B-": 7,
                "C+": 6, "C": 5, "C-": 4,
                "D+": 3, "D": 2, "D-": 1,
                "F": 0
            }

        # Build reverse lookup (points to letter)
        self.points_to_letter = {v: k for k, v in self.carleton_scale.items()}

        # Excluded grades
        self.excluded_grades = set(
            g.upper() for g in self.config.get("excluded_grades", [])
        )

        # Review required grades
        self.review_grades = set(
            g.upper() for g in self.config.get("review_required_grades", [])
        )

    def convert(
        self,
        grade: str,
        grade_system: str = "auto",
        percentage_system: str = "canadian_percentage"
    ) -> ConvertedGrade:
        """
        Convert a grade to Carleton 12-point scale.

        Args:
            grade: The grade to convert (letter or percentage)
            grade_system: The grading system to use, or "auto" for auto-detection
            percentage_system: The percentage conversion system to use

        Returns:
            ConvertedGrade with conversion result and metadata
        """
        grade = str(grade).strip().upper()

        # Check if grade should be excluded
        if self._is_excluded(grade):
            return ConvertedGrade(
                original_grade=grade,
                carleton_points=None,
                carleton_letter=None,
                confidence=ConversionConfidence.EXACT,
                conversion_method="exclusion",
                is_excluded=True,
                exclusion_reason=f"Grade '{grade}' is excluded from GPA calculation (pass/fail, withdrawal, etc.)"
            )

        # Check if grade needs review
        notes = []
        if grade in self.review_grades:
            notes.append(f"Grade '{grade}' flagged for manual review")

        # Try to convert
        if grade_system == "auto":
            return self._auto_convert(grade, percentage_system, notes)
        else:
            return self._convert_with_system(grade, grade_system, percentage_system, notes)

    def _is_excluded(self, grade: str) -> bool:
        """Check if grade should be excluded from GPA"""
        return grade in self.excluded_grades

    def _auto_convert(
        self,
        grade: str,
        percentage_system: str,
        notes: List[str]
    ) -> ConvertedGrade:
        """Auto-detect grade type and convert"""

        # Try letter grade first
        if grade in self.letter_lookup:
            points = self.letter_lookup[grade]
            return ConvertedGrade(
                original_grade=grade,
                carleton_points=points,
                carleton_letter=self.points_to_letter.get(points, grade),
                confidence=ConversionConfidence.EXACT,
                conversion_method="letter_grade_direct",
                notes=notes
            )

        # Try percentage
        try:
            percentage = float(grade.replace('%', ''))
            if 0 <= percentage <= 100:
                return self._convert_percentage(grade, percentage, percentage_system, notes)
        except ValueError:
            pass

        # Try as GPA point value (4.0 scale)
        try:
            gpa_value = float(grade)
            if 0 <= gpa_value <= 4.0:
                return self._convert_gpa_scale(grade, gpa_value, notes)
        except ValueError:
            pass

        # Unknown format
        return ConvertedGrade(
            original_grade=grade,
            carleton_points=None,
            carleton_letter=None,
            confidence=ConversionConfidence.FAILED,
            conversion_method="failed",
            notes=notes + [f"Could not recognize grade format: '{grade}'"]
        )

    def _convert_with_system(
        self,
        grade: str,
        grade_system: str,
        percentage_system: str,
        notes: List[str]
    ) -> ConvertedGrade:
        """Convert using specified system"""
        letter_systems = self.config.get("letter_grade_systems", {})

        if grade_system in letter_systems:
            conversions = letter_systems[grade_system].get("conversion_to_carleton", {})
            if grade in conversions:
                points = conversions[grade]
                return ConvertedGrade(
                    original_grade=grade,
                    carleton_points=points,
                    carleton_letter=self.points_to_letter.get(points, grade),
                    confidence=ConversionConfidence.EXACT,
                    conversion_method=f"letter_grade_{grade_system}",
                    notes=notes
                )

        # Fall back to auto-detection
        notes.append(f"Specified system '{grade_system}' did not match; using auto-detection")
        return self._auto_convert(grade, percentage_system, notes)

    def _convert_percentage(
        self,
        original: str,
        percentage: float,
        system: str,
        notes: List[str]
    ) -> ConvertedGrade:
        """Convert percentage grade to Carleton scale"""
        percentage_systems = self.config.get("percentage_systems", {})
        system_config = percentage_systems.get(system, {})
        ranges = system_config.get("ranges", [])

        for range_config in ranges:
            min_val = range_config.get("min", 0)
            max_val = range_config.get("max", 100)
            if min_val <= percentage <= max_val:
                points = range_config.get("carleton")
                letter = range_config.get("letter", self.points_to_letter.get(points, ""))
                return ConvertedGrade(
                    original_grade=original,
                    carleton_points=points,
                    carleton_letter=letter,
                    confidence=ConversionConfidence.EXACT,
                    conversion_method=f"percentage_{system}",
                    notes=notes
                )

        # Percentage out of expected range
        return ConvertedGrade(
            original_grade=original,
            carleton_points=None,
            carleton_letter=None,
            confidence=ConversionConfidence.FAILED,
            conversion_method="percentage_failed",
            notes=notes + [f"Percentage {percentage} out of expected range"]
        )

    def _convert_gpa_scale(
        self,
        original: str,
        gpa: float,
        notes: List[str]
    ) -> ConvertedGrade:
        """Convert 4.0 scale GPA to Carleton scale"""
        # Approximate mapping from 4.0 to 12-point
        # 4.0 -> 12, 0.0 -> 0, linear interpolation
        carleton_points = round(gpa * 3)  # 4.0 * 3 = 12
        carleton_points = max(0, min(12, carleton_points))

        return ConvertedGrade(
            original_grade=original,
            carleton_points=carleton_points,
            carleton_letter=self.points_to_letter.get(carleton_points, ""),
            confidence=ConversionConfidence.INFERRED,
            conversion_method="gpa_4point_inferred",
            notes=notes + ["Converted from 4.0 scale using linear approximation"]
        )

    def get_supported_systems(self) -> Dict[str, List[str]]:
        """Get list of supported grading systems"""
        return {
            "letter_grade_systems": list(self.config.get("letter_grade_systems", {}).keys()),
            "percentage_systems": list(self.config.get("percentage_systems", {}).keys())
        }


def convert_grade(
    grade: str,
    config_path: Optional[str] = None,
    grade_system: str = "auto",
    percentage_system: str = "canadian_percentage"
) -> ConvertedGrade:
    """Convenience function to convert a single grade"""
    converter = GradeConverter(config_path)
    return converter.convert(grade, grade_system, percentage_system)
