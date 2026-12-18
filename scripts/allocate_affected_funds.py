import pandas as pd
import numpy as np
from pathlib import Path

INPUT_PATH = Path("data/processed/scored_affected_people.csv")
OUT_PATH = Path("data/processed/fund_allocation.csv")

TOTAL_RELIEF_FUND_BDT = 1_000_000
RESERVE_RATE = 0.10

df = pd.read_csv(INPUT_PATH)

allocatable_fund = int(TOTAL_RELIEF_FUND_BDT * (1 - RESERVE_RATE))
reserve_fund = TOTAL_RELIEF_FUND_BDT - allocatable_fund

total_score = df["Blockchain_Score"].sum()

if total_score <= 0:
    raise ValueError("Total score is zero. Cannot allocate fund.")

df["Allocation_Ratio"] = df["Blockchain_Score"] / total_score
df["Raw_Allocation_BDT"] = df["Allocation_Ratio"] * allocatable_fund

# Convert to integer BDT while keeping total exactly equal to allocatable fund
df["Allocated_Fund_BDT"] = np.floor(df["Raw_Allocation_BDT"]).astype(int)

remaining = allocatable_fund - df["Allocated_Fund_BDT"].sum()

df["Remainder"] = df["Raw_Allocation_BDT"] - df["Allocated_Fund_BDT"]

if remaining > 0:
    top_remainders = df.sort_values("Remainder", ascending=False).head(remaining).index
    df.loc[top_remainders, "Allocated_Fund_BDT"] += 1

df["Total_Fund_Pool_BDT"] = TOTAL_RELIEF_FUND_BDT
df["Allocatable_Fund_BDT"] = allocatable_fund
df["Reserve_Fund_BDT"] = reserve_fund

# Optional synthetic ETH conversion for blockchain demo
ETH_TO_BDT_RATE = 100000
df["Allocated_Fund_ETH"] = (df["Allocated_Fund_BDT"] / ETH_TO_BDT_RATE).round(8)

df = df.drop(columns=["Raw_Allocation_BDT", "Remainder"])

df = df.sort_values(
    by=["Allocated_Fund_BDT", "Priority_Score"],
    ascending=False
).reset_index(drop=True)

df["Allocation_Rank"] = range(1, len(df) + 1)

df.to_csv(OUT_PATH, index=False)

print("Relief fund allocation completed.")
print(f"Total affected people: {len(df)}")
print(f"Total relief fund: {TOTAL_RELIEF_FUND_BDT} BDT")
print(f"Reserve fund: {reserve_fund} BDT")
print(f"Allocated fund: {df['Allocated_Fund_BDT'].sum()} BDT")
print(f"Highest allocation: {df['Allocated_Fund_BDT'].max()} BDT")
print(f"Lowest allocation: {df['Allocated_Fund_BDT'].min()} BDT")
print(f"Saved to: {OUT_PATH}")