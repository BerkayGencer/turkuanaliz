from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — Makam, Seyir ve Tematik Kontur Analizi",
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


@dataclass
class MakamProfile:
    name: str
    default_tonic_midi: int
    default_tonic_name: str
    scale_degrees_semitones: List[int]
    dominant_degrees: List[int]
    cadence_degrees: List[int]
    leading_tone_degrees: List[int]
    seyir_type: str
    seyir_band_min_deg: int
    seyir_band_max_deg: int
    characteristic_intervals: List[int]
    alteration_hint: str = ""
    notes: str = ""


@dataclass
class ThemeRule:
    theme_name: str
    stems: List[str]
    ambiguity_notes: Dict[str, str] = field(default_factory=dict)


NOTE_NAMES_TR = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
STEP_TO_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi_to_tr_name(midi_val: float) -> str:
    m_int = int(round(midi_val))
    octave = (m_int // 12) - 1
    pc = m_int % 12
    return f"{NOTE_NAMES_TR[pc]}{octave}"


def build_makam_catalog() -> Dict[str, MakamProfile]:
    return {
        "Uşşak": MakamProfile(
            name="Uşşak",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 2, 3, 5, 7, 8, 10, 12, 14, 15, 17],
            dominant_degrees=[7],
            cadence_degrees=[0, 3, 7],
            leading_tone_degrees=[-2, -1],
            seyir_type="cikici",
            seyir_band_min_deg=0,
            seyir_band_max_deg=12,
            characteristic_intervals=[2, 1, 2],
            alteration_hint="2. derecede koma bemol, alt bölgeden çıkış ve 5. derece (Hüseyni) vurgusu",
            notes="Çıkıcı seyirli; güçlü genellikle 5. derece (Hüseyni) civarında belirginleşir.",
        ),
        "Beyati": MakamProfile(
            name="Beyati",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 2, 3, 5, 7, 8, 10, 12, 14, 15, 17],
            dominant_degrees=[12, 7],
            cadence_degrees=[0, 7, 12],
            leading_tone_degrees=[-2, -1],
            seyir_type="inici-cikici",
            seyir_band_min_deg=3,
            seyir_band_max_deg=14,
            characteristic_intervals=[2, 1, 2],
            alteration_hint="Uşşak dizisiyle ortak yapı; Muhayyer/üst bölge ve inici-çıkıcı seyir",
            notes="Uşşak ile aynı dizi perdelerini paylaşsa da seyir genişliği ve üst bölge vurgusuyla ayrışır.",
        ),
        "Hüseyni": MakamProfile(
            name="Hüseyni",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 2, 3, 5, 7, 9, 10, 12, 14, 15, 17],
            dominant_degrees=[7, 12],
            cadence_degrees=[0, 3, 7, 9],
            leading_tone_degrees=[-2, -1],
            seyir_type="inici-cikici",
            seyir_band_min_deg=2,
            seyir_band_max_deg=14,
            characteristic_intervals=[2, 1, 2],
            alteration_hint="6. derecede Eviç/bakiye diyez (9) veya dik Kürdî (10); 5. derecede güçlü",
            notes="Güçlü 5. derecede yerleşir; tiz bölgeye çıkış ve karar perdesine iniş görülür.",
        ),
        "Hicaz": MakamProfile(
            name="Hicaz",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 1, 4, 5, 7, 8, 10, 12, 13, 16, 17],
            dominant_degrees=[5, 7],
            cadence_degrees=[0, 5, 7],
            leading_tone_degrees=[-1, -2],
            seyir_type="inici-cikici",
            seyir_band_min_deg=0,
            seyir_band_max_deg=12,
            characteristic_intervals=[1, 3, 1],
            alteration_hint="1-2 arası küçük ikili (1) ve 2-3 arası artık ikili (3) karakteristik aralıkları",
            notes="Artık ikili aralığı ve durak çevresine yönelen karar kalıpları belirleyicidir.",
        ),
    }


