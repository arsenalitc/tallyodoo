"""
Excel file writer for Odoo import files.
Generates customers.xlsx, products.xlsx, invoices.xlsx, and error_log.xlsx
"""
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows

from config import OUTPUT_DIR

logger = logging.getLogger(__name__)


class ExcelWriter:
    """Generate Odoo-importable Excel files."""

    def __init__(self, output_dir: str = OUTPUT_DIR):
        """
        Initialize Excel writer.

        Args:
            output_dir: Directory for output files
        """
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

        # Styles
        self.header_font = Font(bold=True, color="FFFFFF")
        self.header_fill = PatternFill(
            start_color="4472C4", end_color="4472C4", fill_type="solid"
        )
        self.error_fill = PatternFill(
            start_color="FF6B6B", end_color="FF6B6B", fill_type="solid"
        )
        self.warning_fill = PatternFill(
            start_color="FFE66D", end_color="FFE66D", fill_type="solid"
        )
        self.border = Border(
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin"),
            bottom=Side(style="thin"),
        )

    def write_customers(
        self, customers: List[Dict], filename: str = "customers.xlsx"
    ) -> str:
        """
        Write customers to Excel file for Odoo import.

        Odoo Import Format:
        - name: Customer name (required)
        - vat: GSTIN
        - state_id/id: External ID of state
        - customer_rank: 1 for customers
        - company_type: 'company' or 'person'

        Args:
            customers: List of customer dictionaries
            filename: Output filename

        Returns:
            Path to created file
        """
        # Define columns in Odoo import order
        columns = [
            "name",
            "vat",
            "state_id/id",
            "customer_rank",
            "company_type",
            "street",
            "zip",
            "phone",
            "email",
            "ref",
        ]

        df = pd.DataFrame(customers)

        # Ensure all columns exist
        for col in columns:
            if col not in df.columns:
                df[col] = ""

        # Reorder columns
        df = df[columns]

        # Write to Excel with formatting
        filepath = os.path.join(self.output_dir, filename)
        self._write_formatted_excel(df, filepath, "Customers")

        logger.info(f"Written {len(customers)} customers to {filepath}")
        return filepath

    def write_products(
        self, products: List[Dict], filename: str = "products.xlsx"
    ) -> str:
        """
        Write products to Excel file for Odoo import.

        Odoo Import Format:
        - name: Product name (required)
        - default_code: Internal reference
        - type: 'consu' (consumable), 'service', or 'product' (storable)
        - l10n_in_hsn_code: HSN code for Indian GST

        Args:
            products: List of product dictionaries
            filename: Output filename

        Returns:
            Path to created file
        """
        columns = [
            "name",
            "default_code",
            "type",
            "l10n_in_hsn_code",
        ]

        df = pd.DataFrame(products)

        # Ensure all columns exist
        for col in columns:
            if col not in df.columns:
                df[col] = ""

        # Set defaults
        df["type"] = df["type"].fillna("consu")

        # Reorder columns
        df = df[columns]

        # Remove duplicates by name
        df = df.drop_duplicates(subset=["name"], keep="first")

        filepath = os.path.join(self.output_dir, filename)
        self._write_formatted_excel(df, filepath, "Products")

        logger.info(f"Written {len(df)} products to {filepath}")
        return filepath

    def write_invoices(
        self, invoices: List[Dict], filename: str = "invoices.xlsx"
    ) -> str:
        """
        Write invoices to Excel file for Odoo import.

        Odoo Import Format (flattened - one row per line item):
        - name: Invoice number
        - move_type: 'out_invoice' for sales
        - partner_id: Customer name (matched by Odoo)
        - invoice_date: YYYY-MM-DD
        - ref: Reference (Tally GUID)
        - invoice_line_ids/product_id: Product name
        - invoice_line_ids/quantity: Quantity
        - invoice_line_ids/price_unit: Unit price (before tax)
        - invoice_line_ids/tax_ids: Tax external ID(s)

        Args:
            invoices: List of flattened invoice dictionaries
            filename: Output filename

        Returns:
            Path to created file
        """
        columns = [
            "name",
            "move_type",
            "partner_id",
            "invoice_date",
            "ref",
            "invoice_line_ids/product_id",
            "invoice_line_ids/quantity",
            "invoice_line_ids/price_unit",
            "invoice_line_ids/tax_ids",
        ]

        df = pd.DataFrame(invoices)

        # Ensure all columns exist
        for col in columns:
            if col not in df.columns:
                df[col] = ""

        # Set defaults
        df["move_type"] = df["move_type"].fillna("out_invoice")

        # Reorder columns
        df = df[columns]

        filepath = os.path.join(self.output_dir, filename)
        self._write_formatted_excel(df, filepath, "Invoices")

        logger.info(f"Written {len(df)} invoice lines to {filepath}")
        return filepath

    def write_error_log(
        self, errors: List[Dict], filename: str = "error_log.xlsx"
    ) -> str:
        """
        Write validation errors to Excel file.

        Columns:
        - type: Record type (invoice, customer, product)
        - id: Record identifier
        - field: Field name with error
        - message: Error description
        - value: Value that caused error
        - severity: ERROR or WARNING

        Args:
            errors: List of error dictionaries
            filename: Output filename

        Returns:
            Path to created file
        """
        columns = ["type", "id", "field", "message", "value", "severity"]

        if not errors:
            errors = [
                {
                    "type": "info",
                    "id": "",
                    "field": "",
                    "message": "No errors found during validation",
                    "value": "",
                    "severity": "INFO",
                }
            ]

        df = pd.DataFrame(errors)

        # Ensure all columns exist
        for col in columns:
            if col not in df.columns:
                df[col] = ""

        # Reorder columns
        df = df[columns]

        filepath = os.path.join(self.output_dir, filename)

        # Write with special formatting for errors
        wb = Workbook()
        ws = wb.active
        ws.title = "Validation Errors"

        # Write headers
        for col_num, column in enumerate(columns, 1):
            cell = ws.cell(row=1, column=col_num, value=column)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.border = self.border
            cell.alignment = Alignment(horizontal="center")

        # Write data with conditional formatting
        for row_num, row_data in enumerate(df.values, 2):
            for col_num, value in enumerate(row_data, 1):
                cell = ws.cell(row=row_num, column=col_num, value=value)
                cell.border = self.border

                # Color based on severity
                severity = row_data[-1] if len(row_data) > 0 else ""
                if severity == "ERROR":
                    cell.fill = self.error_fill
                elif severity == "WARNING":
                    cell.fill = self.warning_fill

        # Adjust column widths
        self._auto_adjust_columns(ws)

        wb.save(filepath)
        logger.info(f"Written {len(df)} errors to {filepath}")
        return filepath

    def write_summary(
        self,
        stats: Dict[str, Any],
        filename: str = "migration_summary.xlsx",
    ) -> str:
        """
        Write migration summary report.

        Args:
            stats: Dictionary with migration statistics
            filename: Output filename

        Returns:
            Path to created file
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "Migration Summary"

        # Title
        ws.merge_cells("A1:D1")
        title_cell = ws["A1"]
        title_cell.value = "Tally to Odoo Migration Summary"
        title_cell.font = Font(bold=True, size=16)
        title_cell.alignment = Alignment(horizontal="center")

        # Timestamp
        ws["A3"] = "Generated at:"
        ws["B3"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Statistics
        row = 5
        ws.cell(row=row, column=1, value="Category").font = Font(bold=True)
        ws.cell(row=row, column=2, value="Count").font = Font(bold=True)
        ws.cell(row=row, column=3, value="Status").font = Font(bold=True)

        row += 1
        summary_data = [
            ("Invoices Processed", stats.get("invoices_total", 0)),
            ("Invoices Valid", stats.get("invoices_valid", 0)),
            ("Invoice Lines", stats.get("invoice_lines", 0)),
            ("Customers Extracted", stats.get("customers_total", 0)),
            ("Products Extracted", stats.get("products_total", 0)),
            ("Validation Errors", stats.get("errors", 0)),
            ("Validation Warnings", stats.get("warnings", 0)),
        ]

        for label, count in summary_data:
            ws.cell(row=row, column=1, value=label)
            ws.cell(row=row, column=2, value=count)
            status = "OK" if count == 0 or "Error" not in label else "Review"
            ws.cell(row=row, column=3, value=status)
            row += 1

        # Files generated
        row += 2
        ws.cell(row=row, column=1, value="Files Generated:").font = Font(bold=True)
        row += 1
        for file in stats.get("files_generated", []):
            ws.cell(row=row, column=1, value=f"- {file}")
            row += 1

        self._auto_adjust_columns(ws)

        filepath = os.path.join(self.output_dir, filename)
        wb.save(filepath)
        logger.info(f"Written summary to {filepath}")
        return filepath

    def _write_formatted_excel(
        self, df: pd.DataFrame, filepath: str, sheet_name: str
    ) -> None:
        """
        Write DataFrame to Excel with formatting.

        Args:
            df: DataFrame to write
            filepath: Output file path
            sheet_name: Name of the worksheet
        """
        wb = Workbook()
        ws = wb.active
        ws.title = sheet_name

        # Write DataFrame to sheet
        for row_num, row in enumerate(dataframe_to_rows(df, index=False, header=True)):
            for col_num, value in enumerate(row, 1):
                cell = ws.cell(row=row_num + 1, column=col_num, value=value)

                # Header formatting
                if row_num == 0:
                    cell.font = self.header_font
                    cell.fill = self.header_fill
                    cell.alignment = Alignment(horizontal="center")

                cell.border = self.border

        # Auto-adjust column widths
        self._auto_adjust_columns(ws)

        # Freeze header row
        ws.freeze_panes = "A2"

        wb.save(filepath)

    def _auto_adjust_columns(self, ws) -> None:
        """
        Auto-adjust column widths based on content.

        Args:
            ws: Worksheet object
        """
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter

            for cell in column:
                try:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
                except (TypeError, AttributeError):
                    pass

            # Set width with some padding, max 50
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width


class OdooImportTemplate:
    """Generate Odoo import template files with instructions."""

    @staticmethod
    def create_import_instructions() -> str:
        """
        Create import instructions text.

        Returns:
            Instructions string
        """
        instructions = """
