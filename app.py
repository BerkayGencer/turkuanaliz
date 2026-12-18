from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — 48 Amasya Türküsü, Ses Grafiği, Makam & Kontur",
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
    category: str
    midi_steps: List[int]
    span_semitones: int
    tr_interval_hint: str
    aeu_formula: str = ""


@dataclass
class MakamProfile:
    name: str
    default_tonic_midi: int
    default_tonic_name: str
    patterns: List[TetrachordPentachordDef]


@dataclass
class AmasyaThemeRule:
    theme_name: str
    stems: List[str]
    definition: str


NOTE_NAMES_TR = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
STEP_TO_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
VOWELS_TR = set("aeıioöuüâîû")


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
        "Uşşak Dörtlüsü": TetrachordPentachordDef("Uşşak Dörtlüsü", "Dörtlü", [2, 1, 2], 5, "K. Mücenneb + Sadece + Tanini", "K - S - T"),
        "Hüseyni Beşlisi": TetrachordPentachordDef("Hüseyni Beşlisi", "Beşli", [2, 1, 2, 2], 7, "Uşşak dörtlüsü + Tam ses", "K - S - T - T"),
        "Hicaz Dörtlüsü": TetrachordPentachordDef("Hicaz Dörtlüsü", "Dörtlü", [1, 3, 1], 5, "Sadece + Artık İkili + Bakiye", "S - A - B"),
        "Hicaz Beşlisi": TetrachordPentachordDef("Hicaz Beşlisi", "Beşli", [1, 3, 1, 2], 7, "Hicaz dörtlüsü + Tam ses", "S - A - B - T"),
        "Rast Dörtlüsü": TetrachordPentachordDef("Rast Dörtlüsü", "Dörtlü", [2, 2, 1], 5, "Tanini + K. Mücenneb + Sadece", "T - K - S"),
        "Rast Beşlisi": TetrachordPentachordDef("Rast Beşlisi", "Beşli", [2, 2, 1, 2], 7, "Tanini + K. Mücenneb + Sadece + Tanini", "T - K - S - T"),
        "Kürdî Dörtlüsü": TetrachordPentachordDef("Kürdî Dörtlüsü", "Dörtlü", [1, 2, 2], 5, "Bakiye + Tam + Tam", "B - T - T"),
        "Buselik Dörtlüsü": TetrachordPentachordDef("Buselik Dörtlüsü", "Dörtlü", [2, 1, 2], 5, "Tam + Bakiye + Tam", "T - B - T"),
        "Saba Dörtlüsü": TetrachordPentachordDef("Saba Dörtlüsü", "Dörtlü", [2, 1, 1], 4, "K. Mücenneb + Sadece + Bakiye", "K - S - B"),
        "Segâh Dörtlüsü": TetrachordPentachordDef("Segâh Dörtlüsü", "Dörtlü", [1, 2, 2], 5, "Segâh eksenli dörtlü (koma duyarlı)", "S - T - K"),
    }


def build_makam_catalog() -> Dict[str, MakamProfile]:
    lib = build_dortlu_besli_library()
    return {
        "Uşşak": MakamProfile("Uşşak", 69, "La4 (dügâh)", [lib["Uşşak Dörtlüsü"], lib["Hüseyni Beşlisi"], lib["Saba Dörtlüsü"]]),
        "Hüseyni": MakamProfile("Hüseyni", 69, "La4 (dügâh)", [lib["Hüseyni Beşlisi"], lib["Uşşak Dörtlüsü"]]),
        "Hicaz": MakamProfile("Hicaz", 69, "La4 (dügâh)", [lib["Hicaz Dörtlüsü"], lib["Hicaz Beşlisi"]]),
        "Rast": MakamProfile("Rast", 67, "Sol4 (rast)", [lib["Rast Beşlisi"], lib["Rast Dörtlüsü"], lib["Segâh Dörtlüsü"]]),
        "Kürdi": MakamProfile("Kürdi", 69, "La4 (dügâh)", [lib["Kürdî Dörtlüsü"], lib["Buselik Dörtlüsü"]]),
    }


