# Medical-grade PLA hot-melt extrusion

- Process: plastic_extrusion
- Category: A (real measured data)
- Source: https://zenodo.org/records/10600929
- Publisher: Zenodo
- Licence: CC BY 4.0

Extrusion process settings and in-line sensor data paired with laboratory molecular weight.

## Files (raw, never modified)
- `ProcessAndLabData.csv` 11,102 bytes, sha256 `d561287a14bc87a9...`

## Preprocessing
- Removed rows without a molecular-weight result.
- Grouped splits by extrusion trial.

## Known limitations
- Only 68 lab-tested samples from 7 trials.
- Predicts polymer degradation (Mw), not time or energy.
- No screw-speed or drive-power channel is published.

## Modelling table `extrusion_mw`: 68 rows, 0 missing values, 0 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| zone1_c | Barrel zone 1 (C) | 0 | 6 | 212.0 | 223.0 |
| zone2_c | Barrel zone 2 (C) | 0 | 6 | 222.0 | 233.0 |
| zone3_c | Barrel zone 3 (C) | 0 | 7 | 242.0 | 259.0 |
| zone4_c | Barrel zone 4 (C) | 0 | 7 | 262.0 | 281.0 |
| feed_rate | Feed rate (as published) | 0 | 9 | 100.0 | 350.0 |
| melt_temp_c | Melt temperature (C) | 0 | 58 | 236.34 | 250.46 |
| melt_pressure | Melt pressure (as published) | 0 | 67 | -0.12 | 69.4 |
| mw_kda | TARGET: Molecular weight after extrusion (kDa) | 0 | 68 | 113.444 | 167.36 |