"""Download the 4 authoritative Indian IT & DPDP legal PDFs and verify integrity."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "corpus" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/pdf,text/html,*/*;q=0.8",
}

CANDIDATES = [
    (
        "dpdp_act_2023.pdf",
        "DPDP_ACT_2023",
        [
            "https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf",
        ],
    ),
    (
        "dpdp_rules_2025.pdf",
        "DPDP_RULES_2025",
        [
            "https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf",
        ],
    ),
    (
        "it_act_2000.pdf",
        "IT_ACT_2000",
        [
            "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEcNU8RshnpzCd-ohPJ6HjvUIsdm-y8MF8r731XCTHl6PpMEZ-l6VptOThObEMABmwLVTTIFZlFzq3u_Venprq7iAQaCVtJboDYk-BF3mSWcnTwSzaJXnlQ9Cwxg8Yv7V2IRBMnyscRCMUTz5vDhyGXTPn4j4M=",
            "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHQjNDj3JH3KBpRuVZo9pQ50vXiXumAqoVeNTovrH-eeBXzPNSe1se2t3oC4OS4a6jk5Dse193WeHLY1pIpF-vVnctd_0fP0L7SV6nv9B27vR0UzaLpddOT7-4veaNdB_eWYCoYuj70nkEBnmIjZri2vO34k1AP7BQuR9BZDIwX-Fm0B8_uUg==",
        ],
    ),
    (
        "it_rules_2021.pdf",
        "IT_RULES_2021",
        [
            "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHIJ6ibZtwVRoXsc9w5WS1BzbajVek8xWUskMEX-c6iaurINHTi0QxBurdkCOOcmUJHR0IG2Z2ae6kAFAuWnLvhqVIt3VtZStgD74x6c4wdkV2t_KjD3YBJxpiJ7KbkDwSqR_ww2N2-B7LeB7KA0uKybRvzzw6bEtgbguL9xkdIZrpZgsaYdx2ZbMxAqOJYvrsLDoj0u_XiJQS06fItuHR7nEusnkW9dGrbhMSNRk=",
            "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEJMPA6sOsVndTC4XDDaQhTYI-xKJAL5ZUv4oNx89OqrXhktwMMK584cS1Z5xyUy9OBw2c6D0EDUXncwm_fDc1SmWOwl8ITbh7EIwbFMIJ9WEaHoOTD8uRFgbiRv4qks7LocoUtb1JAUgioml9n_uq45i48-tdo0ULkV4Sg1f1ifV-YnZc4SzLAF45nJ92_VqRQlbru5Z8pI_VmF9k9HW20LSJ71X0r-EgHQwuR4y3T1J7HUc3V2oY=",
            "https://www.meity.gov.in/file-manager/downloadfile/IT%20(Intermediary%20Guidelines%20and%20Digital%20Media%20Ethics%20Code)%20Rules,%202021%20English.pdf",
            "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHHCYsg77rvlQxChd6X1ujFelP3FCCdiG10Wv0QCdQZsaJkyKghK0PZEAsTCDoPV2Kxc6lfKQK8Aw6QUu6RGZOa3t5t6G8ZqH07bjRHaOsjhfqQ2PV3_unZEOdPaNSJXZDAbh6_qP3fY1C2tX2veZYyZfjflUwqyDacU3-79oNanBaCN4OxQZByqCcvEI1KY-Nx6D4e6dk0dhD7QQtkuhTj3JVdIXRVU75RjslY_RHOuZK1XNSZ2uUND3yuwNo0FC9RF97Sva4ISg1FQHuPgKE=",
            "https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFHqHjpVX5OiH9nVgFWgVvH2ETPGY1T5TqJDcVFKDd_CX5ZX_xYcPXV_L0zOj3b4qyY_CV6ebP0n0qNGWhpMGYqxI4Rl4ZCeDTtKWBf2AlE2iqYryEBGLBncZk1OSrWKTThm6rwav0LnVbP8CspLSfmEkwR7Z0LV9qNKnDAojTbxqYuTPcmnYHx0btxYJJaaPDt7TY7OtcNHGhUeRYFGp-QG3i5fmQ86xtt",
        ],
    ),
]


def main() -> None:
    results = []
    with httpx.Client(headers=HEADERS, verify=True, timeout=45.0) as client:
        for filename, code, urls in CANDIDATES:
            saved = False
            for url in urls:
                try:
                    r = client.get(url, follow_redirects=True)
                    ct = r.headers.get("content-type", "")
                    is_pdf = r.status_code == 200 and (r.content[:5] == b"%PDF-" or "pdf" in ct.lower())
                    print(f"[{code}] {r.status_code} | pdf={is_pdf} | {len(r.content)} bytes | final={r.url}")
                    if is_pdf and len(r.content) > 5000:
                        out = RAW_DIR / filename
                        out.write_bytes(r.content)
                        sha = hashlib.sha256(r.content).hexdigest()
                        results.append({
                            "code": code,
                            "filename": filename,
                            "source_url": str(r.url),
                            "sha256": sha,
                            "size_bytes": len(r.content),
                            "downloaded_at": datetime.now(timezone.utc).isoformat(),
                        })
                        print(f"  -> SAVED {out} (SHA-256: {sha})")
                        saved = True
                        break
                except Exception as exc:
                    print(f"[{code}] ERROR on {url[:70]}: {exc}")
            if not saved:
                print(f"[{code}] FAILED to download PDF from candidates!")
    print("\n=== SUMMARY ===")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
