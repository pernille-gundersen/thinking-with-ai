"""Load the Case 4 workbook (Pacific Mutual Bank, Robina).

Sheets are read exactly as provided; the Excel file is never modified.
"""
import pandas as pd

DATA_FILE = "data/SA3_Case4_QueueArrivals.xlsx"

CUSTOMER_SHEETS = ["Customers_Core", "Customers_PeakDay", "Customers_LongService", "Mini_Test"]


def load_sheet(name, path=DATA_FILE):
    """Return one sheet as a DataFrame. Adds AssistanceRequired='N' if the sheet has none (Mini_Test)."""
    df = pd.read_excel(path, sheet_name=name)
    if "AssistanceRequired" not in df.columns:
        df["AssistanceRequired"] = "N"
    return df


def to_customers(df):
    """Convert a customer sheet to a list of dicts used by the simulation."""
    return [
        {
            "id": row.CustomerID,
            "arrival": float(row.ArrivalMin),
            "service": float(row.ServiceTime_min),
            "assist": row.AssistanceRequired == "Y",
        }
        for row in df.itertuples()
    ]


def load_parameters(path=DATA_FILE):
    """Hourly arrival rates (per scenario) and service-type mix, used to generate extra days."""
    rates = pd.read_excel(path, sheet_name="Arrival Rates")
    types = pd.read_excel(path, sheet_name="Service Types")
    return rates, types


if __name__ == "__main__":
    for sheet in CUSTOMER_SHEETS:
        df = load_sheet(sheet)
        print(f"{sheet:22s} rows={len(df):4d}  mean service={df.ServiceTime_min.mean():.2f} min  "
              f"assistance={int((df.AssistanceRequired == 'Y').sum())}")
