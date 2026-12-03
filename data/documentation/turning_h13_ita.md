# CNC turning: roughness, forces and tool wear (AISI H13)

- Process: conventional_turning
- Category: A (real measured data)
- Source: https://www.kaggle.com/datasets/adorigueto/cnc-turning-roughness-forces-and-tool-wear
- Publisher: Competence Center in Manufacturing (CCM), Aeronautics Institute of Technology, via Kaggle
- Licence: CC BY-NC-SA 4.0 (non-commercial)

Finish turning of AISI H13 with measured force components and roughness at six positions per run.

## Files (raw, never modified)
- `Exp1.csv` 41,563 bytes, sha256 `8bf73b353a9e4f0c...`
- `Exp2.csv` 37,650 bytes, sha256 `7ce5fc7a3f1812ee...`

## Preprocessing
- Combined Exp1 and Exp2.
- Averaged the six roughness readings of each run so that one run is one row.
- Grouped splits by cutting condition (vc, f, ap, flank wear level) so replicates never straddle a split.

## Known limitations
- Single material and insert family.
- Finishing regime only (ap up to 0.8 mm).
- Licence forbids commercial use of models derived from it.

## Modelling table `turning_force`: 102 rows, 0 missing values, 0 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| cutting_speed_m_min | Cutting speed (m/min) | 0 | 3 | 310.0 | 390.0 |
| feed_mm_rev | Feed (mm/rev) | 0 | 5 | 0.07 | 0.13 |
| depth_of_cut_mm | Depth of cut (mm) | 0 | 3 | 0.25 | 0.8 |
| flank_wear_level | Flank wear level (mm) | 0 | 3 | 0.0 | 0.3 |
| chip_area_mm2 | Chip area f x ap (mm2) | 0 | 13 | 0.0175 | 0.104 |
| resultant_force_n | TARGET: Resultant cutting force (N) | 0 | 102 | 69.3379 | 384.2597 |

## Modelling table `turning_roughness`: 102 rows, 0 missing values, 0 duplicates

| Column | Meaning | Missing | Unique | Min | Max |
|---|---|---|---|---|---|
| cutting_speed_m_min | Cutting speed (m/min) | 0 | 3 | 310.0 | 390.0 |
| feed_mm_rev | Feed (mm/rev) | 0 | 5 | 0.07 | 0.13 |
| depth_of_cut_mm | Depth of cut (mm) | 0 | 3 | 0.25 | 0.8 |
| flank_wear_level | Flank wear level (mm) | 0 | 3 | 0.0 | 0.3 |
| ra_um | TARGET: Surface roughness Ra (um) | 0 | 101 | 0.152 | 1.7487 |