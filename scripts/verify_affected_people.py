import pandas as pd
from pathlib import Path

INPUT_PATH = Path("data/processed/affected_population.csv")
OUT_PATH = Path("data/processed/verified_affected_people.csv")
REJECTED_PATH = Path("data/processed/rejected_affected_people.csv")

OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(INPUT_PATH)

total_affected = len(df)

# Keep only active people from registry
active_df = df[df["Registry_Status"].astype(str).str.lower() == "active"].copy()

# Remove duplicate identity within the same flood event
duplicate_mask = active_df.duplicated(
    subset=["NID_Hash", "Flood_Event_ID"],
    keep="first"
)

duplicates = active_df[duplicate_mask].copy()
verified = active_df[~duplicate_mask].copy()

# Anything not active is rejected
inactive_rejected = df[df["Registry_Status"].astype(str).str.lower() != "active"].copy()

rejected = pd.concat([duplicates, inactive_rejected], ignore_index=True)

verified["Verification_Status"] = "Verified"
verified["Verification_Method"] = "Registry match + duplicate identity check"

if not rejected.empty:
    rejected["Verification_Status"] = "Rejected"
    rejected["Rejection_Reason"] = "Duplicate identity or inactive registry record"

verified.to_csv(OUT_PATH, index=False)
rejected.to_csv(REJECTED_PATH, index=False)

print("Affected people verification completed.")
print(f"Total affected people: {total_affected}")
print(f"Verified affected people: {len(verified)}")
print(f"Rejected affected people: {len(rejected)}")
print(f"Saved verified file to: {OUT_PATH}")
print(f"Saved rejected file to: {REJECTED_PATH}")