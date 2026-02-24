"""
Document extraction script.

This script is called by the Skill system to extract predefined fields
from Word or Excel documents.
"""
import json
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from tools.document_parser import (
    parse_word_document,
    parse_excel_file,
    extract_fields_from_text
)


def extract(file_path: str, fields: list[str]) -> dict:
    """
    Extract fields from a document.
    
    Args:
        file_path: Path to the document
        fields: List of field names to extract
    
    Returns:
        Dictionary with extracted fields
    """
    path = Path(file_path)
    
    if not path.exists():
        return {"error": f"File not found: {file_path}"}
    
    try:
        if path.suffix.lower() == ".docx":
            text = parse_word_document(str(path))
        elif path.suffix.lower() in [".xlsx", ".xls"]:
            text = parse_excel_file(str(path))
        else:
            return {"error": f"Unsupported file type: {path.suffix}"}
    except Exception as e:
        return {"error": f"Failed to parse document: {str(e)}"}
    
    try:
        extracted = extract_fields_from_text(text, fields)
        return {
            "success": True,
            "file": str(path),
            "fields": extracted
        }
    except Exception as e:
        return {"error": f"Failed to extract fields: {str(e)}"}


if __name__ == "__main__":
    if "file_path" not in locals():
        print("Error: file_path not provided")
        sys.exit(1)
    
    if "fields" not in locals():
        fields = ["company_name", "amount", "date", "document_type", "contact_person"]
    
    result = extract(file_path, fields)
    print(json.dumps(result, indent=2, ensure_ascii=False))
