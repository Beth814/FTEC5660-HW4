"""Build an evidence-linked Task 5 draft from completed official public runs."""
from pathlib import Path
import csv
import sys
from ablation import STAGES
from hw4 import load_json


def share(rows, field, expected):
    return sum(r[field] == expected for r in rows) / len(rows)


def write_report(folder):
    stages = [
        "Naive BM25", "Serialize table rows with their headers",
        "Route by company, document type and year",
        "Rerank by the strongest single evidence line",
        "Reserve a result for each comparison company",
        "Abstain on missing scope or insufficient metric coverage",
    ]
    lines = [
        "## Homework 4 solution", "", "### Retrieval pipeline", "",
        "```mermaid", "flowchart TD", 'A["HTML reports"] --> B["Read metadata and serialize tables"]',
        'B --> C["Split text and build BM25 index"]', 'Q["Question"] --> P["Extract companies, year and report type"]',
        'C --> R["Rank eligible chunks"]', "P --> R", 'R --> S{"Enough evidence?"}',
        'S -->|Yes| G["Up to five chunks for the fixed generator"]',
        'S -->|No| N["Empty list"]', "```", "",
        "The parser reads each report heading and stores the source, company, document type and fiscal year. "
        "Table rows repeat their column headers and retain the caption in the serialized table. "
        "A recursive splitter produces 950-character chunks with 100 characters of overlap. "
        "BM25 ranks lower-case whitespace tokens. The query parser identifies the requested companies, year and "
        "report type. Annual figures use the matching report if available, then the prior-year column of the next report. "
        "Within the eligible pool, the strongest matching line breaks passages apart by relevance, with BM25 as the tie-breaker. "
        "Comparisons reserve a place for each company. Missing scope or weak coverage of the requested annual-report metric triggers abstention.",
        "", "### Public ablation", "", "| Run | Change | Recall@5 | Kept | Rejected | Answer accuracy |",
        "|---|---|---:|---:|---:|---:|",
    ]
    history = []
    for name, change in zip(STAGES, stages):
        with (folder / f"{name}_results.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        yes = [r for r in rows if r["retrieval_hit"]]
        no = [r for r in rows if not r["retrieval_hit"]]
        vals = [share(yes, "retrieval_hit", "True"), 1-share(yes, "retrieved", ""),
                share(no, "retrieved", ""), share(rows, "correct", "True")]
        lines.append(f"| {name} | {change} | " + " | ".join(f"{v:.1%}" for v in vals) + " |")
        history.append({r["id"]: r for r in rows})
    lines.extend(["", "### Changes between consecutive runs", ""])
    for n in range(1, len(history)):
        prev, curr = history[n-1:n+1]
        gains = [k for k in curr if prev[k]["retrieval_hit"] == "False" and curr[k]["retrieval_hit"] == "True"]
        losses = [k for k in curr if prev[k]["retrieval_hit"] == "True" and curr[k]["retrieval_hit"] == "False"]
        fixed = [k for k in curr if prev[k]["correct"] == "False" and curr[k]["correct"] == "True"]
        worse = [k for k in curr if prev[k]["correct"] == "True" and curr[k]["correct"] == "False"]
        example = next(iter(gains + losses + fixed + worse), None)
        lines.append(f"- **V{n}** ({stages[n]}). Evidence hits gained/lost: {len(gains)}/{len(losses)}. "
                     f"Answers corrected/newly wrong: {len(fixed)}/{len(worse)}."
                     + (f" Inspect {example}: {curr[example]['question']}" if example else
                        " Neither the evidence-hit labels nor the correctness labels changed on this set."))
    lines.extend(["", "### Error analysis", ""])
    final = history[-1]
    errors = [r for r in final.values() if r["correct"] == "False"]
    if not errors:
        lines.append("All final answers matched the public grader. The following baseline errors illustrate earlier failure modes.")
        errors = [r for r in history[0].values() if r["correct"] == "False"]
    for r in errors[:3]:
        diagnosis = ("At least one required fact was absent from the five passages." if r["retrieval_hit"] == "False"
                     else "All required facts were retrieved, but the returned answer failed the scoring rule." if r["retrieval_hit"] == "True"
                     else "The question was unanswerable; the supplied context led to an incorrect answer.")
        lines.extend([f"- **{r['id']}** {r['question']} Expected `{r['expected']}`; returned `{r['answer']}`. "
                      f"{diagnosis} Retrieved sources: {r['retrieved'] or 'none'}."])
    lines.extend(["", "### Reflection", "", "<!-- Add your personal reflection here before submission. -->", ""])
    (folder / "Homework4_solution.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    write_report(Path(sys.argv[1]))
