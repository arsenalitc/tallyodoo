"""
Data transformer for Tally to Odoo format conversion.
Transforms parsed Tally data into Odoo-importable format.
"""
import logging
from typing import Any, Dict, List, Optional, Set, Tuple
from config import (
    COMPANY_STATE_CODE,
    GST_TAX_MAP,
    ODOO_STATE_MAP,
    STATE_CODE_MAP,
    get_odoo_date_format,
)
from validators import (
    GSTINValidator,
    HSNValidator,
    InvoiceValidator,
    CustomerValidator,
    ProductValidator,
    ValidationResult,
)

logger = logging.getLogger(__name__)


class TallyToOdooTransformer:
    """Transform Tally data to Odoo import format."""

    def __init__(self, company_state_code: str = COMPANY_STATE_CODE):
        """
        Initialize transformer.

        Args:
            company_state_code: 2-digit GST state code of the company
        """
        self.company_state_code = company_state_code
        self.invoice_validator = InvoiceValidator(company_state_code)
        self.seen_guids: Set[str] = set()  # For deduplication
        self.validation_errors: List[Dict] = []

    def transform_customers(
        self, tally_ledgers: List[Dict]
    ) -> Tuple[List[Dict], List[Dict]]:
        """
        Transform Tally ledgers to Odoo customer format.

        Args:
            tally_ledgers: List of parsed Tally ledger dictionaries

        Returns:
            Tuple of (transformed customers, validation errors)
        """
        customers = []
        errors = []

        for ledger in tally_ledgers:
            # Validate
            result = CustomerValidator.validate_customer(ledger)
            if result.errors:
                errors.extend(
                    [
                        {
                            "type": e.record_type,
                            "id": e.record_id,
                            "field": e.field_name,
                            "message": e.error_message,
                            "value": e.value,
                            "severity": e.severity,
                        }
                        for e in result.errors
                    ]
                )

            # Skip if fatal errors
            if not result.is_valid:
                continue

            # Transform
            customer = self._transform_customer(ledger)
            if customer:
                customers.append(customer)

        logger.info(f"Transformed {len(customers)} customers")
        return customers, errors

    def _transform_customer(self, ledger: Dict) -> Optional[Dict]:
        """
        Transform a single customer.

        Args:
            ledger: Tally ledger dictionary

        Returns:
            Odoo customer dictionary
        """
        try:
            gstin = ledger.get("gstin", "").upper().strip()
            state_code = GSTINValidator.extract_state_code(gstin)

            # Determine state from GSTIN or state name
            state_id = ""
            if state_code:
                state_id = ODOO_STATE_MAP.get(state_code, "")
            elif ledger.get("state_name"):
                # Try to match state name
                state_name = ledger.get("state_name", "").lower()
                for code, name in STATE_CODE_MAP.items():
                    if name.lower() in state_name or state_name in name.lower():
                        state_id = ODOO_STATE_MAP.get(code, "")
                        break

            # Determine company type
            gst_type = ledger.get("gst_registration_type", "")
            company_type = "company" if gstin else "person"
            if "proprietor" in gst_type.lower():
                company_type = "person"

            customer = {
                "name": ledger.get("name", ""),
                "vat": gstin if gstin else "",  # GSTIN goes to VAT field
                "state_id/id": state_id,
                "customer_rank": 1,
                "company_type": company_type,
                "street": ledger.get("address", ""),
                "zip": ledger.get("pincode", ""),
                "phone": ledger.get("phone", ""),
                "email": ledger.get("email", ""),
                "ref": ledger.get("guid", ""),  # Tally GUID as reference
            }

            return customer

        except Exception as e:
            logger.error(f"Error transforming customer {ledger.get('name')}: {e}")
            return None

    def transform_products(
        self, tally_items: List[Dict]
    ) -> Tuple[List[Dict], List[Dict]]:
        """
        Transform Tally stock items to Odoo product format.

        Args:
            tally_items: List of parsed Tally stock item dictionaries

        Returns:
            Tuple of (transformed products, validation errors)
        """
        products = []
        errors = []

        for item in tally_items:
            # Validate
            result = ProductValidator.validate_product(item)
            if result.errors:
                errors.extend(
                    [
                        {
                            "type": e.record_type,
                            "id": e.record_id,
                            "field": e.field_name,
                            "message": e.error_message,
                            "value": e.value,
                            "severity": e.severity,
                        }
                        for e in result.errors
                    ]
                )

            # Transform (include even with warnings)
            product = self._transform_product(item)
            if product:
                products.append(product)

        logger.info(f"Transformed {len(products)} products")
        return products, errors

    def _transform_product(self, item: Dict) -> Optional[Dict]:
        """
        Transform a single product.

        Args:
            item: Tally stock item dictionary

        Returns:
            Odoo product dictionary
        """
        try:
            hsn_code = HSNValidator.clean(item.get("hsn_code", ""))

            product = {
                "name": item.get("name", ""),
                "default_code": item.get("guid", "")[:20] if item.get("guid") else "",
                "type": "consu",  # consumable by default for migration
                "l10n_in_hsn_code": hsn_code,
                # Additional fields that might be useful
                "uom_id/id": self._map_unit(item.get("base_unit", "")),
                "detailed_type": "consu",
            }

            return product

        except Exception as e:
            logger.error(f"Error transforming product {item.get('name')}: {e}")
            return None

    def _map_unit(self, tally_unit: str) -> str:
        """
        Map Tally unit to Odoo unit external ID.

        Args:
            tally_unit: Tally unit name

        Returns:
            Odoo unit external ID
        """
        unit_map = {
            "nos": "uom.product_uom_unit",
            "nos.": "uom.product_uom_unit",
            "pcs": "uom.product_uom_unit",
            "pc": "uom.product_uom_unit",
            "ea": "uom.product_uom_unit",
            "kg": "uom.product_uom_kgm",
            "kgs": "uom.product_uom_kgm",
            "gm": "uom.product_uom_gram",
            "gms": "uom.product_uom_gram",
            "ltr": "uom.product_uom_litre",
            "ltrs": "uom.product_uom_litre",
            "mtr": "uom.product_uom_meter",
            "mtrs": "uom.product_uom_meter",
            "dozen": "uom.product_uom_dozen",
            "doz": "uom.product_uom_dozen",
        }

        tally_unit_lower = (tally_unit or "").lower().strip()
        return unit_map.get(tally_unit_lower, "uom.product_uom_unit")

    def transform_invoices(
        self, tally_vouchers: List[Dict]
    ) -> Tuple[List[Dict], List[Dict], Dict[str, Dict]]:
        """
        Transform Tally sales vouchers to Odoo invoice format.

        Args:
            tally_vouchers: List of parsed Tally voucher dictionaries

        Returns:
            Tuple of (invoice headers, invoice lines, unique products dict)
        """
        invoices = []
        all_lines = []
        errors = []
        unique_products: Dict[str, Dict] = {}
        unique_customers: Dict[str, Dict] = {}

        for voucher in tally_vouchers:
            # Skip cancelled or optional
            if voucher.get("is_cancelled") or voucher.get("is_optional"):
                logger.debug(f"Skipping cancelled/optional voucher: {voucher.get('voucher_number')}")
                continue

            # Deduplicate by GUID
            guid = voucher.get("guid", "")
            if guid in self.seen_guids:
                logger.debug(f"Skipping duplicate voucher: {voucher.get('voucher_number')}")
                continue
            if guid:
                self.seen_guids.add(guid)

            # Validate
            result = self.invoice_validator.validate_invoice(voucher)
            if result.errors:
                errors.extend(
                    [
                        {
                            "type": e.record_type,
                            "id": voucher.get("voucher_number", e.record_id),
                            "field": e.field_name,
                            "message": e.error_message,
                            "value": e.value,
                            "severity": e.severity,
                        }
                        for e in result.errors
                    ]
                )

            # Skip zero-amount invoices
            if voucher.get("total_amount", 0) == 0:
                continue

            # Transform invoice and lines
            invoice, lines, products = self._transform_invoice(voucher)
            if invoice:
                invoices.append(invoice)
                all_lines.extend(lines)

                # Collect unique products
                for product in products:
                    product_name = product.get("name")
                    if product_name and product_name not in unique_products:
                        unique_products[product_name] = product

                # Collect unique customers
                customer_name = voucher.get("party_name")
                if customer_name and customer_name not in unique_customers:
                    unique_customers[customer_name] = {
                        "name": customer_name,
                        "gstin": voucher.get("party_gstin", ""),
                        "place_of_supply": voucher.get("place_of_supply", ""),
                    }

        logger.info(
            f"Transformed {len(invoices)} invoices with {len(all_lines)} lines"
        )
        self.validation_errors = errors
        return invoices, errors, unique_products

    def _transform_invoice(
        self, voucher: Dict
    ) -> Tuple[Optional[Dict], List[Dict], List[Dict]]:
        """
        Transform a single invoice.

        Args:
            voucher: Tally voucher dictionary

        Returns:
            Tuple of (invoice header dict, list of line dicts, list of product dicts)
        """
        try:
            invoice_date = get_odoo_date_format(voucher.get("date", ""))

            # Determine if inter-state (IGST) or intra-state (CGST+SGST)
            party_gstin = voucher.get("party_gstin", "")
            customer_state = GSTINValidator.extract_state_code(party_gstin)
            is_inter_state = (
                customer_state and customer_state != self.company_state_code
            )

            invoice = {
                "name": voucher.get("voucher_number", ""),
                "move_type": "out_invoice",  # Sales invoice
                "partner_id": voucher.get("party_name", ""),  # Will be matched by name
                "invoice_date": invoice_date,
                "ref": voucher.get("guid", ""),  # Tally GUID for reference
            }

            lines = []
            products = []

            for idx, item in enumerate(voucher.get("line_items", [])):
                line, product = self._transform_invoice_line(
                    item, voucher.get("voucher_number", ""), idx, is_inter_state
                )
                if line:
                    lines.append(line)
                if product:
                    products.append(product)

            return invoice, lines, products

        except Exception as e:
            logger.error(
                f"Error transforming invoice {voucher.get('voucher_number')}: {e}"
            )
            return None, [], []

    def _transform_invoice_line(
        self, item: Dict, invoice_number: str, idx: int, is_inter_state: bool
    ) -> Tuple[Optional[Dict], Optional[Dict]]:
        """
        Transform a single invoice line.

        Args:
            item: Line item dictionary
            invoice_number: Parent invoice number
            idx: Line index
            is_inter_state: Whether this is inter-state supply

        Returns:
            Tuple of (line dict, product dict)
        """
        try:
            # Get GST rate
            gst_rate = item.get("gst_rate", 0)
            if gst_rate == 0:
                # Try to calculate from IGST or CGST+SGST
                igst = item.get("igst_rate", 0)
                cgst = item.get("cgst_rate", 0)
                sgst = item.get("sgst_rate", 0)
                gst_rate = igst if igst > 0 else (cgst + sgst)

            # Map to Odoo tax
            tax_ids = self._get_tax_ids(gst_rate, is_inter_state)

            line = {
                "invoice_id": invoice_number,  # Reference to header
                "product_id": item.get("stock_item_name", ""),
                "quantity": item.get("quantity", 1),
                "price_unit": item.get("rate", 0) or (
                    item.get("amount", 0) / item.get("quantity", 1)
                    if item.get("quantity", 1) > 0
                    else 0
                ),
                "tax_ids": tax_ids,
            }

            # Product info for products.xlsx
            product = {
                "name": item.get("stock_item_name", ""),
                "l10n_in_hsn_code": HSNValidator.clean(item.get("hsn_code", "")),
            }

            return line, product

        except Exception as e:
            logger.error(
                f"Error transforming line {idx} of invoice {invoice_number}: {e}"
            )
            return None, None

    def _get_tax_ids(self, gst_rate: float, is_inter_state: bool) -> str:
        """
        Get Odoo tax external IDs based on GST rate and supply type.

        Args:
            gst_rate: GST rate percentage
            is_inter_state: Whether inter-state supply

        Returns:
            Tax external ID(s) string
        """
        # Round to nearest standard rate
        gst_rate = round(gst_rate)
        if gst_rate not in GST_TAX_MAP:
            # Find closest rate
            rates = list(GST_TAX_MAP.keys())
            gst_rate = min(rates, key=lambda x: abs(x - gst_rate))

        taxes = GST_TAX_MAP.get(gst_rate, GST_TAX_MAP[18])  # Default to 18%

        if is_inter_state:
            return taxes["igst"]
        else:
            # For intra-state, combine CGST + SGST
            return f"{taxes['cgst']},{taxes['sgst']}"

    def get_flattened_invoices(
        self, invoices: List[Dict], all_lines: List[Dict]
    ) -> List[Dict]:
        """
        Create flattened invoice format for Odoo import.
        Each row contains invoice header + one line item.

        Args:
            invoices: List of invoice header dicts
            all_lines: List of all line dicts

        Returns:
            List of flattened invoice rows
        """
        # Group lines by invoice
        invoice_map = {inv["name"]: inv for inv in invoices}
        lines_by_invoice: Dict[str, List[Dict]] = {}

        for line in all_lines:
            inv_id = line.get("invoice_id", "")
            if inv_id not in lines_by_invoice:
                lines_by_invoice[inv_id] = []
            lines_by_invoice[inv_id].append(line)

        # Flatten
        flattened = []
        for inv_name, lines in lines_by_invoice.items():
            inv = invoice_map.get(inv_name, {})

            for line in lines:
                row = {
                    "name": inv.get("name", ""),
                    "move_type": inv.get("move_type", "out_invoice"),
                    "partner_id": inv.get("partner_id", ""),
                    "invoice_date": inv.get("invoice_date", ""),
                    "ref": inv.get("ref", ""),
                    "invoice_line_ids/product_id": line.get("product_id", ""),
                    "invoice_line_ids/quantity": line.get("quantity", 1),
                    "invoice_line_ids/price_unit": line.get("price_unit", 0),
                    "invoice_line_ids/tax_ids": line.get("tax_ids", ""),
                }
                flattened.append(row)

        return flattened

    def extract_customers_from_invoices(
        self, tally_vouchers: List[Dict]
    ) -> List[Dict]:
        """
        Extract unique customers from invoices.

        Args:
            tally_vouchers: List of parsed Tally vouchers

        Returns:
            List of unique customer dicts
        """
        customers: Dict[str, Dict] = {}

        for voucher in tally_vouchers:
            party_name = voucher.get("party_name", "")
            if not party_name or party_name in customers:
                continue

            gstin = voucher.get("party_gstin", "").upper().strip()
            state_code = GSTINValidator.extract_state_code(gstin)

            customers[party_name] = {
                "name": party_name,
                "vat": gstin,
                "state_id/id": ODOO_STATE_MAP.get(state_code, "") if state_code else "",
                "customer_rank": 1,
                "company_type": "company" if gstin else "person",
            }

        return list(customers.values())

    def extract_products_from_invoices(
        self, tally_vouchers: List[Dict]
    ) -> List[Dict]:
        """
        Extract unique products from invoices.

        Args:
            tally_vouchers: List of parsed Tally vouchers

        Returns:
            List of unique product dicts
        """
        products: Dict[str, Dict] = {}

        for voucher in tally_vouchers:
            for item in voucher.get("line_items", []):
                product_name = item.get("stock_item_name", "")
                if not product_name or product_name in products:
                    continue

                products[product_name] = {
                    "name": product_name,
                    "default_code": "",
                    "type": "consu",
                    "l10n_in_hsn_code": HSNValidator.clean(item.get("hsn_code", "")),
                }

        return list(products.values())


