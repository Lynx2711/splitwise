Each entry below records a decision made, the options that were considered, and the reasoning for the choice. New decisions made during implementation should be appended in the same format, in chronological order.

1. Money representation: integer paise

Options considered: Python float, Django DecimalField for every amount, or IntegerField storing paise (1 rupee = 100 paise).

Decision: Store all monetary amounts as integers representing paise. Conversion to rupees (divide by 100) happens only at display/serialization time, never in business logic.

Why: Floating point cannot represent most decimal fractions exactly (0.1 + 0.2 produces 0.30000000000000004 in binary floating point), and these errors compound across many splits and aggregations until balances stop matching. DecimalField is exact but adds overhead and requires care to avoid mixing Decimal with float or int anywhere in the codebase — a single accidental float() cast reintroduces the bug. Integer paise sidesteps both problems: all arithmetic is exact integer arithmetic, and there is no type to "leak." The one place this gets tricky is splits that don't divide evenly (percentage and shares splits) — that's handled by a separate remainder-assignment rule, to be defined when the split logic is implemented. Exchange rates are not amounts and are stored separately as NUMERIC(10,6).

2. Database: PostgreSQL

Options considered: SQLite, MySQL, PostgreSQL.

Decision: PostgreSQL, via Django's django.db.backends.postgresql.

Why: SQLite's single-writer lock makes it unsuitable for a multi-user app with concurrent balance updates. MySQL's default case-insensitive string comparison would mask the exact kind of name-normalization bugs this project needs to surface (e.g. "Priya" vs "priya" vs "Priya S"), and its ENUM type stores values as integer indices internally, which complicates migrations when split types are added later. PostgreSQL provides NUMERIC for exact exchange-rate storage, JSONB for storing raw import rows queryably, CHECK constraints as a database-level backstop on top of DRF validation, native UUID primary keys, and window functions (SUM() OVER (PARTITION BY ...)) which are the cleanest way to write the running-balance query. Free hosting via Neon or Supabase is straightforward to wire into Django.

3. Group membership is temporal, not a plain many-to-many

Options considered: A plain ManyToManyField between User and Group (Django default, creates an implicit junction table with no extra columns), versus an explicit GroupMembership model with joined_at and left_at.

Decision: Explicit GroupMembership model used as the through table for the User–Group relationship, with joined_at (required) and left_at (nullable — null means still active).

Why: A plain many-to-many can only answer "is this user currently in this group," not "was this user in this group on a given date." Sam joining mid-April and Meera leaving end of March both require answering the second question — for example, the April 2 groceries expense incorrectly includes Meera, and detecting that requires checking her left_at against the expense date. Storing joined_at/left_at also means membership changes are never destructive: when someone leaves, their row gets a left_at timestamp rather than being deleted, preserving a full audit trail.

4. Settlement is a separate table from Expense

Options considered: A single Expense table with a flag (e.g. is_settlement) to distinguish the two, versus two separate models (Expense and Settlement).

Decision: Two separate models. Expense represents shared spending that gets split among members; Settlement represents a direct payment from one person to another that reduces an existing debt.

Why: The two have fundamentally different shapes and different downstream logic. An expense needs a split breakdown (ExpenseSplit rows, a split_type, participants); a settlement only needs a payer, a recipient, and an amount. The CSV itself demonstrates why conflating them is a problem — rows 14 and 38 are settlements logged as equal-split expenses, which (if imported as-is) would incorrectly spread that money's "cost" across the whole group instead of crediting it to the specific debt between two people. Keeping them separate is also what makes Aisha's "one number per person, who pays whom" view simple to compute: it's (sum of shares owed via Expense) − (sum of Settlement payments), with each term coming from a single table.

5. Split type modeling: one enum on Expense, nullable columns on ExpenseSplit

Options considered: A separate table per split type (e.g. EqualSplit, ExactSplit, PercentageSplit, SharesSplit), versus a single ExpenseSplit table with a split_type enum on the parent Expense and nullable type-specific columns (amount_paise, percentage, shares) on ExpenseSplit.

Decision: Single ExpenseSplit table with nullable columns, and split_type (equal / exact / percentage / shares) stored once on Expense.

