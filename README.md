# GPA Calculator MVP

Automated GPA computation system for graduate applications.

## Features

- **PDF Text Extraction**: Extracts course information from machine-readable transcript PDFs
- **Grade Conversion**: Converts various grading systems to Carleton 12-point scale
- **Configurable Rules**: YAML-based configuration for grade conversion and parsing patterns
- **Manual Review Flags**: Clearly identifies courses that require human verification
- **Detailed Breakdown**: Provides complete GPA calculation with included/excluded courses

## Installation

```bash
cd gpa_calculator
pip install pdfplumber pyyaml
```

## Usage

### Command Line

```bash
# Basic usage
python -m src.main samples/sample_transcript.pdf

# JSON output
python -m src.main samples/sample_transcript.pdf --format json

# Full details with custom percentage system
python -m src.main samples/sample_transcript.pdf --format full --percentage-system us_percentage

# Save output to file
python -m src.main samples/sample_transcript.pdf --output results.json --format json
```

### Python API

```python
from src.main import TranscriptProcessor

# Initialize processor
processor = TranscriptProcessor()

# Process transcript
result = processor.process("sample_transcript.pdf")

# Access results
print(f"GPA: {result.gpa_result['gpa']}")
print(f"Needs Review: {result.requires_manual_review}")

# Get formatted summary
summary = processor.process_and_report("sample_transcript.pdf", output_format="summary")
print(summary)
```

## Configuration

### Grade Conversion Rules

Edit `config/grade_scales.yaml` to customize:
- Letter grade mappings
- Percentage to grade conversions
- Excluded grades (pass/fail, withdrawals, etc.)
- Review-required grades

### Parser Patterns

Edit `config/parser_patterns.yaml` to:
- Add regex patterns for different transcript formats
- Configure section markers
- Define ignore patterns

## Supported Grading Systems

- **Letter Grades**: A+, A, A-, B+, B, B-, C+, C, C-, D+, D, D-, F
- **Percentage Grades**: Canadian, US, UK scales
- **4.0 GPA Scale**: Approximate conversion

## Output

### Included Information

1. **Extracted Courses**: Course code, title, credits, grade
2. **Converted Grades**: Original grade → Carleton 12-point equivalent
3. **GPA Calculation**: Weighted average with breakdown
4. **Review Flags**: Courses requiring manual verification

### Example Output

```
============================================================
GPA CALCULATION SUMMARY
============================================================

CALCULATED GPA: 9.45 / 12.00 (Carleton Scale)
Total Credits Included: 30.0
Total Weighted Points: 283.50

Courses Included: 10
Courses Excluded: 2
Courses Needing Review: 1

WARNINGS:
  ⚠ 1 course(s) flagged for manual review - GPA may need adjustment

------------------------------------------------------------
INCLUDED COURSES
------------------------------------------------------------
COMP 1001    Introduction To Computer Science    Cr:3.0  Grade:A    Pts:11
MATH 1002    Calculus I                          Cr:3.0  Grade:A-   Pts:10
...
```

## Extensibility

The system is designed for future extension:

- **New Institutions**: Add patterns to `parser_patterns.yaml`
- **New Countries**: Add grade scales to `grade_scales.yaml`
- **AI Parsing**: Replace/augment `CourseParser` with ML-based extraction
