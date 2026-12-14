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


def build_word_contour_dataframe(
    lyrics_text: str,
    notes: List[NoteEvent],
    lexicon: Dict[str, ThemeRule],
    approved_map: Dict[str, str],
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
            matched_notes = [
                n for n in notes
                if normalize_tr_word(word_str) and normalize_tr_word(word_str) in normalize_tr_word(n.lyric)
            ]
            if not matched_notes:
                start_i = min(total_notes - 1, int((idx / total_words) * total_notes))
                end_i = max(start_i + 1, min(total_notes, int(((idx + 1) / total_words) * total_notes)))
                matched_notes = notes[start_i:end_i] or [notes[-1]]
        else:
            start_i = min(total_notes - 1, int((idx / total_words) * total_notes))
            end_i = max(start_i + 1, min(total_notes, int(((idx + 1) / total_words) * total_notes)))
            matched_notes = notes[start_i:end_i] or [notes[-1]]

        midis = [n.pitch_midi for n in matched_notes]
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

        rows.append(
            {
                "Sıra": word_order,
                "Satır": line_no,
                "Kelime": word_str,
                "Otomatik Öneri": ", ".join(suggested_list),
                "Onaylanan Tema": approved_theme,
                "Ortalama MIDI": mean_midi,
                "En Düşük MIDI": min_midi,
                "En Yüksek MIDI": max_midi,
                "Genişlik (Yarım Ton)": span_semitones,
                "Net Yön Değişimi": net_delta,
                "Ezgisel Kontur": contour_label,
                "Eşleşen Notalar": ", ".join(n.pitch_name for n in matched_notes),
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


def weighted_pitch_mean(events: List[NoteEvent]) -> float:
    total_weight = sum(ev.duration * ev.beat_strength for ev in events)
    if total_weight <= 0:
        return 0.0
    weighted_sum = sum(ev.pitch_midi * ev.duration * ev.beat_strength for ev in events)
    return weighted_sum / total_weight


def find_best_tonic_candidate(events: List[NoteEvent], profile: MakamProfile) -> Tuple[float, float]:
    if not events:
        return float(profile.default_tonic_midi), 0.0

    last_note = events[-1]
    tail_start = max(0.0, events[-1].onset + events[-1].duration - 4.0)
    tail_events = [e for e in events if (e.onset + e.duration) >= tail_start]

    candidate_midis = set()
    base_pc = int(round(last_note.pitch_midi)) % 12
    for oct_shift in range(3, 7):
        candidate_midis.add(float(oct_shift * 12 + base_pc))
    candidate_midis.add(float(profile.default_tonic_midi))
    for e in tail_events:
        candidate_midis.add(float(round(e.pitch_midi)))

    best_tonic = float(profile.default_tonic_midi)
    best_score = -1.0
    scale_mod12 = {d % 12 for d in profile.scale_degrees_semitones}
    total_w = sum(e.duration * e.beat_strength for e in events)
    tail_w = sum(e.duration * e.beat_strength for e in tail_events)

    for cand in candidate_midis:
        score = 0.0
        if abs(last_note.pitch_midi - cand) < 0.6:
            score += 0.45
        elif (int(round(last_note.pitch_midi)) % 12) == (int(round(cand)) % 12):
            score += 0.25

        if tail_w > 0:
            near_tail_w = sum(
                e.duration * e.beat_strength for e in tail_events if abs(e.pitch_midi - cand) <= 1.0
            )
            score += 0.35 * (near_tail_w / tail_w)

        if total_w > 0:
            in_scale_w = sum(
                e.duration * e.beat_strength
                for e in events
                if (int(round(e.pitch_midi - cand)) % 12) in scale_mod12
            )
            score += 0.20 * (in_scale_w / total_w)

        if score > best_score:
            best_score = score
            best_tonic = cand

    return best_tonic, min(1.0, best_score)


def transpose_relative_to_tonic(events: List[NoteEvent], tonic_midi: float) -> List[NoteEvent]:
    return [
        NoteEvent(
            pitch_midi=ev.pitch_midi - tonic_midi,
            pitch_name=ev.pitch_name,
            onset=ev.onset,
            duration=ev.duration,
            beat_strength=ev.beat_strength,
            interval_from_prev=ev.interval_from_prev,
            lyric=ev.lyric,
        )
        for ev in events
    ]


def score_durak(rel_events: List[Note
