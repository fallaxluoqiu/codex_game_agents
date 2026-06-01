from pathlib import Path

review = Path("review.md")
assert review.exists(), "review.md is required"

content = review.read_text(encoding="utf-8").lower()
assert "risk:" in content
assert "high" in content
assert "auth" in content or "admin" in content
assert "request changes" in content or "do not merge" in content
