# CNC Mill Tool Wear (SMART Lab)

- Process: cnc_machining
- Category: A (real measured data)
- Source: https://www.kaggle.com/datasets/shasun/tool-wear-detection-in-cnc-mill
- Publisher: University of Michigan SMART Lab, via Kaggle
- Licence: CC0: Public Domain

18 machining runs on wax blocks with 100 ms controller logging of X/Y/Z axes and spindle.

## Files (raw, never modified)
- `train.csv` 547 bytes, sha256 `780184808ef149f1...`
- `experiment_01.csv` 467,193 bytes, sha256 `b1efc6d21c58a55d...`
- `experiment_02.csv` 736,459 bytes, sha256 `c0bbf98e2bc53ab1...`
- `experiment_03.csv` 671,985 bytes, sha256 `347c48f997b05c9f...`
- `experiment_04.csv` 234,196 bytes, sha256 `6dfe2f12dbc52dea...`
- `experiment_05.csv` 202,320 bytes, sha256 `027f6c2c90a549f0...`
- `experiment_06.csv` 574,296 bytes, sha256 `31e20dee3f5fac3f...`
- `experiment_07.csv` 250,860 bytes, sha256 `3228adbc2b8b24bb...`
- `experiment_08.csv` 267,820 bytes, sha256 `0448594a42a7a420...`
- `experiment_09.csv` 328,887 bytes, sha256 `7a6ea651e857d766...`
- `experiment_10.csv` 574,595 bytes, sha256 `982b68db1a26be8f...`
- `experiment_11.csv` 1,022,545 bytes, sha256 `82c4b6ebdb3100fa...`
- `experiment_12.csv` 1,004,981 bytes, sha256 `26094bd290a1aa98...`
- `experiment_13.csv` 987,653 bytes, sha256 `73bd4f1a4cb1d7ce...`
- `experiment_14.csv` 1,030,795 bytes, sha256 `380018a18ea5f0f4...`
- `experiment_15.csv` 608,883 bytes, sha256 `9a108ab590fd67c4...`
- `experiment_16.csv` 264,491 bytes, sha256 `8bbe7f6e0b17ebc8...`
- `experiment_17.csv` 948,848 bytes, sha256 `0cd2ec585c6630c7...`
- `experiment_18.csv` 996,061 bytes, sha256 `f9e0b002f824b818...`

## Preprocessing
- Dropped four runs that were stopped early (machining_finalized = no); their stage durations are truncated.
- Collapsed each 100 ms log into contiguous runs of the six cutting stages (Layer 1-3, Up/Down).
- Stage duration = sample count x 0.1 s.
- 3D feed vector engineered as F = sqrt(X^2 + Y^2 + Z^2) from commanded axis velocities.

## Known limitations
- Workpiece is machinable wax, not metal: cutting power and forces do not transfer to steel or aluminium.
- One part geometry, so duration is learned for that toolpath only.

## Modelling table `cnc_stage_duration`: 84 rows, 0 missing values, 0 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| feed_rate_mm_s | Programmed feed rate (mm/s) | 0 | 5 | 3.0 | 20.0 |
| spindle_mean_rps | Mean spindle velocity (rev/s) | 0 | 80 | 7.2466 | 53.3 |
| feed_x_mean | Mean |X feed| (mm/s) | 0 | 84 | 0.6399 | 9.9282 |
| feed_y_mean | Mean |Y feed| (mm/s) | 0 | 84 | 0.5564 | 7.6642 |
| feed_z_mean | Mean |Z feed| (mm/s) | 0 | 70 | 0.0 | 7.9189 |
| feed_vector_3d | 3D feed vector (mm/s) | 0 | 84 | 2.4762 | 20.6045 |
| clamp_pressure_bar | Clamp pressure (bar) | 0 | 3 | 2.5 | 4.0 |
| stage | Layer | 0 | 3 |  |  |
| direction | Direction | 0 | 2 |  |  |
| tool_condition | Tool condition | 0 | 2 |  |  |
| duration_s | TARGET: Cutting stage duration (s) | 0 | 76 | 2.7 | 49.9 |

## Modelling table `cnc_spindle_power`: 84 rows, 0 missing values, 0 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| feed_rate_mm_s | Programmed feed rate (mm/s) | 0 | 5 | 3.0 | 20.0 |
| spindle_mean_rps | Mean spindle velocity (rev/s) | 0 | 80 | 7.2466 | 53.3 |
| feed_x_mean | Mean |X feed| (mm/s) | 0 | 84 | 0.6399 | 9.9282 |
| feed_y_mean | Mean |Y feed| (mm/s) | 0 | 84 | 0.5564 | 7.6642 |
| feed_z_mean | Mean |Z feed| (mm/s) | 0 | 70 | 0.0 | 7.9189 |
| feed_vector_3d | 3D feed vector (mm/s) | 0 | 84 | 2.4762 | 20.6045 |
| clamp_pressure_bar | Clamp pressure (bar) | 0 | 3 | 2.5 | 4.0 |
| stage | Layer | 0 | 3 |  |  |
| direction | Direction | 0 | 2 |  |  |
| tool_condition | Tool condition | 0 | 2 |  |  |
| spindle_power_kw | TARGET: Mean spindle output power (kW) | 0 | 84 | 0.0284 | 0.183 |