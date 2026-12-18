# Block-Relief

**Blockchain-based, priority-aware flood relief fund distribution**

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/downloads/)
[![Solidity](https://img.shields.io/badge/Solidity-0.8.20-363636.svg)](https://soliditylang.org/)
[![Flask](https://img.shields.io/badge/Flask-API-000000.svg)](https://flask.palletsprojects.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](#license)

Block-Relief is a research-focused prototype for transparent flood relief distribution. It combines synthetic beneficiary verification, Fuzzy AHP vulnerability prioritization, blockchain donations and disbursement, SMS notifications, and fairness analysis in a single end-to-end workflow.

> **Academic prototype:** The repository uses synthetic datasets and simulated payment channels. It is not production-ready for identity verification or real financial transactions.

## Overview

The system is designed to answer a key humanitarian aid question:

> **How can relief funds be distributed transparently and proportionally according to beneficiary vulnerability rather than equally?**

The workflow combines:

- Multi-layer victim verification against a synthetic National ID database
- Fuzzy Analytical Hierarchy Process (AHP) scoring
- Ethereum smart contract-based donation and fund distribution
- MetaMask and simulated wallet-free payment channels
- Allocation receipts and public, anonymous donor tracking
- Gini coefficient, Lorenz curve, sensitivity, and baseline analysis
- A Flask API and browser dashboard for users and administrators

## Features

- **Victim verification** - validates identity and volunteer-submitted flood information
- **Fuzzy AHP prioritization** - evaluates water depth, flood duration, distance, house type, poverty, and other criteria
- **Transparent allocation** - produces vulnerability-weighted relief amounts and reject logs
- **Smart contract distribution** - manages donations, reserves, victim registration, and final payments
- **Hybrid donations** - supports MetaMask ETH and demo channels such as bKash, Nagad, Rocket, bank transfer, and card
- **Anonymous tracking** - generates a Donation ID for non-wallet donors without publicly exposing personal identity
- **SMS support** - provides simulated or gateway-based disbursement notifications
- **Research outputs** - generates CSV reports, Markdown summaries, charts, fairness metrics, and sensitivity comparisons

## Architecture

```text
Beneficiary / Volunteer / Donor
              |
              v
      Browser Dashboard
              |
              v
       Flask API Bridge
              |
     +--------+--------+
     |                 |
     v                 v
Python pipeline    Smart contract
- synthetic data    - donations
- NID verification  - victim registration
- Fuzzy AHP         - fund reserve
- allocation        - distribution
- fairness          - receipts/events
     |
     v
CSV / Markdown / Chart reports
```

## Repository Structure

| Path | Description |
|---|---|
| `Backend/` | Data generation, verification, scoring, allocation, fairness, receipts, SMS, and reporting modules |
| `frontend/` | Browser dashboard and Flask API bridge |
| `contracts/` | Solidity smart contract, ABI, and compiled contract data |
| `data/` | Generated datasets, reports, receipts, logs, and visualization artifacts |
| `reports/` | Additional generated reports and result summaries |
| `tests/` | Smart contract and Flask API tests |
| `run_pipeline.py` | Runs the complete research and allocation pipeline |
| `run_population_pipeline.py` | Runs the population-scale pipeline variant |
| `.env.example` | Template for local configuration |

## Requirements

- Python 3.8 or newer
- Node.js and npm
- A local Ethereum provider such as Ganache for contract integration
- `solc` 0.8.20 for smart contract compilation

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/CodeCraftRisan/BlockRelief_NEW-.git
cd BlockRelief_NEW-
```

### 2. Create a Python environment

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

For Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Install the Solidity compiler package

```bash
npm install
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Update `.env` before using the local blockchain or SMS features:

| Variable | Purpose |
|---|---|
| `GANACHE_URL` | Local Ethereum RPC endpoint |
| `CHAIN_ID` | Ethereum chain ID |
| `CONTRACT_ADDRESS` | Deployed `FloodRelief` contract address |
| `ADMIN_PRIVATE_KEY` | Local administrator wallet private key |
| `ADMIN_ADDRESS` | Administrator wallet address |
| `SMS_GATEWAY_URL` | Optional SMS gateway endpoint |
| `SMS_GATEWAY_ENABLED` | Enables real SMS gateway calls |
| `HASH_SECRET` | Secret used for privacy-preserving hashes |
| `ETH_TO_BDT_RATE` | Demonstration ETH-to-BDT conversion rate |
| `TOTAL_FUND_POOL_BDT` | Relief pool size for the pipeline |

Never commit `.env`, private keys, API credentials, or real beneficiary information.

## Running the Project

### Run the research pipeline

```bash
python run_pipeline.py
```

The pipeline:

1. Generates synthetic National ID and flood datasets
2. Verifies submitted beneficiary records
3. Calculates Fuzzy AHP weights and victim scores
4. Allocates the fund pool by vulnerability
5. Calculates Gini coefficient and Lorenz curve metrics
6. Generates outcome reports and charts
7. Runs sensitivity and baseline comparisons

Common outputs are stored in:

- `data/verified_victims.csv`
- `data/scored_victims.csv`
- `data/fund_allocation.csv`
- `data/fairness_analysis_results.csv`
- `data/distribution_outcome_report.md`
- `data/distribution_outcome_report.png`
- `data/lorenz_curve.png`

For the population-scale workflow:

```bash
python run_population_pipeline.py
```

### Start the Flask API

```bash
python frontend/api_server.py
```

The API runs at <http://127.0.0.1:5000>.

Open `frontend/index.html` in a browser to use the dashboard against this API.

Key API routes include:

- `GET /api/summary`
- `GET /api/victims`
- `GET /api/victim?nid=<NID>`
- `GET /api/weights`
- `GET /api/donations`
- `GET /api/payment_methods`
- `GET /api/receipts`
- `GET /api/outcome_report`
- `POST /api/simulated_donation`

## Smart Contract

The main contract is [`contracts/FloodRelief.sol`](contracts/FloodReliff.sol).

It provides:

- ETH donations and a configurable target fund
- A reserve pool for unsent or pending funds
- Victim registration with identity hashes and vulnerability scores
- Admin-controlled distribution
- Duplicate identity and reference protection
- Donation, distribution, victim, and reserve events

### Compile

```bash
npx solc --combined-json abi,bin contracts/FloodRelief.sol > contracts/FloodRelief_compilation.json
```

Or, if `solc-select` is available:

```bash
solc-select use 0.8.20
solc --combined-json abi,bin contracts/FloodRelief.sol > contracts/FloodRelief_compilation.json
```

### Run contract tests

A `solc` executable must be available in `PATH`:

```bash
python -m pytest tests/test_flood_relief.py
```

## Testing

Run the complete test suite:

```bash
python -m pytest
```

Run the API tests only:

```bash
python -m pytest tests/test_api_server.py
```

## Dataset Documentation

Synthetic data and generated result files are documented in [`data/README.md`](data/README.md).

Treat all identifiers, names, NIDs, bank details, and SMS values in this repository as demonstration data unless independently verified.

## Research Outputs

The repository includes scripts for:

- Gini coefficient and Lorenz curve fairness evaluation
- Fuzzy AHP sensitivity analysis
- Equal-allocation baseline comparison
- Cost and gas analysis
- Outcome and demographic distribution reporting

These artifacts can support academic analysis, but generated figures and metrics should be interpreted together with the model assumptions and synthetic population.

## Limitations

- Uses synthetic victim, National ID, and financial datasets
- Identity verification depends on a centralized off-chain database
- Uses a single-administrator prototype governance model
- SMS and non-ETH payments are simulated by default
- Privacy protection is based on hashes and off-chain handling, not zero-knowledge proofs
- Smart contract, identity, and financial flows require professional auditing before real-world use

## Security

Before deploying or extending Block-Relief:

- Add robust role-based and multi-signature governance
- Remove private keys and secrets from source and environment files
- Harden identity verification and beneficiary privacy
- Validate blockchain state and payment reconciliation
- Conduct external smart contract and application security audits
- Apply legal, data protection, and humanitarian compliance requirements

Static analysis support is available in the repository:

```bash
slither contracts/FloodRelief.sol
```

## Roadmap

Planned improvements and detailed analysis are documented in:

- [`BlockRelief_SecurityAnalysis.md`](BlockRelief_SecurityAnalysis.md)
- [`blockrelief_improvement_roadmap.md`](blockrelief_improvement_roadmap.md)
- [`outcome_reserve_report.md`](outcome_reserve_report.md)

## Contributing

Contributions are welcome.

1. Fork the repository
2. Create a focused feature branch
3. Make your changes and add relevant tests
4. Run the test suite
5. Open a pull request with a clear description and verification steps

## License

This project is licensed under the [MIT License](LICENSE).
