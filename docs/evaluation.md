# Performance and offline evaluation

All measurements below use synthetic data. See [testing](testing.md) for the isolated runner and local build instructions.

## Repeated local checks

Windows, Intel Core i5-13450HX, 16 logical processors reported. Docker Desktop Linux containers, Python 3.11, PostgreSQL 16 with pgvector and Redis 7. Resource allocations and concurrent host activity were uncontrolled. Use `python backend/run_tests.py`. Statement coverage covers app Python under pytest, excluding Alembic and frontend. Coverage is not a correctness percentage.

- In independent transactions, 10, 50 and 100 concurrent synthetic captures competed for 1, 8 and 20 seats. Confirmed exactly 1, 8 and 20, zero seats left. The remaining 9, 42 and 80 entered mocked refund submission with no duplicate calls. Two coverage-enabled runs took 0.756/0.752, 3.639/3.481 and 7.326/6.809 seconds respectively. Separate tests cover duplicate verification, refund interruption and administrator resize. This exercises the service layer, excluding network payment latency. No throughput claim.
- For five owner plans with related data, a SQLAlchemy event listener counted 11 SELECTs replaying the historical query shape and 3 on the batched path. One parent query plus two queries per plan became one parent query and two queries over all IDs. The baseline is a query replay, not a checkout of historical code.
- With 100 synthetic treks and one upcoming batch each, EXPLAIN ANALYZE on the detail lookup selected ix_trek_batches_trek_id_start_date, 0.037 ms in one sample. No historical plan speedup is inferred. The index matches an equality on trek ID followed by a date range.
- One warm-up and 20 interleaved in-process HTTP requests per path. Median and range in ms were 3.899 (3.373–5.175) for a 12-row catalogue page, 3.264 (2.778–7.675) for detail after Redis deletion, and 2.014 (1.710–2.909) on a metadata hit. Deletion sits outside the timer. Each response includes SQL inventory. No browser, geographic network or production load.
- Browser tests exercise the production bundle at 320, 375, 390, 768, 1024 and 1440 pixels. See [local verification](testing.md) for fixture and integrated modes. Use actual devices and assistive technology before release.

## Ranking experiment

From backend, run `python -m evaluation.recommend`. Pure Python, seed 20261228, 240 generated candidates, 200 eligible. Compare the same unseen pool for 100 cold and 100 warm scenarios, with three distinct historical records per warm scenario. History IDs never occur among test candidates. Baselines receive the same eligibility filter. Popularity counts are synthetic and independent of labels. No training split is required for these fixed rules.

Relevance requires a requested region, maximum difficulty, sufficient days and enough budget. These trip constraints are held out. History intentionally correlates with region and difficulty. Results therefore favor recovering those features. The application does not infer willingness to pay. There is no trusted stated budget or preference timeline for validating a recency weight. Reassess with voluntarily provided constraints and independently collected outcomes.

| Warm method | P@5 | R@5 | NDCG@5 | Coverage | Regions per list | Median / p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| Popularity | .052 | .0256 | .0449 | .025 | 5.00 | .024 / .026 |
| Original cosine | .286 | .1983 | .3250 | .655 | 2.13 | 1.005 / 1.232 |
| Revised similarity | .480 | .3199 | .5655 | .885 | 1.31 | 3.973 / 4.562 |

All cold rankings tied with popularity on quality. Cold median/p95 ms were .023/.027, .031/.033 and .210/.233. No eligibility violations. One warm-up per method. Three host Python 3.10 runs reproduced the quality metrics. Revised warm p95 varied from 4.56 to 4.63 ms. Profile size and catalogue scale affect CPU cost. A high-ranked same-region trek can still exceed budget. Fewer regions per list and higher latency are real trade-offs.

Precision divides hits by five, recall divides by the number of relevant eligible items. NDCG discounts a hit at position r by 1/log2(r+1) and divides by the ideal ordering. Empty relevance sets score zero. Coverage counts distinct shown IDs divided by 200. The baseline uses 16 dimensions, fixed categories and a doubled booking vector. The revision compares available pairs, weighting region and difficulty 3 each, duration 2, altitude and season 1 each. A rating minus three replaces prior intent, so a one-star review contributes a negative weight.

## Context and retrieval experiment

Run `python -m evaluation.questions` in backend to inspect the provisional examples and the isolated suite to run test_evaluation.py. Twelve fictional routes, ten templates each, 120 cases. Repeated templates are regression inputs, not 120 independent natural-language judgments. Each row includes an ID, context, expected source IDs, facts, abstention flag and review status.

- Structured queries, exact comparison names and explicit IDs handle factual questions. The mock selector always chooses rank one for description questions. 82/84 answerable cases matched source IDs and expected facts. All 36 designated unsupported cases abstained. Unsupported-answer rate on this slice was 0/36. All 12 generated selections copied their cited description. Two cited the wrong source, which shows that quotation fidelity alone is inadequate.
- For 12 description searches, synthetic 768-dimensional token vectors with deliberate cedar interference on oak and elm gave Recall@1 10/12, Recall@3 12/12 and mean reciprocal rank .917. Recall@k counts relevant items in the first k. Reciprocal rank uses the first correct position. A stricter cosine distance of .20 reduced recall to 10/12 from 12/12 at .35. The baseline unthresholded top three would contain the same correct items on this set. Cosine distance is computed by pgvector without assuming unit norms. Production documents include name, region, difficulty, available altitude, duration, season, description and tags.
- PostgreSQL simple full-text search on the known single keyword found 12/12. This gives lexical search an advantage unavailable for an arbitrary question. Combining the two rankings needs real paraphrases and an independently reviewed set before adding complexity. No claim of semantic or hybrid superiority.
- Coverage-enabled sample, p50/p95 for a warmed 12-query retrieval path 1.735/1.811 ms and for the 120 mixed handlers .719/2.464 ms. A prior run gave 1.812/1.942 and .783/2.908 ms. Handlers were called directly without HTTP overhead. The 12 description requests used one embedding and one generation double each. Other cases required neither. Two extra retrieval probes per description measured ranking separately. Provider latency, tokens, cost and real grounding quality remain unknown.
- `python -m evaluation.live` previews a separate selection-only trial without provider calls. It defaults to one case and supports at most 12. Obtain a current model quote, request count, token estimate, price ceiling and explicit approval before live evaluation. Changing the embedding model requires consistent re-indexing. No paid experiment ran.
