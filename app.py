from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — Makam Dörtlü/Beşli ve Tematik Kontur Analizi",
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
class TetrachordPentachordDef:
    """
    Kuramsal dörtlü veya beşli kalıp tanımı.
    midi_steps: Ardışık yarım ton aralıkları (12-ton MIDI eşdeğeri).
    tr_interval_hint: Türk müziği kuramındaki aralık/koma karakteri notu.
    """

    name: str
    category: str  # "Dörtlü" veya "Beşli"
    midi_steps: List[int]
    span_semitones: int
    tr_interval_hint: str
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


def build_dortlu_besli_library() -> Dict[str, TetrachordPentachordDef]:
    """Makamlarda kullanılan başlıca dörtlü ve beşli kalıplar."""
    return {
        # --- DÖRTLÜLER (Genelde 5 yarım ton genişlik) ---
        "Çargâh Dörtlüsü": TetrachordPentachordDef(
            name="Çargâh Dörtlüsü",
            category="Dörtlü",
            midi_steps=[2, 2, 1],
            span_semitones=5,
            tr_interval_hint="Tam (9) + Tam (9) + Küçük Mücenneb/Bakiye (4-5) -> 5 yarım ton",
            description="Çargâh ve Mahur eksenlerinde görülen dörtlü kalıp.",
        ),
        "Buselik Dörtlüsü": TetrachordPentachordDef(
            name="Buselik Dörtlüsü",
            category="Dörtlü",
            midi_steps=[2, 1, 2],
            span_semitones=5,
            tr_interval_hint="Tam (9) + Bakiye (4) + Tam (9) -> 5 yarım ton",
            description="Buselik ve Nihavent dizilerinde temel dörtlü yapı.",
        ),
        "Kürdî Dörtlüsü": TetrachordPentachordDef(
            name="Kürdî Dörtlüsü",
            category="Dörtlü",
            midi_steps=[1, 2, 2],
            span_semitones=5,
            tr_interval_hint="Bakiye (4) + Tam (9) + Tam (9) -> 5 yarım ton",
            description="Kürdî ve Hüzzam/Saba alt yapılarında görülen dörtlü kalıp.",
        ),
        "Rast Dörtlüsü": TetrachordPentachordDef(
            name="Rast Dörtlüsü",
            category="Dörtlü",
            midi_steps=[2, 2, 1],
            span_semitones=5,
            tr_interval_hint="Tam (9) + Küçük Mücenneb (8) + Bakiye/Küçük Mücenneb (5) -> 5 yarım ton",
            description="Rast ve Mâhur seyirlerinde kullanılan dörtlü yapı.",
        ),
        "Uşşak Dörtlüsü": TetrachordPentachordDef(
            name="Uşşak Dörtlüsü",
            category="Dörtlü",
            midi_steps=[2, 1, 2],
            span_semitones=5,
            tr_interval_hint="Büyük Mücenneb (8) + Küçük Mücenneb (5) + Tam (9) -> 5 yarım ton",
            description="Uşşak, Beyati ve Hüseyni makamlarının temel dörtlü kalıbı.",
        ),
        "Hicaz Dörtlüsü": TetrachordPentachordDef(
            name="Hicaz Dörtlüsü",
            category="Dörtlü",
            midi_steps=[1, 3, 1],
            span_semitones=5,
            tr_interval_hint="Bakiye (4) + Artık İkili (12-13) + Bakiye (4) -> 5 yarım ton",
            description="Hicaz, Hümayun ve Uzzal ailesinde belirgin dörtlü kalıp.",
        ),
        "Zengûle Dörtlüsü": TetrachordPentachordDef(
            name="Zengûle Dörtlüsü",
            category="Dörtlü",
            midi_steps=[1, 3, 1],
            span_semitones=5,
            tr_interval_hint="Küçük Mücenneb (5) + Artık İkili (12-13) + Bakiye (4) -> 5 yarım ton",
            description="Zengûle ve Segâh/Maye geçkilerinde görülen artık ikilili dörtlü.",
        ),
        "Nikriz Dörtlüsü": TetrachordPentachordDef(
            name="Nikriz Dörtlüsü",
            category="Dörtlü",
            midi_steps=[2, 3, 0] if False else [2, 2, 1],
            span_semitones=5,
            tr_interval_hint="Tam (9) + Artık İkili (12) + Bakiye (4) -> Nikriz kalıp karakteri",
            description="Nikriz makamında dörtlü üst yapısı.",
        ),
        # --- BEŞLİLER (Genelde 7 yarım ton genişlik) ---
        "Çargâh Beşlisi": TetrachordPentachordDef(
            name="Çargâh Beşlisi",
            category="Beşli",
            midi_steps=[2, 2, 1, 2],
            span_semitones=7,
            tr_interval_hint="Tam + Tam + Bakiye/Mücenneb + Tam -> 7 yarım ton",
            description="Çargâh ve Mahur makamlarında beşli eksen.",
        ),
        "Buselik Beşlisi": TetrachordPentachordDef(
            name="Buselik Beşlisi",
            category="Beşli",
            midi_steps=[2, 1, 2, 2],
            span_semitones=7,
            tr_interval_hint="Tam + Bakiye + Tam + Tam -> 7 yarım ton",
            description="Buselik ve Nihavent dizilerinde beşli yapı.",
        ),
        "Kürdî Beşlisi": TetrachordPentachordDef(
            name="Kürdî Beşlisi",
            category="Beşli",
            midi_steps=[1, 2, 2, 2],
            span_semitones=7,
            tr_interval_hint="Bakiye + Tam + Tam + Tam -> 7 yarım ton",
            description="Kürdî ve ilgili geçkilerde beşli yapı.",
        ),
        "Rast Beşlisi": TetrachordPentachordDef(
            name="Rast Beşlisi",
            category="Beşli",
            midi_steps=[2, 2, 1, 2],
            span_semitones=7,
            tr_interval_hint="Tam + Küçük Mücenneb + Küçük Mücenneb + Tam -> 7 yarım ton",
            description="Rast makamının temel beşli çatısı.",
        ),
        "Hüseyni Beşlisi": TetrachordPentachordDef(
            name="Hüseyni Beşlisi",
            category="Beşli",
            midi_steps=[2, 1, 2, 2],
            span_semitones=7,
            tr_interval_hint="Uşşak dörtlüsü + Tam ses (Hüseyni/Neva ekseni) -> 7 yarım ton",
            description="Hüseyni, Uşşak ve Beyati seyirlerinde 5. dereceye uzanan beşli yapı.",
        ),
        "Hicaz Beşlisi": TetrachordPentachordDef(
            name="Hicaz Beşlisi",
            category="Beşli",
            midi_steps=[1, 3, 1, 2],
            span_semitones=7,
            tr_interval_hint="Hicaz dörtlüsü + Tam ses -> 7 yarım ton",
            description="Hicaz ailesinde genişletilmiş beşli kalıp.",
        ),
    }


