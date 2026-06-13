SCOPE.md

Project

A Splitwise-style shared expense tracker built for five (later six) flatmates — Aisha, Rohan, Priya, Meera, Dev (a one-trip guest), and Sam (joined mid-April) — using Django REST Framework and PostgreSQL.

Database schema

The schema has ten tables. Each is described below along with the reasoning for why it exists as a separate entity.

User holds login credentials and identity (email, name, phone). Every other table that refers to a person points here.

Group represents a shared expense context — in this case, the flat. It records who created it and when.

GroupMembership is the temporal junction between User and Group. Because Meera left at the end of March and Sam joined mid-April, a plain many-to-many relationship cannot answer "was this person a member on this date?" This table adds joined_at and left_at so membership has a start and an end, giving a full audit trail instead of silently adding/removing rows.

Currency is a small lookup table (code, symbol, name) used by Expense. Needed because part of the trip spending was in USD.

Expense is the core record of money spent: who paid, how much, in what currency, on what date, and how it should be split (split_type). It also stores the computed INR total so balance calculations never need to re-derive currency conversion.

ExpenseSplit is the one-to-many breakdown of an Expense across the people who owe a share. It has nullable columns (amount_paise, percentage, shares) because different split types populate different fields — exact splits use amount_paise, percentage splits use percentage, shares splits use shares, and equal splits compute amount_paise at write time from the member count.

Settlement is deliberately separate from Expense. An expense is "money spent on something shared"; a settlement is "money transferred to clear a debt." The CSV conflates these (rows 14 and 38), which is anomaly #3 and #4 below — keeping them as separate tables is what makes that conflation detectable and fixable.

ImportSession represents one CSV upload — tracks the file, which group it's importing into, who triggered it, and rollup counts (imported / flagged / skipped).

ImportRow is one row of the CSV, stored with its raw data as JSON (raw_data) so nothing is lost even if a field can't be parsed. Its status (imported / pending_review / skipped / rejected) drives the import report.

ImportAnomaly is one detected problem on an ImportRow — its type, a human-readable description, a suggested action, and the user's actual decision. This is what makes the import report possible and is how Meera's "I want to approve anything the app deletes or changes" requirement gets satisfied — nothing is auto-applied without a recorded decision.

CSV anomaly log

Sixteen distinct problems were found in expenses_export.csv (the assignment said "at least 12"). Each is logged here with its type, source row(s), description, and the handling policy. The anomaly types listed in the "Type" column should map directly to the ImportAnomaly.anomaly_type enum.

#Row(s)ProblemAnomaly typePolicy16"dinner - marina bites" duplicates row 5 ("Dinner at Marina Bites") — same date, amount, payer, splitEXACT_DUPLICATEFlag row 6 as a likely duplicate of row 5; surface both to user; default suggestion is skip row 6224, 25Same Thalassa dinner logged twice with different amounts (₹2400 vs ₹2450) by different peopleDUPLICATE_AMOUNT_MISMATCHFlag both rows together; no automatic winner — user picks which (or both, or neither)314"Rohan paid Aisha back" — a settlement recorded as an expense with no split_typeSETTLEMENT_AS_EXPENSEDetect via keyword heuristic ("paid ... back") plus blank split_type; reclassify into Settlement table on user approval438"Sam deposit share" — Sam's move-in deposit to Aisha, recorded as an equal-split expenseSETTLEMENT_AS_EXPENSESame reclassification path as #3515Pizza Friday percentages: 30+30+30+20 = 110%, not 100%PERCENTAGE_OVERFLOWBlock import of this row's split until resolved; flag with the computed total and ask user to correct632Weekend brunch: same 30+30+30+20 = 110% issuePERCENTAGE_OVERFLOWSame as #5726Parasailing refund: amount = -30 USDNEGATIVE_AMOUNTDescription contains "refund" — default suggestion is to treat as a credit (reduces the relevant expense's effective total) rather than an error, but still flagged for confirmation827Date field is "Mar-14" — not a parseable calendar dateDATE_FORMAT_INVALIDCannot infer year reliably; flag row and block import until user supplies a full date934Date "04-05-2026" is ambiguous (04-May or 05-April?); note in row admits thisAMBIGUOUS_DATEFlag with both interpretations shown; user picks. Default heuristic: prefer DD-MM-YYYY since most other rows in the file follow that pattern, but never apply silently1013paid_by is blank ("can't remember who paid")MISSING_FIELDBlock import of this row; surface as "payer unknown" until user assigns one1128currency is blank ("forgot to set currency")MISSING_FIELDFlag; default to INR only with explicit user confirmation, never silently1231Amount = 0, note says "counted twice earlier - fixing later"ZERO_AMOUNTFlag as suspicious rather than auto-skipping — a zero-amount expense could be intentional (e.g. a placeholder) but is unusual enough to need a human look1310Amount = 899.995 — sub-paise precision that an integer-paise column cannot store exactlySUB_PAISE_PRECISIONRound to the nearest paise (89999 → 90000 using standard rounding); documented in DECISIONS.md as the rounding rule1423split_with includes "Dev's friend Kabir" — not a registered user in any groupUNKNOWN_MEMBERFlag; block import of this row's split until Kabir is added as a (possibly guest) user or removed from the split1536Meera is listed in the April 2 groceries split, but she left the group at the end of MarchMEMBERSHIP_VIOLATIONFlag; default suggestion is to recompute the split excluding Meera, but require user confirmation before applying1642split_type says "equal" but split_details contains share values (Aisha 1; Rohan 1; Priya 1; Sam 1)CONFLICTING_SPLIT_TYPEFlag; ask user whether the row should be treated as equal (ignore split_details) or shares (use split_type = shares)

Additional normalization issues (not counted toward the 16, but handled in the same pass)

Several rows have inconsistent naming for the same person: "Priya S" (row 11), "priya" lowercase (row 9), and "rohan " with a trailing space (row 27). These are resolved via a canonical name map built from the group's member list, with fuzzy/case-insensitive matching — any name that doesn't match a known member after normalization becomes an UNKNOWN_MEMBER anomaly (see #14).

The split_type values "unequal" (row 12) and "share" (row 22) are non-standard spellings of the enum values used elsewhere. These are normalized via a mapping table (unequal → exact, share → shares) before validation, so they don't get flagged as separate anomalies.

Row 7's amount value "1,200" is comma-formatted by Excel and wrapped in quotes — Python's csv module handles the quoting correctly, but the comma must still be stripped before converting to an integer. Noted here as a parsing detail, not a user-facing anomaly.