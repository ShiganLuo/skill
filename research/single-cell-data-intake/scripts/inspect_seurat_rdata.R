#!/usr/bin/env Rscript
# Inspect Seurat objects inside .Rdata files WITHOUT Seurat/SeuratObject installed.
# S4 slots are plain attributes; dispatching predicates (inherits/is.data.frame/...)
# abort when class defs are missing, so everything is guarded.
# Usage: Rscript inspect_seurat_rdata.R file1.Rdata [file2.Rdata ...]

suppressWarnings(suppressPackageStartupMessages(
  requireNamespace("Matrix", quietly = TRUE)
))

args <- commandArgs(trailingOnly = TRUE)
if (length(args) == 0) {
  cat("Usage: Rscript inspect_seurat_rdata.R <file.Rdata> [...]\n")
  quit(status = 1)
}

safe_class <- function(x) {
  tryCatch(paste(class(x), collapse = "/"), error = function(e) "unknown")
}
safe_dim <- function(x) {
  tryCatch(dim(x), error = function(e) NULL)
}

inspect_obj <- function(obj, on) {
  cat("---- object:", on, " class:", safe_class(obj), " ----\n")

  md <- attr(obj, "meta.data")
  if (!is.null(md)) {
    cat("meta.data:", nrow(md), "cells x", ncol(md), "cols:",
        paste(colnames(md), collapse = ", "), "\n")
    if ("orig.ident" %in% colnames(md)) {
      cat("cells per sample (orig.ident):\n")
      print(table(md$orig.ident))
    }
    if ("seurat_clusters" %in% colnames(md)) {
      cat("cells per seurat_clusters:\n")
      print(table(md$seurat_clusters))
    }
    if (all(c("orig.ident", "seurat_clusters") %in% colnames(md))) {
      cat("sample x cluster:\n")
      print(table(md$orig.ident, md$seurat_clusters))
    }
  }

  ai <- attr(obj, "active.ident")
  if (!is.null(ai)) {
    cat("active.ident (", length(ai), " cells):\n")
    print(table(ai))
  }

  red <- attr(obj, "reductions")
  if (!is.null(red)) {
    cat("reductions:", paste(names(red), collapse = ", "), "\n")
    for (rn in names(red)) {
      emb <- attr(red[[rn]], "cell.embeddings")
      if (!is.null(emb)) {
        cat("  ", rn, "emb dim:", paste(dim(emb), collapse = " x "), "\n")
      }
    }
  }

  assays <- attr(obj, "assays")
  if (!is.null(assays)) {
    cat("assays:", paste(names(assays), collapse = ", "), "\n")
    for (an in names(assays)) {
      a <- assays[[an]]
      ad <- attributes(a)
      cat("  assay", an, "class:", safe_class(a), "\n")
      # old-style Assay slots
      for (slotname in intersect(c("counts", "data", "scale.data"), names(ad))) {
        d <- safe_dim(ad[[slotname]])
        if (!is.null(d)) {
          cat("    ", slotname, ": ", d[1], " genes x ", d[2], " cells (",
              safe_class(ad[[slotname]]), ")\n", sep = "")
        }
      }
      # v5 Assay5 layers (per-sample counts.<s>/data.<s> plus scale.data)
      lay <- ad[["layers"]]
      if (!is.null(lay)) {
        cat("    layers:", paste(names(lay), collapse = ", "), "\n")
        for (ln in names(lay)) {
          d <- safe_dim(lay[[ln]])
          if (!is.null(d)) cat("      ", ln, ": ", d[1], " x ", d[2], "\n", sep = "")
        }
      }
      fm <- ad[["meta.features"]]
      if (!is.null(fm)) {
        cat("    meta.features cols:", paste(colnames(fm), collapse = ", "),
            " nrow:", nrow(fm), "\n")
        g <- rownames(fm)
        if (!is.null(g)) cat("    genes (head):", paste(head(g, 15), collapse = ", "), "\n")
      }
    }
  }

  graphs <- attr(obj, "graphs")
  if (!is.null(graphs)) cat("graphs:", paste(names(graphs), collapse = ", "), "\n")
  cmds <- attr(obj, "commands")
  if (!is.null(cmds)) {
    cat("commands:", paste(head(names(cmds), 40), collapse = ", "), "\n")
  }
  pj <- attr(obj, "project.name")
  if (!is.null(pj)) cat("project.name:", pj, "\n")
  ver <- attr(obj, "version")
  if (!is.null(ver)) {
    cat("Seurat version:", tryCatch(as.character(ver), error = function(e) "?"), "\n")
  }
  cat("\n")
}

for (f in args) {
  cat("====================================================\n")
  cat("FILE:", f, "\n")
  env <- new.env()
  objs <- suppressWarnings(load(f, envir = env))
  cat("objects:", paste(objs, collapse = ", "), "\n")
  for (on in objs) inspect_obj(env[[on]], on)
  rm(env)
  invisible(gc(verbose = FALSE))
}
