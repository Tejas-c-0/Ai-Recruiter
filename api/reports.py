import csv
import io

from fastapi import Response


def safe(value):
    return (
        "'" + value
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@"))
        else value
    )


def export(fmt, rows):
    columns = [
        "id",
        "name",
        "role",
        "stage",
        "score",
        "resume",
        "test",
        "interview",
        "review",
        "panel_time",
        "panel_status",
    ]
    if fmt == "labels":
        rows = (
            [r["resume"], r["test"], r["interview"], int(r["stage"] == "hired")]
            for r in rows
            if r["stage"] in ("hired", "declined") and r["interview"] is not None
        )
        columns = ["resume", "test", "interview", "label"]
        fmt = "csv"
    else:
        rows = ([safe(r[k]) for k in columns] for r in rows)
    if fmt == "csv":
        f = io.StringIO()
        w = csv.writer(f)
        w.writerow(columns)
        w.writerows(rows)
        data = f.getvalue().encode("utf-8-sig")
    elif fmt == "xlsx":
        from openpyxl import Workbook

        book = Workbook(write_only=True)
        sheet = book.create_sheet()
        sheet.append(columns)
        for r in rows:
            sheet.append(r)
        f = io.BytesIO()
        book.save(f)
        data = f.getvalue()
    else:
        from fpdf import FPDF

        pdf = FPDF(orientation="landscape")
        pdf.add_page()
        pdf.set_font("Courier", size=9)
        for row in [columns, *rows]:
            pdf.multi_cell(
                0,
                6,
                " | ".join(str(v)[:32] for v in row)
                .encode("latin1", "replace")
                .decode(),
                new_x="LMARGIN",
            )
        data = bytes(pdf.output())
    return Response(
        data, headers={"Content-Disposition": f"attachment; filename=relay.{fmt}"}
    )
