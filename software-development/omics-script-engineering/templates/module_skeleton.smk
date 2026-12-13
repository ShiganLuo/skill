# Skeleton for a new Omics module: modules/<tool>/<tool>.smk
# Ship alongside <tool>.json + <tool>.schema.json + <tool>.yaml
# (+ <tool>.def / <tool>.dockerfile), bin/<tool>.py, and a README.md.
# Group-level shape (no {sample_id}); for per-sample rules see modules.md
# log routing (logdir vs logdir_combine).
include: "../common/common.smk"

outdir = config.get("outdir", "output")
logdir = config.get("logdir", "log")
ROOT_DIR = config.get("ROOT_DIR", ".")

<tool>_params = config.get("Params", {}).get("<tool>", {})
# Non-sample wildcard axis (e.g. contrast names); the subworkflow derives
# it from its group_pairs. Empty list = legal off state for the panel.
<tool>_axis = [str(a) for a in (config.get("<axis>s") or [])]


# Required input file: raise at DAG-build time naming the JSON key.
# snakemake ALWAYS calls input functions with wildcards — keep the param.
def _<tool>_input(wildcards):
    """Resolve the required input table or fail naming the config key."""
    return _require(
        config.get("<tool>_table"),
        "Params.<tool>.table",
        tool="<tool>",
    )


rule <tool>_run:
    input:
        table = _<tool>_input,
    output:
        tsv = outdir + "/{<axis>}/<tool>.tsv",
        png = outdir + "/{<axis>}/<tool>.png",
    log:
        logdir + "/<tool>/{<axis>}.log"
    threads: rule_res("<tool>_run").get("threads", 1)
    resources:
        mem_mb = rule_res("<tool>_run").get("mem_mb", 4000),
    params:
        script = os.path.join(ROOT_DIR, "modules", "<tool>", "bin", "<tool>.py"),
        p = <tool>_params,
    conda:
        "<tool>.yaml"
    container:
        sif("<tool>.yaml", "<tool>_run")
    run:
        log_path = str(log)
        open(log_path, "a").close()
        rule_logger = setup_logger("<tool>_run", log_file=log_path)
        start_ts = time.time()
        try:
            current_time = time.strftime("%Y%m%d_%H%M%S", time.localtime())
            rule_logger.info(f"Start <tool> for {wildcards.<axis>} at {current_time}")
            sample_outdir = os.path.dirname(str(output.tsv))
            os.makedirs(sample_outdir, exist_ok=True)
            # Receipt dual-write: timestamped copy in the FLAT pool
            # (RECEIPT_DIR) + un-timestamped copy beside the outputs.
            script = os.path.join(RECEIPT_DIR, f"<tool>_run_{wildcards.<axis>}_{current_time}.sh")
            plain_script = os.path.join(sample_outdir, "<tool>_run.sh")
            cmd = [
                "python", params.script,
                "-i", str(input.table),
                "-o", sample_outdir,
                # one list item per CLI flag; nargs+ args split into items
            ]
            with open(script, "w") as f:
                f.write("#!/bin/bash\nset -euo pipefail\n")
                f.write(f"export OMP_NUM_THREADS={threads}\n")
                f.write(f"export OPENBLAS_NUM_THREADS={threads}\n")
                f.write(f"export MKL_NUM_THREADS={threads}\n")
                f.write(f"export NUMBA_NUM_THREADS={threads}\n")
                f.write(f"export VECLIB_MAXIMUM_THREADS={threads}\n")
                f.write(" ".join(shlex.quote(str(x)) for x in cmd) + "\n")
            rule_logger.info("Executing: " + " ".join(cmd))
            shutil.copyfile(script, plain_script)
            shell(f"bash {plain_script} >> {log_path} 2>&1")
        except Exception as e:
            rule_logger.error(f"Error during <tool> for {wildcards.<axis>}: {e}\n")
            raise RuntimeError(f"Error during <tool> for {wildcards.<axis>}: {e}, check the log file {log_path} for details.\n")
        finally:
            elapsed = time.time() - start_ts
            rule_logger.info(f"<tool> finished for {wildcards.<axis>} at "
                             f"{time.strftime('%Y%m%d_%H%M%S', time.localtime())} "
                             f"(elapsed {elapsed:.1f}s)")


rule <tool>_result:
    input:
        # Panel rule: expand() the axis at parse time — bare wildcard paths
        # cannot bind here (input-only rule has no outputs).
        tsv = expand(outdir + "/{<axis>}/<tool>.tsv", <axis>=<tool>_axis),
        png = expand(outdir + "/{<axis>}/<tool>.png", <axis>=<tool>_axis),
