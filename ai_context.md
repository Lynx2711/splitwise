AI_CONTEXT.md

This is the living source-of-truth document for the Splitwise-clone assignment. It should be updated whenever a new decision is made, a new anomaly is found, or the architecture changes. Detailed reasoning lives in SCOPE.md (schema + anomaly log) and DECISIONS.md (decision log) — this file is the index and the place for open questions and the build plan.

Assignment summary

Build a Splitwise-style shared expense tracker for five flatmates (Aisha, Rohan, Priya, Meera, Sam) plus a one-trip guest (Dev), as both a product and engineering exercise. The spreadsheet they've been using is messy and must be imported through the app's own import feature — not cleaned by hand first.

Required deliverables: a public deployed app URL; a GitHub repo with meaningful incremental commit history (no single bulk commit); README.md with setup instructions and the AI tools used; SCOPE.md (anomaly log + DB schema); DECISIONS.md (decision log); an in-app import report listing every anomaly detected and the action taken; AI_USAGE.md documenting AI tools, key prompts, and at least three concrete cases where the AI got something wrong, how it was caught, and what changed.

Minimum product requirements: login; groups with membership that changes over time; expenses supporting every split type present in the CSV (equal, exact/"unequal", percentage, shares/"share"); group-wise and individual balance summaries; settling debts / recording payments; the CSV import feature itself.

Evaluation note (this drives engineering priorities)

A 45-minute live session will: pick anomalies from the CSV and ask for a trace through the code of exactly what happens to them; ask for a live feature modification (e.g. change the rounding rule, or add a new split type); point at any line in the repo and ask why it exists; and walk through the balance calculation by hand for one member. A polished app the candidate cannot navigate scores lower than a rough app they understand completely. Implication: every feature should be simple enough to explain in one or two sentences, and the candidate (not the AI) must be able to reproduce the balance math by hand.

Stakeholder requirements (map directly to features)

Aisha wants one net number per person ("who pays whom, how much") — this is the group balance summary endpoint. Rohan wants no magic numbers — every balance must be traceable to the specific expenses and splits that produced it, which the ExpenseSplit table and a "show contributing expenses" view satisfy directly. Priya flagged the USD-as-INR problem — addressed by storing original currency + exchange rate + computed INR total on Expense (see DECISIONS.md #6). Sam doesn't want pre-move-in expenses affecting his balance — addressed by the temporal GroupMembership model (DECISIONS.md #3) plus membership-violation checks during import (SCOPE.md anomaly #15). Meera wants to approve any deletion/change — addressed by the staged import pipeline (DECISIONS.md #7).

Decided so far (full reasoning in DECISIONS.md)


Money stored as integer paise everywhere; conversion to rupees only at display time.
PostgreSQL as the database.
Group membership modeled as a temporal relationship via GroupMembership(joined_at, left_at), not a plain many-to-many.
Settlement is a separate model from Expense.
Split types (equal, exact, percentage, shares) share one ExpenseSplit table with nullable type-specific columns; split_type lives on Expense.
Currency: Expense stores original amount + currency + exchange rate + computed total_inr_paise; balances use only the INR total.
CSV import is a staged pipeline (ImportSession → ImportRow → ImportAnomaly) — nothing commits until anomalies are resolved by the user.
UUID primary keys throughout.
Remainder rule: floor all shares to whole paise, remainder paise go to the payer. Preserves sum(splits) == total invariant exactly.
Authentication: JWT via djangorestframework-simplejwt with refresh + blacklist (cross-origin SPA architecture).
Frontend: React SPA with Vite, deployed on Vercel.
Deployment: Railway (backend) + Neon (Postgres) + Vercel (frontend).
ExchangeRate table dropped — Expense.exchange_rate_to_inr snapshot is sufficient. Schema is now 10 tables.


Database schema

Ten tables: User, Group, GroupMembership, Currency, Expense, ExpenseSplit, Settlement, ImportSession, ImportRow, ImportAnomaly. Full field lists and the reasoning for each table are in SCOPE.md. ExchangeRate was dropped — see decision #13.

CSV anomaly catalog

Sixteen distinct data problems were identified in expenses_export.csv, each with a detection rule and a handling policy. Full table is in SCOPE.md. Categories: exact duplicate, duplicate with amount mismatch, settlement logged as expense (×2), percentage overflow (×2), negative amount (refund), unparseable date, ambiguous date, missing payer, missing currency, zero amount, sub-paise precision, unknown group member, membership-date violation, and conflicting split type vs split details. Plus name-normalization issues (case/whitespace/aliases) and a non-standard split-type spelling map, handled during parsing rather than as user-facing anomalies.

Open questions — resolve these first in the new session

All five original open questions have been resolved (see DECISIONS.md #9–#13). The remaining open item is:

Suggested build sequence (draft — confirm/adjust in new session)

Day 1: Django project setup, all eleven models + migrations, admin registration for sanity-checking data, auth (login/register), Group + GroupMembership CRUD endpoints.

Day 2: Expense + ExpenseSplit creation logic for all four split types (including the remainder rule once decided), Settlement model and endpoint, the balance-calculation endpoint (group-wise and individual), tested by hand against a small fixture dataset.

Day 3: CSV import pipeline (parsing, anomaly detection for all 16 cases, the review/approval flow, the import report), deployment, and writing up README/SCOPE/DECISIONS/AI_USAGE.

Working notes

This conversation already produced an ERD covering all eleven tables and a reference table mapping each relationship type (1:1, 1:N, plain M:N, temporal M:N) to when it's used — useful if the new session needs to re-derive or explain the schema.