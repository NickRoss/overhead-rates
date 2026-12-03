# Research notes (raw) — overhead-rates-d1h.1

Collected 2026-12-02. These are working notes behind `DATA-SOURCES.md`. Scratch downloads were kept outside the repo and are not committed.

## Tooling used

- `pdftotext -layout` (poppler) for text PDFs. `pdftoppm` to render image-only PDFs, which I then read visually. No tesseract on this host; a pipeline will need it (or ocrmypdf).
- Python stdlib only (zipfile + ElementTree to read the XLSX; csv for IPEDS).
- curl with a browser-like user agent. JHU (Cloudflare) and Creighton (406) block plain curl. The WebFetch tool got through on both.

## Carnegie / IPEDS checks

- `2025-RAD-Public-Data-File.xlsx`: sheet 1 has 542 data rows. `2025 Research Activity Designation` counts: R1 187, R2 139, RCU 216. Sheet 2 holds version notes (v1.1, 2025-02-13 6 p.m.: changed HERD for 204857, removed 204820 and 204866).
- `HD2024.csv` (UTF-8 BOM, so read with `encoding='utf-8-sig'`): `CARNEGIERSCH` counts 1→187, 2→139, 3→216, -2→5530. The R1 and R2 UNITID sets are identical to the Carnegie XLSX.
- For the 326 R1/R2 schools: LATITUDE/LONGITUD 326/326, EIN 326/326, UEIS 312/326, CONTROL public 232 / private 94, MEDICAL=1 for 152.

## FDP Expanded Clearinghouse crawl

- Profile list: `https://fdpclearinghouse.org/download-profile-list` returns a CSV of 414 rows: `id,name,common_name,uei,is_member,is_active`.
- Matching the 326 R1/R2 schools by exact UEI (IPEDS `UEIS`), then by exact normalized name, gave **203 matches** (R1 147/187, R2 56/139). Some obvious misses (Northwestern, Kansas, IU, Wake Forest, Georgia Tech, Columbia...) probably have profiles under a different legal name, a "dba", or a different UEI. Fuzzy matching would raise the count.
- I fetched each matched profile page, 1 request per second, user agent `Mozilla/5.0 (research; overhead-rates)`. The field "Most Recent Negotiated Facilities & Administrative (F&A) Rate Agreement" is either:
  - an uploaded file `https://fdpclearinghouse.org/file/get?id=N` (served as `application/pdf`, no login): **87** (R1 50, R2 37)
  - an external URL: **116** (R1 97, R2 19). By target type: 56 PDFs, 51 HTML pages, 9 SharePoint/Box/Google Drive.
- External URL liveness (curl -L, browser user agent): 104 × 200, 7 × 403, 4 × 404, 1 × 429. A 200 doesn't prove the page still holds the agreement; UT Austin's FDP link returns HTML now.
- Uploaded files: **39 of 87** have a text rate table. The other 48 are image-only (flattened DocuSign, with only the signature block as text), or the wrong document. Arkansas (FDP 258) uploaded a fringe-rate memo; Icahn Mount Sinai (FDP 55) has an ICAS email chain appended.
- Agreement dates I could parse from the uploaded text files (n=39): 2021: 3, 2022: 2, 2023: 6, 2024: 11, 2025: 10, 2026: 7.
- My draft regex parser picked the wrong row in several cases: Yale "VA@West" row, Duke "Other Sponsored Activities" (a wrapped label), Oregon's off-campus row, and multi-step agreements. **Don't use the parsed rates. They're there only to estimate parseability.** Lessons:
  - Labels wrap across lines ("Organized\n Research").
  - OCR inserts spaces in digits ("0 2 / 0 2 / 2 0 2 3").
  - Header text is uppercase `DATE:` in some agreements.
  - ONR agreements use "Agreement Date: Month D, YYYY" and `Pred. 9/1/26 8/31/27 55.6%` rows.
  - Sub-unit rows (footnotes (A)/(B)) and DoD-only rows need to be excluded.
  - In HHS agreements, "PROV … Until Amended" rows carry no number; the rate is carried forward from the last PRED row.

## Search observations

