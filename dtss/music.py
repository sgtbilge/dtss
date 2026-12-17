"""Dartmouth Digital Synthesizer (DDS) & Bregman Electronic Music Studio.

NOTE: This module (synthesis engine, KLANG/SING/WIND patches, SCRIPT parser,
and BUILTIN_STUDIES) is a modern clean-room Python emulation based on published
historical descriptions of the DDS and Synclavier. It is NOT a preserved
historical Dartmouth, Bregman Studio, or New England Digital artifact or score.

Zero-dependency pure-Python 3 emulation of the 1973-1979 Dartmouth Digital
Synthesizer (Jon Appleton, Sydney A. Alonso, and Cameron Jones — direct
forerunner of the New England Digital Synclavier), featuring:
- KLANG (2-operator FM synthesis), SING (16-partial additive synthesis), and
  WIND (soft-attack FM + breath modulation) algorithms
- Cameron Jones's alphanumeric SCRIPT score notation (paired PITCH/RHYTHM lines,
  Appleton microtonal cent offsets e.g. C4+25C, multi-voice polyphony)
- Teletype ASCII oscilloscope (WAVE) and spectral bar chart (SPECTRUM)
- Pure-Python 16-bit PCM WAV rendering (RENDER) and interactive playback (PLAY)
"""

from __future__ import annotations

import array
import copy
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dtss.fs import DTSSFile, DTSSFileSystem, UserAccount, validate_filename
from dtss.tty import DTSSInterrupt, Terminal

NOTE_SEMITONES: Dict[str, int] = {
    "C": 0, "C#": 1, "DB": 1,
    "D": 2, "D#": 3, "EB": 3,
    "E": 4, "FB": 4, "E#": 5,
    "F": 5, "F#": 6, "GB": 6,
    "G": 7, "G#": 8, "AB": 8,
    "A": 9, "A#": 10, "BB": 10,
    "B": 11, "CB": 11, "B#": 0,
}

NOTE_RE = re.compile(
    r"^([A-G](?:#|B)?)(-?\d)(?:([+-]\d+(?:\.\d+)?)C)?$",
    re.IGNORECASE,
)
HZ_RE = re.compile(r"^(\d+(?:\.\d+)?)HZ$", re.IGNORECASE)
LINE_NUM_RE = re.compile(r"^\s*(\d{1,5})(?:\s(.*)|)$")


@dataclass
class TimbrePatch:
    """Dartmouth Digital Synthesizer timbre parameters."""

    name: str
    algorithm: str = "KLANG"  # KLANG (FM), SING (additive), WIND (FM+breath)
    carrier_ratio: float = 1.0
    mod_ratio: float = 2.0
    fm_index: float = 2.2
    partials: List[float] = field(
        default_factory=lambda: [1.0, 0.5, 0.25, 0.15, 0.08] + [0.0] * 11
    )
    attack: float = 0.02
    decay: float = 0.12
    sustain: float = 0.72
    release: float = 0.08
    vib_rate: float = 4.5
    vib_depth: float = 0.004


TIMBRE_PRESETS: Dict[str, TimbrePatch] = {
    "KLANG": TimbrePatch(
        name="KLANG",
        algorithm="KLANG",
        carrier_ratio=1.0,
        mod_ratio=2.0,
        fm_index=2.4,
        attack=0.015,
        decay=0.14,
        sustain=0.68,
        release=0.09,
        vib_rate=4.5,
        vib_depth=0.004,
    ),
    "SING": TimbrePatch(
        name="SING",
        algorithm="SING",
        partials=[1.0, 0.65, 0.42, 0.28, 0.18, 0.12, 0.08, 0.04] + [0.0] * 8,
        attack=0.05,
        decay=0.10,
        sustain=0.80,
        release=0.12,
        vib_rate=5.2,
        vib_depth=0.006,
    ),
    "WIND": TimbrePatch(
        name="WIND",
        algorithm="WIND",
        carrier_ratio=1.0,
        mod_ratio=1.0,
        fm_index=1.1,
        attack=0.09,
        decay=0.12,
        sustain=0.78,
        release=0.14,
        vib_rate=4.0,
        vib_depth=0.005,
    ),
    "BELL": TimbrePatch(
        name="BELL",
        algorithm="KLANG",
        carrier_ratio=1.0,
        mod_ratio=1.414,
        fm_index=4.8,
        attack=0.004,
        decay=0.45,
        sustain=0.20,
        release=0.35,
        vib_rate=0.0,
        vib_depth=0.0,
    ),
    "BRASS": TimbrePatch(
        name="BRASS",
        algorithm="KLANG",
        carrier_ratio=1.0,
        mod_ratio=1.0,
        fm_index=3.2,
        attack=0.045,
        decay=0.10,
        sustain=0.76,
        release=0.08,
        vib_rate=4.8,
        vib_depth=0.003,
    ),
    "ORGAN": TimbrePatch(
        name="ORGAN",
        algorithm="SING",
        partials=[1.0, 0.85, 0.70, 0.55, 0.0, 0.45, 0.0, 0.30] + [0.0] * 8,
        attack=0.01,
        decay=0.02,
        sustain=0.95,
        release=0.04,
        vib_rate=0.0,
        vib_depth=0.0,
    ),
    "CHIME": TimbrePatch(
        name="CHIME",
        algorithm="KLANG",
        carrier_ratio=1.0,
        mod_ratio=3.5,
        fm_index=3.6,
        attack=0.003,
        decay=0.38,
        sustain=0.15,
        release=0.30,
        vib_rate=2.5,
        vib_depth=0.002,
    ),
    "SYNCLAV": TimbrePatch(
        name="SYNCLAV",
        algorithm="KLANG",
        carrier_ratio=1.0,
        mod_ratio=3.0,
        fm_index=2.8,
        attack=0.012,
        decay=0.18,
        sustain=0.62,
        release=0.15,
        vib_rate=5.0,
        vib_depth=0.005,
    ),
}


@dataclass
class ScriptEvent:
    voice: int
    pitch_token: str
    freq_hz: float  # 0.0 for rest
    rhythm_token: str
    duration_sec: float
    timbre: TimbrePatch


@dataclass
class ScriptScore:
    title: str = "UNTITLED DDS STUDY"
    composer: str = "BREGMAN STUDIO USER"
    tempo: float = 120.0
    events: List[ScriptEvent] = field(default_factory=list)
    raw_lines: List[str] = field(default_factory=list)


