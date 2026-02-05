# Tally to Odoo 17 Migration Tool

A production-ready Python ETL tool for one-time migration of **Sales Invoices** from **Tally Prime / ERP 9** to **Odoo 17 Community** via importable Excel files.

## Features

- ✅ Extracts sales invoices from Tally via XML API
- ✅ Handles Indian GST (CGST, SGST, IGST) correctly
- ✅ Validates GSTIN format and HSN codes
- ✅ Generates Odoo-importable Excel files
- ✅ Deduplicates invoices using Tally GUID
- ✅ Comprehensive error logging
- ✅ Demo mode for testing without Tally

## Prerequisites

### System Requirements
- Python 3.10 or higher
- Tally Prime or ERP 9 with XML API enabled
- Odoo 17 Community with Indian localization (l10n_in) installed

### Tally Configuration
1. Open Tally and load your company
2. Go to **Gateway of Tally → Configure → Connectivity**
3. Enable **Tally.NET Server** or **XML Export**
4. Default port: 9000

### Odoo Configuration
1. Install Indian localization module (l10n_in)
2. Configure GST tax rates (0%, 5%, 12%, 18%, 28%)
3. Enable import feature for your user

## Installation

```bash
# Clone or download the project
cd tallyodoo

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Quick Start

### 1. Test with Demo Data (No Tally Required)

```bash
python run.py --demo
```

This generates sample Excel files in the `output/` directory.

### 2. Run Full Migration

```bash
# Using default settings (FY 2024-25)
python run.py

# With custom date range
python run.py --from-date 01-04-2023 --to-date 31-03-2024

# With all options
python run.py \
  --from-date 01-04-2024 \
  --to-date 31-03-2025 \
  --company-state 27 \
  --output-dir migration_output \
  --verbose
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `TALLY_HOST` | localhost | Tally server hostname |
| `TALLY_PORT` | 9000 | Tally server port |
| `FROM_DATE` | 01-04-2024 | Start date (DD-MM-YYYY) |
| `TO_DATE` | 31-03-2025 | End date (DD-MM-YYYY) |
| `COMPANY_STATE_CODE` | 27 | Company's GST state code |
| `OUTPUT_DIR` | output | Output directory |

### Command Line Arguments

```
usage: run.py [-h] [--from-date FROM_DATE] [--to-date TO_DATE]
              [--output-dir OUTPUT_DIR] [--company-state COMPANY_STATE]
              [--tally-url TALLY_URL] [--demo] [-v]

Options:
  --from-date       Start date (DD-MM-YYYY)
  --to-date         End date (DD-MM-YYYY)
  --output-dir      Output directory
  --company-state   Company GST state code (2 digits)
  --tally-url       Tally URL (http://host:port)
  --demo            Run with demo data
  -v, --verbose     Enable debug logging
```

### GST State Codes

| Code | State |
|------|-------|
| 27 | Maharashtra |
| 29 | Karnataka |
| 33 | Tamil Nadu |
| 24 | Gujarat |
| 07 | Delhi |

See `config.py` for complete list.

## Output Files

After running the migration, you'll find these files in the output directory:

| File | Description |
|------|-------------|
| `customers.xlsx` | Customer master data for Odoo |
| `products.xlsx` | Product master data with HSN codes |
| `invoices.xlsx` | Sales invoices with line items |
| `error_log.xlsx` | Validation errors and warnings |
| `migration_summary.xlsx` | Statistics and summary |
| `IMPORT_INSTRUCTIONS.md` | Step-by-step import guide |
| `migration.log` | Detailed execution log |

## Importing into Odoo 17

### Important: Import Order

Files MUST be imported in this order:
1. `customers.xlsx` (creates customer records)
2. `products.xlsx` (creates product records)
3. `invoices.xlsx` (links to customers and products)

### Step 1: Import Customers

1. Go to **Contacts → Import Records**
2. Upload `customers.xlsx`
3. Map columns:
   - `name` → Name
   - `vat` → Tax ID
   - `state_id/id` → State
   - `customer_rank` → Customer Rank
   - `company_type` → Company Type
4. Click **Test Import** then **Import**

### Step 2: Import Products

1. Go to **Inventory → Products → Import Records**
2. Upload `products.xlsx`
3. Map columns:
   - `name` → Name
   - `default_code` → Internal Reference
   - `type` → Product Type
   - `l10n_in_hsn_code` → HSN/SAC Code
4. Click **Test Import** then **Import**

### Step 3: Import Invoices

1. Go to **Invoicing → Customers → Invoices**
2. Click **Gear Icon → Import Records**
3. Upload `invoices.xlsx`
4. Map columns:
   - `name` → Number
   - `move_type` → Type
   - `partner_id` → Customer
   - `invoice_date` → Invoice Date
   - `ref` → Reference
   - `invoice_line_ids/product_id` → Invoice Lines/Product
   - `invoice_line_ids/quantity` → Invoice Lines/Quantity
   - `invoice_line_ids/price_unit` → Invoice Lines/Unit Price
   - `invoice_line_ids/tax_ids` → Invoice Lines/Taxes
