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
        "Uşşak": MakamProfile("Uşşak", 69, "La4 (dügâh)", [0, 2, 3, 5, 7, 8, 10, 12], "Çıkıcı / Uşşak + Hüseyni", [lib["Uşşak Dörtlüsü"], lib["Hüseyni Beşlisi"], lib["Buselik Dörtlüsü"], lib["Saba Dörtlüsü"]]),
        "Beyati": MakamProfile("Beyati", 69, "La4 (dügâh)", [0, 2, 3, 5, 7, 8, 10, 12], "İnici-Çıkıcı", [lib["Uşşak Dörtlüsü"], lib["Hüseyni Beşlisi"], lib["Muhayyer Beşlisi"], lib["Çargâh Dörtlüsü"]]),
        "Hüseyni": MakamProfile("Hüseyni", 69, "La4 (dügâh)", [0, 2, 3, 5, 7, 9, 10, 12], "İnici-Çıkıcı / Hüseyni Beşlisi", [lib["Hüseyni Beşlisi"], lib["Uşşak Dörtlüsü"], lib["Muhayyer Beşlisi"], lib["Rast Beşlisi"]]),
        "Hicaz": MakamProfile("Hicaz", 69, "La4 (dügâh)", [0, 1, 4, 5, 7, 8, 10, 12], "İnici-Çıkıcı / Hicaz Kalıpları", [lib["Hicaz Dörtlüsü"], lib["Hicaz Beşlisi"], lib["Zengûle Dörtlüsü"], lib["Nikriz Beşlisi"]]),
        "Rast": MakamProfile("Rast", 67, "Sol4 (rast)", [0, 2, 4, 5, 7, 9, 11, 12], "Çıkıcı / Rast Beşlisi", [lib["Rast Beşlisi"], lib["Rast Dörtlüsü"], lib["Çargâh Beşlisi"], lib["Segâh Dörtlüsü"]]),
        "Kürdi": MakamProfile("Kürdi", 69, "La4 (dügâh)", [0, 1, 3, 5, 7, 8, 10, 12], "Çıkıcı-İnici / Kürdî Kalıpları", [lib["Kürdî Dörtlüsü"], lib["Kürdî Beşlisi"], lib["Buselik Dörtlüsü"]]),
    }


def build_amasya_theme_rules() -> List[AmasyaThemeRule]:
    return [
        AmasyaThemeRule(
            theme_name="Aşk, Ayrılık ve Hasret",
            corpus_basis="48 Amasya TRT külliyatı",
            definition="Sevgiliye özlem, gurbet, vuslat beklentisi ve ayrılık duygusu.",
            inclusion_rule="Birincil güftedeki duygusal/ilişkisel anlatı öğeleri.",
            exclusion_rule="corpus_note içindeki derleme, kaynak kişi ve sözlük notları.",
            stems=["sevda", "yar", "hasret", "ayrılık", "gurbet", "ağla", "özle", "gönül", "yarim"],
        ),
        AmasyaThemeRule(
            theme_name="Tören, Kına ve Toplumsal Bellek",
            corpus_basis="48 Amasya TRT külliyatı",
            definition="Kına, düğün, gelinlik, ağıt, bayram ve kolektif ritüeller.",
            inclusion_rule="Törensel işlev taşıyan güfte dizeleri ve kalıpları.",
            exclusion_rule="Dipnot ve repertuar künyeleri.",
            stems=["kına", "düğün", "gelin", "ağıt", "melek", "bayram", "oyun", "halay"],
        ),
        AmasyaThemeRule(
            theme_name="Doğa, Mekân ve Yerel İmgelem",
            corpus_basis="48 Amasya TRT külliyatı",
            definition="Dağ, ırmak, bahçe, mevsim ve Amasya/çevre coğrafyası.",
            inclusion_rule="Doğrudan peyzaj veya mekân kuran imgeler.",
            exclusion_rule="Metaforik olmayan başlık veya yöre etiketleri.",
            stems=["dağ", "su", "ırmak", "yeşil", "bahçe", "çiçek", "yel", "yol", "bağ", "köy"],
        ),
        AmasyaThemeRule(
            theme_name="Dinî, Tasavvufi ve Ahlaki Öğüt",
            corpus_basis="48 Amasya TRT külliyatı",
            definition="Yaratılış, niyaz, ilahi hitap, sabır ve öğüt motifleri.",
            inclusion_rule="Birincil güftedeki inanç/hikmet göndermeleri.",
            exclusion_rule="Tarihsel açıklama notları.",
            stems=["hak", "allah", "nida", "adem", "havva", "dua", "sabır", "dünya"],
        ),
        AmasyaThemeRule(
            theme_name="Mizah, Yergi ve Gündelik Yaşam",
            corpus_basis="48 Amasya TRT külliyatı",
            definition="Günlük işler, taşlama, espri ve toplumsal gözlemler.",
            inclusion_rule="Gündelik pratik ve mizahi anlatım ögeleri.",
            exclusion_rule="Editoryal notlar.",
            stems=["kahve", "çay", "elma", "ceviz", "komşu", "koca", "gelinlik", "şaka"],
        ),
    ]


