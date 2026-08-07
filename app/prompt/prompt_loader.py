from pathlib import Path


def load_prompt(name: str) -> str:
    """""Read the prompt template content by name."""

    # Anchor path on this file's location (not CWD) so the prompt resolves
    # no matter which directory the script is launched from.
    prompt_path = Path(__file__).parents[2] / "prompts" / f"{name}.prompt"
    return prompt_path.read_text(encoding="utf-8")
