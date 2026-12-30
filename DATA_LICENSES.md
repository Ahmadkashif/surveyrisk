# Data sources and terms

The MIT licence covers the code only.

## CMS Nursing Home Compare, monthly archives
- **What:** inspection citations, inspection summaries, star ratings, staffing ratings and penalties for US nursing homes. Produced by the US Centers for Medicare and Medicaid Services (CMS). Old months are kept by the National Bureau of Economic Research (NBER).
- **Source:** https://data.nber.org/compare/nursing-home/ folders 2015/10, 2016/10, 2017/10, 2018/10 and 2019/11. Fetched 2026-12-30.
- **Terms:** we found no licence text on the NBER folders or inside the archives. The files are works of a US government agency. 17 U.S.C. 105(a) says: "Copyright protection under this title is not available for any work of the United States Government". Read on 2026-12-30 at https://www.copyright.gov/title17/92chap1.html
- **Automated access:** `https://data.nber.org/robots.txt` asks crawlers to stay out, so this repo has no download script. Our own copy was fetched by script on 2026-12-30, before we saw that rule. Get the five files by hand, as the README shows.
- **In this repo:** no home records. The repo holds model weights, test scores, and the share of homes with a harm-level finding in each state. `surveyrisk train` writes a table of test homes to the git-ignored `data/` folder on your own machine.

CMS and NBER do not endorse this project.