def parse_pitch_hz(token: str) -> float:
    """Convert SCRIPT pitch token (C4, F#4, BB3, C4+25C, 440HZ, R) to Hz."""
    tok = token.strip().upper()
    if tok in ("R", "REST", "-"):
        return 0.0

    m_hz = HZ_RE.match(tok)
    if m_hz:
        return float(m_hz.group(1))

    m = NOTE_RE.match(tok)
    if not m:
        raise ValueError(f"invalid SCRIPT pitch '{token}'")
    note_name = m.group(1).upper()
    octave = int(m.group(2))
    cents = float(m.group(3)) if m.group(3) else 0.0
    if note_name not in NOTE_SEMITONES:
        raise ValueError(f"unknown note '{note_name}'")
    midi = 12 * (octave + 1) + NOTE_SEMITONES[note_name]
    if note_name == "B#" and octave >= 0:
        midi += 12
    elif note_name == "CB":
        midi -= 12
    return 440.0 * (2.0 ** ((midi - 69 + cents / 100.0) / 12.0))


def parse_rhythm_beats(token: str) -> float:
    """Convert SCRIPT rhythm token (1, 2, 4, 8, 16, 32, optional '.') to quarter beats."""
    tok = token.strip().upper()
    dotted = False
    if tok.endswith("."):
        dotted = True
        tok = tok[:-1]
    if not tok:
        raise ValueError(f"invalid SCRIPT rhythm '{token}'")
    try:
        denom = float(tok)
    except ValueError as exc:
        raise ValueError(f"invalid SCRIPT rhythm '{token}'") from exc
    if denom <= 0:
        raise ValueError(f"rhythm value must be > 0, got '{token}'")
    beats = 4.0 / denom
    if dotted:
        beats *= 1.5
    return beats


def _strip_script_comments(text: str) -> str:
    # Strip /* ... */ comments
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    return text


def _apply_patch_param(patch: TimbrePatch, param: str, val_tokens: List[str]) -> None:
    p = param.upper()
    if not val_tokens:
        raise ValueError(f"SET {p} requires a value")
    if p == "ALGORITHM":
        alg = val_tokens[0].upper()
        if alg not in ("KLANG", "SING", "WIND"):
            raise ValueError(f"unknown DDS algorithm '{alg}' (use KLANG, SING, WIND)")
        patch.algorithm = alg
        return
    if p == "PARTIAL":
        if len(val_tokens) < 2:
            raise ValueError("SET PARTIAL requires <index 1..16> <amplitude>")
        idx = int(val_tokens[0]) - 1
        amp = float(val_tokens[1])
        if idx < 0 or idx >= 16:
            raise ValueError("PARTIAL index must be 1..16")
        patch.partials[idx] = max(0.0, amp)
        return
    val = float(val_tokens[0])
    mapping = {
        "CARRIER_RATIO": "carrier_ratio",
        "CARRIER": "carrier_ratio",
        "MOD_RATIO": "mod_ratio",
        "MOD": "mod_ratio",
        "FM_INDEX": "fm_index",
        "INDEX": "fm_index",
        "ATTACK": "attack",
        "DECAY": "decay",
        "SUSTAIN": "sustain",
        "RELEASE": "release",
        "VIB_RATE": "vib_rate",
        "VIB_DEPTH": "vib_depth",
    }
    if p not in mapping:
        raise ValueError(f"unknown timbre parameter '{param}'")
    setattr(patch, mapping[p], val)


def parse_script_score(text: str) -> ScriptScore:
    """Compile Cameron Jones's alphanumeric SCRIPT score text into a ScriptScore."""
    cleaned = _strip_script_comments(text)
    raw_lines = cleaned.splitlines()
    non_empty = [ln for ln in raw_lines if ln.strip()]
    all_numbered = bool(non_empty) and all(LINE_NUM_RE.match(ln) for ln in non_empty)

    score = ScriptScore(raw_lines=raw_lines)
    current_voice = 1
    voice_patches: Dict[int, TimbrePatch] = {1: copy.deepcopy(TIMBRE_PRESETS["KLANG"])}
    pending_pitches: Dict[int, List[Tuple[str, TimbrePatch]]] = {}
    pending_rhythms: Dict[int, List[str]] = {}

    def flush_voice(v: int) -> None:
        p_list = pending_pitches.get(v, [])
        r_list = pending_rhythms.get(v, [])
        if not p_list:
            pending_rhythms[v] = []
            return
        beat_sec = 60.0 / max(20.0, score.tempo)
        for idx, (ptok, patch) in enumerate(p_list):
            rtok = r_list[idx] if idx < len(r_list) else (r_list[-1] if r_list else "4")
            freq = parse_pitch_hz(ptok)
            dur = parse_rhythm_beats(rtok) * beat_sec
            score.events.append(
                ScriptEvent(
                    voice=v,
                    pitch_token=ptok.upper(),
                    freq_hz=freq,
                    rhythm_token=rtok.upper(),
                    duration_sec=dur,
                    timbre=copy.deepcopy(patch),
                )
            )
        pending_pitches[v] = []
        pending_rhythms[v] = []

    for raw in raw_lines:
        ln = raw
        if all_numbered:
            m = LINE_NUM_RE.match(raw)
            if m:
                ln = m.group(2) if m.group(2) is not None else ""
        ln = ln.split(";")[0].split("!")[0].strip()
        if not ln or ln.startswith("*"):
            continue

        # Support PITCH: ... and RHYTHM: ...
        upper = ln.upper()
        if upper.startswith("TITLE"):
            rest = ln[5:].lstrip(" :").strip()
            if rest:
                score.title = rest.strip('"').strip("'")
            continue
        if upper.startswith("COMPOSER"):
            rest = ln[8:].lstrip(" :").strip()
            if rest:
                score.composer = rest.strip('"').strip("'")
            continue
        if upper.startswith("TEMPO"):
            rest = ln[5:].lstrip(" :").strip()
            score.tempo = max(20.0, min(400.0, float(rest.split()[0])))
            continue
        if upper.startswith("VOICE"):
            flush_voice(current_voice)
            rest = ln[5:].lstrip(" :").strip()
            current_voice = max(1, int(rest.split()[0]))
            if current_voice not in voice_patches:
                voice_patches[current_voice] = copy.deepcopy(TIMBRE_PRESETS["KLANG"])
            continue
        if upper.startswith("TIMBRE"):
            rest = ln[6:].lstrip(" :").strip().upper()
            preset_name = rest.split()[0]
            if preset_name not in TIMBRE_PRESETS:
                raise ValueError(
                    f"unknown timbre '{preset_name}'; available: {', '.join(sorted(TIMBRE_PRESETS))}"
                )
            voice_patches[current_voice] = copy.deepcopy(TIMBRE_PRESETS[preset_name])
            continue
        if upper.startswith("SET"):
            parts = ln[3:].lstrip(" :").split()
            if not parts:
                continue
            if parts[0].upper() == "TEMPO" and len(parts) >= 2:
                score.tempo = max(20.0, min(400.0, float(parts[1])))
            else:
                _apply_patch_param(voice_patches[current_voice], parts[0], parts[1:])
            continue
        if upper.startswith("PITCH"):
            rest = ln[5:].lstrip(" :").strip()
            toks = [t for t in re.split(r"[\s,]+", rest) if t]
            patch = voice_patches.setdefault(current_voice, copy.deepcopy(TIMBRE_PRESETS["KLANG"]))
            buf = pending_pitches.setdefault(current_voice, [])
            for t in toks:
                _ = parse_pitch_hz(t)
                buf.append((t, copy.deepcopy(patch)))
            if pending_rhythms.get(current_voice):
                flush_voice(current_voice)
            continue
        if upper.startswith("RHYTHM"):
            rest = ln[6:].lstrip(" :").strip()
            toks = [t for t in re.split(r"[\s,]+", rest) if t]
            buf = pending_rhythms.setdefault(current_voice, [])
            for t in toks:
                _ = parse_rhythm_beats(t)
                buf.append(t)
            if pending_pitches.get(current_voice):
                flush_voice(current_voice)
            continue

        raise ValueError(f"unrecognized SCRIPT directive '{ln}'")

    for v in list(pending_pitches.keys()):
        flush_voice(v)

    return score


