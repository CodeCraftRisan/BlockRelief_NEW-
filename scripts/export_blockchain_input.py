import pandas as pd
from pathlib import Path

INPUT_PATH = Path("data/processed/fund_allocation.csv")
OUT_PATH = Path("data/processed/blockchain_registration_input.csv")

df = pd.read_csv(INPUT_PATH)

blockchain_df = pd.DataFrame()

# Old blockchain code needs integer Victim_ID
blockchain_df["Victim_ID"] = range(1, len(df) + 1)

# We do not use real NID now.
# NID_Hash is used as privacy-safe identity reference.
blockchain_df["NID"] = df["NID_Hash"]

blockchain_df["Name"] = df["Name"]

# Old register_victims.py multiplies Vulnerability_Score by 100.
# So we keep Priority_Score as 0-100 value.
blockchain_df["Vulnerability_Score"] = df["Priority_Score"]

blockchain_df["Allocated_Fund_BDT"] = df["Allocated_Fund_BDT"]
blockchain_df["Allocated_Fund_ETH"] = df["Allocated_Fund_ETH"]

blockchain_df["Phone"] = df["Phone"]
blockchain_df["MFS_Account"] = df["MFS_Account"]

# Keep useful research/context columns
blockchain_df["Person_ID"] = df["Person_ID"]
blockchain_df["Household_ID"] = df["Household_ID"]
blockchain_df["Flood_Event_ID"] = df["Flood_Event_ID"]
blockchain_df["Division"] = df["Division"]
blockchain_df["District"] = df["District"]
blockchain_df["Upazila"] = df["Upazila"]
blockchain_df["Union"] = df["Union"]
blockchain_df["Flood_Severity"] = df["Flood_Severity"]
blockchain_df["Priority_Rank"] = df["Priority_Rank"]
blockchain_df["Allocation_Rank"] = df["Allocation_Rank"]

blockchain_df.to_csv(OUT_PATH, index=False)

print("Blockchain-compatible registration input created.")
print(f"Rows: {len(blockchain_df)}")
print(f"Total allocated BDT: {blockchain_df['Allocated_Fund_BDT'].sum()}")
print(f"Saved to: {OUT_PATH}")