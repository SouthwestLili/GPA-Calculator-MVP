"""
GPA Calculator Module
Computes GPA with detailed breakdown

"""

import logging
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

from .course_parser import ParsedCourse, ParseConfidence
from .grade_converter import GradeConverter, ConvertedGrade, ConversionConfidence

logger = logging.getLogger(__name__)


@dataclass
class CourseGPAEntry:
    """Single course entry in GPA calculation"""
    course_code: str
    title: str
    credits: Optional[float]
    original_grade: str
    carleton_points: Optional[float]
    carleton_letter: Optional[str]
    weighted_points: Optional[float]  # credits * carleton_points
    included_in_gpa: bool
    exclusion_reason: Optional[str] = None
    review_required: bool = False
    review_reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "course_code": self.course_code,
            "title": self.title,
            "credits": self.credits,
            "original_grade": self.original_grade,
            "carleton_points": self.carleton_points,
            "carleton_letter": self.carleton_letter,
            "weighted_points": self.weighted_points,
            "included_in_gpa": self.included_in_gpa,
            "exclusion_reason": self.exclusion_reason,
            "review_required": self.review_required,
            "review_reasons": self.review_reasons
        }


@dataclass
class GPAResult:
    """Complete GPA calculation result"""
    gpa: Optional[float]
    total_credits: float
    total_weighted_points: float
    included_courses: List[CourseGPAEntry]
    excluded_courses: List[CourseGPAEntry]
    courses_needing_review: List[CourseGPAEntry]
    warnings: List[str]
    calculation_complete: bool

    def to_dict(self) -> dict:
        return {
            "gpa": round(self.gpa, 2) if self.gpa is not None else None,
            "total_credits": self.total_credits,
            "total_weighted_points": round(self.total_weighted_points, 2),
            "included_course_count": len(self.included_courses),
            "excluded_course_count": len(self.excluded_courses),
            "review_required_count": len(self.courses_needing_review),
            "calculation_complete": self.calculation_complete,
            "warnings": self.warnings,
            "included_courses": [c.to_dict() for c in self.included_courses],
            "excluded_courses": [c.to_dict() for c in self.excluded_courses],
            "courses_needing_review": [c.to_dict() for c in self.courses_needing_review]
        }

    def get_summary(self) -> str:
        """Generate human-readable summary"""
        lines = [
            "=" * 60,
            "GPA CALCULATION SUMMARY",
            "=" * 60,
            ""
        ]

        if self.gpa is not None:
            lines.append(f"CALCULATED GPA: {self.gpa:.2f} / 12.00 (Carleton Scale)")
        else:
            lines.append("CALCULATED GPA: Unable to compute")

        lines.extend([
            f"Total Credits Included: {self.total_credits}",
            f"Total Weighted Points: {self.total_weighted_points:.2f}",
            "",
            f"Courses Included: {len(self.included_courses)}",
            f"Courses Excluded: {len(self.excluded_courses)}",
            f"Courses Needing Review: {len(self.courses_needing_review)}",
            ""
        ])

        if self.warnings:
            lines.append("WARNINGS:")
            for w in self.warnings:
                lines.append(f"  ⚠ {w}")
            lines.append("")

        if not self.calculation_complete:
            lines.append("⚠ CALCULATION INCOMPLETE - Manual review required")
            lines.append("")

        # Included courses breakdown
        lines.extend([
            "-" * 60,
            "INCLUDED COURSES",
            "-" * 60
        ])

        for course in self.included_courses:
            pts = course.carleton_points if course.carleton_points is not None else "N/A"
            lines.append(
                f"{course.course_code:<12} {course.title:<30} "
                f"Cr:{course.credits:<4} Grade:{course.original_grade:<4} "
                f"Pts:{pts}"
            )

        # Excluded courses
        if self.excluded_courses:
            lines.extend([
                "",
                "-" * 60,
                "EXCLUDED COURSES",
                "-" * 60
            ])

            for course in self.excluded_courses:
                reason = course.exclusion_reason or "Unknown"
                lines.append(
                    f"{course.course_code:<12} {course.title:<30} "
                    f"Grade:{course.original_grade:<4} Reason: {reason}"
                )

        # Courses needing review
        if self.courses_needing_review:
            lines.extend([
                "",
                "-" * 60,
                "COURSES REQUIRING MANUAL REVIEW",
                "-" * 60
            ])

            for course in self.courses_needing_review:
                lines.append(f"{course.course_code}: {course.title}")
                for reason in course.review_reasons:
                    lines.append(f"  → {reason}")

        lines.append("")
        lines.append("=" * 60)

        return "\n".join(lines)


