# Injection-moulded polypropylene parts: weights, energy, cycle time

- Process: injection_moulding
- Category: A (real measured data)
- Source: https://zenodo.org/records/20309380
- Publisher: Zenodo
- Licence: CC BY 4.0

1000 settings on a 60 t Mateu & Sole MiniMat with SABIC 579S PP, two-cavity mould.

## Files (raw, never modified)
- `Dataset.csv` 66,818 bytes, sha256 `b2513da917611c8d...`

## Preprocessing
- Energy model: rows with no meter reading dropped, then readings outside 3 x IQR removed as meter faults.
- Weight model: rows with unviable parts carry no weight and were dropped.
- Grouped splits by exact setting vector.

## Known limitations
- One machine, one mould, one polymer.
- Published cycle time is almost a sum of set times, so its model is near-deterministic by construction.

## Modelling table `injection_energy`: 675 rows, 0 missing values, 0 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| melt_temp_c | Melt temperature (C) | 0 | 10 | 180.0 | 240.0 |
| injection_time_s | Injection time (s) | 0 | 16 | 0.5 | 2.0 |
| injection_pressure_bar | Injection pressure (bar) | 0 | 26 | 5.0 | 35.0 |
| holding_pressure_bar | Holding pressure (bar) | 0 | 30 | 5.0 | 35.0 |
| back_pressure_bar | Back pressure (bar) | 0 | 16 | 15.0 | 30.0 |
| holding_time_s | Holding time (s) | 0 | 21 | 4.0 | 6.0 |
| energy_wh | TARGET: Energy per test batch (Wh) | 0 | 628 | 3.705 | 77.055 |

## Modelling table `injection_cycle`: 1000 rows, 0 missing values, 0 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| melt_temp_c | Melt temperature (C) | 0 | 10 | 180.0 | 240.0 |
| injection_time_s | Injection time (s) | 0 | 16 | 0.5 | 2.0 |
| injection_pressure_bar | Injection pressure (bar) | 0 | 26 | 5.0 | 35.0 |
| holding_pressure_bar | Holding pressure (bar) | 0 | 31 | 5.0 | 35.0 |
| back_pressure_bar | Back pressure (bar) | 0 | 16 | 15.0 | 30.0 |
| holding_time_s | Holding time (s) | 0 | 21 | 4.0 | 6.0 |
| cycle_time_s | TARGET: Cycle time (s) | 0 | 35 | 20.16 | 23.66 |

## Modelling table `injection_weight`: 739 rows, 0 missing values, 0 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| melt_temp_c | Melt temperature (C) | 0 | 10 | 180.0 | 240.0 |
| injection_time_s | Injection time (s) | 0 | 16 | 0.5 | 2.0 |
| injection_pressure_bar | Injection pressure (bar) | 0 | 25 | 10.0 | 35.0 |
| holding_pressure_bar | Holding pressure (bar) | 0 | 30 | 5.0 | 35.0 |
| back_pressure_bar | Back pressure (bar) | 0 | 16 | 15.0 | 30.0 |
| holding_time_s | Holding time (s) | 0 | 21 | 4.0 | 6.0 |
| part_weight_g | TARGET: Average part weight (g) | 0 | 484 | 4.939 | 6.446 |