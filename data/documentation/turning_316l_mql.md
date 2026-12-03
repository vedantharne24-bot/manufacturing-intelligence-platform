# Dry and MQL turning of AISI 316L

- Process: conventional_turning
- Category: A (real measured data)
- Source: https://zenodo.org/records/7892469
- Publisher: Zenodo
- Licence: CC BY 4.0

Replicated factorial turning experiments with measured flank wear, roughness and cutting force.

## Files (raw, never modified)
- `experimental.xls` 33,792 bytes, sha256 `ca2e233a8c2e5c5d...`

## Preprocessing
- Unstacked the two side-by-side blocks of the sheet.
- Converted decimal commas.
- Grouped splits by (vc, f, lubrication) so replicates never straddle a split.

## Known limitations
- Only 54 runs over 18 conditions.
- Lubrication is coded +1/-1 in the source without a legend; the code is kept as published.

## Modelling table `turning_tool_wear`: 54 rows, 0 missing values, 5 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| cutting_speed_m_min | Cutting speed (m/min) | 0 | 3 | 200.0 | 400.0 |
| feed_mm_rev | Feed (mm/rev) | 0 | 3 | 0.1 | 0.2 |
| lubrication_code | Lubrication code (as published) | 0 | 2 | -1.0 | 1.0 |
| flank_wear_mm | TARGET: Flank wear VB (mm) | 0 | 38 | 0.03 | 0.097 |