"""Unit tests for the host-side profiling report converter."""
import importlib.util
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "tools", "profile_report.py")
SPEC = importlib.util.spec_from_file_location("profile_report", PATH)
REPORT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REPORT)


def sample(commit="abc123"):
    return f"""noise before report
DMGFORMER_PROFILE_V1
commit={commit}
parameters=2948
context_length=8
generated_tokens=4
total_cycles=4000
matrix_cycles=3000
weight_read_cycles=800
bank_switch_cycles=40
mac_cycles=2800
attention_cycles=2200
mlp_cycles=1200
activation_cycles=80
other_cycles=280
weight_bytes=2048
bank_switches=2
mac_operations=1000
peak_ram_bytes=1600
"""


def main():
    row = REPORT.parse_capture(sample())
    assert row["cycles_per_token"] == 1000
    assert row["commit"] == "abc123"
    markdown = REPORT.markdown_report([row])
    assert "DMGFormer Performance Report" in markdown
    assert "Matrix multiplication" in markdown
    csv_text = REPORT.csv_report([row])
    assert "cycles_per_token" in csv_text and "abc123" in csv_text
    parsed = json.loads(REPORT.json_report([row]))
    assert parsed["weight_bytes"] == 2048
    comparison = REPORT.markdown_report([row, REPORT.parse_capture(sample("def456"))])
    assert "| abc123 |" in comparison and "| def456 |" in comparison
    print("test_profile_report: PASSED")


if __name__ == "__main__":
    main()
