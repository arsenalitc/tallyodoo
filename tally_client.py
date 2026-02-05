"""
Tally XML API Client for extracting sales invoices.
"""
import logging
import os
import requests
from requests.auth import HTTPBasicAuth
from typing import Optional
from config import TALLY_URL, REQUEST_TIMEOUT, FROM_DATE, TO_DATE, get_tally_date_format

logger = logging.getLogger(__name__)


class TallyClient:
    """HTTP Client for Tally XML API."""

    def __init__(
        self,
        url: str = TALLY_URL,
        timeout: int = REQUEST_TIMEOUT,
        username: str = None,
        password: str = None,
    ):
        """
        Initialize Tally client.

        Args:
            url: Tally server URL (http://host:port)
            timeout: Request timeout in seconds
            username: Tally username (optional, from env TALLY_USER)
            password: Tally password (optional, from env TALLY_PASSWORD)
        """
        self.url = url
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/xml"})

        # Authentication is usually NOT needed for local Tally connections
        # Only enable if TALLY_AUTH=true is set
        self.use_auth = os.getenv("TALLY_AUTH", "").lower() == "true"

        if self.use_auth:
            self.username = username or os.getenv("TALLY_USER", "")
            self.password = password or os.getenv("TALLY_PASSWORD", "")
            if self.username and self.password:
                self.session.auth = HTTPBasicAuth(self.username, self.password)
                logger.info(f"Using authentication with user: {self.username}")
        else:
            logger.debug("No authentication (standard for local Tally)")

    def send_request(self, xml_request: str) -> Optional[str]:
        """
        Send XML request to Tally and return response.

        Args:
            xml_request: TDL XML request string

        Returns:
            XML response string or None on error
        """
        try:
            logger.debug(f"Sending request to {self.url}")
            response = self.session.post(
                self.url, data=xml_request.encode("utf-8"), timeout=self.timeout
            )
            response.raise_for_status()

            # Try to decode with multiple encodings (Tally Prime may use UTF-16)
            text = None
            for encoding in ['utf-8', 'utf-16', 'utf-16-le', 'utf-16-be']:
                try:
                    text = response.content.decode(encoding)
                    if '<ENVELOPE>' in text or '<RESPONSE>' in text:
                        logger.debug(f"Decoded response using {encoding}")
                        return text
                except (UnicodeDecodeError, UnicodeError):
                    continue

            # Fallback to requests auto-detection
            return response.text
        except requests.exceptions.ConnectionError:
            logger.error(f"Connection failed. Is Tally running at {self.url}?")
            return None
        except requests.exceptions.Timeout:
            logger.error(f"Request timed out after {self.timeout} seconds")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed: {e}")
            return None

    def get_sales_invoices(
        self,
        from_date: str = FROM_DATE,
        to_date: str = TO_DATE,
        company_name: str = "##SVCURRENTCOMPANY",
    ) -> Optional[str]:
        """
        Fetch all sales invoices within date range.

        Args:
            from_date: Start date (DD-MM-YYYY)
            to_date: End date (DD-MM-YYYY)
            company_name: Tally company name (default: current company)

        Returns:
            XML response with sales vouchers
        """
        from_dt = get_tally_date_format(from_date)
        to_dt = get_tally_date_format(to_date)

        xml_request = f"""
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
                <SVCURRENTCOMPANY>{company_name}</SVCURRENTCOMPANY>
                <SVFROMDATE>{from_dt}</SVFROMDATE>
                <SVTODATE>{to_dt}</SVTODATE>
            </STATICVARIABLES>
            <TDL>
                <TDLMESSAGE>
                    <COLLECTION NAME="SalesVouchers" ISMODIFY="No" ISFIXED="No" ISINITIALIZE="No" ISOPTION="No" ISINTERNAL="No">
                        <TYPE>Voucher</TYPE>
                        <CHILDOF>$$VchTypeSales</CHILDOF>
                        <BELONGSTO>Yes</BELONGSTO>
                        <FILTER>NotCancelledFilter, NotOptionalFilter</FILTER>
                        <FETCH>*, ALLINVENTORYENTRIES.*, ALLINVENTORYENTRIES.BATCHALLOCATIONS.*</FETCH>
                        <FETCH>ALLLEDGERENTRIES.*, LEDGERNAME, GUID, VOUCHERNUMBER</FETCH>
                        <FETCH>PARTYGSTIN, PLACEOFSUPPLY, PARTYNAME, GSTREGISTRATIONTYPE</FETCH>
                        <FETCH>ALLINVENTORYENTRIES.GSTOVRDNDETAILS.*</FETCH>
                        <FETCH>ALLLEDGERENTRIES.GSTOVRDNDETAILS.*</FETCH>
                    </COLLECTION>
                    <SYSTEM TYPE="Formulae" NAME="NotCancelledFilter">NOT $$IsCancelled:$MASTERID</SYSTEM>
                    <SYSTEM TYPE="Formulae" NAME="NotOptionalFilter">NOT $$IsOptional:$MASTERID</SYSTEM>
                </TDLMESSAGE>
            </TDL>
        </DESC>
    </BODY>
</ENVELOPE>
"""
        logger.info(f"Fetching sales invoices from {from_date} to {to_date}")
        return self.send_request(xml_request)

    def get_sales_invoices_detailed(
        self,
        from_date: str = FROM_DATE,
        to_date: str = TO_DATE,
        company_name: str = "",
    ) -> Optional[str]:
        """
        Fetch sales invoices with full GST details at item level.
        Uses Day Book report which works with Tally Prime.

        Args:
            from_date: Start date (DD-MM-YYYY)
            to_date: End date (DD-MM-YYYY)
            company_name: Tally company name (empty = current company)

        Returns:
            XML response with detailed sales vouchers including GST
        """
        from_dt = get_tally_date_format(from_date)
        to_dt = get_tally_date_format(to_date)

        # Company selection - Tally Prime format
        company_tag = ""
        if company_name and company_name != "##SVCURRENTCOMPANY":
            company_tag = f"<SVCURRENTCOMPANY>{company_name}</SVCURRENTCOMPANY>"

        # Day Book report - works with Tally Prime Silver
        xml_request = f"""<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <STATICVARIABLES>
                    {company_tag}
                    <SVFROMDATE>{from_dt}</SVFROMDATE>
                    <SVTODATE>{to_dt}</SVTODATE>
                </STATICVARIABLES>
                <REPORTNAME>Day Book</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>"""

        logger.info(f"Fetching vouchers from Day Book: {from_date} to {to_date}")
        response = self.send_request(xml_request)

        if response:
            logger.info(f"Received response: {len(response)} characters")

        return response

    def get_stock_items(self) -> Optional[str]:
        """
        Fetch all stock items with HSN codes.

        Returns:
            XML response with stock items
        """
        xml_request = """
<ENVELOPE>
    <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Collection</TYPE>
        <ID>StockItemsWithHSN</ID>
    </HEADER>
    <BODY>
        <DESC>
            <STATICVARIABLES>
                <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
            </STATICVARIABLES>
            <TDL>
                <TDLMESSAGE>
                    <COLLECTION NAME="StockItemsWithHSN" ISMODIFY="No" ISFIXED="No" ISINITIALIZE="No" ISOPTION="No" ISINTERNAL="No">
                        <TYPE>Stock Item</TYPE>
                        <FETCH>NAME, GUID, PARENT, BASEUNITS</FETCH>
                        <FETCH>GSTAPPLICABLE, GSTTYPEOFSUPPLY, GSTDETAILS.*</FETCH>
                        <FETCH>HSNCODE, TAXCLASSIFICATIONNAME</FETCH>
                        <FETCH>GSTDETAILS.HSNCODE, GSTDETAILS.TAXABILITY</FETCH>
                        <FETCH>GSTDETAILS.STATEWISEDETAILS.*</FETCH>
                    </COLLECTION>
                </TDLMESSAGE>
            </TDL>
        </DESC>
    </BODY>
</ENVELOPE>
"""
        logger.info("Fetching stock items with HSN codes")
        return self.send_request(xml_request)

    def get_ledgers(self) -> Optional[str]:
        """
        Fetch all ledgers (customers/parties).

        Returns:
            XML response with ledgers
        """
        xml_request = """
<ENVELOPE>
    <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Collection</TYPE>
        <ID>PartyLedgers</ID>
    </HEADER>
    <BODY>
        <DESC>
            <STATICVARIABLES>
                <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
            </STATICVARIABLES>
            <TDL>
                <TDLMESSAGE>
                    <COLLECTION NAME="PartyLedgers" ISMODIFY="No" ISFIXED="No" ISINITIALIZE="No" ISOPTION="No" ISINTERNAL="No">
                        <TYPE>Ledger</TYPE>
                        <FILTER>IsSundryDebtor</FILTER>
                        <FETCH>NAME, GUID, PARENT, ADDRESS</FETCH>
                        <FETCH>PARTYGSTIN, GSTREGISTRATIONTYPE, STATENAME</FETCH>
                        <FETCH>PINCODE, COUNTRYNAME, LEDSTATENAME</FETCH>
                        <FETCH>LEDGERPHONE, LEDGERFAX, EMAIL, EMAILCC</FETCH>
                        <FETCH>CONTACTPERSON, INCOMETAXNUMBER, PARTYGSTIN</FETCH>
                    </COLLECTION>
                    <SYSTEM TYPE="Formulae" NAME="IsSundryDebtor">$$IsSundryDebtor:$NAME</SYSTEM>
                </TDLMESSAGE>
            </TDL>
        </DESC>
    </BODY>
</ENVELOPE>
"""
        logger.info("Fetching customer ledgers")
        return self.send_request(xml_request)

    def get_company_info(self) -> Optional[str]:
        """
        Fetch current company information.

        Returns:
            XML response with company details
        """
        xml_request = """
<ENVELOPE>
    <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Data</TYPE>
        <ID>Company</ID>
    </HEADER>
    <BODY>
        <DESC>
            <STATICVARIABLES>
                <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
            </STATICVARIABLES>
        </DESC>
    </BODY>
</ENVELOPE>
"""
        logger.info("Fetching company information")
        return self.send_request(xml_request)

    def test_connection(self) -> bool:
        """
        Test connectivity to Tally.

        Returns:
            True if connected, False otherwise
        """
        # Use Stock Summary - works with Tally Prime Silver
        xml_request = """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <REPORTNAME>Stock Summary</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>"""
        response = self.send_request(xml_request)

        if response:
            # Check for valid XML response
            if "<ENVELOPE>" in response:
                logger.info("Connected to Tally (got valid XML response)")
                return True
            elif "LINEERROR" in response:
                # Even an error means we're connected
                logger.info("Connected to Tally (got error response)")
                return True
            else:
                logger.warning(f"Unexpected response: {response[:200]}")
                return True  # Still connected if we got any response

        logger.warning("Could not connect to Tally or no response received")
        return False

    def get_company_list(self) -> list:
        """
        Get list of all companies loaded in Tally.
        For Tally Prime, we get the current company from a simple request.

        Returns:
            List of company names
        """
        # Tally Prime: Get current company via Stock Summary (lightweight request)
        xml_request = """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <REPORTNAME>Stock Summary</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>"""
        response = self.send_request(xml_request)
        companies = []

        if response:
            import re
            # Pattern 1: SVCURRENTCOMPANY tag
            match = re.search(r'<SVCURRENTCOMPANY>([^<]+)</SVCURRENTCOMPANY>', response)
            if match:
                companies.append(match.group(1).strip())

            # Pattern 2: COMPANYNAME tag
            if not companies:
                matches = re.findall(r'<COMPANYNAME[^>]*>([^<]+)</COMPANYNAME>', response, re.IGNORECASE)
                if matches:
                    companies = [name.strip() for name in matches if name.strip()]

            logger.debug(f"Company found: {companies}")

        if companies:
            logger.info(f"Current company: {companies[0]}")
        else:
            logger.warning("Could not determine company name")

        return companies

    def get_active_company(self) -> str:
        """
        Get the currently active company in Tally.

        Returns:
            Active company name or empty string
        """
        xml_request = """
<ENVELOPE>
    <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Data</TYPE>
        <ID>CurrentCompanyName</ID>
    </HEADER>
    <BODY>
        <DESC>
            <STATICVARIABLES>
                <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
            </STATICVARIABLES>
            <TDL>
                <TDLMESSAGE>
                    <REPORT NAME="CurrentCompanyName">
                        <FORMS>CurrentCompanyForm</FORMS>
                    </REPORT>
                    <FORM NAME="CurrentCompanyForm">
                        <PARTS>CurrentCompanyPart</PARTS>
                    </FORM>
                    <PART NAME="CurrentCompanyPart">
                        <LINES>CurrentCompanyLine</LINES>
                    </PART>
                    <LINE NAME="CurrentCompanyLine">
                        <FIELDS>CurrentCompanyField</FIELDS>
                    </LINE>
                    <FIELD NAME="CurrentCompanyField">
                        <SET>$$CurrentCompany</SET>
                    </FIELD>
                </TDLMESSAGE>
            </TDL>
        </DESC>
    </BODY>
</ENVELOPE>
"""
        response = self.send_request(xml_request)
        if response:
            import re
            # Try to extract company name from response
            match = re.search(r'<CURRENTCOMPANYFIELD>([^<]+)</CURRENTCOMPANYFIELD>', response)
            if match:
                return match.group(1).strip()
            # Fallback - try other patterns
            match = re.search(r'>([^<>]+)</CURRENTCOMPANYFIELD>', response)
            if match:
                return match.group(1).strip()
        return ""


# Sample XML Request (for documentation)
SAMPLE_XML_REQUEST = """
<!--
Sample Tally XML Request for Sales Invoices
This request fetches all non-cancelled, non-optional sales vouchers
within the specified date range with full GST details.
-->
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
                        <BELONGSTO>Yes</BELONGSTO>
                        <FILTER>NotCancelledFilter, NotOptionalFilter</FILTER>
                        <FETCH>*, ALLINVENTORYENTRIES.*</FETCH>
                    </COLLECTION>
                    <SYSTEM TYPE="Formulae" NAME="NotCancelledFilter">
                        NOT $$IsCancelled:$MASTERID
                    </SYSTEM>
                    <SYSTEM TYPE="Formulae" NAME="NotOptionalFilter">
                        NOT $$IsOptional:$MASTERID
                    </SYSTEM>
                </TDLMESSAGE>
            </TDL>
        </DESC>
    </BODY>
</ENVELOPE>
"""

if __name__ == "__main__":
    # Test the client
    logging.basicConfig(level=logging.DEBUG)
    client = TallyClient()

    if client.test_connection():
        print("Connection successful!")
    else:
        print("Connection failed. Ensure Tally is running with XML API enabled.")
