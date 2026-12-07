"""The committed env template must list every setting and must start the app with every key unset."""

from pathlib import Path

from kahiye.settings import Settings

TEMPLATE = Path(__file__).resolve().parents[2] / ".env.example"


def _names() -> set[str]:
    names = set()
    for line in TEMPLATE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            names.add(line.split("=", 1)[0].strip())
    return names


def test_template_lists_every_setting():
    fields = {name.upper() for name in Settings.model_fields}
    missing = fields - _names()
    assert not missing, f"add these to .env.example: {sorted(missing)}"


def test_template_values_count_as_not_set():
    s = Settings(_env_file=str(TEMPLATE))
    assert s.status() == {"sarvam": False, "llm": False, "bhashini": False, "twilio": False}
    assert s.llm_max_calls_per_call == 40