BUILTIN_STUDIES: Dict[str, str] = {
    "SYDSING": """* Bregman Studio / DDS Etude inspired by Jon Appleton's
* "The Sydsing Camklang" (1976) — microtonal two-voice FM & additive study
* NOTE: Clean-room reconstruction (not a preserved historical artifact).
TITLE SYDSING STUDY (BREGMAN STUDIO 1976)
COMPOSER BREGMAN STUDIO / AFTER JON APPLETON
TEMPO 116
VOICE 1
TIMBRE KLANG
PITCH:  C4    D4+20C E4-14C G4     A4+25C G4     E4-14C C4
RHYTHM: 8     8      8      4      8      8      4      2
VOICE 2
TIMBRE SING
PITCH:  C3    R      G3     C3     F3+12C R      G3     C3
RHYTHM: 4     8      8      4      4      8      8      2
""",
    "FANFARE": """* Dartmouth Digital Synthesizer Brass & Synclav Fanfare
* NOTE: Clean-room reconstruction (not a preserved historical artifact).
TITLE DARTMOUTH SYNCLAV FANFARE
COMPOSER BREGMAN ELECTRONIC MUSIC STUDIO
TEMPO 132
VOICE 1
TIMBRE BRASS
PITCH:  C4    G4    C5    E5    D5    C5    G4    C5
RHYTHM: 8     8     4     4.    8     4     4     2
VOICE 2
TIMBRE SYNCLAV
PITCH:  C3    E3    G3    C4    G3    E3    D3    C3
RHYTHM: 4     4     4     4     4     4     4     2
""",
    "BELLS": """* Inharmonic FM Bell Synthesis Study (ratio 1 : 1.414)
* NOTE: Clean-room reconstruction (not a preserved historical artifact).
TITLE DDS INHARMONIC FM BELLS
COMPOSER BREGMAN STUDIO / ALONSO & JONES
TEMPO 92
VOICE 1
TIMBRE BELL
PITCH:  E5    B4    G#4   E4    B4    E5
RHYTHM: 4     4     4     2     4     2
VOICE 2
TIMBRE CHIME
PITCH:  E3    R     B3    E3    R     E3
RHYTHM: 2     4     4     2     4     2
""",
    "MICRO": """* Appleton Microtonal Klang Scale (Quarter-Tone & Just Inflections)
* NOTE: Clean-room reconstruction (not a preserved historical artifact).
TITLE MICROTONAL KLANG ETUDE
COMPOSER BREGMAN ELECTRONIC MUSIC STUDIO
TEMPO 108
VOICE 1
TIMBRE KLANG
PITCH:  A4    A4+25C A4+50C B4-14C C#5-14C D5+10C E5     A5
RHYTHM: 8     8      8      8      8       8      4      2
""",
    "HARMONIC": """* Cameron Jones SING Additive Partial Timbre Sweep
* NOTE: Clean-room reconstruction (not a preserved historical artifact).
TITLE SING ADDITIVE HARMONIC STUDY
COMPOSER BREGMAN STUDIO / CAMERON JONES
TEMPO 120
VOICE 1
TIMBRE SING
PITCH:  C4    E4    G4    C5
RHYTHM: 4     4     4     4
TIMBRE ORGAN
PITCH:  B4    G4    E4    C4
RHYTHM: 4     4     4     2
""",
    "NOCTURNE": """* Hanover Nocturne — 1-minute, 4-voice DDS microtonal & timbre-morphing study
* NOTE: Clean-room reconstruction (not a preserved historical artifact).
TITLE HANOVER NOCTURNE (4-VOICE DDS STUDY)
COMPOSER BREGMAN ELECTRONIC MUSIC STUDIO
TEMPO 108

VOICE 1
TIMBRE WIND
SET FM_INDEX 1.4
* Section A: Twilight Mist (32 beats)
PITCH:  R     G4+2C A4-16C B4-14C D5+2C
RHYTHM: 2     2     4      4      2
PITCH:  F#5-14C E5  D5+2C B4-14C A4-16C
RHYTHM: 2.      4   4.    8      2
PITCH:  E4-14C G4+2C B4-14C D5+2C C#5+10C
RHYTHM: 2      2     4.     8     2
PITCH:  B4-14C A4-16C G4+2C E4-14C R
RHYTHM: 4      4      2     2      2
* Section B: Clockwork Canon (32 beats)
TIMBRE KLANG
SET FM_INDEX 3.1
SET MOD_RATIO 2.0
PITCH:  G4    B4-14C D5    G5    F#5-14C D5    B4-14C G4    B4-14C D5
RHYTHM: 8     8      8     8     8       8     4      4     4      2
PITCH:  E4-14C G4    B4-14C E5   D5+2C   B4-14C A4-16C G4   F#4-14C D4
RHYTHM: 8      8     8      8    8       8      4      4    4       2
PITCH:  C4    E4-14C G4    C5    B4-14C  G4    A4+25C E4    G4     B4-14C
RHYTHM: 8     8      8     8     8       8     4      4     4      2
PITCH:  D5    C#5+20C D5   E5    F#5-14C D5    A4-16C R
RHYTHM: 8     8       8    8     4       4     2      2
* Section C: Microtonal Bell Prism (24 beats)
TIMBRE BELL
SET FM_INDEX 4.6
SET MOD_RATIO 1.414
PITCH:  E5    E5+25C F#5   G5+2C G5+50C  A5-14C B5+2C
RHYTHM: 4     4      4     4     4       4      2
PITCH:  C6    B5+2C  A5+25C G5+2C F#5-14C E5+31C D5+2C
RHYTHM: 4     4      4      4     4       4      2
PITCH:  E5    D5+2C  C5    B4+25C A4-16C G4+2C
RHYTHM: 4     4      4     4      2      2
* Section D: Radiant Chorale & Coda (24 beats)
TIMBRE SYNCLAV
SET FM_INDEX 2.5
PITCH:  G4+2C B4-14C D5+2C F#5-14C E5    D5+2C B4-14C A4-16C G4+2C
RHYTHM: 2     2      2     2       2     4     4      2      2
TIMBRE WIND
SET FM_INDEX 1.1
PITCH:  D5+2C B4-14C G4+2C
RHYTHM: 2     2      1

VOICE 2
TIMBRE SING
PITCH:  R     G3    D4+2C B3-14C G3    E3    B3-14C G3    D3+2C A3-16C F#3-14C
RHYTHM: 1     1     2     2      1     2     2      1     2     2      1
TIMBRE SYNCLAV
SET FM_INDEX 2.6
PITCH:  R     G4    B4-14C D5+2C A4-16C F#4-14C D4+2C R
RHYTHM: 1     2     4      4     2      4       4     1
PITCH:  E4-14C G4   B4-14C C4    E4-14C G4     F#4-14C D4+2C
RHYTHM: 2      4    4      2     4      4      1       1
TIMBRE WIND
PITCH:  G4+2C B4-14C G4+25C F#4-14C E4-14C D4+31C C4   B3-14C
RHYTHM: 2     2      2      2       1      1      1    1
TIMBRE SING
PITCH:  B3-14C D4+2C G4+2C C4    B3-14C D4+2C B3-14C
RHYTHM: 2      2     1     2     2      1     1
PITCH:  D4+2C B3-14C
RHYTHM: 2     2

VOICE 3
TIMBRE BELL
PITCH:  R     D6+2C R     B5-14C R     F#5-14C R     E5-14C R     A5-16C
RHYTHM: 1     2     2     1      1     2       2     1      1     1
TIMBRE CHIME
PITCH:  G5    D5+2C B4-14C E5    B4-14C G4   C5    G4    E4    A4-16C F#4-14C D4
RHYTHM: 4.    4.    4      4.    4.     4    4.    4.    4     4.     4.      4
PITCH:  B5-14C G5   D5+2C  E5    B4-14C G4   A5-16C E5   C5    D5     F#5-14C A5
RHYTHM: 4.     4.   4      4.    4.     4    4.     4.   4     4.     4.      4
TIMBRE KLANG
SET MOD_RATIO 3.0
SET FM_INDEX 3.6
PITCH:  E5    B4-14C G4    G5+25C D5   B4-14C A5-16C E5  C5
RHYTHM: 4.    4.     4     4.     4.   4      4.     4.  4
PITCH:  B5+2C F#5-14C D5   G5+50C D5   B4    F#5   A5+25C D5
RHYTHM: 4.    4.      4    4.     4.   4     4.    4.     4
TIMBRE BELL
PITCH:  R     G5+2C D5+2C B4-14C E5    R     D5+2C G4+2C
RHYTHM: 1     2     2     1      2     2     1     1

VOICE 4
TIMBRE ORGAN
PITCH:  G2    G2    E2-14C C2    D2    D2    G2    D2+2C
RHYTHM: 1     1     1      1     1     1     1     1
TIMBRE BRASS
SET FM_INDEX 2.2
PITCH:  G2    D3+2C G2    B2-14C E2-14C B2-14C E2-14C G2
RHYTHM: 2     2     2     2      2      2      2      2
PITCH:  C2    G2    C2    E2-14C D2     A2-16C D2     D2
RHYTHM: 2     2     2     2      2      2      2      2
TIMBRE SING
PITCH:  E2-14C G2+2C A2-16C B2-14C C3  D3+2C
RHYTHM: 1      1     1      1      1   1
TIMBRE ORGAN
PITCH:  G2    E2-14C C2    D2
RHYTHM: 1     1      1     1
TIMBRE SING
PITCH:  G2    G2
RHYTHM: 1     1
""",
}


