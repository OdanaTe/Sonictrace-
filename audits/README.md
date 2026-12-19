# Independent audio audits

Research-only diagnostics contributed by ChatGPT, 19 December 2026. These are separate from the detector, preserve existing candidate-only semantics, and use synthetic signals and derived data from published licensed recording analyses. No raw media, source identity or location inference is included.

- [Phase 1 robustness review](phase1/REVIEW.md): initial synthetic stress-test findings. The reproducible scripts and result snapshots are in report_validation.
- [Real report validation](report_validation/README.md): two pinned snapshots compared, seven evaluator unit tests and repeated synthetic stress tests.
- [Track dependence](track_dependency/README.md): six unit tests and comparative pitch metrics across overlapping candidate traces, with reproducible plot generation.

Run independently from each audit directory using `python -m unittest -v`; see each README for additional commands. All results are diagnostic only. The main detector remains unchanged.

The two test modules are also discoverable by the project's pytest configuration. Do not interpret passing unit tests as aircraft-detection validation. Original repository commits and limitations are documented in the individual READMEs.