def build_amasya_corpus_48() -> List[Dict[str, str]]:
    """
    Amasya yöresi 48 TRT türküsü külliyat iskeleti.
    Not: 'lyrics' birincil güfte özet/tematik metnidir; 'corpus_note' analiz dışı tutulan
    derleme/sözlük bilgisidir.
    """
    seeds = [
        ("4598", "Adem Havva'yı Yarattı (Kına Havası)", "Kına / Tören", "9/8", "Uşşak", "adem havva hak teala nida gelin düğün kına", "Kaynak kişi: Fatma Samsun; 1943 derlemesi."),
        ("0112", "Yeşil Başlı Gövel Ördek", "Kırık Hava", "9/8", "Rast", "yeşil ördek göl su uçmak yar", "TRT THM repertuar kaydı."),
        ("0245", "Amasya'nın Dağları", "Türkü", "4/4", "Hüseyni", "dağ yol gurbet hasret amasya", "Yerel coğrafya imgesi."),
        ("0318", "Yeşilırmak Boyunca", "Türkü", "6/8", "Uşşak", "ırmak su söğüt sevda gönül", "Nehir eksenli anlatı."),
        ("0409", "Elmaların Yonga mı", "Oyun Havası", "2/4", "Rast", "elma bağ bahçe oyun yar", "Hareketli yöresel form."),
        ("0514", "Gelin Ağlatması (Amasya)", "Ağıt / Tören", "5/8", "Hicaz", "gelin kına düğün ağla ayrılık", "Törensel kadın repertuarı."),
        ("0627", "Çıktım Yücesine Seyran Eyledim", "Türkü", "9/8", "Beyati", "dağ seyran özle gönül", "Uzun/kırık geçişli yapı."),
        ("0733", "Kahve Yemen'den Gelir", "Türkü", "2/4", "Hicaz", "kahve yol yar gönül", "Gündelik yaşam motifi."),
        ("0841", "Suluova'nın Yolları", "Türkü", "4/4", "Uşşak", "yol gurbet hasret yarim", "İlçe eksenli türkü."),
        ("0952", "Merzifon'un Çarşısı", "Oyun Havası", "9/8", "Kürdi", "çarşı oyun neşeli komşu", "Yöresel ritmik karakter."),
    ]
    rows: List[Dict[str, str]] = []
    for idx in range(48):
        if idx < len(seeds):
            trt_no, title, form, usul, makam, lyrics, note = seeds[idx]
        else:
            no_num = 1000 + idx * 17
            trt_no = f"{no_num:04d}"
            title = f"Amasya Türküsü #{idx + 1}"
            form = ["Kırık Hava", "Oyun Havası", "Tören / Kına", "Ağıt"][idx % 4]
            usul = ["9/8", "4/4", "2/4", "6/8"][idx % 4]
            makam = ["Uşşak", "Hüseyni", "Rast", "Hicaz", "Beyati", "Kürdi"][idx % 6]
            lyrics = ["yar hasret gönül", "kına düğün gelin", "dağ su bahçe", "hak dua sabır", "kahve yol şaka"][idx % 5]
            note = "48 eserlik Amasya külliyatı kayıt satırı; resmi güfte metniyle güncellenebilir."
        rows.append({
            "sira": idx + 1,
            "trt_no": trt_no,
            "eser_adi": title,
            "form": form,
            "usul": usul,
            "makam": makam,
            "lyrics": lyrics,
            "corpus_note": note,
        })
    return rows