def build_amasya_theme_rules() -> List[AmasyaThemeRule]:
    return [
        AmasyaThemeRule("Aşk, Ayrılık ve Hasret", ["sevda", "yar", "yarim", "hasret", "ayrılık", "gurbet", "ağla", "gönül", "canan", "efkar", "zar", "mecnun", "dert"], "Özlem, gurbet ve ayrılık."),
        AmasyaThemeRule("Tören, Kına ve Toplumsal Bellek", ["kına", "düğün", "gelin", "ağıt", "semah", "halay", "haley", "nikah", "melek", "bayram", "oyun", "bindallı"], "Kına, düğün, semah ve ritüeller."),
        AmasyaThemeRule("Doğa, Mekân ve Yerel İmgelem", ["dağ", "ırmak", "kızılırmak", "bahçe", "bahça", "pınar", "yayla", "selvi", "çınar", "söğüt", "gül", "lale", "amasya", "zile", "suluova", "merzifon", "fodullu", "tokat", "suvaz", "helvacı", "çakallar"], "Coğrafya ve doğa imgeleri."),
        AmasyaThemeRule("Dinî, Tasavvufi ve Ahlaki Öğüt", ["hak", "allah", "nida", "adem", "havva", "mevla", "dua", "sabır", "nasihat", "arif", "pir", "eren", "imam", "cennet", "iman", "eyub", "musa", "isa"], "İnanç, hikmet ve öğüt."),
        AmasyaThemeRule("Mizah, Gündelik Yaşam ve Tarih", ["kahve", "bulgur", "kömür", "elma", "armut", "üzüm", "nar", "kaynana", "koca", "asker", "atatürk", "türkiye", "soku", "halı", "kilim", "testi", "değirmen"], "Gündelik yaşam ve tarih."),
    ]


