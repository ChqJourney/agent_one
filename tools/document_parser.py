from pathlib import Path
from typing import Any


def parse_word_document(file_path: str) -> str:
    """
    Parse Word document and extract text.
    
    Args:
        file_path: Path to .docx file
    
    Returns:
        Extracted text content
    """
    from docx import Document
    
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    doc = Document(path)
    
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    
    tables_content = []
    for table in doc.tables:
        for row in table.rows:
            row_text = [cell.text for cell in row.cells]
            tables_content.append(" | ".join(row_text))
    
    return "\n\n".join(["\n".join(paragraphs)] + tables_content)


def parse_excel_file(file_path: str, sheet_name: str | None = None) -> str:
    """
    Parse Excel file and extract data.
    
    Args:
        file_path: Path to .xlsx or .xls file
        sheet_name: Optional sheet name (uses first sheet if not provided)
    
    Returns:
        Extracted content as string
    """
    from openpyxl import load_workbook
    
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    wb = load_workbook(path, data_only=True)
    
    if sheet_name:
        ws = wb[sheet_name]
    else:
        ws = wb.active
    
    rows = []
    for row in ws.iter_rows(values_only=True):
        row_text = [str(cell) if cell is not None else "" for cell in row]
        if any(row_text):
            rows.append(" | ".join(row_text))
    
    wb.close()
    return "\n".join(rows)


def extract_fields_from_text(
    text: str,
    fields: list[str],
    llm=None
) -> dict[str, Any]:
    """
    Use LLM to extract predefined fields from text.
    
    Args:
        text: Text content to extract from
        fields: List of field names to extract
        llm: Optional LLM instance (uses default if not provided)
    
    Returns:
        Dictionary of extracted fields
    """
    from graph.llm import get_llm
    
    if llm is None:
        llm = get_llm()
    
    prompt = f"""
Extract the following fields from the text below. If a field is not found, use null.
Return as JSON format.

Fields to extract: {", ".join(fields)}

Text:
{text}

JSON response:
"""
    
    response = llm.invoke(prompt)
    
    import json
    import re
    
    json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass
    
    return {field: None for field in fields}
