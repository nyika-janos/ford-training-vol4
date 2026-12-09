"""Archive one workbook and publish the selected month as two typed Parquet files."""
import hashlib
import io
import json
import os
import re
from decimal import Decimal
from zipfile import BadZipFile

import pyarrow as pa
import pyarrow.parquet as pq
from google.api_core.exceptions import NotFound, PreconditionFailed
from google.cloud import storage
from openpyxl import load_workbook

LANDING = "input/2026_Sales_Data.xlsx"
SHEETS = {"Total Sales": "total_sales", "Eligible Sales": "eligible_sales"}
COLUMNS = ["Year", "Month", "VehicleType", "DealerCode", "Base Discount"]
# Mindkét munkalap azonos Parquet-sémát kap, így a BigQuery minden hónapban azonos típusokat olvas.
SCHEMA = pa.schema([
    ("report_month", pa.date32()), ("vehicle_type", pa.string()),
    ("dealer_code", pa.string()), ("base_discount", pa.decimal128(38, 9)),
    ("input_version", pa.string()),
])


def extract_month(content, month, version):
    from datetime import date
    period = date.fromisoformat(month + "-01")
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except BadZipFile as exc:
        raise ValueError("Invalid input: expected an Excel .xlsx workbook.") from exc
    tables = {}
    try:
        for title, label in SHEETS.items():
            if title not in workbook.sheetnames:
                raise ValueError(f"Missing worksheet: {title}")
            # Név alapján keressük meg az oszlopokat, így a sorrendjük változhat.
            # Hiányzó vagy ismétlődő fejlécnél itt megáll az import.
            rows = iter(workbook[title].values)
            header = list(next(rows, ()))
            for name in COLUMNS:
                if header.count(name) != 1:
                    raise ValueError(f"{title}: expected exactly one column named {name!r}.")
            positions = [header.index(name) for name in COLUMNS]
            # Csak a kért hónap sorai kerülnek a Parquet-be. A kereskedőkód szöveg marad,
            # a kedvezménynek pedig bele kell férnie a BigQuery NUMERIC típusába.
            selected = []
            for number, row in enumerate(rows, 2):
                if all(value is None for value in row):
                    continue
                year, m, vehicle, dealer, amount = (row[i] for i in positions)
                if (type(year) is not int or not 1 <= year <= 9999 or
                        type(m) is not int or not 1 <= m <= 12):
                    raise ValueError(f"{title}, row {number}: invalid Year or Month.")
                if (year, m) != (period.year, period.month):
                    continue
                if not isinstance(dealer, str) or not dealer.strip():
                    raise ValueError(f"{title}, row {number}: DealerCode must be non-empty text.")
                if not isinstance(vehicle, str) or not vehicle.strip():
                    raise ValueError(f"{title}, row {number}: missing VehicleType.")
                if type(amount) not in (int, float):
                    raise ValueError(f"{title}, row {number}: Base Discount must be numeric.")
                value = Decimal(str(amount))
                if not value.is_finite() or value.as_tuple().exponent < -9 or value.adjusted() > 28:
                    raise ValueError(f"{title}, row {number}: Base Discount outside NUMERIC precision.")
                selected.append(dict(report_month=period, vehicle_type=vehicle, dealer_code=dealer,
                                     base_discount=value, input_version=version))
            if not selected:
                raise ValueError(f"{title}: no rows for {month}.")
            tables[label] = pa.Table.from_pylist(selected, schema=SCHEMA)
    finally:
        workbook.close()
    return tables


def create_once(blob, data, mime):
    try:
        blob.upload_from_string(data, content_type=mime, if_generation_match=0)
    except PreconditionFailed:
        # Ezen a verziózott útvonalon már létezik a fájl, így újrafuttatáskor megtarthatjuk.
        pass


def main():
    month = os.environ["REPORT_MONTH"]
    if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", month):
        raise ValueError("REPORT_MONTH must be YYYY-MM.")
    bucket = storage.Client().bucket(os.environ["BUCKET"])
    version = os.getenv("INPUT_VERSION", "")
    receipt_id = os.getenv("RUN_ID") or os.environ["CLOUD_RUN_EXECUTION"]
    receipt = bucket.blob(f"runs/{receipt_id}/import.json")
    landing = None
    # Megadott verziónál az archív Excelből ismételjük meg a futást, és ellenőrizzük a lenyomatát.
    if version:
        if not re.fullmatch(r"[0-9a-f]{64}", version):
            raise ValueError("INPUT_VERSION must be a SHA-256 digest.")
        content = bucket.blob(f"input/processed/{version}/2026_Sales_Data.xlsx").download_as_bytes()
        if hashlib.sha256(content).hexdigest() != version:
            raise ValueError("Archive content does not match INPUT_VERSION.")
    else:
        # Új inputnál az Excel tartalmából számoljuk a verziót, hogy később pontosan ezt a fájlt kérhessük vissza.
        landing = bucket.get_blob(LANDING)
        if landing is None:
            raise FileNotFoundError(f"Upload {LANDING} or supply an archived INPUT_VERSION.")
        content = landing.download_as_bytes(if_generation_match=landing.generation)
        version = hashlib.sha256(content).hexdigest()
        archive = bucket.blob(f"input/processed/{version}/2026_Sales_Data.xlsx")
        create_once(archive, content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    # A két munkalap külön havi Parquet-fájlt kap. A verzió az útvonal része, így a javított input is visszakereshető.
    tables = extract_month(content, month, version)
    counts = {}
    for label, table in tables.items():
        dest = bucket.blob(f"raw/{label}/{month}/{version}/{label}_{month}.parquet")
        buf = io.BytesIO()
        pq.write_table(table, buf, compression="snappy")
        create_once(dest, buf.getvalue(), "application/octet-stream")
        counts[label] = table.num_rows
    # A Workflows ebből az átvételi JSON-ból olvassa ki a tényleges inputverziót és a két sorszámot.
    result = dict(report_month=month, input_version=version, rows=counts)
    receipt.upload_from_string(json.dumps(result), content_type="application/json", if_generation_match=0)
    # Csak az imént feldolgozott GCS-generációt töröljük, így egy közben feltöltött új Excel megmarad.
    if landing is not None:
        try:
            bucket.blob(LANDING).delete(if_generation_match=landing.generation)
        except (NotFound, PreconditionFailed):
            print("Landing file was removed or replaced; leaving the current generation untouched.")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
