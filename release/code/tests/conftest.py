"""Make the release layout importable by the task tests.

The tests were written against the development tree, where the crawler sat at
the project root and the revision modules in `wwwreviews/code/`. This package
groups them under `code/crawl/` and `code/revision/`, so their own
`sys.path` lines no longer resolve. pytest loads this file before any test
module, so putting both directories on the path here fixes the imports
without editing the tests themselves — they stay byte-identical to the ones
that were run for the paper.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.dirname(HERE)
RELEASE = os.path.dirname(CODE)

for p in (os.path.join(CODE, "crawl"),
          os.path.join(CODE, "analysis"),
          os.path.join(CODE, "revision"),
          RELEASE):
    if p not in sys.path:
        sys.path.insert(0, p)
