import json
import os
import glob
from explainer import explain

here = os.path.dirname(os.path.abspath(__file__))
pattern = os.path.join(here, "..", "data-mock", "decision_*.json")

for path in sorted(glob.glob(pattern)):
    with open(path, encoding="utf-8") as fh:
        decision = json.load(fh)
    msg = explain(decision)
    print("=" * 60)
    print("FILE:", os.path.basename(path))
    print("SUBJECT:", msg["subject"])
    print("BODY:", msg["body"])
    