import json
from pathlib import Path
from typing import Any

DEFAULT_CONFIG_PATH = Path(__file__).parents[2] / 'configs' / 'experiments.json'


def load_experiment_config(path: Path | str | None = None) -> dict[str, Any]:
    config_path = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    with config_path.open(encoding='utf-8') as handle:
        return json.load(handle)
