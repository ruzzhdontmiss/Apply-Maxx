# Apply-Maxx Job Source Matrix

This matrix documents every job source investigated for Apply-Maxx, its official API/access status, legal/terms posture, credentials required, and live verification status.

## Implemented & Permitted Sources

| Source | Category | Integration Method | Official Docs | Credentials Needed | Terms / Access Status | Implementation Status | Live Verification | Known Limitations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Greenhouse** | ATS | Public Job Board JSON API (`boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true`) | https://developers.greenhouse.io/job-board.html | None | Permitted public job board API | Implemented | Verified live (`stripe`: 766 jobs) | Requires target company board slug |
| **Lever** | ATS | Public Postings JSON API (`api.lever.co/v0/postings/{board}?mode=json`) | https://hire.lever.co/developer/postings | None | Permitted public postings API | Implemented | Verified live (`zoox`: 245 jobs) | Requires target company board slug |
| **Ashby** | ATS | Public Posting API (`api.ashbyhq.com/posting-api/job-board/{board}`) | https://developers.ashbyhq.com/docs/public-job-posting-api | None | Permitted public job board API | Implemented | Verified live (`linear`: 30 jobs) | Requires target company board slug |
| **Remotive** | Remote Board | Official Public Remote Jobs API (`remotive.com/api/remote-jobs`) | https://remotive.com/api/remote-jobs | None | Public API; attribution & original URL preserved | Implemented | Verified live (15 jobs for `python`) | Remote roles only; rate-limited |
| **RemoteOK** | Remote Board | Official Public JSON Feed (`remoteok.com/api`) | https://remoteok.com/api | None | Public feed; attribution & original URL preserved | Implemented | Verified live (20 jobs for `engineer`) | Remote roles only |
| **Arbeitnow** | Remote / EU Board | Official Public Job Board API (`arbeitnow.com/api/job-board-api`) | https://www.arbeitnow.com/api/job-board-api | None | Public API; attribution & original URL preserved | Implemented | Verified live (300 jobs) | Heavy EU/DACH concentration |
| **Adzuna** | Global Aggregator | Official REST API (`api.adzuna.com/v1/api/jobs/{country}/search/{page}`) | https://developer.adzuna.com/ | `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `ADZUNA_COUNTRY` (e.g. `in`) | Official developer API; requires registered app keys | Implemented (credential-gated, multi-page) | Tested with fixtures (awaiting user API keys) | Requires Adzuna developer account |
| **Jooble** | Global / India Aggregator | Official REST API (`jooble.org/api/{key}`) | https://jooble.org/api/about | `JOOBLE_API_KEY`, `JOOBLE_LOCATION` (e.g. `India`) | Official partner API; requires API key | Implemented (credential-gated, multi-page) | Tested with fixtures (awaiting user API key) | Relative date strings parsed as `inferred` |
| **USAJOBS** | US Government | Official REST API (`data.usajobs.gov/api/search`) | https://developer.usajobs.gov/ | `USAJOBS_API_KEY`, `USAJOBS_USER_AGENT` | Official US Govt API; requires API key + User-Agent email | Implemented (credential-gated) | Tested with fixtures (awaiting user API key) | US federal roles only |

## Sources Awaiting Partner Authorization (Not Scraped)

Apply-Maxx does **not** scrape authenticated pages, bypass anti-bot/CAPTCHA protections, or violate site terms. These sources are listed in the Source Registry with `auth_status = awaiting_authorization` and remain disabled until official partner API access is granted:

| Source | Category | Official API / Access Posture | Robots & Terms Posture | Integration Status | Alternative Supported |
| --- | --- | --- | --- | --- | --- |
| **Wellfound** | Startup Board | No unauthenticated public job feed API; partner access required | Automated scraping restricted | Awaiting authorization | Use company's Greenhouse/Lever/Ashby board |
| **YC Work at a Startup** | Startup Board | No official public job feed API | Automated scraping restricted | Awaiting authorization | Track YC companies via Target Companies + ATS slug |
| **LinkedIn** | Global / India | Official Talent/Partner APIs require approved partnership | Automated scraping of profiles/jobs prohibited | Awaiting authorization | User-provided LinkedIn profile URL & job URLs |
| **Indeed** | Global / India | Indeed Partner / Publisher API requires approval | Automated scraping prohibited | Awaiting authorization | Track company ATS boards directly |
| **Naukri.com** | India Portal | Enterprise partner API only | Login & anti-bot protected; scraping prohibited | Awaiting authorization | None until partner agreement |
| **Internshala** | India Portal | No public job feed API | Automated scraping restricted | Awaiting authorization | None until partner agreement |
| **Foundit** | India Portal | Enterprise partner API only | Automated scraping restricted | Awaiting authorization | None until partner agreement |
| **Cutshort** | India Portal | Partner API required | Automated scraping restricted | Awaiting authorization | None until partner agreement |
| **iimjobs** | India Portal | Partner API required | Automated scraping restricted | Awaiting authorization | None until partner agreement |
| **Hirist** | India Portal | Partner API required | Automated scraping restricted | Awaiting authorization | None until partner agreement |
| **Instahyre** | India Portal | Partner API required | Automated scraping restricted | Awaiting authorization | None until partner agreement |
