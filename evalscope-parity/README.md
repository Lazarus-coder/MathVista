# MathVista and EvalScope on fixed multiple-choice answers

How often do the two scorers agree on the same input string? This offline comparison covers the 540 multiple-choice questions in [MathVista testmini](https://github.com/lupantech/MathVista/blob/0974c94b76933e5a08e4199afe82b37e96f98d05/data/testmini.json). It addresses the score-parity question in [MathVista #39](https://github.com/lupantech/MathVista/issues/39).

## First isolate the option labels

Try every valid uppercase letter for each question. The scorers agree on **1,853 of 1,854** decisions. On problem 781, choices C and D have identical correct text. The [official scorer](https://github.com/lupantech/MathVista/blob/0974c94b76933e5a08e4199afe82b37e96f98d05/evaluation/calculate_score.py) maps each letter to option text and accepts both. [EvalScope](https://github.com/modelscope/evalscope/blob/b460abfaed70716c7fd43736e4809750f232728c/evalscope/benchmarks/math_vista/math_vista_adapter.py) takes the first matching label as its target and accepts only C. Both scorers reject all 1,313 labels pointing to incorrect text.

## Then replay the archived extractions

Each row uses all 540 multiple-choice items. Both evaluators receive exactly the same saved `extraction` strings. This isolates what the scorers accept after extraction. The strings are usually different from the original model responses. In particular, a request for a single letter can produce very different inputs from a request for code or option text.

| Archived file | Official correct | Official with `--ignore_empty_extractions` | EvalScope correct | Both default decisions agree |
| --- | ---: | ---: | ---: | ---: |
| Random guess | 179 | 179 | 179 | 540 |
| Frequent guess | 214 | 214 | 214 | 540 |
| Bard | 263 | 261 | 246 | 523 |
| LLaMA-Adapter V2 | 201 | 201 | 199 | 538 |
| GPT-4, `output_gpt4.json` | 252 | 147 | 129 | 417 |

For Bard, all 508 bare letters agree. Of the other 32 strings, EvalScope extracts no answer and the official scorer accepts 17. The official scorer can recognize a parenthesized letter, match option text or choose a nearest option by edit distance. The optional flag rejects some non-answers and invalid labels before that fallback.

[All results](results.csv) cover the 31 model output files and two guessing baselines in the [pinned results directory](https://github.com/lupantech/MathVista/tree/0974c94b76933e5a08e4199afe82b37e96f98d05/results). Excluding those baselines, the 31 runs contain 16,740 extractions from the same 540 questions. Of 9,661 valid bare letters, exactly three disagree, all 781/D. The remaining 7,079 strings yield empty EvalScope parses and 2,816 official hits at the default setting. These are repeated observations across runs with different prompting strategies. They should not be used to rank models.

The script verifies IDs, ordered choices, gold answers, answer types and precision against the local testmini file. All default official grades match the stored flags. Four output files differ from testmini in question wording on 62 rows each. The CSV reports these counts. Neither scorer has to solve the question here.

## Reproduce

Use Python 3.12 with assertions enabled and two separate environments. From the MathVista checkout at [0974c94](https://github.com/lupantech/MathVista/tree/0974c94b76933e5a08e4199afe82b37e96f98d05), keep `data/testmini.json`, the complete `results` tree, `evaluation` and `utilities.py`. Save this directory as `evalscope-parity`. Install the repository requirements in the first environment and [EvalScope at b460abf](https://github.com/modelscope/evalscope/tree/b460abfaed70716c7fd43736e4809750f232728c) in the second. Set `MATH_PY` and `EVAL_PY` to the respective Python executables.

```sh
PYTHONPATH=. "$MATH_PY" evalscope-parity/replay.py official > official.json
"$EVAL_PY" evalscope-parity/replay.py compare < official.json > replay.csv
diff -u evalscope-parity/results.csv replay.csv
```

The first step uses `normalize_extracted_answer` and `safe_equal`. The second checks each file digest, calls `record_to_sample` and `calculate_metrics` on the unshuffled `math_vista` v1.4 adapter with the v1.2 parser and rule judge, and writes paired counts. Only the `ignore_empty` column uses the optional official setting. No image loading, model inference, free-form scoring, raw response extraction or remote dataset comparison is performed. This check cannot establish end-to-end leaderboard parity.

Prepared with Codex.