# Odoo 17 Import Instructions

## Prerequisites
1. Indian GST localization (l10n_in) must be installed
2. GST tax rates (0%, 5%, 12%, 18%, 28%) must be configured
3. User must have import permissions

## Import Order (IMPORTANT!)
Import files in this exact order:
1. customers.xlsx
2. products.xlsx
3. invoices.xlsx

## Step-by-Step Import Process

### 1. Import Customers (customers.xlsx)
1. Go to Contacts > Import Records (or use gear icon)
2. Upload customers.xlsx
3. Map columns:
   - name → Name
   - vat → Tax ID (GSTIN)
   - state_id/id → State (External ID)
   - customer_rank → Customer Rank
   - company_type → Company Type
4. Click "Test Import" to validate
5. Click "Import" to proceed

### 2. Import Products (products.xlsx)
1. Go to Inventory > Products > Import Records
2. Upload products.xlsx
3. Map columns:
   - name → Name
   - default_code → Internal Reference
   - type → Product Type
   - l10n_in_hsn_code → HSN/SAC Code
4. Click "Test Import" to validate
5. Click "Import" to proceed

### 3. Import Invoices (invoices.xlsx)
1. Go to Invoicing > Customers > Invoices
2. Click gear icon > Import Records
3. Upload invoices.xlsx
4. Map columns:
   - name → Number
   - move_type → Type (should auto-detect 'out_invoice')
   - partner_id → Customer
   - invoice_date → Invoice Date
   - ref → Reference
   - invoice_line_ids/product_id → Invoice Lines/Product
   - invoice_line_ids/quantity → Invoice Lines/Quantity
   - invoice_line_ids/price_unit → Invoice Lines/Unit Price
   - invoice_line_ids/tax_ids → Invoice Lines/Taxes
