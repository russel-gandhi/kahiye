# Making Kahiye "wow": research + upgrade (27 Nov 2026)

## Shock facts (verified, with sources)
| Fact | Source | Strength |
|---|---|---|
| Average primary-care consult in India ≈ **2 minutes** (vs 20+ min in US) | Irving et al., BMJ Open 2017 (67-country review), via [Fierce Healthcare](https://www.fiercehealthcare.com/practices/length-patient-visits-bmj-open-primary-care-doctors), [Southampton eprint](https://eprints.soton.ac.uk/433421) | Strong, but 2017 data |
| **5.06 crore** people reported Bhojpuri as mother tongue (Census 2011), but it's **not a scheduled language** and is folded into "Hindi" | Lok Sabha reply, Mar 2021, via [Outlook](https://www.outlookindia.com/national/how-grouping-of-languages-inflated-number-of-hindi-speakers-news-195648), [Wikipedia](https://www.wikipedia.org/wiki/Bhojpuri_language) | Strong |
| Consequence: India's leading Indic speech API (Sarvam) supports 22 scheduled languages, **not Bhojpuri** | [Sarvam Saaras docs](https://docs.sarvam.ai/api/api-guides-tutorials/models/saaras) | Verified by us |
| **93%** of eSanjeevani consults are provider-assisted (health worker + patient + doctor = a group call) | [ICTworks](https://www.ictworks.org/esanjeevani-shows-what-actually-works/) citing [Oxford Open Digital Health](https://academic.oup.com/oodh/advance-article-pdf/doi/10.1093/oodh/oqaf025/64536793/oqaf025.pdf) | Strong |
| eSanjeevani's direct-to-patient mode needs a smartphone/laptop + internet; rural doctors call on patients' behalf | [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC11414145), [Scroll](https://scroll.in/article/1041450/the-numbers-dont-tell-the-real-story-centres-ambitious-telemedicine-initiative-is-struggling) | Strong |
| **150–300 million** Indians still on keypad/feature phones | [TRAI via Business Standard](https://www.business-standard.com/industry/news/trai-mandates-voice-sms-recharge-plans-without-data-impact-jio-airtel-124122400444_1.html), [PhonePe](https://www.phonepe.com/press/phonepe-launches-upi-payments-for-indias-feature-phone-users) | Range only; say "crores" |
| Limited-language patients: **49%** of adverse events caused harm vs **30%** for fluent speakers | Divi et al. 2007, US pilot, via [Commonwealth Fund](https://www.commonwealthfund.org/publications/journal-article/2007/apr/language-proficiency-and-adverse-events-us-hospitals-pilot) | US-only pilot: use carefully |
| 65 lakh+ migrant workers in Karnataka; Bihar is a top origin; 81% report communication difficulties | [Social Work & Society 2024](https://ejournals.bib.uni-wuppertal.de/index.php/sws/article/view/994); survey via [AsiaNews](https://www.asianews.it/en/south-asia/india/internal-migrants-incomes-rise-but-access-to-welfare-remains-low) | 81% only from a news summary: don't put in writing |

## The upgrade: three additions
1. **"The language the government counts as Hindi."** Bhojpuri has 5 crore speakers but no official status, so the AI stack skips it too. Kahiye is built for the languages India's systems pretend aren't there.
2. **The family joins from a keypad phone.** Kahiye can dial a normal phone number into the consult (Exotel → LiveKit SIP). The wife in the village who knows his medicines joins from a ₹1,000 phone, no app, no internet.
3. **It travels with the patient.** Same product, second scene: a Bihari construction worker in a Bengaluru clinic. Kannada-speaking doctor, Bhojpuri-speaking patient, wife in Bihar on a keypad phone. Three states, three languages, one call. (Finale is in Bengaluru. Use this scene in the pitch, not the written idea.)

## Feasibility of the phone dial-in
- Exotel documents PSTN → LiveKit SIP into a room with an agent. [Exotel guide](https://exotel.com/blog/production-architecture-low-latency-voice-ai-exotel-livekit/)
- LiveKit project must use the **India region** or calls fail. [Plivo note](https://www.plivo.com/docs/voice-agents/sip-trunking/integration-guides/livekit.md)
- One community report of 503 errors on Exotel → LiveKit inbound. [LiveKit forum](https://community.livekit.io/t/inbound-sip-calls-from-exotel-not-reaching-agent-503-response/468)
- Sarvam documents Exotel telephony too. [Sarvam](https://docs.sarvam.ai/voice-agents/deploy/telephony/exotel.md)
- Risk (unverified): Indian virtual numbers usually need business KYC, which can take days. **Check Exotel signup now.** Fallback for the demo: family joins via a browser link.
