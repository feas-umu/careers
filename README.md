# FEAS careers board: engineering jobs, funding for innovators and scholarships

Three pages for students and new graduates of the Faculty of Engineering and Applied Sciences, Uganda Martyrs University:

- **Jobs** (`index.html`): internships, graduate trainee places and early-career engineering jobs in Uganda and East Africa.
- **Funding for innovators** (`funding.html`): grants, prizes, accelerators and training for students and graduates turning an idea, a final-year project or a prototype into a product or a business.
- **Scholarships** (`scholarships.html`): funded master's degrees, and PhD awards that accept a bachelor's degree, open to Ugandan engineering graduates.

All three update themselves every morning at 07:00 Kampala time through GitHub Actions. Nothing needs a server, a database or a paid service.

## Publish it on the faculty GitHub (about 10 minutes)

1. In the faculty GitHub organisation (for example `feas-umu`), create a **public** repository named `jobs`.
2. Upload **everything in this folder**, including the hidden `.github` folder and `.nojekyll` file. The easiest way is GitHub Desktop, or `git push`; the web uploader skips hidden folders, so if you use it, create `.github/workflows/update-jobs.yml` by hand with "Add file → Create new file" and paste its contents.
3. **Settings → Pages**: Source "Deploy from a branch", branch `main`, folder `/ (root)`. Save.
4. **Settings → Actions → General → Workflow permissions**: choose "Read and write permissions". Save. (The daily update needs this to save the new lists.)
5. Optional, for more jobs: get a free Jooble API key at jooble.org/api/about and add it under **Settings → Secrets and variables → Actions → New repository secret**, name `JOOBLE_KEY`.
6. **Actions → "Update jobs, funding and scholarships" → Run workflow**, to test it once. A green tick means it worked.

