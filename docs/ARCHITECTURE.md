# Architecture

    frontend/            React 18, TypeScript, Vite, Tailwind, GSAP, Framer Motion, Three.js, Recharts
    backend/app/
      processes/         equations.py (pure, unit-tested) and one ProcessDef per process
      services/          timing, estimating, ml_service, assistant, cad
      costing/ energy/   pure engines, no database access
      optimization/      SciPy differential evolution over the physics model
      reports/           PDF, Excel, CSV
      api/ core/ database/ models/ schemas/
    backend/migrations/  Alembic, applied on start
    ml/                  data_ingestion, training, explainability, models, model_registry (MLflow)
    data/                raw (never modified), processed, documentation, external/rejected

Estimate: validate inputs, process physics, batch timing, energy, cost, then model cross-check. Model output never feeds cost.

Training: group-separated train/validation/test split; preprocessing inside the pipeline; candidates screened and tuned by grouped cross-validation; test scored once; 90 % interval from out-of-fold residuals; SHAP.

Security: Argon2 hashes, signed tokens, roles viewer < engineer < admin enforced in the API, sign-in throttling per account (in memory, per server process), upload type, content and size checks, spreadsheet formula neutralisation, secrets only from the environment. The token is kept in browser local storage, so serve the app over HTTPS and only from a trusted origin.
