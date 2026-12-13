# Ad-hoc Analysis Deliverables (Omics repo)

When the user asks for an analysis over delivered pipeline outputs (an SV
VCF, an h5ad tree), the deliverable is a TRIO plus result tables — figure
set, reproducible script(s), and a methods document:

- Scripts land in the REPO under the owning module (`modules/<m>/bin/` or
  `bin/utils/`), CLI-parameterized per house style — never left in
  scratch.
- Methods doc: `*_METHODS.md` beside the scripts (input contract,
  threshold/decision definitions, exact rerun commands incl. container
  binds, known limitations, the run's key numbers). Reports and methods
  docs are MARKDOWN files in the output tree, not office formats
  ("markdown文档即可") — do not reach for docx/pptx for analysis reports.
- Render figures in the pipeline's own container when it already has the
  plotting stack (probe matplotlib/pandas inside the sif first), so the
  whole trio reruns as one command.
- A probe script meant for one-off analysis/verification stays in the
  Hermes scratch dir (`~/.hermes/cache/scratch/`), NOT the repo — the repo
  only receives scripts that are part of the deliverable trio above
  (reusable analysis engines); a one-off redraw harness in scratch keeps
  the repo clean while remaining replayable for the session.
- When a new analysis is requested over delivered pipeline outputs (an SV
  merged VCF, a pseudobulk tree), DISCUSS the layered design before
  building when the request is open-ended ("如何分析转座事件,我们讨论一下"):
  inventory the actual data first (counts, fields, what assets exist —
  the discussion must be grounded in the real files), then propose
  layered questions (classification → fingerprints → context →
  method-unique angles) with the statistical caveat up front (a 1v1
  design yields polymorphism, not group biology). When the user then
  says "先写脚本分析一下", execute the agreed layers directly — script in
  the repo utils dir (user-specified output location wins over the
  default), small-sample smoke first (--max-records N), then full run
  backgrounded, then the trio (figures/methods/report) — see "Ad-hoc
  Analysis Deliverables".
- **Deliver ONE version-free directory.** Iterating on an analysis must
  not leave version-stamped siblings behind: move the final run to the
  plain analysis name and DELETE your own superseded iteration dirs —
  the user refuses to hunt through `_v2`/`_v3` trees to find the current
  one ("只保留最终版本,并去除版本号"). Cleaning up artifacts you
  created this session is always allowed, even under add-only output
  trees.
- **Pilot/experiment outputs stay OUTSIDE the flow tree.** A trial run of
  a not-yet-adopted analysis over pipeline data (estimator pilots,
  correction experiments) writes to an independent results dir (e.g.
  `/data/16T/luosg/results/<analysis>/<case>/`, run receipts under its
  `scripts/`), never into `output/<project>/...` ("不要污染流程目录") —
  the flow tree receives only products of adopted module runs; promote
  outputs there when the method is adopted and the module chain consumes
  them.
- **Reruns must clean stale conditional artifacts.** A runner that
  writes failure lists / QC sidecars only when the condition occurs
  leaves the previous run's file behind when an `--overwrite` rerun now
  succeeds — delete files the current run would no longer produce, or
  the tree misreports the delivered run's status (a stale
  `regions_failed.txt` after a clean rerun reads as a failed delivery).
