#!/usr/bin/env python3
"""
Extract all data from a 银行合作营销明白纸 .xls file into structured JSON.
Usage: python extract_excel.py <input.xls> <output.json>
"""
import json
import sys
import pandas as pd

def extract_excel(input_path: str, output_path: str):
    is_xlsx = input_path.lower().endswith('.xlsx')
    data_engine = 'openpyxl' if is_xlsx else 'xlrd'

    xls = pd.ExcelFile(input_path, engine=data_engine)

    result = {}
    for sheet_name in xls.sheet_names:
        # Read sheet without headers to capture everything
        df = pd.read_excel(input_path, sheet_name=sheet_name, engine=data_engine, header=None)
        rows = []
        for _, row in df.iterrows():
            cells = []
            for v in row:
                if pd.isna(v):
                    cells.append(None)
                elif isinstance(v, (int, float)):
                    cells.append(v)
                else:
                    cells.append(str(v))
            rows.append(cells)
        result[sheet_name] = rows

    # Also read merged cells info (engine differs by format)
    merged_info = {}
    if is_xlsx:
        from openpyxl import load_workbook
        wb = load_workbook(input_path, data_only=True)
        for s in wb.sheetnames:
            ws = wb[s]
            merged_info[s] = [m.coord for m in ws.merged_cells.ranges]
    else:
        import xlrd
        wb = xlrd.open_workbook(input_path, formatting_info=True)
        for s in wb.sheet_names():
            sheet = wb.sheet_by_name(s)
            merged_info[s] = list(sheet.merged_cells)

    output = {
        "sheets": result,
        "sheet_names": xls.sheet_names,
        "merged_cells": merged_info,
        "source_file": input_path,
    }

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    # Print summary
    for s in xls.sheet_names:
        print(f"  [{s}]: {len(result[s])} rows x {max(len(r) for r in result[s]) if result[s] else 0} cols")
    print(f"\nDone → {output_path}")

if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("Usage: python extract_excel.py <input.xls> <output.json>")
        sys.exit(1)
    extract_excel(sys.argv[1], sys.argv[2])