class GPACalculator:
    """
    Calculates GPA from parsed courses using Carleton 12-point scale.
    Provides detailed breakdown and identifies courses needing review.
    """

    def __init__(self, config_path: Optional[str] = None):
        self.grade_converter = GradeConverter(config_path)

    def calculate(
        self,
        courses: List[ParsedCourse],
        grade_system: str = "auto",
        percentage_system: str = "canadian_percentage"
    ) -> GPAResult:
        """
        Calculate GPA from parsed courses.

        Args:
            courses: List of ParsedCourse objects
            grade_system: Grading system for conversion
            percentage_system: Percentage scale for conversion

        Returns:
            GPAResult with complete calculation and breakdown
        """
        included = []
        excluded = []
        needs_review = []
        warnings = []

        total_credits = 0.0
        total_weighted_points = 0.0

        for course in courses:
            # Convert grade
            converted = self.grade_converter.convert(
                course.grade,
                grade_system=grade_system,
                percentage_system=percentage_system
            )

            # Build entry
            entry = self._build_entry(course, converted)

            # Determine if course should be included
            if converted.is_excluded:
                entry.included_in_gpa = False
                entry.exclusion_reason = converted.exclusion_reason
                excluded.append(entry)

            elif entry.review_required:
                # Still include in calculation if possible, but flag for review
                if self._can_include(entry):
                    included.append(entry)
                    total_credits += entry.credits or 0
                    total_weighted_points += entry.weighted_points or 0
                else:
                    excluded.append(entry)
                needs_review.append(entry)

            elif self._can_include(entry):
                included.append(entry)
                total_credits += entry.credits or 0
                total_weighted_points += entry.weighted_points or 0

            else:
                entry.included_in_gpa = False
                entry.exclusion_reason = "Missing credits or grade points"
                excluded.append(entry)

        # Calculate GPA
        if total_credits > 0:
            gpa = total_weighted_points / total_credits
            calculation_complete = len(needs_review) == 0
        else:
            gpa = None
            calculation_complete = False
            warnings.append("No valid credits found for GPA calculation")

        # Additional warnings
        if len(needs_review) > 0:
            warnings.append(
                f"{len(needs_review)} course(s) flagged for manual review - "
                "GPA may need adjustment"
            )

        if len(included) < 3:
            warnings.append(
                "Very few courses included in calculation - "
                "verify transcript was fully parsed"
            )

        return GPAResult(
            gpa=gpa,
            total_credits=total_credits,
            total_weighted_points=total_weighted_points,
            included_courses=included,
            excluded_courses=excluded,
            courses_needing_review=needs_review,
            warnings=warnings,
            calculation_complete=calculation_complete
        )

    def _build_entry(
        self,
        course: ParsedCourse,
        converted: ConvertedGrade
    ) -> CourseGPAEntry:
        """Build a CourseGPAEntry from parsed course and converted grade"""

        review_reasons = list(course.review_reasons)  # Copy

        # Add conversion notes to review reasons
        if converted.confidence in [ConversionConfidence.UNCERTAIN, ConversionConfidence.FAILED]:
            review_reasons.extend(converted.notes)

        # Calculate weighted points
        weighted_points = None
        if course.credits is not None and converted.carleton_points is not None:
            weighted_points = course.credits * converted.carleton_points

        # Determine if review is required
        review_required = (
            course.confidence == ParseConfidence.MANUAL_REVIEW or
            converted.confidence in [ConversionConfidence.UNCERTAIN, ConversionConfidence.FAILED] or
            len(review_reasons) > 0
        )

        return CourseGPAEntry(
            course_code=course.course_code,
            title=course.title,
            credits=course.credits,
            original_grade=course.grade,
            carleton_points=converted.carleton_points,
            carleton_letter=converted.carleton_letter,
            weighted_points=weighted_points,
            included_in_gpa=True,  # Will be updated if excluded
            review_required=review_required,
            review_reasons=review_reasons
        )

    def _can_include(self, entry: CourseGPAEntry) -> bool:
        """Check if entry has required data for GPA calculation"""
        return (
            entry.credits is not None and
            entry.credits > 0 and
            entry.carleton_points is not None
        )


def calculate_gpa(
    courses: List[ParsedCourse],
    config_path: Optional[str] = None,
    grade_system: str = "auto",
    percentage_system: str = "canadian_percentage"
) -> GPAResult:
    """Convenience function to calculate GPA"""
    calculator = GPACalculator(config_path)
    return calculator.calculate(courses, grade_system, percentage_system)
