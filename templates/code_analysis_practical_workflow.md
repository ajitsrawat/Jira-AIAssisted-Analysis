# Code Analysis — practical workflow (one issue → all issues)

This matches how the R&R Jira workflow is meant to be used for **Code Analysis** (`technical_analysis` + `current_vs_proposed_changes` in `*_ai_result.json`, with `code_path_proof` / deep path proof sourced from each `*_analysis_bundle.json` where applicable).

---

## Functional Jira: how to analyse a code fix (requirements)

Use this sequence for **functional** issues (code-defect / behaviour-fix work). Steps **1–3** are already covered by the **bundle generation** path (Jira snapshot, attachments, correlation). Steps **4–10** are what you complete for a full review, then reflect in the **AI result JSON** and (when applying) the **Jira comment**.

| Step | What to do |
|------|------------|
| **1** | Analyse the **Description** field (problem statement, test steps, expected vs observed, environment). |
| **2** | **Download attachments**; if compressed, extract; **analyse** logs, configs, traces, or other artefacts. |
| **3** | **Correlate** synopsis, description, and attachments — state the **problem statement** in your own words. |
| **4** | **Identify probable component(s)** (Jira Components field, symptoms, paths in logs; align with `RR_COMPONENTS` / team scope where rules apply). |
| **5** | **Locate the codebase** for that component (repo roots, modules, `deep_code_path_proof` / keyword hits from the bundle, team Excel mapping). |
| **6** | Against the **problem statement**, **inspect the codebase** for a plausible defect (logic, config, edge case, regression). |
| **7** | Give a **verdict**: issue confirmed, not an issue, inconclusive / needs more data, etc. (`technical_analysis.verdict` in JSON). |
| **8** | If **not an issue**: put the **detailed technical rationale** in **`technical_analysis.comment`** (and post the same to Jira **Comment** when you apply). |
| **9** | If **it is an issue**: put the **detailed technical analysis** (root cause, scope, risk) in **`technical_analysis.comment`** (and Jira **Comment** when applying). |
| **10** | Put **existing vs suggested code** in **`current_vs_proposed_changes`** (`current_code` / `proposed_code`) — this is the **“Current v/s proposed Changes”** section in the GUI. |

**Consistency rule:** The Jira **Comment** you post should match the analysis captured in **`technical_analysis.comment`** (steps 8–9). The **diff / proposal** belongs in **`current_vs_proposed_changes`** (step 10), not duplicated as a wall of text in the comment unless you intentionally summarize.

---

## Mapping: steps → artefacts in this repo

| Steps | Where it lives |
|-------|----------------|
| 1–3 | `*_analysis_bundle.json` (summary, description, attachment metadata/paths, `code_analysis_context`, `deep_code_path_proof` after bundle job). |
| 4 | `analysis_ui_payload.data_analysis.suggested_components`; validate against `rr_components.py` / team rules. |
| 5–6 | Bundle proof + local repo search in Cursor; **`technical_analysis.code_path_proof`** (or deep path proof text) in `*_ai_result.json`. |
| 7 | **`technical_analysis.verdict`** |
| 8–9 | **`technical_analysis.comment`** → same text intended for Jira **Comment** when posting. |
| 10 | **`current_vs_proposed_changes.current_code`** / **`proposed_code`** → **Current v/s proposed Changes** in the GUI. |

---

## What you are tuning

- **Per issue (data):** summary, description, comments, attachments → drive keywords and `deep_code_path_proof` when the bundle is generated.
- **Shared (once):** Python heuristics in `jira_rr_workflow_gui.py` (`_extract_code_analysis_context`, `_extract_deep_code_path_proof`) and/or the **Cursor** step that fills or edits `*_ai_result.json`.

You do **not** copy one ticket’s proof lines to every other ticket. You refine **rules**, then **re-run** the pipeline for all keys.

---

## Phase A — Golden issue (validate on one ticket)