# ----------------------------------------------------------------------
# Pure-Python Audio Synthesis & WAV Export
# ----------------------------------------------------------------------

def _sample_patch(patch: TimbrePatch, freq_hz: float, t: float, total_dur: float) -> float:
    """Compute one normalized audio sample for a TimbrePatch at time t."""
    if freq_hz <= 0.0 or t < 0.0 or t > total_dur:
        return 0.0

    # ADSR envelope
    a = max(0.001, patch.attack)
    d = max(0.001, patch.decay)
    r = max(0.001, patch.release)
    sustain_end = max(a + d, total_dur - r)

    if t < a:
        env = t / a
    elif t < a + d:
        env = 1.0 - (1.0 - patch.sustain) * ((t - a) / d)
    elif t < sustain_end:
        env = patch.sustain
    else:
        rem = max(0.0, total_dur - t)
        env = patch.sustain * (rem / max(0.001, total_dur - sustain_end))
    env = max(0.0, min(1.0, env))

    vib = 1.0 + patch.vib_depth * math.sin(2.0 * math.pi * patch.vib_rate * t)
    f = freq_hz * vib

    if patch.algorithm == "SING":
        # 16-partial additive synthesis
        val = 0.0
        norm = 0.0
        for k, amp in enumerate(patch.partials, 1):
            if amp > 0.0:
                val += amp * math.sin(2.0 * math.pi * (f * k) * t)
                norm += amp
        return (val / norm if norm > 0.0 else 0.0) * env

    # KLANG or WIND: 2-operator FM synthesis
    fc = f * patch.carrier_ratio
    fm = f * patch.mod_ratio
    dyn_index = patch.fm_index * (0.4 + 0.6 * env)
    mod = dyn_index * math.sin(2.0 * math.pi * fm * t)
    if patch.algorithm == "WIND":
        # Deterministic airy breath modulation
        breath = 0.06 * math.sin(2.0 * math.pi * 173.0 * t) * math.sin(2.0 * math.pi * 311.0 * t)
        mod += breath
    return math.sin(2.0 * math.pi * fc * t + mod) * env


