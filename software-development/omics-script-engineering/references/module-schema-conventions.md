# Module config schema: field type declarations

How to declare `Params.<tool>` field types in `modules/<tool>/<tool>.schema.json`
(and workflow `config/*.schema.json`) so both the validator and the CLI
caster behave.

## Rule

Declare a field's `type` as the type a FILLED value will carry, plus
`"nullable": true` when the template default is null:

```json
"y_min_rpkm": {"type": "float", "nullable": true, "required": false}
```

The template `<tool>.json` carries the null placeholder; the schema
declares what that value becomes once filled.

## Why the naive shapes fail

- `"type": "null"` (used when only the template default was considered):
  `SchemaValidator.validate()` matches live values against `type`, so the
  placeholder passes but EVERY real value is rejected once the config is
  filled — the bug stays hidden until someone sets the parameter for real.
- Union type LIST (`"type": ["str", "null"]`): `_parse_field_def` hands the
  raw `type` entry to `cast_extra_args`' single-type dispatch
  (`if type_str in ("list", "array") ... elif "int" ...`), so a list-typed
  declaration casts wrong for CLI dot-args (`--Params.<tool>.<field> v`).

`SchemaValidator._TYPE_CHECK` accepts: str, int, float (int|float), bool,
list, dict, null. Scalar + nullable covers every fill-in parameter shape.
