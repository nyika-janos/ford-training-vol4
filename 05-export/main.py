"""Publish the reconciled monthly Excel workbook and standalone executive report."""
import html
import io
import json
import os
import re
from datetime import date

from google.cloud import bigquery, storage
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

SUMMARY = {
    "vehicle_type": "Vehicle Type", "total_base_discount": "Total Base Discount",
    "eligible_base_discount": "Eligible Base Discount", "dealer_count": "Dealers",
    "unmatched_keys": "Unmatched Keys",
}
DETAIL = {
    "dealer_code": "Dealer Code", "vehicle_type": "Vehicle Type",
    "total_base_discount": "Total Base Discount", "eligible_base_discount": "Eligible Base Discount",
    "match_status": "Match Status",
}


def workbook_bytes(summary, detail, month, version):
    # A Summary lap a GOLD összesítéseit, a Dealer detail az INTER kereskedői sorait mutatja.
    # Mindkettőre ráírjuk a hónapot és a fájlverziót, hogy a letöltött riport eredete is látszódjon.
    book = Workbook()
    for title, fields, records in (("Summary", SUMMARY, summary), ("Dealer detail", DETAIL, detail)):
        sheet = book.active if title == "Summary" else book.create_sheet(title)
        sheet.title = title
        sheet.append([f"Monthly Base Discount | {month}"])
        sheet.append(["Input version", version])
        sheet.append(list(fields.values()))
        for record in records:
            sheet.append([record[k] for k in fields])
            for i, key in enumerate(fields, 1):
                cell = sheet.cell(sheet.max_row, i)
                if isinstance(record[key], str):
                    cell.data_type = "s"
                if key.endswith("discount"):
                    cell.number_format = '#,##0.00;[Red](#,##0.00);0.00'
        sheet.freeze_panes = "B4"
        sheet.auto_filter.ref = f"A3:{get_column_letter(len(fields))}{sheet.max_row}"
        sheet["A1"].font = Font(bold=True, size=15, color="10335B")
        for i, cell in enumerate(sheet[3], 1):
            cell.fill = PatternFill("solid", fgColor="12395B")
            cell.font = Font(bold=True, color="FFFFFF")
            cell.alignment = Alignment(vertical="center")
            sheet.column_dimensions[get_column_letter(i)].width = max(20, len(cell.value) + 6)
        sheet.row_dimensions[3].height = 23
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def executive_report(summary, month, version):
    # A vezetői HTML-ben a hiányzó összeg gondolatjel, a tényleges nulla 0.00.
    # Az összesítésnél is megőrizzük ezt a különbséget.
    def fmt(amount):
        return "—" if amount is None else f"{amount:,.2f}"

    def total(key):
        amounts = [row[key] for row in summary if row[key] is not None]
        return sum(amounts) if amounts else None

    rows = "".join(
        f"<tr><th scope='row'>{html.escape(row['vehicle_type'])}</th>"
        f"<td>{fmt(row['total_base_discount'])}</td><td>{fmt(row['eligible_base_discount'])}</td>"
        f"<td>{row['dealer_count']}</td><td>{row['unmatched_keys']}</td></tr>"
        for row in summary
    )
    unmatched = sum(row["unmatched_keys"] for row in summary)
    note = (f"{unmatched} dealer / vehicle type " +
            ("combination appears" if unmatched == 1 else "combinations appear") +
            " in only one source.") if unmatched else "All dealer / vehicle type combinations appear in both sources."
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Monthly Base Discount | {month}</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f2f5f8;color:#142d46;font:16px/1.5 system-ui,sans-serif}}
main{{margin:4vh auto;max-width:980px;background:white;padding:clamp(20px,5vw,56px);border-top:5px solid #18558a}}
header p,footer{{color:#4f6475}}h1{{line-height:1.15;font-size:clamp(28px,5vw,44px);margin:.35em 0}}
.cards{{display:flex;flex-wrap:wrap;gap:14px;margin:32px 0}}article{{flex:1;min-width:190px;background:#edf4fa;padding:18px}}
article strong{{display:block;font-size:1.7rem;color:#123e65;font-variant-numeric:tabular-nums}}
.scroll{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
td,th{{text-align:right;padding:10px;border-bottom:1px solid #dae3eb}}th:first-child{{text-align:left}}
footer{{font-size:.84rem;margin-top:30px;overflow-wrap:anywhere}}@media print{{main{{margin:0}}}}
</style><main><header><p>Executive report · {month}</p><h1>Monthly Base Discount</h1></header>
<section class="cards" aria-label="Monthly totals"><article>Total Base Discount<strong>{fmt(total("total_base_discount"))}</strong></article>
<article>Eligible Base Discount<strong>{fmt(total("eligible_base_discount"))}</strong></article></section>
<h2>Vehicle type breakdown</h2><div class="scroll"><table><thead><tr><th>Vehicle type</th><th>Total Base Discount</th>
<th>Eligible Base Discount</th><th>Dealers</th><th>Unmatched keys</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>Data quality</h2><p>{note}</p><footer>Input version · {html.escape(version)}</footer></main></html>"""


def main():
    project, user = os.environ["PROJECT_ID"], os.environ["TRAINING_USER"]
    month, version = os.environ["REPORT_MONTH"], os.environ["INPUT_VERSION"]
    if not re.fullmatch(r"[a-z][a-z0-9]{0,15}", user) or not re.fullmatch(r"[a-f0-9]{64}", version):
        raise ValueError("Invalid TRAINING_USER or INPUT_VERSION.")
    period = date.fromisoformat(month + "-01")
    client = bigquery.Client(project=project, location=os.environ["REGION"])
    params = bigquery.QueryJobConfig(query_parameters=[
        bigquery.ScalarQueryParameter("month", "DATE", period),
        bigquery.ScalarQueryParameter("version", "STRING", version),
    ])

    # A két lekérdezés ugyanarra a hónapra és inputverzióra szűr, hogy a részletek az összesítőhöz tartozzanak.
    def read(layer, table, fields, order):
        sql = (f"SELECT {', '.join(fields)} FROM `{project}.vol4_{layer}_{user}.vol4_{table}_{user}` "
               f"WHERE report_month = @month AND input_version = @version ORDER BY {order}")
        return [dict(row.items()) for row in client.query(sql, job_config=params).result()]

    summary = read("gold", "monthly_summary", SUMMARY, "vehicle_type")
    detail = read("inter", "dealer_detail", DETAIL, "dealer_code, vehicle_type")
    # Mindkét eredmény kell a publikáláshoz. A két riport ugyanazokat a memóriába olvasott GOLD-sorokat használja.
    if not summary or not detail:
        raise ValueError("No matching Gold or Inter data for this month and input version.")
    xlsx = workbook_bytes(summary, detail, month, version)
    report = executive_report(summary, month, version)
    bucket = storage.Client().bucket(os.environ["BUCKET"])
    prefix = f"reports/{month}/{version}/sales_report_{month}"
    # Újrafuttatáskor ugyanarra a két verziózott fájlnévre írunk. A job mindkét feltöltés után jelez sikert.
    bucket.blob(prefix + ".xlsx").upload_from_string(
        xlsx, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    bucket.blob(prefix + ".html").upload_from_string(report, content_type="text/html; charset=utf-8")
    print(json.dumps({"report_prefix": prefix, "detail_rows": len(detail), "summary_rows": len(summary)}))


if __name__ == "__main__":
    main()