def synthesize_score(
    score: ScriptScore,
    sample_rate: int = 22050,
) -> Tuple[List[float], Dict[str, Any]]:
    """Render a ScriptScore to normalized mono float samples [-1.0, 1.0]."""
    if not score.events:
        return [], {
            "duration_sec": 0.0,
            "num_samples": 0,
            "sample_rate": sample_rate,
            "voices": 0,
            "events": 0,
            "peak": 0.0,
        }

    # Compute start times per voice
    voice_cursors: Dict[int, float] = {}
    scheduled: List[Tuple[float, ScriptEvent]] = []
    max_end = 0.0
    for ev in score.events:
        start = voice_cursors.get(ev.voice, 0.0)
        scheduled.append((start, ev))
        end = start + ev.duration_sec
        voice_cursors[ev.voice] = end
        if end > max_end:
            max_end = end

    # Cap total render duration at 180 seconds for safety
    max_end = min(180.0, max_end)
    num_samples = max(1, int(math.ceil(max_end * sample_rate)))
    buf = [0.0] * num_samples
    two_pi = 2.0 * math.pi
    inv_sr = 1.0 / sample_rate
    sin = math.sin

    for start_sec, ev in scheduled:
        freq_hz = ev.freq_hz
        if freq_hz <= 0.0 or start_sec >= max_end:
            continue
        i0 = max(0, int(start_sec * sample_rate))
        i1 = min(num_samples, int((start_sec + ev.duration_sec) * sample_rate))
        if i1 <= i0:
            continue

        patch = ev.timbre
        total_dur = ev.duration_sec
        a = max(0.001, patch.attack)
        d = max(0.001, patch.decay)
        r = max(0.001, patch.release)
        sustain = patch.sustain
        sustain_end = max(a + d, total_dur - r)
        inv_a = 1.0 / a
        inv_d = 1.0 / d
        inv_r = 1.0 / max(0.001, total_dur - sustain_end)
        vib_depth = patch.vib_depth
        vib_omega = two_pi * patch.vib_rate

        if patch.algorithm == "SING":
            active_partials = [
                (k, amp) for k, amp in enumerate(patch.partials, 1) if amp > 0.0
            ]
            norm = sum(amp for _, amp in active_partials)
            inv_norm = (1.0 / norm) if norm > 0.0 else 0.0
            base_omega = two_pi * freq_hz
            for idx in range(i0, i1):
                t = (idx - i0) * inv_sr
                if t < a:
                    env = t * inv_a
                elif t < a + d:
                    env = 1.0 - (1.0 - sustain) * ((t - a) * inv_d)
                elif t < sustain_end:
                    env = sustain
                else:
                    rem = total_dur - t
                    env = sustain * (rem * inv_r) if rem > 0.0 else 0.0
                if env > 1.0:
                    env = 1.0
                elif env < 0.0:
                    env = 0.0

                vib = 1.0 + vib_depth * sin(vib_omega * t)
                wt = base_omega * vib * t
                val = 0.0
                for k, amp in active_partials:
                    val += amp * sin(wt * k)
                buf[idx] += val * inv_norm * env
        else:
            is_wind = patch.algorithm == "WIND"
            fc_omega = two_pi * freq_hz * patch.carrier_ratio
            fm_omega = two_pi * freq_hz * patch.mod_ratio
            fm_index = patch.fm_index
            wind_w1 = two_pi * 173.0
            wind_w2 = two_pi * 311.0
            for idx in range(i0, i1):
                t = (idx - i0) * inv_sr
                if t < a:
                    env = t * inv_a
                elif t < a + d:
                    env = 1.0 - (1.0 - sustain) * ((t - a) * inv_d)
                elif t < sustain_end:
                    env = sustain
                else:
                    rem = total_dur - t
                    env = sustain * (rem * inv_r) if rem > 0.0 else 0.0
                if env > 1.0:
                    env = 1.0
                elif env < 0.0:
                    env = 0.0

                vib = 1.0 + vib_depth * sin(vib_omega * t)
                dyn_index = fm_index * (0.4 + 0.6 * env)
                mod = dyn_index * sin(fm_omega * vib * t)
                if is_wind:
                    mod += 0.06 * sin(wind_w1 * t) * sin(wind_w2 * t)
                buf[idx] += sin(fc_omega * vib * t + mod) * env

    peak = max((abs(x) for x in buf), default=0.0)
    if peak > 1e-9:
        scale = 0.85 / peak
        buf = [x * scale for x in buf]

    return buf, {
        "duration_sec": round(num_samples / sample_rate, 3),
        "num_samples": num_samples,
        "sample_rate": sample_rate,
        "voices": len(voice_cursors),
        "events": len(score.events),
        "peak": round(peak, 4),
    }


