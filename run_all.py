"""
Rebuild both projects from the data files: run the engines, the tests, the
generated documents and the Excel packs. Stops at the first step that fails.

Usage:  python run_all.py            (add --regenerate-data to rebuild the synthetic inputs first)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
P1, P2 = ROOT / "01_lcr_reporting_pack", ROOT / "02_multi_country_template_engine"

STEPS = [
    (P1, "src/run_lcr.py", "LCR engine: load positions, apply rules, compute ratio, explain movements"),
    (P1, "src/run_uat.py", "LCR UAT: 51 hand-calculated cases"),
    (P1, "src/independent_check.py", "LCR independent re-performance in plain Python"),
    (P1, "src/build_docs.py", "LCR data dictionary and rule catalogue"),
    (P1, "src/build_excel.py", "LCR Excel reporting pack"),
    (P2, "src/run_regression.py", "Template engine: apply CR-001 and run the regression"),
    (P2, "src/run_reports.py", "Template engine: render all returns"),
    (P2, "src/run_control_tests.py", "Template engine: negative tests and onboarding test"),
    (P2, "src/build_docs.py", "Template engine: controls catalogue and mapping specification"),
    (P2, "src/build_excel.py", "Template engine: Excel returns pack"),
]
DATA_STEPS = [
    (P1, "src/generate_data.py", "LCR synthetic positions"),
    (P2, "src/seed_baseline.py", "Template engine synthetic ledger and metadata v1.0"),
]


def main() -> int:
    steps = (DATA_STEPS if "--regenerate-data" in sys.argv else []) + STEPS
    for i, (cwd, script, label) in enumerate(steps, start=1):
        print(f"\n[{i}/{len(steps)}] {label}\n      {cwd.name}/{script}")
        result = subprocess.run([sys.executable, script], cwd=cwd, capture_output=True, text=True)
        tail = [ln for ln in result.stdout.strip().splitlines() if ln.strip()][-2:]
        for ln in tail:
            print("      " + ln)
        if result.returncode != 0:
            print(result.stdout[-2000:])
            print(result.stderr[-2000:])
            print(f"\nFAILED at step {i}: {script}")
            return 1
    print("\nAll steps completed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
