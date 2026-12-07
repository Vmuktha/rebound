# Six-basin readiness map

| Stage | Narmada | Mahanadi | Sabarmati | Godavari | Krishna | Kaveri | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Layer 0 source | present | present | present | present | present | present | code ready; raw/preprocessed data excluded |
| Stress offset / Layer 1 source | present | present | present | present | present | present | code ready; processed inputs excluded |
| Grid feature aggregation | present | present | present | present | present | present | blocked by `grid_recovery_full.csv` inputs |
| Corrected curvature | framework only | framework only | framework only | framework only | framework only | framework only | blocked by approved independent target and input data |
| Corrected AFRI | framework only | framework only | framework only | framework only | framework only | framework only | blocked by cluster labels and independent evaluation labels |
| Corrected ML | framework only | framework only | framework only | framework only | framework only | framework only | blocked by leakage-free target/features and held-out class variation |
| Corrected stability | framework only | framework only | framework only | framework only | framework only | framework only | blocked by approved label/noise model and data |
| Intervention scenario | framework only | framework only | framework only | framework only | framework only | framework only | blocked by approved estimand and score model |

The source workspace may contain data, but this publication repository intentionally excludes it. No stage has been launched against full data.
