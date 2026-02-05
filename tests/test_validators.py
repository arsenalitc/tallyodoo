"""
Tests for validators module.
"""
import pytest
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from validators import GSTINValidator, HSNValidator, InvoiceValidator


class TestGSTINValidator:
    """Tests for GSTIN validation."""

    def test_valid_gstin(self):
        """Test valid GSTIN formats."""
        valid_gstins = [
            "27AABCU9603R1ZM",  # Maharashtra
            "29AABCU9603R1ZK",  # Karnataka (different checksum)
            "07AABCU9603R1ZN",  # Delhi
        ]
        for gstin in valid_gstins:
            is_valid, msg = GSTINValidator.validate(gstin)
            assert is_valid, f"{gstin} should be valid but got: {msg}"

    def test_empty_gstin(self):
        """Empty GSTIN should be valid (unregistered)."""
        is_valid, msg = GSTINValidator.validate("")
        assert is_valid
        is_valid, msg = GSTINValidator.validate(None)
        assert is_valid

    def test_invalid_length(self):
        """Test GSTIN with wrong length."""
        is_valid, msg = GSTINValidator.validate("27AABCU9603R1Z")
        assert not is_valid
        assert "15 characters" in msg

    def test_invalid_state_code(self):
        """Test GSTIN with invalid state code."""
        is_valid, msg = GSTINValidator.validate("99AABCU9603R1ZM")
        assert not is_valid
        assert "state code" in msg.lower()

    def test_invalid_format(self):
        """Test GSTIN with invalid format."""
        is_valid, msg = GSTINValidator.validate("27aabcu9603r1zm")  # lowercase
        assert not is_valid

    def test_extract_state_code(self):
        """Test state code extraction."""
        assert GSTINValidator.extract_state_code("27AABCU9603R1ZM") == "27"
        assert GSTINValidator.extract_state_code("29AABCU9603R1ZK") == "29"
        assert GSTINValidator.extract_state_code("") is None
        assert GSTINValidator.extract_state_code("99INVALID") is None

    def test_extract_pan(self):
        """Test PAN extraction."""
        assert GSTINValidator.extract_pan("27AABCU9603R1ZM") == "AABCU9603R"
        assert GSTINValidator.extract_pan("") is None


class TestHSNValidator:
    """Tests for HSN code validation."""

    def test_valid_hsn_codes(self):
        """Test valid HSN code formats."""
        valid_hsns = [
            ("84719000", 4),  # 8-digit
            ("8471", 4),  # 4-digit
            ("847190", 4),  # 6-digit
            ("84", 2),  # 2-digit chapter
        ]
        for hsn, min_len in valid_hsns:
            is_valid, msg = HSNValidator.validate(hsn, min_length=min_len)
            assert is_valid, f"{hsn} should be valid but got: {msg}"

    def test_empty_hsn(self):
        """Empty HSN should be invalid."""
        is_valid, msg = HSNValidator.validate("")
        assert not is_valid
        assert "required" in msg.lower()

    def test_invalid_length(self):
        """Test HSN with invalid length."""
        is_valid, msg = HSNValidator.validate("847")  # 3 digits
        assert not is_valid
        assert "2, 4, 6, or 8" in msg

    def test_hsn_with_spaces(self):
        """Test HSN cleaning."""
        cleaned = HSNValidator.clean(" 8471 9000 ")
        assert cleaned == "84719000"

    def test_hsn_minimum_length(self):
        """Test minimum length requirement."""
        is_valid, msg = HSNValidator.validate("84", min_length=4)
        assert not is_valid
        assert "at least 4" in msg


class TestInvoiceValidator:
    """Tests for invoice validation."""

    @pytest.fixture
    def validator(self):
        """Create validator instance."""
        return InvoiceValidator(company_state_code="27")

    def test_valid_invoice(self, validator):
        """Test validation of valid invoice."""
        invoice = {
            "guid": "test-123",
            "voucher_number": "INV/001",
            "party_gstin": "27AABCU9603R1ZM",
            "total_amount": 1000,
            "line_items": [
                {
                    "stock_item_name": "Product",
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
        result = validator.validate_invoice(invoice)
        # Should have no errors (only warnings at most)
        errors = [e for e in result.errors if e.severity == "ERROR"]
        assert len(errors) == 0

    def test_zero_amount_invoice(self, validator):
        """Test zero amount invoice generates warning."""
        invoice = {
            "guid": "test-123",
            "total_amount": 0,
            "line_items": [],
        }
        result = validator.validate_invoice(invoice)
        warnings = [e for e in result.errors if e.severity == "WARNING"]
        assert any("zero" in w.error_message.lower() for w in warnings)

    def test_invalid_gstin(self, validator):
        """Test invalid GSTIN generates error."""
        invoice = {
            "guid": "test-123",
            "party_gstin": "INVALID",
            "total_amount": 1000,
            "line_items": [],
        }
        result = validator.validate_invoice(invoice)
        errors = [e for e in result.errors if e.severity == "ERROR"]
        assert len(errors) > 0

    def test_mixed_gst_type(self, validator):
        """Test mixed IGST and CGST/SGST generates error."""
        invoice = {
            "guid": "test-123",
            "party_gstin": "27AABCU9603R1ZM",
            "total_amount": 1000,
            "line_items": [
                {
                    "stock_item_name": "Product",
                    "quantity": 10,
                    "rate": 100,
                    "amount": 1000,
                    "hsn_code": "84719000",
                    "cgst_rate": 9,
                    "sgst_rate": 9,
                    "igst_rate": 18,  # Both IGST and CGST/SGST
                }
            ],
        }
        result = validator.validate_invoice(invoice)
        errors = [e for e in result.errors if e.severity == "ERROR"]
        assert any("both IGST and CGST" in e.error_message for e in errors)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
