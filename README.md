# Clinical trials data pipeline

Which clinical studies are looking for participants in Latin America today?
This project answers that every day for Argentina, Brazil, Chile, Colombia, Mexico and Peru. It reads the public registry [ClinicalTrials.gov](https://clinicaltrials.gov/), checks the data and makes one report page.

**[See today's report](https://aryrt.github.io/clinical-trials-data-pipeline/)**

Ary directs the project, and Claude, an AI model made by Anthropic, wrote the code.

## How it works

```mermaid
flowchart LR
  api[ClinicalTrials.gov API] -->|only what changed| copy[Copy of the last good database]
  copy --> dbt[dbt builds the tables and tests them]
  dbt -->|all tests pass| release[New release and report]
  dbt -->|something fails| keep[Last good release stays]
```

1. **Download.** The first run gets every study with a site in the six countries, about 20,000. Later runs ask only for studies that changed since the last one.
2. **Compare.** A list of changes does not show studies that left the registry or moved out of these countries. Each run also gets the full list of study IDs, adds what is missing and removes what is gone.
3. **Model and test.** [dbt](https://docs.getdbt.com/) builds the tables in [DuckDB](https://duckdb.org/), a database in one file, and tests them.
4. **Publish.** Everything happens in a new folder. The project switches to it only when every step has worked, so an error never damages the good data. The previous release is kept too.

GitHub Actions runs this every day at 8:23 in Colombia, and after each change to `main`. Then it puts the report on GitHub Pages.

## Run it

You need Python 3.11 or newer.

```
python -m venv .venv
.venv\Scripts\activate           # Windows
source .venv/bin/activate        # Mac or Linux
pip install -r requirements-dev.txt

python -m trials update          # get new data and make the report
python -m trials update --full   # the same, but download everything again
python -m pytest                 # tests, with invented data and no internet
```

The update prints where the report is. Open it in a browser.

## What is in each folder

| Folder | What it has |
|---|---|
| `trials/registry.py` | Reads the API: pages, retries and a check that nothing is missing |
| `trials/store.py` | Saves the latest version of each study |
| `trials/pipeline.py` | Runs the steps in order and publishes |
| `trials/report.py`, `report.html` | Makes the report page and `summary.json` |
| `transform/` | The dbt project: tables, tests and the list of condition names |
| `tests/` | Tests of the whole pipeline |

## Decisions

- **What “open” means.** A study counts as open in a country when the study is recruiting *and* one of its sites there is recruiting. Counting only the study's status gives a higher number, because some sites have not started or have already closed.
- **No contact details.** The registry publishes names, emails and phones of study contacts. This project never asks for those fields.
- **When the update stops.** It publishes nothing if a download is incomplete, if the registry changes its data halfway, if a test fails, or if more than 5% of the studies disappear at once.

## Limits

- Sites report their own status, and some update late.
- Conditions are free text. `transform/seeds/condition_names.csv` joins the most common names for the same condition, but not all of them.
- A study is counted in the year it was first published, even if it added a site in these countries later.
- GitHub pauses the daily run if the repository has no activity for 60 days. The date on the report shows if it is old.
- This is not medical advice.

## The data

The data comes from ClinicalTrials.gov, a service of the U.S. National Library of Medicine. This project is not connected to them. Their [terms](https://clinicaltrials.gov/about-site/terms-conditions) ask anyone who shares the data to name the source, show the date it was processed, keep it up to date and describe any changes. The report does this.

## Branches

| Branch | For | How changes get in |
|---|---|---|
| `dev` | Daily work | Commits or pull requests |
| `qa` | Automated tests | Pull request from `dev`, merged by Ary |
| `main` | Production, runs the daily update | Pull request from `qa`, merged by Ary |

Ary's merge is the approval. Merge only when the tests are green, and use "Create a merge commit" (not squash), so the branches stay in step.

[dev to qa](https://github.com/ARYrt/clinical-trials-data-pipeline/compare/qa...dev?expand=1) ·
[qa to main](https://github.com/ARYrt/clinical-trials-data-pipeline/compare/main...qa?expand=1) ·
[daily updates and reports](https://github.com/ARYrt/clinical-trials-data-pipeline/actions/workflows/daily.yml)
