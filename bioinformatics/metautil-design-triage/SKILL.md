---
name: metautil-design-triage
description: Use when Omics DESeq2 contrasts or group_pairs look wrong.
tags: [bioinformatics, snakemake, omics, rnaseq]
triggers:
  - user reports missing DESeq2 contrasts or group_pairs in Omics output
  - user says exp_X_Y should pair with multiple controls in the meta design
  - MetaUtil build_design_pairs output looks wrong
  - user asks to clean or re-align existing results to the current design/pairing scheme
---

# MetaUtil Design-Pairing Triage (Omics workflows)

Diagnose missing or wrong comparison contrasts produced by
`workflow/Omics/src/common/util/MetaUtil.py` (`build_design_pairs`).

## Pairing semantics (know these before diagnosing)

- Design format: `ctr_TAG`/`ctrl_TAG` = control, `exp_TAG` = experiment;
  TAG splits on `_` into tokens; a control matches an experiment when token
  sets intersect.
- One exp tag matches only the FIRST intersecting control tag (loop `break`s
  after the first match). `exp_E14_KSR` (tokens {E14,KSR}) pairs with
  `ctr_E14` only — `ctr_KSR` is never consulted. Users often expect one
  contrast per control; to get that, split the tag: `exp_E14` and `exp_KSR`.
- Pairing partitions by `data_type`: ctr/exp tags only match within the same
  data_type. A control that exists only as DNA (e.g. `ctr_MEF`) yields DNA
  sample pairs and NO RNA contrasts even when exp samples have RNA rows —
  check the `|DNA`/`|RNA` sample-key suffixes in the probe output before
  treating contrasts as missing.
- exp samples sharing one tag pool into ONE exp group: `exp_MEF` on five
  condition groups produces a single contrast against the control, not one
  contrast per `group` column value; the pooled group's name may carry a
  numeric disambiguation suffix (e.g. `2iL1`), which is not a condition name.
- `run()` short-circuits pairing entirely when the design column is absent or
  all-NaN — logs `meta design is all none, skip build_design_pairs`, returns
  empty group_pairs with NO error.
- When `run.py --comparison <json>` is passed, the design column is NOT read
  at all (blanks `design_col`) and pairs come from `build_comparison_pairs()`
  — per-comparison roles, so a sample CAN be control in one comparison and
  experiment in another (the design column's role-flip limitation, 2×2
  factor designs). Format and semantics: see
  `workflow/Omics/assests/test/meta_tsv_filling.md` 「comparison JSON」 and
  `assests/test/comparison_example.json`.

## Debugging procedure (in order)

1. Grep the run log for `meta design is all none, skip build_design_pairs`.
   If present, the meta used at run time had no usable design values.
2. Compare the meta file's mtime against the failing run's log timestamps.
   A meta edited AFTER the run means the log describes the OLD file — the
   code may be fine and a re-run sufficient. Verify pairing semantics by
   executing `MetadataUtils(outdir=<scratch>, meta=<current meta>).run()`
   directly and printing group_pairs; do not conclude "MetaUtil is broken"
   from stale-log evidence alone.
3. Check cached `output/<wf>/raw.json` → `Params/DESeq2/group_pairs`: it
   holds the LAST run's pairs and may be a group-column fallback
   (e.g. `E14_vs_TLSC`) rather than design-based contrasts, until the next
   run regenerates it.
4. If pairs are incomplete (not absent): list the exp/ctr tags with their
   token sets and check the first-match-break rule above; the fix is in the
   meta (split tags), not in code.
5. If the design changed and old contrasts must be removed from an existing
   results tree, follow `references/stale-contrast-cleanup.md`.

## design 字段 ≠ 分组(sample_params.design 的坑)

