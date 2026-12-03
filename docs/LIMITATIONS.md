# Limitations

- Nothing has been validated on a production line. Treat every figure as an engineering estimate.
- Material prices, machine rates, machine limits and tariffs are editable starting assumptions. Supplied machines are generic templates.
- Force coefficients, Taylor constants and thermal properties are typical handbook values.
- Cycle times omit axis acceleration and corner slow-down. Cure, mixing and packing times are inputs.
- Several models are weak and labelled so: CNC stage duration, turning roughness, milling spindle power, injection energy, extrusion molecular weight.
- The milling source data appears resampled by its publisher. A random split scored test R2 0.926; keeping similar rows together gives 0.246. The second figure is the one reported.
- Welding arc time and injection cycle time are near-deterministic; their high scores show little skill. Hydraulic power was learned on a test rig, not a forming press.
- Small datasets: several test sets have 12 to 22 records. Intervals are wide and shown.
- Drilling, compression moulding, and mixing have no model: no suitable open data was found, and none was synthesised.
- The optimiser varies only parameters that leave the part unchanged. Surface integrity, distortion and mould price are not modelled.
- The assistant recognises a fixed set of questions. No language model is used.
- Drift monitoring needs production measurements, which do not exist yet. STEP volumes come from a triangulated surface.