if __name__ == "__main__":
    # Test transformer
    logging.basicConfig(level=logging.DEBUG)

    transformer = TallyToOdooTransformer(company_state_code="27")

    # Test customer transformation
    test_ledgers = [
        {
            "name": "Test Customer",
            "guid": "cust-123",
            "gstin": "27AABCU9603R1ZM",
            "state_name": "Maharashtra",
            "address": "123 Test Street",
            "phone": "9876543210",
        }
    ]

    customers, errors = transformer.transform_customers(test_ledgers)
    print("Transformed customers:", customers)

    # Test invoice transformation
    test_vouchers = [
        {
            "guid": "inv-123",
            "voucher_number": "INV/001",
            "date": "20240415",
            "party_name": "Test Customer",
            "party_gstin": "27AABCU9603R1ZM",
            "total_amount": 1000,
            "line_items": [
                {
                    "stock_item_name": "Test Product",
                    "quantity": 10,
                    "rate": 100,
                    "amount": 1000,
                    "hsn_code": "84719000",
                    "gst_rate": 18,
                    "cgst_rate": 9,
                    "sgst_rate": 9,
                    "igst_rate": 0,
                }
            ],
        }
    ]

    invoices, errors, products = transformer.transform_invoices(test_vouchers)
    print("Transformed invoices:", invoices)
    print("Validation errors:", errors)
