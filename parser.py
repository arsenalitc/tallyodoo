"""
XML Parser for Tally export data.
Converts Tally XML responses to structured Python dictionaries.
"""
import logging
import re
from typing import Any, Dict, List, Optional, Union
import xmltodict

logger = logging.getLogger(__name__)


class TallyParser:
    """Parse Tally XML responses into structured data."""

    @staticmethod
    def parse_xml(xml_string: str) -> Optional[Dict]:
        """
        Parse XML string to dictionary.

        Args:
            xml_string: Raw XML response from Tally

        Returns:
            Parsed dictionary or None on error
        """
        if not xml_string:
            return None

        try:
            # Clean XML - remove BOM if present
            xml_string = xml_string.strip()
            if xml_string.startswith("\ufeff"):
                xml_string = xml_string[1:]

            # Parse with xmltodict
            result = xmltodict.parse(
                xml_string,
                process_namespaces=False,
                dict_constructor=dict,
                attr_prefix="@",
                cdata_key="#text",
            )
            return result
        except Exception as e:
            logger.error(f"Failed to parse XML: {e}")
            return None

    @staticmethod
    def ensure_list(item: Union[Dict, List, None]) -> List:
        """
        Ensure item is always a list.

        Args:
            item: Single dict, list, or None

        Returns:
            List of items
        """
        if item is None:
            return []
        if isinstance(item, list):
            return item
        return [item]

    @staticmethod
    def safe_get(data: Dict, *keys, default=None) -> Any:
        """
        Safely get nested dictionary value.

        Args:
            data: Dictionary to traverse
            *keys: Keys to navigate
            default: Default value if not found

        Returns:
            Value at path or default
        """
        current = data
        for key in keys:
            if isinstance(current, dict):
                current = current.get(key, default)
            else:
                return default
            if current is None:
                return default
        return current

    @staticmethod
    def clean_amount(value: Any) -> float:
        """
        Clean and convert amount to float.
        Tally returns amounts with negative sign for credits.

        Args:
            value: Amount string or number

        Returns:
            Float value (positive for sales)
        """
        if value is None:
            return 0.0
        if isinstance(value, (int, float)):
            return abs(float(value))
        try:
            # Remove commas and convert
            cleaned = str(value).replace(",", "").strip()
            # Handle Tally's debit/credit notation
            if cleaned.startswith("-"):
                return abs(float(cleaned))
            return float(cleaned)
        except (ValueError, TypeError):
            return 0.0

    @staticmethod
    def clean_quantity(value: Any) -> float:
        """
        Clean and convert quantity to float.
        Handles Tally's unit notation (e.g., "10 Nos").

        Args:
            value: Quantity string or number

        Returns:
            Float quantity
        """
        if value is None:
            return 0.0
        if isinstance(value, (int, float)):
            return abs(float(value))
        try:
            # Extract numeric part (e.g., "10 Nos" -> 10)
            cleaned = str(value).strip()
            match = re.match(r"^(-?\d+\.?\d*)", cleaned)
            if match:
                return abs(float(match.group(1)))
            return 0.0
        except (ValueError, TypeError):
            return 0.0

    @staticmethod
    def clean_rate(value: Any) -> float:
        """
        Clean and convert rate to float.
        Handles Tally's rate notation (e.g., "100/Nos").

        Args:
            value: Rate string or number

        Returns:
            Float rate
        """
        if value is None:
            return 0.0
        if isinstance(value, (int, float)):
            return float(value)
        try:
            # Extract numeric part (e.g., "100/Nos" -> 100)
            cleaned = str(value).strip()
            match = re.match(r"^(-?\d+\.?\d*)", cleaned)
            if match:
                return float(match.group(1))
            return 0.0
        except (ValueError, TypeError):
            return 0.0

    def parse_vouchers(self, xml_string: str) -> List[Dict]:
        """
        Parse sales vouchers from Tally XML.
        Handles both old Tally and Tally Prime formats.

        Args:
            xml_string: XML response from Tally

        Returns:
            List of parsed voucher dictionaries
        """
        data = self.parse_xml(xml_string)
        if not data:
            return []

        vouchers = []
        raw_vouchers = []

        # Navigate to vouchers - try multiple paths for different Tally versions
        envelope = data.get("ENVELOPE", {})

        # Path 1: Tally Prime Day Book format
        # ENVELOPE > BODY > IMPORTDATA > REQUESTDATA > TALLYMESSAGE > VOUCHER
        body = envelope.get("BODY", {}) if envelope else data.get("BODY", {})
        import_data = body.get("IMPORTDATA", {})
        request_data = import_data.get("REQUESTDATA", {})
        tally_message = request_data.get("TALLYMESSAGE", {})

        # Handle TALLYMESSAGE being a list or dict
        if isinstance(tally_message, list):
            # Multiple TALLYMESSAGE elements - collect all vouchers
            for msg in tally_message:
                if isinstance(msg, dict) and "VOUCHER" in msg:
                    voucher_data = msg.get("VOUCHER", [])
                    raw_vouchers.extend(self.ensure_list(voucher_data))
        elif isinstance(tally_message, dict):
            raw_vouchers = self.ensure_list(tally_message.get("VOUCHER", []))

        # Path 2: Old format - DATA > COLLECTION
        if not raw_vouchers:
            collection = body.get("DATA", {}).get("COLLECTION", {})
            if isinstance(collection, dict):
                raw_vouchers = self.ensure_list(
                    collection.get("VOUCHER")
                    or (collection.get("TALLYMESSAGE", {}).get("VOUCHER") if isinstance(collection.get("TALLYMESSAGE"), dict) else [])
                )

        # Path 3: Direct TALLYMESSAGE
        if not raw_vouchers:
            raw_vouchers = self.ensure_list(self.safe_get(data, "ENVELOPE", "BODY", "DATA", "TALLYMESSAGE", "VOUCHER") or [])

        if not raw_vouchers:
            logger.warning("No vouchers found in response")
            logger.debug(f"Response structure: {list(envelope.keys()) if envelope else 'empty'}")
            return []

        raw_vouchers = self.ensure_list(raw_vouchers)
        logger.info(f"Found {len(raw_vouchers)} total vouchers in response")

        # Filter for Sales vouchers only
        sales_count = 0
        for voucher in raw_vouchers:
            # Check if it's a Sales voucher
            vch_type = voucher.get("VOUCHERTYPENAME", "") or voucher.get("@VCHTYPE", "")
            if vch_type.upper() != "SALES":
                continue

            sales_count += 1
            parsed = self._parse_single_voucher(voucher)
            if parsed:
                vouchers.append(parsed)

        logger.info(f"Parsed {len(vouchers)} sales vouchers (from {sales_count} sales records)")
        return vouchers

    def _parse_single_voucher(self, voucher: Dict) -> Optional[Dict]:
        """
        Parse a single voucher into structured format.
        Handles both old Tally and Tally Prime formats.

        Args:
            voucher: Raw voucher dictionary

        Returns:
            Parsed voucher dictionary
        """
        try:
            # Get GUID - try multiple attribute formats
            guid = (
                voucher.get("GUID", "")
                or voucher.get("@REMOTEID", "")
                or voucher.get("REMOTEID", "")
                or voucher.get("@VCHKEY", "")
            )

            # Get voucher number
            voucher_number = (
                voucher.get("VOUCHERNUMBER", "")
                or voucher.get("OLDAUDITENTRYIDS.LIST", {}).get("OLDAUDITENTRYIDS", "")
            )

            # Get party name - try multiple fields
            party_name = (
                voucher.get("PARTYNAME", "")
                or voucher.get("PARTYLEDGERNAME", "")
                or voucher.get("BASICBUYERNAME", "")
            )

            # If party name not in direct fields, look in ledger entries
            if not party_name:
                ledger_entries = self.ensure_list(
                    voucher.get("ALLLEDGERENTRIES.LIST", [])
                    or voucher.get("LEDGERENTRIES.LIST", [])
                )
                for entry in ledger_entries:
                    if entry.get("ISPARTYLEDGER") == "Yes":
                        party_name = entry.get("LEDGERNAME", "")
                        break
                # If still no party, use first ledger that's not a tax/duty ledger
                if not party_name and ledger_entries:
                    for entry in ledger_entries:
                        ledger_name = entry.get("LEDGERNAME", "")
                        if ledger_name and "GST" not in ledger_name.upper() and "TAX" not in ledger_name.upper():
                            party_name = ledger_name
                            break

            # Basic voucher info
            parsed = {
                "guid": guid,
                "voucher_number": voucher_number,
                "date": voucher.get("DATE", ""),
                "voucher_type": voucher.get("VOUCHERTYPENAME", "") or voucher.get("@VCHTYPE", "Sales"),
                "party_name": party_name,
                "party_gstin": voucher.get("PARTYGSTIN", ""),
                "place_of_supply": voucher.get("PLACEOFSUPPLY", ""),
                "gst_registration_type": voucher.get("GSTREGISTRATIONTYPE", ""),
                "reference": voucher.get("REFERENCE", ""),
                "narration": voucher.get("NARRATION", ""),
                "is_cancelled": voucher.get("ISCANCELLED", "No") == "Yes",
                "is_optional": voucher.get("ISOPTIONAL", "No") == "Yes",
            }

            # Parse inventory entries (line items) - try multiple field names
            inventory_entries = self.ensure_list(
                voucher.get("ALLINVENTORYENTRIES.LIST")
                or voucher.get("INVENTORYENTRIES.LIST")
                or voucher.get("ALLINVENTORYENTRIES")
                or voucher.get("INVENTORYENTRIESIN.LIST")
                or voucher.get("INVENTORYENTRIESOUT.LIST")
            )

            parsed["line_items"] = []
            for entry in inventory_entries:
                line_item = self._parse_inventory_entry(entry)
                if line_item:
                    parsed["line_items"].append(line_item)

            # Parse ledger entries (for GST taxes)
            ledger_entries = self.ensure_list(
                voucher.get("ALLLEDGERENTRIES.LIST")
                or voucher.get("LEDGERENTRIES.LIST")
                or voucher.get("ALLLEDGERENTRIES")
            )

            parsed["ledger_entries"] = []
            for entry in ledger_entries:
                ledger_item = self._parse_ledger_entry(entry)
                if ledger_item:
                    parsed["ledger_entries"].append(ledger_item)

            # Calculate totals
            parsed["total_amount"] = sum(
                item.get("amount", 0) for item in parsed["line_items"]
            )
            parsed["total_quantity"] = sum(
                item.get("quantity", 0) for item in parsed["line_items"]
            )

            return parsed

        except Exception as e:
            logger.error(f"Error parsing voucher: {e}")
            return None

    def _parse_inventory_entry(self, entry: Dict) -> Optional[Dict]:
        """
        Parse a single inventory entry (line item).

        Args:
            entry: Raw inventory entry dictionary

        Returns:
            Parsed line item dictionary
        """
        if not entry:
            return None

        try:
            # Basic item info
            item = {
                "stock_item_name": entry.get("STOCKITEMNAME", ""),
                "quantity": self.clean_quantity(
                    entry.get("ACTUALQTY") or entry.get("BILLEDQTY")
                ),
                "rate": self.clean_rate(entry.get("RATE")),
                "amount": self.clean_amount(entry.get("AMOUNT")),
                "discount": self.clean_amount(entry.get("DISCOUNT", 0)),
            }

            # GST details from GSTOVRDNDETAILS
            gst_details = entry.get("GSTOVRDNDETAILS.LIST") or entry.get(
                "GSTOVRDNDETAILS"
            )
            if gst_details:
                gst_details = self.ensure_list(gst_details)
                if gst_details:
                    gst = gst_details[0]
                    item["hsn_code"] = gst.get("HSNCODE", "")
                    item["gst_rate"] = self.clean_amount(gst.get("GSTRATE", 0))
                    item["cgst_rate"] = self.clean_amount(gst.get("CGSTRATE", 0))
                    item["sgst_rate"] = self.clean_amount(gst.get("SGSTRATE", 0))
                    item["igst_rate"] = self.clean_amount(gst.get("IGSTRATE", 0))
                    item["taxability"] = gst.get("TAXABILITY", "")
            else:
                item["hsn_code"] = ""
                item["gst_rate"] = 0
                item["cgst_rate"] = 0
                item["sgst_rate"] = 0
                item["igst_rate"] = 0
                item["taxability"] = ""

            # Calculate GST rate from components if not directly available
            if item["gst_rate"] == 0:
                if item["igst_rate"] > 0:
                    item["gst_rate"] = item["igst_rate"]
                elif item["cgst_rate"] > 0:
                    item["gst_rate"] = item["cgst_rate"] + item["sgst_rate"]

            # Batch allocations (if any)
            batch_entries = self.ensure_list(
                entry.get("BATCHALLOCATIONS.LIST") or entry.get("BATCHALLOCATIONS")
            )
            if batch_entries:
                # Get HSN from batch if not in GST details
                for batch in batch_entries:
                    if batch.get("HSNCODE") and not item["hsn_code"]:
                        item["hsn_code"] = batch.get("HSNCODE")
                        break

            return item

        except Exception as e:
            logger.error(f"Error parsing inventory entry: {e}")
            return None

    def _parse_ledger_entry(self, entry: Dict) -> Optional[Dict]:
        """
        Parse a single ledger entry.

        Args:
            entry: Raw ledger entry dictionary

        Returns:
            Parsed ledger entry dictionary
        """
        if not entry:
            return None

        try:
            ledger = {
                "ledger_name": entry.get("LEDGERNAME", ""),
                "amount": self.clean_amount(entry.get("AMOUNT")),
                "is_party_ledger": entry.get("ISPARTYLEDGER", "No") == "Yes",
            }

            # GST details for tax ledgers
            gst_details = entry.get("GSTOVRDNDETAILS.LIST") or entry.get(
                "GSTOVRDNDETAILS"
            )
            if gst_details:
                gst_details = self.ensure_list(gst_details)
                if gst_details:
                    gst = gst_details[0]
                    ledger["hsn_code"] = gst.get("HSNCODE", "")
                    ledger["gst_rate"] = self.clean_amount(gst.get("GSTRATE", 0))

            return ledger

        except Exception as e:
            logger.error(f"Error parsing ledger entry: {e}")
            return None

    def parse_stock_items(self, xml_string: str) -> List[Dict]:
        """
        Parse stock items from Tally XML.

        Args:
            xml_string: XML response from Tally

        Returns:
            List of parsed stock item dictionaries
        """
        data = self.parse_xml(xml_string)
        if not data:
            return []

        # Navigate to stock items
        envelope = data.get("ENVELOPE", {})
        body = envelope.get("BODY", {}) if envelope else data.get("BODY", {})
        collection = body.get("DATA", {}).get("COLLECTION", {})

        raw_items = collection.get("STOCKITEM") or self.safe_get(
            data, "ENVELOPE", "BODY", "DATA", "TALLYMESSAGE", "STOCKITEM"
        )

        if not raw_items:
            logger.warning("No stock items found in response")
            return []

        raw_items = self.ensure_list(raw_items)
        logger.info(f"Found {len(raw_items)} stock items")

        items = []
        for item in raw_items:
            parsed = self._parse_stock_item(item)
            if parsed:
                items.append(parsed)

        return items

    def _parse_stock_item(self, item: Dict) -> Optional[Dict]:
        """
        Parse a single stock item.

        Args:
            item: Raw stock item dictionary

        Returns:
            Parsed stock item dictionary
        """
        try:
            parsed = {
                "name": item.get("NAME", ""),
                "guid": item.get("GUID", ""),
                "parent": item.get("PARENT", ""),
                "base_unit": item.get("BASEUNITS", ""),
                "gst_applicable": item.get("GSTAPPLICABLE", ""),
                "gst_type_of_supply": item.get("GSTTYPEOFSUPPLY", ""),
                "hsn_code": item.get("HSNCODE", ""),
            }

            # Get HSN from GST details if not directly available
            gst_details = item.get("GSTDETAILS.LIST") or item.get("GSTDETAILS")
            if gst_details:
                gst_details = self.ensure_list(gst_details)
                for gst in gst_details:
                    if gst.get("HSNCODE") and not parsed["hsn_code"]:
                        parsed["hsn_code"] = gst.get("HSNCODE")
                    if gst.get("TAXABILITY"):
                        parsed["taxability"] = gst.get("TAXABILITY")

                    # Get GST rate from state-wise details
                    state_details = self.ensure_list(
                        gst.get("STATEWISEDETAILS.LIST") or gst.get("STATEWISEDETAILS")
                    )
                    for state in state_details:
                        if state.get("RATEDETAILS.LIST"):
                            rate_details = self.ensure_list(state.get("RATEDETAILS.LIST"))
                            for rate in rate_details:
                                if rate.get("GSTRATE"):
                                    parsed["gst_rate"] = self.clean_amount(
                                        rate.get("GSTRATE")
                                    )
                                    break

            return parsed

        except Exception as e:
            logger.error(f"Error parsing stock item: {e}")
            return None

    def parse_ledgers(self, xml_string: str) -> List[Dict]:
        """
        Parse ledgers (customers) from Tally XML.

        Args:
            xml_string: XML response from Tally

        Returns:
            List of parsed ledger dictionaries
        """
        data = self.parse_xml(xml_string)
        if not data:
            return []

        # Navigate to ledgers
        envelope = data.get("ENVELOPE", {})
        body = envelope.get("BODY", {}) if envelope else data.get("BODY", {})
        collection = body.get("DATA", {}).get("COLLECTION", {})

        raw_ledgers = collection.get("LEDGER") or self.safe_get(
            data, "ENVELOPE", "BODY", "DATA", "TALLYMESSAGE", "LEDGER"
        )

        if not raw_ledgers:
            logger.warning("No ledgers found in response")
            return []

        raw_ledgers = self.ensure_list(raw_ledgers)
        logger.info(f"Found {len(raw_ledgers)} ledgers")

        ledgers = []
        for ledger in raw_ledgers:
            parsed = self._parse_ledger(ledger)
            if parsed:
                ledgers.append(parsed)

        return ledgers

    def _parse_ledger(self, ledger: Dict) -> Optional[Dict]:
        """
        Parse a single ledger (customer).

        Args:
            ledger: Raw ledger dictionary

        Returns:
            Parsed ledger dictionary
        """
        try:
            # Get address
            address_list = self.ensure_list(
                ledger.get("ADDRESS.LIST") or ledger.get("ADDRESS")
            )
            address = ", ".join(str(a) for a in address_list if a) if address_list else ""

            parsed = {
                "name": ledger.get("NAME", ""),
                "guid": ledger.get("GUID", ""),
                "parent": ledger.get("PARENT", ""),
                "address": address,
                "gstin": ledger.get("PARTYGSTIN", ""),
                "gst_registration_type": ledger.get("GSTREGISTRATIONTYPE", ""),
                "state_name": (
                    ledger.get("STATENAME") or ledger.get("LEDSTATENAME", "")
                ),
                "pincode": ledger.get("PINCODE", ""),
                "country": ledger.get("COUNTRYNAME", "India"),
                "phone": ledger.get("LEDGERPHONE", ""),
                "email": ledger.get("EMAIL", ""),
                "contact_person": ledger.get("CONTACTPERSON", ""),
                "pan": ledger.get("INCOMETAXNUMBER", ""),
            }

            return parsed

        except Exception as e:
            logger.error(f"Error parsing ledger: {e}")
            return None


