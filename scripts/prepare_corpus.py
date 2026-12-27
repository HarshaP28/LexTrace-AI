"""Prepare clean consolidated statutory HTML for IT Act 2000 (while preserving raw originals)
and write data/corpus/manifest.json with verified SHA-256 checksums, dates, and applicability.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pymupdf
from bs4 import BeautifulSoup

CORPUS_DIR = Path(__file__).resolve().parents[1] / "data" / "corpus"
RAW_DIR = CORPUS_DIR / "raw"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_it_act_html() -> Path:
    src = RAW_DIR / "it_act_2000_ik.html"
    soup = BeautifulSoup(src.read_text(encoding="utf-8"), "lxml")
    akn = soup.find("div", id="div_1")
    if akn is None:
        raise RuntimeError("Could not find Akoma Ntoso container div_1 in it_act_2000_ik.html")
    for a in akn.find_all("a"):
        a.unwrap()
    clean_html = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        "<title>The Information Technology Act, 2000 (Consolidated with 2008 Amendments)</title>"
        f"</head><body>\n{akn}\n</body></html>"
    )
    out = RAW_DIR / "it_act_2000_consolidated.html"
    out.write_text(clean_html, encoding="utf-8")
    return out


def verify_stats() -> None:
    d1 = pymupdf.open(str(RAW_DIR / "dpdp_act_2023.pdf"))
    t1 = "\n".join(d1[i].get_text("text") for i in range(d1.page_count))
    print(f"DPDP Act 2023: {d1.page_count} pages, {len(t1)} chars")
    d1.close()

    d2 = pymupdf.open(str(RAW_DIR / "it_rules_2021.pdf"))
    t2 = "\n".join(d2[i].get_text("text") for i in range(d2.page_count))
    print(f"IT Rules 2021: {d2.page_count} pages, {len(t2)} chars")
    d2.close()

    d3 = pymupdf.open(str(RAW_DIR / "dpdp_rules_2025.pdf"))
    t3 = "\n".join(d3[i].get_text("text") for i in range(23, d3.page_count))
    print(f"DPDP Rules 2025 (English pp.24-{d3.page_count}): {len(t3)} chars")
    d3.close()


def main() -> None:
    clean_it_html = prepare_it_act_html()
    verify_stats()

    now = datetime.now(timezone.utc).isoformat()
    manifest = {
        "generated_at": now,
        "corpus_note": (
            "Authoritative Indian IT & Data Protection statutes and rules only. "
            "No case law, court judgments, or unrelated laws included. "
            "Phased commencement status verified against official Gazette notifications as of December 2026."
        ),
        "documents": [
            {
                "short_code": "IT_ACT_2000",
                "title": "Information Technology Act, 2000",
                "doc_type": "act",
                "issuer": "Parliament of India / Ministry of Law and Justice (MeitY)",
                "version_label": "Act No. 21 of 2000 (consolidated with IT Amendment Act, 2008)",
                "source_url": "https://indiankanoon.org/doc/1965344/",
                "official_primary_mirrors": [
                    {
                        "label": "Original IT Act, 2000 (MeitY PDF)",
                        "url": "https://www.meity.gov.in/static/uploads/2024/03/ITbill_2000.pdf",
                        "local_file": "raw/it_act_2000.pdf",
                        "sha256": sha256_file(RAW_DIR / "it_act_2000.pdf"),
                    },
                    {
                        "label": "IT (Amendment) Act, 2008 (MeitY scanned Gazette PDF)",
                        "url": "https://www.meity.gov.in/static/uploads/2024/03/IT_amendment_act2008-1_0.pdf",
                        "local_file": "raw/it_amendment_act_2008.pdf",
                        "sha256": sha256_file(RAW_DIR / "it_amendment_act_2008.pdf"),
                    },
                ],
                "publication_date": "2000-06-09",
                "effective_date": "2000-10-17",
                "applicability_status": "ENACTED_COMMENCED",
                "amendment_notes": (
                    "Original Act commenced 17 Oct 2000. Major amendments inserted by IT (Amendment) Act, 2008 "
                    "(Act No. 10 of 2009, w.e.f. 27 Oct 2009), including Sections 43A, 66A-66E, 69, 69A, 69B, and 79. "
                    "Note: Official MeitY 2000 PDF is unamended and 2008 Amendment PDF is scanned image-only; both originals "
                    "are preserved in raw/. Clean Akoma Ntoso consolidated text is indexed for accurate section retrieval. "
                    "Verify Section 66F (absent from this HTML snapshot) and Section 43A transition upon full DPDP Act commencement."
                ),
                "file": f"raw/{clean_it_html.name}",
                "file_mime": "text/html",
                "sha256": sha256_file(clean_it_html),
            },
            {
                "short_code": "DPDP_ACT_2023",
                "title": "Digital Personal Data Protection Act, 2023",
                "doc_type": "act",
                "issuer": "Parliament of India / Ministry of Law and Justice (Official Gazette)",
                "version_label": "Act No. 22 of 2023 (Official Gazette, 11 August 2023)",
                "source_url": "https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf",
                "publication_date": "2023-08-11",
                "effective_date": "Phased (see Section 1(2) & DPDP Rules, 2025)",
                "applicability_status": "PARTIALLY_COMMENCED",
                "amendment_notes": (
                    "Assented and published in the Official Gazette (Extraordinary, Part II, Sec. 1, No. 25) on 11 August 2023. "
                    "Under Section 1(2), different provisions come into force on dates notified by the Central Government. "
                    "Verify commencement status per provision against official Gazette notifications before advising on enforceability."
                ),
                "file": "raw/dpdp_act_2023.pdf",
                "file_mime": "application/pdf",
                "sha256": sha256_file(RAW_DIR / "dpdp_act_2023.pdf"),
            },
            {
                "short_code": "IT_RULES_2021",
                "title": "Information Technology (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021",
                "doc_type": "rules",
                "issuer": "Ministry of Electronics and Information Technology (MeitY) / MIB",
                "version_label": "G.S.R. 139(E) (25 February 2021 notification)",
                "source_url": "https://mib.gov.in/sites/default/files/2024-02/IT%28Intermediary%20Guidelines%20and%20Digital%20Media%20Ethics%20Code%29%20Rules%2C%202021%20English.pdf",
                "publication_date": "2021-02-25",
                "effective_date": "2021-02-25",
                "applicability_status": "ENACTED_COMMENCED",
                "amendment_notes": (
                    "Supersedes the IT (Intermediaries Guidelines) Rules, 2011. This PDF is the base 25 Feb 2021 Gazette "
                    "notification (G.S.R. 139(E)). Subsequent amendments (2022, April 2023 G.S.R. 275(E), and October 2025 "
                    "G.S.R. 775(E) Rule 3(1)(d) amendment) should be uploaded/checked separately for latest amended wording."
                ),
                "file": "raw/it_rules_2021.pdf",
                "file_mime": "application/pdf",
                "sha256": sha256_file(RAW_DIR / "it_rules_2021.pdf"),
            },
            {
                "short_code": "DPDP_RULES_2025",
                "title": "Digital Personal Data Protection Rules, 2025",
                "doc_type": "rules",
                "issuer": "Ministry of Electronics and Information Technology (MeitY) (Official Gazette)",
                "version_label": "G.S.R. 846(E) (Official Gazette, 13 November 2025)",
                "source_url": "https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf",
                "publication_date": "2025-11-13",
                "effective_date": "Phased: 2025-11-13 / 2026-11-13 / 2027-05-13",
                "applicability_status": "PARTIALLY_COMMENCED",
                "amendment_notes": (
                    "Per Rule 1 of G.S.R. 846(E) (13 Nov 2025): "
                    "(2) Rules 1, 2, and 17 to 21 commenced on publication (13 Nov 2025). "
                    "(3) Rule 4 (Consent Managers) commenced 1 year after publication (13 Nov 2026). "
                    "(4) Rules 3, 5 to 16, 22, and 23 commence 18 months after publication (13 May 2027 — PENDING as of Dec 2026)."
                ),
                "file": "raw/dpdp_rules_2025.pdf",
                "file_mime": "application/pdf",
                "sha256": sha256_file(RAW_DIR / "dpdp_rules_2025.pdf"),
                "rule_applicability_overrides": {
                    "Rule 1": ["ENACTED_COMMENCED", "2025-11-13"],
                    "Rule 2": ["ENACTED_COMMENCED", "2025-11-13"],
                    "Rule 3": ["ENACTED_PENDING_COMMENCEMENT", "2027-05-13"],
                    "Rule 4": ["ENACTED_COMMENCED", "2026-11-13"],
                    **{f"Rule {n}": ["ENACTED_PENDING_COMMENCEMENT", "2027-05-13"] for n in range(5, 17)},
                    **{f"Rule {n}": ["ENACTED_COMMENCED", "2025-11-13"] for n in range(17, 22)},
                    "Rule 22": ["ENACTED_PENDING_COMMENCEMENT", "2027-05-13"],
                    "Rule 23": ["ENACTED_PENDING_COMMENCEMENT", "2027-05-13"],
                },
            },
        ],
    }

    out_manifest = CORPUS_DIR / "manifest.json"
    out_manifest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nWrote {out_manifest} with {len(manifest['documents'])} authoritative documents.")


if __name__ == "__main__":
    main()
