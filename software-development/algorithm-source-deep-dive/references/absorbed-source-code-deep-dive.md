---
name: source-code-deep-dive
description: Use when explaining algorithms from source. Demo, document.
category: research
---

# Source-Code Algorithm Deep-Dive Docs

Teach how a tool/pipeline actually works by walking its source, proving every claim with a runnable demo, and writing it up as a standalone technical document. Deliverable set: a `*.md` deep-dive, a `demo_*.py` that drives the real library, a figure PNG, and the full `run_output.txt`.

## Standing preferences (this user)

- Deliverables are written in Chinese; identifiers, function names, and technical terms stay in English.
- Every formula/claim from the domain report is tied to a `file:line` in the local source; every number quoted in the doc comes from the demo's actual run output — never hand-computed.
- The demo exercises the library's real functions (import the package; do not reimplement its math), so doc claims are validated by execution.
- Explanations must be evidence-first, not assertion-first: when the user challenges a claim ("why is X true"), answer with a derivation from first principles PLUS a runnable falsification experiment on real data, not restated assertions. "Not convincing" means the argument lacked a discriminating test — design one (competing models ⇒ distinct measurable predictions) and run it before re-answering.

## Procedure

1. **Align with the domain report first.** Read the section the doc will mirror (for `.docx`, use the docx skill's `docx_read.py --structure`, then extract the target paragraphs). Extract its claims and formulas; the doc's section structure should mirror the report's so readers can cross-walk claim-by-claim.
2. **Map the source before designing the demo.** `grep -n '^def \\|^class '` across candidate modules, then read the core function bodies — docstrings often state the math, the parameter provenance, and the issue that motivated a guard. Record `file:line` for each concept you plan to cite.
3. **Design the demo around the report's claim chain.** One stage per section; print intermediates at every stage; drive the real API; synthesize inputs from the paper's own forward model so expected values are known and checkable. Add one comparison experiment per contested point (method A vs B, zero-hypothesis A vs B) — contrasts teach better than single results.
4. **Environment: reuse before create.** Check existing conda envs for the needed stack before creating one; for bio repos expect an iterate-pip-install loop (bioframe/pysam/pysam-adjacent imports like bioframe/pyfaidx/statsmodels/fsspec are typical late-discovered imports). R-backed methods (e.g. CBS via DNAcopy) fail as opaque subprocess errors when the R package is missing — verify the R package, not just `Rscript`.
5. **Run, then verify before writing.** Save full output to a file and check the real exit code (no pipes — pipes mask the pipeline's status). Re-read each function body immediately before citing its line numbers; validate every doc number by grepping the run output.
6. **Verify comparison tables column-class by column-class — a spot check is not a verification.** A tool-table row carries several claim types, each with its own evidence source: PMID pairing (Europe PMC `EXT_ID` lookup — first author must match AND the tool name must appear in title/abstract, allowing hyphen/spacing variants); algorithm claims (abstract/package docs, or the paper's equations for model structure); data-type and scenario claims (official README/docs, which state supported inputs and control requirements explicitly — e.g. whether a matched normal is optional or mandatory). Check every row against every column class before declaring the table verified; inherited generator-spec content is unverified until checked. Then verify the BODY's claim↔citation content the same way: extract each author-year claim sentence, pull the cited abstract (Europe PMC `EXT_ID` with `resultType=core`), and keyword-hit the abstract against the claim — a real PMID cited for a claim it never makes survives every existence check.
7. **Write the doc.** Structure: overview table (stage → source file → math essence) → per-section concept → code excerpt → demo-verified number → cross-reference table back to the report's claims → parameter quick-reference appendix. After edits, re-verify that all `§` cross-references resolve to actual headings and no placeholder text remains.
8. **Place theory where it belongs, not where the conversation wandered.** A statistical rationale belongs in the section about the COMPONENT that provides it (e.g. why-baselines-work goes with `reference`, not with `fix` which only executes it); leave a two-line forward/backward cross-reference at the point where the topic surfaced mid-session. When the user questions placement ("why isn't this in section N"), restructure rather than argue.

## Pitfalls

- Re-read source right before citing line numbers — citations written from earlier reads go stale as edits land, and a wrong line number is the doc's main credibility risk.
- Never invent compound model names to distinguish sibling tools. Adjacent tools usually share one statistical skeleton and differ in a single layer — transcribe each layer from the paper or package docs and name the layers separately (emission distribution / state-sequence model / inference algorithm); a coined name like a 'beta-binomial Bayesian model' reads as fabricated because it is. When the user challenges a cell, re-derive from the primary source before defending the inherited wording.
- Keep model descriptions layer-correct: the emission distribution is the conditional P(observation | state) — a likelihood layer, not 'the evidence model' and not a standalone alternative to the HMM skeleton. Shorthand like 'NB-HMM' is accepted literature usage, but when the user asks for precision, describe emission, transition, and inference as separate layers.
- Quantify correction/denoising effects with noise-robust metrics (binned group-mean profile range or curvature), not a single Pearson correlation — when bias amplitude ≲ noise sd, before/after correlations are indistinguishable and the metric misleads.
- When simulating inputs for robust-smoother stages (pooled references, sliding-median bias correction), keep true events focal and the neutral majority large — robust estimators anchor on neutral bins, and events that dominate the signal get flattened as if they were bias, inverting the demo's conclusion.
- Chinese text in matplotlib figures needs `plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "DejaVu Sans"]` plus `axes.unicode_minus = False`; always inspect the rendered PNG for tofu boxes before delivering — font fallback raises no error.
- Prefer extending a prior demo skeleton over rebuilding: stage banners, a `banner()` helper, and writing `.cnr`/`.cns` artifacts make the output self-checkable and diffable across runs.
- After a claim correction lands anywhere in a generated document, sweep the WHOLE deliverable for sibling restatements of the same claim — generator specs routinely carry one claim in both a table row and body paragraphs, and fixing only the challenged cell lets the others reintroduce the error at the next regeneration. Correct the spec, regenerate, re-verify every location that carried the claim.
- Depth that answers a user's "why" question mid-session is still deliverable content: distill it into the doc (or a companion falsification script) the same session — a chat-only answer is lost.

## References

- `references/cnv-data-simulation.md` — CNV demo-data simulation model, robust-correction metric pitfalls, call-semantics formulas, baseline-identifiability experiments, verified tool-table facts for WES/tumor CNV callers, and the known-good local environment for CNVkit-style demos.
