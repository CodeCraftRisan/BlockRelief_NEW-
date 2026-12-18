import pandas as pd
from pathlib import Path

INPUT_PATH = Path("data/processed/verified_affected_people.csv")
OUT_PATH = Path("data/processed/scored_affected_people.csv")

df = pd.read_csv(INPUT_PATH)

def normalize(series):
    min_val = series.min()
    max_val = series.max()

    if max_val == min_val:
        return series * 0 + 0.5

    return (series - min_val) / (max_val - min_val)


def house_type_score(house_type):
    house_type = str(house_type).strip().lower()

    if house_type == "kutcha":
        return 1.0
    elif house_type == "semi-pucca":
        return 0.6
    elif house_type == "pucca":
        return 0.2
    else:
        return 0.5


def yes_no_score(value):
    value = str(value).strip().lower()
    return 1.0 if value == "yes" else 0.0


def severity_score(value):
    value = str(value).strip().lower()

    if value == "high":
        return 1.0
    elif value == "medium":
        return 0.6
    elif value == "low":
        return 0.3
    else:
        return 0.5


df["House_Type_Score"] = df["House_Type"].apply(house_type_score)
df["Disability_Score"] = df["Disability_Status"].apply(yes_no_score)
df["Pregnancy_Score"] = df["Pregnancy_Status"].apply(yes_no_score)
df["Flood_Severity_Score"] = df["Flood_Severity"].apply(severity_score)

df["Poverty_Score"] = df["Poverty_Index"]
df["Income_Vulnerability_Score"] = 1 - normalize(df["Monthly_Income"])
df["Household_Size_Score"] = normalize(df["Household_Size"])
df["Children_Score"] = normalize(df["Children_Count"])
df["Elderly_Score"] = normalize(df["Elderly_Count"])
df["Water_Above_Danger_Score"] = normalize(df["Water_Above_Danger_cm"])

# These weights are demo research weights.
# Later, you can replace them with your Fuzzy AHP weights.
weights = {
    "Poverty_Score": 0.22,
    "Income_Vulnerability_Score": 0.12,
    "House_Type_Score": 0.14,
    "Household_Size_Score": 0.08,
    "Children_Score": 0.08,
    "Elderly_Score": 0.08,
    "Disability_Score": 0.08,
    "Pregnancy_Score": 0.05,
    "Water_Above_Danger_Score": 0.10,
    "Flood_Severity_Score": 0.05,
}

df["Priority_Score_0_1"] = 0

for col, weight in weights.items():
    df["Priority_Score_0_1"] += df[col] * weight

df["Priority_Score"] = (df["Priority_Score_0_1"] * 100).round(2)

# Blockchain usually works better with integer scores
df["Blockchain_Score"] = (df["Priority_Score_0_1"] * 1000).round().astype(int)

# Make sure nobody gets zero score
df.loc[df["Blockchain_Score"] < 1, "Blockchain_Score"] = 1

df = df.sort_values(
    by=["Priority_Score", "Poverty_Index", "Water_Above_Danger_cm"],
    ascending=False
).reset_index(drop=True)

df["Priority_Rank"] = range(1, len(df) + 1)

df.to_csv(OUT_PATH, index=False)

print("Affected people scoring completed.")
print(f"Input verified people: {len(df)}")
print(f"Highest priority score: {df['Priority_Score'].max()}")
print(f"Lowest priority score: {df['Priority_Score'].min()}")
print(f"Saved to: {OUT_PATH}")