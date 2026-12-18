import pandas as pd
import random
import hashlib
import hmac
from pathlib import Path

OUT_PATH = Path("data/raw/population_registry.csv")
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

SECRET_KEY = "BLOCKRELIEF_DEMO_SECRET_KEY"

random.seed(42)

regions = [
    {
        "Division": "Sylhet",
        "District": "Sylhet",
        "Upazila": "Kanaighat",
        "Union": "Paschim Dighirpar",
        "Latitude": 25.0001,
        "Longitude": 92.2501,
    },
    {
        "Division": "Sylhet",
        "District": "Sunamganj",
        "Upazila": "Chhatak",
        "Union": "Noarai",
        "Latitude": 25.0380,
        "Longitude": 91.6700,
    },
    {
        "Division": "Rangpur",
        "District": "Kurigram",
        "Upazila": "Chilmari",
        "Union": "Ramna",
        "Latitude": 25.5600,
        "Longitude": 89.7000,
    },
    {
        "Division": "Chattogram",
        "District": "Feni",
        "Upazila": "Parshuram",
        "Union": "Mirzanagar",
        "Latitude": 23.2100,
        "Longitude": 91.4300,
    },
    {
        "Division": "Dhaka",
        "District": "Rajbari",
        "Upazila": "Goalanda",
        "Union": "Daulatdia",
        "Latitude": 23.7330,
        "Longitude": 89.7600,
    },
]

first_names = [
    "Rahima", "Karim", "Aklima", "Jamal", "Fatema", "Hasan", "Momena",
    "Rafiq", "Salma", "Babul", "Nasima", "Kamal", "Rokeya", "Sabbir"
]

last_names = [
    "Begum", "Uddin", "Khatun", "Mia", "Akter", "Islam", "Hossain",
    "Ahmed", "Rahman", "Ali"
]

house_types = ["Kutcha", "Semi-pucca", "Pucca"]
genders = ["Male", "Female"]

rows = []

total_people = 1000
household_counter = 1

for i in range(1, total_people + 1):
    region = random.choice(regions)

    person_id = f"P{i:05d}"
    household_id = f"H{household_counter:05d}"

    if random.random() < 0.25:
        household_counter += 1

    name = random.choice(first_names) + " " + random.choice(last_names)
    gender = random.choice(genders)
    age = random.randint(1, 85)

    synthetic_nid = f"DEMO-NID-{i:08d}"
    nid_hash = hmac.new(
        SECRET_KEY.encode(),
        synthetic_nid.encode(),
        hashlib.sha256
    ).hexdigest()

    house_type = random.choices(
        house_types,
        weights=[0.45, 0.35, 0.20],
        k=1
    )[0]

    monthly_income = random.randint(5000, 35000)

    if monthly_income <= 8000:
        poverty_index = round(random.uniform(0.75, 0.98), 2)
    elif monthly_income <= 15000:
        poverty_index = round(random.uniform(0.45, 0.75), 2)
    else:
        poverty_index = round(random.uniform(0.10, 0.45), 2)

    household_size = random.randint(2, 8)
    children_count = random.randint(0, min(4, household_size))
    elderly_count = random.randint(0, 2)

    disability_status = random.choices(["Yes", "No"], weights=[0.12, 0.88], k=1)[0]

    if gender == "Female" and 18 <= age <= 45:
        pregnancy_status = random.choices(["Yes", "No"], weights=[0.10, 0.90], k=1)[0]
    else:
        pregnancy_status = "No"

    ward = f"Ward-{random.randint(1, 9)}"

    latitude = region["Latitude"] + random.uniform(-0.03, 0.03)
    longitude = region["Longitude"] + random.uniform(-0.03, 0.03)

    phone = f"8801XXXXXXXX{i % 10}"
    mfs_account = f"MFS-{person_id}"

    rows.append({
        "Person_ID": person_id,
        "Household_ID": household_id,
        "NID_Hash": nid_hash,
        "Name": name,
        "Gender": gender,
        "Age": age,
        "Division": region["Division"],
        "District": region["District"],
        "Upazila": region["Upazila"],
        "Union": region["Union"],
        "Ward": ward,
        "Latitude": round(latitude, 6),
        "Longitude": round(longitude, 6),
        "House_Type": house_type,
        "Poverty_Index": poverty_index,
        "Monthly_Income": monthly_income,
        "Household_Size": household_size,
        "Children_Count": children_count,
        "Elderly_Count": elderly_count,
        "Disability_Status": disability_status,
        "Pregnancy_Status": pregnancy_status,
        "Phone": phone,
        "MFS_Account": mfs_account,
        "Registry_Status": "Active"
    })

df = pd.DataFrame(rows)
df.to_csv(OUT_PATH, index=False)

print(f"Population registry created successfully.")
print(f"Rows: {len(df)}")
print(f"Saved to: {OUT_PATH}")