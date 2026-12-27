"""Resolve and download the 4 authoritative Indian IT & DPDP legal documents."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/pdf,*/*;q=0.8",
}

def find_pdf_links(client: httpx.Client, page_url: str, label: str) -> list[str]:
    print(f"\n=== Checking {label}: {page_url} ===")
    try:
        r = client.get(page_url, follow_redirects=True, timeout=25)
        print(f"  Status: {r.status_code}, Final URL: {r.url}, Type: {r.headers.get('content-type')}")
        if "pdf" in r.headers.get("content-type", "").lower() or r.content[:5] == b"%PDF-":
            return [str(r.url)]
        soup = BeautifulSoup(r.text, "html.parser")
        links = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            text = " ".join(a.get_text(" ", strip=True).split())
            if ".pdf" in href.lower() or "bitstream" in href.lower():
                full = urljoin(str(r.url), href)
                links.append(f"{text[:80]} => {full}")
        for item in links[:15]:
            print(f"  PDF: {item}")
        return links
    except Exception as exc:
        print(f"  ERROR: {exc}")
        return []


def main() -> None:
    pages = [
        ("IT_ACT_2000_PDF", "https://www.indiacode.nic.in/bitstream/123456789/1999/3/A2000-21.pdf"),
        ("IT_ACT_2000_PAGE", "https://www.indiacode.nic.in/handle/123456789/1999"),
        ("DPDP_ACT_2023_MEITY", "https://www.meity.gov.in/documents/act-and-policies"),
        ("DPDP_ACT_2023_REDIRECT", "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEWwXDuS0GXblOqTwGW8jk6GKLWOy0qOD7zvbfzzHyaWR9ulHaAjrS651A29zQOn64HKMWMvE3YURn_h-is5mfw_eh3w1c8NHhfVWq5k9ct4DArVpRRUenkTBzuL_ixuRkzJNy9RiIwmqS3IueHOpJr04o-dowQUQr6XFxz1HZJjq0bnkkUDW7-mq8="),
        ("DPDP_RULES_2025_REDIRECT", "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQG7aKoR-VtoUYKEQzgyHzS5IPa07cc-vyMYauJQhKVo2giyERz7kLYzRXPZLL6TqIuxcdzHNg_9iQ9whYA93vsptXlocxX8lAk7lsdiwv0B-Uj278BIrYBT1dk_cTzC-v95Z2mC-IGKikxE8EFEp4vKb5RYDtVYjiplEQojo_v5kERJ4mzzgo9rqyw="),
        ("IT_RULES_2021_REDIRECT", "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFW6ZnYTe4osax9erpIGDNf0yEuohJMQ9aptNttvCGIKJUl2YIEApIEwCudP8A9iot6XrgPK7IPTdXhiSf_oY7lszZW1ZuIcB8oxCn6ZkvARykSmyQwItQlfqE5HXFRw5IEXITlKWvS_5rxz9NMiWrZ0_JZoYmuGPenSb84LA7wX8XtZ6jo77ID8zcIcamRqeexWT95RWy_a32KZad_5YXid2EBb5dk75zaYjMbNYbfGWM7itfVYgBjZMoRDWJb9jMXTm7bGtKMlMXkgV8d0EIhtym2NbvU8JXrWsU="),
        ("DPDP_ACT_INDIACODE", "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHTQxBqZKZcH4pWNGsGXsx6wpfZQX7iqtGbchtCXkpS7GmJTDFuyLKqjN_4M0YC0sHkgFeNkdS1nBIRmNq8DTP--VAI7AWtBP2hab_MKGSoQ_4EMA3PFP308k1RgWCmQHSO40IBRPOBEGgAlWTANmB17J-zK42L99PlQxs="),
    ]
    with httpx.Client(headers=HEADERS, verify=True) as client:
        for label, url in pages:
            find_pdf_links(client, url, label)


if __name__ == "__main__":
    main()
