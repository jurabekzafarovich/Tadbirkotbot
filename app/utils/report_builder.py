from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment


Sheet = tuple[str, list[str], list[list[str | int | float]]]


def create_multi_sheet_excel(sheets: list[Sheet]) -> BytesIO:
    wb = Workbook()
    wb.remove(wb.active)  # type: ignore[arg-type]

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    center = Alignment(horizontal="center")

    for title, headers, rows in sheets:
        ws = wb.create_sheet(title=title[:31])
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center
        for row_idx, row in enumerate(rows, 2):
            for col_idx, value in enumerate(row, 1):
                ws.cell(row=row_idx, column=col_idx, value=value)
        for col in ws.columns:
            max_len = max((len(str(cell.value or "")) for cell in col), default=4)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 40)

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def create_excel(
    title: str,
    headers: list[str],
    rows: list[list[str | int | float]],
) -> BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = title  # type: ignore[union-attr]

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    center = Alignment(horizontal="center")

    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)  # type: ignore[union-attr]
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center

    for row_idx, row in enumerate(rows, 2):
        for col_idx, value in enumerate(row, 1):
            ws.cell(row=row_idx, column=col_idx, value=value)  # type: ignore[union-attr]

    for col in ws.columns:  # type: ignore[union-attr]
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 40)  # type: ignore[union-attr]

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