Why: All four split types ultimately resolve to the same thing — a list of (user, amount_paise) pairs that the balance calculation consumes. Separate tables per type would mean the balance query has to union four tables, and adding a fifth split type later would mean a new table plus a new code path everywhere balances are computed. With a single table, amount_paise is always the final computed value (filled in at write time regardless of split type — for equal it's total / member_count, for percentage it's total * pct / 100, for shares it's total * user_shares / total_shares), while percentage and shares are retained alongside it for exact/audit display and for Rohan's "show me exactly which expenses make up this number" requirement. The CSV's two split types that needed normalization — "unequal" (row 12) and "share" (row 22) — map to exact and shares respectively.

6. Currency handling: store original + rate + computed INR total

Options considered: Convert everything to INR at import time and discard the original currency/amount, versus storing the original amount and currency alongside a stored exchange rate and a computed INR total.

Decision: Expense stores original_amount_paise, currency_code, exchange_rate_to_inr (NUMERIC(10,6)), and total_inr_paise (computed at write time). All balance arithmetic uses total_inr_paise exclusively; the original fields are for display and audit only.

Why: Priya's complaint — "the sheet pretends a dollar is a rupee" — is exactly the failure mode of discarding currency information. Keeping the original amount and currency means the app can display "this expense was $84, charged as ₹7,098 at 84.50" rather than silently presenting a number the person never actually paid. Computing total_inr_paise once at write time (rather than re-converting on every balance query) keeps the balance calculation simple and avoids exchange-rate drift if rates are later updated.

7. Import pipeline is staged, not direct-insert

Options considered: Parse the CSV and insert valid rows directly into Expense/Settlement on upload (rejecting or skipping bad rows silently), versus a staged pipeline (ImportSession → ImportRow → ImportAnomaly) where rows are held in a pending state until anomalies are resolved.

Decision: Staged pipeline. Every CSV row becomes an ImportRow with raw_data (JSON) and a status (imported / pending_review / skipped / rejected). Detected problems become ImportAnomaly rows with a suggested action and a user_decision field that starts empty. Nothing is written to Expense or Settlement until either no anomalies were found for that row, or the user has explicitly decided on each one.

Why: This is the direct technical answer to Meera's requirement — "clean up the duplicates, but I want to approve anything the app deletes or changes." A direct-insert approach with silent skipping or guessing fails the assignment's explicit "a crashed import and a silent guess are both failing answers" criterion. Staging also means the import report (a required deliverable) is just a query over ImportRow/ImportAnomaly grouped by anomaly type, rather than something that has to be reconstructed after the fact.

8. Primary keys: UUID

Options considered: Django's default auto-incrementing integer primary keys, versus UUIDs (uuid.uuid4) as primary keys on every table.

Decision: UUID primary keys.

Why: API resource IDs that are sequential integers leak information (e.g. how many expenses exist total, or roughly when a record was created relative to others) and are easy to guess/enumerate. UUIDs avoid this with no real downside at this scale. PostgreSQL has native UUID column support, and Django supports models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False) directly.


9. Remainder rule: payer absorbs rounding dust

Options considered: Round up for everyone (breaks the sum(splits) == total invariant by creating phantom paise); largest remainder method (fair for unequal shares but needs a tiebreaker for equal splits, adding complexity); assign remainder to a fixed person (the payer).

Decision: Floor every participant's share to whole paise, compute remainder = total_inr_paise − sum(floored shares), add the remainder paise to the payer's split.

Why: The critical invariant is sum(ExpenseSplit.amount_paise) == Expense.total_inr_paise — if this breaks, Aisha's "one number per person" view drifts from the actual expenses. Rounding up for everyone violates this (e.g. 1575 paise ÷ 2 → 788 + 788 = 1576 ≠ 1575). Flooring + remainder assignment preserves it exactly every time: the remainder is always between 0 and n-1 paise for n people. Assigning to the payer is deterministic, one line of code, and trivially explainable in the live session ("the payer absorbs rounding dust"). The largest remainder method is more "fair" for unequal splits but adds code complexity for a difference that is at most n-1 paise — not worth the tradeoff for this project.

10. Authentication: JWT with simplejwt refresh + blacklist

Options considered: Django session-based auth with cookies, versus JWT (access + refresh tokens) via djangorestframework-simplejwt.

