"""Bounded CSV parsing shared by API and command line."""
import csv
import io
import pandas as pd

MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 50_000
MAX_COLUMNS = 100


def read_csv_bytes(raw: bytes) -> pd.DataFrame:
    if not raw:
        raise ValueError("CSV is empty.")
    if len(raw) > MAX_BYTES:
        raise ValueError("CSV exceeds 10 MiB.")
    try:
        text = raw.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(text), strict=True)
        first = next(reader)
        if len(first) != len(set(first)) or any(not c.strip() for c in first):
            raise ValueError("CSV column names must be nonempty and unique.")
        if len(first) > MAX_COLUMNS:
            raise ValueError("CSV exceeds 100 columns.")
        data_rows = 0
        for row in reader:
            if not row:
                continue
            data_rows += 1
            if len(row) != len(first):
                raise ValueError("CSV contains a row with the wrong number of columns.")
            if data_rows > MAX_ROWS:
                raise ValueError("CSV exceeds 50,000 rows.")
        # Preserve legitimate category labels such as NA.
        df = pd.read_csv(io.StringIO(text), keep_default_na=False, na_values=[""], nrows=MAX_ROWS+1)
    except (UnicodeError, StopIteration, csv.Error, pd.errors.ParserError) as e:
        raise ValueError("Expected a valid UTF-8 CSV with a header row.") from e
    if len(df) > MAX_ROWS:
        raise ValueError("CSV exceeds 50,000 rows.")
    if df.empty:
        raise ValueError("CSV has no data rows.")
    return df
