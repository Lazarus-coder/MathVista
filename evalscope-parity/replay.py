"""Compare MathVista and EvalScope on fixed testmini MCQ strings. See README.md."""

import csv
import hashlib
import json
import string
import sys
from pathlib import Path


def cases(gold):
    # Probe every legal letter, including repeated option texts.
    probes = {
        f"{pid}/{letter}": dict(row, extraction=letter)
        for pid, row in gold.items()
        for letter in string.ascii_uppercase[: len(row["choices"])]
    }
    assert len(probes) == 1854
    yield "all_valid_letters", probes, ""
    files = [
        p
        for p in sorted(Path("results").glob("*/output_*.json"))
        if p.parent.name not in ("leaderboad_submission_template", "test_random")
    ]
    assert len(files) == 33, "Use a complete MathVista checkout at 0974c94"
    for path in files:
        raw = path.read_bytes()
        data = json.loads(raw)
        assert len(data) == 1000
        rows = {k: r for k, r in data.items() if r["question_type"] == "multi_choice"}
        assert rows.keys() == gold.keys()
        for pid, r in rows.items():
            assert r["metadata"]["split"] == "testmini" and isinstance(r["extraction"], str)
            assert all(
                r[k] == gold[pid][k] for k in ("pid", "choices", "answer", "answer_type", "precision")
            )
        yield str(path), rows, hashlib.sha256(raw).hexdigest()


def official(rows):
    from evaluation.calculate_score import normalize_extracted_answer, safe_equal

    scores = {}
    for key, row in rows.items():
        args = (
            row["extraction"],
            row["choices"],
            row["question_type"],
            row["answer_type"],
            row["precision"],
        )
        default = safe_equal(normalize_extracted_answer(*args), row["answer"])
        strict = safe_equal(
            normalize_extracted_answer(*args, ignore_empty_extractions=True), row["answer"]
        )
        if "/" in key:
            index = string.ascii_uppercase.index(row["extraction"])
            assert default == (row["choices"][index] == row["answer"])
        else:
            assert default == row["true_false"], key
        scores[key] = (default, strict)
    return scores


def compare(gold, previous):
    from evalscope.api.evaluator import TaskState
    from evalscope.api.model import ModelOutput
    from evalscope.api.registry import get_benchmark
    from evalscope.config import TaskConfig
    from evalscope.constants import ScoreStatus

    adapter = get_benchmark(
        "math_vista", TaskConfig(datasets=["math_vista"], judge={"strategy": "rule"})
    )
    assert not adapter.shuffle_choices and adapter.eval_split == "testmini"
    assert (
        adapter.benchmark_meta.evaluation_version == "v1.4" and adapter.answer_parser_version == "v1.2"
    )
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        (
            "input",
            "n",
            "official",
            "ignore_empty",
            "evalscope",
            "both",
            "official_only",
            "evalscope_only",
            "neither",
            "bare_letters",
            "letter_disagreements",
            "nonletter_parsed",
            "question_text_differences",
            "sha256",
        )
    )
    for name, rows, digest in cases(gold):
        sha, scores = previous[name]
        assert sha == digest and scores.keys() == rows.keys()
        both = left = right = neither = labels = parsed_other = different = 0
        disagreements = []
        for key, row in rows.items():
            text, options = row["extraction"], row["choices"]
            letters = string.ascii_uppercase[: len(options)]
            sample = adapter.record_to_sample(dict(row, decoded_image=None))
            assert (
                list(sample.choices) == options
                and sample.target == letters[options.index(row["answer"])]
            )
            state = TaskState(
                model="offline",
                sample=sample,
                output=ModelOutput.from_content("offline", text),
                completed=True,
            )
            result = adapter.calculate_metrics(state).score
            assert result.status == ScoreStatus.SUCCESS and result.main_value in (0, 1)
            a, b = scores[key][0], bool(result.main_value)
            both += a and b
            left += a and not b
            right += b and not a
            neither += not a and not b
            if len(text) == 1 and text in letters:
                assert result.extracted_prediction == text
                labels += 1
                if a != b:
                    disagreements.append(f"{row['pid']}/{text}")
            else:
                parsed_other += bool(result.extracted_prediction)
            different += row["question"] != gold[row["pid"]]["question"]
        out.writerow(
            (
                name,
                len(rows),
                both + left,
                sum(v[1] for v in scores.values()),
                both + right,
                both,
                left,
                right,
                neither,
                labels,
                " ".join(disagreements),
                parsed_other,
                different,
                digest,
            )
        )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run Python with assertions enabled")
    data = json.loads(Path("data/testmini.json").read_bytes())
    gold = {p: r for p, r in data.items() if r["question_type"] == "multi_choice"}
    assert len(gold) == 540
    if sys.argv[1:] == ["official"]:
        json.dump({name: (digest, official(rows)) for name, rows, digest in cases(gold)}, sys.stdout)
    elif sys.argv[1:] == ["compare"]:
        compare(gold, json.load(sys.stdin))
    else:
        raise SystemExit("Use 'official' or 'compare' (see README.md).")