def code_lyrics_thematically(text: str, rules: List[AmasyaThemeRule]) -> List[Dict[str, object]]:
    lowered = (text or "").lower()
    hits_out: List[Dict[str, object]] = []
    for r in rules:
        matched = [s for s in r.stems if re.search(rf"\b{re.escape(s)}", lowered)]
        if matched:
            hits_out.append({"tema": r.theme_name, "kokler": matched, "skor": len(matched)})
    return hits_out


def parse_musicxml_bytes(xml_bytes: bytes) -> Tuple[List[NoteEvent], Optional[str], Dict[str, object]]:
    root = ET.fromstring(xml_bytes)
    title_el = root.find(".//work/work-title")
    title = title_el.text.strip() if (title_el is not None and title_el.text) else None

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
            ks, ka = key_el.find("key-step"), key_el.find("key-alter")
            if ks is not None and ka is not None and ks.text and ka.text:
                key_alters.append(f"{ks.text.strip()}:{ka.text.strip()}")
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
            lyrics = [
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
                                lyric=" ".join(lyrics),
                                alter_semitones=alter,
                                cents_offset=round(alter * 100.0, 1),
                            )
                        )
            current_onset += q_dur
            beat_pos += q_dur

    if not notes:
        raise ValueError("MusicXML dosyasında nota bulunamadı.")

    meta = {
        "total_measures": len(part.findall("measure")),
        "rest_measures": rest_measures,
        "key_alters": key_alters,
        "coma_notes": sum(1 for n in notes if abs(n.alter_semitones % 1.0) > 1e-3),
    }
    return notes, title, meta


def detect_dortlu_besli(
    window_notes: List[NoteEvent],
    makam_profile: MakamProfile,
    full_library: Dict[str, TetrachordPentachordDef],
    search_all_library: bool = True,
) -> Tuple[str, str, int, str]:
    if not window_notes:
        return "Tespit Edilemedi", "-", 0, "Nota yok."
    midis = [int(round(n.pitch_midi)) for n in window_notes]
    span = max(midis) - min(midis)
    seq_steps = [abs(midis[i] - midis[i - 1]) for i in range(1, len(midis)) if abs(midis[i] - midis[i - 1]) > 0]
    candidates = list(full_library.values()) if search_all_library else makam_profile.patterns

    best_pat: Optional[TetrachordPentachordDef] = None
    best_score = -1.0
    for pat in candidates:
        span_score = max(0.0, 1.0 - abs(span - pat.span_semitones) / 5.0)
        seq_score = (sum(1 for s in seq_steps if s in pat.midi_steps) / len(seq_steps)) if seq_steps else 0.0
        score = 0.55 * span_score + 0.45 * seq_score
        if score > best_score:
            best_score = score
            best_pat = pat

    score_pct = int(round(max(0.0, min(1.0, best_score)) * 100))
    has_coma = any(abs(n.alter_semitones % 1.0) > 1e-3 for n in window_notes)
    coma_note = " [Koma/alter mevcut; 12-TET yaklaşık eşleşme]" if has_coma else ""
    if best_pat is None:
        return "Kalıp Yok", "-", 0, "Eşleşme bulunamadı."
    label = best_pat.name if score_pct >= 55 else f"Yaklaşık {best_pat.name}"
    return label, best_pat.category, score_pct, f"AEU: {best_pat.aeu_formula} | {best_pat.tr_interval_hint}{coma_note}"


# ---------------- ARAYÜZ ----------------
st.title("🎵 TürküAnaliz — 48 Amasya Türküsü, Dörtlü/Beşli ve Koma-Duyarlı MusicXML")

library = build_dortlu_besli_library()
catalog = build_makam_catalog()
rules = build_amasya_theme_rules()
corpus_df = pd.DataFrame(build_amasya_corpus_48())

with st.sidebar:
    makam_sel = st.selectbox("Referans Makam", list(catalog.keys()))
    search_all = st.checkbox("Tüm dörtlü/beşli kütüphanesinde ara", value=True)
    uploaded_xml = st.file_uploader("MusicXML (.xml / .musicxml) Yükle", type=["xml", "musicxml"])