The board is then at `https://feas-umu.github.io/jobs/` (replace `feas-umu` with the organisation's name). Link to it from the faculty website and the student services site.

## Adding a job, funding opportunity or scholarship by hand

Staff edit three files directly on GitHub (open the file, click the pencil, edit, "Commit changes"). The board refreshes within a few minutes.

**A job** (for example an employer who emailed the Faculty): add an entry to `collector/manual.json`. Copy an existing entry and change it. Hand-added jobs are always shown until their `deadline` (YYYY-MM-DD). Jobs without a deadline drop off 45 days after they were first listed.

**A funding opportunity**: add an entry to `collector/funding-manual.json`:

| Field | What to put |
|---|---|
| `id` | short unique name, e.g. `stanbic-incubator-2027` |
| `title`, `funder` | as on the funder's page |
| `type` | `Grant`, `Prize or competition`, `Accelerator` or `Training and mentoring` |
| `amount` | in words, e.g. `Up to UGX 5,000,000` |
| `opens`, `deadline` | `YYYY-MM-DD`, or `null` if not known |
| `deadline_confirmed` | `false` if the date is only expected; the page then says "(expected)" and shows `deadline_note` |
| `cycle` | for opportunities that come round every year: when they usually open, e.g. `Opens each July and closes in September.` After the deadline the card moves to "Watch for the next round". Without `cycle`, it disappears after the deadline. |
| `who` | any of `Students`, `Graduates and individuals`, `Registered startups`, `University teams and organisations` |
| `stage` | any of `Idea`, `Prototype`, `Early revenue` |
| `focus` | areas, e.g. `Hardware`, `Agriculture and food`, `Climate and energy`, `Environment` |
| `region`, `summary`, `eligibility`, `benefits` | short plain sentences |
| `source`, `url` | the funder's own page (must start with `https://`) |

**A scholarship**: add an entry to `collector/scholarships-manual.json`. It works like the funding list (`opens`, `deadline`, `deadline_confirmed`, `deadline_note`, `cycle`, `summary`, `eligibility`, `benefits`, `source`, `url`), with these fields instead of `who`, `stage` and `focus`:

| Field | What to put |
|---|---|
| `provider` | who awards it |
| `level` | `Master's` and/or `PhD (bachelor's accepted)`. Only list a PhD award if a bachelor's degree is enough to apply. |
| `coverage` | `Full` or `Partial` |
| `award` | what it covers, in words |
| `host` | where you study, e.g. `Hungary` |
| `region` | `Europe`, `Asia`, `Middle East`, `Africa`, `Americas`, `Oceania` or `Anywhere` |
| `field` | `Engineering programmes`, `Science and engineering` or `Any field` |

If an edit breaks the file (a missing comma, for example), the daily run stops with a red cross and the board keeps showing yesterday's lists. Open the failed run on the Actions tab to see the line.

## What the daily update does

`collector/collector.py` (Python 3.9+, no extra packages):

**Jobs**
- Reads the sources in `collector/sources.json`: Jooble (if a key is set) and the Great Uganda/Tanzania/Rwanda Jobs engineering and trainee pages.
- Keeps Uganda, Kenya, Tanzania, Rwanda, DR Congo and South Sudan.
- Drops titles with senior, manager, head, lead, chief, supervisor, specialist and similar, and adverts asking for 3 or more years.
- Drops adverts past their deadline; undated adverts after 45 days.
- Tags discipline, role, level and minimum qualification from keywords (the lists are near the top of `collector.py`).

**Funding**
- Takes every entry in `collector/funding-manual.json` (hand-checked).
- Reads the RSS feeds under `funding_feeds` in `sources.json` and adds open calls that mention innovation, startups, prizes, grants or accelerators, are open to Africa, and have a deadline in the next 400 days. These appear in a separate section labelled "Found automatically: check details". Scholarships, jobs, conferences and courses are left out.
- When a good automatic find is confirmed, copy it into `funding-manual.json` with the proper eligibility; it then moves to the main list.

**Scholarships**
- Takes every entry in `collector/scholarships-manual.json` (hand-checked).
- Reads the feeds under `scholarship_feeds` in `sources.json` and adds master's scholarships, and PhD awards that say bachelor's graduates may apply, that are open to Africa and close in the next 400 days. PhD awards that ask for a master's, undergraduate scholarships, summer schools and short courses are left out. These appear in a separate "Found automatically" section.

**Safety nets**
- If a website fails or suddenly returns nothing, the adverts it gave last time are kept until they expire, and the run shows a yellow warning on the Actions tab.
- The page warns visitors if the lists have not been refreshed for more than 3 days.
- Offline tests run before every update; if they fail, nothing is changed.

Run it yourself:

```bash
python collector/collector.py                     # live run: writes jobs.json, funding.json and scholarships.json
python -m unittest discover collector/tests -v    # offline tests
python -m http.server 8000                        # then open http://localhost:8000
```

## Weekly check (10 minutes)

- Open the Actions tab: the last runs should be green. Yellow warnings name any website that stopped working.
- Glance at new jobs and at the "Found automatically" funding items and scholarships. Move good ones into the manual files; remove anything wrong.
- In January, July and September, check the "Watch for the next round" items and update their dates when the new round opens.

## Notes

- **Websites' terms**: the collector obeys each site's robots.txt and waits between requests. Check each board's terms of use too, or ask the board for a feed or partnership. The listing-page reader is tuned to the Great Jobs page layout: if a site changes its layout, the two regular expressions in `src_listing_pages` need updating (the warning on the Actions tab will tell you).
- **Privacy and security**: the pages load nothing from other websites (fonts and images are in `assets/`), set no cookies and collect no data. Filters are remembered only in the visitor's own browser. A Content Security Policy blocks any script that is not part of the site.
- **GitHub pauses scheduled runs** in repositories with no activity for 60 days. The daily update commits every day, which counts as activity; if the runs ever stop, re-enable them on the Actions tab.
- Look and feel: the same house style as the other faculty sites (crest bar, double gold rule, navy band with tabs, Archivo font). The Dean's office email and phone appear only when clicked, which keeps them away from spam robots. Font: Archivo, SIL Open Font License (`assets/fonts/Archivo-OFL.txt`).
