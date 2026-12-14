# DATA_TODO — what a human must spot-check

All 60 schemes were researched with web search on 15 Dec 2026 and carry `"verified_by": "AI research - spot-check recommended"`. Before the demo, one team member should open each `source_url`, confirm the rules/amounts, and then press **Mark verified** in the admin panel (or edit `last_verified` / `verified_by`).

Rule followed: if an official source did not confirm a detail during research, the amount was left out of the benefit text and `benefit_value_inr` was set to `null`, and the item is listed below. Where a rule had to be kept so the engine works, it is flagged **CHECK**.

## Highest priority (likely to appear in your demo)

| Scheme | What to check |
|---|---|
| `rj_ekal_nari_pension` | **Sources conflict on the income limit**: ₹60,000 own income (services.india.gov.in, used in the rules) vs ₹48,000 family income (aggregator sites). The demo widow's income is exactly ₹60,000, so this decides whether she qualifies. Amount omitted (news: about ₹1,150/month). |
| `rj_vridhjan_pension` | Confirm the ₹48,000 limit and the ages (women 55+, men 58+) on ssp.rajasthan.gov.in. Amount omitted. |
| `rj_maa_yojana` | The free-category list and ₹850 premium come from insurer/news sites. The rule uses BPL/ration card OR small/marginal farmer as the free-category proxy. Confirm on chiranjeevi.rajasthan.gov.in. |
| `rj_lado_protsahan` | **Over-includes:** only girls born on/after 1 Aug 2024 qualify, but the profile only knows "daughter under 10". "Poor family" is modelled as a BPL card (sources disagree on whether there is an income condition). |
| `rj_kanyadan` | Amounts omitted. Sahay treats the profile as the bride (unmarried, 18–40); the upper age of 40 is a Sahay assumption. |
| `rj_kisan_samman_nidhi` | ₹3,000/year top-up (₹9,000 total) is confirmed only via PTI news reports. |
| `rj_yuva_sambal` | ₹4,000/₹4,500 per month, age 21–35 and the ₹2 lakh limit come from aggregators; confirm on the employment portal. |
| `rj_shahri_rozgar` | 125 days and age 18–60 are from news; the renaming to "Mukhyamantri Shahri Rojgar Guarantee Yojana" is reported by an aggregator. Confirm the current name, portal URL and wage. |
| `pmjay` | Under 70, eligibility is really the SECC/NFSA lists; Sahay uses a BPL/ration card as the proxy. |
| `vb_g_ram_g` | Replaced MGNREGA on 1 July 2026 (125 days). |
| `nsp_pre_matric_st` | **Sources conflict** (₹2.0 lakh vs ₹2.5 lakh). |

## Confirmed from official / government pages during research

