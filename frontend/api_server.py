"""
============================================================
  Block-Relief : Flask API Bridge
  frontend/api_server.py  (or backend/api_server.py)
============================================================
  Frontend (React) --> This Flask API --> CSV data + Python logic

  চালু করো:
    pip install flask flask-cors pandas
    python api_server.py

  Default: http://127.0.0.1:5000
============================================================
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
import pandas as pd
import os
import json
import hashlib
import random
import sys
from datetime import datetime
from pathlib import Path

app = Flask(__name__)
CORS(app)  # React frontend cross-origin allow করবে

# ---- Paths (config.py এর মতো) ----
BASE_DIR   = Path(__file__).resolve().parent.parent
DATA_DIR   = BASE_DIR / "data"
PROCESSED_DIR = DATA_DIR / "processed"
DATA_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

try:
    from Backend import config
except Exception:
    config = None

try:
    from web3 import Web3
except Exception:
    Web3 = None

DONATIONS_CSV = DATA_DIR / "donations.csv"
PAYMENT_METHODS = {
    "bkash": {"label": "bKash Simulation", "code": 1, "emoji": "📱"},
    "nagad": {"label": "Nagad Simulation", "code": 2, "emoji": "🟠"},
    "rocket": {"label": "Rocket Simulation", "code": 3, "emoji": "🚀"},
    "bank_card": {"label": "Bank/Card Simulation", "code": 4, "emoji": "🏦"},
}

def read_csv(filename, use_processed=False):
    if use_processed:
        path = PROCESSED_DIR / filename
    else:
        path = DATA_DIR / filename
    if path.exists():
        return pd.read_csv(path)
    return pd.DataFrame()


def _json_safe_records(df: pd.DataFrame):
    if df.empty:
        return []
    return df.fillna('').to_dict(orient='records')


def _eth_to_bdt_rate() -> float:
    if config is not None:
        return float(getattr(config, 'ETH_TO_BDT_RATE', 100000.0))
    return float(os.getenv('ETH_TO_BDT_RATE', '100000'))


def _bdt_to_wei(amount_bdt: float) -> int:
    rate = _eth_to_bdt_rate()
    if rate <= 0:
        raise ValueError('ETH_TO_BDT_RATE must be > 0')
    return int(round((amount_bdt / rate) * 10**18))


def _amount_bdt_to_eth(amount_bdt: float) -> float:
    return amount_bdt / _eth_to_bdt_rate()


def _load_donations() -> pd.DataFrame:
    if DONATIONS_CSV.exists():
        return pd.read_csv(DONATIONS_CSV)
    return pd.DataFrame(columns=[
        'Donation_ID', 'Public_ID', 'Payment_Method', 'Payment_Method_Code',
        'Amount_BDT', 'Amount_ETH', 'Amount_Wei', 'Status', 'TxHash',
        'Donation_Hash', 'Gateway_Ref', 'Masked_Mobile', 'Gateway_Status',
        'Otp_Verified', 'Timestamp', 'Anonymous', 'Channel_Type', 'Contract_Address'
    ])


def _save_donations(df: pd.DataFrame) -> None:
    df.to_csv(DONATIONS_CSV, index=False)

def _current_contract_address() -> str:
    if config is not None:
        return str(getattr(config, 'CONTRACT_ADDRESS', '') or '').strip().lower()
    return str(os.getenv('CONTRACT_ADDRESS', '') or '').strip().lower()


def _filter_current_contract(df: pd.DataFrame) -> pd.DataFrame:
    """Only show donation rows for the currently deployed contract and chain.

    This prevents old simulated bKash/Nagad/Rocket/Bank donation history from
    appearing after a new contract deployment or Ganache reset. Older CSV rows
    without Contract_Address are treated as previous-run data and hidden. If
    the blockchain node is reachable, TxHash is also checked against the
    current chain so stale CSV rows from an older Ganache run are hidden even
    when the redeployed contract address is the same.
    """
    if df.empty:
        return df
    current = _current_contract_address()
    if current:
        if 'Contract_Address' not in df.columns:
            return df.iloc[0:0].copy()
        df = df[df['Contract_Address'].astype(str).str.lower() == current].copy()

    if df.empty or Web3 is None or config is None or 'TxHash' not in df.columns:
        return df

    try:
        w3 = Web3(Web3.HTTPProvider(config.GANACHE_URL))
        if not w3.is_connected():
            return df
        keep = []
        for tx_hash in df['TxHash'].astype(str):
            try:
                receipt = w3.eth.get_transaction_receipt(tx_hash)
                keep.append(receipt is not None and receipt.get('status', 1) == 1)
            except Exception:
                keep.append(False)
        return df[keep].copy()
    except Exception:
        return df


def _next_donation_id(df: pd.DataFrame) -> tuple[str, str]:
    year = datetime.now().year
    prefix = f"BRD-{year}-"
    last_num = 0
    if not df.empty and 'Donation_ID' in df.columns:
        for value in df['Donation_ID'].astype(str):
            if value.startswith(prefix):
                try:
                    last_num = max(last_num, int(value.split('-')[-1]))
                except Exception:
                    pass
    serial = last_num + 1
    return f"{prefix}{serial:04d}", f"ANON-{serial:04d}"


def _donation_hash_hex(donation_id: str) -> str:
    if Web3 is not None:
        return Web3.keccak(text=donation_id).hex()
    return '0x' + hashlib.sha256(donation_id.encode('utf-8')).hexdigest()


def _mask_mobile(raw: str) -> str:
    digits = ''.join(ch for ch in str(raw or '') if ch.isdigit())
    if not digits:
        return ''
    if digits.startswith('880'):
        local = '0' + digits[3:]
    elif digits.startswith('0'):
        local = digits
    else:
        local = '0' + digits[-10:]
    if len(local) < 7:
        return local
    return f"{local[:3]}****{local[-4:]}"


def _fallback_gateway_ref(method_id: str, donation_id: str) -> str:
    prefix_map = {'bkash': 'BK', 'nagad': 'NG', 'rocket': 'RK', 'bank_card': 'BC'}
    prefix = prefix_map.get(method_id, 'PM')
    digest = hashlib.sha256(f"{method_id}|{donation_id}".encode('utf-8')).hexdigest().upper()[:8]
    return f"{prefix}-{digest}"

def _append_sms_log(mobile: str, message: str, status: str, response: str = '') -> None:
    path = DATA_DIR / 'sms_log.csv'
    row = {
        'Timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'Mobile': mobile,
        'Message': message,
        'Status': status,
        'Response': response,
    }
    if path.exists():
        df = pd.concat([pd.read_csv(path), pd.DataFrame([row])], ignore_index=True)
    else:
        df = pd.DataFrame([row])
    df.to_csv(path, index=False)


def _load_contract(w3):
    if config is None:
        raise RuntimeError('Backend config.py could not be imported')
    with open(config.ABI_PATH, 'r', encoding='utf-8') as f:
        abi_data = json.load(f)
    abi = abi_data['abi'] if isinstance(abi_data, dict) and 'abi' in abi_data else abi_data
    return w3.eth.contract(address=Web3.to_checksum_address(config.CONTRACT_ADDRESS), abi=abi)


def _send_simulated_donation_to_chain(donation_id: str, amount_bdt: float, method_code: int) -> tuple[str, int]:
    if Web3 is None:
        raise RuntimeError("web3 is not installed. Run 'pip install web3'.")
    if config is None:
        raise RuntimeError('Backend config.py could not be imported')
    config.require_non_empty('CONTRACT_ADDRESS', config.CONTRACT_ADDRESS)
    config.require_non_empty('ADMIN_PRIVATE_KEY', config.ADMIN_PRIVATE_KEY)

    amount_wei = _bdt_to_wei(amount_bdt)
    if amount_wei <= 0:
        raise ValueError('Donation amount is too small after ETH conversion')

    w3 = Web3(Web3.HTTPProvider(config.GANACHE_URL))
    if not w3.is_connected():
        raise ConnectionError(f'Cannot connect to blockchain node at {config.GANACHE_URL}')

    contract = _load_contract(w3)
    treasury = w3.eth.account.from_key(config.ADMIN_PRIVATE_KEY)
    donation_hash = Web3.to_bytes(hexstr=_donation_hash_hex(donation_id))
    nonce = w3.eth.get_transaction_count(treasury.address)

    # Prefer the new audit-friendly function. If an older contract is deployed,
    # this will fail clearly so the user knows redeployment is needed.
    tx = contract.functions.donateWithReference(
        donation_hash,
        int(round(amount_bdt)),
        int(method_code),
    ).build_transaction({
        'from': treasury.address,
        'value': amount_wei,
        'nonce': nonce,
        'gas': 300000,
        'gasPrice': w3.to_wei('20', 'gwei'),
        'chainId': config.CHAIN_ID,
    })
    signed = w3.eth.account.sign_transaction(tx, config.ADMIN_PRIVATE_KEY)
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
    if receipt.status != 1:
        raise RuntimeError('Blockchain transaction failed')
    return tx_hash.hex(), amount_wei


def _donation_summary_payload() -> dict:
    df = _filter_current_contract(_load_donations())
    if df.empty:
        return {
            'total_bdt': 0,
            'total_eth': 0,
            'total_count': 0,
            'channels': [],
            'recent': [],
        }

    confirmed = df[df['Status'].astype(str).str.upper().str.startswith('CONFIRMED')].copy()
    total_bdt = float(confirmed['Amount_BDT'].sum()) if not confirmed.empty else 0.0
    total_eth = float(confirmed['Amount_ETH'].sum()) if not confirmed.empty else 0.0

    channels = []
    if not confirmed.empty:
        grp = confirmed.groupby('Payment_Method').agg(
            Count=('Donation_ID', 'count'),
            Total_BDT=('Amount_BDT', 'sum'),
            Total_ETH=('Amount_ETH', 'sum')
        ).reset_index()
        channels = _json_safe_records(grp)

    public_cols = ['Public_ID', 'Payment_Method', 'Amount_BDT', 'Amount_ETH', 'Status', 'Timestamp', 'Channel_Type']
    public_cols = [c for c in public_cols if c in df.columns]
    recent = df.tail(10)[public_cols].iloc[::-1] if public_cols else pd.DataFrame()

    return {
        'total_bdt': round(total_bdt, 2),
        'total_eth': round(total_eth, 8),
        'total_count': int(len(confirmed)),
        'channels': channels,
        'recent': _json_safe_records(recent),
    }

# ============================================================
#   GET /api/summary  —  Admin overview stats
# ============================================================
@app.route('/api/summary')
def summary():
    try:
        verified   = read_csv('verified_affected_people.csv', use_processed=True)
        rejected   = read_csv('rejected_affected_people.csv', use_processed=True)
        allocation = read_csv('fund_allocation.csv', use_processed=True)
        receipts   = read_csv('receipts.csv')

        # Population registry stats
        population = read_csv('population_registry.csv', use_processed=False)
        if population.empty:
            population = pd.read_csv(PROCESSED_DIR.parent / "raw" / "population_registry.csv") if (PROCESSED_DIR.parent / "raw" / "population_registry.csv").exists() else pd.DataFrame()

        # Flood alerts stats
        flood_alerts = pd.DataFrame()
        ffwc_path = DATA_DIR / "raw" / "ffwc_flood_alerts.csv"
        if ffwc_path.exists():
            flood_alerts = pd.read_csv(ffwc_path)

        # Affected population stats
        affected = read_csv('affected_population.csv', use_processed=True)

        avg_score = 0.0
        if not allocation.empty and 'Vulnerability_Score' in allocation.columns:
            avg_score = float(allocation['Vulnerability_Score'].mean())

        total_allocated = 0
        if not allocation.empty and 'Allocated_Fund_BDT' in allocation.columns:
            total_allocated = float(allocation['Allocated_Fund_BDT'].sum())

        donation_summary = _donation_summary_payload()

        return jsonify({
            "total_population":      len(population),
            "flood_alerts_count":    len(flood_alerts),
            "affected_people":       len(affected),
            "total_submissions":     len(allocation),
            "verified":              len(verified),
            "rejected":              len(rejected),
            "verification_rate":     round(len(verified) / max(len(affected), 1) * 100, 1),
            "avg_score":             round(avg_score, 2),
            "total_allocated_bdt":   total_allocated,
            "receipts":              len(receipts),
            "simulated_donation_bdt": donation_summary["total_bdt"],
            "simulated_donation_eth": donation_summary["total_eth"],
            "simulated_donation_count": donation_summary["total_count"],
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================
#   GET /api/victim?nid=NID00091  —  Victim status lookup
# ============================================================
@app.route('/api/victim')
def victim_lookup():
    nid = request.args.get('nid', '').strip().upper()
    if not nid:
        return jsonify({"found": False, "error": "NID required"}), 400

    try:
        allocation = read_csv('fund_allocation.csv', use_processed=True)
        receipts   = read_csv('receipts.csv')

        if allocation.empty:
            return jsonify({"found": False})

        # NID match
        row = allocation[allocation['NID'].astype(str).str.upper() == nid]
        if row.empty:
            return jsonify({"found": False})

        r = row.iloc[0]

        # Receipt check
        receipt = {}
        if not receipts.empty:
            rec_row = receipts[receipts['NID'].astype(str).str.upper() == nid]
            if not rec_row.empty:
                rec = rec_row.iloc[0]
                receipt = {
                    "receipt_id": str(rec.get('ReceiptID', '')),
                    "tx_hash":    str(rec.get('TxHash', '')),
                    "amount_bdt": float(rec.get('Amount_BDT', 0)),
                }

        # House type label
        house_map = {1: "Kutcha (Type 1)", 1.0: "Kutcha (Type 1)",
                     2: "Semi-pucca (Type 2)", 2.0: "Semi-pucca (Type 2)",
                     3: "Pucca (Type 3)", 3.0: "Pucca (Type 3)"}
        house_val = r.get('House_Type', 1)
        house_label = house_map.get(house_val, str(house_val))

        # Stage
        v_status = str(r.get('Verification_Status', 'Pending'))
        has_receipt = bool(str(receipt.get('receipt_id', '')).strip())
        if has_receipt:
            stage = "Disbursed"
        elif v_status == 'Verified':
            stage = "Approved"
        else:
            stage = v_status

        return jsonify({
            "found":                  True,
            "victim_id":              int(r.get('Victim_ID', 0)),
            "nid":                    str(r.get('NID', nid)),
            "name":                   str(r.get('Name', 'Unknown')),
            "upazila":                str(r.get('Upazila', '—')),
            "district":               str(r.get('District', '—')),
            "division":               str(r.get('Division', '—')),
            "flood_severity":         str(r.get('Flood_Severity', '—')),
            "flood_event_id":         str(r.get('Flood_Event_ID', '—')),
            "mfs_account":            str(r.get('MFS_Account', '—')),
            "verification_status":    v_status,
            "vulnerability_score":    round(float(r.get('Vulnerability_Score', 0)), 2),
            "allocated_fund_bdt":     round(float(r.get('Allocated_Fund_BDT', 0)), 0),
            "traditional_equal_bdt":  round(float(r.get('Traditional_Equal_BDT', 0)), 0),
            "house_type":             house_label,
            "poverty_index":          float(r.get('Poverty_Index', 0)),
            "stage":                  stage,
            **receipt,
        })
    except Exception as e:
        return jsonify({"found": False, "error": str(e)}), 500


# ============================================================
#   Simulated Non-Wallet Donation API
# ============================================================
@app.route('/api/payment_methods')
def payment_methods():
    return jsonify([
        {"id": key, **value} for key, value in PAYMENT_METHODS.items()
    ])


@app.route('/api/donation_summary')
def donation_summary():
    return jsonify(_donation_summary_payload())


@app.route('/api/donations')
def donations_public():
    try:
        limit = int(request.args.get('limit', 50))
        df = _filter_current_contract(_load_donations())
        if df.empty:
            return jsonify([])
        public_cols = [
            'Public_ID', 'Payment_Method', 'Amount_BDT', 'Amount_ETH',
            'Status', 'TxHash', 'Timestamp', 'Channel_Type'
        ]
        public_cols = [c for c in public_cols if c in df.columns]
        out = df.tail(limit)[public_cols].iloc[::-1].copy()
        return jsonify(_json_safe_records(out))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/donation/<donation_id>')
def donation_lookup(donation_id):
    try:
        donation_id = str(donation_id).strip().upper()
        df = _filter_current_contract(_load_donations())
        if df.empty:
            return jsonify({"found": False})
        row = df[df['Donation_ID'].astype(str).str.upper() == donation_id]
        if row.empty:
            return jsonify({"found": False})
        record = row.iloc[0].fillna('').to_dict()
        record['found'] = True
        record['Donor'] = 'Anonymous'
        return jsonify(record)
    except Exception as e:
        return jsonify({"found": False, "error": str(e)}), 500


@app.route('/api/send_payment_otp', methods=['POST'])
def send_payment_otp():
    """Generate a demo OTP and deliver it to the simulated SMS inbox/log.

    No real telecom SMS is sent. The OTP is written to data/sms_log.csv with
    status SIMULATED_OTP and returned to the frontend so it can be shown only
    inside the simulated SMS inbox UI.
    """
    try:
        payload = request.get_json(force=True, silent=True) or {}
        amount_bdt = float(payload.get('amount_bdt', 0))
        method_id = str(payload.get('payment_method', '')).strip().lower()
        gateway_ref = str(payload.get('gateway_ref') or '').strip().upper()
        mobile_raw = str(payload.get('mobile', '')).strip()

        if method_id not in PAYMENT_METHODS:
            return jsonify({"success": False, "error": "Invalid payment method"}), 400
        if amount_bdt < 10:
            return jsonify({"success": False, "error": "Minimum simulated donation is 10 BDT"}), 400

        masked_mobile = _mask_mobile(mobile_raw)
        if not masked_mobile:
            return jsonify({"success": False, "error": "Invalid mobile number"}), 400

        otp = str(random.randint(100000, 999999))
        method_label = PAYMENT_METHODS[method_id]['label']
        message = (
            "Block-Relief Gateway\n"
            f"{method_label}\n"
            f"Amount: {amount_bdt:,.0f} BDT\n"
            f"OTP: {otp}\n"
            f"Ref: {gateway_ref}\n"
            "Simulation only — no real money will be deducted."
        )
        _append_sms_log(masked_mobile, message, status='SIMULATED_OTP', response='Demo OTP generated')

        return jsonify({
            'success': True,
            'otp': otp,
            'masked_mobile': masked_mobile,
            'gateway_ref': gateway_ref,
            'message': message,
            'status': 'SIMULATED_OTP',
            'expires_in': 300,
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/simulated_donation', methods=['POST'])
def simulated_donation():
    try:
        payload = request.get_json(force=True, silent=True) or {}
        amount_bdt = float(payload.get('amount_bdt', 0))
        method_id = str(payload.get('payment_method', '')).strip().lower()
        masked_mobile = _mask_mobile(payload.get('mobile', ''))
        otp_verified = bool(payload.get('otp_verified', True))

        if amount_bdt < 10:
            return jsonify({"error": "Minimum simulated donation is 10 BDT"}), 400
        if method_id not in PAYMENT_METHODS:
            return jsonify({"error": "Invalid payment method"}), 400

        method = PAYMENT_METHODS[method_id]
        df_all = _load_donations()
        df_current = _filter_current_contract(df_all)
        donation_id, public_id = _next_donation_id(df_current)
        donation_hash = _donation_hash_hex(donation_id)
        amount_eth = _amount_bdt_to_eth(amount_bdt)
        gateway_ref = str(payload.get('gateway_ref') or '').strip().upper() or _fallback_gateway_ref(method_id, donation_id)

        tx_hash, amount_wei = _send_simulated_donation_to_chain(
            donation_id,
            amount_bdt,
            method['code'],
        )

        row = {
            'Donation_ID': donation_id,
            'Public_ID': public_id,
            'Payment_Method': method['label'],
            'Payment_Method_Code': method['code'],
            'Amount_BDT': round(amount_bdt, 2),
            'Amount_ETH': round(amount_eth, 8),
            'Amount_Wei': amount_wei,
            'Status': 'CONFIRMED',
            'TxHash': tx_hash,
            'Donation_Hash': donation_hash,
            'Gateway_Ref': gateway_ref,
            'Masked_Mobile': masked_mobile,
            'Gateway_Status': 'OTP_VERIFIED' if otp_verified else 'AUTO_CONFIRMED',
            'Otp_Verified': otp_verified,
            'Timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'Anonymous': True,
            'Channel_Type': 'SIMULATED_NON_WALLET',
            'Contract_Address': _current_contract_address(),
        }
        df_all = pd.concat([df_all, pd.DataFrame([row])], ignore_index=True)
        _save_donations(df_all)

        return jsonify({
            'success': True,
            'message': 'Simulated donation confirmed and recorded on blockchain',
            **row,
            'Donor': 'Anonymous',
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e),
            "hint": "Make sure Ganache is running, the new contract is deployed, CONTRACT_ADDRESS is updated, and ADMIN_PRIVATE_KEY is funded."
        }), 500



# ============================================================
#   GET /api/victims  —  All affected people list (Admin)
# ============================================================
@app.route('/api/victims')
def all_victims():
    try:
        df = read_csv('fund_allocation.csv', use_processed=True)
        if df.empty:
            return jsonify([])
        cols = ['Victim_ID', 'NID', 'Name', 'District', 'Upazila', 'Union',
                'Flood_Severity', 'Flood_Event_ID', 'Vulnerability_Score',
                'Allocated_Fund_BDT', 'Priority_Rank']
        cols = [c for c in cols if c in df.columns]
        return jsonify(df[cols].to_dict(orient='records'))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================
#   GET /api/donors  —  Donor activity (from receipts)
# ============================================================
@app.route('/api/receipts')
def receipts():
    try:
        df = read_csv('receipts.csv')
        if df.empty:
            return jsonify([])
        return jsonify(df.to_dict(orient='records'))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================
#   GET /api/weights  —  Fuzzy AHP weights
# ============================================================
@app.route('/api/weights')
def weights():
    try:
        df = read_csv('fuzzy_ahp_weights.csv')
        if df.empty:
            return jsonify([])
        return jsonify(df.to_dict(orient='records'))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================
#   GET /api/rejected  —  Fraud/rejected entries
# ============================================================
@app.route('/api/rejected')
def rejected():
    try:
        df = read_csv('rejected_affected_people.csv', use_processed=True)
        if df.empty:
            return jsonify([])
        return jsonify(df.to_dict(orient='records'))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================
#   GET /api/sms_log  —  SMS activity log
# ============================================================
@app.route('/api/sms_log')
def sms_log():
    try:
        df = read_csv('sms_log.csv')
        if df.empty:
            return jsonify([])
        # NaN → empty string করো (JSON NaN invalid)
        df = df.fillna('').astype(str)
        return jsonify(df.tail(50).to_dict(orient='records'))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================
#   GET /api/outcome_report  —  Demographic & Socio-Economic stats
# ============================================================
@app.route('/api/outcome_report')
def outcome_report():
    try:
        report_path = DATA_DIR / "distribution_outcome_report.md"
        report_md = ""
        if report_path.exists():
            with open(report_path, "r", encoding="utf-8") as f:
                report_md = f.read()

        demo_csv = DATA_DIR / "demographic_distribution.csv"
        if not demo_csv.exists():
            return jsonify({
                "report_md": report_md,
                "gender_stats": [],
                "housing_stats": [],
                "poverty_stats": [],
                "upazila_stats": [],
                "error": "Demographic distribution data not found. Run fairness_analysis.py first."
            })

        df = pd.read_csv(demo_csv)
        total_fund = float(df['Allocated_Fund_BDT'].sum())
        flat_share = float(df['Traditional_Equal_BDT'].iloc[0]) if not df.empty else 10000.0

        # Gender
        gender_grp = df.groupby('Gender').agg(
            Count=('Gender', 'count'),
            Avg_Score=('Vulnerability_Score', 'mean'),
            Avg_Fund_Fuzzy=('Allocated_Fund_BDT', 'mean'),
            Total_Fund_Fuzzy=('Allocated_Fund_BDT', 'sum')
        ).reset_index()
        gender_grp['Percentage_of_Pool'] = (gender_grp['Total_Fund_Fuzzy'] / total_fund * 100).round(1)
        gender_grp['Avg_Fund_Trad'] = flat_share
        gender_grp['Avg_Difference_Pct'] = ((gender_grp['Avg_Fund_Fuzzy'] - flat_share) / flat_share * 100).round(1)

        # Housing Class
        housing_grp = df.groupby('Housing_Class').agg(
            Count=('Housing_Class', 'count'),
            Avg_Score=('Vulnerability_Score', 'mean'),
            Avg_Fund_Fuzzy=('Allocated_Fund_BDT', 'mean'),
            Total_Fund_Fuzzy=('Allocated_Fund_BDT', 'sum')
        ).reset_index()
        # Sort Kutcha first, then Semi-pucca, then Pucca
        housing_grp['sort_order'] = housing_grp['Housing_Class'].map({"Kutcha": 0, "Semi-pucca": 1, "Pucca": 2}).fillna(3)
        housing_grp = housing_grp.sort_values('sort_order').drop(columns=['sort_order']).reset_index(drop=True)
        housing_grp['Percentage_of_Pool'] = (housing_grp['Total_Fund_Fuzzy'] / total_fund * 100).round(1)
        housing_grp['Avg_Fund_Trad'] = flat_share
        housing_grp['Avg_Difference_Pct'] = ((housing_grp['Avg_Fund_Fuzzy'] - flat_share) / flat_share * 100).round(1)

        # Poverty Class
        poverty_grp = df.groupby('Poverty_Class').agg(
            Count=('Poverty_Class', 'count'),
            Avg_Score=('Vulnerability_Score', 'mean'),
            Avg_Fund_Fuzzy=('Allocated_Fund_BDT', 'mean'),
            Total_Fund_Fuzzy=('Allocated_Fund_BDT', 'sum')
        ).reset_index()
        poverty_grp['sort_order'] = poverty_grp['Poverty_Class'].apply(
            lambda x: 0 if "Extremely" in x else (1 if "Moderately" in x else 2)
        )
        poverty_grp = poverty_grp.sort_values('sort_order').drop(columns=['sort_order']).reset_index(drop=True)
        poverty_grp['Percentage_of_Pool'] = (poverty_grp['Total_Fund_Fuzzy'] / total_fund * 100).round(1)
        poverty_grp['Avg_Fund_Trad'] = flat_share
        poverty_grp['Avg_Difference_Pct'] = ((poverty_grp['Avg_Fund_Fuzzy'] - flat_share) / flat_share * 100).round(1)

        # Upazila
        upazila_grp = df.groupby('Upazila').agg(
            Count=('Upazila', 'count'),
            Avg_Score=('Vulnerability_Score', 'mean'),
            Avg_Fund_Fuzzy=('Allocated_Fund_BDT', 'mean'),
            Total_Fund_Fuzzy=('Allocated_Fund_BDT', 'sum')
        ).sort_values('Avg_Fund_Fuzzy', ascending=False).reset_index()
        upazila_grp['Percentage_of_Pool'] = (upazila_grp['Total_Fund_Fuzzy'] / total_fund * 100).round(1)
        upazila_grp['Avg_Fund_Trad'] = flat_share
        upazila_grp['Avg_Difference_Pct'] = ((upazila_grp['Avg_Fund_Fuzzy'] - flat_share) / flat_share * 100).round(1)

        return jsonify({
            "report_md": report_md,
            "gender_stats": gender_grp.to_dict(orient='records'),
            "housing_stats": housing_grp.to_dict(orient='records'),
            "poverty_stats": poverty_grp.to_dict(orient='records'),
            "upazila_stats": upazila_grp.to_dict(orient='records'),
            "total_fund": total_fund,
            "flat_share": flat_share
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ============================================================
#   GET /api/outcome_chart  —  Demographic Outcome visualization image
# ============================================================
from flask import send_file
@app.route('/api/outcome_chart')
def outcome_chart():
    try:
        chart_path = DATA_DIR / "distribution_outcome_report.png"
        if chart_path.exists():
            return send_file(chart_path, mimetype='image/png')
        return jsonify({"error": "Chart not found"}), 404
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == '__main__':
    print("=" * 50)
    print("  Block-Relief Flask API")
    print("  http://127.0.0.1:5000")
    print("=" * 50)

    debug_mode = os.getenv("DEBUG_MODE", "false").lower() == "true"
    app.run(debug=debug_mode, port=5000)