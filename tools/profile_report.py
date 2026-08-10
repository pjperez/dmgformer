#!/usr/bin/env python3
"""Convert DMGFormer profiling captures to Markdown, CSV, or JSON.

Input may be the native ``DMGFORMER_PROFILE_V1`` key/value stream or JSON.
Pass several captures to produce a commit-comparison table.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path


FIELDS = [
    "commit", "parameters", "context_length", "generated_tokens",
    "inference_calls", "total_cycles", "cycles_per_token", "matrix_cycles",
    "weight_read_cycles", "bank_switch_cycles", "mac_cycles",
    "attention_cycles", "mlp_cycles", "layernorm_cycles",
    "activation_cycles", "reader_dispatch_cycles", "cache_cycles", "other_cycles",
    "weight_bytes", "bank_switches", "stream_requests", "crossing_requests",
    "cache_read_bytes", "cache_write_bytes", "mac_operations", "peak_ram_bytes",
]
NUMERIC_FIELDS = set(FIELDS) - {"commit"}


def parse_capture(text: str, fallback_commit: str = "unknown") -> dict:
    stripped = text.strip()
    if stripped.startswith("{"):
        data = json.loads(stripped)
    else:
        data = {}
        for raw_line in stripped.splitlines():
            line = raw_line.strip()
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            data[key.strip()] = value.strip()
    result = {field: 0 for field in FIELDS}
    result["commit"] = str(data.get("commit", fallback_commit))
    for field in NUMERIC_FIELDS:
        value = data.get(field, 0)
        result[field] = int(value)
    if not result["cycles_per_token"] and result["generated_tokens"]:
        result["cycles_per_token"] = (
            result["total_cycles"] // result["generated_tokens"]
        )
    return result


def percent(value: int, total: int) -> str:
    return f"{(100.0 * value / total) if total else 0.0:.1f}%"


def compact(value: int) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}K"
    return str(value)


def markdown_report(rows: list[dict]) -> str:
    if len(rows) != 1:
        lines = [
            "| Commit | Cycles/token | Bank switches | ROM reads | Peak RAM |",
            "|---|---:|---:|---:|---:|",
        ]
        for row in rows:
            lines.append(
                f"| {row['commit']} | {compact(row['cycles_per_token'])} | "
                f"{row['bank_switches']} | {compact(row['weight_bytes'])} B | "
                f"{compact(row['peak_ram_bytes'])} B |"
            )
        return "\n".join(lines) + "\n"

    row = rows[0]
    total = row["total_cycles"]
    breakdown = [
        ("MAC", "mac_cycles"), ("ROM reads", "weight_read_cycles"),
        ("Bank switching", "bank_switch_cycles"),
        ("Activation", "activation_cycles"), ("Other", "other_cycles"),
        ("Reader dispatch", "reader_dispatch_cycles"),
        ("KV cache", "cache_cycles"),
    ]
    lines = [
        "# DMGFormer Performance Report", "",
        f"- Commit: `{row['commit']}`",
        f"- Parameters: {row['parameters']:,}",
        f"- Context length: {row['context_length']}",
        f"- Generated tokens: {row['generated_tokens']}",
        f"- Total cycles: {total:,}",
        f"- Cycles/token: {row['cycles_per_token']:,}",
        f"- Weight bytes read: {row['weight_bytes']:,}",
        f"- ROM bank switches: {row['bank_switches']:,}",
        f"- Stream requests: {row['stream_requests']:,}",
        f"- Cross-bank requests: {row['crossing_requests']:,}",
        f"- KV cache reads/writes: {row['cache_read_bytes']:,}/{row['cache_write_bytes']:,} bytes",
        f"- MAC operations: {row['mac_operations']:,}",
        f"- Peak inference RAM: {row['peak_ram_bytes']:,} bytes", "",
        "## Exclusive operation breakdown", "",
        "| Operation | Cycles | Share |", "|---|---:|---:|",
    ]
    lines.extend(
        f"| {label} | {row[key]:,} | {percent(row[key], total)} |"
        for label, key in breakdown
    )
    lines.extend([
        "", "## Inclusive stage estimates", "",
        "| Stage | Cycles | Share of total |", "|---|---:|---:|",
        f"| Matrix multiplication | {row['matrix_cycles']:,} | {percent(row['matrix_cycles'], total)} |",
        f"| Attention | {row['attention_cycles']:,} | {percent(row['attention_cycles'], total)} |",
        f"| MLP | {row['mlp_cycles']:,} | {percent(row['mlp_cycles'], total)} |",
        f"| LayerNorm | {row['layernorm_cycles']:,} | {percent(row['layernorm_cycles'], total)} |",
        "",
    ])
    return "\n".join(lines)


def csv_report(rows: list[dict]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows({field: row[field] for field in FIELDS} for row in rows)
    return output.getvalue()


def json_report(rows: list[dict]) -> str:
    payload = rows[0] if len(rows) == 1 else rows
    return json.dumps(payload, indent=2) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--format", choices=("markdown", "csv", "json"),
                        default="markdown")
    parser.add_argument("--commit", help="commit label (single input only)")
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    if args.commit and len(args.inputs) != 1:
        parser.error("--commit is only valid with one input")

    rows = []
    for path in args.inputs:
        fallback = args.commit or path.stem
        rows.append(parse_capture(path.read_text(encoding="utf-8"), fallback))
    render = {
        "markdown": markdown_report, "csv": csv_report, "json": json_report,
    }[args.format]
    output = render(rows)
    if args.output:
        args.output.write_text(output, encoding="utf-8", newline="\n")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
