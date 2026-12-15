# Question-bank source provenance register

**Scope:** the 50 active RRB NTPC quantitative questions asserted by `backend/supabase/seed_assertions.sql` and seeded by `backend/supabase/seed_verified_math.sql`.

This register fingerprints the exact PDF files available in the project workspace. It does **not** establish that either PDF is an official RRB publication, that its publisher owns the material, or that redistribution rights have been granted.

## Source files

| Source file (exact filename) | Questions attributed in the seed | SHA-256 | Publisher / issuer | Rights status |
|---|---:|---|---|---|
| `RRB_NTPC_UG_2025_Exam_Maths_Questions_in_English_Hard_To_Easy_Chapterwise.pdf` | 49 | `35e8460eeb07dd2cdd10a6e9d3c932a9e9641134212961fc24ed90519d104059` | Unknown; filename suggests a chapterwise compilation, not proof of an RRB-issued paper | Unknown; permission/licence not supplied |
| `RRB NTPC CBT-2 2024-25 (Undergraduate level)  English.pdf` | 1 | `e489d71cba1187bfb713f9bfc5371cedf07c4894c262172082c7a2e00e7bd349` | Unknown; PDF identifies a test date and exam, but the issuer/publisher is not established by the filename alone | Unknown; permission/licence not supplied |

The fingerprints were computed from the uploaded PDF bytes with SHA-256. Recompute them before an audit if the source files are replaced or re-exported.

## What the current repository evidence means

- The seed SQL records a source filename, PDF page, printed page where available, question number, exam date and shift for each question.
- The seed comments state that question wording, options and answer labels were checked against the uploaded PDFs. The database `source_verified=true` flag is therefore a content-check assertion in the current seed; it is **not** independent reviewer approval, proof of answer-key correctness, official-source authentication, or legal clearance.
- The 49-question source is a compiled chapterwise PDF. Do not describe those questions as official RRB papers unless the original paper/official answer key is independently located.
- The CBT-2 PDF contributes only Q4 on its PDF page 1. Its visible test date is 20/12/2025; a shift is not recorded in the seed.
- Worked solutions are independently authored in the seed and are not represented as verbatim source explanations.

## Required release audit

1. Match all 50 database question records to the referenced PDF page and question number. Preserve exact wording, numbers, units and all four options; do not silently repair source text.
2. Compare every stored answer key with the source answer label where present, then independently solve each problem. Record discrepancies as review findings; do not overwrite the source silently.
3. Record a named reviewer and review date for every question.
4. Establish the original publisher/issuer, official source URL (where available), and a documented licence/permission or other lawful distribution basis.
5. Depublish any question whose provenance, answer key or rights basis cannot be established before public distribution.

## Safe handling

The source PDFs are intentionally not copied into this repository. Keep source files in the controlled project workspace and use the SHA-256 values above to identify the exact copies reviewed. Never use generated, paraphrased or reconstructed questions to fill gaps in the bank.

## Related source records

- [Starter and complete curated seed](../../backend/supabase/seed_verified_math.sql)
- [Seed structural assertions](../../backend/supabase/seed_assertions.sql)
- [Release gate: independent question provenance, answer accuracy and content rights](https://github.com/vikasvijigiri/tayar.ai/issues/34)
