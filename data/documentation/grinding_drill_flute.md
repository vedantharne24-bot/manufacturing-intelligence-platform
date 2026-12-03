# Tool grinding of drills with various wheels and materials

- Process: grinding
- Category: A (real measured data)
- Source: https://data.mendeley.com/datasets/btngtsstd3/1
- Publisher: Leibniz Universitat Hannover, via Mendeley Data
- Licence: CC BY 4.0

160 flute-grinding operations on cemented carbide, with measured spindle torque, drive currents and roughness.

## Files (raw, never modified)
- `dataToolGrinding.xlsx` 90,761 bytes, sha256 `fdefb02c56ae4aa4...`

## Preprocessing
- Grouped splits by specimen (names ending a/b are repeats of one setting).
- Used mean spindle torque of both flutes as target; drive-current columns excluded as they measure the same quantity.

## Known limitations
- Cemented carbide flute grinding with diamond wheels; not representative of steel surface grinding.

## Modelling table `grinding_spindle_torque`: 160 rows, 0 missing values, 1 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| wheel_diameter_mm | Wheel diameter (mm) | 0 | 17 | 87.639 | 100.436 |
| outer_diameter_mm | Drill outer diameter (mm) | 0 | 3 | 6.0 | 12.0 |
| core_diameter_mm | Drill core diameter (mm) | 0 | 5 | 1.8 | 6.0 |
| feed_mm_min | Feed (mm/min) | 0 | 3 | 50.0 | 200.0 |
| wheel_speed_m_s | Wheel speed (m/s) | 0 | 3 | 15.0 | 22.0 |
| cobalt_pct | Cobalt content (%) | 0 | 3 | 3.0 | 10.0 |
| wc_grain_um | WC grain size (um) | 0 | 2 | 0.85 | 1.2 |
| wheel | Grinding wheel | 0 | 3 |  |  |
| spindle_torque_nm | TARGET: Mean grinding spindle torque (N.m) | 0 | 159 | 0.4181 | 12.8461 |