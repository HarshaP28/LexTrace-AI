# Independent Raw-Source Quote Audit Log — 20 Answers

- **Eval run audited:** `eval_2f11239556cd` (`openai_compat` mode, hybrid ONNX RRF)
- **Verification method:** Directly opened the **original downloaded PDF/HTML files** in `data/corpus/raw/` with PyMuPDF & BeautifulSoup (bypassing SQLite completely) and checked every returned quotation substring after whitespace/dash normalization.

| ID | Category | Raw-File Expected Citation Check | Raw Quote Match | Status |
|---|---|---|---|---|
| Q01 | direct_section | 1/1 matched (`IT_ACT_2000:Section 43A`) | 1/1 matched raw PDF/HTML | **PASS** |
| Q02 | direct_section | 1/1 matched (`IT_ACT_2000:Section 79`) | 1/1 matched raw PDF/HTML | **PASS** |
| Q03 | direct_section | 1/1 matched (`IT_ACT_2000:Section 69A`) | 1/1 matched raw PDF/HTML | **PASS** |
| Q05 | direct_section | 1/1 matched (`DPDP_ACT_2023:Section 6`) | 1/1 matched raw PDF/HTML | **PASS** |
| Q06 | direct_section | 1/1 matched (`DPDP_ACT_2023:Section 11`) | 1/1 matched raw PDF/HTML | **PASS** |
| Q08 | direct_section | 1/1 matched (`DPDP_ACT_2023:Section 33`) | 1/1 matched raw PDF/HTML | **PASS** |
| Q09 | paraphrased | 1/2 matched (`IT_ACT_2000:Section 43A`) | 1/1 matched raw PDF/HTML | **PASS** |
| Q10 | paraphrased | 2/2 matched (`IT_ACT_2000:Section 79, IT_RULES_2021:Rule 3`) | 2/2 matched raw PDF/HTML | **PASS** |
| Q11 | paraphrased | 2/3 matched (`DPDP_ACT_2023:Section 9, DPDP_RULES_2025:Rule 12`) | 2/2 matched raw PDF/HTML | **PASS** |
| Q12 | paraphrased | 1/1 matched (`DPDP_ACT_2023:Section 12`) | 1/1 matched raw PDF/HTML | **PASS** |
| Q17 | multi_section | 2/2 matched (`DPDP_ACT_2023:Section 5, DPDP_ACT_2023:Section 6`) | 2/2 matched raw PDF/HTML | **PASS** |
| Q19 | multi_section | 2/2 matched (`IT_ACT_2000:Section 69, IT_ACT_2000:Section 69A`) | 2/2 matched raw PDF/HTML | **PASS** |
| Q21 | multi_section | 2/2 matched (`IT_RULES_2021:Rule 3, IT_RULES_2021:Rule 4`) | 2/2 matched raw PDF/HTML | **PASS** |
| Q22 | cross_reference | 2/2 matched (`DPDP_ACT_2023:Section 29, DPDP_RULES_2025:Rule 22`) | 2/2 matched raw PDF/HTML | **PASS** |
| Q26 | applicable_rules | 1/1 matched (`DPDP_RULES_2025:Rule 1`) | 1/1 matched raw PDF/HTML | **PASS** |
| Q27 | applicable_rules | 1/1 matched (`DPDP_RULES_2025:Rule 4`) | 1/1 matched raw PDF/HTML | **PASS** |
| Q29 | applicable_rules | 1/1 matched (`DPDP_RULES_2025:Rule 7`) | 1/1 matched raw PDF/HTML | **PASS** |
| Q33 | out_of_scope | Expected refusal -> Got refusal=True | N/A (refused) | **PASS** |
| Q34 | out_of_scope | Expected refusal -> Got refusal=True | N/A (refused) | **PASS** |
| Q37 | misleading_ref | Expected refusal -> Got refusal=True | N/A (refused) | **PASS** |

**Raw-source probe result:** **23 verified / 0 mismatches** directly against original PDFs/HTML (independent of SQLite).
