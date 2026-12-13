# Import Path Conventions for Omics Python Scripts

## The Unified Rule

All Python scripts in the Omics project that reference `src/common/util/` modules
must use:

```python
from src.common.util.<Module> import <symbol>
```

This requires the **Omics root directory** (the dir containing `run.py`, `src/`,
`modules/`, `subworkflow/`) to be in `sys.path`.

## Why `src.common.util.*` (not `common.util.*`)

- `run.py` (the main entry point) uses `from src.common.util.*` — it sets the
  standard.
- `src/` has `__init__.py`, `src/common/util/` has `__init__.py`, but
  `src/common/` does NOT (namespace package). This works fine in Python 3.
- `from common.util.*` requires `src/` in sys.path (so Python finds
  `common/util/` under `src/`). This is fragile and inconsistent with `run.py`.
- `from common.X` (without `.util.`) is always wrong — the modules live under
  `common/util/`, not directly under `common/`.

## sys.path Depth Cheat Sheet

Each script must add the Omics root to sys.path via `os.path.dirname()` nesting.
The depth depends on the script's location relative to the Omics root:

| Script location                          | dirname depth | Example                                              |
|------------------------------------------|---------------|------------------------------------------------------|
| `modules/<mod>/bin/*.py`                 | x4            | bin → mod → modules → Omics                          |
| `modules/<mod>/bin/utils/*.py`           | x5            | utils → bin → mod → modules → Omics                  |
| `modules/arriba/bin/summarize_*.py`      | x4 (ROOT_DIR) | Uses `ROOT_DIR = dirname x4`, then `sys.path.append(ROOT_DIR)` |
| `src/common/ml/MSI/data/*.py`            | x6            | data → MSI → ml → common → src → Omics               |
| `src/common/ml/MSI/other/*/run_msi.py`   | x7            | run_msi → msisensor-pro → other → MSI → ml → common → src → Omics |
| `src/common/ml/Semi-Supervised/sv/*.py`  | x6            | sv → Semi-Supervised → ml → common → src → Omics     |
| `src/common/ml/Semi-Supervised/sv/*/features.py` | x7     | features → sv_freq_correction → sv → Semi-Sup → ml → common → src → Omics |
| `src/download/*.py`                      | x3            | download → src → Omics                               |

### Verification formula

```python
# After computing the sys.path target:
import os
omics_root = os.path.dirname(os.path.dirname(os.path.dirname(...)))  # adjust depth
assert os.path.isdir(os.path.join(omics_root, "src", "common", "util"))
```

## Common patterns by location

### modules/sv/bin/*.py (and similar module bin scripts)

```python
import os, sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
from src.common.util.LogUtil import setup_logger
```

### modules/sv/bin/utils/*.py (one level deeper)

```python
import os, sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))))
from src.common.util.LogUtil import setup_logger
```

### modules/arriba/bin/summarize_arriba_fusions.py (uses ROOT_DIR variable)

```python
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.append(ROOT_DIR)
from src.common.util.LogUtil import setup_logger
```

### src/download/*.py (or uses _SRC_DIR = parent.parent.parent)

```python
import os, sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from src.common.util.SepUtil import detect_delimiter
```

Or with Path:
```python
_SRC_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_SRC_DIR))
from src.common.util.SepUtil import detect_delimiter
```

## Local sibling imports are unaffected

Scripts in `modules/sv/bin/` that import `from utils.VEP_SV import VEP_SV` still
work because Python automatically adds the script's own directory to
`sys.path[0]`. The sys.path change for `src.common.util.*` only adds the Omics
root — it does not remove the script directory.

## How scripts are invoked

Snakemake `.smk` rules invoke scripts via:
```python
cmd = ["python", params.script, "-arg", value, ...]
# Written to a .sh file, then: shell(f"bash {script} >> {log} 2>&1")
```

- cwd = snakemake's working directory (the output dir, NOT Omics root)
- sys.path[0] = the script's own directory (Python default)
- No PYTHONPATH is set by snakemake or the .smk rules
- Therefore, the ONLY way imports work is via explicit `sys.path` manipulation
  inside each script