5. IMPORTANT: Check "Create new records" for related records
6. Click "Test Import" to validate
7. Click "Import" to proceed

## Post-Import Steps
1. Review imported invoices in Invoicing > Customers > Invoices
2. Validate tax calculations
3. Post invoices if ready (or leave as draft for review)
4. Check GST reports for accuracy

## Troubleshooting

### "External ID not found"
- Ensure l10n_in module is installed
- Check that state_id uses correct format: base.state_in_XX
- For taxes, use format: l10n_in.tax_sale_igst_18

### "Customer not found"
- Import customers.xlsx before invoices.xlsx
- Check customer names match exactly (case-sensitive)

### "Product not found"
- Import products.xlsx before invoices.xlsx
- Check product names match exactly

### "Tax not found"
- Ensure l10n_in module is installed
- Check tax external IDs are valid
- Common tax IDs:
  - IGST 18%: l10n_in.tax_sale_igst_18
  - CGST 9%: l10n_in.tax_sale_cgst_9
  - SGST 9%: l10n_in.tax_sale_sgst_9

## Notes
- Invoices are created in DRAFT state by default
- Review error_log.xlsx for validation issues
- Tally GUIDs are stored in Reference field for traceability
"""
        return instructions


if __name__ == "__main__":
    # Test Excel writer
    logging.basicConfig(level=logging.DEBUG)

    writer = ExcelWriter("test_output")

    # Test customers
    test_customers = [
        {
            "name": "Test Customer",
            "vat": "27AABCU9603R1ZM",
            "state_id/id": "base.state_in_mh",
            "customer_rank": 1,
            "company_type": "company",
        }
    ]
    writer.write_customers(test_customers)

    # Test products
    test_products = [
        {
            "name": "Test Product",
            "default_code": "PROD001",
            "type": "consu",
            "l10n_in_hsn_code": "84719000",
        }
    ]
    writer.write_products(test_products)

    # Test invoices
    test_invoices = [
        {
            "name": "INV/001",
            "move_type": "out_invoice",
            "partner_id": "Test Customer",
            "invoice_date": "2024-04-15",
            "ref": "guid-123",
            "invoice_line_ids/product_id": "Test Product",
            "invoice_line_ids/quantity": 10,
            "invoice_line_ids/price_unit": 100,
            "invoice_line_ids/tax_ids": "l10n_in.tax_sale_cgst_9,l10n_in.tax_sale_sgst_9",
        }
    ]
    writer.write_invoices(test_invoices)

    # Test errors
    test_errors = [
        {
            "type": "invoice",
            "id": "INV/001",
            "field": "hsn_code",
            "message": "Missing HSN code",
            "value": "",
            "severity": "WARNING",
        }
    ]
    writer.write_error_log(test_errors)

    print("Test files created in test_output/")
