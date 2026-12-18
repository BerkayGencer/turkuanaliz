from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — 48 Amasya Türküsü, Makam Dörtlü/Beşli ve Tematik Kontur",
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
    alteration_hint: str = ""
    notes: str = ""


@dataclass
class AmasyaThemeRule:
    theme_name: str
    corpus_basis: str
    definition: str
    inclusion_rule: str
    exclusion_rule: str
    stems: List[str]
    mazmun_notes: Dict[str, str] = field(default_factory=dict)


NON_THEMATIC_WORDS_TR = {
    "bir", "ve", "ile", "icin", "için", "ama", "fakat", "ancak", "gibi", "kadar",
    "de", "da", "ki", "bu", "su", "şu", "o", "ne", "ya", "hem", "ise", "diye",
    "mi", "mı", "mu", "mü", "ben", "sen", "biz", "siz", "onlar", "beni", "seni",
    "onu", "bizi", "sizi", "onları", "bana", "sana", "ona", "olan", "olarak",
    "ey", "ah", "aman", "uf", "vay", "leyli", "yar", "yâr", "gel", "git",
}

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
        "Saba Dörtlüsü": TetrachordPentachordDef("Saba Dörtlüsü", "Dörtlü", [2, 1, 1], 4, "K. Mücenneb + Sadece + Bakiye (4 y.t.)", "K - S - B"),
        "Nikriz Dörtlüsü": TetrachordPentachordDef("Nikriz Dörtlüsü", "Dörtlü", [2, 2, 1], 5, "Tanini + Artık İkili + Bakiye (12-TET)", "T - A - B"),
        "Segâh Dörtlüsü": TetrachordPentachordDef("Segâh Dörtlüsü", "Dörtlü", [1, 2, 2], 5, "Segâh eksenli dörtlü (koma duyarlı)", "S - T - K"),
        "Ferahnak / Eviç Dörtlüsü": TetrachordPentachordDef("Ferahnak / Eviç Dörtlüsü", "Dörtlü", [2, 2, 1], 5, "Üst bölge dörtlüsü (12-TET)", "B - T - T"),
        # Beşliler
        "Çargâh Beşlisi": TetrachordPentachordDef("Çargâh Beşlisi", "Beşli", [2, 2, 1, 2], 7, "Tam + Tam + Bakiye + Tam", "T - T - B - T"),
        "Buselik Beşlisi": TetrachordPentachordDef("Buselik Beşlisi", "Beşli", [2, 1, 2, 2], 7, "Tam + Bakiye + Tam + Tam", "T - B - T - T"),
        "Kürdî Beşlisi": TetrachordPentachordDef("Kürdî Beşlisi", "Beşli", [1, 2, 2, 2], 7, "Bakiye + Tam + Tam + Tam", "B - T - T - T"),
        "Rast Beşlisi": TetrachordPentachordDef("Rast Beşlisi", "Beşli", [2, 2, 1, 2], 7, "Tanini + K. Mücenneb + Sadece + Tanini", "T - K - S - T"),
        "Hüseyni Beşlisi": TetrachordPentachordDef("Hüseyni Beşlisi", "Beşli", [2, 1, 2, 2], 7, "Uşşak dörtlüsü + Tam ses", "K - S - T - T"),
        "Hicaz Beşlisi": TetrachordPentachordDef("Hicaz Beşlisi", "Beşli", [1, 3, 1, 2], 7, "Hicaz dörtlüsü + Tam ses", "S - A - B - T"),
        "Nikriz Beşlisi": TetrachordPentachordDef("Nikriz Beşlisi", "Beşli", [2, 3, 1, 1], 7, "Tam + Artık İkili + Bakiye + Tam", "T - A - B - T"),
        "Muhayyer Beşlisi": TetrachordPentachordDef("Muhayyer Beşlisi", "Beşli", [2, 1, 2, 2], 7, "Hüseyni eksenli üst beşli", "K - S - T - T"),
        "Segâh Beşlisi": TetrachordPentachordDef("Segâh Beşlisi", "Beşli", [1, 2, 2, 2], 7, "Segâh eksenli beşli (koma duyarlı)", "S - T - K - T"),
    }