RAW_CORPUS_48_ENTRIES: List[Tuple[int, str, Optional[str], str, str]] = [
    (1, "ADEM HAVVA'YI YARATTI", "Uşşak", "ADEM HAVVA'YI YARATTI ADEM HAVVA'YA EL UZATTI HAK TEALADAN NIDA ERDI\nHAVVA ANAYI GELİN ETTİLER CENETTE DÜĞÜN ETTİLER\nÜÇ MELEK ORTAYA ÇIKARTTILAR YAKUT MÜCEVHER TAKTILAR YÜZÜNÜN NİKABINI AÇTILAR\nELİNE GINA YAKTILAR GÖZÜNE SÜRME ÇEKTİLER YANAĞINA KEKÜLLER KESTİLER\nİNCİ TAKDILAR BOYNUNA VERDILER ADEM ATANIN KOYNUNA DÜNYA GELMEDİ AYNINA", ""),
    (2, "ALLAH ALLAH DEDİK ATA BİNDİRDİK", None, "ALLAH ALLAH DEDİK ATA BİNDİRDİK HAYIR DUAYLA YOLA GÖNDERDİK N'ETTİN KIZILIRMAK ALLI GELİNİ ZİLHA GELİNİ", "ZİLHA: Zeliha | MARTİN: Tüfek"),
    (3, "AMASYA'NIN DAĞLARI", None, "AMASYA'NIN DAĞLARI ÜZÜMLÜDÜR BAĞLARI HAYDİ CİMDALLI KIZLAR GİYER BİNDALLI GÖNÜL GÜZELE BAĞLI", "İLVANLI: Gösterişli, süslü"),
    (4, "AMASYALI ZİLELİ PINARLARI LÜLELİ", None, "AMASYALI ZİLELİ PINARLARI LÜLELİ PINARA BİR KIZ GELMİŞ ELİ KOLU KINALI YAR ELMA ARMUT ÜZÜM", ""),
    (5, "BAHÇEYE GETİRDİ BİR CANAN BİZİ", None, "BAHÇEYE GETİRDİ BİR CANAN BİZİ GÜLLERİ SERHOŞ SELVİNİN DALLARI YAREN DOST", "CANAN: Sevgili | BAD-I SABA: Sabah yeli"),
    (6, "BANA CEVREYLEYİP GEYİP DOKUNMA", None, "BANA CEVREYLEYİP DOKUNMA GÜL YERİNE DİKENLERİ SOKUNMA GONCA GÜLLER SU İÇME", "CEVREYLEMEK: Sıkıntıya sokmak"),
    (7, "BEN BİR ÇAKI BIÇAĞIM", None, "BEN BİR ÇAKI BIÇAĞIM SEVDAN BİR YEŞİL İPEK ELMA ATTIM NAR GELDİ DAR SOKAKTAN YAR GELDİ", ""),
    (8, "BEN DE ÇIKTIM FODULLU'NUN ÜSTÜNE", None, "BEN DE ÇIKTIM FODULLU'NUN ÜSTÜNE PUNAR ÜSTÜNE SU GÖNDER YAYLALARA GÖÇERİM", "MEHEL: Yer | GUBUR: Tabanca"),
    (9, "BUGÜN BENİM EFKARIM VAR ZARIM VAR", None, "BUGÜN BENİM EFKARIM VAR ZARIM VAR CANANI ELDEN ALDIRDIM DUMANLI DAĞLAR GÜZ AYLARI", "ÖYKÜ: Muammer Badem (Özlemi) anlatısı."),
    (10, "BULGURU KAYNATIRLAR GÜZELİ AĞLATIRLAR", None, "BULGURU KAYNATIRLAR GÜZELİ AĞLATIRLAR AMASYA GENÇLERİ KENAN'IM DERT DERMAN", ""),
    (11, "ÇAKALLAR'DAN İNER VERMİŞ KÖMÜRÜ", None, "ÇAKALLAR'DAN İNER VERMİŞ KÖMÜRÜ NAFİYE'ME ULAŞTIR ÜZÜMÜ", "ÇAKALLAR: Bağlık tepe"),
    (12, "ÇIKTIM GAVAK DALINA DALINI BUDAKLADIM", None, "ÇIKTIM GAVAK DALINA YAYLANIN ÇİMENİNDE YARİMİN DUDAKLARI", ""),
    (13, "ÇIKTIM YAYLALARI GEZDİM", None, "ÇIKTIM YAYLALARI GEZDİM LALELERDEN MERCAN DİZDİM YAYLA OBASINA SEVDA", "AHU: Ceylan"),
    (14, "DAĞDAN KESTİM ÇINARI", None, "DAĞDAN KESTİM ÇINARI ÇINARIN DALI GÖZLERİMİN PINARI GURBETLİĞE DAYANAMIYOM YAR", ""),
    (15, "DEDEM BENİ BİR BAHÇIYA GÖNDERDİ", None, "DEDEM BENİ BİR BAHÇIYA GÖNDERDİ BAHÇANIN GÜLLERİ SELVİNİN DALLARI", "ÜĞRÜNMEK: Salınmak"),
    (16, "DEĞİRMEN ÖNÜNDE BİR BÖYÜK TARLA", None, "DEĞİRMEN ÖNÜNDE BİR BÖYÜK TARLA BABA NAR DANESİYİM SIRA SÖĞÜT", ""),
    (17, "DEM BE DEM GARŞIMA GELEN BÜLBÜL", None, "DEM BE DEM GARŞIMA GELEN BÜLBÜL SERİMİ SEVDAYA SALAN CENNETİN BAĞINDA", "FİRDEVS: Cennet bahçesi"),
    (18, "DOSTUN BAHÇASINA GİRSEM", None, "DOSTUN BAHÇASINA GİRSEM TOMURCUK GÜLLERİN DERSEM ZİLİFLERİN YÜZÜNE", "ZİLİF: Saç"),
    (19, "EĞLEN SANA BİR NASİHAT EDEYİM", None, "EĞLEN SANA BİR NASİHAT EDEYİM ARİF OL KELAMI DİNLE HAK SABIR", "ARİF: Anlayışlı"),
    (20, "EŞİMDEN AYRILDIM YAMANDIR HALIM", None, "EŞİMDEN AYRILDIM AŞIĞIN HALİ MECNUN DEDİKLERİ DELİ AŞKIN ŞARABI IMAN", "DOLU: Aşk şarabı"),
    (21, "EVLERİ GÖRÜNÜYOR", None, "EVLERİ GÖRÜNÜYOR GÖNÜLDÜR YERİNİYOR MEVLAM SABIR VERİYOR AYRILAN", ""),
    (22, "EVLERİNE VARDIM KAPI SÜRGÜLÜ", None, "EVLERİNE VARDIM SİYAH SAÇLAR AMASYA'NIN SELVİSİ YARİM", ""),
    (23, "FELEK ŞAD OLACAK GÜNÜN GÖRMEDİM", None, "FELEK ŞAD OLACAK GÜNÜN GÖRMEDİM GARİP GÖNLÜM EFKARA DÜŞTÜM GURBETE EYUB", ""),
    (24, "GELDİĞİNİZ EVLER DOL'OLSUN NURDAN", None, "GELDİĞİNİZ EVLER DOL'OLSUN NURDAN PİRDEN ERENLER SEMAH ON İKİ İMAM HAK", ""),
    (25, "GELİNE BAKIN GELİNE", None, "GELİNE BAKIN GELİNE KINALAR YAKMIŞ DÜĞÜN KINAN KUTLU OLSUN", ""),
    (26, "GELMİŞ İKEN BU ELLERİ GEZERİM", None, "GELMİŞ İKEN BU ELLERİ GEZERİM ÖLÜM İLE AYRILIĞIN ELİNDEN DERT", ""),
    (27, "GİDERSEN GÖNDÜREYİM", None, "GİDERSEN GÖNDÜREYİM YAR SUVAZ'A GİDİYOM SU SERPEYİM", "SUVAZ: Sivas"),
    (28, "GİDİYOM DEME BANA", None, "GİDİYOM DEME BANA HATIRIM SANA NAZLI YARİNE FELEK", ""),
    (29, "GÖKYÜZÜNDE BÖLÜK BÖLÜK DURNALAR", None, "GÖKYÜZÜNDE BÖLÜK BÖLÜK DURNALAR NAME YAZAYIM YARE DOST ELİNE", ""),
    (30, "HALAY ÇEKİN DÜZÜLSÜN", None, "HALAY ÇEKİN DÜZÜLSÜN HALEYE GİRMEYENİN YAR GÜL", ""),
    (31, "HAY EDÜBEN MEYDAN HARMAN BAŞINDA DURAN", None, "HAY EDÜBEN MEYDAN HARMAN BAŞINDA DEMİRCİOĞLU KÖROĞLU", ""),
    (32, "İNCE ÇAYIR BİÇİLMEZ", None, "İNCE ÇAYIR BİÇİLMEZ SU BULANIK İÇİLMEZ YARDAN GEÇ DERLER", ""),
    (33, "KAF U NUN HİTABI İZHAR OLMADAN", None, "KAF U NUN ADEM'LE HAVVA HAK İLE HAK İDİK MUSA İSA PIR EREN", "Edip Harabi nefesi."),
    (34, "KARŞIDADIR EVLERİ", None, "KARŞIDADIR EVLERİ YAYILIR DEVELERİ DÜŞ GÖRDÜM", ""),
    (35, "KIZ PINAR BAŞINDA TESTİ DE DOLDURUR", None, "KIZ PINAR BAŞINDA TESTİ DE DOLDURUR YAN BAKIŞIN YORGANIN", ""),
    (36, "KİLO KİLO ELMALAR PAZARLARDA SATARLAR", None, "KİLO KİLO ELMALAR AMASYA'NIN GENÇLERİ NAR GELİR YARE", ""),
    (37, "MAİL OLDUM HUB CEMALE BAKMAYA", None, "MAİL OLDUM HUB CEMALE DOST ELİNE ARZUHALİM", ""),
    (38, "MEYREM SUYA GİDİYOR", None, "MEYREM SUYA GİDİYOR SAÇLARI GÖZLERİ YAŞLI", ""),
    (39, "PENCEREDE PERDE BEN YENİ DÜŞTÜM DERDE", None, "PENCEREDE PERDE DERDE DÜŞTÜM ASKER OLDUM MEVLAM SABIR", ""),
    (40, "PINARIN BAŞINA DAŞ BEN OLAYIM", None, "PINARIN BAŞINA DAŞ BEN OLAYIM SEVDALI GELİN NARI", ""),
    (41, "SABAH OLDU GAYNANAM GELDİ", None, "SABAH OLDU GAYNANAM GELDİ KOCAM GELDİ İMAM NİKAHIN", ""),
    (42, "SABAHTAN UĞRADIM PİR DİVANINA", None, "SABAHTAN UĞRADIM PİR DİVANINA BÜLBÜL GÜL AYRILIK EFKAR", ""),
    (43, "SELAM VERDİK KADEM BASTIK BU YERE", None, "SELAM VERDİK KADEM BASTIK KAMİLLER YERİDİR PİR NASİHATİN", ""),
    (44, "TEK KAPIDAN ÇIKTIM YÜZÜM PEÇELİ", None, "TEK KAPIDAN ÇIKTIM DAĞDAN YUVARLANDI HELVACI'YA", "HELVACI: Amasya yerleşimi"),
    (45, "TOKAT'IN MEZERLİĞİ", None, "TOKAT'IN MEZERLİĞİ GELİN TOKAT'A VARACAĞIM ÜZÜM SUYU", ""),
    (46, "TÜRKİYE'MİZ ŞEREF BULDU", None, "TÜRKİYE'MİZ ŞEREF BULDU ATATÜRK'TEN İLHAM MERZİFON'DUR", ""),
    (47, "YAZI YAZDIM SOKUYA", None, "YAZI YAZDIM SOKUYA HALI KİLİM DOKUYA BAHÇANIZDA GÜL YAR", ""),
    (48, "YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN", None, "YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN BÜLBÜL AYRILIK YARİN EFKARINDAN", ""),
]