Decision: JWT using djangorestframework-simplejwt with refresh tokens and the token blacklist app for revocation.

Why: Frontend (Vercel) and backend (Railway) are on different domains. Cookie-based sessions across domains require SameSite=None; Secure cookies plus CORS credential configuration, and Django's session auth expects a CSRF token fetched and attached on every mutating request — significant cross-origin complexity. JWT in an Authorization: Bearer <token> header sidesteps all of that: no cookies, no CSRF dance, just a header on each request. The refresh + blacklist pattern handles the revocation gap that stateless tokens create (e.g. on logout, the refresh token is blacklisted so it can't mint new access tokens). Session auth is genuinely simpler when frontend and backend share a domain, but that's not our architecture.

11. Frontend: React SPA with Vite, deployed on Vercel

Options considered: React SPA (Vite) deployed on Vercel, Django templates with HTMX (single deploy), Next.js on Vercel.

Decision: React SPA bootstrapped with Vite, deployed to Vercel, communicating with the DRF backend via JWT.

Why: Aligns with existing MERN background (React is already familiar). A separate SPA is the natural frontend for a cross-origin JWT-authenticated API — the JWT decision already committed us to this architecture. Django templates would make JWT pointless (session auth is simpler same-origin) and produce a less modern frontend. Next.js adds SSR complexity beyond what the project needs, and its framework conventions would need explaining in the live session alongside Django.

12. Deployment: Railway (backend) + Neon (Postgres) + Vercel (frontend)

Options considered: Railway for both backend and Postgres; Railway backend + Neon Postgres; Render backend + Neon Postgres.

Decision: Railway for the Django/DRF backend, Neon for serverless PostgreSQL, Vercel for the React SPA.

Why: Railway gives an always-on backend with no cold-start penalty (critical for the live evaluation session — no 30-60 second Render cold starts). Neon's free tier auto-suspends the database when idle, so it persists long-term without burning Railway credits. Vercel is the standard deployment target for Vite-built SPAs. Each platform handles its concern cleanly: Vercel serves static assets, Railway runs the application server, Neon hosts the database.

13. ExchangeRate table: dropped

Options considered: Keep ExchangeRate as a standalone lookup table for historical rates, versus drop it and rely on the exchange_rate_to_inr snapshot already stored on Expense.

Decision: Drop the ExchangeRate table. Schema is now 10 tables.

Why: Decision #6 already stores the exchange rate as a snapshot on each Expense (exchange_rate_to_inr). A separate rate-lookup table only earns its place if multiple features need historical rate data beyond that per-expense snapshot — nothing in the current requirements does. Removing it simplifies the schema from 11 to 10 tables without dropping any functionality. Each remaining table directly maps to a specific requirement.

14. Currency table uses a natural primary key (exception to decision #8)

Options considered: UUID primary key (consistent with all other tables), versus the ISO 4217 currency code (e.g. "INR", "USD") as the primary key.

Decision: Currency.code (CharField, max_length=3) is the primary key. This is the only table that does not use a UUID.

Why: Currency is a small, static lookup table (2–3 rows in this project) that is never exposed as an API resource. Its primary key is referenced in foreign keys on Expense, where "INR" and "USD" are far more readable than UUIDs — in admin displays, raw SQL during the live demo, and migration files. The UUID rationale (preventing enumeration and ID guessing on API resources) does not apply to a table whose entire contents are public ISO standards.

15. The _paise suffix convention for monetary integer fields

Options considered: Name all monetary fields generically (e.g. amount, total), versus using an explicit _paise suffix.

Decision: Every IntegerField that stores money is suffixed with _paise (e.g. original_amount_paise, total_inr_paise, amount_paise). The suffix means "integer count of the smallest currency unit" — paise for INR, cents for USD — not literally Indian paise in every case.

Why: The suffix serves as a built-in type annotation at the schema level. Any developer reading the code (or an evaluator pointing at a random line) can immediately tell that total_inr_paise = 158900 means ₹1,589.00, not ₹158,900. It makes the division-by-100 display conversion self-documenting and prevents the most common misreading of integer-money fields. The slight misnomer for non-INR currencies (USD cents called "_paise") is acceptable because all balance arithmetic happens in INR paise anyway (decision #6) — the original currency amount is stored and displayed but never used in calculations.

