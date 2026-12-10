"""Offline Agent Evaluation Benchmark Suite."""

import os
import sys

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


def test_agent_eval_suite_meets_quality_thresholds():
    from src.core.agent_eval import run_agent_eval_suite

    report = run_agent_eval_suite()
    assert report["retrieval_precision"] >= 0.85
    assert report["routing_accuracy"] >= 0.90
    assert report["parser_recovery_rate"] >= 0.95
    assert report["overall_pass"] is True