| Scheme | Source used |
|---|---|
| `pm_kisan` PM-KISAN | https://pib.gov.in/PressReleasePage.aspx?PRID=1575610 |
| `pmjay` Ayushman Bharat PM-JAY | https://www.pib.gov.in/Pressreleaseshare.aspx?PRID=2099545 |
| `nsap_ignoaps` Indira Gandhi National Old Age Pension (NSAP) | https://prd.wb.gov.in/schemes/detail/b93d105f-8dd5-4a63-a916-041f2d48ea39 |
| `nsap_ignwps` Indira Gandhi National Widow Pension (NSAP) | https://prd.wb.gov.in/schemes/detail/b93d105f-8dd5-4a63-a916-041f2d48ea39 |
| `nsap_igndps` Indira Gandhi National Disability Pension (NSAP) | https://pnrd.assam.gov.in/taxonomy/term/5023 |
| `apy` Atal Pension Yojana | https://pfrda.org.in/web/pfrda/schemes/atal-pension-yojana-apy |
| `pm_sym` PM Shram Yogi Maandhan | https://labour.gov.in/pm-sym |
| `pmjjby` PM Jeevan Jyoti Bima Yojana | https://financialservices.gov.in/pmjjby |
| `pmsby` PM Suraksha Bima Yojana | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2259251 |
| `pmay_g` PM Awas Yojana – Gramin | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2074713 |
| `pmay_u` PM Awas Yojana – Urban 2.0 | https://pmaymis.gov.in/PMAYMIS2_2024/Operational-Guidelines-of-PMAY-U-2.pdf |
| `pmmvy` PM Matru Vandana Yojana | https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/aug/doc2025825619601.pdf |
| `pmuy` PM Ujjwala Yojana | https://www.pmuy.gov.in/index.html |
| `vb_g_ram_g` VB-G RAM G Rural Employment Guarantee (replaced MGNREGA) | https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/may/doc2026511867601.pdf |
| `pm_internship` PM Internship Scheme | https://www.myscheme.gov.in/hi/schemes/pmis |
| `pm_svanidhi` PM SVANidhi | https://www.mohua.gov.in/static/uploads/2026/07/d8d54098c59ba07acbdc2fc48e02d635.pdf |
| `pm_vishwakarma` PM Vishwakarma | https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/sep/doc2025916638501.pdf |
| `e_shram` e-Shram Card | https://static.pib.gov.in/WriteReadData/specificdocs/documents/2024/dec/doc20241219474601.pdf |
| `nsp_post_matric_sc` Post-Matric Scholarship for SC Students | https://oasis.wb.gov.in/web/pdf/Post%20Matric%20for%20SCs.pdf |
| `nsp_post_matric_st` Post-Matric Scholarship for ST Students | https://eparlib.nic.in/bitstream/123456789/711424/1/9499.pdf |
| `nsp_disability_scholarship` Post-Matric Scholarship for Students with Disabilities | https://eparlib.nic.in/bitstream/123456789/658613/1/13305.pdf |
| `rj_ekal_nari_pension` Mukhyamantri Ekal Nari Samman Pension (Rajasthan) | https://services.india.gov.in/service/detail/apply-for-chief-minister-ekalnaari-samman-pension-scheme-rajasthan |
| `rj_krishak_sathi` Mukhyamantri Krishak Sathi Sahayata Yojana (Rajasthan) | https://en.vikaspedia.in/viewcontent/schemesall/state-specific-schemes/welfare-schemes-of-rajasthan/mukhyamantri-krishak-sathi-sahayata-yojana-of-rajsthan-govt?lgn=en |
| `rj_yuva_swarozgar` Mukhyamantri Yuva Swarozgar Yojana (Rajasthan) | https://en.vikaspedia.in/viewcontent/schemesall/state-specific-schemes/welfare-schemes-of-rajasthan/mukhyamantri-yuva-swarozgar-yojana |
| `rj_vishesh_yogyajan_swarozgar` Mukhyamantri Vishesh Yogyajan Swarozgar Yojana (Rajasthan) | https://www.myscheme.gov.in/hi/schemes/mmvyjsy |
| `rj_anuprati_coaching` Mukhyamantri Anuprati Coaching Yojana (Rajasthan) | https://myscheme.gov.in/schemes/cmacs |

Notes on confirmed schemes that still have an open item:

- `pmay_g`: Unit assistance amount (commonly ₹1.20 lakh plains / ₹1.30 lakh hilly) not confirmed in-session; omitted.
- `pm_internship`: April 2026 revision reportedly allows final-year students aged 18–25; not reflected in rules. Monthly stipend amount omitted (not confirmed from official page).
- `rj_ekal_nari_pension`: CHECK: sources conflict on the income limit (₹60,000 own income on services.india.gov.in vs ₹48,000 on aggregator sites). Abandoned women are not modelled (no field). Amount omitted.
- `rj_krishak_sathi`: Age band 5–70 is from a non-government article; ₹2 lakh death amount is from Vikaspedia.
- `rj_yuva_swarozgar`: Class 8 minimum qualification is from secondary sources.
- `rj_vishesh_yogyajan_swarozgar`: Loan limit and subsidy amount not read in-session; omitted.

## Not confirmed from an official page in-session (verify all)