def build_makam_catalog() -> Dict[str, MakamProfile]:
    lib = build_dortlu_besli_library()
    return {
        "Uşşak": MakamProfile("Uşşak", 69, "La4 (Dügah)", [0, 2, 3, 5, 7, 8, 10, 12], "Çıkıcı / Uşşak + Hüseyni", [lib["Uşşak Dörtlüsü"], lib["Hüseyni Beşlisi"], lib["Buselik Dörtlüsü"], lib["Saba Dörtlüsü"]]),
        "Beyati": MakamProfile("Beyati", 69, "La4 (Dügah)", [0, 2, 3, 5, 7, 8, 10, 12], "İnici-Çıkıcı", [lib["Uşşak Dörtlüsü"], lib["Hüseyni Beşlisi"], lib["Muhayyer Beşlisi"], lib["Çargâh Dörtlüsü"]]),
        "Hüseyni": MakamProfile("Hüseyni", 69, "La4 (Dügah)", [0, 2, 3, 5, 7, 9, 10, 12], "İnici-Çıkıcı / Hüseyni Beşlisi", [lib["Hüseyni Beşlisi"], lib["Uşşak Dörtlüsü"], lib["Muhayyer Beşlisi"], lib["Rast Beşlisi"]]),
        "Hicaz": MakamProfile("Hicaz", 69, "La4 (Dügah)", [0, 1, 4, 5, 7, 8, 10, 12], "İnici-Çıkıcı / Hicaz Kalıpları", [lib["Hicaz Dörtlüsü"], lib["Hicaz Beşlisi"], lib["Zengûle Dörtlüsü"], lib["Nikriz Beşlisi"]]),
        "Rast": MakamProfile("Rast", 67, "Sol4 (Rast)", [0, 2, 4, 5, 7, 9, 11, 12], "Çıkıcı / Rast Beşlisi", [lib["Rast Beşlisi"], lib["Rast Dörtlüsü"], lib["Çargâh Beşlisi"], lib["Segâh Dörtlüsü"]]),
        "Kürdi": MakamProfile("Kürdi", 69, "La4 (Dügah)", [0, 1, 3, 5, 7, 8, 10, 12], "Çıkıcı-İnici / Kürdî Kalıpları", [lib["Kürdî Dörtlüsü"], lib["Kürdî Beşlisi"], lib["Buselik Dörtlüsü"]]),
    }


def parse_musicxml_bytes(xml_bytes: bytes) -> Tuple[List[NoteEvent], Optional[str], Dict[str, object]]:
    root = ET.fromstring(xml_bytes)
    work_title_el = root.find(".//work/work-title")
    title = work_title_el.text.strip() if (work_title_el is not None and work_title_el.text) else None

    part = root.find(".//part")
    if part is None:
        raise ValueError("MusicXML dosyasında <part> öğesi bulunamadı.")

    notes: List[NoteEvent] = []
    current_onset = 0.0
    divisions = 1.0
    rest_measures = 0
    key_alters: List[str] = []

    for measure in part.findall("measure"):
        div_el = measure.find("attributes/divisions")
        if div_el is not None and div_el.text:
            try:
                divisions = max(1.0, float(div_el.text.strip()))
            except ValueError:
                pass

        for key_el in measure.findall("attributes/key"):
            k_step = key_el.find("key-step")
            k_alt = key_el.find("key-alter")
            if k_step is not None and k_alt is not None and k_step.text and k_alt.text:
                key_alters.append(f"{k_step.text.strip()}:{k_alt.text.strip()}")

        if measure.find("note/rest[@measure='yes']") is not None:
            rest_measures += 1

        beat_pos = 0.0
        for child in list(measure):
            if child.tag != "note":
                continue
            is_rest = child.find("rest") is not None
            dur_el = child.find("duration")
            q_dur = max(0.05, float(dur_el.text.strip()) / divisions) if (dur_el is not None and dur_el.text) else 1.0
            beat_strength = 1.5 if beat_pos < 0.05 else (1.2 if abs(beat_pos % 1.0) < 0.05 else 0.9)

            lyric_parts = [
                t.text.strip()
                for ly in child.findall("lyric")
                for t in [ly.find("text")]
                if t is not None and t.text and t.text.strip()
            ]

            if not is_rest:
                pitch_el = child.find("pitch")
                if pitch_el is not None:
                    step_el, oct_el, alt_el = pitch_el.find("step"), pitch_el.find("octave"), pitch_el.find("alter")
                    if step_el is not None and oct_el is not None and step_el.text and oct_el.text:
                        step = step_el.text.strip().upper()
                        octave = int(oct_el.text.strip())
                        alter = float(alt_el.text.strip()) if (alt_el is not None and alt_el.text) else 0.0
                        midi_val = (octave + 1) * 12 + STEP_TO_SEMITONE.get(step, 0) + alter
                        notes.append(
                            NoteEvent(
                                pitch_midi=midi_val,
                                pitch_name=midi_to_tr_name(midi_val, alter),
                                onset=round(current_onset, 3),
                                duration=round(q_dur, 3),
                                beat_strength=beat_strength,
                                lyric=" ".join(lyric_parts),
                                alter_semitones=alter,
                                cents_offset=round(alter * 100.0, 1),
                            )
                        )
            current_onset += q_dur
            beat_pos += q_dur

    if not notes:
        raise ValueError("MusicXML dosyasında analiz edilebilir nota bulunamadı.")

    coma_notes = sum(1 for n in notes if abs(n.alter_semitones % 1.0) > 1e-3)
    meta = {
        "total_measures": len(part.findall("measure")),
        "rest_measures": rest_measures,
        "key_alters": key_alters,
        "coma_notes": coma_notes,
    }
    return notes, title, meta


