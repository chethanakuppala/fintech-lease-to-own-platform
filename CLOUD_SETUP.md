# Running this against real AWS + Snowflake

This project runs entirely locally by default (see `README.md`), which is
what makes it possible to develop and test with zero cloud account. This
guide is for the extra step of actually pointing it at a real S3 bucket and a
real Snowflake account, so you can genuinely say you used both — not just
that the code supports it.

**Time:** ~20-30 minutes for both. **Cost:** $0 if you stay within AWS's free
tier and Snowflake's trial credits, both of which this project's data volume
(a few hundred small files, under 30MB) sits comfortably inside.

**Security note:** never paste real access keys, secrets, or passwords into
a chat window (with me or anyone else) — set them locally as described
below. I'll never ask you for the actual values; once they're in your local
`.env` file, I can run the sync scripts and they read the values from your
environment without me ever needing to see them.

## Part 1 — AWS (S3)

1. **Create an AWS account** at [aws.amazon.com](https://aws.amazon.com) if
   you don't have one — click "Create an AWS Account." AWS requires a credit
   card for identity verification even for free-tier usage; you won't be
   charged as long as you stay under the free-tier limits (S3 free tier: 5GB
   storage, 20,000 GET / 2,000 PUT requests per month, for 12 months — this
   project uses a few hundred files totaling well under 100MB).

2. **Set a billing alert** (optional but recommended): AWS Console → search
   "Budgets" → Create budget → Zero-spend budget. This emails you if
   anything is ever about to cost money.

3. **Create an IAM user for this project** — never use your AWS root
   account's access keys for anything programmatic:
   - Console → IAM → Users → Create user → name it e.g. `fintech-bi-project`
   - Don't grant console access — this user only needs programmatic (API)
     access
   - Skip attaching a policy for now; you'll attach a scoped one below

4. **Create a scoped IAM policy** (least privilege — only this one bucket,
   only the actions the pipeline actually needs). IAM → Policies → Create
   policy → JSON tab, paste this (replace `fintech-bi-project-yourname`
   with the bucket name you'll create in step 5):

   ```json
   {
     "Version": "2012-10-17",
     "Statement": [
       {
         "Effect": "Allow",
         "Action": ["s3:ListBucket"],
         "Resource": "arn:aws:s3:::fintech-bi-project-yourname"
       },
       {
         "Effect": "Allow",
         "Action": ["s3:PutObject", "s3:GetObject"],
         "Resource": "arn:aws:s3:::fintech-bi-project-yourname/*"
       }
     ]
   }
   ```

   Name it `FintechBIProjectS3Access`, then go back to the IAM user from
   step 3 → Permissions → Add permissions → attach this policy.

5. **Create the S3 bucket** — Console → S3 → Create bucket. Bucket names are
   globally unique across all of AWS, so `fintech-bi-project` is almost
   certainly taken; use something like `fintech-bi-project-<yourinitials>`.
   Region: pick one close to you (e.g. `us-east-1`) and use the same region
   everywhere below. Leave everything else default (block all public
   access ON — this bucket should never be public).

6. **Generate an access key** — IAM → Users → your `fintech-bi-project`
   user → Security credentials tab → Create access key → use case
   "Application running outside AWS" → Create. **Download the .csv or copy
   both values immediately** — the secret access key is only ever shown
   once.

## Part 2 — Snowflake

1. **Sign up for the free trial** at
   [signup.snowflake.com](https://signup.snowflake.com) — no credit card
   required. Choose:
   - Edition: **Standard** (sufficient for this project)
   - Cloud provider: **AWS** (matches the S3 side, though it doesn't
     technically have to)
   - Region: pick one close to you
   You'll get a 30-day trial with $400 of credit — this project's usage
   (a handful of small queries against an X-Small warehouse) will use a
   trivial fraction of that.

2. **Verify your email** and log in to **Snowsight** (Snowflake's web UI).

3. **Find your account identifier** — Snowsight → bottom-left account name
   → "Account" — or read it out of the URL, which looks like
   `https://<account_identifier>.snowflakecomputing.com`. That whole
   `<account_identifier>` string (e.g. `abc12345.us-east-1` or an
   org-account form like `myorg-myaccount`) is your `SNOWFLAKE_ACCOUNT`.

4. **Create a dedicated warehouse, database, and role for this project** —
   open a new Snowsight worksheet and run:

   ```sql
   CREATE WAREHOUSE IF NOT EXISTS FINTECH_WH
     WAREHOUSE_SIZE = 'XSMALL'
     AUTO_SUSPEND = 60          -- suspends after 60s idle, so credits aren't burned
     AUTO_RESUME = TRUE
     INITIALLY_SUSPENDED = TRUE;

   CREATE DATABASE IF NOT EXISTS FINTECH_BI_PROJECT;

   CREATE ROLE IF NOT EXISTS FINTECH_PROJECT_ROLE;
   GRANT USAGE ON WAREHOUSE FINTECH_WH TO ROLE FINTECH_PROJECT_ROLE;
   GRANT ALL ON DATABASE FINTECH_BI_PROJECT TO ROLE FINTECH_PROJECT_ROLE;
   GRANT ROLE FINTECH_PROJECT_ROLE TO USER <your_snowflake_username>;
   ```

   Replace `<your_snowflake_username>` with the username you signed up
   with (visible top-right in Snowsight).

## Part 3 — Configure this project

1. Copy the template and fill in the real values you just created:

   ```bash
   cp .env.example .env
   ```

   Edit `.env` (never committed — it's in `.gitignore`) with:
   - `S3_BUCKET`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`
     from Part 1
   - `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`,
     `SNOWFLAKE_WAREHOUSE=FINTECH_WH`,
     `SNOWFLAKE_DATABASE=FINTECH_BI_PROJECT`,
     `SNOWFLAKE_ROLE=FINTECH_PROJECT_ROLE` from Part 2

2. Install the cloud extras:

   ```bash
   pip install -r requirements-cloud.txt
   ```

3. **Push the raw data to real S3:**

   ```bash
   python3 src/generate_data.py     # if you haven't already
   python3 src/s3_sync.py push
   ```

   Verify in the AWS console (S3 → your bucket) that
   `raw/applications/year=2026/month=08/day=24/applications.csv` (and the
   rest) actually landed.

4. **Run the pipeline against real Snowflake instead of local DuckDB:**

   ```bash
   LOAD_ENGINE=snowflake python3 src/pipeline.py
   ```

   Verify in Snowsight:

   ```sql
   USE ROLE FINTECH_PROJECT_ROLE;
   USE WAREHOUSE FINTECH_WH;
   USE DATABASE FINTECH_BI_PROJECT;
   SELECT * FROM MARTS.MART_EXECUTIVE_SUMMARY;
   SELECT COUNT(*) FROM RAW.applications;
   ```

Once this runs cleanly, this project is no longer "designed to support real
AWS/Snowflake" — it's actually running on them, and the resume bullets in
`FINTECH_PLATFORM_ANALYSIS.md` are backed by a live account.

> **Verified 2026-08-25.** This project has actually been run end-to-end
> against a real AWS account and a real Snowflake trial account — all 10 raw
> files pushed to a real S3 bucket, and `LOAD_ENGINE=snowflake python3
> src/pipeline.py` loaded all 348,143 records through RAW → STAGING →
> ANALYTICS → MARTS in a live Snowflake warehouse, confirmed by querying
> `RAW.applications` (59,349 rows) and `MARTS.MART_EXECUTIVE_SUMMARY`
> directly — matching the local DuckDB run exactly (98.95% pipeline success
> rate on both). Two real portability bugs surfaced and got fixed along the
> way (both now live in the code): `sql/warehouse/04_dim_date.sql` used
> DuckDB's `generate_series`, which doesn't exist on Snowflake — replaced
> with a `WITH RECURSIVE` date spine that runs on both; and
> `src/pipeline.py` called `con.execute()`/`con.executemany()` directly,
> which DuckDB's connection object supports but Snowflake's doesn't (it
> requires going through a cursor) — both engines now expose matching
> `execute()`/`executemany()` helpers instead. Watermarks are also now
> namespaced per engine (`src/watermark.py`), since the DuckDB warehouse and
> a real Snowflake warehouse have independent load history.

### Troubleshooting notes from a real run

- **IAM policy "attached" but S3 still denies access**: creating a policy
  under IAM → Policies does *not* attach it to a user by itself. Either use
  **Add permissions → Attach policies directly** on the user (search for the
  policy by name and check it), or **Add permissions → Create inline
  policy** (which attaches directly, but reuses that user's inline-policy
  namespace — a duplicate name there will fail with "policy already
  exists" even though it won't show up under IAM → Policies, since inline
  policies only live on the user's own Permissions tab). Confirm success by
  checking the user's **Permissions** tab directly and looking for the
  policy listed with "Attached via: Directly."
- **`SNOWFLAKE_ACCOUNT` format**: don't use the `xxxxx.snowflakecomputing.com`
  hostname, and a bare account locator (e.g. `SE20784`) may 404 too. Get the
  exact value from Snowsight → your account/username menu (bottom-left) →
  "Account identifier" (or **Admin → Accounts**) — modern trial accounts are
  usually the org-account form, e.g. `MYORG-MYACCOUNT`.

## Tearing down (when you're done demoing)

- **Snowflake:** `DROP WAREHOUSE FINTECH_WH; DROP DATABASE FINTECH_BI_PROJECT;`
  (or just let the 30-day trial lapse)
- **AWS:** empty and delete the S3 bucket (Console → S3 → bucket → Empty,
  then Delete), and delete the IAM user's access key (or the user itself)
  if you don't plan to reuse it
