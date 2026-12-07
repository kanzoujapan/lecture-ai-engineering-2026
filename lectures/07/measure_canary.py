"""Run from simplechat/terraform with the lecture AWS_PROFILE after deploying live."""

import argparse
import base64
import json
import re
import statistics
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path


QUESTION = "北海道、青森県、岩手県の県庁所在地を、この順に読点で区切って答えてください。"
EXPECTED = ("札幌", "青森", "盛岡")


def correct_city_order(answer):
    # 質問を言い直した「青森県」を県庁所在地の「青森」として数えない。
    city_text = answer.replace("青森県", "")
    positions = [city_text.find(city) for city in EXPECTED]
    return all(i >= 0 for i in positions) and positions == sorted(positions)


def observe(function, output):
    event = {"body": json.dumps({"message": QUESTION, "conversationHistory": []})}
    metadata = json.loads(subprocess.check_output([
        "aws", "lambda", "invoke", "--function-name", function + ":live",
        "--cli-binary-format", "raw-in-base64-out", "--payload", json.dumps(event),
        "--log-type", "Tail", "--output", "json", "--no-cli-pager", str(output),
    ], text=True))
    logs = base64.b64decode(metadata["LogResult"]).decode(errors="replace")
    response = json.loads(output.read_text())
    body = json.loads(response["body"]) if isinstance(response.get("body"), str) else {}
    answer = body.get("response", "")
    finish = re.search(r'"stopReason"\s*:\s*"([^"]+)"', logs)
    duration = re.search(r'REPORT RequestId:[^\n]*?\bDuration: ([\d.]+) ms', logs)
    return metadata["ExecutedVersion"], {
        "error": bool(metadata.get("FunctionError")) or response.get("statusCode") != 200,
        "complete": bool(finish and finish[1] == "end_turn"),
        "correct": correct_city_order(answer),
        "warm_ms": float(duration[1]) if duration and "Init Duration:" not in logs else None,
        "answer": answer,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--count", type=int, default=30, help="number of sequential requests")
    args = cli.parse_args()
    if args.count < 1:
        cli.error("--count must be positive")
    function = subprocess.check_output(
        ["terraform", "output", "-raw", "chat_lambda_function_name"], text=True
    ).strip()
    by_version = defaultdict(list)
    with tempfile.TemporaryDirectory() as tmp:
        for _ in range(args.count):
            version, result = observe(function, Path(tmp) / "response.json")
            by_version[version].append(result)

    print("| 版 | 件数 | エラー | 正常終了 | 正答順 | ウォーム件数 | 中央値(ms) |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for version, group in sorted(by_version.items()):
        warm = [s["warm_ms"] for s in group if s["warm_ms"] is not None]
        median = f"{statistics.median(warm):.1f}" if warm else "—"
        print(f"| {version} | {len(group)} | {sum(s['error'] for s in group)} | "
              f"{sum(s['complete'] for s in group)} | {sum(s['correct'] for s in group)} | "
              f"{len(warm)} | {median} |")
    for version, group in sorted(by_version.items()):
        print(f"版 {version} の回答例: {group[0]['answer']}")


if __name__ == "__main__":
    main()
