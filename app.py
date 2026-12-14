from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import streamlit as st

# ---------------------------------------------------------------------------
# 1. SAYFA AYARLARI (HER ZAMAN EN ÜSTTE)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="TürküAnaliz — Makam, Seyir ve Tematik Analiz",
    page_icon="🎵",
    layout="wide",
)


# ---------------------------------------------------------------------------
# 2. VERİ YAPILARI, MAKAM KATALOĞU VE TEMATİK SÖZLÜK
# ---------------------------------------------------------------------------
@dataclass
class NoteEvent:
    """Tek bir nota veya ses olayını temsil eder."""
    pitch_midi: float
    pitch_name: str
    onset: float
    duration: float
    beat_strength: float = 1.0
    interval_from_prev: Optional[float] = None


@dataclass
class MakamProfile:
    """Arel-Ezgi-Uzdilek yaklaşımı ve seyir kurallarına göre makam tanımı."""
    name: str
    default_tonic_midi: int
    default_tonic_name: str
    scale_degrees_semitones: List[int]
    dominant_degrees: List[int]
    cadence_degrees: List[int]
    leading_tone_degrees: List[int]
    seyir_type: str               # "cikici" | "inici" | "inici-cikici"
    seyir_band_min_deg: int
    seyir_band_max_deg: int
    characteristic_intervals: List[int]
    alteration_hint: str = ""
    notes: str = ""


@dataclass
class ThemeRule:
    """Bir tema için kök/gövde sözcükler ve çok anlamlılık notları."""
    theme_name: str
    stems: List[str]
    ambiguity_notes: Dict[str, str] = field(default_factory=dict)


NOTE_NAMES_TR = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
STEP_TO_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi_to_tr_name(midi_val: float) -> str:
    """MIDI numarasını (ör. 69 -> La4) Türkçe nota adına çevirir."""
    m_int = int(round(midi_val))
    octave = (m_int // 12) - 1
    pc = m_int % 12
    return f"{NOTE_NAMES_TR[pc]}{octave}"


def build_makam_catalog() -> Dict[str, MakamProfile]:
    """Uşşak, Beyati, Hüseyni ve Hicaz makamları için kuramsal katalog."""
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
    """Türkü metinleri için varsayılan tematik sınıflandırma sözlüğü."""
    return {
        "Sevgi / Aşk": ThemeRule(
            theme_name="Sevgi / Aşk",
            stems=["sev", "yar", "yâr", "aşk", "gönül", "gül", "bülbül", "can", "özle", "hasret", "viran", "deli"],
            ambiguity_notes={
                "gül": "'Gül' hem sevgi/aşk imgesi hem de fiil ('gülmek') veya bitki adı olabilir; bağlama bakın."
            },
        ),
        "Ayrılık / Gurbet": ThemeRule(
            theme_name="Ayrılık / Gurbet",
            stems=["gurbet", "ayrıl", "yol", "uzak", "sıla", "hasret", "göç", "turna", "el", "kader", "felek"],
            ambiguity_notes={
                "el": "'Gurbet el' anlamındaki 'el' ile 'insan eli / yabancı' anlamı bağlama göre ayrışır."
            },
        ),
        "Doğa / Mekân": ThemeRule(
            theme_name="Doğa / Mekân",
            stems=["dağ", "bağ", "bahçe", "su", "ırmak", "çay", "ova", "yayla", "taş", "kar", "rüzgar", "yel", "orman", "kuş"],
            ambiguity_notes={
                "bağ": "'Gesi bağları' gibi mekân/bağlam yanında 'bağlama' veya 'bağlamak' ile karışabilir."
            },
        ),
        "İnanç / Sabır": ThemeRule(
            theme_name="İnanç / Sabır",
            stems=["hak", "allah", "pir", "kul", "sabır", "sabret", "dua", "kader", "nasip", "zulüm", "zülüm", "ah", "yan"],
            ambiguity_notes={
                "zulüm": "'Zulüm / zülüm' imla farkı ve cümle bağlamına göre dikkatle değerlendirilmelidir.",
                "yan": "'Yanmak' (mecaz/hasret/iç yanması) ile 'yan' (taraf/kenar) ayrıştırılmalıdır.",
            },
        ),
    }


# ---------------------------------------------------------------------------
# 3. TÜRKÇE METİN NORMALİZASYONU VE TEMATİK ANALİZ MOTORU
# ---------------------------------------------------------------------------
def normalize_tr_word(token: str) -> str:
    """Türkçe sözcüğü küçük harfe çevirip temel noktalama/şapka uyumu sağlar."""
    w = token.strip().lower()
    w = re.sub(r"[^a-zçğıöşüâîû0-9'-]", "", w)
    return w


def stem_variants(stem: str) -> List[str]:
    """
    Kök/gövde için temel ses değişimlerini (ör. ünsüz yumuşaması: dağ->dağ/dağı,
    gönül->gönl-, sabır->sabr-) dikkate alan ön-ek adayları üretir.
    """
    s = normalize_tr_word(stem)
    if not s:
        return []
    variants = {s}
    # Ünlü düşmesi / yumuşama yaklaşımları
    if len(s) >= 4 and s[-2] in "aeıioöuü" and s[-1] in "lrnm":
        # Örn: gönül -> gönl, sabır -> sabr, burun -> burn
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


def classify_lyrics_themes(
    lyrics_text: str,
    lexicon: Dict[str, ThemeRule],
) -> Tuple[List[Dict], List[Dict], List[str]]:
    """
    Türkü metnini sözcük düzeyinde tarayarak:
    1) Tema skorları ve eşleşen sözcükleri,
    2) Satır/sözcük bazlı sınıflandırma kayıtlarını (bulunamayanlar 'Otomatik Tema'ya düşer),
    3) Çok anlamlılık uyarılarını döndürür.
    """
    lines = [ln.strip() for ln in lyrics_text.splitlines() if ln.strip()]
    theme_hits: Dict[str, List[str]] = {t: [] for t in lexicon}
    theme_hits["Otomatik Tema"] = []
    ambiguity_warnings: List[str] = []
    token_records: List[Dict] = []

    for line_idx, line in enumerate(lines, start=1):
        raw_tokens = re.findall(r"[A-Za-zçğıöşüÇĞİÖŞÜâîûÂÎÛ']+", line)
        for tok in raw_tokens:
            norm = normalize_tr_word(tok)
            if len(norm) < 2:
                continue

            matched_themes: List[str] = []
            for theme_name, rule in lexicon.items():
                for stem in rule.stems:
                    for var in stem_variants(stem):
                        if norm == var or norm.startswith(var):
                            if theme_name not in matched_themes:
                                matched_themes.append(theme_name)
                            theme_hits[theme_name].append(tok)
                            if stem in rule.ambiguity_notes:
                                msg = f"Satır {line_idx} ('{tok}'): {rule.ambiguity_notes[stem]}"
                                if msg not in ambiguity_warnings:
                                    ambiguity_warnings.append(msg)
                            break

            if not matched_themes:
                matched_themes = ["Otomatik Tema"]
                theme_hits["Otomatik Tema"].append(tok)

            token_records.append(
                {
                    "Satır": line_idx,
                    "Sözcük": tok,
                    "Atanan Tema(lar)": ", ".join(matched_themes),
                }
            )

    total_classified = max(1, sum(len(v
