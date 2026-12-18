from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — 48 Amasya Türküsü, Makam & Tematik Kontur",
    page_icon="🎵",
    layout="wide",
)


@dataclass
class NoteEvent:
    pitch_midi: float
    pitch_name: str
    onset: float
    duration: float
    beat_strength: float = 1.0
    interval_from_prev: Optional[float] = None
    lyric: str = ""
    alter_semitones: float = 0.0
    cents_offset: float = 0.0


@dataclass
class TetrachordPentachordDef:
    name: str
    category: str  # "Dörtlü" veya "Beşli"
    midi_steps: List[int]
    span_semitones: int
    tr_interval_hint: str
    aeu_formula: str = ""
    description: str = ""


@dataclass
class MakamProfile:
    name: str
    default_tonic_midi: int
    default_tonic_name: str
    scale_degrees_semitones: List[int]
    seyir_character: str
    patterns: List[TetrachordPentachordDef]


@dataclass
class AmasyaThemeRule:
    theme_name: str
    corpus_basis: str
    definition: str
    inclusion_rule: str
    exclusion_rule: str
    stems: List[str]
    mazmun_notes: Dict[str, str] = field(default_factory=dict)


NOTE_NAMES_TR = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
STEP_TO_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi_to_tr_name(midi_val: float, alter_semitones: float = 0.0) -> str:
    m_int = int(round(midi_val))
    octave = (m_int // 12) - 1
    pc = m_int % 12
    base = f"{NOTE_NAMES_TR[pc]}{octave}"
    if abs(alter_semitones % 1.0) > 1e-3:
        cents = int(round(alter_semitones * 100))
        sign = "+" if cents > 0 else ""
        return f"{base} ({sign}{cents}c)"
    return base


def build_dortlu_besli_library() -> Dict[str, TetrachordPentachordDef]:
    return {
        # Dörtlüler
        "Çargâh Dörtlüsü": TetrachordPentachordDef("Çargâh Dörtlüsü", "Dörtlü", [2, 2, 1], 5, "Tam + Tam + Bakiye", "T - T - B"),
        "Buselik Dörtlüsü": TetrachordPentachordDef("Buselik Dörtlüsü", "Dörtlü", [2, 1, 2], 5, "Tam + Bakiye + Tam", "T - B - T"),
        "Kürdî Dörtlüsü": TetrachordPentachordDef("Kürdî Dörtlüsü", "Dörtlü", [1, 2, 2], 5, "Bakiye + Tam + Tam", "B - T - T"),
        "Rast Dörtlüsü": TetrachordPentachordDef("Rast Dörtlüsü", "Dörtlü", [2, 2, 1], 5, "Tanini + K. Mücenneb + Sadece", "T - K - S"),
        "Uşşak Dörtlüsü": TetrachordPentachordDef("Uşşak Dörtlüsü", "Dörtlü", [2, 1, 2], 5, "K. Mücenneb + Sadece + Tanini", "K - S - T"),
        "Hicaz Dörtlüsü": TetrachordPentachordDef("Hicaz Dörtlüsü", "Dörtlü", [1, 3, 1], 5, "Sadece + Artık İkili + Bakiye", "S - A - B"),
        "Zengûle Dörtlüsü": TetrachordPentachordDef("Zengûle Dörtlüsü", "Dörtlü", [1, 3, 1], 5, "Bakiye + Artık İkili + Mücenneb", "B - A - S"),
        "Saba Dörtlüsü": TetrachordPentachordDef("Saba Dörtlüsü", "Dörtlü", [2, 1, 1], 4, "K. Mücenneb + Sadece + Bakiye", "K - S - B"),
        "Nikriz Dörtlüsü": TetrachordPentachordDef("Nikriz Dörtlüsü", "Dörtlü", [2, 2, 1], 5, "Tanini + Artık İkili + Bakiye (12-TET)", "T - A - B"),
        "Segâh Dörtlüsü": TetrachordPentachordDef("Segâh Dörtlüsü", "Dörtlü", [1, 2, 2], 5, "Segâh eksenli dörtlü (koma duyarlı)", "S - T - K"),
        "Ferahnak / Eviç Dörtlüsü": TetrachordPentachordDef("Ferahnak / Eviç Dörtlüsü", "Dörtlü", [2, 2, 1], 5,