def detect_dortlu_besli(
    window_notes: List[NoteEvent],
    makam_profile: MakamProfile,
    full_library: Dict[str, TetrachordPentachordDef],
    search_all_library: bool = False,
) -> Tuple[str, str, int, str]:
    if not window_notes:
        return "Tespit Edilemedi", "-", 0, "Pencerede nota bulunamadı."

    midis = [int(round(n.pitch_midi)) for n in window_notes]
    span = max(midis) - min(midis)
    seq_steps = [abs(midis[i] - midis[i - 1]) for i in range(1, len(midis)) if abs(midis[i] - midis[i - 1]) > 0]
    candidates = list(full_library.values()) if search_all_library else makam_profile.patterns

    best_pat: Optional[TetrachordPentachordDef] = None
    best_score = -1.0
    best_hint = ""

    for pat in candidates:
        span_score = max(0.0, 1.0 - abs(span - pat.span_semitones) / 5.0)
        seq_score = (sum(1 for s in seq_steps if s in pat.midi_steps) / len(seq_steps)) if seq_steps else 0.0
        score = 0.55 * span_score + 0.45 * seq_score
        if score > best_score:
            best_score = score
            best_pat = pat
            best_hint = f"AEU: {pat.aeu_formula} | {pat.tr_interval_hint}"

    score_pct = int(round(max(0.0, min(1.0, best_score)) * 100))
    has_coma = any(abs(n.alter_semitones % 1.0) > 1e-3 for n in window_notes)
    coma_tag = " [Koma/alter mevcut; 12-TET yaklaşık]" if has_coma else ""

    if best_pat is None:
        return "Belirgin Kalıp Yok", "-", 0, "Kalıp bulunamadı."
    name = best_pat.name if score_pct >= 55 else f"Yaklaşık {best_pat.name}"
    return name, best_pat.category, score_pct, f"{best_hint}{coma_tag}"


st.title("🎵 TürküAnaliz — Tam Dörtlü/Beşli ve Koma-Duyarlı MusicXML Katmanı")
full_library = build_dortlu_besli_library()
catalog = build_makam_catalog()

with st.sidebar:
    uploaded = st.file_uploader("MusicXML (.xml / .musicxml) Yükle", type=["xml", "musicxml"])
    makam_name = st.selectbox("Makam Seçin", list(catalog.keys()))
    search_all = st.checkbox("Tüm dörtlü/beşli kütüphanesinde ara", value=True)

with st.expander("🎼 Tüm Dörtlü ve Beşli Kütüphanesi (AEU Referanslı)", expanded=False):
    st.dataframe(
        [
            {
                "Kalıp": p.name,
                "Tür": p.category,
                "AEU": p.aeu_formula,
                "12-TET Adımlar": p.midi_steps,
                "Genişlik": p.span_semitones,
            }
            for p in full_library.values()
        ],
        use_container_width=True,
        hide_index=True,
    )

if uploaded is not None:
    notes, xml_title, meta = parse_musicxml_bytes(uploaded.getvalue())
    st.info(
        f"**Dosya:** {uploaded.name} ({xml_title or '-'}) | "
        f"**Ölçü:** {meta['total_measures']} (Boş/Sus: {meta['rest_measures']}) | "
        f"**Donanım Koma:** {', '.join(meta['key_alters']) or 'Yok'} | "
        f"**Komalı Nota:** {meta['coma_notes']}"
    )
    pat_name, pat_cat, pat_score, pat_note = detect_dortlu_besli(notes, catalog[makam_name], full_library, search_all)
    st.success(f"**Genel Kalıp Eşleşmesi:** {pat_name} ({pat_cat}, %{pat_score}) — {pat_note}")
    st.dataframe(
        [
            {
                "Sıra": i + 1,
                "Nota": n.pitch_name,
                "MIDI": round(n.pitch_midi, 3),
                "Alter": n.alter_semitones,
                "Sent": n.cents_offset,
                "Söz": n.lyric,
            }
            for i, n in enumerate(notes)
        ],
        use_container_width=True,
        hide_index=True,
    )
else:
    st.caption("Sol menüden `.musicxml` / `.xml` dosyanızı yükleyerek koma değerlerini ve dörtlü/beşli eşleşmesini inceleyebilirsiniz.")