# Sample parsed JSON output (for documentation)
SAMPLE_PARSED_VOUCHER = """
{
    "guid": "abc-123-def-456",
    "voucher_number": "INV/2024/001",
    "date": "20240415",
    "voucher_type": "Sales",
    "party_name": "ABC Enterprises",
    "party_gstin": "27AABCU9603R1ZM",
    "place_of_supply": "Maharashtra",
    "gst_registration_type": "Regular",
    "line_items": [
        {
            "stock_item_name": "Product A",
            "quantity": 10.0,
            "rate": 100.0,
            "amount": 1000.0,
            "discount": 0.0,
            "hsn_code": "84719000",
            "gst_rate": 18.0,
            "cgst_rate": 9.0,
            "sgst_rate": 9.0,
            "igst_rate": 0.0,
            "taxability": "Taxable"
        }
    ],
    "ledger_entries": [
        {
            "ledger_name": "ABC Enterprises",
            "amount": 1180.0,
            "is_party_ledger": true
        },
        {
            "ledger_name": "CGST @ 9%",
            "amount": 90.0,
            "gst_rate": 9.0
        },
        {
            "ledger_name": "SGST @ 9%",
            "amount": 90.0,
            "gst_rate": 9.0
        }
    ],
    "total_amount": 1000.0,
    "total_quantity": 10.0
}
"""

