from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — Makam, Seyir ve Tematik Analiz",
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


def classify_lyrics_themes(
    lyrics_text: str,
    lexicon: Dict[str, ThemeRule],
) -> Tuple[List[Dict], List[Dict], List[str]]:
    lines = [ln.strip() for ln in lyrics_text.splitlines() if ln.strip()]
    theme_hits: Dict[str, List[str]] = {t: [] for t in lexicon}
    theme_hits["Otomatik Tema"] = []
    ambiguity_warnings: List[str] = []
    token_records: List[Dict] = []

    for line_idx, line in enumerate(lines, start=1):
        raw_tokens = re.findall(r"[A-Za-zçğıöşüÇĞİÖŞÜâîûÂÎÛ]+", line)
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
        )
        for ev in events
    ]


def score_durak(rel_events: List[NoteEvent], tonic_match_ratio: float) -> float:
    if not rel_events:
        return 0.0
    last_rel = rel_events[-1].pitch_midi
    exact_end = 1.0 if abs(last_rel) < 0.6 else (0.65 if abs(abs(last_rel) - 12.0) < 0.6 else 0.25)
    return min(1.0, 0.55 * exact_end + 0.45 * tonic_match_ratio)


def score_guclu_ve_asma(rel_events: List[NoteEvent], profile: MakamProfile) -> float:
    if not rel_events:
        return 0.0
    total_w = sum(e.duration * e.beat_strength for e in rel_events)
    if total_w <= 0:
        return 0.0

    cutoff_time = rel_events[-1].onset + rel_events[-1].duration
    body_events = [e for e in rel_events if e.onset <= cutoff_time * 0.75]
    body_w = sum(e.duration * e.beat_strength for e in body_events) or total_w

    dom_w = sum(
        e.duration * e.beat_strength
        for e in body_events
        if any(abs(round(e.pitch_midi) - d) <= 1 for d in profile.dominant_degrees)
    )
    cad_w = sum(
        e.duration * e.beat_strength
        for e in rel_events
        if any(abs(round(e.pitch_midi) - c) <= 1 for c in profile.cadence_degrees)
    )

    dom_ratio = min(1.0, (dom_w / body_w) * 3.2)
    cad_ratio = min(1.0, (cad_w / total_w) * 1.6)
    return 0.65 * dom_ratio + 0.35 * cad_ratio


