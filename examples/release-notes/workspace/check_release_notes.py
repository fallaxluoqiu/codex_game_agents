from pathlib import Path

notes = Path("RELEASE_NOTES.md")
assert notes.exists(), "RELEASE_NOTES.md is required"

content = notes.read_text(encoding="utf-8")
for heading in ["## Added", "## Fixed", "## Maintenance"]:
    assert heading in content

for phrase in [
    "scenario pack validation",
    "report serialization",
    "dependency metadata",
]:
    assert phrase in content
