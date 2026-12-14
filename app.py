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
class ThemeCodingRule:
    """Nitel içerik analizi kodlama kitabı (codebook) kuralı."""

    theme_name: str
    definition: str
    inclusion_criteria: str
    exclusion_criteria: str
    stems: List[str]
    mazmun_notes: Dict[str, str] = field(default_factory=dict)


STOP_WORDS_TR = {
    "bir", "ve", "ile", "icin", "için", "ama", "fakat", "ancak", "gibi", "kadar",
    "de", "da", "ki", "bu", "su", "şu", "o", "ne", "ya", "hem", "ise", "diye",
    "mi", "mı", "mu", "mü", "beni", "seni", "onu", "bizi", "sizi", "onları",
    "ben", "sen", "biz", "siz", "onlar", "olan", "olarak",
}

NOTE_NAMES_TR = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
STEP_TO_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi_to_tr_name(midi_val: float) -> str:
    m_int = int(round(midi_val))
    octave = (m_int // 12) - 1
    pc = m_int % 12
    return f"{NOTE_NAMES_TR[pc]}{octave}"


def build_dortlu_besli_library() -> Dict[str, TetrachordPentachordDef]:
    return {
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
            description="Kürdî ve ilgili geçkilerde görülen dörtlü kalıp.",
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


def build_academic_codebook() -> Dict[str, ThemeCodingRule]:
    """Akademik nitel içerik analizi kodlama kitabı (codebook)."""
    return {
        "Sevgi / Aşk": ThemeCodingRule(
            theme_name="Sevgi / Aşk",
            definition="Duygusal bağlılık, muhabbet, sevgiliye yönelim, özlem ve aşkın yarattığı içsel yoğunluğu ifade eden sözcük ve mazmunlar.",
            inclusion_criteria="Sevgiliyi imleyen sözcükler (yâr, can, sevda), duygusal bağlılık kökleri ve aşk mazmunu taşıyan imgeler (dize bağlamıyla doğrulanmak koşuluyla).",
            exclusion_criteria="Düz/somut botanik gönderim taşıyan 'gül' (ör. fidan dikmek) veya kip/eylem çekimiyle bağlam dışı kalan kullanımlar.",
            stems=["sev", "yar", "yâr", "aşk", "sevda", "gönül", "gül", "bülbül", "can", "özle", "viran", "deli"],
            mazmun_notes={
                "gül": "Halk şiirinde sevgili/aşk mazmunu olabileceği gibi gerçek çiçek veya 'gülmek' fiili de olabilir; dize bağlamı kontrol edilmelidir.",
                "bülbül": "Çoğunlukla âşık/özlem mazmunuyla birlikte anılır; bağlama göre değerlendirilmelidir.",
            },
        ),
        "Ayrılık / Gurbet": ThemeCodingRule(
            theme_name="Ayrılık / Gurbet",
            definition="Sıladan/yuvadan uzaklaşma, gurbete düşme, yol/mesafe, ayrılık acısı ve kavuşma beklentisini gösteren anlamsal alan.",
            inclusion_criteria="Gurbet, sıla, ayrılık, göç, yol/uzaklık ve gurbet el/turna gibi ayrılık-özlem çağrışımlı sözcükler.",
            exclusion_criteria="Yön/yer belirtmeksizin kullanılan salt bağlaç/edatlar veya tamamen farklı anlamdaki homonim sözcükler.",
            stems=["gurbet", "ayrıl", "sıla", "hasret", "göç", "turna", "yol", "uzak", "felek", "kader"],
            mazmun_notes={
                "turna": "Türkü geleneğinde sılaya/yâre haber ulaştıran motif olarak ayrılık/gurbet bağlamında sık geçer.",
                "yol": "Hem fiziksel yolculuk/gurbet yolu hem de mecazi yaşam/kavuşma yolu anlamı taşıyabilir.",
            },
        ),
        "Doğa / Mekân": ThemeCodingRule(
            theme_name="Doğa / Mekân",
            definition="Fiziksel coğrafya, tabiat unsurları ve yaşanılan/seyredilen somut veya imgelenmiş mekânları temsil eden anlamsal alan.",
            inclusion_criteria="Dağ, bağ, bahçe, su, ırmak, çay, ova, yayla, taş, kar, rüzgâr/yel, orman, kuş gibi doğa ve mekân sözcükleri.",
            exclusion_criteria="'Bağ' sözcüğünün bağlamak fiili veya bağlama çalgısı olarak geçtiği durumlar (bağlama göre ayrıştırılmalıdır).",
            stems=["dağ", "bağ", "bahçe", "su", "ırmak", "çay", "ova", "yayla", "taş", "kar", "rüzgar", "yel", "orman", "kuş"],
            mazmun_notes={
                "bağ": "Üzüm bağı/mekân anlamı ile 'bağlamak' fiili veya 'bağlama' çalgısı dize bağlamında ayırt edilmelidir.",
                "dağ": "Somut coğrafi yükselti veya aşk/hasret engelini simgeleyen imge olarak değerlendirilebilir.",
            },
        ),
        "İnanç / Sabır": ThemeCodingRule(
            theme_name="İnanç / Sabır",
            definition="Maneviyat, tevekkül, sabır, yakarış, kader/nasip inancı ve tasavvufi/ahlaki teslimiyetle ilişkili ifadeler.",
            inclusion_criteria="Hak, Allah, pir, kul, sabır/sabret, dua, nasip, kader, ah ve iç yanması/imtihan anlamındaki sözcükler.",
            exclusion_criteria="Dize bağlamında manevi/sabır anlamı taşımayan gündelik veya eşsesli kullanımlar.",
            stems=["hak", "allah", "pir", "kul", "sabır", "sabret", "dua", "nasip", "kader", "ah", "yan"],
            mazmun_notes={
                "hak": "İlâhî adalet/tanrısal isim veya gerçek/pay anlamı dize bağlamına göre belirlenmelidir.",
                "yan": "Hasret/aşk ateşiyle 'yanmak' ile mekânsal 'yan/taraf' anlamı ayrıştırılmalıdır.",
            },
        ),
        "Coğrafi Öge": ThemeCodingRule(
            theme_name="Coğrafi Öge",
            definition="Yöresel adlar, il/ilçe/köy/semt toponimleri ve yerleşim/bölge bildiren coğrafi göstergeler.",
            inclusion_criteria="Gesi, Çankırı, Amasya, Ordu, Harput, Kırşehir, Kastamonu vb. yer adları ile köy, şehir, kent, yayla/kıyı gibi yer bildiren ögeler.",
            exclusion_criteria="Yer adı olmayan kişi adları veya benzer yazımlı genel sözcükler.",
            stems=[
                "gesi", "çankırı", "amasya", "ordu", "harput", "kırşehir", "kastamonu", "ankara", "konya",
                "sivas", "erzurum", "trabzon", "giresun", "rize", "diyarbakır", "urfa", "antep", "adana",
                "izmir", "istanbul", "bursa", "edirne", "köy", "şehir", "kent", "vadi", "tepe",
            ],
            mazmun_notes={
                "gesi": "Kayseri Gesi gibi yöresel yer adı bağlamında Coğrafi Öge olarak kodlanır.",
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


def classify_word_academically(
    word: str,
    codebook: Dict[str, ThemeCodingRule],
) -> Tuple[str, str, List[str]]:
    """
    Akademik sınıflama sonucu döndürür:
    (Önerilen Tema, Gerekçe/Kural Özeti, Mazmun/Bağlam Notları)
    """
    norm = normalize_tr_word(word)
    if len(norm) < 2:
        return "Tema Dışı (Kısa/İşlevsel)", "Kural: <2 karakter (tema dışı)", []

    if norm in STOP_WORDS_TR:
        return "Tema Dışı (Kısa/İşlevsel)", "Kural: İşlevsel sözcük/edat/bağlaç filtresi", []

    matched_themes: List[str] = []
    matched_stems: List[str] = []
    notes: List[str] = []

    for theme_name, rule in codebook.items():
        for stem in rule.stems:
            for var in stem_variants(stem):
                if norm == var or norm.startswith(var):
                    if theme_name not in matched_themes:
                        matched_themes.append(theme_name)
                    if stem not in matched_stems:
                        matched_stems.append(stem)
                    if stem in rule.mazmun_notes and rule.mazmun_notes[stem] not in notes:
                        notes.append(rule.mazmun_notes[stem])
                    break

    if not matched_themes:
        return "Kodlanmamış (Aday Sözcük)", "Kodlama kitabında kök eşleşmesi yok; araştırmacı kararı gerekir.", []

    primary_theme = matched_themes[0]
    reason = f"Kök eşleşmesi: {', '.join(matched_stems)} -> {primary_theme}"
    if len(matched_themes) > 1:
        reason += f" (Çoklu tema adaylığı: {', '.join(matched_themes)})"
    return primary_theme, reason, notes


def extract_words_with_context(lyrics_text: str) -> List[Tuple[int, int, str, str]]:
    """Döndürür: (sıra, satır_no, kelime, dize_metni)"""
    items: List[Tuple[int, int, str, str]] = []
    pos = 0
    for line_idx, line in enumerate(lyrics_text.splitlines(), start=1):
        clean_line = line.strip()
        for tok in re.findall(r"[A-Za-zçğıöşüÇĞİÖŞÜâîûÂÎÛ-]+", line):
            clean = tok.strip("-")
            if len(normalize_tr_word(clean)) >= 2:
                pos += 1
                items.append((pos, line_idx, clean, clean_line))
    return items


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
                f"Genişlik: {span} y.t. (hedef {pat.span_semitones}) | "
                f"Adımlar: {seq_steps or ['-']} | {pat.tr_interval_hint}"
            )

    score_pct = int(round(max(0.0, min(1.0, best_score)) * 100))

    if span <= 2 and len(unique_sorted) <= 2:
        return (
            f"Dar Aralık ({span} y.t.)",
            "Kısa Aralık",
            score_pct,
            "Dörtlü/beşli sınırına ulaşmayan dar aralık; pencere genişletilerek incelenebilir.",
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
    codebook: Dict[str, ThemeCodingRule],
    approved_map: Dict[str, str],
    window_mode: str = "Genişletilmiş Pencere (±1 Nota)",
    search_all_library: bool = False,
) -> Tuple[pd.DataFrame, List[str]]:
    words = extract_words_with_context(lyrics_text)
    mazmun_warnings: List[str] = []
    rows: List[Dict] = []

    has_note_lyrics = any(n.lyric.strip() for n in notes)
    total_words = max(1, len(words))
    total_notes = max(1, len(notes))

    for idx, (word_order, line_no, word_str, line_ctx) in enumerate(words):
        suggested_theme, rule_reason, word_notes = classify_word_academically(word_str, codebook)
        for m_note in word_notes:
            msg = f"Satır {line_no} ('{word_str}'): {m_note}"
            if msg not in mazmun_warnings:
                mazmun_warnings.append(msg)

        key = f"{word_order}:{normalize_tr_word(word_str)}"
        approved_theme = approved_map.get(key, suggested_theme)

        if approved_theme == suggested_theme:
            coding_mode = "Kural Önerisi Korundu"
        elif suggested_theme.startswith("Tema Dışı"):
            coding_mode = "İşlevsel Sözcük Manuel Kodlandı"
        else:
            coding_mode = "Araştırmacı Bağlamsal Düzeltmesi"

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
        span_semitones = round(max(midis) - min(midis), 2)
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
                "Dize Bağlamı": line_ctx,
                "Kodlama Kuralı": rule_reason,
                "Onaylanan Tema": approved_theme,
                "Doğrulama Durumu": coding_mode,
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
        return pd.DataFrame(), mazmun_warnings
    return pd.DataFrame(rows), mazmun_warnings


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


st.title("🎵 TürküAnaliz — Makam Dörtlü/Beşli ve Akademik Tematik Kontur Analizi")
st.caption("Seçilen makama göre dörtlü/beşli tespiti ve nitel içerik analizi (codebook + bağlam + doğrulama) temelli tematik kontur.")

full_library = build_dortlu_besli_library()
catalog = build_makam_catalog()

if "academic_codebook" not in st.session_state:
    st.session_state.academic_codebook = build_academic_codebook()
if "approved_themes" not in st.session_state:
    st.session_state.approved_themes = {}
if "lyrics_text" not in st.session_state:
    st.session_state.lyrics_text = sample_lyrics()

theme_options = (
    list(st.session_state.academic_codebook.keys())
    + ["Kodlanmamış (Aday Sözcük)", "Tema Dışı (Kısa/İşlevsel)", "Diğer"]
)

with st.sidebar:
    st.header("1. Makam ve Pencere Ayarları")
    uploaded_file = st.file_uploader("MusicXML (.xml / .musicxml) Yükle", type=["xml", "musicxml"])
    selected_makam_name = st.selectbox("Makam Seçin", options=list(catalog.keys()), index=0)
    window_mode = st.selectbox(
        "Kelime Nota Penceresi",
        options=[
            "Genişletilmiş Pencere (±1 Nota)",
            "Geniş Pencere (±2 Nota)",
            "Yalnızca Kelimeye Karşılık Gelen Notalar",
        ],
        index=0,
    )
    search_all_library = st.checkbox("Geçkiler için tüm dörtlü/beşli kütüphanesinde ara", value=False)

    st.divider()
    st.header("2. Kodlama Kitabı Kök Güncelleme")
    edit_theme = st.selectbox("Tema Seçin", list(st.session_state.academic_codebook.keys()))
    current_stems_str = ", ".join(st.session_state.academic_codebook[edit_theme].stems)
    new_stems_str = st.text_area(
        "Kök / Gövde Sözcükler",
        value=current_stems_str,
        height=100,
        key=f"stems_area_{edit_theme}",
    )
    if st.button("Tema Köklerini Güncelle", use_container_width=True):
        st.session_state.academic_codebook[edit_theme].stems = [
            s.strip() for s in new_stems_str.split(",") if s.strip()
        ]
        st.success(f"{edit_theme} kök listesi güncellendi.")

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

    with st.expander("📚 Akademik Kodlama Kitabı (Codebook — Tanım, Dahil/Hariç ve Mazmun Ölçütleri)", expanded=False):
        cb_rows = [
            {
                "Tema": r.theme_name,
                "Kuramsal Tanım": r.definition,
                "Dahil Etme Ölçütü": r.inclusion_criteria,
                "Hariç Tutma Ölçütü": r.exclusion_criteria,
                "Kökler": ", ".join(r.stems),
            }
            for r in st.session_state.academic_codebook.values()
        ]
        st.dataframe(cb_rows, use_container_width=True, hide_index=True)

    with st.expander(f"🎼 {active_profile.name} Makamı — Dörtlü ve Beşli Kalıpları", expanded=False):
        st.write(f"**Seyir Yapısı:** {active_profile.seyir_character} | **İpucu:** {active_profile.alteration_hint}")
        pat_rows = [
            {
                "Kalıp Adı": p.name,
                "Tür": p.category,
                "Yarım Ton Adımları": " - ".join(str(x) for x in p.midi_steps),
                "Genişlik": p.span_semitones,
                "Aralık Karakteri": p.tr_interval_hint,
            }
            for p in active_profile.patterns
        ]
        st.dataframe(pat_rows, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("1. Güfte Metni ve Bağlamlı Tematik Doğrulama")

    lyrics_input = st.text_area("Türkü Güftesini Girin veya Düzenleyin", value=st.session_state.lyrics_text, height=130)
    st.session_state.lyrics_text = lyrics_input

    words_ctx = extract_words_with_context(lyrics_input)

    col_a, col_b = st.columns([1, 2])
    if col_a.button("Kural Önerilerini Toplu Onayla", use_container_width=True):
        for w_order, _, w_str, _ in words_ctx:
            sugg_t, _, _ = classify_word_academically(w_str, st.session_state.academic_codebook)
            key = f"{w_order}:{normalize_tr_word(w_str)}"
            st.session_state.approved_themes[key] = sugg_t
            st.session_state[f"app_sel_{w_order}_{normalize_tr_word(w_str)}"] = sugg_t
        st.rerun()

    only_coded_themes = col_b.checkbox(
        "Tablo ve grafiklerde yalnızca kodlanmış temaları göster (Tema Dışı ve Kodlanmamış hariç)",
        value=False,
    )

    if words_ctx:
        grid_cols = st.columns(3)
        for idx, (w_order, line_no, w_str, line_ctx) in enumerate(words_ctx):
            sugg_t, rule_reason, _ = classify_word_academically(w_str, st.session_state.academic_codebook)
            key = f"{w_order}:{normalize_tr_word(w_str)}"
            w_key = f"app_sel_{w_order}_{normalize_tr_word(w_str)}"
            curr_val = st.session_state.approved_themes.get(key, sugg_t)
            if w_key not in st.session_state and curr_val in theme_options:
                st.session_state[w_key] = curr_val

            with grid_cols[idx % 3]:
                picked = st.selectbox(
                    f"#{w_order} (S.{line_no}) — **{w_str}** [{sugg_t}]",
                    options=theme_options,
                    key=w_key,
                    help=f"Dize: {line_ctx} | {rule_reason}",
                )
                st.session_state.approved_themes[key] = picked

    df_contour, mazmun_warnings = build_word_contour_dataframe(
        lyrics_input,
        enriched,
        makam_profile=active_profile,
        full_library=full_library,
        codebook=st.session_state.academic_codebook,
        approved_map=st.session_state.approved_themes,
        window_mode=window_mode,
        search_all_library=search_all_library,
    )

    if mazmun_warnings:
        st.markdown("**Çok Anlamlılık / Mazmun Bağlam Uyarıları:**")
        for mw in mazmun_warnings:
            st.caption(f"• {mw}")

    st.divider()
    st.subheader(f"2. Ezgisel Kontur ve {active_profile.name} Dörtlü / Beşli Tespiti")

    if not df_contour.empty:
        view_df = df_contour.copy()
        if only_coded_themes:
            excluded = {"Tema Dışı (Kısa/İşlevsel)", "Kodlanmamış (Aday Sözcük)"}
            view_df = view_df[~view_df["Onaylanan Tema"].isin(excluded)].reset_index(drop=True)

        if view_df.empty:
            st.info("Seçili filtreye uygun tematik sözcük bulunmuyor.")
        else:
            left_col, right_col = st.columns([1.3, 1.05])

            with left_col:
                st.markdown("**Tematik Sözcük Ezgisel Konturu**")
                c_cols = [
                    "Sıra",
                    "Satır",
                    "Kelime",
                    "Onaylanan Tema",
                    "Ezgisel Kontur",
                    "Ortalama MIDI",
                    "Net Yön Değişimi",
                    "Pencere Notaları",
                ]
                st.dataframe(view_df[c_cols], use_container_width=True, hide_index=True)

            with right_col:
                st.markdown(f"**{active_profile.name} — Dörtlü / Beşli Tespiti**")
                p_cols = [
                    "Kelime",
                    "Onaylanan Tema",
                    "Dörtlü / Beşli",
                    "Tür",
                    "Uyum (%)",
                    "Genişlik (Yarım Ton)",
                ]
                st.dataframe(view_df[p_cols], use_container_width=True, hide_index=True)

            with st.expander("Kodlama Gerekçesi, Dize Bağlamı ve Kalıp Ayrıntıları"):
                st.dataframe(
                    view_df[
                        [
                            "Kelime",
                            "Dize Bağlamı",
                            "Onaylanan Tema",
                            "Kodlama Kuralı",
                            "Doğrulama Durumu",
                            "Dörtlü / Beşli",
                            "Kalıp Notu",
                        ]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )

            g1, g2 = st.columns(2)
            with g1:
                st.markdown("**Sözcük Sırasına Göre Ezgisel Kontur (Ortalama MIDI)**")
                st.line_chart(view_df.set_index("Kelime")[["Ortalama MIDI", "Genişlik (Yarım Ton)"]], use_container_width=True)

            with g2:
                st.markdown("**Temalara Göre Ortalama MIDI ve Dörtlü/Beşli Uyumu (%)**")
                t_sum = (
                    view_df.groupby("Onaylanan Tema", as_index=False)
                    .agg(
                        Kelime_Sayisi=("Kelime", "count"),
                        Ortalama_MIDI=("Ortalama MIDI", "mean"),
                        Ortalama_Uyum=("Uyum (%)", "mean"),
                    )
                    .round(2)
                )
                st.bar_chart(t_sum.set_index("Onaylanan Tema")[["Ortalama_MIDI", "Ortalama_Uyum"]], use_container_width=True)
                st.dataframe(t_sum, use_container_width=True, hide_index=True)

            st.download_button(
                label="Analiz Tablosunu CSV Olarak İndir",
                data=view_df.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"turku_analiz_{active_profile.name.lower()}.csv",
                mime="text/csv",
            )

        with st.expander("📄 Makale / Rapor İçin Taslak Yöntem Metni"):
            manual_edits = int((df_contour["Doğrulama Durumu"] != "Kural Önerisi Korundu").sum())
            method_text = (
                f"Çalışmada güfte metni nitel içerik analizi kodlama kitabına (codebook) göre ön-sınıflandırılmış, "
                f"işlevsel sözcükler ayrıştırılmış ve çok anlamlı/mazmun içeren sözcükler dize bağlamı eşliğinde "
                f"araştırmacı doğrulamasından geçirilmiştir (toplam {len(df_contour)} sözcük, {manual_edits} araştırmacı müdahalesi/kodlaması). "
                f"Ezgisel kontur ve {window_mode.lower()} kapsamında {active_profile.name} makamının tanımlı dörtlü ve beşli kalıplarıyla "
                f"aralık/genişlik eşleşmesi birlikte değerlendirilmiştir."
            )
            st.code(method_text, language=None)
    else:
        st.info("Analiz edilecek en az iki harfli bir sözcük girin.")

except Exception as exc:
    st.error("Analiz sırasında bir hata oluştu:")
    st.exception(exc)
