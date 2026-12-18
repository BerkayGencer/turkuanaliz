from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — 48 Amasya Türküsü | Tema, Dörtlü/Beşli & MusicXML",
    page_icon="🎵",
    layout="wide",
)

NOTE_NAMES_TR = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
STEP_TO_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
STOPWORDS_TR = {
    "ve", "ile", "de", "da", "ki", "bir", "bu", "şu", "o", "ben", "sen", "biz", "siz",
    "için", "gibi", "kadar", "diye", "ama", "hem", "ya", "ey", "ah", "aman", "of", "uf",
    "var", "yok", "olan", "oldu", "olur", "dedi", "bana", "sana", "çok", "her", "hiç",
    "mi", "mı", "mu", "mü", "ne", "nasıl", "nerede", "leyli", "can",
}


@dataclass
class NoteEvent:
    idx: int
    pitch_midi: float
    pitch_name: str
    onset: float
    duration: float
    lyric_raw: str
    lyric_norm: str
    alter_semitones: float
    cents_offset: float


@dataclass
class CinsDef:
    name: str
    category: str  # "Dörtlü" veya "Beşli"
    midi_steps: List[int]
    span_semitones: int
    aeu_formula: str
    description: str


@dataclass
class ThemeRule:
    theme: str
    framework: str
    stems: List[str]
    inclusion: str
    exclusion: str = "corpus_note (sözlük, öykü, kaynak) analiz dışıdır."


def tr_lower(text: str) -> str:
    return (text or "").replace("İ", "i").replace("I", "ı").lower()


def tokenize_tr(text: str) -> List[str]:
    cleaned = re.sub(r"[^\wçğıöşüâîû'\-]", " ", tr_lower(text))
    return [t.strip("'-") for t in cleaned.split() if len(t.strip("'-")) >= 2 and t.strip("'-") not in STOPWORDS_TR]


def stem_tr(tok: str) -> str:
    for suf in ("larından", "lerinden", "larımız", "lerimiz", "daki", "deki", "ların", "lerin", "ları", "leri", "lar", "ler", "dan", "den", "tan", "ten", "ıma", "ime", "ım", "im", "um", "üm", "da", "de", "ya", "ye"):
        if len(tok) > len(suf) + 2 and tok.endswith(suf):
            return tok[: -len(suf)]
    return tok


