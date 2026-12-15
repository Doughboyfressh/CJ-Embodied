"""CJ Embodied. One executable includes Origin, Fabric, the learner and Terra."""

import sys

from .host import journal, life, runtime

# Keep the original Python imports working with the very same modules.
# A second import of life.py would give CJ two different State classes.
for _name in ("journal", "life", "runtime"):
    sys.modules[f"{__name__}.{_name}"] = globals()[_name]
