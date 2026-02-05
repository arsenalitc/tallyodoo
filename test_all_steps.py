"""
Comprehensive Tally Test Script
================================
This script tests all the approaches we tried to connect to Tally Prime Silver.
Run this to diagnose connectivity issues.

Usage: venv\Scripts\python.exe test_all_steps.py
"""
import requests
import re
import sys

TALLY_URL = "http://localhost:9000"
COMPANY_NAME = "HIRAN BATH INDIA"

print("=" * 70)
print("  TALLY PRIME SILVER - COMPREHENSIVE TEST SCRIPT")
print("=" * 70)
print(f"\nTally URL: {TALLY_URL}")
print(f"Company: {COMPANY_NAME}")
print()

# ============================================================
# STEP 1: Basic Connectivity Test
# ============================================================
print("\n" + "=" * 70)
print("STEP 1: BASIC CONNECTIVITY TEST")
print("=" * 70)

try:
    resp = requests.get(TALLY_URL, timeout=5)
    print(f"✓ Tally server is responding on port 9000")
    print(f"  Status: {resp.status_code}")
except requests.exceptions.ConnectionError:
    print(f"✗ FAILED: Cannot connect to {TALLY_URL}")
    print("  Make sure Tally is running and the server is enabled")
    print("\n  In Tally: F12 > Configure > Enable Tally Server")
    sys.exit(1)
except Exception as e:
    print(f"✗ Error: {e}")

# ============================================================
# STEP 2: Check Raw Response Encoding
# ============================================================
print("\n" + "=" * 70)
print("STEP 2: CHECK RESPONSE ENCODING")
print("=" * 70)

test_xml = """<?xml version="1.0" encoding="UTF-8"?>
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

try:
    resp = requests.post(TALLY_URL, data=test_xml.encode('utf-8'),
                        headers={"Content-Type": "application/xml"}, timeout=30)

    print(f"Response Status: {resp.status_code}")
    print(f"Content-Type: {resp.headers.get('Content-Type', 'not set')}")
    print(f"Raw bytes: {len(resp.content)}")

    # Check first few bytes
    first_bytes = resp.content[:20]
    print(f"First 20 bytes (hex): {first_bytes.hex(' ')}")

    if first_bytes == b'?' * 20 or b'3f3f3f3f' in first_bytes.hex():
        print("\n✗ PROBLEM: Tally is returning '???' characters!")
        print("  This means the XML API is not properly enabled.")
        print("\n  SOLUTION:")
        print("  1. Close Tally completely")
        print("  2. Open tally.ini and add: [Tally Server]\\nPort=9000")
        print("  3. Restart Tally and open your company")
        print("  4. F12 > Configure > Client/Server Configuration")
        encoding_ok = False
    else:
        print("✓ Response contains actual data (not just question marks)")
        encoding_ok = True

except Exception as e:
    print(f"✗ Error: {e}")
    encoding_ok = False

if not encoding_ok:
    print("\n" + "!" * 70)
    print("STOPPING: Fix the encoding issue before continuing")
    print("!" * 70)
    sys.exit(1)

# ============================================================
# STEP 3: Try Different Encodings
# ============================================================
print("\n" + "=" * 70)
print("STEP 3: DECODE RESPONSE")
print("=" * 70)

def decode_response(response):
    """Try multiple encodings."""
    for encoding in ['utf-8', 'utf-16', 'utf-16-le', 'utf-16-be', 'latin-1']:
        try:
            text = response.content.decode(encoding)
            if '<ENVELOPE>' in text or '<RESPONSE>' in text:
                return text, encoding
        except:
            continue
    return response.text, 'auto'

text, encoding = decode_response(resp)
print(f"Decoded using: {encoding}")
print(f"Contains <ENVELOPE>: {'Yes' if '<ENVELOPE>' in text else 'No'}")

if '<ENVELOPE>' in text:
    print("✓ Valid XML response received")
else:
    print("✗ No valid XML in response")

# ============================================================
# STEP 4: Test All Report Types
# ============================================================
print("\n" + "=" * 70)
print("STEP 4: TEST ALL REPORT TYPES")
print("=" * 70)

def test_report(name, xml):
    """Test a report and return results."""
    try:
        resp = requests.post(TALLY_URL, data=xml.encode('utf-8'),
                            headers={"Content-Type": "application/xml"}, timeout=60)
        text, enc = decode_response(resp)

        if "LINEERROR" in text:
            error = re.search(r'<LINEERROR>([^<]+)</LINEERROR>', text)
            return "ERROR", error.group(1) if error else "Unknown error", 0
        elif '<ENVELOPE>' in text and len(text) > 500:
            vouchers = len(re.findall(r'VCHTYPE="([^"]*)"', text))
            return "SUCCESS", f"{len(text)} chars", vouchers
        else:
            return "EMPTY", f"{len(text)} chars", 0
    except Exception as e:
        return "FAILED", str(e), 0

reports = {
    "Stock Summary": """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER><TALLYREQUEST>Export Data</TALLYREQUEST></HEADER>
    <BODY><EXPORTDATA><REQUESTDESC>
        <REPORTNAME>Stock Summary</REPORTNAME>
    </REQUESTDESC></EXPORTDATA></BODY>
