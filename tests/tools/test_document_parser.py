import tempfile
from pathlib import Path
from tools.document_parser import parse_word_document, parse_excel_file


def test_parse_word_document():
    from docx import Document
    with tempfile.NamedTemporaryFile(suffix='.docx', delete=False) as f:
        doc = Document()
        doc.add_paragraph("Test paragraph")
        doc.save(f.name)
        temp_path = f.name
    
    try:
        result = parse_word_document(temp_path)
        assert "Test paragraph" in result
    finally:
        Path(temp_path).unlink()


def test_parse_excel_file():
    from openpyxl import Workbook
    with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as f:
        wb = Workbook()
        ws = wb.active
        ws['A1'] = "Name"
        ws['B1'] = "Value"
        ws['A2'] = "Test"
        ws['B2'] = "123"
        wb.save(f.name)
        temp_path = f.name
    
    try:
        result = parse_excel_file(temp_path)
        assert "Name" in result
        assert "Test" in result
    finally:
        Path(temp_path).unlink()
