# Missing recovery-engine provenance

`layer1_recovery.recovery_engine` is not recoverable from the available evidence. The import appears only in `experiments/run_recovery_on_real_data.py`, which calls `run_recovery(dates=..., stress=...)`. The original Git commits `1cd1a5b` and `18dbba4` contain that same caller, but neither those commits nor any reachable original Git history contains `layer1_recovery/recovery_engine.py`.

The surviving, historically tracked recovery implementation is instead the composition of:

1. `run_stress_offset_pipeline` for stress-event offset and the bounded recovery window;
2. `run_rrm` for month-specific median/IQR envelopes and recovery achievement;
3. `compute_recovery_debt` for bounded cumulative deviation; and
4. `run_recovery_failure_detection` for delayed, false, and persistent-degradation flags.

The historical engine caller supplies only dates and stress. Those inputs cannot calculate the published RDI because the RDI requires an indicator response value and month-specific recovery envelope. Implementing a function with that signature would require an unverified choice of response variable, baseline construction, output schema, event logic, and RDI aggregation. It is therefore intentionally left absent.

The published paper describes a seasonal z-score CSI; stress offset after five consecutive non-stress months; a six-month recovery window; median/IQR envelopes with gamma 0.75; RDI guard epsilon 0.05 and saturation Omega 100; and an unweighted multi-indicator SRRI. The component modules use the same published parameter values. The paper does not define the missing engine's `dates, stress` interface or output columns.

## Evidence that still needs scientific approval

The current working-tree components are not identical to the last committed versions. The latest tracked recovery-reference model used a five-observation baseline minimum; the current imported version uses eight and excludes rows marked `recovery_window == 1`. The latest tracked debt routine followed an explicit stress-end/start/recovery-achieved state machine; the current imported version accumulates only on rows already marked `recovery_window == 1`. Both may be reasonable interpretations of the paper, but neither choice is specified there sufficiently to select a canonical version.

The paper describes the three failure categories qualitatively. It does not independently establish the current code's post-recovery look-ahead of three months, four-month degradation window, or -0.01 slope threshold. These settings must be confirmed before a corrected or faithful-reproduction recovery workflow is declared scientifically validated.

Researcher approval is required before replacing the legacy runner, changing any recovery equation or parameter, or defining a canonical end-to-end recovery API.
