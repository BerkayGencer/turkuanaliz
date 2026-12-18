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
            corpus_basis="48 Amasya türküsü (birincil güfte)",
            definition="Sevgiliye özlem, gurbet, vuslat beklentisi ve ayrılık acısı.",
            inclusion_rule="Birincil güftedeki duygusal/ilişkisel anlatı öğeleri.",
            exclusion_rule="corpus_note içindeki sözlük, öykü, kaynak ve açıklamalar.",
            stems=["sevda", "yar", "yarim", "hasret", "ayrılık", "gurbet", "ağla", "gönül", "canan", "efkar", "zar", "mecbur", "mecnun", "düş", "dert"],
        ),
        AmasyaThemeRule(
            theme_name="Tören, Kına ve Toplumsal Bellek",
            corpus_basis="48 Amasya türküsü (birincil güfte)",
            definition="Kına, düğün, gelinlik, semah, ağıt, halay ve kolektif ritüeller.",
            inclusion_rule="Törensel işlev taşıyan güfte dizeleri ve kalıpları.",
            exclusion_rule="Dipnot, derleme künyesi ve sözlük tanımları.",
            stems=["kına", "düğün", "gelin", "ağıt", "semah", "halay", "haley", "nikah", "melek", "bayram", "oyun", "bindallı"],
        ),
        AmasyaThemeRule(
            theme_name="Doğa, Mekân ve Yerel İmgelem",
            corpus_basis="48 Amasya türküsü (birincil güfte)",
            definition="Dağ, ırmak, bahçe, pınar, yayla, mevsim ve Amasya/çevre coğrafyası.",
            inclusion_rule="Doğrudan peyzaj veya mekân kuran imgeler.",
            exclusion_rule="Metaforik olmayan başlık/künye bilgileri.",
            stems=["dağ", "ırmak", "kızılırmak", "bahçe", "bahça", "pınar", "yayla", "selvi", "çınar", "söğüt", "gül", "lale", "amasya", "zile", "suluova", "merzifon", "fodullu", "tokat", "suvaz", "helvacı", "çakallar"],
        ),
        AmasyaThemeRule(
            theme_name="Dinî, Tasavvufi ve Ahlaki Öğüt",
            corpus_basis="48 Amasya türküsü (birincil güfte)",
            definition="Yaratılış, niyaz, pir/erenler, sabır, nasihat ve ilahi hitap.",
            inclusion_rule="Birincil güftedeki inanç, hikmet ve öğüt göndermeleri.",
            exclusion_rule="Tarihsel açıklama ve öykü notları.",
            stems=["hak", "allah", "nida", "adem", "havva", "mevla", "dua", "sabır", "nasİhat", "nasihat", "arif", "pir", "eren", "imam", "cennet", "iman", "eyub", "musa", "isa"],
        ),
        AmasyaThemeRule(
            theme_name="Mizah, Gündelik Yaşam ve Tarih/Yergi",
            corpus_basis="48 Amasya türküsü (birincil güfte)",
            definition="Günlük işler, taşlama, espri, kaynana/gelin atışması ve toplumsal/tarihi anışlar.",
            inclusion_rule="Gündelik pratik, mizah veya kolektif tarih göndermeleri.",
            exclusion_rule="Editoryal açıklamalar.",
            stems=["kahve", "bulgur", "kömür", "elma", "armut", "üzüm", "nar", "ceviz", "kaynana", "koca", "imam", "asker", "atatürk", "türkiye", "soku", "halı", "kilim", "testi", "değirmen"],
        ),
    ]


