"""The field references are what the schemas generate (m2m.schemadoc)."""

from m2m import schemadoc


def test_field_references_match_the_schemas(capsys):
    assert schemadoc.main([]) == 0, capsys.readouterr().err


def test_table_columns():
    schema = {
        "type": "object",
        "required": ["t"],
        "properties": {
            "t": {"type": "integer", "minimum": 0},
            "end_ms": {"type": ["integer", "null"]},
            "kind": {"enum": ["a", "b"], "default": "a"},
            "notes": {
                "type": "array",
                "items": {"type": "object", "properties": {"lane": {"type": "integer"}}},
            },
        },
    }
    rows = schemadoc.table(schema).splitlines()[2:]
    assert rows[0] == "| `t` | integer |  | >= 0 | yes | no |  |"
    assert (
        rows[1] == "| `end_ms` | integer | ms | +-9007199254740991 (2^53 - 1) | no | yes | absent |"
    )
    assert rows[2] == '| `kind` | string |  | `"a"`, `"b"` | no | no | `"a"` |'
    assert rows[3] == "| `notes` | array of object |  |  | no | no | absent |"
    assert rows[4].startswith("| `notes[].lane` | integer | lane index |")
