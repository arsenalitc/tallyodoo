"""
Configuration settings for Tally to Odoo ETL migration.
"""
import os
from datetime import datetime

# Tally Configuration
TALLY_HOST = os.getenv("TALLY_HOST", "localhost")
TALLY_PORT = int(os.getenv("TALLY_PORT", 9000))
TALLY_URL = f"http://{TALLY_HOST}:{TALLY_PORT}"

# Tally Authentication (optional - if Tally has security enabled)
TALLY_USER = os.getenv("TALLY_USER", "")
TALLY_PASSWORD = os.getenv("TALLY_PASSWORD", "")

# Date Range for Export (format: DD-MM-YYYY for Tally)
FROM_DATE = os.getenv("FROM_DATE", "01-04-2024")
TO_DATE = os.getenv("TO_DATE", "31-03-2025")

# Company State Code (2-digit GST state code)
# Used to determine IGST vs CGST/SGST
COMPANY_STATE_CODE = os.getenv("COMPANY_STATE_CODE", "33")  # 33 = Tamil Nadu

# State Code to Name Mapping (Indian GST)
STATE_CODE_MAP = {
    "01": "Jammu and Kashmir",
    "02": "Himachal Pradesh",
    "03": "Punjab",
    "04": "Chandigarh",
    "05": "Uttarakhand",
    "06": "Haryana",
    "07": "Delhi",
    "08": "Rajasthan",
    "09": "Uttar Pradesh",
    "10": "Bihar",
    "11": "Sikkim",
    "12": "Arunachal Pradesh",
    "13": "Nagaland",
    "14": "Manipur",
    "15": "Mizoram",
    "16": "Tripura",
    "17": "Meghalaya",
    "18": "Assam",
    "19": "West Bengal",
    "20": "Jharkhand",
    "21": "Odisha",
    "22": "Chattisgarh",
    "23": "Madhya Pradesh",
    "24": "Gujarat",
    "26": "Dadra and Nagar Haveli and Daman and Diu",
    "27": "Maharashtra",
    "29": "Karnataka",
    "30": "Goa",
    "31": "Lakshadweep",
    "32": "Kerala",
    "33": "Tamil Nadu",
    "34": "Puducherry",
    "35": "Andaman and Nicobar Islands",
    "36": "Telangana",
    "37": "Andhra Pradesh",
    "38": "Ladakh",
    "97": "Other Territory",
}

# Odoo State External IDs (for l10n_in)
ODOO_STATE_MAP = {
    "01": "base.state_in_jk",
    "02": "base.state_in_hp",
    "03": "base.state_in_pb",
    "04": "base.state_in_ch",
    "05": "base.state_in_uk",
    "06": "base.state_in_hr",
    "07": "base.state_in_dl",
    "08": "base.state_in_rj",
    "09": "base.state_in_up",
    "10": "base.state_in_br",
    "11": "base.state_in_sk",
    "12": "base.state_in_ar",
    "13": "base.state_in_nl",
    "14": "base.state_in_mn",
    "15": "base.state_in_mz",
    "16": "base.state_in_tr",
    "17": "base.state_in_ml",
    "18": "base.state_in_as",
    "19": "base.state_in_wb",
    "20": "base.state_in_jh",
    "21": "base.state_in_or",
    "22": "base.state_in_ct",
    "23": "base.state_in_mp",
    "24": "base.state_in_gj",
    "26": "base.state_in_dd",
    "27": "base.state_in_mh",
    "29": "base.state_in_ka",
    "30": "base.state_in_ga",
    "31": "base.state_in_ld",
    "32": "base.state_in_kl",
    "33": "base.state_in_tn",
    "34": "base.state_in_py",
    "35": "base.state_in_an",
    "36": "base.state_in_tg",
    "37": "base.state_in_ap",
    "38": "base.state_in_la",
}

# Odoo GST Tax Mappings (External IDs for l10n_in)
# Format: gst_rate -> {igst_tax_id, cgst_tax_id, sgst_tax_id}
GST_TAX_MAP = {
    0: {
        "igst": "l10n_in.tax_sale_igst_0",
        "cgst": "l10n_in.tax_sale_cgst_0",
        "sgst": "l10n_in.tax_sale_sgst_0",
    },
    5: {
        "igst": "l10n_in.tax_sale_igst_5",
        "cgst": "l10n_in.tax_sale_cgst_2_5",
        "sgst": "l10n_in.tax_sale_sgst_2_5",
    },
    12: {
        "igst": "l10n_in.tax_sale_igst_12",
        "cgst": "l10n_in.tax_sale_cgst_6",
        "sgst": "l10n_in.tax_sale_sgst_6",
    },
    18: {
        "igst": "l10n_in.tax_sale_igst_18",
        "cgst": "l10n_in.tax_sale_cgst_9",
        "sgst": "l10n_in.tax_sale_sgst_9",
    },
    28: {
        "igst": "l10n_in.tax_sale_igst_28",
        "cgst": "l10n_in.tax_sale_cgst_14",
        "sgst": "l10n_in.tax_sale_sgst_14",
    },
}

# Output Directory
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "output")

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Request Timeout (seconds)
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", 120))


def get_tally_date_format(date_str: str) -> str:
    """Convert DD-MM-YYYY to YYYYMMDD (Tally internal format)."""
    dt = datetime.strptime(date_str, "%d-%m-%Y")
    return dt.strftime("%Y%m%d")


def get_odoo_date_format(tally_date: str) -> str:
    """Convert Tally date (YYYYMMDD) to Odoo format (YYYY-MM-DD)."""
    if len(tally_date) == 8:
        return f"{tally_date[:4]}-{tally_date[4:6]}-{tally_date[6:8]}"
    return tally_date