RAW_CORPUS_48_ENTRIES: List[Tuple[int, str, str, str]] = [
    (1, "ADEM HAVVA'YI YARATTI", """ADEM HAVVA'YI YARATTI ADEM HAVVA'YA EL UZATTI HAK TEALADAN NIDA ERDI
HAVVA ANAYI GELİN ETTİLER CENETTE DÜĞÜN ETTİLER
ÜÇ MELEK ORTAYA ÇIKARTTILAR YAKUT MÜCEVHER TAKTILAR YÜZÜNÜN NİKABINI AÇTILAR
ELİNE GINA YAKTILAR GÖZÜNE SÜRME ÇEKTİLER YANAĞINA KEKÜLLER KESTİLER
İNCİ TAKDILAR BOYNUNA VERDILER ADEM ATANIN KOYNUNA DÜNYA GELMEDİ AYNINA""", ""),
    (2, "ALLAH ALLAH DEDİK ATA BİNDİRDİK", """ALLAH ALLAH DEDİK ATA BİNDİRDİK (leyli can) HAYIR DUAYLA YOLA GÖNDERDİK GIBLE TARAFINDA ELDEN ALDIRDIK (leyli can)
N'ETTİN KIZILIRMAK ALLI GELİNİ (ah Zilha gelini)
EY MARTİN GETİR ŞU GARTALI VURALIM DALGIÇ GETİR ŞU GELİNİ BULALIM BİZ GELİNSİZ NASIL KÖYE VARALIM N'ETTİN KIZILIRMAK ZİLHA GELİNİ (aman aman gülümü)
EY KIZILIRMAK BIRAKMAMIŞ HUYUNU KURBAN ETTİK SÜRÜLERİ KOYUNU GÖREMEDİM GÜVEYİNİN BOYUNU N'ETTİN KIZILIRMAK ZİLHA GELİNİ (aman aman gülümü)""", "ZİLHA: Bir kadın adı, Zeliha, Zeliha | MARTİN: Bir tür tüfek"),
    (3, "AMASYA'NIN DAĞLARI", """AMASYA'NIN DAĞLARI ÜZÜMLÜDÜR BAĞLARI PEK HOŞUMA GİDİYOR SAÇLARİNIN BAĞLARI
HAYDİ HAYDİ CİMDALLI KIZLAR GİYER BİNDALLI GÖNÜL GÜZELE BAĞLI ŞİMDİ KIZLAR İLVANLI
KÖŞE BAŞI MEYHANE ASMADANDIR KAPUSU BEN GÖZÜME ALDIRDIM ON BEŞ SENE MAPUSU""", "İLVANLI: Gösterişli, süslü"),
    (4, "AMASYALI ZİLELİ PINARLARI LÜLELİ", """AMASYALI ZİLELİ PINARLARI LÜLELİ DE yar yar yar yar PINARA BİR KIZ GELMİŞ ELİ KOLU KINALI DA yar yar yar yar
KARA TAVUK KAÇIYOR
KANADINI AÇIYOR DA yar yar yar yar
BILDIR Kİ SEVDİĞİM YAR
BU YIL BENDEN KAÇIYOR DA yar yar yar yar
ALTINI BOZDURAYIM SIRAYA DİZDİREYİM yar yar yar yar ELMA ARMUT DEĞİLSİN CEBİMDE GEZDİREYİM yar yar yar yar
ÜZÜM KOYDUM SEPETE
YAR OTURUR TEPEDE yar yar yar yar BEN BİR YENİ YAR SEVDİM ŞAN OLSUN MEMLEKETE yar yar yar yar""", ""),
    (5, "BAHÇEYE GETİRDİ BİR CANAN BİZİ", """(ah aman) BAHÇEYE GETİRDİ BİR CANAN BİZİ GÖRDÜM O BAHÇANIN GÜLLERİ SERHOŞ ESER BAD-I SABA YAĞAR YAĞMUR SALINIR SELVİNİN DALLARI SERHOŞ (yar yar güzelim yar)
(ah aman) BÖĞÜN YAR GELİYOR YAR ÜSTÜNE HİÇ BAKMIYOR YARENİNE DOSTUNA YAZ GELİNCE ÇAYIR ÇİMEN ÜSTÜNE ÇAYIRIN ÇİMENİN ELLERİ SERHOŞ (yar yar güzelim yar)""", "CANAN: Sevgili | BAD-I SABA: Sabah yeli | BÖĞÜN: Bu gün | YAREN: Dost, arkadaş"),
    (6, "BANA CEVREYLEYİP GEYİP DOKUNMA", """BANA CEVREYLEYİP GEYİP DOKUNMA NAZ EDERKEN HATIRIMA DOKUNMA
AĞAM DA GEL GEL
PAŞAM DA GEL GEL
GÜLÜMDE GEL GEL GEL
GÜL YERİNE DİKENLERİ SOKUNMA SANA HASBAHÇADA GONCA GÜLLER VAR
NEYLERSİN DE ELİN GÜLÜN ARARSIN SANA HASBAHÇADA GONCA GÜLLER VAR
EĞİLİP DE SERÇEŞME'DEN SU İÇME SANA ABU HAYAT BUNCA GÖLLER VAR""", "CEVREYLEMEK: Üzülmek, sıkıntıya sokmak | ABU HAYAT: Ebedi hayat veren su, Bengisu"),
    (7, "BEN BİR ÇAKI BIÇAĞIM", """(Haleylim Sevdiğim) BEN BİR ÇAKI BIÇAĞIM (Haleylim Sevdiğim) YALAN DEĞİL GERÇEĞİM (Haleylim Sevdiğim) KİM OLSA SEVER BENİ (Haleylim Sevdiğim) BEN BİR CAHİL UŞAĞIM
(Haleylim Sevdiğim) SARISIN SEÇEMEDİM (Haleylim Sevdiğim) GÜZELSİN GEÇEMEDİM (Haleylim Sevdiğim) SEVDAN BİR YEŞİL İPEK (Haleylim Sevdiğim) DOLAŞTI AÇAMADIM
(Haleylim Sevdiğim) ELMA ATTIM NAR GELDİ (Haleylim Sevdiğim) DAR SOKAKTAN YAR GELDİ (Haleylim Sevdiğim) İLİŞMEYİN YARİME (Haleylim Sevdiğim) İKİ AYDA BİR GELDİ""", ""),
    (8, "BEN DE ÇIKTIM FODULLU'NUN ÜSTÜNE", """BEN DE ÇIKTIM FODULLU'NUN ÜSTÜNE (ey) ŞAHİN GİBİ OTURMUŞDU POSTUNA (ey) GUŞLUK MEHELLERİ PUNAR ÜSTÜNE (ey) BİR SU GÖNDER GIZ TASINAN TASINAN
VAR GİT OĞLAN VAR GİT DELİ OLMUŞSUN DELİ DEĞİL SEN MEYLİNİ BULMUŞSUN EL SÖZÜNE UYMUŞ BURAYA GELMİŞSİN CANIM ÇIKSA SUYU VERMEM TASINAN
ÇOKTAN BERİ AT ÜSTÜNDE DURURUM (ey) YA SUYU ALIR YA BURDA ÖLÜRÜM (ey) ÇEKER SENİ GUBUR'UNAN VURURUM (ey) BİR SU GÖNDER GIZ TASINAN
HİÇ BU EMANETE HİLE OLUR MU DOST OLAN DOST GUSURUNA GALUR MU OĞLAN ÇAL BAKALIM GUBUR ALIR MI CANIM ÇIKSA SUYU VERMEM TASINAN
AÇI DEMEM BEN BU SUDAN İÇERİM (ey) TÜKMEN OLUR YAYLALARA GÖÇERİM (ey) GIZ SENİ ŞİMDİ PALAYNAN BİÇERİM (ey) BİR SU GÖNDER GIZ TASINAN
TERZİ OLAN TÜRLÜ BİÇER LİBAYI OĞLAN BAŞIMA DA YIĞDIN OBAYI SU YERİNE ŞİMDİ İÇERSİN AĞIYI CANIM ÇIKSA SUYU VERMEM TASINAN""", "MEHEL: Mahal, yer | MEYLİNİ BULMAK: Sevdiğini bulmak | GUBUR: Bir tür tabanca | LIBA: Elbise, giysi"),
    (9, "BUGÜN BENİM EFKARIM VAR ZARIM VAR", """BUGÜN BENİM EFKARIM VAR ZARIM VAR DEĞME FELEK DEĞME (Değme) TELİME BENİM GÜLYÜZLÜ CANANI (Dost Dost) ELDEN ALDIRDIM ECEL OKU DEĞDİ (Değdi) GÜLÜME BENİM DEĞME ZALIM DEĞME (Değme) GÜLÜME BENİM
LOKMAN HEKİM GELSE (Dost Dost) SARMAZ YARAYI HİLEBAZ DOSTUNAN (Dost Dost) AÇTIK ARAYI NE KÖŞKÜMÜ KOYDU (Dost Dost) NE DE SARAYI BAYKUŞLAR TÜNEDİ (Dost Dost) DALIMA BENİM DEĞME ZALIM DEĞME (Değme) DALIMA BENİM
ÖZLEMİ'YEM BAŞIM (Dost Dost) DUMANLI DAĞLAR GÖZLERİN YAŞLI DA (Dost Dost) İÇİM KAN AĞLAR GÜZ AYLARI GELDİ (Hey Dost) BOZULDU BAĞLAR HAZAN YELİ DEĞDİ (Dost Dost) GÜLÜME BENİM DEĞME ZALIM DEĞME (Değme) GÜLÜME BENİM""", "LOKMAN: Efsanevi hekim | ÖYKÜ: 1970'ler Amasya/Gümüşhacıköy İmirler Köyü, Muammer Badem (Özlemi) ve Ümmü anlatısı; Yaşar Özürküt, Öyküleriyle Türküler."),
    (10, "BULGURU KAYNATIRLAR GÜZELİ AĞLATIRLAR", """BULGURU KAYNATIRLAR GÜZELİ AĞLATIRLAR ŞU AMASYA GENÇLERİ SİNİ SİNİ OYNATIRLAR
HEY GİDİ KENAN'IM
AÇMA YORGANIM
ÜŞÜR HER YANIM
SARIL A CANIM DOLDUR İMANIM
KÖŞE BAŞINDA DURDULAR MÜŞAVERE KURDULAR ON BEŞ YİĞİT İÇİNDE KENAN'IMI VURDULAR
TOZANLI DÜZDE KALDI GÖZLERİM İZDE KALDI OĞLANI BİR DERT ALDI DERMANI KIZDA KALDI""", ""),
    (11, "ÇAKALLAR'DAN İNER VERMİŞ KÖMÜRÜ", """ÇAKALLAR'DAN İNER VERMİŞ KÖMÜRÜ MEVLAM VERSİN NAFİYE ME ÖMÜRÜ ANAMA DA BABAMA DA VERSİN GAFİL ÖLÜMÜ
AMAN DA BEYİM GEZDİR BENİ DOLAŞTIR BEN YANGINAM NAFİYE'ME ULAŞTIR NAFİYE'MİN BAKIŞLARI İLAÇTIR
ÇAKALLAR'DAN KESMİŞLER DE ÜZÜMÜ BANA GÖSTER NAFİYE'MİN YÜZÜNÜ KARAR VERDİM ALMAM ARTIK SÖZÜMÜ""", "ÇAKALLAR: Amasya'da bağlık bir tepe | VERMİŞ: Çakallar yakınında bir köy adı"),
    (12, "ÇIKTIM GAVAK DALINA DALINI BUDAKLADIM", """ÇIKTIM GAVAK DALINA DALINI BUDAKLADIM ANNESİNİN YANINDA KIZINI GUCAKLADIM
EY SARIGIZ SARIGIZ SEN TAVUK OL BEN HOROZ SEN ORADA BEN BURDA DURAMIYOM YALINIZ
YAYLANIN ÇİMENİNDE OĞLAKLAR (KOYUNLAR) MELEŞİYOR YARİMİN DUDAKLARI BENİMLE SÖYLEŞİYOR""", ""),
    (13, "ÇIKTIM YAYLALARI GEZDİM", """ÇIKTIM YAYLALARI GEZDİM LALELERDEN MERCAN DİZDİM BEN O GÜLDEN ÇOKTAN BEZDİM
YANDIM DOLANA FIRLANA GÜLÜM SERHOŞ BEN DİVANA
ÇIKTIM YAYLA OBASINA DÜŞTÜM AHU SEVDASINA YANDIM YARIN EDASINA""", "BEZMEK: Usanmak, bıkmak | AHU: Ceylan | DİVANE / DİVANA: Çılgın, deli"),
    (14, "DAĞDAN KESTİM ÇINARI", """DAĞDAN KESTİM ÇINARI (yavrum) ÇINARIN DALI SARI AĞLAMAKTAN KURUDU (yavrum) GÖZLERİMİN PINARI
UYANAMIYOM YAVRUM UYANAMIYOM BEN DE BU GURBETLİĞE DAYANAMIYOM
AY DOĞAR AYAZLANIR
(yavrum) GÜN DOĞAR BEYAZLANIR O YAR BENİ GÖRÜNCE (yavrum) HEM GÜLER HEM NAZLANIR
YANGIN BACALAR GİBİ YANIP TÜTMELİ BU SEVDANIN ELİNDEN NERE GİTMELİ
KAPIDAN DIŞA BAKTIM (yavrum) BİR BÖLÜK KUŞA BAKTIM NE HAYIRSIZ YAR İDİN (yavrum) ARKANDAN BOŞA BAKTIM
ÖYL'OLSUN DA KÖMÜR GÖZLÜM ÖYL'OLSUN KEDER ETME BU YILLIK DA BÖYL'OLSUN""", ""),
    (15, "DEDEM BENİ BİR BAHÇIYA GÖNDERDİ", """DEDEM BENİ BİR BAHÇIYA GÖNDERDİ VARDIM O BAHÇANIN GÜLLERİ BİR HOŞ YEL ESER DE ÜĞRÜN ÜĞRÜN ÜĞRÜNÜR ÜĞRÜNÜR SELVİNİN DALLARI BİR HOŞ
EĞER O BAHÇANIN BAĞBANI VARSA GÜLÜNÜ DERDİRMİŞ GERÇEK ER İSE EĞER O BAHÇANIN İSMİ DİL İSE SULTAN SERHOŞ OLMUŞ DİLLERİ BİR HOŞ""", "ÜĞRÜNMEK: Sallanmak, salınmak | BAĞBAN: Bahçıvan | DERMEK: Toplanmak | DİL: Gönül"),
    (16, "DEĞİRMEN ÖNÜNDE BİR BÖYÜK TARLA", """DEĞİRMEN ÖNÜNDE BİR BÖYÜK TARLA BABA BEN ÖLÜYOM PARAYI YOLLA GENDİN GELEMEZSEN EMEMNEN YOLLA
GIYMA MALİK GIYMA NAR DANESİYİM ANAMIN BABAMIN BİR DANESİYİM
DEĞİRMEN ÖNÜNDE BİR SIRA SÖĞÜT HİÇ AHBABIM YOĞMUŞ VERMEDİ ÖĞÜT BABAMIN UĞRUNA ÖLEN BİR YİĞİT""", ""),
    (17, "DEM BE DEM GARŞIMA GELEN BÜLBÜL", """(hey) DEM BE DEM GARŞIMA GELEN (bülbül bülbül bülbül bülbül)
AKLIMI BAŞIMDAN ALAN (bülbül)
SERİMİ SEVDAYA SALAN (ey bülbül oy bülbül bülbül oy) GÖZÜ GAŞI GARA BÜLBÜL
YARİ GÖRDÜM OTAĞINDA (bülbül bülbül bülbül) SEVERİM HUBLAR ÇAĞINDA (bülbül) CENNETİN FİRDEVS BAĞINDA (ey bülbül oy bülbül bülbül) VAR GÜLÜNÜ ARA BÜLBÜL""", "DEM BE DEM: Zaman zaman | SER: Baş | HUB: Güzel | FİRDEVS: Cennet gibi bahçe"),
    (18, "DOSTUN BAHÇASINA GİRSEM", """DOSTUN BAHÇASINA GİRSEM TOMURCUK GÜLLERİN DERSEM EL GÖĞÜSTE SELAM VERSEM DURUR DA NAZLANI NAZLANI
BAK ŞU DİLBERİN NAZINA SÜRMELER ÇEKMİŞ GÖZÜNE ZİLİFLERİN YÜZÜNE DÖKER DE NAZLANI NAZLANI DÖNMELİ NAZLANI NAZLANI
BENİM YARİM MERDANE GÜLLER İÇİNDE BİR DANE ZİLİFLERİN GERDANE DÖKER DE NAZLANI NAZLANI DÖNMELİ NAZLANI NAZLANI""", "ZİLİF: Saç, zülüf | MERDANE: Yiğitçe, mertçe"),
    (19, "EĞLEN SANA BİR NASİHAT EDEYİM", """EĞLEN SANA BİR NASİHAT EDEYİM HATIRDAN GÖNÜLDEN GEÇİCİ OLMA YİĞİDİN BAŞINA BİR HAL GELİNCE HALİN NADENLERE AÇICI OLMA
ARİF OL MECLİSDE KELAMI DİNLE EL İKİ SÖYLERSE SEN BİRİN SÖYLE ELİNDEN GELDİKÇE SEN EYLİK EYLE DARILIP DA BAŞA GAKICI OLMA
EL ARİFDİR GÖZEDİRLER FENDİNİ DAĞIDIRLAR DUZAĞINI BENDİNİ ALÇAKLARA OTUR GÖZET KENDİNİ GATI YÜKSEKLERDEN UÇUCU OLMA""", "NADAN: Kaba, cahil | ARİF: Anlayışlı, bilgili | KELAM: Söz | BAŞA KAKMAK: İyiliği yüzüne vurmak | FENT: Hile, düzen | BENT: Engel"),
    (20, "EŞİMDEN AYRILDIM YAMANDIR HALIM", """EŞİMDEN AYRILDIM YAMANDIR HALIM ADETTİR AŞIĞIN HALİ BÖYL'OLUR YAR FİKRİMİ ÇELDİ ÇEVRİLDİ YOLUM MECNUN DEDİKLERİ DELİ BÖYL'OLUR
CANA İLAÇ İMİŞ AŞKIN ZİRABI BÜLBÜL GÜL DALINDA ÇEKER GÜLABI BENİ MESTEYLEDİ AŞKIN ŞARABI DOST ELİNDEN GELEN DOLU DA BÖYL'OLUR
MÜRAYI OLANLAR BU SIRRA ERMEZ GÖĞSÜNDE İMAN OLAN AŞIĞA KIYMAZ YANINA YAKLAŞAN KOKUNA DOYMAZ FİRDEVS-İ ALANIN DA GÜLÜ BÖYL'OLUR""", "ZİRAB: Beyaz şarap | GÜLAB: Gül suyu | DOLU: Aşk şarabı | MÜRAYİ: İki yüzlü | FİRDEVS-İ ALA: Cennette yüksek bahçe | MESTEYLEMEK: Kendinden geçirmek"),
    (21, "EVLERİ GÖRÜNÜYOR", """EVLERİ GÖRÜNÜYOR
GÖNÜLDÜR YERİNİYOR EY ÇEKİLECEK DERT DEĞİL MEVLAM SABIR VERİYOR UYANAMIYOM ANAM DAYANAMIYOM
YEMENİMİN YEŞİLİ BEN BULAMAM EŞİNİ EY AYRILAN KAVUŞMAZ MI SİL GÖZÜNÜN YAŞINI UYANAMIYOM ANAM DAYANAMIYOM
EVLERİ YOL ÜSTÜDÜR KEMERİ BEL ÜSTÜDÜR HER GÜN GEL GEÇ BURADAN KOY DESİNLER DOSTUDUR UYANAMIYOM ANAM DAYANAMIYOM""", ""),
    (22, "EVLERİNE VARDIM KAPI SÜRGÜLÜ", """EVLERİNE VARDIM KAPI SÜRGÜLÜ
SİYAH SAÇLAR SIRMA İLE ÖRGÜLÜ (a leylim bir tanem gel gel)
BENİM YARİM ANNESİNDEN GÖRGÜLÜ
HADİ YOSMAM BEYHUDE CİLVELENME (a leylim bir tanem gel gel)
UZUN OLUR AMASYA'NIN SELVİSİ
BEN DE BİLMEM BENİM YARİM HANGİSİ (a leylim bir tanem gel gel)
İNCE BELLİ FİDAN BOYLU KENDİSİ
HADİ YOSMAM BEYHUDE CİLVELENME (a leylim bir tanem gel gel)""", "BEYHUDE: Boş yere"),
    (23, "FELEK ŞAD OLACAK GÜNÜN GÖRMEDİM", """FELEK ŞAD OLACAK GÜNÜN GÖRMEDİM görmedim) GARİP GÖNLÜM BİR EFKARA DÜŞÜRDÜN EL UZADIP GONCA GÜLÜN DERMEDİM BÜLBÜL GİBİ İNTİZARA DÜŞÜRDÜN (canan düşürdün)
BİR ZÜLF-Ü SİYAHIM ELİMDEN ALDIN (cananım aldın) GÜNAHIM NEYİDİ HEY ZALIM N'OLDUN AHIRINDA BENI GURBETE SALDIN AKIL ERMEZ BİR DİYARA DÜŞÜRDÜN (canan düşürdün)
AKIL ERMEZ ŞU FELEĞİN İŞİNE (canan işine) DOYULUR MU CÜNBÜŞÜNE CUŞUNA AHİRİNDE AĞU KATTI AŞIMA EYUB'A DERT VERİP YARA DÜŞÜRDÜN (canan düşürdün)""", "AHİR: Son | ŞAD: Mutlu, sevinçli | EFKAR: Düşünce, sıkıntı | ZÜLF-İ SİYAH: Siyah saçlı | FELEK: Kader, talih | EYUB: Hz. Eyüp | CÜMBÜŞ: Eğlence | CUŞ: Coşku"),
    (24, "GELDİĞİNİZ EVLER DOL'OLSUN NURDAN", """GELDİĞİNİZ EVLER DOL'OLSUN NURDAN BİZ DE BÖYLE GÖRDÜK ULUDAN PİRDEN YARDIMCIMIZ OLSUN OL ŞAH-I MERDAN Serbest : GELSİN HİZMET EHLİ SEMAH EYLESİN
ERENLER ÖNÜNDE UYUYUP YATTIM GÜHER DÜNYASINDA DERYAYA BATTIM KIRKLARIN ÖNÜNDE BİR SEMAH TUTTUM
ON İKİ İMAM ŞAH-I MERDAN ÖNÜNDE
BEN DE BİLİR İDİM KENDİ HALİMİ SÜKÜR KOKULADIM CENNET GÜLÜNÜ SERDİLER SOFRAYU SUNDUM ELİMİ ON İKİ İMAM ŞAH-I MERDAN ÖNÜNDE
SEMAH EYLEYENLER HASLAR HASIDIR SEMAH EYLEMEYEN HAKK'IN NESİDİR ABDAL PİR SULTANIM ER NEFESİDİR GELSİN HİZMET EHLİ SEMAH EYLESİN
YA MUHAMMET MUSTAFA
YA ALİYEL MURTAZA HASAN HÜSEYİN AŞKINA YARDIM EYLE DÜŞKÜNE ZEYNEL ABİDİN AŞKINA
GER DERDİME DERMAN EYLE
GEL HAKK'TAN DİLEK DİLE MAHDİ SAHİP ZAMAN GELE DEDEMOĞLU SECDE KILA GER DERDİME DERMAN EYLE""", ""),
    (25, "GELİNE BAKIN GELİNE", """GELİNE BAKIN GELİNE KINALAR YAKMIŞ ELINE GÖREN MAŞALLAH DESİN NAZAR DEĞMESİN GELİNE
TUZ KABINI TUZSUZ KOYAN ANASINI KIZSIZ KOYAN KOCA EVİ ISSIZ KOYAN KIZIM KINAN KUTLU OLSUN
BİNER ATIN İYİSİNE
GİDER YOLUN KIYISINA
SELAM EDİN DAYISINA
KIZIM KINAN KUTLU OLSUN
KIZ ANASI KIZ ANASI HANİ BUNUN ÖZ ANASI BAK KIZIN GELİN OLUYOR GEL AĞLA KIZIN ANASI""", ""),
    (26, "GELMİŞ İKEN BU ELLERİ GEZERİM", """(ah) GELMİŞ İKEN BU ELLERİ GEZERİM ÖLÜM İLE AYRILIĞIN ELİNDEN (efendim ey ey) DERTLİ YOK Kİ ŞU DERDİMİ YAZAYIM ÖLÜMÜNEN AYRILIĞIN ELİNDEN (efendim ey ey)
(ah) ÖLÜM YOLU ÜSTÜMÜZE UĞRATTI CİĞERİMİ DOĞUZ DOĞUZ DOĞRATTI (efendim ey ey) AYRILIK DA YAŞIN YAŞIN AĞLATTI ÖLÜMÜNEN AYRILIĞIN ELİNDEN (efendim ey ey)""", "YAŞIN YAŞIN: Gizli gizli, için için"),
    (27, "GİDERSEN GÖNDÜREYİM", """GİDERSEN GÖNDÜREYİM (eser yel) PABUCUN DÖNDÜREYİM (yar yar) YAR BENİ BİLE GÖTÜR (eser yel) YA KENDİM ÖLDÜREYİM (yar yar)
ESER YEL ETTİN BENİ YAR YAR İNCE TEL ETTİN BENİ YAR YAR SEVİP DE ALAMADIM ESER YEL İREZİL ETTİN BENİ YAR YAR
GİDİYOM SUVAZ'A BEN (eser yel) DAYANAMAM NAZA BEN (yar yar) YENİ YENİ VURULDUM (eser yel) GERDANI BEYAZA BEN (yar yar)
GİDİYOM SÖZ OLMASIN (eser yel) MANGALDA KÖZ OLMASIN (yar yar) SU SERPEYİM YOLUNA (yar yar) FİSTANIN TOZ OLMASIN (eser yel)""", "SUVAZ: Sivas | KÖZ: Kor parçası | BİLE: Beraber"),
    (28, "GİDİYOM DEME BANA", """GİDİYOM DEME BANA (da) GALIR HATIRIM SANA ALT'AYIN ÜÇ GECESİ (de) MİSAFİRİM BEN SANA
Bağlantı: HAYDİN ESMERİM HAYDİ DE BAKIŞIN BENİ BAYDI DAL BOYUN BENİ BAYDI İLİN NAZLI YARİNE DE NASIL DİYELİM HAYDİ
ERZURUM VAN DOLAŞTI (da) BÜLBÜL DALA DOLAŞTI MURAD ALACAK SIRADA GAHBE FELEK ULAŞTI
İNCELDİM HİLAL OLDUM (da) BİLMEDİM NE HAL OLDUM GÜNDÜZ HAYALİN İLE (de) GECE UYKUDAN OLDUM""", "İLİN: Elin | BAYMAK: Baygınlık vermek | MURAD: Dilek, istek | DAL: Uzun"),
    (29, "GÖKYÜZÜNDE BÖLÜK BÖLÜK DURNALAR", """GÖKYÜZÜNDE BÖLÜK BÖLÜK DURNALAR (leyli leyli durnalar ey) NEREDEDİR MESKENİNİZ ELİNİZ BİR NAME YAZAYIM YARE GÖTÜRÜN (leyli leyli götürün ey) DOST ELİNE UĞRAR M'OLA YOLUNUZ
TELLİ DURNAM GÖKYÜZÜNÜN GÜLÜDÜR (leyli leyli gülüdür ey) ESİP KÖNDUCAĞIN BAĞDAT ELİDİR GÖZÜM YAŞI MAHRAMALAR ÇÜRÜDÜR (leyli leyli çürüdür ey) AŞAMAZSAN TELLİ DURNAM DÖN GERİ""", "NAME: Mektup | MAHRAMA: İşlemeli geniş örtü | TURNA/DURNA: Sadakat ve Alevi-Bektaşi sembolü kuş"),
    (30, "HALAY ÇEKİN DÜZÜLSÜN", """(uf aman ey) HALAY ÇEKİN DÜZÜLSÜN SÜRMELİ GÖZLER SÜZÜLSÜN HALEYE GİRMEYENİN VURUN BOYNUNDAN ÜZÜLSÜN
(uf aman ey) İNDİM NANE BİÇMEĞE EĞİLDİM SU İÇMEĞE BAKTIM Kİ YAR GELİYO KANETLENDİM UÇMAYA
(uf aman ey) YEMENİSİ ÇATMALI İÇİNE GÜL KATMALI YAR ORADA BEN BURDA NASIL YALUNUZ YATMALI""", "HALEY: Halay | YALUNUZ: Yalnız | DÜZÜLSÜN: Sıralansın"),
    (31, "HAY EDÜBEN MEYDAN HARMAN BAŞINDA DURAN", """(hey) HAY EDÜBEN MEYDAN HARMAN BAŞINDA DURAN (canan bir duran) AĞLAR AĞASI YANIMDA GEREK BİR ELİYNEN YEDİ (aman) GEYİM NAL GIRAN BÖĞÜN DEMİRCİOĞLU YANIMDA GEREK
(hey) PADİŞAH BAKIŞLI (aman) ELİ BARUTLU (canan barutlu)
DEMİR ASLAN HUYLU GABLAN SUFATLU
CİNTİYA KILIÇLI (aman) GOLU GUVVATLU
BÖĞÜN KÖSE KENAN YANIMDA GEREK
(hey) KÖROĞLU'YUM ADIM ADIM İRUŞEN ALİ AYVAZ'I GÖRMESEM OLURUM DELİ HEZERAN GALKANLI (aman) ELİ CİDALI (canan cidalı) BÖĞÜN EŞABALI YANIMDA GEREK""", "HAY EDÜBEN: Hey hay diye bağırarak | HEZARAN: Bambu | CİDA: Mızrak, kargı"),
    (32, "İNCE ÇAYIR BİÇİLMEZ", """İNCE ÇAYIR BİÇİLMEZ (de) SU BULANIK İÇİLMEZ (de) BANA YARDAN GEÇ DERLER (de) YAR DATLIDIR GEÇİLMEZ (de)
ELİF ÜSTÜNDE MİMLER (de) BÜLBÜL GAFESTE İNLER (de) BENİM GALBİMDE SENSİN (de) SENİN GALBİNDE KİMLER (de)
SUYA GİDER YORULMAZ (da) SU YOLUNDA DURULMAZ (da) GEL BERABER GEZELİM (de) ANNEN BABAN DARILMAZ (da)""", ""),
    (33, "KAF U NUN HİTABI İZHAR OLMADAN", """KAF U NUN HİTABI İZHAR OLMADAN BİZ BU KAİNATIN İBTİDASIYIZ KİMSELER VASIL-I DİDAR OLMADAN BİZ KABE-İ KAVSEYNİN EV EDNASIYIZ
YOK İKEN ADEM'LE HAVVA ALEMDE HAK İLE HAK İDİK SIRR-I MÜPHEMDE BİR GECECİK MİHMAN KALDIK MERYEM'DE HAZRETİ İSA'NIN ÖZ BABASIYIZ
"KÜNTÜ KENZ" SIRRININ OLDUK AGAHI AYN'EL YAKIN BİLDİK CEMALLULLAH'I EY HOCA BİZDEDİR SIRR-I İLAHİ BİZ HACI BEKTAŞ'IN FUKARASIYIZ
BİZE "PEDER" DEDİ TIFL-I MESİHA "RABBİ ERNU" DİYE ÇAĞIRDI MUSA "LEN TERANİ" DİYEN İDİK BİZ SANA BİZ TUR-İ SİNA'NIN TECELLASIYIZ ZAHİDA AŞİNAMIZ "İNNA FETAHNA" HARABİ KEMTERİ SERSERİ SANMA BİR KILI KIRK YARAN KAMİLİZ AMMA
PİR BALIM SULTAN'IN BUDALASIYIZ""", "AÇIKLAMA: 1853-1917 yılları arasında yaşayan tasavvuf şairi Edip Harabi'ye ait nefes; ruhlar âlemi ve tekke terminolojisi."),
    (34, "KARŞIDADIR EVLERİ", """KARŞIDADIR EVLERİ Hele Yandım YAYILIR DEVELERİ Diley Diley Sallan Da Gel
OTURMUŞ İNEK SAĞAR Hele Yandım TERLEMİŞ SİNELERİ Diley Diley Sallan Da Gel
KÖPRÜDEN GEÇEMİYOM Hele Yandım DÜŞ GÖRDÜM SEÇEMİYOM Diley Diley Sallan Da Gel
SEN BENDEN GEÇTİN AMMA Hele Yandım BEN SENDEN GEÇEMİYOM Diley Diley Sallan Da Gel""", "SİNE: Göğüs | GEÇMEK: Bırakmak, vazgeçmek"),
    (35, "KIZ PINAR BAŞINDA TESTİ DE DOLDURUR", """KIZ PINAR BAŞINDA TESTİ DE DOLDURUR TESTİNİN KULPUNA (höngül de höngül höngül höngül de) ŞAHİN KONDURUR KIZ SENİN YAN BAKIŞIN İNSANI ÖLDÜRÜR
LENGO LENGO LENGO (HÖNGÜL DE HÖNGÜL HÖNGÜL) DAYANAMIYOM GAYRI
GECELERİ YALINIZ YATAMIYORUM GAYRI
KIZ PINARIN BAŞINDA HARMANIN MI VAR SIRMANIN TELİNDEN YORGANIN MI VAR BENİ ÖLDÜRMEYE FERMANIN MI VAR""", ""),
    (36, "KİLO KİLO ELMALAR PAZARLARDA SATARLAR", """KİLO KİLO ELMALAR PAZARLARDA SATARLAR AMASYA'NIN GENÇLERİ (ley ley ley leylam) YÜREKLERİ YAKARLAR (HEM OKUR HEM YAZARLAR)
BAHÇELERE KAR GELİR KİLO KİLO NAR GELİR AMASYA'NIN GENÇLERİ (ley ley ley leylam) AKŞAM EVE ER GELİR
AMASYA'NIN BARDAĞI BİRİ OLMASSA BİR DAĞI MEHMEDİYLE ŞAN DOLU (ley ley ley leylam) (Mehmetciği şanlıdır)
CARCURUM ERAT YATAĞI
PENCERESİ PERDELİ
OLDUM BENDE BİR DELİ
YARE KÜSMÜŞ GİDİYOR (ley ley ley leylam) MECNUN OLDUM DÖN GERİ
(YARE KÜSÜP GİTMEZLER) (AMASYA'NIN GENÇLERİ)""", "CARCURUM: 15. Er eğitim tugayının halk arasındaki adı | BARDAK: Çam ağacından su kabı"),
    (37, "MAİL OLDUM HUB CEMALE BAKMAYA", """MAİL OLDUM HUB CEMALE BAKMAYA ŞU DERTLİ SİNEMİ DOĞRAR GİDERİM HASİRET EYLEYİP MİHNET ÇEKMEDEN VARIP DOST ELİNE UĞRAR GİDERİM
ÇOK CAHDETTİM YAR HALİMDEN BİLMEDİ NİÇİN ARZUHALİM GABUL OLMADI GUSURUM ÇOK ELDE VADEM DOLMADI OL SEBEPTEN GÜLMEZ AĞLAR GEZERİM""", "MAİL/MAYİL: İstekli, gönlü düşmüş | HUB: Güzel | CEMAL: Yüz güzelliği | MİHNET: Sıkıntı | CAHDETMEK: Çabalamak | ARZUHAL: Dilekçe | VADESİ DOLMAK: Eceli gelmek"),
    (38, "MEYREM SUYA GİDİYOR", """MEYREM SUYA GİDİYOR SAÇLARI GEL GEL EDİYOR
GIZ MEYREM MEYREM MEYREM GÖZLERİ YAŞLI MEYREM RASTIKLI KAŞLI MEYREM
MEYREM İNEK SAĞIYOR SAÇLARI YERE DEĞİYOR
GARŞIDADIR EVLERİ YAYILIR DEVELERİ""", ""),
    (39, "PENCEREDE PERDE BEN YENİ DÜŞTÜM DERDE", """PENCEREDE PERDE BEN YENİ DÜŞTÜM DERDE BEN YARDAN EVVEL ÖLÜRSEM (Baygın Hamide'm) NASIL YATAM YERDE BEN
HAYDİ DE TELLENİVER
BİRAZICIK EYLENİVER
ASKER OLDUM GİDİYOM (Baygın Hamide'm)
KADERİNE SAYIVER
EVLERİ GÖRÜNÜYOR
GÖNÜLDÜR YERİNİYOR
ÇEKİLECEK DERT DEĞİL (Baygın Hamide'm)
MEVLAM SABIR VERİYOR
KÜP İÇİNDE İREÇEL İYİ GÜN GELİR GEÇER KÖTÜYE MEYİL VERME (Baygın Hamide'm) AH İLE ÖMRÜN GEÇER""", "DERDE DÜŞMEK: Âşık olmak | YERİNMEK: Acınmak, pişman olmak | MEYİL VERMEK: Sevmek | AH: İlenç, beddua"),
    (40, "PINARIN BAŞINA DAŞ BEN OLAYIM", """PINARIN BAŞINA DAŞ BEN OLAYIM ALE GÖZ ÜSTÜNE GÁŞ BEN OLAYIM YALINIZ YATANA EŞ BEN OLAYIM ÖYL'OLUR BÖYL'OLUR KÖYLÜ GÜZELİ AL GEYER PUL GEYER AKŞAM UZERI
GALENİN ARDINA EKELLER DARI EKELLER BIÇELLER EDELLER KARI YAR İÇİN SAKLARLAR HAYVAYI NARI ÖYL'OLUR BÖYL'OLUR İĞDELİ GELİN İĞDESİN ALDIRMIŞ SEVDALI GELİN
HEY GARA MOLLA OKUYALIM YAZALIM SIRRIMIZI SIR BİLMEZE DÜZELİM BU YILLIK DA BÖYLE YARSIZ GEZELİM
HEY DALLİKE DALLİKE KIZ DALLİKE DALLİKE
DALLİKE DERLER ADIMA DOYAMADIM DADINA DALLİKENİN BABASI ÇAMURA DÜŞMÜŞ ABASI GIZIN GÖNLÜ OLUNCA NE HALT EDER BABASI""", ""),
    (41, "SABAH OLDU GAYNANAM GELDİ", """SABAH OLDU GAYNANAM GELDİ BU NE HALİN GELİN KIZIM DEDİ KAYNANACIĞIM CİĞERİ KEDİLER YEDİ OĞLUM GELSİN HALLEŞİN DEDİ
AH O KEDİYİ TUTU TUTUVERSEM TÜYLERİNİ YOLU YOLU VERSEM SOKAĞA KATI KATIVERSEM
ÖĞLEN OLDU GÖRÜMÜM GELDİ NEDİR HALİN YENGE HANIM DEDİ GÖZÜM CİCİM CİĞERİ KEDİLER YEDİ ABİM GELSİN SEN GÖRÜRSÜN DEDİ
AKŞAM OLDU KOCAM GELDİ GETİR HANIM CİĞERİ YİYELİM DEDİ EFENDİM CİĞERİ KEDİLER YEDİ TOPLA EŞYALARINI ÇIK DIŞARI DEDİ
YATSIYA DA GAYNATAM GELDİ NEDİR HALİN GELİN HANIM DEDİ GAYNATACIM CİĞERİ KEDİLER YEDİ ÇAĞIRIN İMAMI GELSİN DEDİ
YATSIDA SONU İMAM GELDİ BU NE HAL GELİN HANIM DEDİ İMAM EFENDİ CİĞERİ KEDİLER YEDİ İKİ GURUŞ ON PARA NİKAHIN DEDİ""", "HALLEŞMEK: Dertleşmek | KATMAK: Koymak | GÖRÜM: Görümce | GAYNATA: Kayınpeder"),
    (42, "SABAHTAN UĞRADIM PİR DİVANINA", """SABAHTAN UĞRADIM PİR DİVANINA PİR DİVANI GÜLDÜR GÜL OTURMUŞ TAHT-I SARAYINA TAHT-I SARAYI GÜLDÜR GÜL
BÜLBÜLÜYEM CAN GÜLÜ YAR TATLI TATLI SEVGİLİYEM DALDAKİ BÜLBÜLÜYEM BÜLBÜLÜMÜZ GÜLÜMÜZ EFKARIMIZ PİRİMİZ
SUNA BÜLBÜL CAN BÜLBÜL
ŞU BÜLBÜL
NAŞI BÜLBÜL
GALEMLER GAŞI BÜLBÜL SEHER VAKTİ ÖTÜNCE AĞLADIR TAŞI BÜLBÜL YA BÜLBÜL
BÜLBÜL BİR GARİP KUŞTUR ÖTÜŞÜYOR NE HOŞTUR BEN BÜLBÜLÜ GINAMAM AYRILIK ÇETİN İŞTİR
GÜLDEN TERAZİ YAPTILAR GÜLÜ GÜLNEN DARTTILAR GÜL ALDILAR GÜL SATTILAR ÇARŞI PAZAR GÜLDÜR GÜL""", "PİR: Tecrübeli/yaşlı kimse | DİVAN: Meclis | TAHT-I SARAY: Saray tahtı | EFKAR: Düşünceler | NAŞ: İşleme, süsleme"),
    (43, "SELAM VERDİK KADEM BASTIK BU YERE", """(Ah Aman)
SELAM VERDİK KADEM BASTIK BU YERE SÖYLE AŞIK BU KAMİLLER YERİDİR KURBAN OLAM YANINDAKİ ŞU PİR'E SÖYLE KARDEŞ BU KAMİLLER YERİDİR
YAR YAR NAZENİM
YAR YAR GÜZELİM
YAR YAR BİREYLEN EYLEN
(Ah Aman)
CEHTEYLEKİ KAMİLLERE YETESİN METAİNİ KIYMETİYLE SATASIN ERBABININ NASİHATİN TUTASIN SÖYLE KARDEŞ BU KAMİLLER YERİDİR
(Ah Aman) OŞMANİ'YİM PİRDEN DOLU İÇERİM DÖRT KİTABIN MANASINI SEÇERİM AĞZIMDAN DİLİMDEN CEVHER SAÇARIM BENDE BİLDİM BU KAMİLLER YERİDİR""", ""),
    (44, "TEK KAPIDAN ÇIKTIM YÜZÜM PEÇELİ", """TEK KAPIDAN ÇIKTIM YÜZÜM PEÇELİ AHBAPLAR OTURMUŞ İKİ GEÇELİ (vay vay) HULUSİ'M DE ALNI SIRA PERÇEMLI
Bağlantı: NEYLEYİM DÜNYADA DÜNYA MALINI GÖNÜL ARZEDİYOR ESKİ HALİNİ (vay vay)
DAĞDAN YUVARLANDI KAYALARIMIZ GAM İLE YOĞRULDU MAYALARIMIZ (vay vay) N'OLA TAŞ DOGURSAYDI ANALARIMIZ
MEZARIMI HELVACI'YA EŞSİNLER AL YEŞİLİ ÜZERİME ÖRTSÜNLER (vay vay) GELEN GEÇEN YAZIK OLMUŞ DESİNLER""", "GEÇELİ: Karşılıklı sıralı/yakalı | HELVACI: Amasya'ya 7 km uzaklıkta yerleşim yeri"),
    (45, "TOKAT'IN MEZERLİĞİ", """(ah) TOKAT'IN MEZERLİĞİ (de) TOP BİTER ÜZERLİĞİ DÜNYA GÜZELİNE BENZER YARİMİN GÜZELLİĞİ
HOPTİNA NİNANAY TONBUL GELİN HOPTİNA NİNANAY ŞU KİMİN YARİ HOPTİNA NİNANAY SEN GEL BERİ
(vay) TOKAT'A VARACAĞIM (da) İFADE VERECEĞİM DÜNYA GÜZELLE DOLSA (da) GIZ SENİ ALACAĞIM
ARMUDUN DİBİ GUYU (da) UYU SEVDİĞİM UYU
ADAM SARHOŞ MU OLUR (da) İÇDİĞİN ÜZÜM SUYU""", ""),
    (46, "TÜRKİYE'MİZ ŞEREF BULDU", """TÜRKİYE'MİZ ŞEREF BULDU İNŞALLAH MEYDANI ALDI ANKARA'DAN EMİR GELDİ ÇOK YAŞASIN TÜRK MİLLETİ
ATATÜRK'TEN İLHAM OLA TÜRKİYE ŞAD OLUP GÜLE CÜMLE AMİNLERİMİZ BİLE ÇOK YAŞASIN TÜRK MİLLETİ
GELDİ ŞEN EYLEDİ BİZİ DİLDE ZİKREDELİM SİZİ İNÖNÜ İSMET ASLAN FEYZİ ÇOK YAŞASIN TÜRK MİLLETİ
MERZİFON'DUR ŞİFA YURDU OTURANLAR MERTLER MERDİ DÖRT ALAYDIR BİR KOLORDU ÇOK YAŞASIN TÜRK MİLLETİ
AŞIK MUSA MEDHE BAŞLAR ŞEN OLDU CÜMLE GARDAŞLAR HÜR YAŞADI BURDA GENÇLER ÇOK YAŞASIN TÜRK MİLLETİ""", "İNÖNÜ İSMET: İsmet İnönü | ASLAN FEYZİ: Fevzi Çakmak"),
    (47, "YAZI YAZDIM SOKUYA", """YAZI YAZDIM SOKUYA GELEN GİDEN OKUYA ERGEN GEZEN GÜZELLER HALI KİLİM DOKUYA
HEY KÜŞTAHLI KÜŞTAHLI OYNAMAYA İŞTAHLI
BAHÇANIZDA GÜL VAR MI GÜL DİBİNDE YOL VAR MI BEN SİZE GELECEĞİM EVİNİZDE YER VAR MI
ELİNDE BEYAZ MENDİL GALDIR GOLLARIN GALDIR YAR YANINA GELİNCE SAR BOYNUNA DOLANDIR""", "SOKU: Taş dibek | ERGEN: Olgun, yetişmiş"),
    (48, "YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN", """YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN SALINI SALINI SUYA GİDERKEN BÜLBÜL GÜL DALINDA SUAL EDERKEN BİR DİLEK DİLEDİM YAR SENİN İÇİN
AŞAĞIDAN GELİR YAVRUNUN GÖÇÜ GENE NERDEN GELİN CANIMIN İÇİ KOYNUMDA SAKLADIM VERDİĞİN SAÇI DÜŞÜRDÜN DİLLERE SEVDİĞİM BENİ
PERVANE:
YARİN EFKARINDAN YARİN GAMINDAN BANA BİR ACAYİP HAL OLDU BUGÜN BENİM BİR DERDİMİ BİNE GETİRDİN YANDI CİĞERCİĞİM KÜL OLDU BUGÜN
DURNAMIN KANADI BİR KARIŞ TELDEN ÇEKERİM AYRILIK NE GELİR ELDEN GARİP BÜLBÜL GİBİ AYRILDIM YARDAN BÜLBÜLÜM GÜLMEDEN DUR OLDU BUGÜN""", "DUR OLMAK: Uzakta kalmak, ayrılmak | TURNA/DURNA: Sadakat ve Alevi-Bektaşi sembolü kuş"),
]


