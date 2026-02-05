"""
Test Day Book - try multiple encodings.
"""
import requests
import re

TALLY_URL = "http://localhost:9000"

def decode_response(response):
    """Try multiple encodings to decode the response."""
    for encoding in ['utf-8', 'utf-16', 'utf-16-le', 'utf-16-be']:
        try:
            text = response.content.decode(encoding)
            if '<ENVELOPE>' in text or '<RESPONSE>' in text:
                return text, encoding
        except (UnicodeDecodeError, UnicodeError):
            continue
    # Fallback
    return response.text, 'auto'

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
            timeout=120
        )
        print(f"Status: {resp.status_code}")
        print(f"Raw bytes: {len(resp.content)}")

        text, encoding = decode_response(resp)
        print(f"Encoding: {encoding}")

        if "LINEERROR" in text:
            error = re.search(r'<LINEERROR>([^<]+)</LINEERROR>', text)
            if error:
                print(f"ERROR: {error.group(1)}")
            return None
        elif '<ENVELOPE>' in text and len(text) > 1000:
            print(f"SUCCESS! Response length: {len(text)} chars")

            # Count vouchers
            vouchers = re.findall(r'VCHTYPE="([^"]*)"', text)
            print(f"Total vouchers: {len(vouchers)}")

            # Count Sales
            sales = [v for v in vouchers if v.upper() == "SALES"]
            print(f"Sales vouchers: {len(sales)}")

            # Find company
            company = re.search(r'<SVCURRENTCOMPANY>([^<]+)</SVCURRENTCOMPANY>', text)
            if company:
                print(f"Company: {company.group(1)}")

            return text
        else:
            print(f"Response ({len(text)} chars)")
            # Show first 200 chars for debugging
            preview = text[:200].replace('\n', ' ').replace('\r', '')
            print(f"Preview: {preview}")
            return None
    except Exception as e:
        print(f"Exception: {e}")
        import traceback
        traceback.print_exc()
        return None

# Test 1: Day Book WITHOUT dates (use Tally's current GUI range - should have 620 entries)
result1 = test_request("Day Book (Use Tally's current range)", """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <REPORTNAME>Day Book</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>""")

# Test 2: Day Book with dates
result2 = test_request("Day Book (Apr 2025 - Feb 2026)", """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <STATICVARIABLES>
                    <SVFROMDATE>20250401</SVFROMDATE>
                    <SVTODATE>20260205</SVTODATE>
                </STATICVARIABLES>
                <REPORTNAME>Day Book</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>""")

# Test 3: Day Book with company name
result3 = test_request("Day Book with Company HIRAN BATH INDIA", """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <TALLYREQUEST>Export Data</TALLYREQUEST>
    </HEADER>
    <BODY>
        <EXPORTDATA>
            <REQUESTDESC>
                <STATICVARIABLES>
                    <SVCURRENTCOMPANY>HIRAN BATH INDIA</SVCURRENTCOMPANY>
                    <SVFROMDATE>20250401</SVFROMDATE>
                    <SVTODATE>20260205</SVTODATE>
                </STATICVARIABLES>
                <REPORTNAME>Day Book</REPORTNAME>
            </REQUESTDESC>
        </EXPORTDATA>
    </BODY>
</ENVELOPE>""")

# Test 4: Stock Summary
result4 = test_request("Stock Summary (connection test)", """<?xml version="1.0" encoding="UTF-8"?>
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

print("\n" + "="*60)
print("RESULTS")
print("="*60)

best_result = result1 or result2 or result3
if best_result:
    with open("daybook_response.xml", "w", encoding="utf-8") as f:
        f.write(best_result)
    print("\nSaved successful response to: daybook_response.xml")
    print("\nNow close any Excel files and run:")
    print("  install_and_run.bat")
else:
    print("\nNo Day Book data retrieved!")
    print("\nPlease verify in Tally:")
    print("1. Company 'HIRAN BATH INDIA' is fully open")
    print("2. Go to Gateway > Display > Day Book - can you see entries?")
    print("3. What date range shows in Day Book?")
