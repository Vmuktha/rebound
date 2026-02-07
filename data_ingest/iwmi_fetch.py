import os
import requests
import pandas as pd
from pathlib import Path

# =========================
# CONFIG
# =========================

API_KEY = os.getenv("IWMI_API_KEY")
BASE_URL = "https://<IWMI_BASE_URL>"  # replace with actual base URL

BASINS = [
    "Godavari",
    "Krishna",
    "Cauvery",
    "Narmada",
    "Sabarmati"
]

INDICATORS = {
    "spi_gpm": "/drought/spi_gpm/timeseries",
    "rainfall_anomaly": "/drought/rainfall_anomaly/timeseries",
    "dryspell": "/drought/dryspell/timeseries",
    "smci": "/drought/smci/timeseries",
    "ndvi": "/drought/ndvi/timeseries",
    "vci": "/drought/vci/timeseries"
}

START_DATE = "2001-01-01"
END_DATE = "2024-12-31"

OUT_DIR = Path("data/raw/iwmi_sadms")
OUT_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {API_KEY}"
}

# =========================
# FETCH FUNCTION
# =========================

def fetch_timeseries(indicator, endpoint, basin):
    payload = {
        "country_name": "India",
        "basin_name": basin,
        "spatial_aggregation": "mean",
        "start_date": START_DATE,
        "end_date": END_DATE
    }

    response = requests.post(
        BASE_URL + endpoint,
        json=payload,
        headers=HEADERS,
        timeout=60
    )

    response.raise_for_status()
    return response.json()

# =========================
# MAIN LOOP
# =========================

for indicator, endpoint in INDICATORS.items():
    for basin in BASINS:
        print(f"Fetching {indicator} | {basin}")

        try:
            data = fetch_timeseries(indicator, endpoint, basin)
            df = pd.DataFrame(data["data"])  # adjust key if needed

            out_path = OUT_DIR / indicator
            out_path.mkdir(exist_ok=True)

            file = out_path / f"{basin.lower()}.csv"
            df.to_csv(file, index=False)

        except Exception as e:
            print(f"❌ Failed: {indicator} | {basin}")
            print(e)
