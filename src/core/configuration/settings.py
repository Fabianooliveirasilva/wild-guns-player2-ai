"""User settings, saved as JSON. Invalid values fall back to the defaults."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "config" / "local.json"
COOPERATION = ("baixa", "normal", "alta")
DIFFICULTY = ("facil", "normal", "maxima")


@dataclass
class Settings:
    cooperation: str = "normal"  # how much Annie protects and follows Clint
    difficulty: str = "maxima"  # how fast Annie reacts to new targets
    nci_port: int = 55355  # RetroArch "Network Commands"
    pad_base_port: int = 55400  # RetroArch "Network RetroPad"


def load(path: Path = DEFAULT_PATH) -> tuple[Settings, list[str]]:
    """Return the settings and a message for every problem found."""
    settings, problems = Settings(), []
    if not path.exists():
        return settings, problems
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("not an object")
    except (OSError, ValueError) as error:
        return settings, [f"Arquivo de configuração ilegível, usando padrões ({error})"]
    choices = {"cooperation": COOPERATION, "difficulty": DIFFICULTY}
    for name, allowed in choices.items():
        value = data.get(name, getattr(settings, name))
        if value in allowed:
            setattr(settings, name, value)
        else:
            problems.append(f"Valor inválido para {name}: {value!r}")
    for name in ("nci_port", "pad_base_port"):
        value = data.get(name, getattr(settings, name))
        if isinstance(value, int) and 1024 <= value <= 65000:
            setattr(settings, name, value)
        else:
            problems.append(f"Porta inválida para {name}: {value!r}")
    return settings, problems


def save(settings: Settings, path: Path = DEFAULT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(settings), indent=2) + "\n", encoding="utf-8")
