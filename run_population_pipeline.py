import subprocess
import sys

steps = [
    ("Create population registry", "scripts/create_population_registry.py"),
    ("Create FFWC flood alerts", "scripts/create_ffwc_flood_alerts.py"),
    ("Detect affected population", "scripts/detect_affected_population.py"),
    ("Verify affected people", "scripts/verify_affected_people.py"),
    ("Score affected people", "scripts/score_affected_people.py"),
    ("Allocate relief funds", "scripts/allocate_affected_funds.py"),
]

print("=" * 70)
print("BLOCKRELIEF POPULATION-BASED FLOOD RELIEF PIPELINE")
print("=" * 70)

for step_name, script_path in steps:
    print(f"\nRunning: {step_name}")
    print("-" * 70)

    result = subprocess.run([sys.executable, script_path])

    if result.returncode != 0:
        print(f"\nPipeline failed at step: {step_name}")
        sys.exit(1)

print("\n" + "=" * 70)
print("Population-based pipeline completed successfully.")
print("=" * 70)
print("Final output: data/processed/fund_allocation.csv")