1. **Open the issue** in the GUI from the release list (25.7 / 26.7 tab).
2. **Generate Analysis Bundle** (or **Force Regenerate Bundle** if Jira/data changed).
3. Inspect outputs:
   - Bundle:  
     `.cursor/generated/AI analysis and Results/<KEY>_analysis_bundle.json`  
     Check `code_analysis_context.top_matches` and `deep_code_path_proof.proof_points`.
   - After you have an `*_ai_result.json` (Cursor or `bulk_refresh_ai_results_from_bundles.py`), open the issue tab and read **Code Analysis (Deep Path Proof)**.
4. **Decide what to change:**
   - **Wrong files ranked / weak proof:** adjust shared logic in `jira_rr_workflow_gui.py` (keyword weights, scan roots, proof extraction), then regenerate **bundles** for affected issues.
   - **Narrative / schema / richer commentary:** edit in Cursor and save `*_ai_result.json`, or adjust `bulk_refresh_ai_results_from_bundles.py` `build_draft_payload` if you want the **rule-based** JSON to change for everyone.

5. Repeat A until **one** representative issue looks right for your team’s bar.

---

## Phase B — Apply to all issues in a release

1. **Regenerate bundles** for the whole list (GUI: **Generate Bundles (All in list)** or **Force Regenerate Bundles (All)** on that release).
2. **Refresh AI result JSON** next to each bundle:
   - **Cursor:** use the batch prompt the GUI can copy when bundles need refresh (paths per issue), **or**
   - **Rule-based draft (same shape as GUI):** from repo root:
     ```text
     python .cursor/scripts/bulk_refresh_ai_results_from_bundles.py
     ```
     Or pass explicit keys:
     ```text
     python .cursor/scripts/bulk_refresh_ai_results_from_bundles.py CFXFM-10001 CFXFM-10002
     ```
3. **Load into GUI:** **Load AI Results (All in list)** on that release so tree status and tabs stay consistent.
4. Spot-check **2–3 other keys** (not only the golden issue) to ensure shared rules generalize.

---

## Helper: print paths and commands

From the repo root:

```text
python .cursor/scripts/code_analysis_workflow.py CFXFM-12345
python .cursor/scripts/code_analysis_workflow.py --keys-file .cursor/generated/my_keys.txt
```

Prints absolute paths to bundle and `*_ai_result.json`, plus copy-paste commands for bulk refresh.

---

## Quick reference — file roles

| File | Role |
|------|------|
| `*_analysis_bundle.json` | Jira snapshot + `code_analysis_context` + `deep_code_path_proof` (from GUI bundle job). Covers analysis **steps 1–3** (and seeds **5–6**). |
| `*_ai_result.json` | What the GUI loads: **`technical_analysis`** (verdict, comment, code_path_proof, category) → **Code Analysis**; **`current_vs_proposed_changes`** → **Current v/s proposed Changes**. |
| `bulk_refresh_ai_results_from_bundles.py` | Builds a **draft** `*_ai_result.json` from the bundle (same normalization as GUI). |

---

## R&R component → suggested repo (Excel)

- `RR_COMPONENTS` in `rr_components.py` lists **every** Jira component seen on issues in the `R&R_Components` filter (large union).
- For **R&R product** rows only, use `rr_team_scoped_components.py` and the generated Excel:
  - `python .cursor/scripts/export_rr_components_excel_template.py`
  - Output: `.cursor/generated/RR_components_suggested_repo_template.xlsx` (CFX line + ICM, KPP, Kafka, DBM, DBSH).
- Full union export (optional): `python .cursor/scripts/export_rr_components_excel_template.py --full-filter-union`

---

## When something still looks “generic”

- Regenerate **bundle** after changing heuristics so `deep_code_path_proof` updates.
- Regenerate **`_ai_result.json`** after bundle changes so Code Analysis is not stale (mtime vs bundle).
