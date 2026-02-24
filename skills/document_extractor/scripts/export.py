"""
Export extraction results to Excel or JSON format.
"""
import json
from pathlib import Path
from datetime import datetime


def export_to_excel(data: dict, output_path: str) -> str:
    """Export extracted fields to Excel."""
    from openpyxl import Workbook
    
    wb = Workbook()
    ws = wb.active
    ws.title = "Extraction Results"
    
    ws['A1'] = "Field"
    ws['B1'] = "Value"
    ws['C1'] = "Extracted At"
    
    row = 2
    for field, value in data.get("fields", {}).items():
        ws[f'A{row}'] = field
        ws[f'B{row}'] = value if value else "N/A"
        ws[f'C{row}'] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        row += 1
    
    wb.save(output_path)
    return f"Exported to {output_path}"


def export_to_json(data: dict, output_path: str) -> str:
    """Export extracted fields to JSON."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    return f"Exported to {output_path}"


if __name__ == "__main__":
    if "data" not in locals():
        print("Error: data not provided")
        sys.exit(1)
    
    if "format" not in locals():
        format = "json"
    
    if "output_path" not in locals():
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"extraction_result_{timestamp}.{format}"
    
    if format == "excel":
        result = export_to_excel(data, output_path)
    else:
        result = export_to_json(data, output_path)
    
    print(result)
