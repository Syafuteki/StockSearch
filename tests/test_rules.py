from pathlib import Path

import pytest

from libs.rules import load_rule_yaml, validate_rule_dict


def test_validate_rule_yaml_ok():
    data = load_rule_yaml(Path("config/rules_v1.yaml"))
    rule = validate_rule_dict(data)
    assert rule.version == 1
    assert rule.notify_top_n == 10


def test_validate_rule_yaml_fail():
    bad = {"name": "x", "version": 1}
    with pytest.raises(Exception):
        validate_rule_dict(bad)
