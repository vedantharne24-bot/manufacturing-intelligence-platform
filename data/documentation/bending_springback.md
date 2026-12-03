# Springback in V-bending

- Process: sheet_metal
- Category: A (real measured data)
- Source: https://data.mendeley.com/datasets/3xkycn4xz7/1
- Publisher: Shahjalal University of Science and Technology, via Mendeley Data
- Licence: CC BY 4.0

Measured springback angle for Al 3003, AISI 1040 and AISI 304 under varied load, hold time and heat treatment.

## Files (raw, never modified)
- `t.docx` 43,843 bytes, sha256 `c9d7fb17b8ae69cf...`

## Preprocessing
- Parsed six Word tables (load sweep at 30 s hold, hold sweep at 5 kN; three materials).
- Used individual readings, not the published averages.
- Excluded tables 9-10, whose caption repeats a material already present with different values.
- Grouped splits by (material, heat treatment, load, hold).

## Known limitations
- Few distinct conditions; repeated readings are nearly identical.
- Thickness and die geometry are constant, so they cannot be predictors.

## Modelling table `bending_springback`: 216 rows, 0 missing values, 40 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| load_kn | Forming load (kN) | 0 | 3 | 2.0 | 8.0 |
| hold_s | Load holding time (s) | 0 | 3 | 0.0 | 60.0 |
| material | Alloy | 0 | 3 |  |  |
| heat_treatment | Heat treatment | 0 | 4 |  |  |
| springback_deg | TARGET: Springback angle (deg) | 0 | 121 | 1.22 | 4.17 |