| Scheme | Open item | Where to check |
|---|---|---|
| `pmfby` PM Fasal Bima Yojana | Premium rates (commonly cited 2% kharif / 1.5% rabi / 5% commercial) not confirmed from pmfby.gov.in in-session; left out of benefit text. | https://pmfby.gov.in |
| `kcc` Kisan Credit Card | Interest subvention limit (₹3 lakh vs ₹5 lakh after Budget 2025) not confirmed in-session; amounts omitted. | https://www.myscheme.gov.in/schemes/kcc |
| `pm_kmy` PM Kisan Maandhan Yojana | Not confirmed from official page in-session (only PM-SYM's ₹3,000 pension was confirmed). | https://maandhan.in |
| `soil_health_card` Soil Health Card | Scheme details not re-confirmed in-session. | https://soilhealth.dac.gov.in |
| `pm_surya_ghar` PM Surya Ghar Muft Bijli Yojana | Subsidy amounts (commonly ₹30,000/kW up to ₹78,000) not confirmed in-session; omitted. | https://pmsuryaghar.gov.in |
| `jsy` Janani Suraksha Yojana | Eligibility (BPL/SC/ST in high-performing states; all in low-performing states like UP) and amounts not confirmed in-session. | https://nhm.gov.in |
| `ssy` Sukanya Samriddhi Yojana | Deposit limits (₹250–₹1.5 lakh/yr) and current interest rate not confirmed in-session; omitted. | https://www.nsiindia.gov.in |
| `pmgkay` Free Ration (PMGKAY / NFSA) | Entitlement quantities (5 kg/person, 35 kg/AAY household) and extension period not confirmed in-session. | https://nfsa.gov.in |
| `day_nrlm` DAY-NRLM (Rural Livelihoods Mission) | Not re-confirmed in-session. | https://aajeevika.gov.in |
| `ddu_gky` DDU-GKY (Rural Skills & Placement) | Age bands and poverty criteria not re-confirmed in-session. | https://ddugky.gov.in |
| `pmkvy` PM Kaushal Vikas Yojana | Age range for PMKVY 4.0 not confirmed in-session. | https://www.msde.gov.in |
| `pm_mudra` PM Mudra Yojana | Category limits (Shishu ₹50k / Kishore ₹5L / Tarun ₹10L / Tarun Plus ₹20L) not confirmed in-session; omitted. | https://www.mudra.org.in |
| `pmegp` PMEGP | Subsidy % and project cost caps not confirmed in-session; omitted. | https://www.kviconline.gov.in/pmegpeportal |
| `stand_up_india` Stand-Up India | Loan range (₹10 lakh–₹1 crore) not confirmed in-session; omitted. | https://www.standupmitra.in |
| `pmjdy` PM Jan Dhan Yojana | Accident cover (₹2 lakh) and overdraft (₹10,000) amounts not confirmed in-session; omitted. | https://pmjdy.gov.in |
| `nsp_pre_matric_sc` Pre-Matric Scholarship for SC Students (Class 9–10) | ₹2.5 lakh ceiling confirmed only via news report, not an official page. | https://www.deccanherald.com/india/centre-hikes-income-ceiling-pre-2033258 |
| `nsp_pre_matric_st` Pre-Matric Scholarship for ST Students (Class 9–10) | Sources conflict: older Lok Sabha answer says ₹2.0 lakh; a district page says ₹2.5 lakh. Using ₹2.5 lakh — CHECK. | https://purbamedinipur.gov.in/scheme-category/pre-matric-and-post-matric-sc-st-scholarship/ |
| `pm_yasasvi_post_matric` PM YASASVI Post-Matric Scholarship (OBC/EBC/DNT) | ₹2.5 lakh income ceiling not confirmed in-session. | https://scholarships.gov.in |
| `pm_yasasvi_pre_matric` PM YASASVI Pre-Matric Scholarship (OBC/EBC/DNT, Class 9–10) | ₹2.5 lakh income ceiling not confirmed in-session. | https://scholarships.gov.in |
| `nsp_post_matric_minority` Post-Matric Scholarship for Minorities | Income limit and 50% marks rule not confirmed in-session. | https://scholarships.gov.in |
| `nsp_pre_matric_minority` Pre-Matric Scholarship for Minorities (Class 9–10) | Income limit and current status not confirmed in-session. | https://scholarships.gov.in |
| `nsp_merit_cum_means_minority` Merit-cum-Means Scholarship for Minorities | Income limit not confirmed in-session. | https://scholarships.gov.in |
| `nmmss` National Means-cum-Merit Scholarship (NMMSS) | ₹3.5 lakh income limit and amount not confirmed in-session. | https://scholarships.gov.in |
| `pm_vidyalaxmi` PM Vidyalaxmi | Income limit and subvention % not confirmed in-session. | https://pmvidyalaxmi.co.in |
| `rj_maa_yojana` Mukhyamantri Ayushman Arogya (MAA) Yojana (Rajasthan) | Free-category list and ₹850 premium confirmed only via insurer/news sites; official portal not reachable in-session. Rule uses BPL/ration card + small/marginal farmer as the free-category proxy. | https://chiranjeevi.rajasthan.gov.in |
| `rj_vridhjan_pension` Mukhyamantri Vridhjan Samman Pension (Rajasthan) | Current amount (news: ₹1,150/month, ₹1,500 at 75+) not confirmed on ssp.rajasthan.gov.in; omitted. Confirm ₹48,000 income limit. | https://www.myscheme.gov.in/schemes/mvspy |
| `rj_vishesh_yogyajan_pension` Mukhyamantri Vishesh Yogyajan Samman Pension (Rajasthan) | ₹60,000 income limit from an aggregator (policybazaar); amount omitted. Confirm on ssp.rajasthan.gov.in. | https://www.myscheme.gov.in/schemes/mvyspy |
| `rj_krishak_vridhjan_pension` Laghu evam Seemant Vridhjan Krishak Samman Pension (Rajasthan) | Income criteria and amount not confirmed in-session (myScheme page found but details not read). | https://www.myscheme.gov.in/schemes/slesvkspy |
| `rj_kisan_samman_nidhi` Mukhyamantri Kisan Samman Nidhi (Rajasthan) | Amount confirmed only via PTI news reports; confirm on rajkisan.rajasthan.gov.in. | https://theprint.in/india/rajasthan-cm-transfers-rs-718-cr-to-72-lakh-farmers-under-mukhyamantri-kisan-samman-nidhi/2766869 |
| `rj_lado_protsahan` Lado Protsahan Yojana (Rajasthan) | CHECK: only girls born on/after 1 Aug 2024 qualify, but the profile only knows 'daughter under 10', so Sahay over-includes older daughters. 'Poor family' modelled as BPL card (sources disagree on whether there is an income condition). | https://www.thestatesman.com/india/raj-govts-lado-protsahan-yojana-for-new-born-girl-child-1503375810.html |
| `rj_kanyadan` Mukhyamantri Kanyadan Yojana (Rajasthan) | Amounts (₹31,000/₹21,000 base + education incentives) not confirmed on an official page; omitted. Sahay treats the profile as the bride (unmarried, 18–40 — the upper age is a Sahay assumption to avoid showing marriage aid to elderly users); a parent asking for a daughter should use 'checking for someone else'. | https://myscheme.gov.in/schemes/mky |
| `rj_shahri_rozgar` Mukhyamantri Shahri Rojgar Guarantee Yojana (Rajasthan) | Confirmed via news (Deccan Herald, Drishti); renaming to MSRGY reported by aggregator. Confirm current name, portal and wage rate. | https://www.deccanherald.com/amp/story/india%2Fcm-gehlot-raises-number-of-work-days-under-indira-gandhi-urban-employment-guarantee-scheme-to-125-1195064.html |
| `rj_yuva_sambal` Mukhyamantri Yuva Sambal Yojana (Rajasthan Berojgari Bhatta) | Amounts reported as ₹4,000 (men) / ₹4,500 (women) per month by aggregators; omitted. Age band and ₹2 lakh limit not confirmed on the official portal. | https://employment.livelihoods.rajasthan.gov.in |
| `rj_kalibai_scooty` Kalibai Bheel Meritorious Girl Student Scooty Yojana (Rajasthan) | Merit percentage and ₹2.5 lakh income limit not confirmed in-session (marks are not checked by Sahay). | https://hte.rajasthan.gov.in |

## Proxies and simplifications in the rules (explain in the viva)

- **BPL/ration card** stands in for "poor household" lists (SECC 2011, NFSA, Awaas+) in PM-JAY, PMUY, PMGKAY, JSY, DDU-GKY, NSAP, Rajasthan MAA Yojana, Lado Protsahan and Kanyadan.
- **owns_pucca_house** is used for PMAY ("no pucca house") and for PM Surya Ghar ("owns a house with a suitable roof").
- **Unorganised worker** = occupation in farmer / daily wage / street vendor / artisan / self-employed, and not an income-tax payer or government employee (EPFO/ESIC membership is not asked).
- **Scholarships** use `education_level` = highest level completed: class 9–10 students = `primary`, class 11+ = `secondary` or higher. Marks requirements (e.g. 50% for minority post-matric, NMMS exam) are mentioned in descriptions, not checked.
- **Small/marginal farmer** (PM Kisan Maandhan, MAA Yojana free category, Rajasthan Krishak Vridhjan pension) = up to 2 hectares = 4.94 acres.
- **Rajasthan pension age**: women 55+, everyone else 58+ (transgender applicants are evaluated with the 58+ rule; confirm).
- **Bigha conversion** uses `units.json` (Rajasthan = 0.64 acre pucca bigha, also the default when the state is unknown; from bank/real-estate guides, not an official notification; kachcha bigha in some districts is about 0.4 acre). Sahay always tells the user the converted value and asks them to confirm with the Khatauni.
- **Family-level rules** ("no family member is a government employee / income-tax payer") are asked about the family in follow-up questions, but stored in the single profile fields `is_govt_employee` / `is_income_tax_payer`.

## Before submission

1. Two members cross-check every row above against the source (PRD 8.6).
2. Export the data to a sheet: `python scripts/json_to_sheet.py schemes.csv`, verify in Google Sheets, re-import with `python scripts/sheet_to_json.py schemes.csv`.
3. Run `python scripts/validate_schemes.py` and `pytest`.
