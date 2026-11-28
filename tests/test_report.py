"""Step 10 · report.py: the saved PDF plan.  (not built yet: spec tests)"""
from __future__ import annotations

from types import SimpleNamespace

from conftest import not_built
from PIL import Image

from pruneguide import report


@not_built
def test_builds_a_pdf_file(tmp_path, tree_parts, apple_winter):
    result = SimpleNamespace(season=apple_winter, tree_parts=tree_parts, decisions=[], explanations=[],
                             plan_image=Image.new("RGB", tree_parts.image_size), messages=[])
    path = report.build_pdf(Image.new("RGB", tree_parts.image_size), result, tmp_path)
    assert path.exists() and path.read_bytes()[:4] == b"%PDF"