- meta design 列的 TAG 语义是"对比臂",不是分组:同 (data_type, role, tag) 的样本会攒成一个组(如 10 个 `exp_MEF` DNA 样本并成一组),组名取组内首样本的 group 列值,与其它组重名时加数字后缀消歧("2iL1"/"2iL2" 这种名字就是这么来的,不是生物学分组)。真实分组看 sample_params.sample_groups(group 列)。
- design 值为空/不匹配 `^(ctr|ctrl|exp)_TAG` 的样本走 group 列回退,各自按 group 攒组——同一份 raw.json 里会出现"标签攒组"和"group 回退"两套并存的组,看起来自相矛盾。
- sample_params.paired_design 与 Params.*.group_pairs 都是 design 模型的派生缓存(run.py:1412 写入 design,node.py 逐样本对派生 paired_design),每次运行重建,不要手改 raw.json。
- 权威规范是 workflow/Omics/assests/test/meta_tsv_filling.md(及 modules.md),不是代码注释——MetaUtil.build_design_model_pairs 曾有 docstring 称"meta design 列的配对与 --comparison JSON 均已退役",与规范冲突(meta design 列是保留的两两简写入口,真正删除的只有旧 --comparison)。引用语义时以规范文档为准,勿拿代码注释当规范。
- 多组设计(5 组两两/vs_ref)在 meta design 列的简写里表达不了,用 run.py --design JSON(coding: consecutive/vs_ref/all_pairs/helmert)。
- 派生对比名(参照组名_vs_检验组名)跨条目重复按解析内容判定:同名同样本(多条目共享同一锚点对比,如 WT→CKO→TRA 与 WT→CKO→E2 都派生 WT_vs_CKO)去重只派生一次;同名不同样本(组名跨 scope 复用)raise "same name, different samples"。别用别名组名绕重名——同内容对比会以两个名字各算一遍。
- 对比与组名是两个独立结构:design JSON 的 groups=组注册表(按 group 列登记,没对比也注册),comparisons=对比;design 列简写(ctr_/exp_TAG)只解决配对。把 TAG 当组名攒组(如 10 个 exp_MEF 样本并成伪组"2iL1")是混淆两者;分组看 sample_params.sample_groups。
- 派生为空时的后果:DESeq2.group_pairs=null → 完全不出 DE 对比(node.py 会打 "design/group columns filled (they drive group_pairs)" 警告);comparison 里的样本全为 DNA 时该对比对 DESeq2 是惰性的,别指望它出 RNA 结果。
- “有组无对比”是规范合法态(没有对比也注册,后续可随时补对比):曾因 schema 把 design.<scope>.comparisons 设为 required:true/nullable:false 而报 "Required field is empty: 'sample_params.design.<scope>.comparisons'" 硬错(DR/RNAseq/PacVar/Fiberseq 四份 schema 同块);已改为 required:false/nullable:true。报这条错先查 meta design 列是裸组名(模式 A)还是 ctr_/exp_ 标签——前者只注册组、不派生配对。

## Pitfalls

- Don't trust the current meta contents when reading old logs — always check
  mtimes first; meta files get edited between runs and the log silently
  describes the previous version.
- Don't patch MetaUtil for the multi-control case; the first-match-break
  behavior is intentional, and the supported workaround is splitting exp
  tags in the meta file.
- For role flips / multi-comparison designs don't hack tags at all — that's
  structurally impossible in the design column; use `run.py --comparison`
  (explicit comparison JSON) or hand-fill `sample_params.comparisons`
  (organism-nested; the ONE unified field replacing Params.sv.comparisons /
  Params.DESeq2.group_pairs / Params.function.group_pairs — semantics:
  `assests/test/meta_tsv_filling.md` 「design JSON」).
- `MetadataUtils.__init__` requires `meta=` or `fastq_dir=` (a bare outdir
  raises ValueError); pass `meta='/dev/null'` when injecting samples_dict
  manually for a pairing-semantics test.
- `build_design_pairs()` reads `self.samples_dict`, which only `run()` /
  `prepare_*_meta` populate — calling it on a fresh `MetadataUtils` returns
  EMPTY lists silently. Always probe through `.run()` with a scratch outdir
  (it symlinks the fastqs into `<outdir>/common/1_raw_data`; never a
  production outdir).
- With a design column present, `run()` routes through
  `build_design_from_column()` → `build_design_model_pairs()`, not
  `build_design_pairs()` directly; the two agree on semantics but the
  column path also assigns group names (group column + disambiguation),
  so compare group NAMES from the probe with output dir names, not tags.