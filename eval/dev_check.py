"""STEP 6b: dev_check.py - try a prompt or guard change on DEVELOPMENT products only, before the unseen ones.

    python eval/dev_check.py --models gpt-6-luna gpt-4.1-mini --products 200002 200004 200006
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import explain  # noqa: E402
import pipeline  # noqa: E402
import settings  # noqa: E402
from reasons import ai_changes  # noqa: E402

SPLIT = json.loads((Path(__file__).resolve().parent / "split.json").read_text(encoding="utf-8"))

parser = argparse.ArgumentParser()
parser.add_argument("--models", nargs="+", required=True)
parser.add_argument("--products", nargs="+", required=True)
args = parser.parse_args()
blocked = set(args.products) & set(SPLIT["holdout_unseen"])
if blocked:
    raise SystemExit(f"{sorted(blocked)} are kept unseen for evaluation: use eval/run_eval.py")
values = settings.load()
data = pipeline.load(*settings.data_folders(values))
for model in args.models:
    for product in args.products:
        view = pipeline.product_view(data, product)
        changes = ai_changes(view)
        answer = explain.explain(f"{product} {view['name']}", changes, set(),
                                 {**values, "LLM_MODEL": model, "LLM_TIMEOUT": "90"})
        print(f"{model:13} {product} {answer['status']:22} {answer.get('ms', 0):6} ms  explained "
              f"{len(answer['items'])}/{len(changes)}  problems {len(answer['problems'])}")
