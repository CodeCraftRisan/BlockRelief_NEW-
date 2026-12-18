import pandas as pd
from pathlib import Path

POPULATION_PATH = Path("data/raw/population_registry.csv")
ALERT_PATH = Path("data/raw/ffwc_flood_alerts.csv")
OUT_PATH = Path("data/processed/affected_population.csv")

OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

population = pd.read_csv(POPULATION_PATH)
alerts = pd.read_csv(ALERT_PATH)

danger_alerts = alerts[
    alerts["Alert_Status"].astype(str).str.lower().isin(["danger", "warning", "flood"])
].copy()

affected_list = []

for _, alert in danger_alerts.iterrows():
    division = str(alert["Division"]).strip()
    district = str(alert["District"]).strip()
    upazila = str(alert["Upazila"]).strip()
    union = str(alert["Union"]).strip()

    matched_people = population[
        (population["Division"].astype(str).str.strip() == division) &
        (population["District"].astype(str).str.strip() == district) &
        (population["Upazila"].astype(str).str.strip() == upazila) &
        (population["Union"].astype(str).str.strip() == union)
    ].copy()

    if matched_people.empty:
        print(f"No people found for alert region: {district}, {upazila}, {union}")
        continue

    matched_people["Flood_Event_ID"] = alert["Alert_ID"]
    matched_people["Alert_Source"] = alert["Source"]
    matched_people["Station_ID"] = alert["Station_ID"]
    matched_people["Station_Name"] = alert["Station_Name"]
    matched_people["River"] = alert["River"]
    matched_people["Alert_Time"] = alert["Alert_Time"]
    matched_people["Water_Level_m"] = alert["Water_Level_m"]
    matched_people["Danger_Level_m"] = alert["Danger_Level_m"]
    matched_people["Water_Above_Danger_cm"] = alert["Water_Above_Danger_cm"]
    matched_people["Trend"] = alert["Trend"]
    matched_people["Flood_Severity"] = alert["Flood_Severity"]
    matched_people["Disaster_Status"] = "Affected"

    affected_list.append(matched_people)

if affected_list:
    affected_population = pd.concat(affected_list, ignore_index=True)

    affected_population = affected_population.drop_duplicates(
        subset=["Person_ID", "Flood_Event_ID"]
    )
else:
    affected_population = pd.DataFrame()

affected_population.to_csv(OUT_PATH, index=False)

print("Affected population detection completed.")
print(f"Total population: {len(population)}")
print(f"Flood alerts used: {len(danger_alerts)}")
print(f"Affected people detected: {len(affected_population)}")
print(f"Saved to: {OUT_PATH}")