- A WebSearch for "<school> negotiated indirect cost rate agreement" often returns other schools' agreements first. K-State, Michigan's subrecipient memo, and UMass Lowell show up for almost every query.
- Search-engine summaries gave wrong or stale facts several times: TCU "8/30/2021" (the page says 11/15/2023); Montana State 44% vs 45%; Berkeley's "current" agreement. **Always open the document.**
- Dead or blocked links found: Wichita State `WSU_Rate_Agreement_01.30.23.pdf` (both paths 404), the `Rate_Sheet_FY25` PDF (404), the Clark Atlanta fact sheet (404), Vanderbilt agreement PDFs on finance and cdn (404), `ico.iu.edu` (DNS failure; `research.iu.edu` works), the ACU ORSP blog (HTTP 500), the Halo database form (404), the MSU `infosheet.html` (404; the PDF works), congress.gov CRS PDF (503 to curl).
- NIH RePORTER API (`POST https://api.reporter.nih.gov/v2/projects/search`) returns `direct_cost_amt`, `indirect_cost_amt`, `org_ueis`, `org_ipf_code`. Example: Duke FY2025 award 11190242 has direct 379,278 and indirect 191,743, so indirect/direct is about 50.6%, against a negotiated 61.5% of MTDC. It's an effective rate, not the negotiated one.
- NBER w33627 data section (pp. 12–13): FY2024 rates for 330 institutions taken from FDP Clearinghouse and school websites; FOIA1 (2008) returned 5,849 agreements; FOIA2 (2017) returned an HHS list for 1980–2017. The full dataset is in "Azoulay, Breazeale & Sampat 2019a, Indirect Cost Recovery Rates: A New Dataset". I found no public link to it. Next step: email the authors.

## Sample: extra details not in the main table

- Duke NICRA (FDP file 5080): HHS template "SECTION I: Facilities And Administrative Cost Rates". Includes a Marine Lab footnote (A), and fringe rates by year. The F&A was set for 2024–2028, but the agreement is dated 06/17/2026 because of the fringe-rate reissue.
- JHU: nine agreement versions on https://ca.finance.jhu.edu/?p=36. On-campus OR was 63.75% FINAL FY24 and then 55.00% PRED FY25–26, a large drop. Worth a note on the site if shown.
- UF: rows for AREC (36.5%), Scripps Jupiter (69.5%), and Org. Research (53.5%). Preceding agreement 03/18/2026, current 05/18/2026, two agreements two months apart.
- Michigan: rates unchanged at 56% since the 2020 agreement.
- UT Austin: the OSP "facts for proposals" page says "Last negotiation of the Indirect Cost Agreement was September 9, 2025", which matches the PDF.
- Northwestern's index page lists the 2026-10-07 PDF. The base wording is "Total direct costs excluding capital expenditures … subaward in excess of $25,000 … student tuition remission …"; this is MTDC-like but not titled MTDC.
- CSULB: the agreement's organization is "California State University, Long Beach Research Foundation", EIN 95-6106694. The IPEDS EIN for CSULB will differ, so EIN matching would fail here. Map by hand.
- Creighton PDF: page 1 is the HHS cover letter dated June 30, 2026; page 2 is the signature page (school signed 8/7/2026); page 3 is the rate agreement.

## FDP coverage table (203 matched R1/R2 schools)

"Agreement date" is parsed by heuristic, only for uploaded files that have a text rate table. Blank means not parsed, not "no date".

