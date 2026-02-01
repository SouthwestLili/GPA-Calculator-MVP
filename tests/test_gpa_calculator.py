"""
Test Suite for GPA Calculator
Tests all components of the GPA calculation pipeline

"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.grade_converter import GradeConverter, ConversionConfidence
from src.course_parser import CourseParser, ParsedCourse, ParseConfidence
from src.gpa_calculator import GPACalculator


def test_grade_converter():
    """Test grade conversion functionality"""
    print("\n" + "="*60)
    print("TESTING: Grade Converter")
    print("="*60)

    converter = GradeConverter()

    # Test letter grades
    test_cases = [
        ("A+", 12, "exact"),
        ("A", 11, "exact"),
        ("A-", 10, "exact"),
        ("B+", 9, "exact"),
        ("B", 8, "exact"),
        ("B-", 7, "exact"),
        ("C+", 6, "exact"),
        ("C", 5, "exact"),
        ("F", 0, "exact"),
        ("95", 12, "exact"),  # Canadian percentage
        ("85", 11, "exact"),
        ("75", 8, "exact"),
        ("P", None, "exclusion"),  # Pass - excluded
        ("W", None, "exclusion"),  # Withdrawal - excluded
    ]

    passed = 0
    failed = 0

    for grade, expected_points, expected_method in test_cases:
        result = converter.convert(grade)

        if expected_method == "exclusion":
            if result.is_excluded:
                print(f"✓ {grade} correctly excluded")
                passed += 1
            else:
                print(f"✗ {grade} should be excluded but got: {result.carleton_points}")
                failed += 1
        else:
            if result.carleton_points == expected_points:
                print(f"✓ {grade} -> {result.carleton_points} ({result.carleton_letter})")
                passed += 1
            else:
                print(f"✗ {grade}: expected {expected_points}, got {result.carleton_points}")
                failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    return failed == 0


def test_course_parser():
    """Test course parsing functionality"""
    print("\n" + "="*60)
    print("TESTING: Course Parser")
    print("="*60)

    parser = CourseParser()

    # Sample transcript text
    sample_text = """
    ACADEMIC TRANSCRIPT
    Student: John Doe

    Fall 2023
    COMP 1001    Introduction to Computer Science    3.0    A
    MATH 1002    Calculus I                          3.0    A-
    ENGL 1003    Academic Writing                    3.0    B+
    PSYC 1004    Introduction to Psychology          3.0    B

    Winter 2024
    COMP 2001    Data Structures                     3.0    A+
    MATH 2002    Linear Algebra                      3.0    B+
    PHYS 1001    Mechanics                           3.0    C+
    HIST 1001    World History                       3.0    CR

    Total Credits: 24.0
    """

    result = parser.parse(sample_text)

    print(f"\nParsed {len(result.courses)} courses:")
    for course in result.courses:
        confidence_marker = "✓" if course.confidence in [ParseConfidence.HIGH, ParseConfidence.MEDIUM] else "?"
        print(f"  {confidence_marker} {course.course_code}: {course.title} | {course.credits} cr | {course.grade}")

    if result.warnings:
        print(f"\nWarnings: {result.warnings}")

    success = len(result.courses) >= 7
    print(f"\nResult: {'PASSED' if success else 'FAILED'} (expected >= 7 courses)")
    return success


def test_gpa_calculation():
    """Test GPA calculation functionality"""
    print("\n" + "="*60)
    print("TESTING: GPA Calculator")
    print("="*60)

    # Create test courses manually
    test_courses = [
        ParsedCourse(
            course_code="COMP 1001",
            title="Intro to CS",
            credits=3.0,
            grade="A",
            raw_text="",
            confidence=ParseConfidence.HIGH
        ),
        ParsedCourse(
            course_code="MATH 1002",
            title="Calculus I",
            credits=3.0,
            grade="A-",
            raw_text="",
            confidence=ParseConfidence.HIGH
        ),
        ParsedCourse(
            course_code="ENGL 1003",
            title="Writing",
            credits=3.0,
            grade="B+",
            raw_text="",
            confidence=ParseConfidence.HIGH
        ),
        ParsedCourse(
            course_code="PSYC 1004",
            title="Psychology",
            credits=3.0,
            grade="B",
            raw_text="",
            confidence=ParseConfidence.HIGH
        ),
        ParsedCourse(
            course_code="HIST 1001",
            title="History",
            credits=3.0,
            grade="CR",  # Should be excluded
            raw_text="",
            confidence=ParseConfidence.HIGH
        ),
    ]

    calculator = GPACalculator()
    result = calculator.calculate(test_courses)

    print(f"\nGPA Calculation Results:")
    print(f"  GPA: {result.gpa:.2f} / 12.00")
    print(f"  Total Credits: {result.total_credits}")
    print(f"  Included Courses: {len(result.included_courses)}")
    print(f"  Excluded Courses: {len(result.excluded_courses)}")

    # Expected: (11*3 + 10*3 + 9*3 + 8*3) / 12 = 114 / 12 = 9.5
    expected_gpa = 9.5
    tolerance = 0.1

    success = abs(result.gpa - expected_gpa) < tolerance
    print(f"\n  Expected GPA: {expected_gpa}")
    print(f"  Result: {'PASSED' if success else 'FAILED'}")

    return success


def test_percentage_conversion():
    """Test percentage grade conversion"""
    print("\n" + "="*60)
    print("TESTING: Percentage Grade Conversion")
    print("="*60)

    converter = GradeConverter()

    # Canadian percentage tests
    canadian_tests = [
        (95, 12),  # A+
        (87, 11),  # A
        (82, 10),  # A-
        (78, 9),   # B+
        (74, 8),   # B
        (71, 7),   # B-
        (68, 6),   # C+
        (65, 5),   # C
        (61, 4),   # C-
        (45, 0),   # F
    ]

    passed = 0
    for percentage, expected in canadian_tests:
        result = converter.convert(str(percentage), percentage_system="canadian_percentage")
        if result.carleton_points == expected:
            print(f"✓ {percentage}% -> {result.carleton_points} points ({result.carleton_letter})")
            passed += 1
        else:
            print(f"✗ {percentage}%: expected {expected}, got {result.carleton_points}")

    print(f"\nResults: {passed}/{len(canadian_tests)} passed")
    return passed == len(canadian_tests)


def run_all_tests():
    """Run all tests and report results"""
    print("\n" + "="*60)
    print("GPA CALCULATOR - TEST SUITE")
    print("="*60)

    tests = [
        ("Grade Converter", test_grade_converter),
        ("Course Parser", test_course_parser),
        ("GPA Calculation", test_gpa_calculation),
        ("Percentage Conversion", test_percentage_conversion),
    ]

    results = []
    for name, test_func in tests:
        try:
            success = test_func()
            results.append((name, success))
        except Exception as e:
            print(f"\n✗ {name} raised exception: {e}")
            results.append((name, False))

    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)

    passed = sum(1 for _, s in results if s)
    total = len(results)

    for name, success in results:
        status = "✓ PASSED" if success else "✗ FAILED"
        print(f"  {status}: {name}")

    print(f"\nOverall: {passed}/{total} test suites passed")

    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
