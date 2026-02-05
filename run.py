#!/usr/bin/env python3
"""
Main entry point for Tally to Odoo migration.
Extracts sales invoices from Tally and generates Odoo-importable Excel files.

Usage:
    python run.py [--from-date DD-MM-YYYY] [--to-date DD-MM-YYYY] [--output-dir DIR]

Environment Variables:
    TALLY_HOST: Tally server hostname (default: localhost)
    TALLY_PORT: Tally server port (default: 9000)
    FROM_DATE: Start date (default: 01-04-2024)
    TO_DATE: End date (default: 31-03-2025)
    COMPANY_STATE_CODE: Company's GST state code (default: 27 for Maharashtra)
    OUTPUT_DIR: Output directory (default: output)
"""
import argparse
import logging
import os
import sys
from datetime import datetime
from typing import Dict, List, Any

from config import (
    FROM_DATE,
    TO_DATE,
    COMPANY_STATE_CODE,
    OUTPUT_DIR,
    LOG_LEVEL,
)
from tally_client import TallyClient
from parser import TallyParser
from transformer import TallyToOdooTransformer
from excel_writer import ExcelWriter, OdooImportTemplate


def setup_logging(level: str = LOG_LEVEL) -> logging.Logger:
    """Configure logging for the application."""
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(
                os.path.join(OUTPUT_DIR, "migration.log"), mode="w"
            ),
        ],
    )
    return logging.getLogger(__name__)


def parse_arguments() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Tally to Odoo Migration Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    parser.add_argument(
        "--from-date",
        default=FROM_DATE,
        help=f"Start date (DD-MM-YYYY). Default: {FROM_DATE}",
    )
    parser.add_argument(
        "--to-date",
        default=TO_DATE,
        help=f"End date (DD-MM-YYYY). Default: {TO_DATE}",
    )
    parser.add_argument(
        "--output-dir",
        default=OUTPUT_DIR,
        help=f"Output directory. Default: {OUTPUT_DIR}",
    )
    parser.add_argument(
        "--company-state",
        default=COMPANY_STATE_CODE,
        help=f"Company GST state code (2 digits). Default: {COMPANY_STATE_CODE}",
    )
    parser.add_argument(
        "--company",
        default=None,
        help="Tally company name to export. If not specified, uses current active company.",
    )
    parser.add_argument(
        "--list-companies",
        action="store_true",
        help="List all companies in Tally and exit",
    )
    parser.add_argument(
        "--tally-url",
        default=None,
        help="Tally URL (http://host:port). Default from config.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run with demo data (no Tally connection required)",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose (DEBUG) logging",
    )

    return parser.parse_args()


