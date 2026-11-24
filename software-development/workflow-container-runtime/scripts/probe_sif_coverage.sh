#!/usr/bin/env bash
# Probe SIF image(s) for coverage of a dependency set (module yaml check).
# Usage: probe_sif_coverage.sh "<import name> [import name ...]" <sif> [sif ...]
# One line per image: "<sif>: FULL python <v> | <mod> <ver> ..." or
# "<sif>: missing <module>". Run the bin-script smoke test separately with
# the binds the rules use (see SKILL.md "SIF selection for a module").
set -u
deps="$1"; shift
for sif in "$@"; do
  out=$(apptainer exec "$sif" python -c "
import sys, importlib
mods = '${deps}'.split()
try:
    loaded = [importlib.import_module(m) for m in mods]
    vers = ' '.join(
        f'{m} {getattr(mod, \"__version__\", \"?\")}'
        for m, mod in zip(mods, loaded)
    )
    print('FULL python', sys.version.split()[0], '|', vers)
except Exception as e:
    print('missing', getattr(e, 'name', None) or e)
" 2>/dev/null) || out="no-python"
  printf '%s: %s\n' "$sif" "$out"
done