## Pitfalls

- **Wrong dirname depth**: The most common bug. A script at
  `modules/sv/bin/utils/SV_TYPE.py` needs x5 dirname to reach Omics root, but
  was using x3 (pointing to `modules/sv/` which has no `src/`).
  Always verify: `os.path.isdir(os.path.join(target, "src", "common", "util"))`.
- **`from common.X` without `.util.`**: Modules like `CmdUtil`, `MatchUtil` live
  under `common/util/`, not directly under `common/`. The import must be
  `from src.common.util.CmdUtil import _run_cmd`.
- **Duplicate imports**: `ftp_download.py` had `from common.util.LogUtil import
  setup_logger` twice. Always deduplicate when refactoring imports.
- **Forgetting the nested repos**: Changes under `src/common/ml/` or
  `src/common/statistics_plot/` must be pushed to their own remote before
  the parent Omics repo can reference the new commit.
- **A sys.path target that does not exist is a packaging bug, not a directory
  to create.** When an import bootstrap points at a missing tree (e.g. a
  `src/common/plot/Python` that was never committed), fix the IMPORT: copy the
  needed module from wherever it lives in-repo (e.g. `src/common/
  statistics_plot/Python/venn.py`) into the importing script's own directory
  and import it locally — this is the module bin self-containment rule applied
  to a stray dependency. Never `mkdir` the missing tree to satisfy the old
  path (user: 「不是让你创建缺失目录」), and never pip-install a package the
  repo already vendors (user: 「不需要venn包」) — a duplicate copy in
  site-packages then drifts from the repo one.「复制到同目录,改变导入方式」
  is the expected fix shape: copy beside the importer, rewrite the import.

## Nested git repos: src/common/ml, src/common/statistics_plot

`src/common/ml` points to `github.com:<GH_USER>/ML.git` and
`src/common/statistics_plot` to `github.com:<GH_USER>/statistics_plot.git`.
When modifying files under either:
1. Commit and push within the nested repo first
2. Then commit the updated repo reference in the parent (Omics) repo
3. Push the parent repo

Parent `git status` shows only `m <path>` for their dirty content — the
working-tree changes themselves are invisible at the parent level.

## Editor auto-import rewrites to `workflow.Omics.*` — reject and revert

- VSCode opens `/data/16T/luosg` as workspace root (luosg.code-workspace),
  so Pylance resolves every module as `workflow.Omics.<path>`. Its
  "update import" quick fix rewrites bare/relative imports — including
  `except ImportError:` fallbacks that MUST stay bare (they resolve via
  `sys.path[0]` = the script's own dir when run directly) — to
  `from workflow.Omics....`, breaking Snakemake-invoked scripts. A bulk
  quick-fix pass sweeps the whole repo plus nested repos in minutes.
- Never accept or commit `workflow.Omics.*` imports. After any editor
  session, detect with `git diff | grep 'workflow\.Omics'`, and run the
  same grep inside `src/common/ml` and `src/common/statistics_plot`.
- Revert surgically, never wholesale: classify each diff block
  (difflib opcodes over `git show HEAD:<file>` vs worktree) as
  import-rewrite / whitespace-trim / real change; rebuild each file as
  HEAD content + real-change blocks only; `git checkout` a whole file ONLY
  when every block is import-rewrite/whitespace; then `py_compile` every
  touched `.py` and re-grep for residuals.
- Attribution when asked which tool did it: cluster modified-file mtimes
  (a ~1-file/sec burst = one bulk pass); VSCode Local History
  (`~/.vscode-server/data/User/History/*/entries.json`) proves the saves
  went through the editor; extension-host logs
  (`~/.vscode-server/data/logs/<session>/exthost*/`) rule AI assistants
  in or out (e.g. an unauthenticated Copilot cannot edit).
- Prevention: set `python.analysis.extraPaths` to the Omics root in the
  workspace settings so Pylance resolves `src.common.*`, and/or disable
  auto-fix on save.