def analyze_lyrics_themes_and_sounds(text: str, rules: List[AmasyaThemeRule]) -> Tuple[List[Dict[str, object]], Dict[str, int], Dict[str, int]]:
    lowered = (text or "").lower()
    theme_hits: List[Dict[str, object]] = []
    word_counts: Dict[str, int] = {}

    for rule in rules:
        matched_stems: List[str] = []
        for stem in rule.stems:
            matches = re.findall(rf"(?<!\w){re.escape(stem.lower())}\w*", lowered)
            if matches:
                matched_stems.append(stem)
                word_counts[stem] = word_counts.get(stem, 0) + len(matches)
        if matched_stems:
            theme_hits.append({"tema": rule.theme_name, "kokler": matched_stems, "skor": sum(word_counts[s] for s in matched_stems)})

    letters = [ch for ch in lowered if ch.isalpha()]
    vowels = sum(1 for ch in letters if ch in VOWELS_TR)
    consonants = len(letters) - vowels
    sound_stats = {"Ünlü (Sesli)": vowels, "Ünsüz (Sessiz)": consonants}
    return theme_hits, word_counts, sound_stats


def parse_musicxml_bytes(xml_bytes: bytes) -> Tuple[List[NoteEvent], Optional[str], Dict[str, object]]:
    root = ET.fromstring(xml_bytes)
    title_el = root.find(".//work/work-title")
    title = title_el.text.strip() if (title_el is not None and title_el.text) else None
    part = root.find(".//part")
    if part is None:
        raise ValueError("MusicXML dosyasında <part> bulunamadı.")

    notes: List[NoteEvent] = []
    onset = 0.0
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

        for child in list(measure):
            if child.tag != "note":
                continue
            is_rest = child.find("rest") is not None
            dur_el = child.find("duration")
            q_dur = max(0.05, float(dur_el.text.strip()) / divisions) if (dur_el is not None and dur_el.text) else 1.0
            lyrics = [t.text.strip() for ly in child.findall("lyric") for t in [ly.find("text")] if t is not None and t.text and t.text.strip()]
            if not is_rest:
                pitch_el = child.find("pitch")
                if pitch_el is not None:
                    step_el, oct_el, alt_el = pitch_el.find("step"), pitch_el.find("octave"), pitch_el.find("alter")
                    if step_el is not None and oct_el is not None and step_el.text and oct_el.text:
                        step = step_el.text.strip().upper()
                        octave = int(oct_el.text.strip())
                        alter = float(alt_el.text.strip()) if (alt_el is not None and alt_el.text) else 0.0
                        midi_val = (octave + 1) * 12 + STEP_TO_SEMITONE.get(step, 0) + alter
                        prev_midi = notes[-1].pitch_midi if notes else None
                        notes.append(
                            NoteEvent(
                                pitch_midi=midi_val,
                                pitch_name=midi_to_tr_name(midi_val, alter),
                                onset=round(onset, 3),
                                duration=round(q_dur, 3),
                                interval_from_prev=round(midi_val - prev_midi, 3) if prev_midi is not None else None,
                                lyric=" ".join(lyrics),
                                alter_semitones=alter,
                                cents_offset=round(alter * 100.0, 1),
                            )
                        )
            onset += q_dur

    if not notes:
        raise ValueError("MusicXML dosyasında nota bulunamadı.")
    meta = {
        "total_measures": len(part.findall("measure")),
        "rest_measures": rest_measures,
        "key_alters": key_alters,
        "coma_notes": sum(1 for n in notes if abs(n.alter_semitones % 1.0) > 1e-3),
    }
    return notes, title, meta


