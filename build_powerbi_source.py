"""
Bundle the 5 datamart CSVs into one formatted Excel workbook -- the source
file to import into Power BI Desktop (Get Data > Excel workbook > Navigator),
per POWERBI_BUILD_GUIDE.md. Each sheet is a native Excel Table (ListObject)
with a frozen header row, so Power BI picks up clean typed columns and table
names on import.

Usage: python3 build_powerbi_source.py
Reads: datamart_exports/*.csv (written by src/export_marts.py)
Writes: fintech_powerbi_source.xlsx
"""

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

SHEETS = [
    ("mart_executive_summary", "datamart_exports/mart_executive_summary.csv"),
    ("mart_risk_performance", "datamart_exports/mart_risk_performance.csv"),
    ("mart_retailer_performance", "datamart_exports/mart_retailer_performance.csv"),
    ("mart_revenue_performance", "datamart_exports/mart_revenue_performance.csv"),
    ("mart_data_quality", "datamart_exports/mart_data_quality.csv"),
]

HEADER_FILL = PatternFill("solid", fgColor="2A78D6")
HEADER_FONT = Font(color="FFFFFF", bold=True)

wb = Workbook()
wb.remove(wb.active)

for sheet_name, csv_path in SHEETS:
    df = pd.read_csv(csv_path)
    ws = wb.create_sheet(sheet_name)

    ws.append(list(df.columns))
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")

    for row in df.itertuples(index=False):
        ws.append(list(row))

    n_rows, n_cols = df.shape
    last_col = get_column_letter(n_cols)
    table_ref = f"A1:{last_col}{n_rows + 1}"
    table = Table(displayName=sheet_name, ref=table_ref)
    table.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2", showRowStripes=True, showFirstColumn=False
    )
    ws.add_table(table)

    for i, col in enumerate(df.columns, start=1):
        width = max(12, min(40, int(df[col].astype(str).str.len().max() or 10) + 2, len(col) + 4))
        ws.column_dimensions[get_column_letter(i)].width = width

    ws.freeze_panes = "A2"

wb.save("fintech_powerbi_source.xlsx")
print("Wrote fintech_powerbi_source.xlsx")
for sheet_name, csv_path in SHEETS:
    print(f"  {sheet_name:<28} <- {csv_path}")