</ENVELOPE>""",

    "Day Book (no dates)": """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER><TALLYREQUEST>Export Data</TALLYREQUEST></HEADER>
    <BODY><EXPORTDATA><REQUESTDESC>
        <REPORTNAME>Day Book</REPORTNAME>
    </REQUESTDESC></EXPORTDATA></BODY>
</ENVELOPE>""",

    "Day Book (Apr 2025)": """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER><TALLYREQUEST>Export Data</TALLYREQUEST></HEADER>
    <BODY><EXPORTDATA><REQUESTDESC>
        <STATICVARIABLES>
            <SVFROMDATE>20250401</SVFROMDATE>
            <SVTODATE>20260205</SVTODATE>
        </STATICVARIABLES>
        <REPORTNAME>Day Book</REPORTNAME>
    </REQUESTDESC></EXPORTDATA></BODY>
</ENVELOPE>""",

    "Day Book (with company)": f"""<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER><TALLYREQUEST>Export Data</TALLYREQUEST></HEADER>
    <BODY><EXPORTDATA><REQUESTDESC>
        <STATICVARIABLES>
            <SVCURRENTCOMPANY>{COMPANY_NAME}</SVCURRENTCOMPANY>
            <SVFROMDATE>20250401</SVFROMDATE>
            <SVTODATE>20260205</SVTODATE>
        </STATICVARIABLES>
        <REPORTNAME>Day Book</REPORTNAME>
    </REQUESTDESC></EXPORTDATA></BODY>
</ENVELOPE>""",

    "Sales Register": """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER><TALLYREQUEST>Export Data</TALLYREQUEST></HEADER>
    <BODY><EXPORTDATA><REQUESTDESC>
        <STATICVARIABLES>
            <SVFROMDATE>20250401</SVFROMDATE>
            <SVTODATE>20260205</SVTODATE>
        </STATICVARIABLES>
        <REPORTNAME>Sales Register</REPORTNAME>
    </REQUESTDESC></EXPORTDATA></BODY>
</ENVELOPE>""",

    "Voucher Register": """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER><TALLYREQUEST>Export Data</TALLYREQUEST></HEADER>
    <BODY><EXPORTDATA><REQUESTDESC>
        <STATICVARIABLES>
            <SVFROMDATE>20250401</SVFROMDATE>
            <SVTODATE>20260205</SVTODATE>
        </STATICVARIABLES>
        <REPORTNAME>Voucher Register</REPORTNAME>
    </REQUESTDESC></EXPORTDATA></BODY>
</ENVELOPE>""",

    "List of Companies": """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER><TALLYREQUEST>Export Data</TALLYREQUEST></HEADER>
    <BODY><EXPORTDATA><REQUESTDESC>
        <REPORTNAME>List of Companies</REPORTNAME>
    </REQUESTDESC></EXPORTDATA></BODY>