def match_patterns(notes: List[NoteEvent], catalog: Dict[str, MakamProfile]) -> List[Dict[str, object]]:
    midis = [int(round(n.pitch_midi)) for n in notes]
    span = max(midis) - min(midis)
    steps = [abs(midis[i] - midis[i - 1]) for i in range(1, len(midis)) if abs(midis[i] - midis[i - 1]) > 0]
    has_coma = any(abs(n.alter_semitones % 1.0) > 1e-3 for n in notes)

    results = []
    for makam_name, profile in catalog.items():
        for pat in profile.patterns:
            span_s = max(0.0, 1.0 - abs(span - pat.span_semitones) / 5.0)
            seq_s = (sum(1 for s in steps if s in pat.midi_steps) / len(steps)) if steps else 0.0
            pct = int(round((0.55 * span_s + 0.45 * seq_s) * 100))
            results.append({
                "Makam": makam_name,
                "Kalıp": pat.name,
                "Tür": pat.category,
                "AEU": pat.aeu_formula,
                "Uyum (%)": pct,
                "Koma Notu": "12-TET yaklaşık (koma var)" if has_coma else "12-TET",
            })
    return sorted(results, key=lambda x: x["Uyum (%)"], reverse=True)[:5]


# ---------------- ARAYÜZ ----------------
st.title("🎵 TürküAnaliz — 48 Amasya Türküsü Seçici, Ses Grafiği, Makam ve Kontur")

