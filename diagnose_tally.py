"""
Diagnose Tally response encoding.
"""
import requests

TALLY_URL = "http://localhost:9000"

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

print("Sending request to Tally...")
resp = requests.post(
    TALLY_URL,
    data=xml_request.encode('utf-8'),
    headers={"Content-Type": "application/xml"},
    timeout=30
)

print(f"Status: {resp.status_code}")
print(f"Content-Type header: {resp.headers.get('Content-Type', 'not set')}")
print(f"Raw bytes length: {len(resp.content)}")

# Show first 100 bytes as hex
print(f"\nFirst 100 bytes (hex):")
print(resp.content[:100].hex(' '))

# Show first 100 bytes as repr
print(f"\nFirst 100 bytes (repr):")
print(repr(resp.content[:100]))

# Save raw bytes
with open("tally_raw.bin", "wb") as f:
    f.write(resp.content)
print(f"\nRaw bytes saved to: tally_raw.bin")

# Try various decodings
print("\n" + "="*60)
print("TRYING DIFFERENT ENCODINGS:")
print("="*60)

encodings = [
    'utf-8', 'utf-16', 'utf-16-le', 'utf-16-be',
    'ascii', 'latin-1', 'cp1252', 'iso-8859-1',
    'utf-8-sig', 'utf-16-le-sig'
]

for enc in encodings:
    try:
        text = resp.content.decode(enc)
        # Check if it looks like XML
        if '<' in text and '>' in text:
            print(f"\n{enc}: SUCCESS - contains XML tags")
            print(f"  First 200 chars: {text[:200]}")
        else:
            print(f"{enc}: decoded but no XML tags found")
    except Exception as e:
        print(f"{enc}: FAILED - {type(e).__name__}")

# Check if it might be compressed
print("\n" + "="*60)
print("CHECKING FOR COMPRESSION:")
print("="*60)

first_bytes = resp.content[:4]
if first_bytes[:2] == b'\x1f\x8b':
    print("Response appears to be GZIP compressed!")
    import gzip
    try:
        decompressed = gzip.decompress(resp.content)
        print(f"Decompressed: {decompressed[:500]}")
    except:
        print("Failed to decompress as gzip")
elif first_bytes[:4] == b'PK\x03\x04':
    print("Response appears to be ZIP compressed!")
else:
    print(f"First 4 bytes: {first_bytes.hex()} - not standard compression")

print("\n" + "="*60)
print("WHAT TO DO NEXT:")
print("="*60)
print("Share the output above - especially the 'First 100 bytes (hex)' line")
print("This will help identify the encoding Tally Prime is using.")