if __name__ == "__main__":
    # Test the parser with sample XML
    logging.basicConfig(level=logging.DEBUG)

    sample_xml = """
    <ENVELOPE>
        <BODY>
            <DATA>
                <COLLECTION>
                    <VOUCHER>
                        <GUID>test-guid-123</GUID>
                        <VOUCHERNUMBER>INV/001</VOUCHERNUMBER>
                        <DATE>20240415</DATE>
                        <PARTYNAME>Test Customer</PARTYNAME>
                        <PARTYGSTIN>27AABCU9603R1ZM</PARTYGSTIN>
                        <PLACEOFSUPPLY>Maharashtra</PLACEOFSUPPLY>
                        <ALLINVENTORYENTRIES.LIST>
                            <STOCKITEMNAME>Test Product</STOCKITEMNAME>
                            <ACTUALQTY>5 Nos</ACTUALQTY>
                            <RATE>200/Nos</RATE>
                            <AMOUNT>1000</AMOUNT>
                            <GSTOVRDNDETAILS.LIST>
                                <HSNCODE>84719000</HSNCODE>
                                <GSTRATE>18</GSTRATE>
                                <CGSTRATE>9</CGSTRATE>
                                <SGSTRATE>9</SGSTRATE>
                            </GSTOVRDNDETAILS.LIST>
                        </ALLINVENTORYENTRIES.LIST>
                    </VOUCHER>
                </COLLECTION>
            </DATA>
        </BODY>
    </ENVELOPE>
    """

    parser = TallyParser()
    vouchers = parser.parse_vouchers(sample_xml)
    print("Parsed vouchers:", vouchers)