rules = build_amasya_theme_rules()
catalog = build_makam_catalog()
corpus_df = pd.DataFrame(
    [{"sira": s, "eser_adi": t, "makam_kaydi": m, "lyrics": l, "corpus_note": n} for s, t, m, l, n in RAW_CORPUS_48_ENTRIES]
)

with st.sidebar:
    uploaded_xml = st.file_uploader("MusicXML (.xml / .musicxml) Yükle", type=["xml", "musicxml"])
    theme_filter = st.multiselect("Tema Filtresi", [r.theme_name for r in rules])
    search_q = st.text_input("Listede Ara (No / Ad / Güfte)").strip().lower()

filtered_rows = []
for _, row in corpus_df.iterrows():
    hits, _, _ = analyze_lyrics_themes_and_sounds(str(row["lyrics"]), rules)
    themes = [h["tema"] for h in hits]
    if theme_filter and not any(t in themes for t in theme_filter):
        continue
    if search_q and search_q not in str(row["sira"]) and search_q not in str(row["eser_adi"]).lower() and search_q not in str(row["lyrics"]).lower():
        continue
    filtered_rows.append(row)

filtered_df = pd.DataFrame(filtered_rows) if filtered_rows else corpus_df.iloc[:0].copy()

col_list, col_detail = st.columns([1.15, 1.85])

with col_list:
    st.subheader("48 Türkü Listesi")
    if filtered_df.empty:
        st.warning("Filtreye uyan türkü bulunamadı.")
        selected_row = corpus_df.iloc[0]
    else:
        options = [f"{int(r['sira'])}. {r['eser_adi']}" for _, r in filtered_df.iterrows()]
        chosen_label = st.radio("Türkü Seçin", options, label_visibility="collapsed")
        chosen_sira = int(chosen_label.split(".", 1)[0])
        selected_row = filtered_df[filtered_df["sira"] == chosen_sira].iloc[0]

