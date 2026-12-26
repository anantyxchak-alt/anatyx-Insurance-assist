# Honest Multi-Insurer Evaluation Harness

`sample_data/golden/` contains **1 synthetic policy and 5 synthetic bills** — it is a regression suite, NOT proof of production accuracy across real Indian insurers.

To evaluate honestly on anonymised real bills and policies from multiple insurers (e.g., Star Health, HDFC ERGO, ICICI Lombard, Niva Bupa, Care Health):

1. Create a **gitignored** folder outside this repo containing:
   - `ground_truth.json` (`{ "synthetic": false, "scenarios": [ ... ] }`, matching the schema in `sample_data/golden/ground_truth.json`; each scenario may include its own `"clauses"` array and `"diagnosis"` string)
   - `policy_clauses.json` (fallback default clause list)
   - `bills/` (anonymised PDFs referenced by `filename`)
2. Ensure every bill & policy is **anonymised before committing or running** (zero patient names, PAN, Aadhaar, ABHA, phone numbers, or emails).
3. Run:
   ```sh
   python backend/eval/run_eval.py --dataset /path/to/anonymised_eval/
   ```

The scorecard reports **3 independent metrics**:
1. **Extraction accuracy** — items read correctly from PDFs.
2. **Clause match accuracy** — top-1 exact clause code + safe `needs_checking` rate.
3. **Amount accuracy** — exact Decimal total match, MAE (₹), and max absolute error (₹).
