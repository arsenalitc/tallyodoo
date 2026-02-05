"""
Data validators for Tally to Odoo migration.
Validates GSTIN, HSN codes, and business rules.
"""
import logging
import re
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class ValidationError:
    """Represents a validation error."""

    record_type: str  # 'invoice', 'customer', 'product'
    record_id: str  # GUID or identifier
    field_name: str
    error_message: str
    value: str = ""
    severity: str = "ERROR"  # ERROR or WARNING


@dataclass
class ValidationResult:
    """Result of validation with errors and warnings."""

    is_valid: bool = True
    errors: List[ValidationError] = field(default_factory=list)

    def add_error(
        self,
        record_type: str,
        record_id: str,
        field_name: str,
        message: str,
        value: str = "",
        severity: str = "ERROR",
    ):
        """Add a validation error."""
        self.errors.append(
            ValidationError(
                record_type=record_type,
                record_id=record_id,
                field_name=field_name,
                error_message=message,
                value=value,
                severity=severity,
            )
        )
        if severity == "ERROR":
            self.is_valid = False


class GSTINValidator:
    """Validates Indian GSTIN format and structure."""

    # GSTIN format: 2 state + 10 PAN + 1 entity + 1 check
    GSTIN_PATTERN = re.compile(
        r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z][Z][0-9A-Z]$"
    )

    # State codes (first 2 digits)
    VALID_STATE_CODES = {
        "01", "02", "03", "04", "05", "06", "07", "08", "09", "10",
        "11", "12", "13", "14", "15", "16", "17", "18", "19", "20",
        "21", "22", "23", "24", "26", "27", "29", "30", "31", "32",
        "33", "34", "35", "36", "37", "38", "97",
    }

    @classmethod
    def validate(cls, gstin: str) -> Tuple[bool, str]:
        """
        Validate GSTIN format.

        Args:
            gstin: GSTIN string to validate

        Returns:
            Tuple of (is_valid, error_message)
        """
        if not gstin:
            return True, ""  # Empty GSTIN is allowed (unregistered)

        gstin = gstin.upper().strip()

        # Length check
        if len(gstin) != 15:
            return False, f"GSTIN must be 15 characters, got {len(gstin)}"

        # Format check
        if not cls.GSTIN_PATTERN.match(gstin):
            return False, "GSTIN format is invalid"

        # State code check
        state_code = gstin[:2]
        if state_code not in cls.VALID_STATE_CODES:
            return False, f"Invalid state code: {state_code}"

        # Checksum validation (Luhn-like algorithm for GSTIN)
        if not cls._validate_checksum(gstin):
            return False, "GSTIN checksum is invalid"

        return True, ""

    @classmethod
    def _validate_checksum(cls, gstin: str) -> bool:
        """
        Validate GSTIN checksum using the standard algorithm.

        Args:
            gstin: GSTIN string

        Returns:
            True if checksum is valid
        """
        try:
            # Character values for checksum
            char_map = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

            total = 0
            for i, char in enumerate(gstin[:-1]):
                char_value = char_map.index(char)

                # Apply factor based on position
                if i % 2 == 0:
                    factor = 1
                else:
                    factor = 2

                product = char_value * factor
                # Sum quotient and remainder when divided by 36
                total += (product // 36) + (product % 36)

            # Calculate check digit
            remainder = total % 36
            check_digit = char_map[(36 - remainder) % 36]

            return check_digit == gstin[-1]
        except (ValueError, IndexError):
            return False

    @classmethod
    def extract_state_code(cls, gstin: str) -> Optional[str]:
        """
        Extract state code from GSTIN.

        Args:
            gstin: GSTIN string

        Returns:
            2-digit state code or None
        """
        if gstin and len(gstin) >= 2:
            state_code = gstin[:2]
            if state_code in cls.VALID_STATE_CODES:
                return state_code
        return None

    @classmethod
    def extract_pan(cls, gstin: str) -> Optional[str]:
        """
        Extract PAN from GSTIN.

        Args:
            gstin: GSTIN string

        Returns:
            10-character PAN or None
        """
        if gstin and len(gstin) >= 12:
            return gstin[2:12]
        return None


class HSNValidator:
    """Validates HSN (Harmonized System Nomenclature) codes."""

    # HSN code patterns
    HSN_PATTERNS = {
        2: re.compile(r"^[0-9]{2}$"),  # Chapter
        4: re.compile(r"^[0-9]{4}$"),  # Heading
        6: re.compile(r"^[0-9]{6}$"),  # Subheading
        8: re.compile(r"^[0-9]{8}$"),  # Tariff item
    }

    @classmethod
    def validate(cls, hsn_code: str, min_length: int = 4) -> Tuple[bool, str]:
        """
        Validate HSN code format.

        Args:
            hsn_code: HSN code string
            min_length: Minimum required length (4 for B2B, 6 for export)

        Returns:
            Tuple of (is_valid, error_message)
        """
        if not hsn_code:
            return False, "HSN code is required"

        hsn_code = str(hsn_code).strip()

        # Remove any non-numeric characters
        cleaned = re.sub(r"\D", "", hsn_code)

        if len(cleaned) < min_length:
            return (
                False,
                f"HSN code must be at least {min_length} digits, got {len(cleaned)}",
            )

        if len(cleaned) not in [2, 4, 6, 8]:
            return False, f"HSN code must be 2, 4, 6, or 8 digits, got {len(cleaned)}"

        # Check if it's all numeric
        if not cls.HSN_PATTERNS.get(len(cleaned), cls.HSN_PATTERNS[8]).match(cleaned):
            return False, "HSN code must contain only digits"

        return True, ""

    @classmethod
    def clean(cls, hsn_code: str) -> str:
        """
        Clean HSN code by removing non-numeric characters.

        Args:
            hsn_code: HSN code string

        Returns:
            Cleaned HSN code
        """
        if not hsn_code:
            return ""
        return re.sub(r"\D", "", str(hsn_code).strip())


class InvoiceValidator:
    """Validates invoice data and business rules."""

    def __init__(self, company_state_code: str):
        """
        Initialize validator.

        Args:
            company_state_code: 2-digit state code of company
        """
        self.company_state_code = company_state_code

    def validate_invoice(self, invoice: Dict) -> ValidationResult:
        """
        Validate a complete invoice.

        Args:
            invoice: Parsed invoice dictionary

        Returns:
            ValidationResult with any errors
        """
        result = ValidationResult()
        invoice_id = invoice.get("guid", invoice.get("voucher_number", "UNKNOWN"))

        # Check for zero amount
        total_amount = invoice.get("total_amount", 0)
        if total_amount == 0:
            result.add_error(
                "invoice",
                invoice_id,
                "total_amount",
                "Invoice has zero total amount - will be skipped",
                str(total_amount),
                "WARNING",
            )

        # Validate party GSTIN if present
        party_gstin = invoice.get("party_gstin", "")
        if party_gstin:
            is_valid, error_msg = GSTINValidator.validate(party_gstin)
            if not is_valid:
                result.add_error(
                    "invoice",
                    invoice_id,
                    "party_gstin",
                    error_msg,
                    party_gstin,
                )

        # Validate GST type (IGST vs CGST/SGST)
        place_of_supply = invoice.get("place_of_supply", "")
        self._validate_gst_type(invoice, result)

        # Validate line items
        for idx, line in enumerate(invoice.get("line_items", [])):
            self._validate_line_item(line, invoice_id, idx, result)

        return result

    def _validate_gst_type(self, invoice: Dict, result: ValidationResult):
        """
        Validate that GST type is correct based on place of supply.

        Args:
            invoice: Invoice dictionary
            result: ValidationResult to add errors to
        """
        invoice_id = invoice.get("guid", invoice.get("voucher_number", "UNKNOWN"))
        place_of_supply = invoice.get("place_of_supply", "")

        # Extract state code from party GSTIN
        party_gstin = invoice.get("party_gstin", "")
        customer_state = GSTINValidator.extract_state_code(party_gstin)

        # Check each line item for GST consistency
        for idx, line in enumerate(invoice.get("line_items", [])):
            igst_rate = line.get("igst_rate", 0)
            cgst_rate = line.get("cgst_rate", 0)
            sgst_rate = line.get("sgst_rate", 0)

            has_igst = igst_rate > 0
            has_csgst = cgst_rate > 0 or sgst_rate > 0

            # Should not have both IGST and CGST/SGST
            if has_igst and has_csgst:
                result.add_error(
                    "invoice",
                    invoice_id,
                    f"line_items[{idx}].gst",
                    "Line item has both IGST and CGST/SGST - this is invalid",
                    f"IGST: {igst_rate}, CGST: {cgst_rate}, SGST: {sgst_rate}",
                )

            # Validate based on place of supply
            if customer_state and customer_state != self.company_state_code:
                # Inter-state: should be IGST
                if has_csgst and not has_igst:
                    result.add_error(
                        "invoice",
                        invoice_id,
                        f"line_items[{idx}].gst",
                        f"Inter-state supply (customer state: {customer_state}) should use IGST, not CGST/SGST",
                        f"CGST: {cgst_rate}, SGST: {sgst_rate}",
                        "WARNING",
                    )
            elif customer_state and customer_state == self.company_state_code:
                # Intra-state: should be CGST/SGST
                if has_igst and not has_csgst:
                    result.add_error(
                        "invoice",
                        invoice_id,
                        f"line_items[{idx}].gst",
                        f"Intra-state supply (state: {customer_state}) should use CGST/SGST, not IGST",
                        f"IGST: {igst_rate}",
                        "WARNING",
                    )

    def _validate_line_item(
        self, line: Dict, invoice_id: str, idx: int, result: ValidationResult
    ):
        """
        Validate a single line item.

        Args:
            line: Line item dictionary
            invoice_id: Parent invoice identifier
            idx: Line item index
            result: ValidationResult to add errors to
        """
        # Validate HSN code
        hsn_code = line.get("hsn_code", "")
        if not hsn_code:
            result.add_error(
                "invoice",
                invoice_id,
                f"line_items[{idx}].hsn_code",
                "Missing HSN code",
                "",
                "WARNING",
            )
        else:
            is_valid, error_msg = HSNValidator.validate(hsn_code)
            if not is_valid:
                result.add_error(
                    "invoice",
                    invoice_id,
                    f"line_items[{idx}].hsn_code",
                    error_msg,
                    hsn_code,
                )

        # Validate quantity
        quantity = line.get("quantity", 0)
        if quantity <= 0:
            result.add_error(
                "invoice",
                invoice_id,
                f"line_items[{idx}].quantity",
                "Quantity must be positive",
                str(quantity),
                "WARNING",
            )

        # Validate amount
        amount = line.get("amount", 0)
        if amount <= 0:
            result.add_error(
                "invoice",
                invoice_id,
                f"line_items[{idx}].amount",
                "Amount must be positive",
                str(amount),
                "WARNING",
            )

        # Validate rate consistency
        rate = line.get("rate", 0)
        if rate > 0 and quantity > 0:
            expected_amount = rate * quantity
            # Allow 1% tolerance for rounding
            if abs(expected_amount - amount) > expected_amount * 0.01:
                result.add_error(
                    "invoice",
                    invoice_id,
                    f"line_items[{idx}].amount",
                    f"Amount ({amount}) doesn't match rate ({rate}) x quantity ({quantity}) = {expected_amount}",
                    str(amount),
                    "WARNING",
                )


class CustomerValidator:
    """Validates customer data."""

    @classmethod
    def validate_customer(cls, customer: Dict) -> ValidationResult:
        """
        Validate customer data.

        Args:
            customer: Customer dictionary

        Returns:
            ValidationResult with any errors
        """
        result = ValidationResult()
        customer_id = customer.get("guid", customer.get("name", "UNKNOWN"))

        # Name is required
        name = customer.get("name", "")
        if not name:
            result.add_error(
                "customer", customer_id, "name", "Customer name is required"
            )

        # Validate GSTIN if present
        gstin = customer.get("gstin", "")
        if gstin:
            is_valid, error_msg = GSTINValidator.validate(gstin)
            if not is_valid:
                result.add_error("customer", customer_id, "gstin", error_msg, gstin)

        return result


class ProductValidator:
    """Validates product data."""

    @classmethod
    def validate_product(cls, product: Dict) -> ValidationResult:
        """
        Validate product data.

        Args:
            product: Product dictionary

        Returns:
            ValidationResult with any errors
        """
        result = ValidationResult()
        product_id = product.get("guid", product.get("name", "UNKNOWN"))

        # Name is required
        name = product.get("name", "")
        if not name:
            result.add_error("product", product_id, "name", "Product name is required")

        # Validate HSN code
        hsn_code = product.get("hsn_code", "")
        if not hsn_code:
            result.add_error(
                "product",
                product_id,
                "hsn_code",
                "Missing HSN code",
                "",
                "WARNING",
            )
        else:
            is_valid, error_msg = HSNValidator.validate(hsn_code)
            if not is_valid:
                result.add_error("product", product_id, "hsn_code", error_msg, hsn_code)

        return result


if __name__ == "__main__":
    # Test validators
    print("Testing GSTIN validation:")
    test_gstins = [
        "27AABCU9603R1ZM",  # Valid
        "27AABCU9603R1Z0",  # Invalid checksum
        "99AABCU9603R1ZM",  # Invalid state
        "27AABCU960",  # Too short
        "",  # Empty (should be valid)
    ]

    for gstin in test_gstins:
        is_valid, msg = GSTINValidator.validate(gstin)
        print(f"  {gstin or 'empty'}: {'Valid' if is_valid else f'Invalid - {msg}'}")

    print("\nTesting HSN validation:")
    test_hsns = [
        "84719000",  # Valid 8-digit
        "8471",  # Valid 4-digit
        "84",  # Valid chapter
        "123",  # Invalid length
        "",  # Empty
    ]

    for hsn in test_hsns:
        is_valid, msg = HSNValidator.validate(hsn)
        print(f"  {hsn or 'empty'}: {'Valid' if is_valid else f'Invalid - {msg}'}")
