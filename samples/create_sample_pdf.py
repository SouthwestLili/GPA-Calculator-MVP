"""
Create a sample transcript PDF for testing

"""

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer


def create_sample_transcript(output_path: str):
    """Create a sample transcript PDF for testing"""

    doc = SimpleDocTemplate(output_path, pagesize=letter)
    styles = getSampleStyleSheet()
    elements = []

    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=18,
        spaceAfter=20,
        alignment=1
    )
    elements.append(Paragraph("OFFICIAL ACADEMIC TRANSCRIPT", title_style))
    elements.append(Spacer(1, 0.25 * inch))

    # Student Info
    info_style = styles['Normal']
    elements.append(Paragraph("<b>Student:</b> Jane Smith", info_style))
    elements.append(Paragraph("<b>Student ID:</b> 123456789", info_style))
    elements.append(Paragraph("<b>Program:</b> Bachelor of Computer Science", info_style))
    elements.append(Spacer(1, 0.25 * inch))

    # Fall 2023 Term
    elements.append(Paragraph("<b>Fall 2023</b>", styles['Heading2']))

    fall_data = [
        ['Course', 'Title', 'Credits', 'Grade'],
        ['COMP 1001', 'Introduction to Computer Science', '3.0', 'A'],
        ['MATH 1002', 'Calculus I', '3.0', 'A-'],
        ['ENGL 1003', 'Academic Writing', '3.0', 'B+'],
        ['PSYC 1004', 'Introduction to Psychology', '3.0', 'B'],
    ]

    fall_table = Table(fall_data, colWidths=[1.2*inch, 3*inch, 0.8*inch, 0.8*inch])
    fall_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    elements.append(fall_table)
    elements.append(Spacer(1, 0.25 * inch))

    # Winter 2024 Term
    elements.append(Paragraph("<b>Winter 2024</b>", styles['Heading2']))

    winter_data = [
        ['Course', 'Title', 'Credits', 'Grade'],
        ['COMP 2001', 'Data Structures', '3.0', 'A+'],
        ['MATH 2002', 'Linear Algebra', '3.0', 'B+'],
        ['PHYS 1001', 'Mechanics', '3.0', '78'],  # Percentage grade
        ['HIST 1001', 'World History', '3.0', 'CR'],  # Credit - excluded
    ]

    winter_table = Table(winter_data, colWidths=[1.2*inch, 3*inch, 0.8*inch, 0.8*inch])
    winter_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    elements.append(winter_table)
    elements.append(Spacer(1, 0.25 * inch))

    # Summer 2024 Term
    elements.append(Paragraph("<b>Summer 2024</b>", styles['Heading2']))

    summer_data = [
        ['Course', 'Title', 'Credits', 'Grade'],
        ['COMP 3001', 'Algorithms', '3.0', '92'],  # Percentage
        ['COMP 3002', 'Operating Systems', '3.0', 'A-'],
        ['STAT 2001', 'Statistics', '3.0', 'B'],
    ]

    summer_table = Table(summer_data, colWidths=[1.2*inch, 3*inch, 0.8*inch, 0.8*inch])
    summer_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.white),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    elements.append(summer_table)
    elements.append(Spacer(1, 0.5 * inch))

    # Summary
    elements.append(Paragraph("<b>Academic Summary</b>", styles['Heading2']))
    elements.append(Paragraph("Total Credits Attempted: 33.0", info_style))
    elements.append(Paragraph("Total Credits Earned: 33.0", info_style))

    # Build PDF
    doc.build(elements)
    print(f"Sample transcript created: {output_path}")


if __name__ == "__main__":
    create_sample_transcript("samples/sample_transcript.pdf")
