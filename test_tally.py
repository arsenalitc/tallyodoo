"""
Simple test script to debug Tally connection.
Run this to test if Tally is responding.
"""
import requests

TALLY_URL = "http://localhost:9000"

# Simple test request - list companies
test_xml = """<?xml version="1.0" encoding="UTF-8"?>
<ENVELOPE>
    <HEADER>
        <VERSION>1</VERSION>
        <TALLYREQUEST>Export</TALLYREQUEST>
        <TYPE>Data</TYPE>
        <ID>List of Companies</ID>
    </HEADER>
    <BODY>
        <DESC>
            <STATICVARIABLES>
                <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
            </STATICVARIABLES>
        </DESC>
    </BODY>
</ENVELOPE>"""

print("=" * 60)
print("TALLY CONNECTION TEST")
print("=" * 60)
print(f"\nTesting connection to: {TALLY_URL}")
print()

# Test 1: Simple GET
print("[Test 1] Simple GET request...")
try:
    resp = requests.get(TALLY_URL, timeout=10)
    print(f"  Status: {resp.status_code}")
    print(f"  Response: {resp.text[:200]}")
except Exception as e:
    print(f"  Error: {e}")

print()

# Test 2: POST without auth
print("[Test 2] POST without authentication...")
try:
    resp = requests.post(
        TALLY_URL,
        data=test_xml.encode('utf-8'),
        headers={"Content-Type": "application/xml"},
        timeout=30
    )
    print(f"  Status: {resp.status_code}")
    print(f"  Response length: {len(resp.text)} chars")
    if "COMPANYNAME" in resp.text or "COMPANY" in resp.text:
        print("  SUCCESS! Found company data.")
        # Extract company names
        import re
        companies = re.findall(r'<COMPANYNAME[^>]*>([^<]+)</COMPANYNAME>', resp.text)
        if companies:
            print(f"  Companies found: {companies}")
        else:
            # Try other patterns
            companies = re.findall(r'<NAME[^>]*>([^<]+)</NAME>', resp.text)
            if companies:
                print(f"  Names found: {companies[:5]}")
    else:
        print(f"  Response preview: {resp.text[:500]}")
except Exception as e:
    print(f"  Error: {e}")

print()

# Test 3: POST with auth (if needed)
print("[Test 3] POST with authentication (user='a', pass='a')...")
try:
    resp = requests.post(
        TALLY_URL,
        data=test_xml.encode('utf-8'),
        headers={"Content-Type": "application/xml"},
        auth=("a", "a"),
        timeout=30
    )
    print(f"  Status: {resp.status_code}")
    print(f"  Response length: {len(resp.text)} chars")
    if "COMPANYNAME" in resp.text or "COMPANY" in resp.text:
        print("  SUCCESS with auth!")
    else:
        print(f"  Response preview: {resp.text[:300]}")
except Exception as e:
    print(f"  Error: {e}")

print()
print("=" * 60)
print("TEST COMPLETE")
print("=" * 60)
