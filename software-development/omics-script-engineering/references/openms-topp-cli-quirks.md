# OpenMS TOPP CLI quirks (verified against openms.sif 3.1)

Command shapes confirmed by real execution in the repo's OpenMS container.
When wiring any of these tools, start here, then re-verify with
`--helphelp`/`-write_ini` (see SKILL.md flag pitfall).

## ProteomicsLFQ (label-free / DIA protein quantification)

- `-in` takes the SPECTRA (mzML), identifications go to `-ids` (idXML/mzid),
  same order as `-in`. Reversed wiring dies only on real data.
- `-ids` must be PSM-level filtered identifications (e.g. q-value filtered
  output of the FDR step); the tool performs protein inference itself.
  Feeding pre-inferred proteins (e.g. Epifany output) makes it warn that
  inference will be invalidated.
- `-fasta` is effectively required: without protein sequences it aborts with
  "ProteinHits do not contain a protein sequence. Cannot compute coverage".
- Outputs: `-out` mzTab (required), `-out_msstats` CSV (MSstats input
  format), `-out_triqler` TSV, `-out_cxml` consensusXML.
- Protein summarization lives in the `ProteinQuantification` subsection:
  `-ProteinQuantification:top:N`, `:top:aggregate`,
  `:best_charge_and_fraction` (not `-top`/`-average`/`-best_charge_and_score`).
- `-protein_inference` accepts `aggregation|bayesian`; `-quantification_method`
  is a separate option (e.g. `feature_intensity`).
- `-proteinFDR <float>` + `-picked_proteinFDR true|false` (explicit value,
  choice param despite the bool look); decoy quantification is
  `-PeptideQuantification:quantify_decoys` (flag).

## IsobaricAnalyzer (TMT/iTRAQ reporter extraction)

- `-type {itraq4plex,itraq8plex,tmt6plex,tmt10plex,tmt11plex,tmt16plex,tmt18plex}`.
- Extraction/quantification knobs are subsection-prefixed:
  `-extraction:reporter_mass_shift` (Th), `-quantification:isotope_correction
  true|false` (choice; needs a correct correction matrix or it fails/produces
  invalid results), `-quantification:normalization` (flag).
- Per-plex channel metadata: `-<type>:channel_<CH>_description` (CH like
  `126`, `127N`), `-<type>:reference_channel`, `-<type>:correction_matrix`.
- Output consensusXML: one map per channel; consensus features anchored at
  precursor m/z and RT, per-channel intensities as centroids.

## IDMapper

- On isobaric consensusXML it maps via SPECTRUM REFERENCES and errors with
  "No spectrum references in ID file" when the idXML has no identifications
  (or none carrying `spectrum_reference`). Ensure the IDs kept the spectrum
  reference annotation through the upstream steps.

## ProteinQuantifier

- `-mztab` alone is rejected: `-out` and/or `-peptide_out` is mandatory.
- Top-N options: `-top:N`, `-top:aggregate`, `-best_charge_and_fraction`;
  `-design` takes an OpenMS design TSV. "No protein matches found" on
  consensusXML input means IDs were not mapped (run IDMapper first).

## MSstatsConverter

- `-in` is consensusXML only (not mzTab), `-in_design` TSV is required,
  `-method LFQ|ISO`; `msstats_condition`/`msstats_bioreplicate`/
  `msstats_mixture` select columns of the design's condition table. It is a
  CONVERTER: its CSV is input for the R MSstats package, not statistics.

## Epifany (OpenMS 3.x)

- Bayesian inference only: there is no `-algorithm:method`.
  `-greedy_group_resolution` is a TOPP-level option
  (`none|remove_associations_only|remove_proteins_wo_evidence`).
- Segfaults on idXML without peptide hits — guard empty inputs in the rule
  and fail with a named cause before invoking it.

## FalseDiscoveryRate

- Single FDR authority of the DDA chain: recomputes target-decoy q-values
  from the input scores and OVERWRITES upstream q-value annotations, so
  filtering and reported q-values share one estimator. `-FDR:PSM <f>`
  filters at that q threshold; `-algorithm:no_qvalues` switches to strict
  FDR instead of BH q-values.

## ThermoRawFileParser

- `-f 0`=MGF, `1`=mzML (non-indexed), `2`=indexed mzML, `3`=Parquet;
  no format flag defaults to indexed mzML. Use `-f 2`: pwiz-based readers
  warn and dump file tails on non-indexed input. `-p` disables peak picking.