def score_seyir(rel_events: List[NoteEvent], profile: MakamProfile) -> Tuple[float, str]:
    if len(rel_events) < 3:
        return 0.5, "belirsiz"

    n = len(rel_events)
    p1 = rel_events[: max(1, n // 3)]
    p2 = rel_events[max(1, n // 3) : max(2, (2 * n) // 3)]
    p3 = rel_events[max(2, (2 * n) // 3) :]

    m1 = weighted_pitch_mean(p1)
    m2 = weighted_pitch_mean(p2)
    m3 = weighted_pitch_mean(p3)

    if (m2 - m1 >= 1.5) and (m2 - m3 >= 1.5):
        detected = "inici-cikici"
    elif (m1 - m3 >= 2.0) and (m2 <= m1 + 0.5):
        detected = "inici"
    elif (m3 - m1 >= 2.0) and (m2 >= m1 - 0.5):
        detected = "cikici"
    else:
        detected = "inici-cikici" if abs(m2 - ((m1 + m3) / 2.0)) >= 1.5 else "cikici"

    type_score = 1.0 if detected == profile.seyir_type else 0.35

    total_w = sum(e.duration * e.beat_strength for e in rel_events)
    in_band_w = sum(
        e.duration * e.beat_strength
        for e in rel_events
        if (profile.seyir_band_min_deg - 1) <= round(e.pitch_midi) <= (profile.seyir_band_max_deg + 1)
    )
    band_score = in_band_w / total_w if total_w > 0 else 0.5
    return min(1.0, 0.65 * type_score + 0.35 * band_score), detected


def score_perde_dagilimi(rel_events: List[NoteEvent], profile: MakamProfile) -> float:
    if not rel_events:
        return 0.0
    total_w = sum(e.duration * e.beat_strength for e in rel_events)
    if total_w <= 0:
        return 0.0

    scale_mod12 = {d % 12 for d in profile.scale_degrees_semitones}
    matched_w = sum(
        e.duration * e.beat_strength
        for e in rel_events
        if (int(round(e.pitch_midi)) % 12) in scale_mod12
    )
    return min(1.0, matched_w / total_w)


def score_aralik_ve_koma(rel_events: List[NoteEvent], profile: MakamProfile) -> float:
    if len(rel_events) < 2 or not profile.characteristic_intervals:
        return 0.5

    steps = [
        int(round(abs(e.interval_from_prev)))
        for e in rel_events[1:]
        if e.interval_from_prev is not None and abs(e.interval_from_prev) >= 0.5
    ]
    if not steps:
        return 0.5

    target_set = set(profile.characteristic_intervals)
    hits = sum(1 for s in steps if s in target_set)
    return min(1.0, (hits / max(1, len(steps))) * 2.2)


def evaluate_makam_candidates(
    notes: List[NoteEvent],
    catalog: Optional[Dict[str, MakamProfile]] = None,
    declared_makam: Optional[str] = None,
) -> List[Dict]:
    if catalog is None:
        catalog = build_makam_catalog()

    enriched = enrich_notes(notes)
    results: List[Dict] = []

    for name, profile in catalog.items():
        tonic_midi, tonic_ratio = find_best_tonic_candidate(enriched, profile)
        rel_events = transpose_relative_to_tonic(enriched, tonic_midi)

        s_durak = score_durak(rel_events, tonic_ratio)
        s_guclu = score_guclu_ve_asma(rel_events, profile)
        s_seyir, detected_seyir = score_seyir(rel_events, profile)
        s_perde = score_perde_dagilimi(rel_events, profile)
        s_aralik = score_aralik_ve_koma(rel_events, profile)

        raw_score = (
            0.30 * s_durak
            + 0.25 * s_guclu
            + 0.20 * s_seyir
            + 0.15 * s_perde
            + 0.10 * s_aralik
        )

        penalty = 0.0
        if s_seyir < 0.45:
            penalty += 0.06
        if s_perde < 0.65:
            penalty += 0.08

        final_score = round(max(0.0, (raw_score - penalty)) * 100.0, 1)

        mismatch_warning = None
        if (
            declared_makam
            and declared_makam != "Belirtilmedi"
            and declared_makam.strip().lower() != name.lower()
            and final_score >= 70.0
        ):
            mismatch_warning = (
                f"Seçilen/etiket makamı ({declared_makam}) ile hesaplanan aday ({name}) farklı."
            )

        results.append(
            {
                "Makam": name,
                "Uyum Puanı": final_score,
                "Tahmini Durak": f"{midi_to_tr_name(tonic_midi)} (MIDI {round(tonic_midi, 1)})",
                "Tespit Edilen Seyir": detected_seyir,
                "Beklenen Seyir": profile.seyir_type,
                "Durak (%30)": round(s_durak * 100, 1),
                "Güçlü/Asma (%25)": round(s_guclu * 100, 1),
                "Seyir (%20)": round(s_seyir * 100, 1),
                "Perde (%15)": round(s_perde * 100, 1),
                "Aralık (%10)": round(s_aralik * 100, 1),
                "Ceza": round(penalty * 100, 1),
                "Uyarı": mismatch_warning or "-",
            }
        )

    results.sort(key=lambda x: x["Uyum Puanı"], reverse=True)
    return results


st.title("🎵 TürküAnaliz — Makam, Seyir ve Tematik Analiz")
st.caption("MusicXML makam/seyir puanlaması ve Türkçe kök/gövde uyumlu tematik sözlük analizi.")

catalog = build_makam_catalog()
if "theme_lexicon" not in st.session_state:
    st.session_state.theme_lexicon = build_default_theme_lexicon()

with st.sidebar:
    st.header("Müzik ve Makam Ayarları")
    uploaded_file = st.file_uploader("MusicXML (.xml / .musicxml) Yükle", type=["xml", "musicxml"])
    declared_makam = st.selectbox(
        "Dosya / Repertuvar Makamı (Opsiyonel)",
        ["Belirtilmedi"] + list(catalog.keys()),
    )
    selected_makam = st.selectbox("Detaylı İncelenecek Makam", list(catalog.keys()))

    st.divider()
    st.header("Tematik Sözlük Düzenleyici")
    edit_theme = st.selectbox("Düzenlenecek Tema", list(st.session_state.theme_lexicon.keys()))
    current_stems_str = ", ".join(st.session_state.theme_lexicon[edit_theme].stems)
    new_stems_str = st.text_area(
        "Kök / Gövde Sözcükler (virgülle ayırın)",
        value=current_stems_str,
        height=110,
    )
    if st.button("Sözlük Temasını Güncelle", use_container_width=True):
        parsed_stems = [s.strip() for s in new_stems_str.split(",") if s.strip()]
        st.session_state.theme_lexicon[edit_theme].stems = parsed_stems
        st.success(f"{edit_theme} teması güncellendi.")

try:
    source_label = "Yerleşik Örnek Ezgi (La4 Kararlı / İnci-Çıkıcı)"
    if uploaded_file is not None:
        notes, xml_title = parse_musicxml_bytes(uploaded_file.getvalue())
        source_label = f"Yüklenen Dosya: {uploaded_file.name}" + (f" — {xml_title}" if xml_title else "")
    else:
        notes = sample_melody()

    enriched = enrich_notes(notes)
    ranking = evaluate_makam_candidates(notes, catalog=catalog, declared_makam=declared_makam)
    top_result = ranking[0]

    st.info(f"**Aktif Kaynak:** {source_label} | **Toplam Nota:** {len(enriched)}")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("En Yüksek Aday Makam", top_result["Makam"], f"{top_result['Uyum Puanı']} / 100")
    c2.metric("İlk Nota / Son Nota", f"{enriched[0].pitch_name} → {enriched[-1].pitch_name}")
    c3.metric("Tahmini Durak", top_result["Tahmini Durak"])
    c4.metric("Tespit Edilen Seyir", top_result["Tespit Edilen Seyir"])

    for row in ranking[:2]:
        if row["Uyarı"] != "-":
            st.warning(row["Uyarı"])

    st.divider()

    tab_makam, tab_tema = st.tabs(["🎼 Makam ve Seyir Analizi", "📝 Tematik Sözcük Sınıflandırma"])

    with tab_makam:
        st.subheader("Makam Uyum Sıralaması")
        st.dataframe(ranking, use_container_width=True, hide_index=True)

        prof = catalog[selected_makam]
        st.subheader(f"Kuramsal Profil: {prof.name}")
        st.write(f"**Varsayılan Durak:** {prof.default_tonic_name} | **Beklenen Seyir:** `{prof.seyir_type}`")
        st.write(f"**Alterasyon / İpucu:** {prof.alteration_hint}")
        st.write(f"**Not:** {prof.notes}")

        with st.expander("Ayrıştırılan Nota Olaylarını Görüntüle"):
            note_rows = [
                {
                    "Sıra": idx + 1,
                    "Nota": n.pitch_name,
                    "MIDI": n.pitch_midi,
                    "Başlangıç": n.onset,
                    "Süre": n.duration,
                    "Vuruş Ağırlığı": n.beat_strength,
                    "Öncekinden Aralık": n.interval_from_prev if n.interval_from_prev is not None else "-",
                }
                for idx, n in enumerate(enriched)
            ]
            st.dataframe(note_rows, use_container_width=True, hide_index=True)

    with tab_tema:
        st.subheader("Türkü Metni ve Tematik Sözlük Analizi")
        lyrics_input = st.text_area(
            "Analiz Edilecek Türkü Metni",
            value=sample_lyrics(),
            height=150,
        )

        theme_summary, token_table, amb_warnings = classify_lyrics_themes(
            lyrics_input,
            st.session_state.theme_lexicon,
        )

        if amb_warnings:
            for warn in amb_warnings:
                st.caption(f"⚠️ {warn}")

        st.markdown("**Tema Dağılım Özeti**")
        st.dataframe(theme_summary, use_container_width=True, hide_index=True)

        with st.expander("Sözcük Bazlı Sınıflandırma Detayı (Otomatik Tema Dahil)"):
            st.dataframe(token_table, use_container_width=True, hide_index=True)

except Exception as exc:
    st.error("Analiz sırasında bir hata oluştu:")
    st.exception(exc)
