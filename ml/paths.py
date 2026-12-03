from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
DOCS = ROOT / "data" / "documentation"
MODELS = ROOT / "ml" / "models"
REGISTRY = ROOT / "ml" / "model_registry"
