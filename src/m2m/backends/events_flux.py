"""Trivial event backends: spectral-flux onsets, oracle."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from m2m import dsp
from m2m.audio import read_pcm16
from m2m.stages import BackendInfo, EventsBackend, StageInputs, register


@register
class FluxOnsets(EventsBackend):
    """Generic onsets from a SuperFlux-style spectral flux at about 200 frames per second.

    Runs on the mixture, and on every stem with energy when `on` includes "stems". Each
    event is class "onset"; strength is the peak height relative to the signal's highest
    peak, confidence its prominence relative to the envelope's 99th percentile.
    """

    key = "flux"
    info = BackendInfo(
        name="spectral-flux onsets",
        version="0.1.0",
        role="generic onsets",
        license="MIT",
        license_class="permissive",
        measures_time=True,
    )
    defaults = {
        "on": ["mix"],
        "hop_ms": 5.0,
        "n_fft": 2048,
        "min_distance_ms": 30.0,
        "mean_radius_ms": 100.0,
        "rel_threshold": 0.05,
    }

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        p = self.params
        sr = inp.audio.sample_rate
        hop = max(1, round(sr * p["hop_ms"] / 1000.0))
        signals: list[tuple[str, np.ndarray]] = []
        if "mix" in p["on"]:
            signals.append(("mix", inp.audio.mono()))
        if "stems" in p["on"]:
            for name, path in sorted(inp.stems.items()):
                pcm, _ = read_pcm16(path)
                signals.append((name, pcm.astype(np.float64).mean(axis=1) / 32768.0))

        out = []
        for stem, x in signals:
            env = dsp.spectral_flux(x, p["n_fft"], hop)
            peaks = dsp.pick_peaks(
                env,
                min_distance=max(1, round(p["min_distance_ms"] * sr / 1000 / hop)),
                mean_radius=max(1, round(p["mean_radius_ms"] * sr / 1000 / hop)),
                rel_threshold=p["rel_threshold"],
            )
            if not peaks:
                continue
            top = max(pk.height for pk in peaks)
            scale = float(np.percentile(env.values, 99)) or top
            for pk in peaks:
                out.append(
                    {
                        "sample": int(round(float(env.sample_of(pk.frame)))),
                        "stem": stem,
                        "class": "onset",
                        "strength": pk.height / top,
                        "confidence": min(1.0, pk.prominence / scale),
                        "timing_confidence": 0.3,
                    }
                )
        return out


@register
class OracleEvents(EventsBackend):
    """The ground-truth events of a Tier A case, kept at their exact times (no refinement)."""

    key = "oracle"
    uses_truth = True
    info = BackendInfo(
        name="ground truth events",
        version="0.1.0",
        role="events (oracle)",
        license="MIT",
        license_class="permissive",
    )

    def detect(self, inp: StageInputs, out_dir: Path) -> list[dict]:
        if inp.truth is None:
            raise ValueError("events.oracle needs ground truth (--truth)")
        out = []
        for e in inp.truth["events"]:
            c = {
                "sample": e["sample"],
                "stem": e["stem"],
                "class": e["class"],
                "strength": e["strength"],
                "confidence": 1.0,
                "timing_confidence": 1.0,
                "refine": False,
            }
            for k in ("pitch_midi", "duration_samples"):
                if k in e:
                    c[k] = e[k]
            out.append(c)
        return out