def get_demo_data() -> List[Dict]:
    """Return demo voucher data for testing without Tally."""
    return [
        {
            "guid": "demo-guid-001",
            "voucher_number": "INV/2024/001",
            "date": "20240415",
            "voucher_type": "Sales",
            "party_name": "ABC Enterprises Pvt Ltd",
            "party_gstin": "27AABCU9603R1ZM",
            "place_of_supply": "Maharashtra",
            "gst_registration_type": "Regular",
            "is_cancelled": False,
            "is_optional": False,
            "total_amount": 11800,
            "line_items": [
                {
                    "stock_item_name": "Computer Hardware Parts",
                    "quantity": 10,
                    "rate": 1000,
                    "amount": 10000,
                    "discount": 0,
                    "hsn_code": "84719000",
                    "gst_rate": 18,
                    "cgst_rate": 9,
                    "sgst_rate": 9,
                    "igst_rate": 0,
                    "taxability": "Taxable",
                },
                {
                    "stock_item_name": "Software License",
                    "quantity": 1,
                    "rate": 1800,
                    "amount": 1800,
                    "discount": 0,
                    "hsn_code": "99831",
                    "gst_rate": 18,
                    "cgst_rate": 9,
                    "sgst_rate": 9,
                    "igst_rate": 0,
                    "taxability": "Taxable",
                },
            ],
            "ledger_entries": [],
        },
        {
            "guid": "demo-guid-002",
            "voucher_number": "INV/2024/002",
            "date": "20240420",
            "voucher_type": "Sales",
            "party_name": "XYZ Trading Co",
            "party_gstin": "29AAECX1234F1ZY",  # Karnataka
            "place_of_supply": "Karnataka",
            "gst_registration_type": "Regular",
            "is_cancelled": False,
            "is_optional": False,
            "total_amount": 5900,
            "line_items": [
                {
                    "stock_item_name": "Electronic Components",
                    "quantity": 50,
                    "rate": 100,
                    "amount": 5000,
                    "discount": 0,
                    "hsn_code": "85423900",
                    "gst_rate": 18,
                    "cgst_rate": 0,
                    "sgst_rate": 0,
                    "igst_rate": 18,  # IGST for inter-state
                    "taxability": "Taxable",
                },
            ],
            "ledger_entries": [],
        },
        {
            "guid": "demo-guid-003",
            "voucher_number": "INV/2024/003",
            "date": "20240425",
            "voucher_type": "Sales",
            "party_name": "Local Hardware Shop",
            "party_gstin": "",  # Unregistered
            "place_of_supply": "Maharashtra",
            "gst_registration_type": "Unregistered",
            "is_cancelled": False,
            "is_optional": False,
            "total_amount": 1180,
            "line_items": [
                {
                    "stock_item_name": "Cables and Connectors",
                    "quantity": 10,
                    "rate": 100,
                    "amount": 1000,
                    "discount": 0,
                    "hsn_code": "85444200",
                    "gst_rate": 18,
                    "cgst_rate": 9,
                    "sgst_rate": 9,
                    "igst_rate": 0,
                    "taxability": "Taxable",
                },
            ],
            "ledger_entries": [],
        },
    ]


def list_tally_companies(tally_url: str = None) -> list:
    """
    List all companies available in Tally.

    Args:
        tally_url: Optional Tally URL override

    Returns:
        List of company names
    """
    logger = logging.getLogger(__name__)
    client = TallyClient(url=tally_url) if tally_url else TallyClient()

    logger.info("Connecting to Tally...")
    if not client.test_connection():
        logger.error("Failed to connect to Tally")
        return []

    companies = client.get_company_list()
    active = client.get_active_company()

    print("\n" + "=" * 60)
    print("  COMPANIES IN TALLY")
    print("=" * 60)

    if companies:
        for i, company in enumerate(companies, 1):
            marker = " (ACTIVE)" if company == active else ""
            print(f"  {i}. {company}{marker}")
    else:
        print("  No companies found or unable to retrieve list.")
        if active:
            print(f"  Active company: {active}")

    print("=" * 60)
    print("\nTo export a specific company, use:")
    print(f'  python run.py --company "Company Name Here"')
    print("=" * 60 + "\n")

    return companies