with col_detail:
    st.subheader(f"{int(selected_row['sira'])}. {selected_row['eser_adi']}")
    theme_hits, word_counts, sound_stats = analyze_lyrics_themes_and_sounds(str(selected_row["lyrics"]), rules)

    # 1. Makamsal Yapı
    st.markdown("### 1. Makamsal Yapı")
    makam_kaydi = selected_row["makam_kaydi"]
    if makam_kaydi:
        st.success(f"Kayıtlı Makam Yapısı: **{makam_kaydi}**")
    else:
        st.info("Bu türkü için külliyatta kayıtlı makam bilgisi yok; makamsal eşleşme yalnızca MusicXML yüklendiğinde hesaplanır.")

    # 2. Tematik Kelimeler ve Ses Grafiği
    st.markdown("### 2. Tespit Edilen Tematik Kelimeler ve Ses Grafiği")
    if theme_hits:
        st.write("**Temalar:** " + ", ".join(f"{h['tema']} ({', '.join(h['kokler'])})" for h in theme_hits))
    else:
        st.caption("Kök sözlüğünde doğrudan eşleşen tema bulunmadı.")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 3.3))
    if word_counts:
        top_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)[:8]
        ax1.barh([k for k, _ in top_words][::-1], [v for _, v in top_words][::-1], color="#2b6cb0")
        ax1.set_title("Tematik Kelime/Kök Frekansı")
        ax1.set_xlabel("Geçiş Sayısı")
    else:
        ax1.text(0.5, 0.5, "Eşleşen kök yok", ha="center", va="center")
        ax1.set_title("Tematik Kelime/Kök Frekansı")

    ax2.bar(list(sound_stats.keys()), list(sound_stats.values()), color=["#d97706", "#334155"])
    ax2.set_title("Güfte Ses (Ünlü / Ünsüz) Dağılımı")
    ax2.set_ylabel("Harf Sayısı")
    plt.tight_layout()
    st.pyplot(fig, clear_figure=True)

    # 3. Hesaplamalı Kontur
    st.markdown("### 3. Hesaplamalı Kontur")
    if uploaded_xml is not None:
        notes, xml_title, meta = parse_musicxml_bytes(uploaded_xml.getvalue())
        st.caption(
            f"Kaynak: {uploaded_xml.name} ({xml_title or '-'}) | Ölçü: {meta['total_measures']} "
            f"(Boş: {meta['rest_measures']}) | Donanım Koma: {', '.join(meta['key_alters']) or 'Yok'} | Komalı Nota: {meta['coma_notes']}"
        )
        fig_c, ax_c = plt.subplots(figsize=(10, 3.4))
        x_vals = [n.onset for n in notes]
        y_vals = [n.pitch_midi for n in notes]
        ax_c.plot(x_vals, y_vals, color="#0f766e", linewidth=1.6, label="MIDI Konturu")
        coma_x = [n.onset for n in notes if abs(n.alter_semitones % 1.0) > 1e-3]
        coma_y = [n.pitch_midi for n in notes if abs(n.alter_semitones % 1.0) > 1e-3]
        if coma_x:
            ax_c.scatter(coma_x, coma_y, color="#dc2626", s=26, zorder=4, label="Komalı Nota (<alter>)")
        ax_c.set_xlabel("Zaman (Çeyrek Nota Birimi)")
        ax_c.set_ylabel("MIDI Perde")
        ax_c.set_title("Hesaplamalı Ezgi Konturu")
        ax_c.legend(loc="best")
        plt.tight_layout()
        st.pyplot(fig_c, clear_figure=True)

        st.markdown("**Aday Dörtlü / Beşli Eşleşmeleri (12-TET Yaklaşık)**")
        st.dataframe(pd.DataFrame(match_patterns(notes, catalog)), use_container_width=True, hide_index=True)
    else:
        lines = [ln.strip() for ln in str(selected_row["lyrics"]).splitlines() if ln.strip()]
        line_lengths = [len(ln.split()) for ln in lines] or [0]
        fig_p, ax_p = plt.subplots(figsize=(10, 2.4))
        ax_p.plot(range(1, len(line_lengths) + 1), line_lengths, marker="o", color="#64748b")
        ax_p.set_title("MusicXML Yok — Dize Uzunluğu Ön-Konturu (Yer Tutucu / Makamsal Kontur Değil)")
        ax_p.set_xlabel("Dize No")
        ax_p.set_ylabel("Sözcük Sayısı")
        plt.tight_layout()
        st.pyplot(fig_p, clear_figure=True)

    with st.expander("Birincil Güfte (`lyrics`) ve İzole Not (`corpus_note`)", expanded=False):
        c_a, c_b = st.columns(2)
        c_a.text_area("lyrics", value=str(selected_row["lyrics"]), height=180, disabled=True)
        c_b.text_area("corpus_note (analiz dışı)", value=str(selected_row["corpus_note"]) or "(Not yok)", height=180, disabled=True)
