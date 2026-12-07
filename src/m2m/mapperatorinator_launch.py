"""Run Mapperatorinator's `inference.py` with one upstream fix (track C, e2e_reference).

Executed by `shared/envs/mapperatorinator/bin/python` with the Mapperatorinator repository as
the working directory, never imported by the core package:

    python .../m2m/mapperatorinator_launch.py audio_path=... output_path=... (Hydra overrides)

The fix: at commit d31a634, `resolve_model_checkpoint_path` returns `(path, None)` for a local
model directory that has a `gamemode=N` subfolder (osuT5/osuT5/utils/model_utils.py, line
283), and transformers 4.57.3 (the version the repository pins) fails on `subfolder=None`
with "expected str ... not NoneType". On the Hugging Face hub path the repository normally
uses, the subfolder is a string. The wrapper turns None into "", which is what the
function returns on every other branch. Nothing else differs from `python inference.py`.
"""

import os
import runpy
import sys


def _patch() -> None:
    import osuT5.osuT5.utils as utils
    from osuT5.osuT5.utils import model_utils

    original = model_utils.resolve_model_checkpoint_path

    def resolve(*args, **kwargs):
        path, subfolder = original(*args, **kwargs)
        return path, "" if subfolder is None else subfolder

    model_utils.resolve_model_checkpoint_path = resolve
    utils.resolve_model_checkpoint_path = resolve


if __name__ == "__main__":
    # As if `python inference.py` were run from the repository: its directory first on the
    # path, and not this file's (which holds the core package's modules).
    sys.path[0] = os.getcwd()
    _patch()
    sys.argv = ["inference.py", *sys.argv[1:]]
    runpy.run_path("inference.py", run_name="__main__")
