"""
Simple test to see raw Tally response.
"""
import requests

TALLY_URL = "http://localhost:9000"

# Very simple request - just get company info
xml_request = """<?xml version="1.0" encoding="UTF-8"?>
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
</ENVELOPE>"""

print("Testing Tally connection...")
print(f"URL: {TALLY_URL}")
print()

try:
    resp = requests.post(
        TALLY_URL,
        data=xml_request.encode('utf-8'),
        headers={"Content-Type": "application/xml"},
        timeout=30
    )

    print(f"Status Code: {resp.status_code}")
    print(f"Response Encoding: {resp.encoding}")
    print(f"Content-Type: {resp.headers.get('Content-Type', 'N/A')}")
    print(f"Response Length: {len(resp.content)} bytes")
    print()

    # Try different encodings
    print("=" * 60)
    print("RAW RESPONSE (first 2000 chars):")
    print("=" * 60)

    # Try UTF-16 (common for Tally)
    try:
        text = resp.content.decode('utf-16')
        print("[Decoded as UTF-16]")
        print(text[:2000])
    except:
        # Try UTF-8
        try:
            text = resp.content.decode('utf-8')
            print("[Decoded as UTF-8]")
            print(text[:2000])
        except:
            # Try latin-1
            text = resp.content.decode('latin-1')
            print("[Decoded as Latin-1]")
            print(text[:2000])

    # Save raw bytes
    with open("tally_raw_response.bin", "wb") as f:
        f.write(resp.content)
    print("\nRaw response saved to: tally_raw_response.bin")

except Exception as e:
    print(f"ERROR: {e}")
