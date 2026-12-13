# 数据解析与脚本正确性

Trigger: parsing tool outputs, pandas/numpy work, rewriting hot paths.

- **Entry scripts & types**: main() orchestrates single-purpose stage
  functions; external calls check return codes and expected outputs.
  Every function gets parameter+return annotations (PEP 484; shape aliases
  like `Rec = Dict[str, Any]`) and a docstring (what/params/returns/
  errors) — annotations surface real imprecision; fix the code, don't
  relax the type. Pyright's pandas stubs return union types for
  `df.groupby(k)[c].sum()` (its result reads as scalar unions, so `.get`
  /`.to_dict` fail the checker); aggregate per key via
  `float(df.loc[df[k] == v, c].sum())` or restructure — never silence it
  with a cast. Spec: `modules/modules.md` §脚本撰写规范.

- Fiber-seq element BEDs (`ft extract` products) now SHIP tabix indexes:
  `fibertools_analysis.smk` ft_extract/ft_extract_hap declare the `.tbi`
  outputs and write `tabix -f -p bed` into the receipt. Region consumers
  (fibercluster etc.) jump via tabix instead of streaming multi-GB files —
  extraction drops from minutes to sub-seconds per file.

- pysam `cigartuples` yields (OP, LEN) pairs — op FIRST (C-API order);
  unpacking `for n, op in` runs plausibly until a real CIGAR length lands
  in the op slot and an int-keyed lookup dies far from the cause. Check
  tuple order in the library docs before unpacking record fields.

- `read_file` returns `LINE_NUM|CONTENT` display format — never round-trip
  it into `write_file` (the prefixes land in the file, and lines like
  `181|...` tokenize fine as bitwise-or expressions, so tokenize gates
  won't catch it). Edit existing files with `patch`; if a rewrite is
  unavoidable, strip `^\d+|` prefixes and grep for residuals afterwards.

- **Performance**: vectorize table/array work (pandas/numpy masks,
  groupby-agg) instead of per-row loops; parallelize independent units —
  threads for I/O-bound, processes for CPU-bound (HDF5's global lock
  serializes threads and is SLOWER than sequential — use processes);
  stream/chunk multi-GB inputs (generators, `chunksize=`); streaming
  beats vectorizing when they conflict; parallel output deterministic
  (sort after merge), thread count from `--threads`. In iterative
  solvers (EM/refits) over dense slices of a big sparse matrix,
  materialize the dense working set ONCE per outer round and index batch
  VIEWS inside the iteration loop — sparse→dense conversion per batch per
  iteration dominates runtime (tens of minutes → minutes on a 30k-cell
  run). Under a memory cap, make the working matrix float32 end to end
  (keep accumulators/weights float64) and free it between rounds: the
  peak is what the kernel OOM-kills on, not the steady state.

- **Hot-path rewrites need an equivalence proof**: when replacing a slow or
  allocation-heavy computation with a faster one, run both implementations
  on randomized inputs in the same process and assert exact (or documented-
  tolerance) agreement before swapping — a "looks equivalent" rewrite of
  counting/coverage logic silently shifts the metric while downstream
  tables stay plausible. Related design rule: allocations must scale with
  (window + records), never region_length x n_elements; prefer interval
  unions and difference arrays over per-element full-span masks.

- TE/MEI classification (RepeatMasker naming systems, curated famdb
  export, ins.fa.out parsing, te_buckets authoring, no-replicate diff
  framing): `references/mei-te-classification.md`.

- Logging-call and pandas-needle pitfalls (f-string extra args silently
  swallowed; `str.contains` regex needles): see
  `references/logging-call-pitfalls.md`.

- A module bin script that renders figures sets `matplotlib.use("Agg")`
  BEFORE importing pyplot and calls `plt.close()` after each savefig —
  never carry a `--no-show`/`show_plot` flag contract into the rule command:
  headless containers have no display, and the flag is one more
  smk↔script surface that drifts (an smk still passing `--no-show` after
  the script dropped it dies with `unrecognized arguments` far from the
  cause). Delete interactive `plt.show()` paths entirely when
  pipeline-hardening a plotting script.

- `detect_delimiter()` can return the literal string `"whitespace"`, which is
  not a valid pandas separator; map it to `r"\s+"` before `read_csv`.

- A BARE header row (`chrom start end ...` with no comment prefix) crashes
  any reader that parses column 2 as an integer — but `#`-prefixed comment
  lines are skipped by the repo's consumers, and delivered reference
  artifacts SHOULD carry them: a `#!`/`#` provenance block (source, method,
  a 'projected annotation, not official' note) plus a `#`-prefixed
  column-name line. Keep headers timestamp-free so products stay
  byte-reproducible.

- Format-valid artifacts can still be consumer-incompatible: validate
  generated reference/annotation files with the actual consumer script
  inside its runtime container (the exact parse path that will read them),
  not just a feature-count or format check — consumers filter on specific
  feature/attribute shapes and silently degrade (e.g. annotate everything
  as intergenic) instead of failing.

- Building a command for a `nargs='+'` argparse option: emit ONE flag
  carrying every value (`--deg-mode gene te all`), never one flag per
  value — argparse's store action makes the LAST occurrence win, so
  `--opt a --opt b --opt c` silently keeps only `c`. Probe the exact
  emitted shape with a one-line `parse_args([...])` check before wiring;
  same rule for any script or run block assembling multi-value options
  from a config list.

- Classify features from the data object's own annotation columns, never
  from name patterns: TEs take `var['gene_type']`/`var['class_id']`/
  `var['family_id']`, mito/ribo take the `var['mt']`/`var['ribo']` flags
  (h5ad). Name-regex inference silently misclassifies curated families and
  is explicitly banned; when the object lacks a classification column, ask
  instead of inferring.

- Enrichr/gseapy wiring (GO/KEGG via `gp.enrichr`): gseapy >= 1.x requires a
  LOWERCASE organism (`'Human'` → `Invalid organism`), removed the
  `description` kwarg, and its built-in barplot raises `ValueError: No
  enrich terms` when nothing passes the cutoff — a valid outcome, so pass
  `no_plot=True` and draw your own top-N plots. Enrichr library names
  retire: probe `gp.get_library_name(organism=...)` inside the rule's
  container before wiring a hardcoded set (e.g. `KEGG_2021_Mouse` is gone;
  `KEGG_2026` is the organism-agnostic replacement). Species must be WIRED
  from config to the CLI (`--organism`), never defaulted — a Human default
  on mouse data queries the wrong library and returns plausible-looking
  nonsense without erroring. A rule with multiple sub-analyses must also
  PROPAGATE each sub-failure instead of `except: log + continue` — a
  swallowed GO/KEGG error with a success echo delivers an empty
  `go/` dir that reads as "no enrichment" rather than "enrichment broke".
  The R/clusterProfiler engine (`enrichGO`/`enrichKEGG`) has the matching
  degenerate-output duty: it returns NULL on zero-hit or KEGG-API failure
  and `as.data.frame(res@result)` then crashes mid-job — null-guard to a
  headered empty frame, and a zero-significant-genes path must still write
  every declared output (headers + "no terms" placeholder plots) instead
  of early-returning, or snakemake fails the job with MissingOutput.

- RepeatMasker `.out` is whitespace-collapsed with variable-width columns —
  parse it RIGHT-ANCHORED: land on the trailing ID column (last token, the
  ID may carry an attached `*`), walk left across numeric and
  parenthesized-numeric tokens (the `(left)` column can be NEGATIVE,
  `(-1)`), and take the first non-numeric token as class/family, one left
  as repeat name, one further as strand. Never anchor on "the first token
  containing /": repeat NAMES can carry a slash themselves (ALR/Alpha
  satellites in FamDB-derived libraries), which shifts every field and
  silently records the strand marker (`+`/`C`) as the hit name — the
  mislabeled rows land in a catch-all bucket and survive because nothing
  crashes. After any classification pass, sweep the label column for
  structural impossibilities (strand symbols or bare coordinates as
  names) before trusting the counts; a bucket distribution is not
  evidence of a correct parse.

