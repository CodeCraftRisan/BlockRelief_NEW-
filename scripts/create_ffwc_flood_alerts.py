import pandas as pd
from pathlib import Path

OUT_PATH = Path("data/raw/ffwc_flood_alerts.csv")
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

alerts = [
    {
        "Alert_ID": "FLOOD-2026-001",
        "Source": "FFWC_DEMO_SNAPSHOT",
        "Station_ID": "SW266",
        "Station_Name": "Kanaighat",
        "River": "Surma",
        "Division": "Sylhet",
        "District": "Sylhet",
        "Upazila": "Kanaighat",
        "Union": "Paschim Dighirpar",
        "Alert_Time": "2026-07-09 09:00:00",
        "Water_Level_m": 12.20,
        "Danger_Level_m": 10.90,
        "Water_Above_Danger_cm": 130,
        "Trend": "Rising",
        "Forecast_24h": 12.50,
        "Forecast_48h": 12.70,
        "Alert_Status": "Danger",
        "Flood_Severity": "High"
    },
    {
        "Alert_ID": "FLOOD-2026-002",
        "Source": "FFWC_DEMO_SNAPSHOT",
        "Station_ID": "SW175",
        "Station_Name": "Chilmari",
        "River": "Brahmaputra",
        "Division": "Rangpur",
        "District": "Kurigram",
        "Upazila": "Chilmari",
        "Union": "Ramna",
        "Alert_Time": "2026-07-09 09:00:00",
        "Water_Level_m": 18.40,
        "Danger_Level_m": 18.10,
        "Water_Above_Danger_cm": 30,
        "Trend": "Rising",
        "Forecast_24h": 18.60,
        "Forecast_48h": 18.75,
        "Alert_Status": "Danger",
        "Flood_Severity": "Medium"
    }
]

df = pd.DataFrame(alerts)
df.to_csv(OUT_PATH, index=False)

print("FFWC-style flood alert snapshot created successfully.")
print(f"Rows: {len(df)}")
print(f"Saved to: {OUT_PATH}")