def midi_to_tr_name(midi_val: float, alter_semitones: float = 0.0) -> str:
    m_int = int(round(midi_val))
    octave = (m_int // 12) - 1
    base = f"{NOTE_NAMES_TR[m_int % 12]}{octave}"
    if abs(alter_semitones % 1.0) > 1e-3:
        cents = int(round(alter_semitones * 100))
        return f"{base} ({'+' if cents > 0 else ''}{cents}c)"
    return base


def build_all_dortlu_besli() -> List[CinsDef]:
    """Arel-Ezgi-Uzdilek (AEU) sistemindeki tüm temel ve şed/birleşik dörtlü ve beşliler (12-TET yaklaşımı + AEU formülü)."""
    return [
        # DÖRTLÜLER
        CinsDef("Çargâh Dörtlüsü", "Dörtlü", [2, 2, 1], 5, "T - T - B", "Tam + Tam + Bakiye"),
        CinsDef("Buselik Dörtlüsü", "Dörtlü", [2, 1, 2], 5, "T - B - T", "Tam + Bakiye + Tam"),
        CinsDef("Kürdî Dörtlüsü", "Dörtlü", [1, 2, 2], 5, "B - T - T", "Bakiye + Tam + Tam"),
        CinsDef("Rast Dörtlüsü", "Dörtlü", [2, 2, 1], 5, "T - K - S", "Tanini + K. Mücenneb + Sadece"),
        CinsDef("Uşşak Dörtlüsü", "Dörtlü", [2, 1, 2], 5, "K - S - T", "K. Mücenneb + Sadece + Tanini"),
        CinsDef("Hicaz Dörtlüsü", "Dörtlü", [1, 3, 1], 5, "S - A - B", "Sadece + Artık İkili + Bakiye"),
        CinsDef("Zengûle Dörtlüsü", "Dörtlü", [1, 3, 1], 5, "B - A - S", "Bakiye + Artık İkili + Mücenneb"),
        CinsDef("Saba Dörtlüsü", "Dörtlü", [2, 1, 1], 4, "K - S - B", "K. Mücenneb + Sadece + Bakiye"),
        CinsDef("Segâh Dörtlüsü", "Dörtlü", [1, 2, 2], 5, "S - T - K", "Segâh eksenli (koma duyarlı)"),
        CinsDef("Hüzzam Dörtlüsü", "Dörtlü", [1, 3, 1], 5, "S - A - B", "Segâh/Hüzzam eksenli (koma duyarlı)"),
        CinsDef("Nikriz Dörtlüsü", "Dörtlü", [2, 3, 1], 6, "T - A - B", "Genişlemiş/Artık ikilili dörtlü"),
        CinsDef("Ferahnak / Eviç Dörtlüsü", "Dörtlü", [2, 2, 1], 5, "B - T - T", "Üst bölge dörtlüsü"),
        CinsDef("Müstaar Dörtlüsü", "Dörtlü", [2, 1, 2], 5, "K - S - T", "Müstaar eksenli dörtlü"),
        # BEŞLİLER
        CinsDef("Çargâh Beşlisi", "Beşli", [2, 2, 1, 2], 7, "T - T - B - T", "Çargâh dörtlüsü + Tanini"),
        CinsDef("Buselik Beşlisi", "Beşli", [2, 1, 2, 2], 7, "T - B - T - T", "Buselik dörtlüsü + Tanini"),
        CinsDef("Kürdî Beşlisi", "Beşli", [1, 2, 2, 2], 7, "B - T - T - T", "Kürdî dörtlüsü + Tanini"),
        CinsDef("Rast Beşlisi", "Beşli", [2, 2, 1, 2], 7, "T - K - S - T", "Rast dörtlüsü + Tanini"),
        CinsDef("Hüseyni Beşlisi", "Beşli", [2, 1, 2, 2], 7, "K - S - T - T", "Uşşak dörtlüsü + Tanini"),
        CinsDef("Hicaz Beşlisi", "Beşli", [1, 3, 1, 2], 7, "S - A - B - T", "Hicaz dörtlüsü + Tanini"),
        CinsDef("Nikriz Beşlisi", "Beşli", [2, 3, 1, 1], 7, "T - A - B - T", "Tanini + Artık İkili + Bakiye + Tanini"),
        CinsDef("Muhayyer Beşlisi", "Beşli", [2, 1, 2, 2], 7, "K - S - T - T", "Hüseyni eksenli üst beşli"),
        CinsDef("Segâh Beşlisi", "Beşli", [1, 2, 2, 2], 7, "S - T - K - T", "Segâh eksenli beşli"),
        CinsDef("Hüzzam Beşlisi", "Beşli", [1, 3, 1, 2], 7, "S - A - B - T", "Hüzzam eksenli beşli"),
        CinsDef("Nihavend Beşlisi", "Beşli", [2, 1, 2, 2], 7, "T - B - T - T", "Buselik/Nihavend eksenli beşli"),
    ]


MAKAM_OPTIONS = [
    "Uşşak", "Hüseyni", "Beyati", "Hicaz", "Rast", "Kürdi",
    "Buselik", "Segâh", "Hüzzam", "Saba", "Nihavend", "Nikriz", "Çargâh",
]


def build_theme_rules() -> List[ThemeRule]:
    return [
        ThemeRule(
            theme="Aşk, Ayrılık ve Hasret",
            framework="Lirik Halk Şiiri / Ayrılık–Vuslat İzleği",
            stems=["sevda", "yar", "yarim", "hasret", "ayrılık", "gurbet", "ağla", "gönül", "canan", "efkar", "zar", "mecnun", "dert", "naz", "özle"],
            inclusion="Özlem, gurbet, vuslat beklentisi, sitem ve ayrılık bildiren kelimeler.",
        ),
        ThemeRule(
            theme="Tören, Kına ve Toplumsal Bellek",
            framework="İşlevsel Halkbilimi (Rite of Passage)",
            stems=["kına", "gına", "düğün", "gelin", "ağıt", "semah", "halay", "haley", "nikah", "melek", "bayram", "oyun", "bindallı", "güveyi"],
            inclusion="Kına, düğün, semah, halay ve toplumsal ritüel terimleri.",
        ),
        ThemeRule(
            theme="Doğa, Mekân ve Yerel İmgelem",
            framework="Ekoeleştiri & Yerel Coğrafya Göstergebilimi",
            stems=["dağ", "ırmak", "kızılırmak", "bahçe", "bahça", "pınar", "punar", "yayla", "selvi", "çınar", "söğüt", "gül", "lale", "amasya", "zile", "suluova", "merzifon", "fodullu", "tokat", "suvaz", "helvacı", "çakallar", "köy", "yol", "su"],
            inclusion="Doğa öğeleri, flora/fauna ve Amasya/çevre yer adları.",
        ),
        ThemeRule(
            theme="Dinî, Tasavvufi ve Ahlaki Öğüt",
            framework="Tekke–Alevi/Bektaşi Mazmun & Hikmet Geleneği",
            stems=["hak", "allah", "nida", "adem", "havva", "mevla", "dua", "sabır", "nasihat", "arif", "pir", "eren", "imam", "cennet", "iman", "eyub", "musa", "isa", "kamil"],
            inclusion="İlahi hitap, nefes/deyiş mazmunları ve ahlaki öğüt kelimeleri.",
        ),
        ThemeRule(
            theme="Mizah, Gündelik Yaşam ve Tarih",
            framework="Gündelik Hayat Sosyolojisi & Taşlama",
            stems=["kahve", "bulgur", "kömür", "elma", "armut", "üzüm", "nar", "kaynana", "gaynana", "koca", "asker", "atatürk", "türkiye", "soku", "halı", "kilim", "testi", "değirmen", "çarşı"],
            inclusion="Mutfak/ev eşyası, taşlama, aile rolleri ve tarihsel göndermeler.",
        ),
    ]


# 48 Amasya Türküsü (birincil güfte 'lyrics' ve analiz dışı 'corpus_note' ayrıdır)
RAW_CORPUS_48_ENTRIES: List[Tuple[int, str, str, str]] = [
    (1, "ADEM HAVVA'YI YARATTI", "ADEM HAVVA'YI YARATTI ADEM HAVVA'YA EL UZATTI HAK TEALADAN NIDA ERDI\nHAVVA ANAYI GELİN ETTİLER CENETTE DÜĞÜN ETTİLER\nÜÇ MELEK ORTAYA ÇIKARTTILAR YAKUT MÜCEVHER TAKTILAR YÜZÜNÜN NİKABINI AÇTILAR\nELİNE GINA YAKTILAR GÖZÜNE SÜRME ÇEKTİLER YANAĞINA KEKÜLLER KESTİLER\nİNCİ TAKDILAR BOYNUNA VERDILER ADEM ATANIN KOYNUNA DÜNYA GELMEDİ AYNINA", ""),
    (2, "ALLAH ALLAH DEDİK ATA BİNDİRDİK", "ALLAH ALLAH DEDİK ATA BİNDİRDİK HAYIR DUAYLA YOLA GÖNDERDİK N'ETTİN KIZILIRMAK ALLI GELİNİ ZİLHA GELİNİ", "ZİLHA: Zeliha | MARTİN: Tüfek"),
    (3, "AMASYA'NIN DAĞLARI", "AMASYA'NIN DAĞLARI ÜZÜMLÜDÜR BAĞLARI HAYDİ CİMDALLI KIZLAR GİYER BİNDALLI GÖNÜL GÜZELE BAĞLI", "İLVANLI: Gösterişli"),
    (4, "AMASYALI ZİLELİ PINARLARI LÜLELİ", "AMASYALI ZİLELİ PINARLARI LÜLELİ PINARA BİR KIZ GELMİŞ ELİ KOLU KINALI YAR ELMA ARMUT ÜZÜM", ""),
    (5, "BAHÇEYE GETİRDİ BİR CANAN BİZİ", "BAHÇEYE GETİRDİ BİR CANAN BİZİ GÜLLERİ SERHOŞ SELVİNİN DALLARI YAREN DOST", "CANAN: Sevgili"),
    (6, "BANA CEVREYLEYİP GEYİP DOKUNMA", "BANA CEVREYLEYİP DOKUNMA GÜL YERİNE DİKENLERİ SOKUNMA GONCA GÜLLER SU İÇME", "CEVREYLEMEK: Sıkıntıya sokmak"),
    (7, "BEN BİR ÇAKI BIÇAĞIM", "BEN BİR ÇAKI BIÇAĞIM SEVDAN BİR YEŞİL İPEK ELMA ATTIM NAR GELDİ DAR SOKAKTAN YAR GELDİ", ""),
    (8, "BEN DE ÇIKTIM FODULLU'NUN ÜSTÜNE", "BEN DE ÇIKTIM FODULLU'NUN ÜSTÜNE PUNAR ÜSTÜNE SU GÖNDER YAYLALARA GÖÇERİM", "MEHEL: Yer"),
    (9, "BUGÜN BENİM EFKARIM VAR ZARIM VAR", "BUGÜN BENİM EFKARIM VAR ZARIM VAR CANANI ELDEN ALDIRDIM DUMANLI DAĞLAR GÜZ AYLARI", "Muammer Badem (Özlemi) öyküsü"),
    (10, "BULGURU KAYNATIRLAR GÜZELİ AĞLATIRLAR", "BULGURU KAYNATIRLAR GÜZELİ AĞLATIRLAR AMASYA GENÇLERİ KENAN'IM DERT DERMAN", ""),
    (11, "ÇAKALLAR'DAN İNER VERMİŞ KÖMÜRÜ", "ÇAKALLAR'DAN İNER VERMİŞ KÖMÜRÜ NAFİYE'ME ULAŞTIR ÜZÜMÜ", "ÇAKALLAR: Bağlık tepe"),
    (12, "ÇIKTIM GAVAK DALINA DALINI BUDAKLADIM", "ÇIKTIM GAVAK DALINA YAYLANIN ÇİMENİNDE YARİMİN DUDAKLARI", ""),
    (13, "ÇIKTIM YAYLALARI GEZDİM", "ÇIKTIM YAYLALARI GEZDİM LALELERDEN MERCAN DİZDİM YAYLA OBASINA SEVDA", "AHU: Ceylan"),
    (14, "DAĞDAN KESTİM ÇINARI", "DAĞDAN KESTİM ÇINARI ÇINARIN DALI GÖZLERİMİN PINARI GURBETLİĞE DAYANAMIYOM YAR", ""),
    (15, "DEDEM BENİ BİR BAHÇIYA GÖNDERDİ", "DEDEM BENİ BİR BAHÇIYA GÖNDERDİ BAHÇANIN GÜLLERİ SELVİNİN DALLARI", "ÜĞRÜNMEK: Salınmak"),
    (16, "DEĞİRMEN ÖNÜNDE BİR BÖYÜK TARLA", "DEĞİRMEN ÖNÜNDE BİR BÖYÜK TARLA BABA NAR DANESİYİM SIRA SÖĞÜT", ""),
    (17, "DEM BE DEM GARŞIMA GELEN BÜLBÜL", "DEM BE DEM GARŞIMA GELEN BÜLBÜL SERİMİ SEVDAYA SALAN CENNETİN BAĞINDA", "FİRDEVS: Cennet bahçesi"),
    (18, "DOSTUN BAHÇASINA GİRSEM", "DOSTUN BAHÇASINA GİRSEM TOMURCUK GÜLLERİN DERSEM ZİLİFLERİN YÜZÜNE", "ZİLİF: Saç"),
    (19, "EĞLEN SANA BİR NASİHAT EDEYİM", "EĞLEN SANA BİR NASİHAT EDEYİM ARİF OL KELAMI DİNLE HAK SABIR", "ARİF: Anlayışlı"),
    (20, "EŞİMDEN AYRILDIM YAMANDIR HALIM", "EŞİMDEN AYRILDIM AŞIĞIN HALİ MECNUN DEDİKLERİ DELİ AŞKIN ŞARABI IMAN", "DOLU: Aşk şarabı"),
    (21, "EVLERİ GÖRÜNÜYOR", "EVLERİ GÖRÜNÜYOR GÖNÜLDÜR YERİNİYOR MEVLAM SABIR VERİYOR AYRILAN", ""),
    (22, "EVLERİNE VARDIM KAPI SÜRGÜLÜ", "EVLERİNE VARDIM SİYAH SAÇLAR AMASYA'NIN SELVİSİ YARİM", ""),
    (23, "FELEK ŞAD OLACAK GÜNÜN GÖRMEDİM", "FELEK ŞAD OLACAK GÜNÜN GÖRMEDİM GARİP GÖNLÜM EFKARA DÜŞTÜM GURBETE EYUB", ""),
    (24, "GELDİĞİNİZ EVLER DOL'OLSUN NURDAN", "GELDİĞİNİZ EVLER DOL'OLSUN NURDAN PİRDEN ERENLER SEMAH ON İKİ İMAM HAK", ""),
    (25, "GELİNE BAKIN GELİNE", "GELİNE BAKIN GELİNE KINALAR YAKMIŞ DÜĞÜN KINAN KUTLU OLSUN", ""),
    (26, "GELMİŞ İKEN BU ELLERİ GEZERİM", "GELMİŞ İKEN BU ELLERİ GEZERİM ÖLÜM İLE AYRILIĞIN ELİNDEN DERT", ""),
    (27, "GİDERSEN GÖNDÜREYİM", "GİDERSEN GÖNDÜREYİM YAR SUVAZ'A GİDİYOM SU SERPEYİM", "SUVAZ: Sivas"),
    (28, "GİDİYOM DEME BANA", "GİDİYOM DEME BANA HATIRIM SANA NAZLI YARİNE FELEK", ""),
    (29, "GÖKYÜZÜNDE BÖLÜK BÖLÜK DURNALAR", "GÖKYÜZÜNDE BÖLÜK BÖLÜK DURNALAR NAME YAZAYIM YARE DOST ELİNE", ""),
    (30, "HALAY ÇEKİN DÜZÜLSÜN", "HALAY ÇEKİN DÜZÜLSÜN HALEYE GİRMEYENİN YAR GÜL", ""),
    (31, "HAY EDÜBEN MEYDAN HARMAN BAŞINDA DURAN", "HAY EDÜBEN MEYDAN HARMAN BAŞINDA DEMİRCİOĞLU KÖROĞLU", ""),
    (32, "İNCE ÇAYIR BİÇİLMEZ", "İNCE ÇAYIR BİÇİLMEZ SU BULANIK İÇİLMEZ YARDAN GEÇ DERLER", ""),
    (33, "KAF U NUN HİTABI İZHAR OLMADAN", "KAF U NUN ADEM'LE HAVVA HAK İLE HAK İDİK MUSA İSA PIR EREN", "Edip Harabi nefesi"),
    (34, "KARŞIDADIR EVLERİ", "KARŞIDADIR EVLERİ YAYILIR DEVELERİ DÜŞ GÖRDÜM", ""),
    (35, "KIZ PINAR BAŞINDA TESTİ DE DOLDURUR", "KIZ PINAR BAŞINDA TESTİ DE DOLDURUR YAN BAKIŞIN YORGANIN", ""),
    (36, "KİLO KİLO ELMALAR PAZARLARDA SATARLAR", "KİLO KİLO ELMALAR AMASYA'NIN GENÇLERİ NAR GELİR YARE", ""),
    (37, "MAİL OLDUM HUB CEMALE BAKMAYA", "MAİL OLDUM HUB CEMALE DOST ELİNE ARZUHALİM", ""),
    (38, "MEYREM SUYA GİDİYOR", "MEYREM SUYA GİDİYOR SAÇLARI GÖZLERİ YAŞLI", ""),
    (39, "PENCEREDE PERDE BEN YENİ DÜŞTÜM DERDE", "PENCEREDE PERDE DERDE DÜŞTÜM ASKER OLDUM MEVLAM SABIR", ""),
    (40, "PINARIN BAŞINA DAŞ BEN OLAYIM", "PINARIN BAŞINA DAŞ BEN OLAYIM SEVDALI GELİN NARI", ""),
    (41, "SABAH OLDU GAYNANAM GELDİ", "SABAH OLDU GAYNANAM GELDİ KOCAM GELDİ İMAM NİKAHIN", ""),
    (42, "SABAHTAN UĞRADIM PİR DİVANINA", "SABAHTAN UĞRADIM PİR DİVANINA BÜLBÜL GÜL AYRILIK EFKAR", ""),
    (43, "SELAM VERDİK KADEM BASTIK BU YERE", "SELAM VERDİK KADEM BASTIK KAMİLLER YERİDİR PİR NASİHATİN", ""),
    (44, "TEK KAPIDAN ÇIKTIM YÜZÜM PEÇELİ", "TEK KAPIDAN ÇIKTIM DAĞDAN YUVARLANDI HELVACI'YA", "HELVACI: Amasya yerleşimi"),
    (45, "TOKAT'IN MEZERLİĞİ", "TOKAT'IN MEZERLİĞİ GELİN TOKAT'A VARACAĞIM ÜZÜM SUYU", ""),
    (46, "TÜRKİYE'MİZ ŞEREF BULDU", "TÜRKİYE'MİZ ŞEREF BULDU ATATÜRK'TEN İLHAM MERZİFON'DUR", ""),
    (47, "YAZI YAZDIM SOKUYA", "YAZI YAZDIM SOKUYA HALI KİLİM DOKUYA BAHÇANIZDA GÜL YAR", ""),
    (48, "YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN", "YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN BÜLBÜL AYRILIK YARİN EFKARINDAN", ""),
]


def parse_musicxml(xml_bytes: bytes) -> Tuple[List[NoteEvent], Optional[str], Dict[str, object]]:
    root = ET.fromstring(xml_bytes)
    t_el = root.find(".//work/work-title")
    title = t_el.text.strip() if (t_el is not None and t_el.text) else None
    part = root.find(".//part")
    if part is None:
        raise ValueError("MusicXML içinde <part> bulunamadı.")

    notes: List[NoteEvent] = []
    onset = 0.0
    divisions = 1.0
    idx = 1
    coma_count = 0

    for measure in part.findall("measure"):
        d_el = measure.find("attributes/divisions")
        if d_el is not None and d_el.text:
            try:
                divisions = max(1.0, float(d_el.text.strip()))
            except ValueError:
                pass
        for child in list(measure):
            if child.tag != "note":
                continue
            dur_el = child.find("duration")
            q_dur = max(0.05, float(dur_el.text.strip()) / divisions) if (dur_el is not None and dur_el.text) else 1.0
            if child.find("rest") is not None:
                onset += q_dur
                continue
            p_el = child.find("pitch")
            if p_el is not None:
                st_el, oc_el, al_el = p_el.find("step"), p_el.find("octave"), p_el.find("alter")
                if st_el is not None and oc_el is not None and st_el.text and oc_el.text:
                    step = st_el.text.strip().upper()
                    octv = int(oc_el.text.strip())
                    alter = float(al_el.text.strip()) if (al_el is not None and al_el.text) else 0.0
                    if abs(alter % 1.0) > 1e-3:
                        coma_count += 1
                    midi_val = (octv + 1) * 12 + STEP_TO_SEMITONE.get(step, 0) + alter
                    lyric_parts = [
                        tx.text.strip()
                        for ly in child.findall("lyric")
                        for tx in [ly.find("text")]
                        if tx is not None and tx.text and tx.text.strip()
                    ]
                    lyr_raw = " ".join(lyric_parts)
                    notes.append(
                        NoteEvent(
                            idx=idx,
                            pitch_midi=midi_val,
                            pitch_name=midi_to_tr_name(midi_val, alter),
                            onset=round(onset, 3),
                            duration=round(q_dur, 3),
                            lyric_raw=lyr_raw,
                            lyric_norm=tr_lower(lyr_raw),
                            alter_semitones=alter,
                            cents_offset=round(alter * 100.0, 1),
                        )
                    )
                    idx += 1
            onset += q_dur

    return notes, title, {"note_count": len(notes), "coma_notes": coma_count}


def match_cins(midi_vals: List[float], cins_list: List[CinsDef]) -> Tuple[str, str, int]:
    if len(midi_vals) < 2:
        return "Yetersiz Nota", "-", 0
    rounded = [int(round(m)) for m in midi_vals]
    span = max(rounded) - min(rounded)
    steps = [abs(rounded[i] - rounded[i - 1]) for i in range(1, len(rounded)) if abs(rounded[i] - rounded[i - 1]) > 0]
    best = None
    best_score = -1.0
    for c in cins_list:
        s_span = max(0.0, 1.0 - abs(span - c.span_semitones) / 5.0)
        s_step = (sum(1 for st in steps if st in c.midi_steps) / len(steps)) if steps else 0.0
        sc = 0.55 * s_span + 0.45 * s_step
        if sc > best_score:
            best_score = sc
            best = c
    if best is None:
        return "Belirsiz", "-", 0
    return best.name, best.category, int(round(best_score * 100))


def map_song_themes(lyrics: str, rules: List[ThemeRule]) -> List[Dict[str, object]]:
    tokens = tokenize_tr(lyrics)
    rows = []
    for r in rules:
        matched_words = []
        for t in tokens:
            ts = stem_tr(t)
            if any(ts.startswith(stem_tr(sd)) or stem_tr(sd).startswith(ts) for sd in r.stems):
                matched_words.append(t)
        if matched_words:
            rows.append({
                "tema": r.theme,
                "cerceve": r.framework,
                "kelimeler": sorted(set(matched_words)),
                "adet": len(matched_words),
            })
    return rows


# ---------------- ARAYÜZ ----------------
st.title("🎵 TürküAnaliz — 48 Amasya Türküsü | Çoklu Seçim, Tema & Dörtlü/Beşli Analizi")

cins_library = build_all_dortlu_besli()
theme_rules = build_theme_rules()
song_labels = [f"{s}. {title}" for s, title, _, _ in RAW_CORPUS_48_ENTRIES]
song_by_label = {f"{s}. {title}": (s, title, lyr, note) for s, title, lyr, note in RAW_CORPUS_48_ENTRIES}

with st.sidebar:
    st.header("1. Çoklu Seçimler")
    selected_songs = st.multiselect("Türküleri Seçin (Çoklu)", song_labels, default=[song_labels[0]])
    assigned_makams = st.multiselect("Makam Atayın (Çoklu)", MAKAM_OPTIONS, default=["Uşşak"])
    st.header("2. MusicXML Dosyası")
    xml_files = st.file_uploader("MusicXML (.xml / .musicxml) Yükleyin", type=["xml", "musicxml"], accept_multiple_files=True)

if not selected_songs:
    st.warning("Sol menüden en az bir türkü seçin.")
    st.stop()

# Dörtlü / Beşli referans tablosu
with st.expander("Sistemdeki Tüm Dörtlü ve Beşliler (AEU Kütüphanesi)", expanded=False):
    st.dataframe(
        [{"Kalıp": c.name, "Tür": c.category, "AEU": c.aeu_formula, "12-TET Adımlar": str(c.midi_steps), "Genişlik": c.span_semitones, "Açıklama": c.description} for c in cins_library],
        use_container_width=True,
        hide_index=True,
    )

# MusicXML verilerini oku
parsed_notes_all: List[NoteEvent] = []
if xml_files:
    st.markdown("### Yüklenen MusicXML Özetleri")
    for xf in xml_files:
        notes, x_title, meta = parse_musicxml(xf.getvalue())
        parsed_notes_all.extend(notes)
        st.caption(f"**{xf.name}** ({x_title or '-'}) — Nota: {meta['note_count']} | Komalı Nota: {meta['coma_notes']}")

# Seçili türkülerin tematik kelime + makam dizisi + dörtlü/beşli verilerini topla
theme_buckets: Dict[str, List[Dict[str, object]]] = {r.theme: [] for r in theme_rules}

st.markdown("### Seçili Türkülerin Dizi (1, 2, 3...) ve Tematik Kelime Analizi")
makam_label = ", ".join(assigned_makams) if assigned_makams else "Atanmadı"

for rank_idx, s_label in enumerate(selected_songs, start=1):
    sira, title, lyrics, note = song_by_label[s_label]
    t_hits = map_song_themes(lyrics, theme_rules)
    st.markdown(f"#### {rank_idx}. [{sira}] {title} — Atanan Makam: `{makam_label}`")

    if not t_hits:
        st.caption("Bu türküde tanımlı akademik tema gövdeleriyle doğrudan eşleşme bulunmadı.")
        continue

    for h in t_hits:
        tema_adi = str(h["tema"])
        kelimeler = list(h["kelimeler"])
        for w in kelimeler:
            # Eğer MusicXML yüklendiyse kelimeyle eşleşen notaları bul; yoksa güfte içi geçiş sayısını kullan
            matched_notes = [n for n in parsed_notes_all if n.lyric_norm and (stem_tr(w) in n.lyric_norm or n.lyric_norm in stem_tr(w))]
            if matched_notes:
                midis = [n.pitch_midi for n in matched_notes]
                avg_midi = float(np.mean(midis))
                cins_name, cins_cat, cins_pct = match_cins(midis, cins_library)
                kaynak = f"MusicXML ({len(matched_notes)} nota)"
            else:
                # Güfteden sayısal ortalama yerine yer tutucu dize-konumu ortalaması (açıkça işaretli)
                occ = [i + 1 for i, tok in enumerate(tokenize_tr(lyrics)) if stem_tr(tok) == stem_tr(w)]
                avg_midi = float(np.mean(occ)) if occ else 0.0
                cins_name, cins_cat, cins_pct = ("MusicXML Gerekli", "-", 0)
                kaynak = f"Güfte Sıra Ort. ({len(occ)} geçiş)"

            theme_buckets[tema_adi].append({
                "Dizi No": rank_idx,
                "Türkü": f"{sira}. {title}",
                "Atanan Makam": makam_label,
                "Tematik Kelime": w,
                "Sayısal Ortalama": round(avg_midi, 2),
                "Dörtlü / Beşli": f"{cins_name} ({cins_cat}, %{cins_pct})" if cins_pct else cins_name,
                "Veri Kaynağı": kaynak,
            })

# EN SONDA: HER TEMANIN ALTINDA GRAFİK VE TABLO
st.markdown("---")
st.header("Tema Bazlı Birleşik Grafikler ve Tablolar")

for r in theme_rules:
    rows = theme_buckets[r.theme]
    if not rows:
        continue
    df_t = pd.DataFrame(rows)
    st.subheader(f"Tema: {r.theme}")
    st.caption(f"Kuramsal Çerçeve: {r.framework} | Dahil Etme: {r.inclusion} | {r.exclusion}")

    fig, ax = plt.subplots(figsize=(10, 3.2))
    chart_df = df_t.groupby("Tematik Kelime", as_index=False)["Sayısal Ortalama"].mean().sort_values("Sayısal Ortalama", ascending=False).head(12)
    ax.bar(chart_df["Tematik Kelime"], chart_df["Sayısal Ortalama"], color="#1d4ed8")
    ax.set_ylabel("Sayısal Ortalama (MIDI / Konum)")
    ax.set_title(f"{r.theme} — Tematik Kelime Ortalamaları")
    plt.xticks(rotation=30, ha="right")
    plt.tight_layout()
    st.pyplot(fig, clear_figure=True)

    st.dataframe(df_t, use_container_width=True, hide_index=True)