def build_amasya_corpus_48() -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for sira, title, lyrics, note in RAW_CORPUS_48_ENTRIES:
        rows.append({
            "sira": sira,
            "eser_adi": title,
            "lyrics": lyrics,
            "corpus_note": note,
        })
    return rows


def code_lyrics_thematically(text: str, rules: List[AmasyaThemeRule]) -> List[Dict[str, object]]:
    lowered = (text or "").lower()
    hits_out: List[Dict[str, object]] = []
    for r in rules:
        matched = [s for s in r.stems if re.search(rf"(?<!\w){re.escape(s.lower())}", lowered)]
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
    c1, c2 = st.columns([1, 2])
    with c1:
        theme_filter = st.multiselect("Tema Filtresi", [r.theme_name for r in rules])
    with c2:
        query = st.text_input("Sıra No, Eser Adı veya Güfte Ara").strip().lower()

    coded_rows = []
    coded_map: Dict[str, Tuple[str, str]] = {}
    for _, r in corpus_df.iterrows():
        hits = code_lyrics_thematically(str(r["lyrics"]), rules)
        themes = [h["tema"] for h in hits]
        if theme_filter and not any(t in themes for t in theme_filter):
            continue
        if query and (
            query not in str(r["sira"]).lower()
            and query not in str(r["eser_adi"]).lower()
            and query not in str(r["lyrics"]).lower()
        ):
            continue
        label = f"{int(r['sira'])}. {r['eser_adi']}"
        coded_map[label] = (str(r["lyrics"]), str(r["corpus_note"]))
        coded_rows.append({
            "Sıra": int(r["sira"]),
            "Eser Adı": r["eser_adi"],
            "Temalar": ", ".join(themes) if themes else "Kodlanmadı",
            "Kök Skoru": sum(h["skor"] for h in hits),
            "Not Var mı": "Evet" if str(r["corpus_note"]).strip() else "Hayır",
        })

    coded_df = pd.DataFrame(coded_rows)
    st.metric("Listelenen Eser Sayısı", len(coded_df))
    st.dataframe(coded_df, use_container_width=True, hide_index=True)

    if coded_map:
        selected_song = st.selectbox("Eser Detayı Seçin", list(coded_map.keys()))
        lyr, note = coded_map[selected_song]
        col_l, col_n = st.columns(2)
        with col_l:
            st.markdown("**Birincil Güfte (`lyrics`)**")
            st.text_area("lyrics_view", value=lyr, height=220, disabled=True, label_visibility="collapsed")
        with col_n:
            st.markdown("**Sözlük / Öykü / Kaynak (`corpus_note` — Analiz Dışı)**")
            st.text_area("note_view", value=note or "(Ek not yok)", height=220, disabled=True, label_visibility="collapsed")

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
        "Bu çalışmada Amasya yöresine ait 48 türkünün birincil güfteleri (lyrics) tematik kök "
        "kodlama kurallarıyla incelenmiş; sözlük karşılıkları, öyküler, kaynakçalar ve açıklamalar "
        "(corpus_note) frekans ve tema sayımlarına dahil edilmemiştir. Sembolik nota analizinde "
        "MusicXML <alter> ve donanım koma/sent değerleri korunmuş; dörtlü ve beşli kalıp "
        "eşleştirmesi Arel–Ezgi–Uzdilek (AEU) referans kütüphanesi üzerinden 12-TET yaklaşık "
        "eşleştirme ve koma uyarı katmanıyla raporlanmıştır."
    )
    st.code(method_text, language="text")
    st.download_button(
        "48 Eser Külliyatını JSON İndir",
        data=json.dumps(build_amasya_corpus_48(), ensure_ascii=False, indent=2),
        file_name="amasya_corpus_48.json",
        mime="application/json",
    )
