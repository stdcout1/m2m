"""Every profile is plain YAML a strict reader accepts: no key twice in one mapping. PyYAML keeps
the last of a repeated key without a word, so a profile that sets a key twice reads differently
in a strict reader (track H found `mix_pool_divisors` twice in split_mix_parts16)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

PROFILES = sorted((Path(__file__).resolve().parents[1] / "profiles").glob("*.yaml"))


class _Strict(yaml.SafeLoader):
    pass


def _mapping(loader: _Strict, node: yaml.MappingNode, deep: bool = False) -> dict:
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise ValueError(f"key {key!r} twice (line {key_node.start_mark.line + 1})")
        seen.add(key)
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


_Strict.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def test_there_are_profiles():
    assert len(PROFILES) > 10


@pytest.mark.parametrize("path", PROFILES, ids=lambda p: p.stem)
def test_no_key_twice(path):
    with path.open() as fh:
        assert yaml.load(fh, _Strict) == yaml.safe_load(path.read_text())


def test_the_strict_reader_refuses_a_key_twice():
    with pytest.raises(ValueError, match="twice"):
        yaml.load("a:\n  b: 1\n  b: 2\n", _Strict)
