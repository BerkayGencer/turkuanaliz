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


# ---------------------------------------------------------------------------
# 3. TÜRKÇE METİN NORMALİZASYONU VE TEMATİK ANALİZ MOTORU
# ---------------------------------------------------------------------------
def normalize_tr_word(token: str) -> str:
    """Türkçe sözcüğü küçük harfe çevirip temel noktalama/şapka uyumu sağlar."""
    w = token.strip().lower()
    w = re.sub(r"[^a-zçğıöşüâîû0-9'-]", "", w)
    return w


def stem_variants(stem: str) -> List[str]:
    """Kök/gövde için temel ünlü düşmesi ve ünsüz yumuşaması varyantlarını üretir."""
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


def classify_lyrics_themes(
    lyrics_text: str,
    lexicon: Dict[str, ThemeRule],
) -> Tuple[List[Dict], List[Dict], List[str]]:
    """Türkü metnini sözcük düzeyinde tarayarak tema özeti ve kayıtları üretir."""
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
                                msg = f"Satır {line_idx} ({tok}): {rule.ambiguity_notes[stem]}"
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

    total_classified = max(1, sum(len(v) for k, v in theme_hits.items() if k != "Otomatik Tema"))
    summary_rows: List[Dict] = []
    for theme_name, words in theme_hits.items():
        count = len(words)
        share_pct = round((count / total_classified) * 100.0, 1) if theme_name != "Otomatik Tema" else 0.0
        summary_rows.append(
            {
                "Tema": theme_name,
                "Eşleşme Sayısı": count,
                "Tema Oranı (%)": "-" if theme_name == "Otomatik Tema" else share_pct,
                "Örnek Sözcükler": ", ".join(dict.fromkeys(words))[:120] or "-",
            }
        )

    summary_rows.sort(
        key=lambda r: (r["Tema"] == "Otomatik Tema", -r["Eşleşme Sayısı"])
    )
    return summary_rows, token_records, ambiguity_warnings


# ---------------------------------------------------------------------------
# 4. MUSICXML AYRIŞTIRICI VE ÖRNEK VERİ
# ---------------------------------------------------------------------------
def parse_musicxml_bytes(xml_bytes: bytes) -> Tuple[List[NoteEvent], Optional[str]]:
    """MusicXML içeriğinden ilk part/ses kanalındaki notaları NoteEvent listesine çevirir."""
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
                            )
                        )

            if not is_chord:
                current_onset += q_dur
                beat_pos_in_measure += q_dur

    if not notes:
        raise ValueError("MusicXML dosyasında analiz edilebilir nota bulunamadı.")

    return notes, title


def sample_melody() -> List[NoteEvent]:
    """Varsayılan test ezgisi."""
    raw = [
        (76, "Mi5", 0.0, 1.0, 1.5),
        (74, "Re5", 1.0, 1.0, 1.0),
        (72, "Do5", 2.0, 1.0, 1.2),
        (71, "Si4", 3.0, 1.0, 1.0),
        (76, "Mi5", 4.0, 1.5, 1.5),
        (77, "Fa5", 5.5, 0.5, 1.0),
        (76, "Mi5", 6.0, 1.0, 1.3),
        (74, "Re5", 7.0, 1.0, 1.0),
        (72, "Do5", 8.0, 1.0, 1.2),
        (71, "Si4", 9.0, 1.0, 1.0),
        (69, "La4", 10.0, 2.0, 1.6),
    ]
    return [NoteEvent(m, name, onset, dur, beat) for m, name, onset, dur, beat in raw]


def sample_lyrics() -> str:
    """Örnek türkü metni."""
    return (
        "Gesi bağlarında dolanıyorum\n"
        "Yitirdim yârimi aranıyorum\n"
        "Bir gül için dağlara düşmüşüm\n"
        "Gurbet elde sabırla bekliyorum"
    )


# ---------------------------------------------------------------------------
# 5. MAKAM VE SEYİR ANALİZ MOTORU
# ---------------------------------------------------------------------------
def enrich_notes(notes: List[NoteEvent]) -> List[NoteEvent
