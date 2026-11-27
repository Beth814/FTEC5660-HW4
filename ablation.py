"""Run one public ablation with the unchanged course runner, or check all retrievers offline."""
import argparse
import csv
from pathlib import Path
import sys
import tempfile

import hw4


STAGES = {"B0": 0, "V1": 1, "V2": 2, "V3": 3, "V4": 4, "V5": 5}


def offline(folder):
    corpus = hw4.load_corpus(folder / "corpus")
    questions = hw4.load_json(folder / "questions.json")
    gold = hw4.load_json(folder / "ground_truth.json")
    docs = hw4.load_json(folder / "docs.json")
    tables = hw4.load_json(folder / "tables.json")
    print("Offline checks only. Answer accuracy needs the fixed generator.")
    for name, stage in STAGES.items():
        hw4.STAGE = stage
        hw4.COMPANY_NAMES.clear()
        groups = {f: hw4.chunk_document(f, html) for f, html in corpus.items()}
        chunks = [chunk for group in groups.values() for chunk in group]
        index = hw4.build_index(chunks)
        passed = sum(not hw4.document_problems(groups[f], None, meta, f) for f, meta in docs.items())
        allowed = {id(chunk) for chunk in chunks}
        hits = kept = rejected = answerable = 0
        parse_total = 0
        for qid, question in questions.items():
            retrieved = hw4.retrieve(index, question)
            assert len(retrieved) <= 5 and all(id(c) in allowed for c in retrieved)
            parse_total += hw4.parse_score(hw4.parse_query(question), gold[qid])
            if gold[qid]["evidence"]:
                answerable += 1
                kept += bool(retrieved)
                hits += hw4.retrieval_hit(retrieved, gold[qid])
            else:
                rejected += not retrieved
        print(f"{name}  docs={passed}/{len(docs)}  parse={parse_total/len(questions):.1%}  "
              f"recall={hits}/{answerable}  kept={kept}/{answerable}  "
              f"rejected={rejected}/{len(questions)-answerable}", flush=True)
    scores = [hw4.table_score(hw4.table_to_text(t["html"]), t) for t in tables]
    print(f"Final table score: {sum(scores)/len(scores):.1%} across {len(scores)} tables.")


def live(name, folder, output):
    hw4.STAGE = STAGES[name]
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        candidate = Path(work) / "results.csv"
        sys.argv = [sys.argv[0], "--data-folder", str(folder), "--output", str(candidate)]
        hw4.main()
        with candidate.open(encoding="utf-8") as file:
            rows = list(csv.DictReader(file))
        if not rows or any(not r["answer"].strip() or r["valid"] != "True" for r in rows):
            raise SystemExit("Incomplete run. Check the generator errors above and rerun this variant. "
                             "No completed result has been replaced.")
        candidate.replace(output)
    print(f"Completed {name} -> {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["offline", *STAGES])
    parser.add_argument("--data-folder", type=Path, default=Path("public_test"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.mode == "offline":
        offline(args.data_folder)
    else:
        live(args.mode, args.data_folder, args.output or Path(f"{args.mode}_results.csv"))
