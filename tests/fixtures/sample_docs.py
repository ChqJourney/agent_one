"""Create sample documents for testing."""
from pathlib import Path
from docx import Document
from openpyxl import Workbook


def create_sample_word():
    """Create a sample Word document."""
    doc = Document()
    doc.add_heading("Test Report", 0)
    doc.add_paragraph("Company Name: ABC Corporation")
    doc.add_paragraph("Amount: $100,000")
    doc.add_paragraph("Date: 2024-01-15")
    doc.add_paragraph("Contact: John Doe")
    
    path = Path(__file__).parent / "test_report.docx"
    doc.save(path)
    return path


def create_sample_excel():
    """Create a sample Excel file."""
    wb = Workbook()
    ws = wb.active
    ws['A1'] = "Company Name"
    ws['B1'] = "Amount"
    ws['C1'] = "Date"
    ws['A2'] = "XYZ Inc"
    ws['B2'] = "50000"
    ws['C2'] = "2024-02-20"
    
    path = Path(__file__).parent / "test_data.xlsx"
    wb.save(path)
    return path


if __name__ == "__main__":
    create_sample_word()
    create_sample_excel()
    print("Sample documents created")
