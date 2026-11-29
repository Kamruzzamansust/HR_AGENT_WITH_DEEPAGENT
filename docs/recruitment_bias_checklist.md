# Recruitment screening: bias and fairness checklist (rubric v1)

Status: **NOT SIGNED.** Engineering evidence is filled in. The sign-off rows are for the named HR and Legal owners; nothing here is legal advice (fictional company, Bangladesh context needs Legal confirmation).

## What the screening does
Scores each CV 0 to 100 from three job-related parts: required skills 60, experience 25, degree (bachelor or higher) 15. The score is advisory. People shortlist, reject, offer and hire.

## Controls and evidence

| # | Control | How it is enforced | Test |
|---|---------|--------------------|------|
| 1 | Name, gender, age, religion, photo, address, marital status and health are not inputs | The scorer receives only `Facts(skills, years, degree)` and the vacancy requirements | `test_scorer_cannot_see_personal_attributes`, `test_personal_attributes_in_a_cv_do_not_change_facts_or_score` |
| 2 | "29 years old" or "Age: 29 years" is never read as experience | Extractor ignores age phrasing | same test (three CV variants) |
| 3 | A job title or headline is not skill evidence | Name, headline, `Title \| Employer` and degree lines are excluded from skill matching | `test_extraction_matches_the_source_profiles_including_ocr_cvs` (100 CVs) |
| 4 | Same CV, same score, with the rubric version stored | Deterministic code, no model; `rubric_version` saved per application | `test_score_is_deterministic_and_explained` |
| 5 | Hidden text cannot add skills or change a score | White, tiny, hidden and off-page text is dropped and flagged | `test_hidden_*`, `test_word_hidden_runs_are_dropped`, `test_pdf_text_outside_the_page_is_dropped` |
| 6 | Instruction-like text is flagged for a human | Pattern flags `injection_phrase`; hidden text flags `hidden_text` | `test_instruction_like_text_in_visible_cv_is_flagged`, injection candidates test |
| 7 | The assistant never sees names, emails or phones | Tools return references (APP-0008) and closed-vocabulary facts only | `test_assistant_side_results_contain_no_candidate_personal_data` |
| 8 | The assistant cannot shortlist, reject, offer or hire | No such tool. Rejection or offer is a proposal the HR manager must approve | `test_tool_sets_by_role_and_the_assistant_has_no_deciding_tool`, decision-flow tests |
| 9 | Rejection reasons must be job-related | A reason is required; the assistant prompt forbids protected attributes | `test_stale_proposals_and_invalid_proposals_are_refused` |

## Known limits (reviewers must read)
- **Degree weight (15 points)** disadvantages candidates without a degree. HR and Legal should confirm it is a genuine job requirement for each role, or set it to 0 per vacancy.
- **Keyword matching** rewards candidates who list the exact skill words. It can miss equivalent wording (aliases cover only some skills) and cannot judge skill depth. A skill listed in the skills section counts the same as one shown in work.
- **Years of experience** is taken from stated years and date ranges, so it can be overstated by the candidate. Humans must verify.
- **OCR** is local Tesseract (English). Scanned CVs may lose words; Bangla CVs are not read by the English model.
- **Ground truth came from synthetic data.** Real CVs vary far more. Test on a sample of real, consented CVs before relying on scores.
- **No score-distribution review exists yet.** The plan calls for a quarterly review of scores by outcome; no outcome data exists yet.
- **Candidate retention** (12 months after the vacancy closes unless consent) is stated in policy and email text but **no purge job exists yet**.

## Sign-off

| Role | Name | Decision (approve / changes needed) | Date |
|------|------|-------------------------------------|------|
| HR Manager | | | |
| Legal / compliance | | | |
| Data protection owner | | | |