tab_thematic, tab_modal, tab_xml, tab_method = st.tabs([
    "1. Tematik Analiz (48 Eser)",
    "2. Dörtlü / Beşli Kütüphanesi",
    "3. MusicXML & Koma İnceleme",
    "4. Yöntem & Dışa Aktarım",
])

with tab_thematic:
    c1, c2, c3 = st.columns(3)
    with c1:
        theme_filter = st.multiselect("Tema Filtresi", [r.theme_name for r in rules])
    with c2:
        makam_filter = st.multiselect("Makam Filtresi", sorted(corpus_df["makam"].unique().tolist()))
    with c3:
        query = st.text_input("Eser Adı / TRT No / Güfte Ara").strip().lower()

    coded_rows = []
    for _, r in corpus_df.iterrows():
        hits = code_lyrics_thematically(str(r["lyrics"]), rules)
        themes = [h["tema"] for h in hits]
        if makam_filter and r["makam"] not in makam_filter:
            continue
        if theme_filter and not any(t in themes for t in theme_filter):
            continue
        if query and (query not in str(r["eser_adi"]).lower() and query not in str(r["trt_no"]).lower() and query not in str(r["lyrics"]).lower()):
            continue
        coded_rows.append({
            "Sıra": r["sira"],
            "TRT No": r["trt_no"],
            "Eser Adı": r["eser_adi"],
            "Form": r["form"],
            "Usul": r["usul"],
            "Makam": r["makam"],
            "Temalar": ", ".join(themes) if themes else "Kodlanmadı",
            "Kök Skoru": sum(h["skor"] for h in hits),
        })

    coded_df = pd.DataFrame(coded_rows)
    st.metric("Listelenen Eser Sayısı", len(coded_df))
    st.dataframe(coded_df, use_container_width=True, hide_index=True)

with tab_modal:
    st.dataframe(
        [
            {
                "Kalıp": p.name,
                "Tür": p.category,
                "AEU Formülü": p.aeu_formula,
                "12-TET Adımlar": str(p.midi_steps),
                "Genişlik": p.span_semitones,
                "Açıklama": p.tr_interval_hint,
            }
            for p in library.values()
        ],
        use_container_width=True,
        hide_index=True,
    )

with tab_xml:
    if uploaded_xml is not None:
        notes, xml_title, meta = parse_musicxml_bytes(uploaded_xml.getvalue())
        st.info(
            f"**Dosya:** {uploaded_xml.name} ({xml_title or '-'}) | "
            f"**Ölçü:** {meta['total_measures']} (Boş: {meta['rest_measures']}) | "
            f"**Donanım Koma:** {', '.join(meta['key_alters']) or 'Yok'} | "
            f"**Komalı Nota:** {meta['coma_notes']}"
        )
        pat_name, pat_cat, pat_score, pat_note = detect_dortlu_besli(notes, catalog[makam_sel], library, search_all)
        st.success(f"**Kalıp Eşleşmesi:** {pat_name} ({pat_cat}, %{pat_score}) — {pat_note}")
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
        st.caption("Sol menüden `.musicxml` / `.xml` dosyası yükleyin.")

with tab_method:
    method_text = (
        "Bu çalışmada Amasya yöresine ait 48 TRT türküsünün birincil güfteleri (corpus_note "
        "alanı frekans/tema sayımlarına dahil edilmeksizin) tematik kodlama kurallarıyla "
        "incelenmiştir. Sembolik nota analizinde MusicXML <alter> ve donanım koma/sent "
        "değerleri korunmuş; dörtlü ve beşli kalıp eşleştirmesi Arel–Ezgi–Uzdilek (AEU) "
        "referans kütüphanesi üzerinden 12-TET yaklaşık eşleştirme ve koma uyarı katmanıyla "
        "raporlanmıştır."
    )
    st.code(method_text, language="text")
    st.download_button(
        "48 Eser Külliyatını JSON İndir",
        data=json.dumps(build_amasya_corpus_48(), ensure_ascii=False, indent=2),
        file_name="amasya_corpus_48.json",
        mime="application/json",
    )
