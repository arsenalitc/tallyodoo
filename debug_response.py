"""
Debug script to analyze Tally response and count vouchers.
"""
import requests
import re

TALLY_URL = "http://localhost:9000"

def get_current_company():
    """Get the currently open company in Tally."""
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

    try:
        resp = requests.post(TALLY_URL, data=xml_request.encode('utf-8'),
                             headers={"Content-Type": "application/xml"}, timeout=30)
        text = resp.text

        # Find company name
        match = re.search(r'<SVCURRENTCOMPANY>([^<]+)</SVCURRENTCOMPANY>', text)
        if match:
            return match.group(1)

        # Try alternate pattern
        match = re.search(r'<COMPANYNAME>([^<]+)</COMPANYNAME>', text)
        if match:
            return match.group(1)

    except Exception as e:
        print(f"Error getting company: {e}")

    return "Unknown"


def test_date_range(from_date, to_date, label):
    print(f"\n{'='*60}")
    print(f"Testing: {label}")
    print(f"Date Range: {from_date} to {to_date}")
    print("="*60)

    xml_request = f"""<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <STATICVARIABLES>
                    <SVFROMDATE>{from_date}</SVFROMDATE>
                    <SVTODATE>{to_date}</SVTODATE>
                </STATICVARIABLES>
                <REPORTNAME>Day Book</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>"""

    try:
        resp = requests.post(TALLY_URL, data=xml_request.encode('utf-8'),
                             headers={"Content-Type": "application/xml"}, timeout=120)
        text = resp.text

        print(f"Response length: {len(text)} characters")

        # Count all vouchers by type
        all_vouchers = re.findall(r'VCHTYPE="([^"]*)"', text)
        print(f"Total VOUCHER tags: {len(all_vouchers)}")

        # Count by type
        voucher_types = {}
        for vtype in all_vouchers:
            voucher_types[vtype] = voucher_types.get(vtype, 0) + 1

        if voucher_types:
            print("\nBy voucher type:")
            for vtype, count in sorted(voucher_types.items(), key=lambda x: -x[1]):
                print(f"  {vtype}: {count}")

        # Sales count
        sales_count = voucher_types.get("Sales", 0)
        print(f"\n*** SALES INVOICES: {sales_count} ***")

        # Check dates
        dates = re.findall(r'<DATE>(\d{8})</DATE>', text)
        if dates:
            unique_dates = sorted(set(dates))
            print(f"Data date range: {unique_dates[0]} to {unique_dates[-1]}")

        return sales_count, text

    except Exception as e:
        print(f"Error: {e}")
        return 0, ""


# Test different date ranges
print("\n" + "="*60)
print("TALLY DATA ANALYSIS")
print("="*60)

# Get and display current company
company = get_current_company()
print(f"\n*** CURRENT COMPANY IN TALLY: {company} ***")
print("(Make sure this is the correct company!)\n")

# FY 2024-25 (April 2024 - March 2025)
count1, text1 = test_date_range("20240401", "20250331", "FY 2024-25 (Apr 2024 - Mar 2025)")

# FY 2025-26 (April 2025 - Feb 2026)
count2, text2 = test_date_range("20250401", "20260205", "FY 2025-26 (Apr 2025 - Feb 2026)")

# Last 30 days
count3, text3 = test_date_range("20260101", "20260205", "Jan 2026 - Feb 2026")

# Save the response with most data
if count1 >= count2 and count1 >= count3:
    best_text = text1
    best_label = "FY 2024-25"
elif count2 >= count1 and count2 >= count3:
    best_text = text2
    best_label = "FY 2025-26"
else:
    best_text = text3
    best_label = "Jan-Feb 2026"

if best_text:
    with open("tally_response_debug.xml", "w", encoding="utf-8") as f:
        f.write(best_text)
    print(f"\nSaved response ({best_label}) to: tally_response_debug.xml")

print("\n" + "="*60)
print("RECOMMENDATION:")
if count1 > count2:
    print(f"Use FY 2024-25 date range - has {count1} sales invoices")
    print("Edit install_and_run.bat:")
    print("  set FROM_DATE=01-04-2024")
    print("  set TO_DATE=31-03-2025")
elif count2 > 0:
    print(f"FY 2025-26 has {count2} sales invoices")
else:
    print("Check if dates are correct or if data exists in Tally")
print("="*60)
