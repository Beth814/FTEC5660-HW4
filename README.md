## Homework 4 solution

### Retrieval pipeline

```mermaid
flowchart TD
A["HTML reports"] --> B["Read metadata and serialize tables"]
B --> C["Split text and build BM25 index"]
Q["Question"] --> P["Extract companies, year and report type"]
C --> R["Rank eligible chunks"]
P --> R
R --> S{"Enough evidence?"}
S -->|Yes| G["Up to five chunks for the fixed generator"]
S -->|No| N["Empty list"]
```

The parser reads each report heading and stores the source, company, document type and fiscal year. Table rows repeat their column headers and retain the caption in the serialized table. A recursive splitter produces 950-character chunks with a target overlap of 100 characters. BM25 ranks lower-case whitespace tokens. The query parser identifies the requested companies, year and report type. Annual figures use the matching report if available, then the prior-year column of the next report. Within the eligible pool, the strongest matching line breaks passages apart by relevance, with BM25 as the tie-breaker. Comparisons reserve a place for each company. Missing scope or weak coverage of the requested annual-report metric triggers abstention.

### Public ablation

| Run | Change | Recall@5 | Kept | Rejected | Answer accuracy |
|---|---|---:|---:|---:|---:|
| B0 | Naive BM25 | 23.9% | 100.0% | 0.0% | 41.7% |
| V1 | Serialize table rows with their headers | 23.9% | 100.0% | 0.0% | 41.7% |
| V2 | Route by company, document type and year | 69.6% | 100.0% | 0.0% | 80.0% |
| V3 | Rerank by the strongest single evidence line | 100.0% | 100.0% | 0.0% | 100.0% |
| V4 | Reserve a result for each comparison company | 100.0% | 100.0% | 0.0% | 100.0% |
| V5 | Abstain on missing scope or insufficient metric coverage | 100.0% | 100.0% | 78.6% | 98.3% |

The test set contains 46 answerable and 14 unanswerable questions. Recall@5 counts an answerable question only when the five retrieved chunks cover every required fact. Kept and rejected measure the retriever's decisions. Answer accuracy measures the fixed generator's final response on all 60 questions. Each row changes one retrieval component, keeping the generator fixed.

### What changed across the runs

- **B0 → V1, table serialization.** Accuracy stayed at 25/60 and recall at 11/46. Repeating column headers beside each value helped on q053, where V1 correctly identified Corvane Pharma as having more employees. On q012, B0 returned the correct borrowing figure of 838.4, while V1 returned `NOT_FOUND`. Changing a table's wording and chunk boundaries can change its BM25 rank. Better row formatting alone did not consistently put the right passage in the top five.
- **V1 → V2, metadata routing.** Recall rose from 11/46 to 32/46 and accuracy from 25/60 to 48/60. On q002, V1 retrieved five different documents and returned `NOT_FOUND`. V2 restricted retrieval to Brightwater Software's FY2025 annual report and returned the reported revenue of 1,574.7 million USD.
- **V2 → V3, line-level reranking.** Recall rose from 32/46 to 46/46 and accuracy from 48/60 to 60/60. On q004 both runs retrieved from the same two companies' reports. V2 missed part of the evidence for net income. V3 promoted passages where the metric words appeared together on a single line and correctly identified Kestrel Semiconductor. Selecting the correct files was only the first half of this comparison.
- **V3 → V4, one slot per comparison company.** Recall and accuracy remained at their ceilings. V3 already covered both companies for every public comparison. Reserving a slot guarantees representation of both eligible companies when each has candidates. It cannot guarantee that each candidate contains the requested figure.
- **V4 → V5, explicit abstention.** The retriever rejected 11/14 unanswerable questions and retained all 46 answerable ones. V4 sent context to the generator on all 60 questions. V5 needed only 49 generator calls for these questions. Accuracy changed from 60/60 to 59/60, with q013 accounting for the difference.

### Error analysis

**q013 — correct evidence, incorrect comparison.** Brightwater Energy reported FY2024 net income of USD 369.1 million and Orchid Bay Hotels reported USD 166.6 million. V5 retrieved both figures from the two FY2024 annual reports but returned Orchid Bay Hotels. Replaying retrieval for V4 and V5 produced identical formatted input passages in the same order. The recorded generator answers differed across the two runs. This case illustrates the gap between retrieval recall and answer accuracy. One possible follow-up experiment is to give each company a shorter table-row chunk so that each amount stays close to the company header.

**q019, q033 and q039 — correct final answers, missed retrieval abstentions.** The questions asked for lobbying expenses, revenue from the largest individual customer, and customer churn. All three received passages and ultimately returned `NOT_FOUND`. The vocabulary check allowed related financial wording through without establishing that the requested measure was disclosed. A future check could require a matching metric or synonym alongside a relevant value in the same row or sentence, then measure how many answerable paraphrases that rule incorrectly drops.

### Reproducing the experiment

Install the packages in `requirements.txt` and set `DEEPSEEK_API_KEY` in the environment. Run `python hw4.py --data-folder public_test` to evaluate the final configuration. To reproduce one ablation, run `python ablation.py B0 --output B0_results.csv`, replacing B0 with V1 through V5 as appropriate. The six recorded runs are in `experiments/`; `results.csv` is the recorded V5 run.

### Reflection

In this assignment, I learned to evaluate retrieval and answer accuracy separately. On the public test set, the BM25 baseline retrieved the required evidence for 11 of the 46 answerable questions. The final version retrieved it for all 46. For questions comparing two companies, it helped to search for each company separately so that passages about one company could not fill all five slots.

Question q013 showed why I still needed to check the final answer. The retrieved passages contained both values, 369.1 and 166.6, but the answer named the wrong company. Adding more passages would not have addressed that error. One improvement I would test is to have the generator pair each company with its value before making the comparison.

The final retriever also returned an empty list for 11 of the 14 unanswerable questions. I would review the remaining three cases to see which passages it selected and what evidence was missing. That would help me refine the rejection rule and then check whether it still keeps all 46 answerable questions.