| FDP id | UNITID | School | Tier | Link kind | HTTP | Agreement date (parsed, heuristic) | Target |
|---|---|---|---|---|---|---|---|
| 103 | 104151 | Arizona State University Campus Immersion | R1 | file (text table) | 200 | 06/02/2022 | https://fdpclearinghouse.org/file/get?id=3078 |
| 273 | 100858 | Auburn University | R1 | url | 200 |  | https://cws.auburn.edu/shared/files?id=159&filename=AU%20FY%202023%20Rate%20Agreement.pdf |
| 429 | 223223 | Baylor College of Medicine | R1 | url | 200 |  | https://www.bcm.edu/research/baylor-research/research-support/documents-and-forms |
| 167 | 196079 | Binghamton University | R1 | url | 200 |  | https://www.rfsuny.org/media/rfsuny/rates/rate-agreements---dhhs/Binghamton-University-Rate-Agreement.pdf |
| 271 | 164924 | Boston College | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=5135 |
| 139 | 165015 | Brandeis University | R1 | url | 200 |  | https://www.brandeis.edu/ora/pre-award-services/pdfs/brandeis-rate-agreement_04.17.2024.pdf |
| 405 | 230038 | Brigham Young University | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4938 |
| 36 | 217156 | Brown University | R1 | url | 200 |  | https://division-research.brown.edu/research-cycle/proposal/institutional-data-proposals-and-awards |
| 76 | 110404 | California Institute of Technology | R1 | url | 200 |  | http://researchadministration.caltech.edu/osr/proposalinfo |
| 333 | 211440 | Carnegie Mellon University | R1 | url | 200 |  | https://www.cmu.edu/finance/spa-cost/rates/current-historical-rates.html |
| 137 | 201645 | Case Western Reserve University | R1 | url | 200 |  | https://case.edu/controller/sites/default/files/2025-08/F%26A%20Fringe%20Rate%20Agreement%20FY26%20%2808-21-25%29.pdf |
| 150 | 217882 | Clemson University | R1 | url | 200 |  | https://www.clemson.edu/finance/controller/rates/ |
| 165 | 190415 | Cornell University | R1 | url | 200 |  | https://finance.cornell.edu/sites/default/files/dhhsrateagreement.pdf |
| 255 | 182670 | Dartmouth College | R1 | url | 200 |  | https://www.dartmouth.edu/osp/about/institutional_profile/rates.php |
| 268 | 212054 | Drexel University | R1 | url | 200 |  | https://drexel.edu/comptroller/~/media/Drexel/Treasurer-Group/Comptroller/Documents/Research-Accounting/rate-agreements/FY-2025-Fringe-Benefit-Rate-Agreement.pdf |
| 101 | 198419 | Duke University | R1 | file (text table) | 200 | 06/17/2026 | https://fdpclearinghouse.org/file/get?id=5080 |
| 423 | 198464 | East Carolina University | R1 | url | 200 |  | https://rede.ecu.edu/ora/330-03-fa-rate-agreement/ |
| 128 | 139658 | Emory University | R1 | url | 200 |  | https://osp.emory.edu/_includes/documents/emory_fy26_federal_fringe_benefit_rate_agreement.pdf |
| 213 | 133669 | Florida Atlantic University | R1 | file (text table) | 200 | 05/25/2023 | https://fdpclearinghouse.org/file/get?id=3368 |
| 148 | 133951 | Florida International University | R1 | url | 200 |  | https://research.fiu.edu/forms/#commonly-requested |
| 204 | 134097 | Florida State University | R1 | url | 200 |  | https://research.magnet.fsu.edu/media/9820/fa-rate-agreement-2025.pdf |
| 262 | 232186 | George Mason University | R1 | file (image/other) | 200 | June 28, 2023 | https://fdpclearinghouse.org/file/get?id=3408 |
| 264 | 131469 | George Washington University | R1 | url | 200 |  | https://comptroller.gwu.edu/fa-rate |
| 248 | 131496 | Georgetown University | R1 | file (text table) | 200 | 05/01/2024 | https://fdpclearinghouse.org/file/get?id=3707 |
| 283 | 139940 | Georgia State University | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4393 |
| 88 | 166027 | Harvard University | R1 | url | 403 |  | https://osp.finance.harvard.edu/fa-rate-agreements |
| 121 | 153603 | Iowa State University | R1 | url | 200 |  | https://www.ospa.iastate.edu/proposal/institutional/#Rate_Agreement |
| 18 | 162928 | Johns Hopkins University | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3899 |
| 370 | 155399 | Kansas State University | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4458 |
| 275 | 203517 | Kent State University at Kent | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3252 |
| 312 | 213543 | Lehigh University | R1 | url | 200 |  | https://research.lehigh.edu/sites/research.lehigh.edu/files/docs/LEHI%20FY25-27%20Pred%20F%26A%20Rate%20Agrmt%20(1).pdf |
| 147 | 166683 | Massachusetts Institute of Technology | R1 | url | 200 |  | https://ras.mit.edu/document/fy25-and-fy26-fixed-fa-rates-agreement-letter-march-2025 |
| 71 | 218335 | Medical University of South Carolina | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4489 |
| 229 | 171100 | Michigan State University | R1 | url | 200 |  | https://www.osp.msu.edu/PL/SiteFiles/GetFile.aspx?id=380 |
| 130 | 171128 | Michigan Technological University | R1 | url | 200 |  | https://www.mtu.edu/fso/reports/rates/pdfs/fanda-fy26-fy28-predetermined.pdf |
| 214 | 176080 | Mississippi State University | R1 | file (text table) | 200 |  | https://fdpclearinghouse.org/file/get?id=3903 |
| 346 | 180461 | Montana State University | R1 | url | 200 |  | https://www.montana.edu/research/osp/documents/Info%20sheet.pdf |
| 261 | 188030 | New Mexico State University-Main Campus | R1 | file (text table) | 200 | June 27, 2024 | https://fdpclearinghouse.org/file/get?id=3893 |
| 94 | 193900 | New York University | R1 | file (text table) | 200 | 06/04/2026 | https://fdpclearinghouse.org/file/get?id=5154 |
| 69 | 199193 | North Carolina State University at Raleigh | R1 | url | 200 |  | https://drive.google.com/file/d/1oaZkB_LVJxRcoby_Qt0SV7ZaNmrC5jmn/view |
| 269 | 167358 | Northeastern University | R1 | url | 200 |  | https://res.research.northeastern.edu/wp-content/uploads/2026/07/FY27-Rate-Agreement-dtd-07-29-2026.pdf |
| 270 | 136215 | Nova Southeastern University | R1 | file (text table) | 200 | 03/10/2021 | https://fdpclearinghouse.org/file/get?id=1676 |
| 293 | 204796 | Ohio State University-Main Campus | R1 | url | 200 |  | https://research.osu.edu/sites/default/files/2025-05/FY2026%20Fringe%20Benefit%20Rate%20Agreements_Ohio_State_University_signed.pdf |
| 450 | 204857 | Ohio University-Main Campus | R1 | file (text table) | 200 | 09/16/2024 | https://fdpclearinghouse.org/file/get?id=4125 |
| 427 | 207388 | Oklahoma State University-Main Campus | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4797 |
| 332 | 209542 | Oregon State University | R1 | url | 200 |  | https://research.oregonstate.edu/osraa/forms-and-rates/facilities-administration-information-and-rates |
| 129 | 214777 | Pennsylvania State University-Main Campus | R1 | url | 429 |  | https://researchsupport.psu.edu/document-library/fa-rate-agreement/?e=5ew2RZ |
| 311 | 186131 | Princeton University | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4794 |
| 34 | 243780 | Purdue University-Main Campus | R1 | url | 200 |  | https://www.purdue.edu/business/sps/pdf/fa_rate_westlafayette_72022_62026.pdf |
| 221 | 194824 | Rensselaer Polytechnic Institute | R1 | url | 200 |  | https://raf.rpi.edu/resources-forms |
| 373 | 227757 | Rice University | R1 | url | 200 |  | https://rice.app.box.com/v/DHHSFARateAgreementpublic |
| 236 | 179159 | Saint Louis University | R1 | file (text table) | 200 | 09/09/2026 | https://fdpclearinghouse.org/file/get?id=5205 |
| 85 | 243744 | Stanford University | R1 | url | 200 |  | https://doresearch.stanford.edu/research-administration/proposal-preparation-submission/rates |
| 196 | 196413 | Syracuse University | R1 | file (text table) | 200 | 06/04/2024 | https://fdpclearinghouse.org/file/get?id=3821 |
| 254 | 216339 | Temple University | R1 | url | 200 |  | https://research.temple.edu/sites/research/files/media/document/A2024-045_DEPARTMENT-OF-HEALTH-AND-HUMAN-SERVICES_Temple-University_FE_KK_8-23-2023%20%281%29.pdf |
| 160 | 229115 | Texas Tech University | R1 | url | 200 |  | https://www.depts.ttu.edu/research/ors/preaward/f-a-costs.php |
| 403 | 131283 | The Catholic University of America | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=1682 |
| 163 | 100751 | The University of Alabama | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4587 |
| 438 | 180489 | The University of Montana | R1 | url | 200 |  | https://www.umt.edu/sponsored-programs/resources/_files/fanda-rate-agreement.pdf |
| 203 | 487010 | The University of Tennessee Health Science Center | R1 | file (text table) | 200 | 03/18/2021 | https://fdpclearinghouse.org/file/get?id=1729 |
| 91 | 221759 | The University of Tennessee-Knoxville | R1 | url | 200 |  | https://research.utk.edu/about/institutional-information/ |
| 238 | 229300 | The University of Texas Health Science Center at Houston | R1 | url | 403 |  | https://www.uth.edu/sponsored-projects-administration/tools-resources/tools-resources-documents/IDC_Rate_Agreement_9.1.22-8.31.26_FE.pdf |
| 140 | 228644 | The University of Texas Health Science Center at San Antonio | R1 | url | 200 |  | https://osp.uthscsa.edu/wp-content/uploads/sites/228/2023/05/FA.pdf |
| 205 | 228769 | The University of Texas at Arlington | R1 | url | 200 |  | https://resources.uta.edu/research/_documents/gcs_documents/policies-procedures/fa-rate-agreement.pdf |
| 66 | 228778 | The University of Texas at Austin | R1 | url | 200 |  | https://research.utexas.edu/wp-content/uploads/sites/5/2023/10/Rate_Agreement-Revised-August-2023-Flattened.pdf |
| 73 | 228787 | The University of Texas at Dallas | R1 | url | 200 |  | https://utdallas.box.com/s/en6kb6too2qec78szjl9ooifhz2148ex |
| 325 | 228796 | The University of Texas at El Paso | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=1753 |
| 272 | 229027 | The University of Texas at San Antonio | R1 | url | 200 |  | https://research.utsa.edu/research-admin/_documents/Rate-Agreement_11-27-2024.pdf |
| 122 | 100663 | University of Alabama at Birmingham | R1 | url | 200 |  | https://www.uab.edu/financialaffairs/training/rate-agreement |
| 223 | 104179 | University of Arizona | R1 | url | 200 |  | https://research.arizona.edu/administration-public/institutional-information |
| 258 | 106397 | University of Arkansas | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3976 |
| 166 | 110635 | University of California-Berkeley | R1 | url | 200 |  | https://spo.berkeley.edu/policy/fa2024.pdf |
| 199 | 110644 | University of California-Davis | R1 | url | 200 |  | https://research.ucdavis.edu/wp-content/uploads/FA-Rate-Agreement.pdf |
| 113 | 110653 | University of California-Irvine | R1 | url | 403 |  | https://research.uci.edu/wp-content/uploads/2021/03/fa-cost-agreement.pdf |
| 124 | 110662 | University of California-Los Angeles | R1 | url | 200 |  | https://ocga.research.ucla.edu/facilities-and-administrative/ |
| 350 | 445188 | University of California-Merced | R1 | file (text table) | 200 |  | https://fdpclearinghouse.org/file/get?id=2785 |
| 74 | 110671 | University of California-Riverside | R1 | url | 200 |  | https://research.ucr.edu/spa/lifecycle/proposalpreparation/rates |
| 232 | 110680 | University of California-San Diego | R1 | file (text table) | 200 | 06/06/2024 | https://fdpclearinghouse.org/file/get?id=3840 |
| 125 | 110699 | University of California-San Francisco | R1 | file (text table) | 200 | 06/24/2024 | https://fdpclearinghouse.org/file/get?id=5194 |
| 363 | 110705 | University of California-Santa Barbara | R1 | url | 200 |  | https://bap.ucsb.edu/budget/indirect-cost-recovery |
| 218 | 110714 | University of California-Santa Cruz | R1 | url | 200 |  | https://officeofresearch.ucsc.edu/osp/policies/#indirect-costs |
| 247 | 132903 | University of Central Florida | R1 | url | 200 |  | https://www.research.ucf.edu/wp-content/uploads/sites/56/2025/06/UCF-FA-Rate-Agreement-2025-2027-Signed.pdf |
| 256 | 144050 | University of Chicago | R1 | url | 200 |  | https://uchicago.box.com/s/3e3wo4eo500op00crs4ebfi4fkezcyo4 |
| 168 | 201885 | University of Cincinnati-Main Campus | R1 | file (text table) | 200 | 09/17/2025 | https://fdpclearinghouse.org/file/get?id=4758 |
| 127 | 126614 | University of Colorado Boulder | R1 | url | 200 |  | https://www.colorado.edu/controller/resources/fa-%C2%A0gair-rates |
| 313 | 126562 | University of Colorado Denver/Anschutz Medical Campus | R1 | url | 200 |  | https://research.cuanschutz.edu/docs/librariesprovider148/ogc_documents/university-of-colorado-denver_fa-agreement-and-exha_signed051923.pdf?sfvrsn=d71936bb_0 |
| 235 | 129020 | University of Connecticut | R1 | url | 200 |  | https://content.research.uconn.edu/pdf/storrs/sps/preaward/F_A_Rate_Agreement.pdf |
| 292 | 130943 | University of Delaware | R1 | url | 200 |  | https://research.udel.edu/wp-content/uploads/formidable/78/NICRA_UD-FY-2026.pdf |
| 126 | 134130 | University of Florida | R1 | url | 200 |  | http://research.ufl.edu/wp-content/uploads/FA-agreement.pdf |
| 299 | 139959 | University of Georgia | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4958 |
| 109 | 141574 | University of Hawaii at Manoa | R1 | url | 200 |  | https://research.hawaii.edu/ors/resources/rates/ |
| 281 | 225511 | University of Houston | R1 | url | 200 |  | https://uh.edu/research/_downloads/documents/letters/20230803_letter_idc_rate_agreement.pdf |
| 175 | 142285 | University of Idaho | R1 | url | 200 |  | https://www.uidaho.edu/research/faculty/resources/f-and-a-rates |
| 202 | 145600 | University of Illinois Chicago | R1 | url | 403 |  | https://www.busfin.uillinois.edu/accounting_budgeting/rate_schedules_development/facilities_administrative_rates |
| 241 | 145637 | University of Illinois Urbana-Champaign | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4025 |
| 215 | 153658 | University of Iowa | R1 | url | 200 |  | https://fa.fo.uiowa.edu/ |
| 356 | 157289 | University of Louisville | R1 | url | 200 |  | https://louisville.app.box.com/s/ask8z9t18s6t108kblmsfwtreqcy0r7z |
| 513 | 161253 | University of Maine | R1 | url | 200 |  | https://www.maine.edu/finance/wp-content/uploads/sites/39/2024/02/University-of-Maine-System.7056.RA_.22-signed.pdf |
| 157 | 163259 | University of Maryland, Baltimore | R1 | url | 200 |  | https://www.umaryland.edu/cost/about-the-office/facilities-and-administrative-fa-cost-rate-agreements/ |
| 306 | 163268 | University of Maryland-Baltimore County | R1 | url | 200 |  | https://umbc.app.box.com/embed/s/hluuuv4m61hhr592a0unaij4h9dahzq6 |
| 115 | 163286 | University of Maryland-College Park | R1 | url | 200 |  | https://ora.umd.edu/um-resources/f-information |
| 531 | 166629 | University of Massachusetts-Amherst | R1 | url | 200 |  | https://www.umass.edu/controller/media/21/download |
| 395 | 166638 | University of Massachusetts-Boston | R1 | url | 404 |  | https://www.umb.edu/media/umassboston/editor-uploads/research/research-amp-sponsored-programs/NICRA-UMass-Boston-FY24-FY28.pdf |
| 277 | 166513 | University of Massachusetts-Lowell | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4402 |
| 404 | 220862 | University of Memphis | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=5149 |
| 154 | 135726 | University of Miami | R1 | url | 200 |  | http://www.ora.miami.edu/_assets/pdf/ora-forms/fb_agreement.pdf |
| 95 | 170976 | University of Michigan-Ann Arbor | R1 | url | 403 |  | http://www.finance.umich.edu/programs/indirectcosts |
| 48 | 174066 | University of Minnesota-Twin Cities | R1 | url | 200 |  | https://research.umn.edu/units/oca/fa-costs/fa-rate-agreements |
| 354 | 176017 | University of Mississippi | R1 | url | 200 |  | http://research.olemiss.edu/sites/default/files/UM%20FA%20rate%20agreement%20063016.pdf |
| 118 | 178396 | University of Missouri-Columbia | R1 | file (text table) | 200 | 05/01/2025 | https://fdpclearinghouse.org/file/get?id=5053 |
| 279 | 181428 | University of Nebraska Medical Center | R1 | url | 200 |  | https://www.unmc.edu/vcr/_documents/funding-spa/unmc_rate_agreement.pdf |
| 117 | 181464 | University of Nebraska-Lincoln | R1 | url | 200 |  | http://research.unl.edu/sponsoredprograms/facilities-and-administrative-cost-rates/ |
| 120 | 182281 | University of Nevada-Las Vegas | R1 | file (text table) | 200 | 06/28/2024 | https://fdpclearinghouse.org/file/get?id=4494 |
| 102 | 182290 | University of Nevada-Reno | R1 | file (text table) | 200 | 09/08/2025 | https://fdpclearinghouse.org/file/get?id=4546 |
| 217 | 187985 | University of New Mexico-Main Campus | R1 | url | 200 |  | https://osp.unm.edu/resources/unmrateagreement.pdf |
| 197 | 199120 | University of North Carolina at Chapel Hill | R1 | url | 200 |  | https://osp.unc.edu/wp-content/uploads/sites/1202/2022/06/osp-UNC-CH_FA-Rate-Agreement.pdf |
| 489 | 199139 | University of North Carolina at Charlotte | R1 | file (text table) | 200 | 06/18/2026 | https://fdpclearinghouse.org/file/get?id=5166 |
| 280 | 200280 | University of North Dakota | R1 | file (text table) | 200 | 07/23/2024 | https://fdpclearinghouse.org/file/get?id=3884 |
| 288 | 227216 | University of North Texas | R1 | url | 200 |  | https://research.unt.edu/research-services/grants-and-contracts/indirect-cost-rates |
| 159 | 152080 | University of Notre Dame | R1 | url | 200 |  | https://controller.nd.edu/assets/622972/fringe_rate_agreement_fy26_fy29_signed_070925.pdf |
| 211 | 207500 | University of Oklahoma-Norman Campus | R1 | url | 200 |  | https://www.ou.edu/content/dam/research-norman/docs/grants/SignedRateAgreement.pdf |
| 342 | 209551 | University of Oregon | R1 | file (text table) | 200 | 07/27/2026 | https://fdpclearinghouse.org/file/get?id=5177 |
| 246 | 215062 | University of Pennsylvania | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4488 |
| 259 | 215293 | University of Pittsburgh-Pittsburgh Campus | R1 | url | 200 |  | https://www.controller.pitt.edu/wp-content/uploads/PittRateAgreement2025.pdf |
| 318 | 217484 | University of Rhode Island | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3112 |
| 138 | 195030 | University of Rochester | R1 | url | 200 |  | http://rochester.edu/orpa/_assets/pdf/prop_FA_FB_RateAgreement.pdf |
| 421 | 218663 | University of South Carolina-Columbia | R1 | url | 200 |  | https://sc.edu/about/offices_and_divisions/sponsored_awards_management/documents/idc_rate_table_8_23.pdf |
| 226 | 137351 | University of South Florida | R1 | url | 200 |  | https://www.usf.edu/research-innovation/research-support/sponsored-research/documents/indirect-rates.pdf |
| 234 | 123961 | University of Southern California | R1 | file (text table) | 200 | 05/29/2024 | https://fdpclearinghouse.org/file/get?id=4390 |
| 319 | 228635 | University of Texas Southwestern Medical Center | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4456 |
| 417 | 206084 | University of Toledo | R1 | url | 200 |  | https://www.utoledo.edu/research/rsp/pdfs/FY2017-2021_MainCampusRateAgreement.pdf.pdf |
| 348 | 231174 | University of Vermont | R1 | file (text table) | 200 | 03/04/2025 | https://fdpclearinghouse.org/file/get?id=4432 |
| 228 | 234076 | University of Virginia-Main Campus | R1 | url | 403 |  | https://osp.research.virginia.edu/research-administration/post-award-financial-management/rates-single-audit |
| 23 | 240444 | University of Wisconsin-Madison | R1 | url | 200 |  | https://rsp.wisc.edu/rates/ |
| 340 | 240453 | University of Wisconsin-Milwaukee | R1 | url | 200 |  | https://uwm.edu/research-administration/wp-content/uploads/sites/577/IDC-rate-agreement-static.pdf |
| 341 | 240727 | University of Wyoming | R1 | url | 200 |  | https://www.uwyo.edu/research/_files/support_and_resources/proposal_development/proposal_tool_kit/fringe_benefits/_docs/fy25-fringe-rate-agreement.pdf |
| 512 | 230728 | Utah State University | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3639 |
| 143 | 221999 | Vanderbilt University | R1 | url | 200 |  | https://finance.vanderbilt.edu/2024/12/18/facilities-and-administrative-cost-rates/ |
| 212 | 234030 | Virginia Commonwealth University | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4851 |
| 307 | 233921 | Virginia Polytechnic Institute and State University | R1 | url | 200 |  | https://www.research.vt.edu/content/dam/osp_vt_edu/rates/vapi-fy25-27-predetermined-fa-agreement.pdf |
| 308 | 236939 | Washington State University | R1 | url | 200 |  | https://sps.wsu.edu/fa-documents/ |
| 172 | 179867 | Washington University in St Louis | R1 | file (text table) | 200 | 09/18/2025 | https://fdpclearinghouse.org/file/get?id=5073 |
| 151 | 172644 | Wayne State University | R1 | url | 200 |  | https://research.wayne.edu/spa/pdf/dhhs-rate-agreement-sept-2025.pdf |
| 336 | 190424 | Weill Medical College of Cornell University | R1 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=5103 |
| 219 | 238032 | West Virginia University | R1 | url | 200 |  | https://osp.research.wvu.edu/pre-award/facilities-and-administration-fringe-benefit-rates |
| 470 | 168421 | Worcester Polytechnic Institute | R1 | url | 200 |  | https://www.wpi.edu/sites/default/files/2024-06/WPI-FY24-27-FA-Rate-Agmt-Signed.pdf |
| 79 | 130794 | Yale University | R1 | file (text table) | 200 | 02/14/2025 | https://fdpclearinghouse.org/file/get?id=4366 |
| 237 | 482149 | Augusta University | R2 | url | 200 |  | https://augustauniversity.app.box.com/s/8yyatvvyy0e7cqregjlxfmwcymk300v5 |
| 220 | 150136 | Ball State University | R2 | url | 200 |  | https://ballstate.sharepoint.com/:b:/s/BallStateInstitutionalFolders2/EXLBVyprrKNPnh_dnHT6yq0BMkCYXqLDg3My4mSXMgKK9w?e=mxbONp |
| 532 | 142115 | Boise State University | R2 | url | 200 |  | https://www.boisestate.edu/research-osp/wp-content/uploads/sites/233/2024/06/Facilities-and-Administrative-Costs-Rate-Agreement-2024.pdf |
| 463 | 190567 | CUNY City College | R2 | url | 404 |  | https://www.rfcuny.org/rfwebsite/media/3hklz2xq/ccny-lf-f-a-rate-agreement-fy24-fy27.pdf |
| 501 | 190594 | CUNY Hunter College | R2 | url | 404 |  | https://www.rfcuny.org/rfwebsite/media/srzpg1w0/hunter-lf-f-a-rate-agreement-fy24-fy27.pdf |
| 521 | 110529 | California State Polytechnic University-Pomona | R2 | url | 200 |  | https://www.cpp.edu/research/sponsored-program/docs/idc-rate-agreement-9-4-2025.pdf |
| 371 | 110592 | California State University-Los Angeles | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4722 |
| 435 | 169248 | Central Michigan University | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=2241 |
| 388 | 202134 | Cleveland State University | R2 | file (text table) | 200 | 04/23/2025 | https://fdpclearinghouse.org/file/get?id=5087 |
| 471 | 220075 | East Tennessee State University | R2 | url | 404 |  | https://www.etsu.edu/research/orspa/documents/etsu-idc.pdf |
| 77 | 133650 | Florida Agricultural and Mechanical University | R2 | url | 200 |  | https://www.famu.edu/administration/research/facts-and-administrative-cost.php |
| 401 | 191241 | Fordham University | R2 | file (text table) | 200 | 09/16/2025 | https://fdpclearinghouse.org/file/get?id=4703 |
| 55 | 193405 | Icahn School of Medicine at Mount Sinai | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=5258 |
| 406 | 213020 | Indiana University of Pennsylvania-Main Campus | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=1693 |
| 517 | 185262 | Kean University | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3745 |
| 487 | 226091 | Lamar University | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3485 |
| 349 | 117946 | Loyola Marymount University | R2 | file (text table) | 200 | 05/24/2021 | https://fdpclearinghouse.org/file/get?id=1995 |
| 398 | 239105 | Marquette University | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4396 |
| 473 | 239169 | Medical College of Wisconsin | R2 | url | 200 |  | https://www.mcw.edu/-/media/MCW/Departments/Grants-and-Contracts-Office/MCW-Facilities-and-Administrative-Rate-Agreement.pdf |
| 298 | 163453 | Morgan State University | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4136 |
| 353 | 199102 | North Carolina A & T State University | R2 | file (text table) | 200 | 10/17/2023 | https://fdpclearinghouse.org/file/get?id=3303 |
| 198 | 147703 | Northern Illinois University | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3595 |
| 397 | 171571 | Oakland University | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=1651 |
| 84 | 209490 | Oregon Health & Science University | R2 | file (text table) | 200 | 10/16/2023 | https://fdpclearinghouse.org/file/get?id=3301 |
| 497 | 209807 | Portland State University | R2 | url | 200 |  | https://drive.google.com/file/d/1IJQqfgYzJoQg-uQaaer16zenL60h-0gO/view |
| 365 | 195003 | Rochester Institute of Technology | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4991 |
| 329 | 186371 | Rutgers University-Camden | R2 | url | 200 |  | https://costanalysis.rutgers.edu/federal-rate-agreements |
| 328 | 186399 | Rutgers University-Newark | R2 | url | 200 |  | https://costanalysis.rutgers.edu/federal-rate-agreements |
| 504 | 227881 | Sam Houston State University | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3513 |
| 494 | 186867 | Stevens Institute of Technology | R2 | file (image/other) | 200 | August 4, 2026 | https://fdpclearinghouse.org/file/get?id=5173 |
| 386 | 221838 | Tennessee State University | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=5098 |
| 361 | 221847 | Tennessee Technological University | R2 | file (text table) | 200 | 10/23/2024 | https://fdpclearinghouse.org/file/get?id=4439 |
| 384 | 224147 | Texas A & M University-Corpus Christi | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3063 |
| 514 | 228705 | Texas A&M University-Kingsville | R2 | file (text table) | 200 | 05/22/2024 | https://fdpclearinghouse.org/file/get?id=3782 |
| 257 | 228459 | Texas State University | R2 | file (text table) | 200 | 12/13/2023 | https://fdpclearinghouse.org/file/get?id=4228 |
| 321 | 193654 | The New School | R2 | file (text table) | 200 | 12/13/2022 | https://fdpclearinghouse.org/file/get?id=4757 |
| 200 | 195049 | The Rockefeller University | R2 | file (text table) | 200 | 02/13/2025 | https://fdpclearinghouse.org/file/get?id=4549 |
| 81 | 228653 | The University of Texas Medical Branch at Galveston | R2 | url | 200 |  | https://research.utmb.edu/research-at-utmb/facilities-administrative-(f-a)-costs |
| 503 | 227368 | The University of Texas Rio Grande Valley | R2 | url | 200 |  | https://www.utrgv.edu/research/_files/documents/forms-policies-guidelines/general/utrgv-idc-agreement.pdf |
| 492 | 228802 | The University of Texas at Tyler | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3202 |
| 339 | 216366 | Thomas Jefferson University | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4970 |
| 30 | 100706 | University of Alabama in Huntsville | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3166 |
| 266 | 102614 | University of Alaska Fairbanks | R2 | url | 200 |  | https://www.alaska.edu/cost-analysis/negotiation-agreements/?pk_vid=8b088f4d584cbf4e1794346944f4eba8 |
| 82 | 106263 | University of Arkansas for Medical Sciences | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=2475 |
| 105 | 166708 | University of Massachusetts Chan Medical School | R2 | url | 403 |  | https://www.umassmed.edu/research/sponsored-programs/facts/ |
| 422 | 181394 | University of Nebraska at Omaha | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=2144 |
| 511 | 161457 | University of New England | R2 | url | 200 |  | https://www.une.edu/pdfs/une-indirect-cost-rate-idc-agreement |
| 284 | 159939 | University of New Orleans | R2 | url | 200 |  | https://www.uno.edu/research/funding/budget-development/fa-costs |
| 485 | 199218 | University of North Carolina Wilmington | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4865 |
| 499 | 136172 | University of North Florida | R2 | file (text table) | 200 | 03/12/2026 | https://fdpclearinghouse.org/file/get?id=4913 |
| 364 | 207342 | University of Oklahoma-Health Sciences Center | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4478 |
| 133 | 102094 | University of South Alabama | R2 | url | 200 |  | https://www.southalabama.edu/departments/financialaffairs/grantsandcontracts/rates.html |
| 445 | 219471 | University of South Dakota | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=4635 |
| 400 | 216597 | Villanova University | R2 | file (text table) | 200 | 02/08/2023 | https://fdpclearinghouse.org/file/get?id=2794 |
| 294 | 172699 | Western Michigan University | R2 | file (image/other) | 200 |  | https://fdpclearinghouse.org/file/get?id=3793 |
| 233 | 206604 | Wright State University-Main Campus | R2 | file (text table) | 200 | 05/06/2025 | https://fdpclearinghouse.org/file/get?id=4639 |
