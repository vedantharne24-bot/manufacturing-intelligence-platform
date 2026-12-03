# Model results

Generated from `ml/models/*.json`. R2 is the coefficient of determination on unseen data, with a 95 % bootstrap interval. Baseline is the RMSE of always predicting the training mean.

| Model | Algorithm | Train/val/test | Test R2 | Test RMSE | Baseline RMSE | Status |
|---|---|---|---|---|---|---|
| bending_springback | Ridge Regression | 132/42/42 | 0.604 (0.32 to 0.76) | 0.4476 deg | 0.7568 | moderate |
| cnc_spindle_power | Ridge Regression | 48/18/18 | 0.981 (0.95 to 0.99) | 0.003356 kW | 0.03457 | small_sample |
| cnc_stage_duration | Support Vector Regression | 48/18/18 | 0.037 (-0.89 to 0.40) | 7.542 s | 7.835 | weak |
| extrusion_mw | Support Vector Regression | 20/7/41 | -1.968 (-4.19 to -1.02) | 12.56 kDa | 18.49 | weak |
| grinding_spindle_torque | Gradient Boosting | 102/28/30 | 0.687 (0.10 to 0.90) | 1.31 N.m | 2.397 | moderate |
| hydraulic_motor_power | Support Vector Regression | 1434/253/518 | 0.988 (0.99 to 0.99) | 7.585 W | 70.88 | proxy_domain |
| injection_cycle | Ridge Regression | 640/160/200 | 1.000 (1.00 to 1.00) | 1.36e-06 s | 1.059 | near_deterministic |
| injection_energy | Gradient Boosting | 432/108/135 | 0.325 (0.17 to 0.45) | 8.053 Wh | 9.903 | weak |
| injection_weight | Gradient Boosting | 472/119/148 | 0.958 (0.94 to 0.97) | 0.05123 g | 0.2491 | validated_holdout |
| milling_spindle_power | Extra Trees | 2992/1293/914 | 0.246 (0.21 to 0.30) | 2.061 kW | 2.436 | weak |
| turning_force | Gradient Boosting | 64/16/22 | 0.974 (0.94 to 0.99) | 13.93 N | 88.13 | small_sample |
| turning_roughness | Random Forest | 64/16/22 | -0.464 (-2.50 to 0.50) | 0.2409 um | 0.2453 | weak |
| turning_tool_wear | Ridge Regression | 33/9/12 | 0.828 (0.63 to 0.91) | 0.008136 mm | 0.02305 | small_sample |
| welding_arc_time | Gradient Boosting | 96/24/30 | 0.998 (1.00 to 1.00) | 0.221 s | 4.874 | near_deterministic |

Processes without a model because no suitable open data was found: drilling, compression moulding, mixing and blending.