</ENVELOPE>""",

    "List of Ledgers": """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER><TALLYREQUEST>Export Data</TALLYREQUEST></HEADER>
    <BODY><EXPORTDATA><REQUESTDESC>
        <REPORTNAME>List of Ledgers</REPORTNAME>
    </REQUESTDESC></EXPORTDATA></BODY>
</ENVELOPE>""",

    "TDL Collection (Sales)": """<?xml version="1.0" encoding="UTF-8"?>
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
                <SVFROMDATE>20250401</SVFROMDATE>
                <SVTODATE>20260205</SVTODATE>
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
</ENVELOPE>""",
}

print("\nTesting reports...")
print("-" * 70)
print(f"{'Report Name':<30} {'Status':<10} {'Details':<20} {'Vouchers'}")
print("-" * 70)

successful_reports = []
for name, xml in reports.items():
    status, details, vouchers = test_report(name, xml)

    if status == "SUCCESS":
        marker = "✓"
        successful_reports.append(name)
    elif status == "ERROR":
        marker = "✗"
    else:
        marker = "○"

    voucher_str = str(vouchers) if vouchers > 0 else ""
    print(f"{marker} {name:<28} {status:<10} {details:<20} {voucher_str}")

print("-" * 70)

# ============================================================
# STEP 5: Extract Data from Best Working Report
# ============================================================
print("\n" + "=" * 70)
print("STEP 5: EXTRACT SAMPLE DATA")
print("=" * 70)

if "Day Book (Apr 2025)" in successful_reports or "Day Book (no dates)" in successful_reports:
    # Use Day Book
    report_name = "Day Book (Apr 2025)" if "Day Book (Apr 2025)" in successful_reports else "Day Book (no dates)"
    xml = reports[report_name]

    print(f"Using: {report_name}")

    resp = requests.post(TALLY_URL, data=xml.encode('utf-8'),
                        headers={"Content-Type": "application/xml"}, timeout=120)
    text, enc = decode_response(resp)

    # Count vouchers by type
    voucher_types = re.findall(r'VCHTYPE="([^"]*)"', text)
    type_counts = {}
    for vt in voucher_types:
        type_counts[vt] = type_counts.get(vt, 0) + 1

    print(f"\nTotal vouchers: {len(voucher_types)}")
    if type_counts:
        print("\nBy type:")
        for vt, count in sorted(type_counts.items(), key=lambda x: -x[1]):
            print(f"  {vt}: {count}")

    # Find company name
    company = re.search(r'<SVCURRENTCOMPANY>([^<]+)</SVCURRENTCOMPANY>', text)
    if company:
        print(f"\nCompany: {company.group(1)}")

    # Find party names (customers)
    parties = set(re.findall(r'<PARTYNAME>([^<]+)</PARTYNAME>', text))
    if parties:
        print(f"\nUnique customers: {len(parties)}")
        print("Sample customers:")
        for p in list(parties)[:5]:
            print(f"  - {p}")

    # Save response
    with open("successful_response.xml", "w", encoding="utf-8") as f:
        f.write(text)
    print(f"\n✓ Full response saved to: successful_response.xml")

else:
    print("No Day Book data available. Check the report test results above.")

# ============================================================
# SUMMARY
# ============================================================
print("\n" + "=" * 70)
print("SUMMARY")
print("=" * 70)

if successful_reports:
    print(f"\n✓ {len(successful_reports)} reports working:")
    for r in successful_reports:
        print(f"  - {r}")

    print("\n" + "-" * 70)
    print("NEXT STEP: Run the migration")
    print("-" * 70)
    print("\n  install_and_run.bat")
    print("\n  Or manually:")
    print("  venv\\Scripts\\python.exe run.py --from-date 01-04-2025 --to-date 05-02-2026")
else:
    print("\n✗ No reports returned data!")
    print("\nTROUBLESHOOTING:")
    print("1. Restart Tally and open HIRAN BATH INDIA company")
    print("2. F12 > Configure > Enable Server")
    print("3. Check if port 9000 is blocked: netstat -ano | findstr :9000")
    print("4. Try different port in Tally and update TALLY_URL in this script")

print("\n" + "=" * 70)