def build_makam_catalog() -> Dict[str, MakamProfile]:
    lib = build_dortlu_besli_library()
    return {
        "Uşşak": MakamProfile(
            name="Uşşak",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 2, 3, 5, 7, 8, 10, 12, 14, 15, 17],
            seyir_character="Çıkıcı / Uşşak Dörtlüsü + Hüseyni Beşlisi Eksenli",
            patterns=[lib["Uşşak Dörtlüsü"], lib["Hüseyni Beşlisi"], lib["Buselik Dörtlüsü"]],
            alteration_hint="Dügah üzerinde Uşşak dörtlüsü ve Neva/Hüseyni yönelimli beşli kalıplar",
            notes="Seçilen Uşşak makamı için kelime pencerelerinde Uşşak dörtlüsü ve Hüseyni/Buselik kalıpları aranır.",
        ),
        "Beyati": MakamProfile(
            name="Beyati",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 2, 3, 5, 7, 8, 10, 12, 14, 15, 17],
            seyir_character="İnici-Çıkıcı / Üst Bölge ve Dörtlü-Beşli Eksenli",
            patterns=[lib["Uşşak Dörtlüsü"], lib["Hüseyni Beşlisi"], lib["Çargâh Dörtlüsü"]],
            alteration_hint="Uşşak ile aynı ses sahasında inici-çıkıcı hareket ve üst dörtlü/beşli bağlantıları",
            notes="Seçilen Beyati makamı için kelime pencerelerindeki dörtlü ve beşli yapılar incelenir.",
        ),
        "Hüseyni": MakamProfile(
            name="Hüseyni",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 2, 3, 5, 7, 9, 10, 12, 14, 15, 17],
            seyir_character="İnici-Çıkıcı / Hüseyni Beşlisi + Uşşak Dörtlüsü",
            patterns=[lib["Hüseyni Beşlisi"], lib["Uşşak Dörtlüsü"], lib["Rast Beşlisi"]],
            alteration_hint="Hüseyni beşlisi ve tiz bölgede dörtlü/beşli eklemleri",
            notes="Seçilen Hüseyni makamı için kelime geçişlerindeki beşli ve dörtlü kalıplar belirlenir.",
        ),
        "Hicaz": MakamProfile(
            name="Hicaz",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 1, 4, 5, 7, 8, 10, 12, 13, 16, 17],
            seyir_character="İnici-Çıkıcı / Hicaz Dörtlüsü ve Beşlisi",
            patterns=[lib["Hicaz Dörtlüsü"], lib["Hicaz Beşlisi"], lib["Zengûle Dörtlüsü"], lib["Buselik Dörtlüsü"]],
            alteration_hint="Artık ikili içeren Hicaz dörtlüsü/beşlisi ve üst/alt eklem dörtlüleri",
            notes="Seçilen Hicaz makamı için kelime pencerelerindeki dörtlü ve beşli kalıplar sınanır.",
        ),
        "Rast": MakamProfile(
            name="Rast",
            default_tonic_midi=67,
            default_tonic_name="Sol4 (Rast)",
            scale_degrees_semitones=[0, 2, 4, 5, 7, 9, 11, 12, 14, 16, 17],
            seyir_character="Çıkıcı / Rast Beşlisi + Çargâh/Rast Dörtlüsü",
            patterns=[lib["Rast Beşlisi"], lib["Rast Dörtlüsü"], lib["Çargâh Beşlisi"], lib["Çargâh Dörtlüsü"]],
            alteration_hint="Rast beşlisi üzerinde Rast veya Çargâh dörtlüsü birleşimi",
            notes="Seçilen Rast makamı için kelime aralıklarındaki beşli ve dörtlü kalıplar tespit edilir.",
        ),
        "Kürdi": MakamProfile(
            name="Kürdi",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 1, 3, 5, 7, 8, 10, 12, 13, 15, 17],
            seyir_character="Çıkıcı-İnici / Kürdî Dörtlüsü ve Beşlisi",
            patterns=[lib["Kürdî Dörtlüsü"], lib["Kürdî Beşlisi"], lib["Buselik Dörtlüsü"]],
            alteration_hint="1. dereceden itibaren yarım-tam-tam yürüyüşlü Kürdî dörtlüsü/beşlisi",
            notes="Seçilen Kürdi makamı için kelime pencerelerindeki dörtlü ve beşli yapılar analiz edilir.",
        ),
        "Buselik": MakamProfile(
            name="Buselik",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 2, 3, 5, 7, 9, 11, 12, 14, 15, 17],
            seyir_character="Çıkıcı / Buselik Beşlisi + Kürdî/Buselik Dörtlüsü",
            patterns=[lib["Buselik Beşlisi"], lib["Buselik Dörtlüsü"], lib["Kürdî Dörtlüsü"]],
            alteration_hint="Buselik beşlisi ve üst/alt dörtlü eklemleri",
            notes="Seçilen Buselik makamı için kelime pencerelerindeki beşli ve dörtlü kalıplar tespit edilir.",
        ),
        "Çargâh": MakamProfile(
            name="Çargâh",
            default_tonic_midi=60,
            default_tonic_name="Do4 (Çargâh)",
            scale_degrees_semitones=[0, 2, 4, 5, 7, 9, 11, 12, 14, 16, 17],
            seyir_character="Çıkıcı / Çargâh Beşlisi + Çargâh Dörtlüsü",
            patterns=[lib["Çargâh Beşlisi"], lib["Çargâh Dörtlüsü"], lib["Rast Beşlisi"]],
            alteration_hint="Çargâh beşlisi ve dörtlü kalıpları",
            notes="Seçilen Çargâh makamı için kelime aralıklarındaki dörtlü ve beşli kalıplar incelenir.",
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
        "Coğrafi Öge": ThemeRule(
            theme_name="Coğrafi Öge",
            stems=[
                "gesi", "çankırı", "amasya", "ordu", "harput", "kırşehir", "kastamonu", "ankara", "konya",
                "sivas", "erzurum", "trabzon", "giresun", "rize", "diyarbakır", "urfa", "antep", "adana",
                "izmir", "istanbul", "bursa", "edirne", "köy", "şehir", "kent", "bozkır", "kıyı", "sahil", "vadi", "tepe",
            ],
            ambiguity_notes={
                "gesi": "Yöresel yer adı (Gesi) bağlamına göre Coğrafi Öge olarak değerlendirilmelidir."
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
        return ["Eşleşme Yok"], amb_notes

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
        return ["Eşleşme Yok"], amb_notes
    return matched, amb_notes


def extract_words_from_lyrics(lyrics_text: str) -> List[Tuple[int, int, str]]:
    items: List[Tuple[int, int, str]] = []
    pos = 0
    for line_idx, line in enumerate(lyrics_text.splitlines(), start=1):
        for tok in re.findall(r"[A-Za-zçğıöşüÇĞİÖŞÜâîûÂÎÛ-]+", line):
            clean = tok.strip("-")
            if len(normalize_tr_word(clean)) >= 2:
                pos += 1
                items.append((pos, line_idx, clean))
    return items


def detect_dortlu_besli(
    window_notes: List[NoteEvent],
    makam_profile: MakamProfile,
    full_library: Dict[str, TetrachordPentachordDef],
    search_all_library: bool = False,
) -> Tuple[str, str, int, str]:
    """
    Kelime penceresindeki notaların aralık ve ses genişliğine göre
    seçilen makamın dörtlü/beşli kalıplarını (ve istenirse tüm kütüphaneyi) sınar.
    """
    if not window_notes:
        return "Tespit Edilemedi", "-", 0, "Pencerede nota bulunamadı."

    midis = [int(round(n.pitch_midi)) for n in window_notes]
    span = max(midis) - min(midis)
    seq_steps = [abs(midis[i] - midis[i - 1]) for i in range(1, len(midis)) if abs(midis[i] - midis[i - 1]) > 0]
    unique_sorted = sorted(set(midis))
    rel_semitones = [p - unique_sorted[0] for p in unique_sorted]

    candidate_patterns = list(full_library.values()) if search_all_library else makam_profile.patterns

    best_pat: Optional[TetrachordPentachordDef] = None
    best_score = -1.0
    best_note = ""

    for pat in candidate_patterns:
        cum_degrees = [0]
        acc = 0
        for stp in pat.midi_steps:
            acc += stp
            cum_degrees.append(acc)

        span_diff = abs(span - pat.span_semitones)
        span_score = max(0.0, 1.0 - (span_diff / 5.0))

        if seq_steps:
            seq_hits = sum(1 for s in seq_steps if s in pat.midi_steps)
            seq_score = seq_hits / len(seq_steps)
        else:
            seq_score = 0.0

        if rel_semitones:
            deg_hits = sum(1 for d in rel_semitones if any(abs(d - cd) <= 1 for cd in cum_degrees))
            deg_score = deg_hits / len(rel_semitones)
        else:
            deg_score = 0.0

        score = 0.40 * span_score + 0.35 * seq_score + 0.25 * deg_score
        if score > best_score:
            best_score = score
            best_pat = pat
            best_note = (
                f"Genişlik: {span} yarım ton (hedef {pat.span_semitones}) | "
                f"Adımlar: {seq_steps or ['-']} | {pat.tr_interval_hint}"
            )

    score_pct = int(round(max(0.0, min(1.0, best_score)) * 100))

    if span <= 2 and len(unique_sorted) <= 2:
        return (
            f"Dar Aralık ({span} y.t.)",
            "Kısa Aralık",
            score_pct,
            "Dörtlü/beşli sınırına ulaşmayan dar aralık; pencere genişletilerek tekrar bakılabilir.",
        )

    if best_pat is None:
        return "Belirgin Kalıp Yok", "-", 0, "Kalıp bulunamadı."

    if score_pct >= 55:
        return best_pat.name, best_pat.category, score_pct, best_note

    fallback_cat = "Beşli" if span >= 6 else ("Dörtlü" if span >= 4 else "Dar Aralık")
    return f"Yaklaşık {best_pat.name}", fallback_cat, score_pct, f"Kısmi uyum — {best_note}"


def build_word_contour_dataframe(
    lyrics_text: str,
    notes: List[NoteEvent],
    makam_profile: MakamProfile,
    full_library: Dict[str, TetrachordPentachordDef],
    lexicon: Dict[str, ThemeRule],
    approved_map: Dict[str, str],
    window_mode: str = "Genişletilmiş Pencere (±1 Nota)",
    search_all_library: bool = False,
) -> Tuple[pd.DataFrame, List[str]]:
    words = extract_words_from_lyrics(lyrics_text)
    amb_warnings: List[str] = []
    rows: List[Dict] = []

    has_note_lyrics = any(n.lyric.strip() for n in notes)
    total_words = max(1, len(words))
    total_notes = max(1, len(notes))

    for idx, (word_order, line_no, word_str) in enumerate(words):
        suggested_list, word_amb = suggest_themes_for_word(word_str, lexicon)
        for w_note in word_amb:
            msg = f"Satır {line_no} ({word_str}): {w_note}"
            if msg not in amb_warnings:
                amb_warnings.append(msg)

        key = f"{word_order}:{normalize_tr_word(word_str)}"
        default_theme = suggested_list[0]
        approved_theme = approved_map.get(key, default_theme)

        if has_note_lyrics:
            matched_indices = [
                i
                for i, n in enumerate(notes)
                if normalize_tr_word(word_str) and normalize_tr_word(word_str) in normalize_tr_word(n.lyric)
            ]
            if not matched_indices:
                start_i = min(total_notes - 1, int((idx / total_words) * total_notes))
                end_i = max(start_i + 1, min(total_notes, int(((idx + 1) / total_words) * total_notes)))
                matched_indices = list(range(start_i, end_i))
        else:
            start_i = min(total_notes - 1, int((idx / total_words) * total_notes))
            end_i = max(start_i + 1, min(total_notes, int(((idx + 1) / total_words) * total_notes)))
            matched_indices = list(range(start_i, end_i))

        if window_mode == "Genişletilmiş Pencere (±1 Nota)":
            first_i = max(0, matched_indices[0] - 1)
            last_i = min(total_notes - 1, matched_indices[-1] + 1)
            window_notes = notes[first_i : last_i + 1]
        elif window_mode == "Geniş Pencere (±2 Nota)":
            first_i = max(0, matched_indices[0] - 2)
            last_i = min(total_notes - 1, matched_indices[-1] + 2)
            window_notes = notes[first_i : last_i + 1]
        else:
            window_notes = [notes[i] for i in matched_indices] or [notes[-1]]

        midis = [n.pitch_midi for n in window_notes]
        mean_midi = round(sum(midis) / len(midis), 2)
        min_midi = round(min(midis), 2)
        max_midi = round(max(midis), 2)
        span_semitones = round(max_midi - min_midi, 2)
        net_delta = round(midis[-1] - midis[0], 2)

        if net_delta > 0.75 and span_semitones >= 1.5:
            contour_label = "Çıkıcı (↗)"
        elif net_delta < -0.75 and span_semitones >= 1.5:
            contour_label = "İnici (↘)"
        elif span_semitones >= 2.0:
            contour_label = "Dalgalı / Kemerli (⌒)"
        else:
            contour_label = "Durağan / Yatay (→)"

        pat_name, pat_cat, pat_score, pat_note = detect_dortlu_besli(
            window_notes,
            makam_profile=makam_profile,
            full_library=full_library,
            search_all_library=search_all_library,
        )

        rows.append(
            {
                "Sıra": word_order,
                "Satır": line_no,
                "Kelime": word_str,
                "Sözlük Önerisi": ", ".join(suggested_list),
                "Onaylanan Tema": approved_theme,
                "Ezgisel Kontur": contour_label,
                "Dörtlü / Beşli": pat_name,
                "Tür": pat_cat,
                "Uyum (%)": pat_score,
                "Ortalama MIDI": mean_midi,
                "Genişlik (Yarım Ton)": span_semitones,
                "Net Yön Değişimi": net_delta,
                "Pencere Notaları": ", ".join(n.pitch_name for n in window_notes),
                "Kalıp Notu": pat_note,
            }
        )

    if not rows:
        return pd.DataFrame(), amb_warnings
    return pd.DataFrame(rows), amb_warnings


def parse_musicxml_bytes(xml_bytes: bytes) -> Tuple[List[NoteEvent], Optional[str]]:
    root = ET.fromstring(xml_bytes)

    work_title_el = root.find(".//work/work-title")
    movement_title_el = root.find(".//movement-title")
    title = None
    if work_title_el is not None and work_title_el.text and work_title_el.text.strip():
        title = work_title_el.text.strip()
    elif movement_title_el is not None and movement_title_el.text and movement_title_el.text.strip():
        title = movement_title_el.text.strip()

    part = root.find(".//part")
    if part is None:
        raise ValueError("MusicXML dosyasında <part> öğesi bulunamadı.")

    notes: List[NoteEvent] = []
    current_onset = 0.0
    divisions = 1.0

    for measure in part.findall("measure"):
        div_el = measure.find("attributes/divisions")
        if div_el is not None and div_el.text:
            try:
                divisions = max(1.0, float(div_el.text.strip()))
            except ValueError:
                pass

        beat_pos_in_measure = 0.0
        for child in list(measure):
            if child.tag == "backup":
                dur_el = child.find("duration")
                if dur_el is not None and dur_el.text:
                    q_dur = float(dur_el.text.strip()) / divisions
                    current_onset = max(0.0, current_onset - q_dur)
                    beat_pos_in_measure = max(0.0, beat_pos_in_measure - q_dur)
                continue

            if child.tag == "forward":
                dur_el = child.find("duration")
                if dur_el is not None and dur_el.text:
                    q_dur = float(dur_el.text.strip()) / divisions
                    current_onset += q_dur
                    beat_pos_in_measure += q_dur
                continue

            if child.tag != "note":
                continue

            is_chord = child.find("chord") is not None
            is_rest = child.find("rest") is not None

            dur_el = child.find("duration")
            q_dur = max(0.05, float(dur_el.text.strip()) / divisions) if (dur_el is not None and dur_el.text) else 1.0
            note_start = (current_onset - q_dur) if is_chord else current_onset

            beat_strength = (
                1.5 if beat_pos_in_measure < 0.05 else (1.2 if abs(beat_pos_in_measure % 1.0) < 0.05 else 0.9)
            )

            lyric_parts: List[str] = []
            for lyric_el in child.findall("lyric"):
                text_el = lyric_el.find("text")
                if text_el is not None and text_el.text and text_el.text.strip():
                    lyric_parts.append(text_el.text.strip())

            if not is_rest:
                pitch_el = child.find("pitch")
                if pitch_el is not None:
                    step_el = pitch_el.find("step")
                    oct_el = pitch_el.find("octave")
                    alter_el = pitch_el.find("alter")

                    if step_el is not None and step_el.text and oct_el is not None and oct_el.text:
                        step = step_el.text.strip().upper()
                        octave = int(oct_el.text.strip())
                        alter = float(alter_el.text.strip()) if (alter_el is not None and alter_el.text) else 0.0
                        midi_val = (octave + 1) * 12 + STEP_TO_SEMITONE.get(step, 0) + alter
                        notes.append(
                            NoteEvent(
                                pitch_midi=midi_val,
                                pitch_name=midi_to_tr_name(midi_val),
                                onset=round(note_start, 3),
                                duration=round(q_dur, 3),
                                beat_strength=beat_strength,
                                lyric=" ".join(lyric_parts),
                            )
                        )

            if not is_chord:
                current_onset += q_dur
                beat_pos_in_measure += q_dur

    if not notes:
        raise ValueError("MusicXML dosyasında analiz edilebilir nota bulunamadı.")

    return notes, title


def sample_melody() -> List[NoteEvent]:
    raw = [
        (76, "Mi5", 0.0, 1.0, 1.5, "Gesi"),
        (74, "Re5", 1.0, 1.0, 1.0, "bağlarında"),
        (72, "Do5", 2.0, 1.0, 1.2, "dolanıyorum"),
        (71, "Si4", 3.0, 1.0, 1.0, "Yitirdim"),
        (76, "Mi5", 4.0, 1.5, 1.5, "yârimi"),
        (77, "Fa5", 5.5, 0.5, 1.0, "aranıyorum"),
        (76, "Mi5", 6.0, 1.0, 1.3, "Bir gül"),
        (74, "Re5", 7.0, 1.0, 1.0, "dağlara"),
        (72, "Do5", 8.0, 1.0, 1.2, "düşmüşüm"),
        (71, "Si4", 9.0, 1.0, 1.0, "Gurbet elde"),
        (69, "La4", 10.0, 2.0, 1.6, "sabırla"),
    ]
    return [NoteEvent(m, name, onset, dur, beat, lyr) for m, name, onset, dur, beat, lyr in raw]


def sample_lyrics() -> str:
    return (
        "Gesi bağlarında dolanıyorum\n"
        "Yitirdim yârimi aranıyorum\n"
        "Bir gül için dağlara düşmüşüm\n"
        "Gurbet elde sabırla bekliyorum"
    )


def enrich_notes(notes: List[NoteEvent]) -> List[NoteEvent]:
    enriched: List[NoteEvent] = []
    prev_midi: Optional[float] = None
    for n in notes:
        interval = None if prev_midi is None else round(n.pitch_midi - prev_midi, 2)
        enriched.append(
            NoteEvent(
                pitch_midi=n.pitch_midi,
                pitch_name=n.pitch_name or midi_to_tr_name(n.pitch_midi),
                onset=n.onset,
                duration=max(0.01, n.duration),
                beat_strength=max(0.1, n.beat_strength),
                interval_from_prev=interval,
                lyric=n.lyric,
            )
        )
        prev_midi = n.pitch_midi
    return enriched


st.title("🎵 TürküAnaliz — Seçilen Makama Göre Tematik Kontur ve Dörtlü/Beşli Analizi")
st.caption("Makam seçimi sizde: tematik kelimelerin ezgisel konturu yanında makamsal dörtlü ve beşli tespiti.")

full_library = build_dortlu_besli_library()
catalog = build_makam_catalog()

if "theme_lexicon" not in st.session_state:
    st.session_state.theme_lexicon = build_default_theme_lexicon()
if "approved_themes" not in st.session_state:
    st.session_state.approved_themes = {}
if "lyrics_text" not in st.session_state:
    st.session_state.lyrics_text = sample_lyrics()

theme_options = list(st.session_state.theme_lexicon.keys()) + ["Diğer", "Eşleşme Yok"]

with st.sidebar:
    st.header("1. Makam ve Nota Penceresi")
    uploaded_file = st.file_uploader("MusicXML (.xml / .musicxml) Yükle", type=["xml", "musicxml"])
    selected_makam_name = st.selectbox(
        "Makam Seçin",
        options=list(catalog.keys()),
        index=0,
    )
    window_mode = st.selectbox(
        "Kelime Nota Penceresi",
        options=[
            "Genişletilmiş Pencere (±1 Nota)",
            "Geniş Pencere (±2 Nota)",
            "Yalnızca Kelimeye Karşılık Gelen Notalar",
        ],
        index=0,
    )
    search_all_library = st.checkbox(
        "Geçkiler için tüm dörtlü/beşli kütüphanesinde de ara",
        value=False,
    )

    st.divider()
    st.header("2. Tematik Sözlük Düzenleyici")
    edit_theme = st.selectbox("Düzenlenecek Tema", list(st.session_state.theme_lexicon.keys()))
    current_stems_str = ", ".join(st.session_state.theme_lexicon[edit_theme].stems)
    new_stems_str = st.text_area(
        "Kök / Gövde Sözcükler (virgülle ayırın)",
        value=current_stems_str,
        height=110,
        key=f"stems_area_{edit_theme}",
    )
    if st.button("Sözlük Temasını Güncelle", use_container_width=True):
        parsed_stems = [s.strip() for s in new_stems_str.split(",") if s.strip()]
        st.session_state.theme_lexicon[edit_theme].stems = parsed_stems
        st.success(f"{edit_theme} teması güncellendi.")

try:
    source_label = "Yerleşik Örnek Ezgi"
    if uploaded_file is not None:
        notes, xml_title = parse_musicxml_bytes(uploaded_file.getvalue())
        source_label = f"Yüklenen Dosya: {uploaded_file.name}" + (f" — {xml_title}" if xml_title else "")
    else:
        notes = sample_melody()

    enriched = enrich_notes(notes)
    active_profile = catalog[selected_makam_name]

    st.info(
        f"**Aktif Kaynak:** {source_label} | **Seçilen Makam:** **{active_profile.name}** "
        f"({active_profile.default_tonic_name}) | **Toplam Nota:** {len(enriched)}"
    )

    c1, c2, c3 = st.columns(3)
    c1.metric("Seçilen Makam", active_profile.name)
    c2.metric("Referans Durak", active_profile.default_tonic_name)
    c3.metric("Makam Dörtlü / Beşli Sayısı", str(len(active_profile.patterns)))

    with st.expander(f"{active_profile.name} Makamı — Kullanılan Dörtlü ve Beşli Kalıplar", expanded=False):
        st.write(f"**Seyir Yapısı:** {active_profile.seyir_character}")
        st.write(f"**Kuramsal Not:** {active_profile.alteration_hint}")
        pat_rows = [
            {
                "Kalıp Adı": p.name,
                "Tür": p.category,
                "Yarım Ton Adımları": " - ".join(str(x) for x in p.midi_steps),
                "Genişlik (Yarım Ton)": p.span_semitones,
                "Türk Müziği Aralık Karakteri": p.tr_interval_hint,
                "Açıklama": p.description,
            }
            for p in active_profile.patterns
        ]
        st.dataframe(pat_rows, use_container_width=True, hide_index=True)

    st.divider()

    st.subheader("1. Türkü Metni Girişi ve Tematik Onay")
    lyrics_input = st.text_area(
        "Türkü Metnini Yazın veya Düzenleyin",
        value=st.session_state.lyrics_text,
        height=135,
    )
    st.session_state.lyrics_text = lyrics_input

    words_list = extract_words_from_lyrics(lyrics_input)

    col_btn, col_filter = st.columns([1, 2])
    if col_btn.button("Sözlük Önerilerini Onayla", use_container_width=True):
        for w_order, _, w_str in words_list:
            sugg, _ = suggest_themes_for_word(w_str, st.session_state.theme_lexicon)
            key = f"{w_order}:{normalize_tr_word(w_str)}"
            st.session_state.approved_themes[key] = sugg[0]
            st.session_state[f"approve_select_{w_order}_{normalize_tr_word(w_str)}"] = sugg[0]
        st.rerun()

    only_thematic_filter = col_filter.checkbox(
        "Kontur ve dörtlü/beşli görünümünde yalnızca tematik kelimeleri göster (Eşleşme Yok hariç)",
        value=False,
    )

    if words_list:
        grid_cols = st.columns(3)
        for idx, (w_order, line_no, w_str) in enumerate(words_list):
            sugg_list, _ = suggest_themes_for_word(w_str, st.session_state.theme_lexicon)
            auto_pick = sugg_list[0]
            key = f"{w_order}:{normalize_tr_word(w_str)}"
            widget_key = f"approve_select_{w_order}_{normalize_tr_word(w_str)}"
            current_choice = st.session_state.approved_themes.get(key, auto_pick)
            if widget_key not in st.session_state and current_choice in theme_options:
                st.session_state[widget_key] = current_choice

            with grid_cols[idx % 3]:
                picked = st.selectbox(
                    f"#{w_order} (S.{line_no}) — **{w_str}** [{auto_pick}]",
                    options=theme_options,
                    key=widget_key,
                )
                st.session_state.approved_themes[key] = picked

    df_contour, amb_warnings = build_word_contour_dataframe(
        lyrics_input,
        enriched,
        makam_profile=active_profile,
        full_library=full_library,
        lexicon=st.session_state.theme_lexicon,
        approved_map=st.session_state.approved_themes,
        window_mode=window_mode,
        search_all_library=search_all_library,
    )

    if amb_warnings:
        for warn in amb_warnings:
            st.caption(f"⚠️ {warn}")

    st.divider()
    st.subheader(f"2. Ezgisel Kontur ve {active_profile.name} Dörtlü / Beşli Tespiti")

    if not df_contour.empty:
        view_df = df_contour.copy()
        if only_thematic_filter:
            view_df = view_df[view_df["Onaylanan Tema"] != "Eşleşme Yok"].reset_index(drop=True)

        if view_df.empty:
            st.info("Filtre kriterine uyan tematik kelime bulunamadı. Filtreyi kapatıp tüm kelimeleri görebilirsiniz.")
        else:
            left_col, right_col = st.columns([1.3, 1.05])

            with left_col:
                st.markdown("**Tematik Kelime Ezgisel Konturu**")
                contour_cols = [
                    "Sıra",
                    "Satır",
                    "Kelime",
                    "Onaylanan Tema",
                    "Ezgisel Kontur",
                    "Ortalama MIDI",
                    "Net Yön Değişimi",
                    "Pencere Notaları",
                ]
                st.dataframe(view_df[contour_cols], use_container_width=True, hide_index=True)

            with right_col:
                st.markdown(f"**{active_profile.name} — Dörtlü / Beşli Tespiti**")
                pattern_cols = [
                    "Kelime",
                    "Onaylanan Tema",
                    "Dörtlü / Beşli",
                    "Tür",
                    "Uyum (%)",
                    "Genişlik (Yarım Ton)",
                ]
                st.dataframe(view_df[pattern_cols], use_container_width=True, hide_index=True)

            with st.expander("Tespit Edilen Dörtlü / Beşli Kalıp Ayrıntıları"):
                st.dataframe(
                    view_df[["Kelime", "Onaylanan Tema", "Dörtlü / Beşli", "Pencere Notaları", "Kalıp Notu"]],
                    use_container_width=True,
                    hide_index=True,
                )

            g1, g2 = st.columns(2)
            with g1:
                st.markdown("**Kelime Sırasına Göre Ezgisel Kontur (Ortalama MIDI)**")
                chart_df = view_df.set_index("Kelime")[["Ortalama MIDI", "Genişlik (Yarım Ton)"]]
                st.line_chart(chart_df, use_container_width=True)

            with g2:
                st.markdown("**Temalara Göre Ortalama MIDI ve Dörtlü/Beşli Uyumu (%)**")
                theme_summary = (
                    view_df.groupby("Onaylanan Tema", as_index=False)
                    .agg(
                        Kelime_Sayisi=("Kelime", "count"),
                        Ortalama_MIDI=("Ortalama MIDI", "mean"),
                        Ortalama_Uyum=("Uyum (%)", "mean"),
                    )
                    .round(2)
                )
                st.bar_chart(
                    theme_summary.set_index("Onaylanan Tema")[["Ortalama_MIDI", "Ortalama_Uyum"]],
                    use_container_width=True,
                )
                st.dataframe(theme_summary, use_container_width=True, hide_index=True)
    else:
        st.info("Analiz edilecek en az iki harfli bir kelime girin.")

    with st.expander("Ayrıştırılan Nota Olaylarını Görüntüle"):
        note_rows = [
            {
                "Sıra": idx + 1,
                "Nota": n.pitch_name,
                "MIDI": n.pitch_midi,
                "Başlangıç": n.onset,
                "Süre": n.duration,
                "Öncekinden Aralık": n.interval_from_prev if n.interval_from_prev is not None else "-",
                "Hece/Söz": n.lyric or "-",
            }
            for idx, n in enumerate(enriched)
        ]
        st.dataframe(note_rows, use_container_width=True, hide_index=True)

except Exception as exc:
    st.error("Analiz sırasında bir hata oluştu:")
    st.exception(exc)