5. **Important:** Enable "Create new records if needed"
6. Click **Test Import** then **Import**

## GST Handling

### Tax Logic

The tool automatically applies correct GST based on place of supply:

| Scenario | Tax Applied |
|----------|-------------|
| Intra-state (same state) | CGST + SGST |
| Inter-state (different state) | IGST |
| Export / SEZ | IGST @ 0% |

### Tax External IDs

Odoo uses these external IDs for Indian GST:

```
# IGST
l10n_in.tax_sale_igst_0
l10n_in.tax_sale_igst_5
l10n_in.tax_sale_igst_12
l10n_in.tax_sale_igst_18
l10n_in.tax_sale_igst_28

# CGST
l10n_in.tax_sale_cgst_2_5
l10n_in.tax_sale_cgst_6
l10n_in.tax_sale_cgst_9
l10n_in.tax_sale_cgst_14

# SGST
l10n_in.tax_sale_sgst_2_5
l10n_in.tax_sale_sgst_6
l10n_in.tax_sale_sgst_9
l10n_in.tax_sale_sgst_14
```

## Validation Rules

### GSTIN Validation
- Must be 15 characters
- Format: `SSPPPPPPPPPPEZC` (2 state + 10 PAN + entity + Z + check)
- Checksum verified using standard algorithm

### HSN Validation
- Must be 2, 4, 6, or 8 digits
- Minimum 4 digits for B2B invoices

### Invoice Validation
- Zero-amount invoices are skipped
- Cancelled vouchers are ignored
- Optional vouchers are ignored
- Duplicate GUIDs are skipped

## Project Structure

```
tallyodoo/
├── config.py           # Configuration and constants
├── tally_client.py     # Tally XML API client
├── parser.py           # XML parsing logic
├── validators.py       # GSTIN, HSN, business rule validation
├── transformer.py      # Data transformation
├── excel_writer.py     # Excel file generation
├── run.py              # Main entry point
├── requirements.txt    # Python dependencies
└── README.md           # This file
```

## Sample XML Request

The tool sends this type of request to Tally:

```xml
<ENVELOPE>
    <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Collection</TYPE>
        <ID>SalesVouchers</ID>
    </HEADER>
    <BODY>
        <DESC>
            <STATICVARIABLES>
                <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
                <SVCURRENTCOMPANY>##SVCURRENTCOMPANY</SVCURRENTCOMPANY>
                <SVFROMDATE>20240401</SVFROMDATE>
                <SVTODATE>20250331</SVTODATE>
            </STATICVARIABLES>
            <TDL>
                <TDLMESSAGE>
                    <COLLECTION NAME="SalesVouchers">
                        <TYPE>Voucher</TYPE>
                        <CHILDOF>$$VchTypeSales</CHILDOF>
                        <FILTER>NotCancelledFilter</FILTER>
                        <FETCH>*, ALLINVENTORYENTRIES.*</FETCH>
                    </COLLECTION>
                </TDLMESSAGE>
            </TDL>
        </DESC>
    </BODY>
</ENVELOPE>
```

## Sample Parsed JSON

After parsing, vouchers look like this:

```json
{
    "guid": "abc-123-def-456",
    "voucher_number": "INV/2024/001",
    "date": "20240415",
    "party_name": "ABC Enterprises",
    "party_gstin": "27AABCU9603R1ZM",
    "place_of_supply": "Maharashtra",
    "line_items": [
        {
            "stock_item_name": "Product A",
            "quantity": 10.0,
            "rate": 100.0,
            "amount": 1000.0,
            "hsn_code": "84719000",
            "gst_rate": 18.0,
            "cgst_rate": 9.0,
            "sgst_rate": 9.0,
            "igst_rate": 0.0
        }
    ],
    "total_amount": 1000.0
}
```

## Troubleshooting

### "Connection refused" Error

1. Ensure Tally is running
2. Check if a company is loaded
3. Verify XML API is enabled
4. Check firewall settings

### "External ID not found" in Odoo

1. Ensure l10n_in module is installed
2. Check that state IDs use format `base.state_in_XX`
3. Verify tax external IDs exist

### "Customer not found" During Invoice Import

1. Import customers.xlsx BEFORE invoices.xlsx
2. Check customer names match exactly (case-sensitive)

### Zero Invoices Processed

1. Check date range matches your data
2. Verify voucher type is "Sales"
3. Check if invoices are marked as cancelled

## Contributing

1. Fork the repository
2. Create a feature branch
3. Run tests: `pytest tests/`
4. Submit a pull request

## License

MIT License - See LICENSE file for details.

## Support

For issues and questions:
1. Check the error_log.xlsx for validation issues
2. Review migration.log for detailed execution info
3. Enable verbose mode (`-v`) for debugging
