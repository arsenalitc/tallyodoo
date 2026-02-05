"""
Tally to Odoo 17 Migration Tool

A Python ETL tool for migrating sales invoices from Tally Prime/ERP 9
to Odoo 17 Community via importable Excel files.
"""

__version__ = "1.0.0"
__author__ = "TallyOdoo Migration Team"

from .config import (
    TALLY_URL,
    FROM_DATE,
    TO_DATE,
    COMPANY_STATE_CODE,
    OUTPUT_DIR,
)
from .tally_client import TallyClient
from .parser import TallyParser
from .transformer import TallyToOdooTransformer
from .validators import GSTINValidator, HSNValidator
from .excel_writer import ExcelWriter

__all__ = [
    "TallyClient",
    "TallyParser",
    "TallyToOdooTransformer",
    "GSTINValidator",
    "HSNValidator",
    "ExcelWriter",
    "TALLY_URL",
    "FROM_DATE",
    "TO_DATE",
    "COMPANY_STATE_CODE",
    "OUTPUT_DIR",
]