def build_default_theme_lexicon() -> Dict[str, ThemeRule]:
    return {
        "Sevgi / Aşk": ThemeRule(
            theme_name="Sevgi / Aşk",
            stems=["sev", "yar", "yâr", "aşk", "gönül", "gül", "bülbül", "can", "özle", "hasret", "viran", "deli"],
            ambiguity_notes={
                "gül": "Gül sözcüğü sevgi/aşk imgesi, bitki adı veya fiil olarak bağlama göre anlam değiştirebilir."
            },
        ),
        "Ayrılık / Gurbet": ThemeRule(
            theme_name="Ayrılık / Gurbet",
            stems=["gurbet", "ayrıl", "yol", "uzak", "sıla", "hasret", "göç", "turna", "el", "kader", "felek"],
            ambiguity_notes={
                "el": "Gurbet el anlamındaki el ile yabancı veya organ anlamı bağlama göre ayrışır."
            },
        ),
        "Doğa / Mekân": ThemeRule(
            theme_name="Doğa / Mekân",
            stems=["dağ", "bağ", "bahçe", "su", "ırmak", "çay", "ova", "yayla", "taş", "kar", "rüzgar", "yel", "orman", "kuş"],
            ambiguity_notes={
                "bağ": "Bağ/bahçe anlamı ile bağlama çalgısı veya bağlamak fiili karışabilir."
            },
        ),
        "İnanç / Sabır": ThemeRule(
            theme_name="İnanç / Sabır",
            stems=["hak", "allah", "pir", "kul", "sabır", "sabret", "dua", "kader", "nasip", "zulüm", "zülüm", "ah", "yan"],
            ambiguity_notes={
                "zulüm": "Zulüm/zülüm imlası ve cümle bağlamı birlikte değerlendirilmelidir.",
                "yan": "İç yanması/hasret anlamı ile taraf/kenar anlamı ayrıştırılmalıdır.",
            },
        ),
    }


def normalize_tr_word(token: str) -> str:
    w = token.strip().lower()
    w = re.sub(r"[^a-zçğıöşüâîû0-9-]", "", w)
    return w


def stem_variants(stem: str) -> List[str]:
    s = normalize_tr_word(stem)
    if not s:
        return []
    variants = {s}
    if len(s) >= 4 and s[-2] in "aeıioöuü" and s[-1] in "lrnm":
        variants.add(s[:-2] + s[-1])
    if s.endswith("k"):
        variants.add(s[:-1] + "ğ")
    elif s.endswith("p"):
        variants.add(s[:-1] + "b")
    elif s.endswith("ç"):
        variants.add(s[:-1] + "c")
    elif s.endswith("t"):
        variants.add(s[:-1] + "d")
    return list(variants)


def suggest_themes_for_word(word: str, lexicon: Dict[str, ThemeRule]) -> Tuple[List[str], List[str]]:
    norm = normalize_tr_word(word)
    matched: List[str] = []
    amb_notes: List[str] = []
    if len(norm) < 2:
        return ["Otomatik Tema"], amb_notes

    for theme_name, rule in lexicon.items():
        for stem in rule.stems:
            for var in stem_variants(stem):
                if norm == var or norm.startswith(var):
                    if theme_name not in matched:
                        matched.append(theme_name)
                    if stem in rule.ambiguity_notes and rule.ambiguity_notes[stem] not in amb_notes:
                        amb_notes.append(rule.ambiguity_notes[stem])
                    break

    if not matched:
        return ["Otomatik Tema"], amb_notes
    return matched, amb_notes


def extract_words_from_lyrics(lyrics_text: str) -> List[Tuple[int, int, str]]:
    items: List[Tuple[int, int, str]] = []
    pos = 0
    lines = lyrics_text.splitlines()
    for line_idx, line in enumerate(lines, start=1):
        for tok in re.findall(r"[A-Za-zçğıöşüÇĞİÖŞÜâîûÂÎÛ-]+", line):
            clean = tok.strip("-")
            if len(normalize_tr_word(clean)) >= 2:
                pos += 1
                items.append((pos, line_idx, clean))
    return items
