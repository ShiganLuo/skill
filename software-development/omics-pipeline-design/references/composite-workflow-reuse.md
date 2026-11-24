# Composite-Workflow Result Reuse — Mechanism Tables

Depth companion to SKILL.md's "Composite-workflow result reuse" step.
All tables describe the consumer-side path-resolution design (option a);
output-position symlinks and global path unification are ruled out in SKILL.md.

## Resolution order

Per sample × artifact class:

1. `sample_overrides` (human-explicit file path) — exists ⇒ use, no fingerprint check
   (explicit declaration = human responsibility).
2. `source_runs` declaration — candidate path built from the source workflow's
   template; requires file existence + exact sample_id match + fingerprint pass.
3. Fall back to this run's own template (provenance = built).

## Config contract (`Params.workflow.reuse`)

```json
"reuse": {
  "source_runs": {
    "<key>": {
      "workflow": "Mutation",
      "run_outdir": "/abs/path/to/source/run",
      "artifact_classes": ["somatic_vcf", "germline_vcf"]
    }
  },
  "sample_overrides": {
    "<sample_id>": { "<artifact_class>": "/explicit/path/file" }
  }
}
```

- `workflow` selects the template table (root-prefix mapping to this run's layout).
- `run_outdir` must contain the source run's `raw.json` (fingerprint source).
- No `reuse` key ⇒ resolver short-circuits; generated config must be byte-identical
  to pre-change output (the backward-compat anchor; verify by regression diff).
- Resolution results are written back as `Params.workflow.reuse_resolved`
  (per sample × class: decision, path, source key, fingerprint verdicts) —
  the audit manifest.

## Parameter fingerprint per artifact class

Read from the SOURCE run's raw.json vs this run's resolved values; ALL equal
before reuse is allowed. Any mismatch ⇒ that artifact class falls back to
build entirely (warn per item; do not fail the run).

| artifact class | fingerprint items |
|---|---|
| paired somatic vcf | paired_design (normal/tumor pairing), panel_of_normals, genome + targets (incl. derived-targets identity), strain/germline resource keys |
| single-sample called vcf | genome + targets, caller procedure key |
| RNA called vcf | genome.references (index identity), aligner + caller params |
| RNA bam | same as RNA vcf |

## Boundary behavior (decided before implementation)

| situation | behavior |
|---|---|
| no `reuse` section | byte-identical to current behavior |
| run_outdir missing / no raw.json | reject that source_run with a listed error, never silent |
| candidate artifact file absent | that sample×class falls back to build |
| fingerprint mismatch | whole class falls back to build + per-item warnings |
| override path given | adopt if exists; no fingerprint check |
| partial per-sample hit | mixed decisions per sample×class, all effective |
| source run sample set ≠ this run | irrelevant — resolve per sample, never per run |
| Phase-2 staged symlink overwritten by --forcerun | allowed (explicit rebuild wins) |

## Two reuse granularities

- **Artifact-level** (consumer inputs, e.g. final vcf/bam maps): resolver injects
  external paths into the per-sample file map; producer chain never enters the DAG.
- **Intermediate-level** (e.g. reuse markdup bam, rerun calling): point the chain
  stage's `indir` at the source run's stage dir, or pre-stage per-sample symlinks
  into a shared stage dir that doubles as producer outdir / consumer indir.
  Symlinks live only at undemanded producer output slots — a forced rebuild
  overwriting them is correct cache semantics.

## Rejected alternatives (record in the plan's rejected table)

| alternative | why rejected |
|---|---|
| output-position symlinks | rerun deletes then rewrites output — link silently becomes a diverging copy; no provenance on source update |
| global path unification (sample×step tree) | repo-wide refactor + historical runs cannot be backfilled |
| snakemake native `cache: True` | unproven hashing cost on big inputs + rule-fingerprint parity across workflows; separate probe before any promise |
| runtime directory-scan discovery | guessing the source run injects unverified data; discovery is an offline probe + human pick |

## Discovery tool (offline)

A dry-run script over a named source run dir: lists candidate artifacts per class
+ fingerprint diff report. Human reviews and transcribes the choice into config.
The runtime resolver is a pure function of config + source raw.json — no scanning.
