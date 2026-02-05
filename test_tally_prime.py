"""
Test script for Tally Prime connectivity and data export.
This tests multiple XML request formats to find what works.
"""
import requests

TALLY_URL = "http://localhost:9000"

def test_request(name, xml):
    """Send request and show result."""
    print(f"\n{'='*60}")
    print(f"TEST: {name}")
    print('='*60)
    try:
        resp = requests.post(
            TALLY_URL,
            data=xml.encode('utf-8'),
            headers={"Content-Type": "application/xml"},
            timeout=60
        )
        print(f"Status: {resp.status_code}")

        text = resp.text
        if "LINEERROR" in text:
            import re
            error = re.search(r'<LINEERROR>([^<]+)</LINEERROR>', text)
            if error:
                print(f"ERROR: {error.group(1)}")
        elif len(text) > 500:
            print(f"SUCCESS! Response length: {len(text)} chars")
            print(f"Preview: {text[:500]}...")
            return True
        else:
            print(f"Response: {text}")
            if "VOUCHER" in text.upper() or "COMPANY" in text.upper():
                return True
    except Exception as e:
        print(f"Exception: {e}")
    return False

# Test 1: List Companies (Tally Prime format)
test_request("List Companies (Prime)", """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <REPORTNAME>List of Companies</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>""")

# Test 2: Day Book
test_request("Day Book", """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <STATICVARIABLES>
                    <SVFROMDATE>20240401</SVFROMDATE>
                    <SVTODATE>20250331</SVTODATE>
                </STATICVARIABLES>
                <REPORTNAME>Day Book</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>""")

# Test 3: Sales Register
test_request("Sales Register", """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <STATICVARIABLES>
                    <SVFROMDATE>20240401</SVFROMDATE>
                    <SVTODATE>20250331</SVTODATE>
                </STATICVARIABLES>
                <REPORTNAME>Sales Register</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>""")

# Test 4: Voucher Register
test_request("Voucher Register", """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <STATICVARIABLES>
                    <SVFROMDATE>20240401</SVFROMDATE>
                    <SVTODATE>20250331</SVTODATE>
                </STATICVARIABLES>
                <REPORTNAME>Voucher Register</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>""")

# Test 5: Stock Summary
test_request("Stock Summary", """<?xml version="1.0" encoding="UTF-8"?>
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
</ENVELOPE>""")

# Test 6: Ledger (Party list)
test_request("List of Ledgers", """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <REPORTNAME>List of Ledgers</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>""")

# Test 7: TDL Collection method
test_request("TDL Sales Collection", """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Collection</TYPE>
        <ID>SalesVch</ID>
    </HEADER>
    <BODY>
        <DESC>
            <STATICVARIABLES>
                <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
                <SVFROMDATE>20240401</SVFROMDATE>
                <SVTODATE>20250331</SVTODATE>
            </STATICVARIABLES>
            <TDL>
                <TDLMESSAGE>
                    <COLLECTION NAME="SalesVch">
                        <TYPE>Voucher</TYPE>
                        <FILTER>SalesFlt</FILTER>
                        <FETCH>VOUCHERNUMBER, DATE, PARTYNAME, AMOUNT</FETCH>
                    </COLLECTION>
                    <SYSTEM TYPE="Formulae" NAME="SalesFlt">$$VchTypeSales:$VOUCHERTYPENAME</SYSTEM>
                </TDLMESSAGE>
            </TDL>
        </DESC>
    </BODY>
</ENVELOPE>""")

# Test 8: Simple object export
test_request("Ledger Master Export", """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Data</TYPE>
        <ID>All Masters</ID>
    </HEADER>
    <BODY>
        <DESC>
            <STATICVARIABLES>
                <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
            </STATICVARIABLES>
        </DESC>
    </BODY>
</ENVELOPE>""")

print("\n" + "="*60)
print("TEST COMPLETE")
print("="*60)
print("\nCopy the results above and share them.")