- numpy/scipy shape traps in vectorized estimators: (1)
  `np.asarray(sparse_product)` yields a 0-d OBJECT array (numpy wraps the
  sparse matrix instead of converting) — call `.toarray()` before
  `np.asarray`; (2) a 1-D index array minus a column vector silently
  broadcasts to (n, n) and the failure surfaces far from the cause (or the
  inflated array computes without error) — keep per-row profile
  denominators column-shaped end to end (`arr[idx][:, None] -
  depth[:, None]`); (3) never name a script after a stdlib module
  (`inspect.py`): the script's own directory shadows the stdlib and
  imports die with circular-import-looking errors inside third-party
  packages; (4) NEVER scatter rows into a big sparse matrix via
  boolean-row SETITEM (`X[mask] = X_fit`) — scipy's set path
  (`_zero_many` → `csr_sample_offsets`) converts offsets through int32
  and raises `ValueError: could not convert integer scalar` once the
  matrix exceeds 2**31 elements. Small fixtures cannot reproduce it (a
  big-SHAPE/tiny-nnz matrix does NOT trigger it either), so the fix is
  eliminating the setitem: assemble rows by segment-wise
  `sparse.vstack` of corrected row blocks interleaved with untouched
  original rows, and verify row semantics (guarded rows byte-unchanged,
  corrected rows match) on a big-shape fixture.

- Gene-set/marker resources live in gene-SYMBOL space while count
  matrices arrive in versioned-Ensembl ID space; a silent zero-overlap
  (or a tiny accidental one) is worse than a crash. Accept an id→name
  mapping input, match case-insensitively, and aggregate counts (and
  lengths) to name space by SUMMING before normalization — summing after
  TPM/CPM distorts rates — then fail naming the mapping remedy when
  almost no set member survives the match.