def run_migration(
    from_date: str,
    to_date: str,
    output_dir: str,
    company_state: str,
    tally_url: str = None,
    use_demo: bool = False,
    company_name: str = None,
) -> Dict[str, Any]:
    """
    Run the complete migration process.

    Args:
        from_date: Start date (DD-MM-YYYY)
        to_date: End date (DD-MM-YYYY)
        output_dir: Output directory
        company_state: Company GST state code
        tally_url: Optional Tally URL override
        use_demo: Use demo data instead of Tally
        company_name: Tally company name to export (None = current company)

    Returns:
        Dictionary with migration statistics
    """
    logger = logging.getLogger(__name__)
    os.makedirs(output_dir, exist_ok=True)

    stats = {
        "invoices_total": 0,
        "invoices_valid": 0,
        "invoice_lines": 0,
        "customers_total": 0,
        "products_total": 0,
        "errors": 0,
        "warnings": 0,
        "files_generated": [],
    }

    # Initialize components
    parser = TallyParser()
    transformer = TallyToOdooTransformer(company_state_code=company_state)
    writer = ExcelWriter(output_dir)

    # Step 1: Fetch data from Tally (or use demo)
    logger.info("=" * 60)
    logger.info("TALLY TO ODOO MIGRATION")
    logger.info("=" * 60)
    logger.info(f"Date Range: {from_date} to {to_date}")
    logger.info(f"Company State: {company_state}")
    logger.info(f"Tally Company: {company_name or 'Current Active Company'}")
    logger.info(f"Output Directory: {output_dir}")
    logger.info("=" * 60)

    if use_demo:
        logger.info("Using DEMO data (no Tally connection)")
        vouchers = get_demo_data()
    else:
        # Connect to Tally
        client = TallyClient(url=tally_url) if tally_url else TallyClient()

        logger.info("Testing Tally connection...")
        if not client.test_connection():
            logger.error("Failed to connect to Tally. Please ensure:")
            logger.error("  1. Tally is running")
            logger.error("  2. A company is loaded")
            logger.error("  3. XML API is enabled (Gateway of Tally > Configure)")
            logger.error("You can also run with --demo flag for testing")
            return stats

        logger.info("Connection successful!")

        # Show available companies
        companies = client.get_company_list()
        if companies:
            logger.info(f"Current company: {companies[0]}")
            if not company_name:
                company_name = companies[0]

        # Fetch sales invoices using Day Book report
        logger.info(f"Fetching sales invoices from Tally...")
        logger.info(f"Date range: {from_date} to {to_date}")
        xml_response = client.get_sales_invoices_detailed(from_date, to_date, company_name)

        if not xml_response:
            logger.error("No response from Tally")
            return stats

        # Parse XML
        logger.info("Parsing Tally response...")
        vouchers = parser.parse_vouchers(xml_response)

    if not vouchers:
        logger.warning("No vouchers found in the specified date range")
        # Write empty files with headers
        writer.write_customers([])
        writer.write_products([])
        writer.write_invoices([])
        return stats

    stats["invoices_total"] = len(vouchers)
    logger.info(f"Found {len(vouchers)} vouchers")

    # Step 2: Transform data
    logger.info("Transforming data to Odoo format...")

    # Transform invoices (also extracts products and validates)
    invoices, invoice_errors, unique_products = transformer.transform_invoices(vouchers)

    # Get flattened invoice lines for import
    all_lines = []
    for voucher in vouchers:
        for item in voucher.get("line_items", []):
            all_lines.append({
                "invoice_id": voucher.get("voucher_number", ""),
                "product_id": item.get("stock_item_name", ""),
                "quantity": item.get("quantity", 1),
                "rate": item.get("rate", 0),
                "amount": item.get("amount", 0),
            })

    flattened_invoices = transformer.get_flattened_invoices(invoices, [
        {
            "invoice_id": inv.get("name", ""),
            "product_id": line.get("product_id", ""),
            "quantity": line.get("quantity", 1),
            "price_unit": line.get("price_unit", 0),
            "tax_ids": line.get("tax_ids", ""),
        }
        for inv, lines in zip(invoices, [
            [l for l in all_lines if l["invoice_id"] == i.get("name")]
            for i in invoices
        ])
        for line in lines
    ]) if invoices else []

    # Re-transform to get proper flattened format
    flattened_invoices = []
    for voucher in vouchers:
        if voucher.get("is_cancelled") or voucher.get("is_optional"):
            continue
        if voucher.get("total_amount", 0) == 0:
            continue

        party_gstin = voucher.get("party_gstin", "")
        from validators import GSTINValidator
        customer_state = GSTINValidator.extract_state_code(party_gstin)
        is_inter_state = customer_state and customer_state != company_state

        from config import get_odoo_date_format
        invoice_date = get_odoo_date_format(voucher.get("date", ""))

        for item in voucher.get("line_items", []):
            # Determine tax IDs
            gst_rate = item.get("gst_rate", 0)
            if gst_rate == 0:
                igst = item.get("igst_rate", 0)
                cgst = item.get("cgst_rate", 0)
                sgst = item.get("sgst_rate", 0)
                gst_rate = igst if igst > 0 else (cgst + sgst)

            tax_ids = transformer._get_tax_ids(gst_rate, is_inter_state)

            flattened_invoices.append({
                "name": voucher.get("voucher_number", ""),
                "move_type": "out_invoice",
                "partner_id": voucher.get("party_name", ""),
                "invoice_date": invoice_date,
                "ref": voucher.get("guid", ""),
                "invoice_line_ids/product_id": item.get("stock_item_name", ""),
                "invoice_line_ids/quantity": item.get("quantity", 1),
                "invoice_line_ids/price_unit": item.get("rate", 0) or (
                    item.get("amount", 0) / item.get("quantity", 1)
                    if item.get("quantity", 1) > 0 else 0
                ),
                "invoice_line_ids/tax_ids": tax_ids,
            })

    stats["invoices_valid"] = len(invoices)
    stats["invoice_lines"] = len(flattened_invoices)

    # Extract unique customers from invoices
    customers = transformer.extract_customers_from_invoices(vouchers)
    stats["customers_total"] = len(customers)

    # Extract unique products from invoices
    products = transformer.extract_products_from_invoices(vouchers)
    stats["products_total"] = len(products)

    # Collect all errors
    all_errors = invoice_errors
    stats["errors"] = sum(1 for e in all_errors if e.get("severity") == "ERROR")
    stats["warnings"] = sum(1 for e in all_errors if e.get("severity") == "WARNING")

    # Step 3: Write Excel files
    logger.info("Generating Excel files...")

    # Customers
    customers_file = writer.write_customers(customers)
    stats["files_generated"].append(os.path.basename(customers_file))

    # Products
    products_file = writer.write_products(products)
    stats["files_generated"].append(os.path.basename(products_file))

    # Invoices
    invoices_file = writer.write_invoices(flattened_invoices)
    stats["files_generated"].append(os.path.basename(invoices_file))

    # Error log
    errors_file = writer.write_error_log(all_errors)
    stats["files_generated"].append(os.path.basename(errors_file))

    # Summary
    summary_file = writer.write_summary(stats)
    stats["files_generated"].append(os.path.basename(summary_file))

    # Write import instructions
    instructions_path = os.path.join(output_dir, "IMPORT_INSTRUCTIONS.md")
    with open(instructions_path, "w") as f:
        f.write(OdooImportTemplate.create_import_instructions())
    stats["files_generated"].append("IMPORT_INSTRUCTIONS.md")

    # Print summary
    logger.info("=" * 60)
    logger.info("MIGRATION COMPLETE")
    logger.info("=" * 60)
    logger.info(f"Invoices processed: {stats['invoices_total']}")
    logger.info(f"Invoices valid: {stats['invoices_valid']}")
    logger.info(f"Invoice lines: {stats['invoice_lines']}")
    logger.info(f"Customers extracted: {stats['customers_total']}")
    logger.info(f"Products extracted: {stats['products_total']}")
    logger.info(f"Validation errors: {stats['errors']}")
    logger.info(f"Validation warnings: {stats['warnings']}")
    logger.info("-" * 60)
    logger.info("Files generated:")
    for f in stats["files_generated"]:
        logger.info(f"  - {output_dir}/{f}")
    logger.info("=" * 60)
    logger.info("Next steps:")
    logger.info("  1. Review error_log.xlsx for any issues")
    logger.info("  2. Import files into Odoo in this order:")
    logger.info("     - customers.xlsx")
    logger.info("     - products.xlsx")
    logger.info("     - invoices.xlsx")
    logger.info("  3. See IMPORT_INSTRUCTIONS.md for detailed steps")
    logger.info("=" * 60)

    return stats


def main():
    """Main entry point."""
    args = parse_arguments()

    # Ensure output directory exists before setting up logging
    os.makedirs(args.output_dir, exist_ok=True)

    # Setup logging
    log_level = "DEBUG" if args.verbose else LOG_LEVEL
    logger = setup_logging(log_level)

    # Handle --list-companies option
    if args.list_companies:
        list_tally_companies(args.tally_url)
        sys.exit(0)

    try:
        stats = run_migration(
            from_date=args.from_date,
            to_date=args.to_date,
            output_dir=args.output_dir,
            company_state=args.company_state,
            tally_url=args.tally_url,
            use_demo=args.demo,
            company_name=args.company,
        )

        # Exit with error code if there were validation errors
        if stats["errors"] > 0:
            logger.warning(
                f"Migration completed with {stats['errors']} errors. "
                "Please review error_log.xlsx"
            )
            sys.exit(1)

    except KeyboardInterrupt:
        logger.info("Migration interrupted by user")
        sys.exit(130)
    except Exception as e:
        logger.exception(f"Migration failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
