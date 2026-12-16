"""Keep the skill, example profile and generic tool defaults in sync."""

import json
import re
from pathlib import Path

from bundlewright.cli import DEFAULT_CONFIG

ROOT = Path(__file__).resolve().parent.parent
SKILL_MD = ROOT / "skills" / "bundlewright" / "SKILL.md"
EXAMPLE_JSON = ROOT / "skills" / "bundlewright" / "bundle.example.json"


def _skill_profile_json():
    text = SKILL_MD.read_text(encoding="utf-8")
    match = re.search(r"```json\n(.*?)\n```", text, flags=re.DOTALL)
    assert match, "SKILL.md must include a ```json profile example"
    return json.loads(match.group(1))


def test_example_profile_matches_skill_json():
    example = json.loads(EXAMPLE_JSON.read_text(encoding="utf-8"))
    assert _skill_profile_json() == example


def test_example_profile_keys_are_supported():
    example = json.loads(EXAMPLE_JSON.read_text(encoding="utf-8"))
    assert set(example) <= set(DEFAULT_CONFIG)


def test_skill_and_example_stay_generic():
    skill = SKILL_MD.read_text(encoding="utf-8").lower()
    example = EXAMPLE_JSON.read_text(encoding="utf-8").lower()
    forbidden = (
        "decrypt_talent",
        "decrypt",
        "chat-history-db",
        "spring_resume_save_url",
        "langsmith_api_key",
        "/api/v1/resume/",
    )
    for token in forbidden:
        assert token not in skill, f"project-specific token leaked into SKILL.md: {token}"
        assert token not in example, f"project-specific token leaked into bundle.example.json: {token}"
