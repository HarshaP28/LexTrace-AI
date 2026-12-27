# Legal Corpus Registry — LexTrace AI

> **Scope rule:** Only authoritative Indian IT and Data Protection statutes and rules are included. Case law, court judgments, and unrelated laws are strictly excluded.

## Included Documents (Verified on Day 1 — 27 December 2026)

| Short Code | Document Title | Issuer | Publication Date | Applicability Status | Units Extracted | Raw File | SHA-256 (prefix) |
|---|---|---|---|---|---:|---|---|
| `IT_ACT_2000` | Information Technology Act, 2000 (consolidated w/ 2008 Amendments) | Parliament of India / MeitY | 2000-06-09 (2008 Amend.: w.e.f. 2009-10-27) | `ENACTED_COMMENCED` | **115 sections** | `it_act_2000_consolidated.html` (+ raw MeitY 2000 & 2008 PDFs) | See `manifest.json` |
| `DPDP_ACT_2023` | Digital Personal Data Protection Act, 2023 (Act No. 22 of 2023) | Parliament of India / Official Gazette | 2023-08-11 | `PARTIALLY_COMMENCED` | **44 / 44 sections** | `dpdp_act_2023.pdf` | `4deb23981d30…` |
| `IT_RULES_2021` | IT (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021 (G.S.R. 139(E)) | MeitY / MIB Official Gazette | 2021-02-25 | `ENACTED_COMMENCED` | **19 / 19 rules** | `it_rules_2021.pdf` | `8a92a8fa4f1d…` |
| `DPDP_RULES_2025` | Digital Personal Data Protection Rules, 2025 (G.S.R. 846(E)) | MeitY Official Gazette | 2025-11-13 | `PARTIALLY_COMMENCED` | **23 / 23 rules** | `dpdp_rules_2025.pdf` | `eabc7d05e013…` |

## Rule-Level Commencement Verification (DPDP Rules, 2025 — Rule 1)

Extracted verbatim from `dpdp_rules_2025.pdf` (Official Gazette, Extraordinary, Part II, Sec. 3(i), G.S.R. 846(E), 13 November 2025):

- **Rules 1, 2, and 17 to 21:** Commenced on publication (**13 November 2025**) → `ENACTED_COMMENCED`.
- **Rule 4 (Consent Managers):** Commenced 1 year after publication (**13 November 2026**) → `ENACTED_COMMENCED`.
- **Rules 3, 5 to 16, 22, and 23:** Commence 18 months after publication (**13 May 2027**) → `ENACTED_PENDING_COMMENCEMENT` *(as of 27 December 2026)*.

## Known Corpus Limitations & Extraction Notices

1. **IT Act, 2000 PDFs:** MeitY's downloadable `ITbill_2000.pdf` is the original unamended June 2000 Act, and `IT_amendment_act2008-1_0.pdf` is a scanned image-only PDF (0 selectable text). Both official PDFs are preserved in `data/corpus/raw/`, while the clean Akoma Ntoso consolidated text (`it_act_2000_consolidated.html`) is indexed for accurate section retrieval. Note that Section 66F is absent from this HTML snapshot and must be verified against the official Amendment Act PDF before relying on it.
2. **IT Rules, 2021 Amendments:** The bundled PDF is the base `G.S.R. 139(E)` (25 Feb 2021) notification. Subsequent amendment rules (2022, April 2023 `G.S.R. 275(E)`, and October 2025 `G.S.R. 775(E)` Rule 3(1)(d)) are noted in `amendment_notes` and can be uploaded via the Library on Day 3.
3. **Bilingual Gazette PDFs:** `dpdp_rules_2025.pdf` contains Hindi (Devanagari) pages 1–23 and English pages 24–41. Predominantly Devanagari lines are skipped during English indexing and explicitly flagged in `parse_warnings`; the original bilingual PDF is preserved intact.
4. **No Case Law:** Constitutional challenges or judicial orders (e.g., affecting Section 66A) are intentionally excluded from the statutory corpus per project scope.