def write_wav(samples: List[float], path: Path, sample_rate: int = 22050) -> Path:
    """Write mono 16-bit PCM WAV file using Python standard library."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = array.array(
        "h",
        (
            32767 if s >= 1.0 else (-32767 if s <= -1.0 else int(round(s * 32767.0)))
            for s in samples
        ),
    )
    if sys.byteorder != "little":
        pcm.byteswap()
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return path


# ----------------------------------------------------------------------
# Teletype ASCII Visualizations
# ----------------------------------------------------------------------

def _bessel_jn(n: int, x: float) -> float:
    """Compute Bessel function J_n(x) via power series (accurate for small FM indices)."""
    if n < 0:
        sign = -1.0 if ((-n) % 2 == 1) else 1.0
        return sign * _bessel_jn(-n, x)
    total = 0.0
    half_x = 0.5 * x
    for k in range(25):
        num = ((-1.0) ** k) * (half_x ** (2 * k + n))
        den = math.factorial(k) * math.factorial(k + n)
        term = num / den
        total += term
        if abs(term) < 1e-10:
            break
    return total


def ascii_waveform(patch: TimbrePatch, width: int = 64, height: int = 13) -> str:
    """Render one cycle of a TimbrePatch waveform as a Teletype ASCII plot."""
    rows = [[" " for _ in range(width)] for _ in range(height)]
    mid = height // 2
    for x in range(width):
        rows[mid][x] = "-"
        phase = x / width
        if patch.algorithm == "SING":
            val = 0.0
            norm = 0.0
            for k, amp in enumerate(patch.partials, 1):
                if amp > 0:
                    val += amp * math.sin(2.0 * math.pi * k * phase)
                    norm += amp
            y_norm = val / norm if norm > 0 else 0.0
        else:
            mod = patch.fm_index * math.sin(2.0 * math.pi * patch.mod_ratio * phase)
            y_norm = math.sin(2.0 * math.pi * patch.carrier_ratio * phase + mod)
        row = int(round(mid - y_norm * (mid - 0.2)))
        row = max(0, min(height - 1, row))
        rows[row][x] = "*"

    lines = [
        f"DDS WAVEFORM: {patch.name} ({patch.algorithm}, C={patch.carrier_ratio}, M={patch.mod_ratio}, I={patch.fm_index})"
    ]
    for r_idx, row_chars in enumerate(rows):
        prefix = "+1 |" if r_idx == 0 else (" 0 |" if r_idx == mid else ("-1 |" if r_idx == height - 1 else "   |"))
        lines.append(prefix + "".join(row_chars))
    return "\n".join(lines)


def ascii_spectrum(patch: TimbrePatch, width: int = 36) -> str:
    """Render harmonic / FM sideband spectrum bar chart for Teletype."""
    lines = [f"DDS SPECTRUM: {patch.name} ({patch.algorithm})"]
    if patch.algorithm == "SING":
        max_amp = max(patch.partials[:12]) or 1.0
        for idx, amp in enumerate(patch.partials[:12], 1):
            bars = int(round((amp / max_amp) * width))
            lines.append(f"  H{idx:02d} ({amp:4.2f}) |{'#' * bars}")
        return "\n".join(lines)

    # FM sidebands |J_k(fm_index)| at f_c + k * f_m
    bins: Dict[int, float] = {}
    for k in range(-6, 7):
        freq_ratio = abs(patch.carrier_ratio + k * patch.mod_ratio)
        amp = abs(_bessel_jn(k, patch.fm_index))
        bucket = int(round(freq_ratio * 2))
        bins[bucket] = bins.get(bucket, 0.0) + amp
    max_amp = max(bins.values(), default=1.0) or 1.0
    for bucket in sorted(bins):
        amp = bins[bucket]
        if amp < 0.01:
            continue
        bars = int(round((amp / max_amp) * width))
        lines.append(f"  {bucket / 2:4.1f}f0 ({amp:4.2f}) |{'#' * bars}")
    return "\n".join(lines)


def ascii_score_view(score: ScriptScore) -> str:
    """Format a ScriptScore event table and pitch contour."""
    lines = [
        f"TITLE: {score.title}   COMPOSER: {score.composer}   TEMPO: {score.tempo:.0f} BPM",
        f"EVENTS: {len(score.events)}",
        "VOICE  PITCH      HZ       RHYTHM   SEC    TIMBRE",
        "-----  ---------  -------  -------  -----  --------",
    ]
    for ev in score.events:
        hz_str = "  REST " if ev.freq_hz <= 0 else f"{ev.freq_hz:7.2f}"
        lines.append(
            f"  {ev.voice:<3d}  {ev.pitch_token:<9s}  {hz_str}  {ev.rhythm_token:<7s}  {ev.duration_sec:5.2f}  {ev.timbre.name}"
        )
    return "\n".join(lines)


# ----------------------------------------------------------------------
# Interactive Dartmouth Digital Synthesizer Session
# ----------------------------------------------------------------------

class DartmouthSynthSession:
    """Interactive DDS / SCRIPT / Bregman Studio shell inside DTSS."""

    def __init__(
        self,
        term: Terminal,
        fs: Optional[DTSSFileSystem] = None,
        user: Optional[UserAccount] = None,
        current_catalog: Optional[DTSSFile] = None,
        current_catalog_path: str = "",
        initial_arg: str = "",
    ) -> None:
        self.term = term
        self.fs = fs
        self.user = user
        self.current_catalog = current_catalog
        self.current_catalog_path = current_catalog_path
        self.initial_arg = initial_arg.strip()

        self.tempo: float = 120.0
        self.voice: int = 1
        self.patch: TimbrePatch = copy.deepcopy(TIMBRE_PRESETS["KLANG"])
        self.pitch_lines: List[str] = []
        self.rhythm_lines: List[str] = []
        self.score: ScriptScore = parse_script_score(BUILTIN_STUDIES["SYDSING"])

    def _print_banner(self) -> None:
        self.term.writeln("")
        self.term.writeln("==================================================================")
        self.term.writeln("  BREGMAN ELECTRONIC MUSIC STUDIO -- DARTMOUTH DIGITAL SYNTHESIZER")
        self.term.writeln("  Jon Appleton, Sydney A. Alonso & Cameron Jones (1973-1979)")
        self.term.writeln("  KLANG / SING / WIND Synthesis  &  SCRIPT Alphanumeric Score")
        self.term.writeln("==================================================================")
        self.term.writeln("Type HELP for commands, STUDIES for built-in scores, or BYE to exit.")
        self.term.writeln("")

    def _print_help(self) -> None:
        self.term.writeln(
            "DARTMOUTH DIGITAL SYNTHESIZER (DDS / SCRIPT) COMMANDS:\n"
            "  STUDIES / PRESETS      List built-in Bregman studies and timbres\n"
            "  STUDY <name>           Load a built-in study (SYDSING, FANFARE, BELLS, MICRO, HARMONIC)\n"
            "  TIMBRE [<name>]        Show or select timbre (KLANG, SING, WIND, BELL, BRASS, ORGAN, CHIME, SYNCLAV)\n"
            "  SET <param> <value>    Adjust TEMPO, FM_INDEX, CARRIER_RATIO, MOD_RATIO, ATTACK, DECAY, SUSTAIN, RELEASE\n"
            "  PITCH <notes...>       Enter SCRIPT pitch line (e.g. PITCH C4 D4 E4+25C G4)\n"
            "  RHYTHM <vals...>       Enter SCRIPT rhythm line (e.g. RHYTHM 8 8 4 2)\n"
            "  SCORE / LIST           Display current SCRIPT score and event table\n"
            "  CLEAR                  Clear current user score lines\n"
            "  WAVE / PLOT            Display Teletype ASCII oscilloscope waveform\n"
            "  SPECTRUM               Display harmonic / FM Bessel sideband spectrum\n"
            "  LOAD <treename>        Load a SCRIPT file from DTSS (e.g. LOAD MUSLIB***:SCRIPT)\n"
            "  STORE <filename>       Save current SCRIPT score to your DTSS catalog\n"
            "  RENDER [<name>]        Synthesize 16-bit PCM WAV file to DTSS audio directory\n"
            "  PLAY [<note>]          Synthesize WAV (plays audio on interactive TTY if available)\n"
            "  BYE / QUIT / STOP      Return to DTSS SIMON"
        )

    def _sync_user_score(self) -> None:
        lines = [
            "TITLE USER DDS COMPOSITION",
            f"TEMPO {self.tempo:.0f}",
            f"VOICE {self.voice}",
            f"TIMBRE {self.patch.name}",
            f"SET ALGORITHM {self.patch.algorithm}",
            f"SET CARRIER_RATIO {self.patch.carrier_ratio}",
            f"SET MOD_RATIO {self.patch.mod_ratio}",
            f"SET FM_INDEX {self.patch.fm_index}",
        ]
        for idx, p_line in enumerate(self.pitch_lines):
            lines.append(f"PITCH: {p_line}")
            if idx < len(self.rhythm_lines):
                lines.append(f"RHYTHM: {self.rhythm_lines[idx]}")
        self.score = parse_script_score("\n".join(lines))

    def _audio_dir(self) -> Path:
        if self.fs is not None:
            return self.fs.data_dir / "audio"
        return Path.home() / ".dtss" / "audio"

    def _render_to_wav(self, score: ScriptScore, name: str) -> Tuple[Path, Dict[str, Any]]:
        samples, stats = synthesize_score(score)
        safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", name.strip() or "dds_out").upper()
        out_path = self._audio_dir() / f"{safe}.wav"
        write_wav(samples, out_path, sample_rate=stats["sample_rate"])
        return out_path, stats

    def _handle_command(self, line: str) -> bool:
        cleaned = line.split(";")[0].split("!")[0].strip()
        parts = cleaned.split(None, 1)
        if not parts:
            return True
        verb = parts[0].upper()
        rest = parts[1].strip() if len(parts) > 1 else ""

        if verb in ("BYE", "QUIT", "STOP", "EXIT"):
            self.term.writeln("DDS SYNTHESIZER DISCONNECTED.")
            return False

        if verb in ("HELP", "?", "EXPLAIN"):
            self._print_help()
            return True

        if verb in ("STUDIES", "PRESETS"):
            self.term.writeln("BUILT-IN BREGMAN STUDIO STUDIES:")
            for k in BUILTIN_STUDIES:
                self.term.writeln(f"  {k}")
            self.term.writeln("AVAILABLE TIMBRE PRESETS:")
            for k, p in TIMBRE_PRESETS.items():
                self.term.writeln(
                    f"  {k:<10s} {p.algorithm:<6s} C={p.carrier_ratio} M={p.mod_ratio} I={p.fm_index}"
                )
            return True

        if verb == "STUDY":
            name = rest.upper()
            if name not in BUILTIN_STUDIES:
                self.term.writeln(f'STUDY "{name}" NOT FOUND. TYPE STUDIES FOR LIST.')
                return True
            self.score = parse_script_score(BUILTIN_STUDIES[name])
            self.tempo = self.score.tempo
            if self.score.events:
                self.patch = copy.deepcopy(self.score.events[0].timbre)
            self.pitch_lines = []
            self.rhythm_lines = []
            self.term.writeln(
                f"LOADED STUDY {name}: {self.score.title} ({len(self.score.events)} EVENTS)."
            )
            return True

        if verb == "TIMBRE":
            if not rest:
                self.term.writeln(
                    f"CURRENT TIMBRE: {self.patch.name} ({self.patch.algorithm}, "
                    f"C={self.patch.carrier_ratio}, M={self.patch.mod_ratio}, I={self.patch.fm_index})"
                )
                return True
            tname = rest.upper().split()[0]
            if tname not in TIMBRE_PRESETS:
                self.term.writeln(
                    f'UNKNOWN TIMBRE "{tname}". AVAILABLE: {", ".join(sorted(TIMBRE_PRESETS))}'
                )
                return True
            self.patch = copy.deepcopy(TIMBRE_PRESETS[tname])
            self.term.writeln(f"TIMBRE SET TO {tname} ({self.patch.algorithm}).")
            return True

        if verb == "SET":
            toks = rest.split()
            if len(toks) < 2:
                self.term.writeln("USAGE: SET <PARAM> <VALUE>")
                return True
            if toks[0].upper() == "TEMPO":
                self.tempo = max(20.0, min(400.0, float(toks[1])))
                self.score.tempo = self.tempo
                self.term.writeln(f"TEMPO SET TO {self.tempo:.0f} BPM.")
                return True
            try:
                _apply_patch_param(self.patch, toks[0], toks[1:])
                self.term.writeln(f"UPDATED {toks[0].upper()}.")
            except ValueError as exc:
                self.term.writeln(f"ERROR: {exc}")
            return True

        if verb == "PITCH":
            if not rest:
                self.term.writeln("USAGE: PITCH <NOTE1> <NOTE2> ...")
                return True
            try:
                for t in re.split(r"[\s,]+", rest.lstrip(": ")):
                    if t:
                        _ = parse_pitch_hz(t)
                self.pitch_lines.append(rest.lstrip(": ").upper())
                self._sync_user_score()
                self.term.writeln(f"ADDED PITCH LINE ({len(self.score.events)} EVENTS TOTAL).")
            except ValueError as exc:
                self.term.writeln(f"SCRIPT ERROR: {exc}")
            return True

        if verb == "RHYTHM":
            if not rest:
                self.term.writeln("USAGE: RHYTHM <D1> <D2> ...")
                return True
            try:
                for t in re.split(r"[\s,]+", rest.lstrip(": ")):
                    if t:
                        _ = parse_rhythm_beats(t)
                self.rhythm_lines.append(rest.lstrip(": ").upper())
                self._sync_user_score()
                self.term.writeln(f"ADDED RHYTHM LINE ({len(self.score.events)} EVENTS TOTAL).")
            except ValueError as exc:
                self.term.writeln(f"SCRIPT ERROR: {exc}")
            return True

        if verb == "CLEAR":
            self.pitch_lines.clear()
            self.rhythm_lines.clear()
            self.score = ScriptScore(title="USER DDS COMPOSITION", tempo=self.tempo)
            self.term.writeln("SCORE CLEARED.")
            return True

        if verb in ("SCORE", "LIST"):
            self.term.writeln(ascii_score_view(self.score))
            return True

        if verb in ("WAVE", "PLOT"):
            self.term.writeln(ascii_waveform(self.patch))
            return True

        if verb == "SPECTRUM":
            self.term.writeln(ascii_spectrum(self.patch))
            return True

        if verb == "LOAD":
            if not rest:
                self.term.writeln("USAGE: LOAD <TREENAME>")
                return True
            if self.fs is None or self.user is None or self.current_catalog is None:
                self.term.writeln("DTSS FILESYSTEM UNAVAILABLE.")
                return True
            res = self.fs.resolve_treename(
                self.user, self.current_catalog, self.current_catalog_path, rest
            )
            if res is None or res.file is None:
                self.term.writeln(f'"{rest.upper()}" IS NOT AVAILABLE.')
                return True
            try:
                self.score = parse_script_score(res.file.content)
                self.tempo = self.score.tempo
                if self.score.events:
                    self.patch = copy.deepcopy(self.score.events[0].timbre)
                self.pitch_lines = []
                self.rhythm_lines = []
                self.term.writeln(
                    f"LOADED {res.file.name}: {self.score.title} ({len(self.score.events)} EVENTS)."
                )
            except Exception as exc:
                self.term.writeln(f"SCRIPT PARSE ERROR: {exc}")
            return True

        if verb == "STORE":
            if not rest:
                self.term.writeln("USAGE: STORE <FILENAME>")
                return True
            if self.fs is None or self.user is None or self.current_catalog is None:
                self.term.writeln("DTSS FILESYSTEM UNAVAILABLE.")
                return True
            fname = rest.strip().upper().split()[0]
            if not validate_filename(fname):
                self.term.writeln(f'ILLEGAL FILE NAME "{fname}".')
                return True
            lines = [f"TITLE {self.score.title}", f"TEMPO {self.score.tempo:.0f}"]
            by_voice: Dict[int, List[ScriptEvent]] = {}
            for ev in self.score.events:
                by_voice.setdefault(ev.voice, []).append(ev)
            for v in sorted(by_voice):
                evs = by_voice[v]
                lines.append(f"VOICE {v}")
                lines.append(f"TIMBRE {evs[0].timbre.name}")
                lines.append("PITCH: " + " ".join(e.pitch_token for e in evs))
                lines.append("RHYTHM: " + " ".join(e.rhythm_token for e in evs))
            dtss_file = DTSSFile(
                name=fname,
                content="\n".join(lines) + "\n",
                system="DATA",
                unprotected="RWAL",
                protected="RWAL",
                owner_user=self.user.user_number,
                description="DDS SCRIPT SCORE",
            )
            dtss_file.touch_modified()
            self.current_catalog.entries[fname] = dtss_file
            self.fs.save_disk()
            self.term.writeln(f"STORED SCRIPT SCORE AS {fname}.")
            return True

        if verb == "RENDER":
            target = rest.strip() or self.score.title.replace(" ", "_")[:16] or "DDS_OUT"
            out_path, stats = self._render_to_wav(self.score, target)
            self.term.writeln(
                f"RENDERED {stats['events']} EVENTS ({stats['duration_sec']:.2f} SEC, "
                f"{stats['sample_rate']} HZ) -> {out_path}"
            )
            return True

        if verb == "PLAY":
            score_to_play = self.score
            label = self.score.title.replace(" ", "_")[:16] or "DDS_PLAY"
            if rest:
                try:
                    score_to_play = parse_script_score(
                        f"TITLE SINGLE NOTE\nTEMPO {self.tempo:.0f}\n"
                        f"TIMBRE {self.patch.name}\n"
                        f"SET ALGORITHM {self.patch.algorithm}\n"
                        f"SET CARRIER_RATIO {self.patch.carrier_ratio}\n"
                        f"SET MOD_RATIO {self.patch.mod_ratio}\n"
                        f"SET FM_INDEX {self.patch.fm_index}\n"
                        f"PITCH: {rest}\nRHYTHM: 4\n"
                    )
                    label = "DDS_NOTE"
                except ValueError as exc:
                    self.term.writeln(f"SCRIPT ERROR: {exc}")
                    return True
            out_path, stats = self._render_to_wav(score_to_play, label)
            self.term.writeln(
                f"SYNTHESIZED {stats['events']} EVENTS ({stats['duration_sec']:.2f} SEC) -> {out_path}"
            )
            if self.term.interactive and not os.environ.get("DTSS_NO_HOST_AUDIO"):
                player = (
                    shutil.which("afplay")
                    or shutil.which("aplay")
                    or shutil.which("paplay")
                )
                if player:
                    try:
                        subprocess.run([player, str(out_path)], check=False)
                    except KeyboardInterrupt:
                        self.term.writeln("\nSTOP")
            return True

        self.term.writeln(f'WHAT? ("{verb}" IS NOT A DDS COMMAND; TYPE HELP)')
        return True

    def run(self) -> None:
        self._print_banner()
        if self.initial_arg:
            upper_arg = self.initial_arg.upper()
            if upper_arg in BUILTIN_STUDIES:
                self._handle_command(f"STUDY {upper_arg}")
            else:
                self._handle_command(self.initial_arg)

        from dtss.complete import make_dds_completer

        dds_completer = make_dds_completer(self)
        while True:
            try:
                line = self.term.readline("DDS> ", force_tty=True, completer=dds_completer)
            except EOFError:
                break
            except DTSSInterrupt:
                self.term.writeln("STOP")
                continue
            if not self._handle_command(line):
                break
