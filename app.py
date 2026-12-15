from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — 48 Amasya Türküsü, Makam Dörtlü/Beşli ve Tematik Kontur",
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
class AmasyaThemeRule:
    theme_name: str
    corpus_basis: str
    definition: str
    inclusion_rule: str
    exclusion_rule: str
    stems: List[str]
    mazmun_notes: Dict[str, str] = field(default_factory=dict)


NON_THEMATIC_WORDS_TR = {
    "bir", "ve", "ile", "icin", "için", "ama", "fakat", "ancak", "gibi", "kadar",
    "de", "da", "ki", "bu", "su", "şu", "o", "ne", "ya", "hem", "ise", "diye",
    "mi", "mı", "mu", "mü", "ben", "sen", "biz", "siz", "onlar", "beni", "seni",
    "onu", "bizi", "sizi", "onları", "bana", "sana", "ona", "olan", "olarak",
    "ey", "ah", "aman", "uf", "vay", "leyli", "yar", "yâr", "gel", "git",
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
            tr_interval_hint="Tam + Tam + Bakiye/Mücenneb (5 yarım ton)",
            description="Çargâh ve Mahur eksenlerinde dörtlü kalıp.",
        ),
        "Buselik Dörtlüsü": TetrachordPentachordDef(
            name="Buselik Dörtlüsü",
            category="Dörtlü",
            midi_steps=[2, 1, 2],
            span_semitones=5,
            tr_interval_hint="Tam + Bakiye + Tam (5 yarım ton)",
            description="Buselik ve Nihavent dizilerinde dörtlü yapı.",
        ),
        "Kürdî Dörtlüsü": TetrachordPentachordDef(
            name="Kürdî Dörtlüsü",
            category="Dörtlü",
            midi_steps=[1, 2, 2],
            span_semitones=5,
            tr_interval_hint="Bakiye + Tam + Tam (5 yarım ton)",
            description="Kürdî ve ilgili geçkilerde dörtlü kalıp.",
        ),
        "Rast Dörtlüsü": TetrachordPentachordDef(
            name="Rast Dörtlüsü",
            category="Dörtlü",
            midi_steps=[2, 2, 1],
            span_semitones=5,
            tr_interval_hint="Tam + Mücenneb + Mücenneb/Bakiye (5 yarım ton)",
            description="Rast ve Mâhur seyirlerinde dörtlü yapı.",
        ),
        "Uşşak Dörtlüsü": TetrachordPentachordDef(
            name="Uşşak Dörtlüsü",
            category="Dörtlü",
            midi_steps=[2, 1, 2],
            span_semitones=5,
            tr_interval_hint="Büyük Mücenneb + Küçük Mücenneb + Tam (5 yarım ton)",
            description="Uşşak, Beyati ve Hüseyni makamlarının temel dörtlü kalıbı.",
        ),
        "Hicaz Dörtlüsü": TetrachordPentachordDef(
            name="Hicaz Dörtlüsü",
            category="Dörtlü",
            midi_steps=[1, 3, 1],
            span_semitones=5,
            tr_interval_hint="Bakiye + Artık İkili + Bakiye (5 yarım ton)",
            description="Hicaz ailesinde artık ikilili dörtlü kalıp.",
        ),
        "Zengûle Dörtlüsü": TetrachordPentachordDef(
            name="Zengûle Dörtlüsü",
            category="Dörtlü",
            midi_steps=[1, 3, 1],
            span_semitones=5,
            tr_interval_hint="Mücenneb + Artık İkili + Bakiye (5 yarım ton)",
            description="Zengûle/geçki yapılarında dörtlü kalıp.",
        ),
        "Çargâh Beşlisi": TetrachordPentachordDef(
            name="Çargâh Beşlisi",
            category="Beşli",
            midi_steps=[2, 2, 1, 2],
            span_semitones=7,
            tr_interval_hint="Tam + Tam + Bakiye/Mücenneb + Tam (7 yarım ton)",
            description="Çargâh ve Mahur beşli çatısı.",
        ),
        "Buselik Beşlisi": TetrachordPentachordDef(
            name="Buselik Beşlisi",
            category="Beşli",
            midi_steps=[2, 1, 2, 2],
            span_semitones=7,
            tr_interval_hint="Tam + Bakiye + Tam + Tam (7 yarım ton)",
            description="Buselik ve Nihavent beşli yapısı.",
        ),
        "Kürdî Beşlisi": TetrachordPentachordDef(
            name="Kürdî Beşlisi",
            category="Beşli",
            midi_steps=[1, 2, 2, 2],
            span_semitones=7,
            tr_interval_hint="Bakiye + Tam + Tam + Tam (7 yarım ton)",
            description="Kürdî beşli yapısı.",
        ),
        "Rast Beşlisi": TetrachordPentachordDef(
            name="Rast Beşlisi",
            category="Beşli",
            midi_steps=[2, 2, 1, 2],
            span_semitones=7,
            tr_interval_hint="Tam + Mücenneb + Mücenneb + Tam (7 yarım ton)",
            description="Rast makamının temel beşli yapısı.",
        ),
        "Hüseyni Beşlisi": TetrachordPentachordDef(
            name="Hüseyni Beşlisi",
            category="Beşli",
            midi_steps=[2, 1, 2, 2],
            span_semitones=7,
            tr_interval_hint="Uşşak dörtlüsü + Tam ses (7 yarım ton)",
            description="Hüseyni, Uşşak ve Beyati seyirlerinde 5. dereceye uzanan beşli.",
        ),
        "Hicaz Beşlisi": TetrachordPentachordDef(
            name="Hicaz Beşlisi",
            category="Beşli",
            midi_steps=[1, 3, 1, 2],
            span_semitones=7,
            tr_interval_hint="Hicaz dörtlüsü + Tam ses (7 yarım ton)",
            description="Hicaz ailesinde beşli kalıp.",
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
            alteration_hint="Dügah üzerinde Uşşak dörtlüsü ve 5. derece/Hüseyni yönelimli kalıplar",
            notes="Seçilen Uşşak makamına göre kelime pencerelerindeki dörtlü ve beşli yapılar incelenir.",
        ),
        "Beyati": MakamProfile(
            name="Beyati",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 2, 3, 5, 7, 8, 10, 12, 14, 15, 17],
            seyir_character="İnici-Çıkıcı / Üst Bölge ve Dörtlü-Beşli Eksenli",
            patterns=[lib["Uşşak Dörtlüsü"], lib["Hüseyni Beşlisi"], lib["Çargâh Dörtlüsü"]],
            alteration_hint="Uşşak ile ortak ses sahasında inici-çıkıcı hareket ve üst dörtlü/beşli eklemleri",
            notes="Seçilen Beyati makamına göre kelime pencerelerindeki dörtlü ve beşli kalıplar tespit edilir.",
        ),
        "Hüseyni": MakamProfile(
            name="Hüseyni",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 2, 3, 5, 7, 9, 10, 12, 14, 15, 17],
            seyir_character="İnici-Çıkıcı / Hüseyni Beşlisi + Uşşak Dörtlüsü",
            patterns=[lib["Hüseyni Beşlisi"], lib["Uşşak Dörtlüsü"], lib["Rast Beşlisi"]],
            alteration_hint="Hüseyni beşlisi ve tiz bölgeye açılan dörtlü/beşli kalıplar",
            notes="Seçilen Hüseyni makamına göre kelime pencerelerindeki beşli ve dörtlü kalıplar belirlenir.",
        ),
        "Hicaz": MakamProfile(
            name="Hicaz",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 1, 4, 5, 7, 8, 10, 12, 13, 16, 17],
            seyir_character="İnici-Çıkıcı / Hicaz Dörtlüsü ve Beşlisi",
            patterns=[lib["Hicaz Dörtlüsü"], lib["Hicaz Beşlisi"], lib["Zengûle Dörtlüsü"], lib["Buselik Dörtlüsü"]],
            alteration_hint="Artık ikili içeren Hicaz dörtlüsü/beşlisi ve eklem dörtlüleri",
            notes="Seçilen Hicaz makamına göre kelime pencerelerindeki dörtlü ve beşli yapılar incelenir.",
        ),
        "Rast": MakamProfile(
            name="Rast",
            default_tonic_midi=67,
            default_tonic_name="Sol4 (Rast)",
            scale_degrees_semitones=[0, 2, 4, 5, 7, 9, 11, 12, 14, 16, 17],
            seyir_character="Çıkıcı / Rast Beşlisi + Çargâh/Rast Dörtlüsü",
            patterns=[lib["Rast Beşlisi"], lib["Rast Dörtlüsü"], lib["Çargâh Beşlisi"], lib["Çargâh Dörtlüsü"]],
            alteration_hint="Rast beşlisi üzerinde Rast veya Çargâh dörtlüsü birleşimi",
            notes="Seçilen Rast makamı için kelime pencerelerindeki beşli ve dörtlü kalıplar tespit edilir.",
        ),
        "Kürdi": MakamProfile(
            name="Kürdi",
            default_tonic_midi=69,
            default_tonic_name="La4 (Dügah)",
            scale_degrees_semitones=[0, 1, 3, 5, 7, 8, 10, 12, 13, 15, 17],
            seyir_character="Çıkıcı-İnici / Kürdî Dörtlüsü ve Beşlisi",
            patterns=[lib["Kürdî Dörtlüsü"], lib["Kürdî Beşlisi"], lib["Buselik Dörtlüsü"]],
            alteration_hint="1. dereceden itibaren yarım-tam-tam yürüyüşlü Kürdî dörtlüsü/beşlisi",
            notes="Seçilen Kürdi makamı için kelime pencerelerindeki dörtlü ve beşli kalıplar incelenir.",
        ),
    }


def build_amasya_codebook() -> Dict[str, AmasyaThemeRule]:
    return {
        "Sevgi, Naz ve Kavuşma": AmasyaThemeRule(
            theme_name="Sevgi, Naz ve Kavuşma",
            corpus_basis="Amasya yöresi TRT repertuvarındaki 48 türkü (aşk, sevgili, güzellik, naz/cilve, kavuşma)",
            definition="Sevgiliye duyulan aşkı, gönül bağlılığını, naz/cilve/meyli ve kavuşma arzusunu dile getiren sözcük ve mazmunlar.",
            inclusion_rule="Sev-/sevda, gönül, canan, güzel, naz/nazlan-, cilve, meyil, kavuş-/kavil, dost, can, elma, nar, üzüm, gül kökleri (dize bağlamıyla).",
            exclusion_rule="Gündelik, coğrafi veya tasavvufi bağlamdaki benzer kökler dize bağlamında kontrol edilmelidir.",
            stems=[
                "sev", "sevda", "gönül", "canan", "güzel", "naz", "nazlan", "cilve",
                "meyil", "kavuş", "kavil", "dost", "can", "elma", "nar", "üzüm", "gül",
            ],
            mazmun_notes={
                "gül": "Amasya türkülerinde sevgili/aşk mazmunu olarak geçebildiği gibi doğa/bahçe veya nefes/tasavvuf imgesi de olabilir.",
                "dost": "Halk ve tekke geleneğinde sevgili, yâren veya Hak/pir anlamı taşıyabilir; dize bağlamına bakılmalıdır.",
            },
        ),
        "Ayrılık, Gurbet ve Hasret": AmasyaThemeRule(
            theme_name="Ayrılık, Gurbet ve Hasret",
            corpus_basis="Amasya yöresi TRT repertuvarındaki 48 türkü (gurbet, ayrılık, sıla, durna/turna, efkâr/zâr)",
            definition="Sıladan/yuvadan ayrılmayı, gurbetlik halini, hasreti, efkâr/zârı ve uzağa düşmeyi ifade eden ifadeler.",
            inclusion_rule="Gurbet/gurbetlik, ayrıl-/ayrılık, sıla, göç, turna/durna, dur ol-, hasret/hasiret, efkâr, zâr, ağla-, dert, keder, yan-.",
            exclusion_rule="Sevinç/coşku veya farklı bir bağlamdaki kullanım varsa araştırmacı düzeltmesiyle ayrıştırılır.",
            stems=[
                "gurbet", "ayrıl", "sıla", "göç", "turna", "durna", "hasret", "hasiret",
                "efkâr", "zâr", "ağla", "dert", "keder", "dur ol", "yan",
            ],
            mazmun_notes={
                "turna": "Türkü geleneğinde gurbet/sıla arasında haber taşıyan motif olarak ayrılık-hasret ekseninde yer alır.",
                "durna": "Amasya/yöresel söyleyişte 'turna' karşılığı olarak gurbet ve hasret motifini taşır.",
            },
        ),
        "Doğa, Mevsim ve Mekân": AmasyaThemeRule(
            theme_name="Doğa, Mevsim ve Mekân",
            corpus_basis="Amasya yöresi TRT repertuvarındaki 48 türkü (dağ, bağ/bahçe, yayla, pınar/su, çınar/selvi, mevsim)",
            definition="Doğal çevre, coğrafi/fiziksel mekânlar, bitkiler ve mevsim/gökyüzü unsurlarını gösteren sözcükler.",
            inclusion_rule="Dağ, bağ, bahçe, yayla, pınar/punar, su, ırmak, çayır, çimen, çınar, söğüt, selvi, kar, yel, yağmur, güz, hazan, ayaz.",
            exclusion_rule="Yerleşim adı olarak sabitlenmiş yöre adları 'Coğrafya ve Yerleşim' temasına öncelikli olarak alınabilir.",
            stems=[
                "dağ", "bağ", "bahçe", "yayla", "pınar", "punar", "su", "ırmak",
                "çayır", "çimen", "çınar", "söğüt", "selvi", "kar", "yel", "yağmur", "güz", "hazan", "ayaz",
            ],
            mazmun_notes={
                "bağ": "Üzüm bağı/bahçe anlamında doğa/mekân ögesidir; 'bağlamak' fiili veya 'gönül bağlı' ifadeleriyle karıştırılmamalıdır.",
            },
        ),
        "Tasavvuf, İnanç ve Öğüt": AmasyaThemeRule(
            theme_name="Tasavvuf, İnanç ve Öğüt",
            corpus_basis="Amasya yöresi TRT repertuvarındaki 48 türkü (nefes, semah, pir divanı ve nasihat/ariflik)",
            definition="İlahî/tasavvufi kavramlar, inanç ögeleri, kader/felek vurgusu ve ahlaki/bilgelik öğütleri.",
            inclusion_rule="Hak, allah, mevla, pir, eren, kırklar, imam, merdan, semah, nefes, kâmil, nasihat, arif, nadan, sabır, felek, kader, ikrar, dua.",
            exclusion_rule="Dize bağlamında salt gündelik kullanım varsa araştırmacı tarafından gözden geçirilir.",
            stems=[
                "hak", "allah", "mevla", "pir", "eren", "kırklar", "imam", "merdan",
                "semah", "nefes", "kâmil", "nasihat", "arif", "nadan", "sabır", "felek", "kader", "ikrar", "dua",
            ],
            mazmun_notes={
                "felek": "Halk şiirinde talih/kader/dünya çarkı anlamında ayrılık veya imtihan bağlamında sık geçer.",
            },
        ),
        "Coğrafya, Yerleşim ve Tarih": AmasyaThemeRule(
            theme_name="Coğrafya, Yerleşim ve Tarih",
            corpus_basis="Amasya yöresi TRT repertuvarındaki 48 türkü (yer adları, köyler/mahalleler, tarihî ve millî vurgular)",
            definition="Yöresel yerleşim adları, coğrafi/idari birimler ve tarihî/cumhuriyet/vatan göndermeleri.",
            inclusion_rule="Amasya, gümüşhacıköy, merzifon, çakallar, vermiş, helvacı, fodullu, imirler, tozanlı, zile, tokat, sivas, ankara, türkiye, atatürk, inönü, fevzi, millet, vatan.",
            exclusion_rule="Genel doğa veya aşk sözcükleri yer/tarih adı değilse ilgili temaya kodlanır.",
            stems=[
                "amasya", "gümüşhacıköy", "merzifon", "çakallar", "vermiş", "helvacı",
                "fodullu", "imirler", "tozanlı", "zile", "tokat", "sivas", "ankara",
                "türkiye", "atatürk", "inönü", "fevzi", "millet", "vatan", "köy", "şehir",
            ],
            mazmun_notes={
                "çakallar": "Amasya'da bağlık tepe adı olarak yöresel coğrafya kaydı taşır.",
                "helvacı": "Amasya yakınındaki yerleşim yeri olarak kaynakta belirtilmiştir.",
            },
        ),
        "Gelenek, Töre ve Yaşam": AmasyaThemeRule(
            theme_name="Gelenek, Töre ve Yaşam",
            corpus_basis="Amasya yöresi TRT repertuvarındaki 48 türkü (gelin/kına/düğün, aile/akrabalık, halay, gündelik yaşam)",
            definition="Geleneksel törenler, aile/hısım ilişkileri, oyun/halay ve gündelik yaşam/giyim/ev eşyası ögeleri.",
            inclusion_rule="Gelin, kına, düğün, nikâh, ana, baba, gaynana, gaynata, görüm, halay, bindallı, ilvanlı, liba, testî, bardak, soku, yorgan.",
            exclusion_rule="Tamamen mecazi veya farklı anlama kayan kullanımlar bağlama göre değerlendirilir.",
            stems=[
                "gelin", "kına", "düğün", "nikâh", "ana", "baba", "gaynana", "gaynata",
                "görüm", "halay", "bindallı", "ilvanlı", "liba", "testî", "bardak", "soku", "yorgan",
            ],
            mazmun_notes={
                "kına": "Düğün/gelin töreni ve ayrılık/fedakârlık çağrışımlarıyla yöresel türkülerde öne çıkar.",
            },
        ),
    }


def build_amasya_corpus_48() -> Dict[str, Tuple[str, str]]:
    """
    Paylaştığınız 48 Amasya türküsünün tamamı.
    Döndürür: {başlık: (asıl_güfte_metni, öykü_veya_sözlük_notu)}
    """
    return {
        "01. Adem Havva'yı Yarattı": (
            "ADEM HAVVA'YI YARATTI ADEM HAVVA'YA EL UZATTI HAK TEALADAN NIDA ERDI\n"
            "HAVVA ANAYI GELİN ETTİLER CENETTE DÜĞÜN ETTİLER\n"
            "ÜÇ MELEK ORTAYA ÇIKARTTILAR YAKUT MÜCEVHER TAKTILAR YÜZÜNÜN NİKABINI AÇTILAR\n"
            "ELİNE GINA YAKTILAR GÖZÜNE SÜRME ÇEKTİLER YANAĞINA KEKÜLLER KESTİLER\n"
            "İNCİ TAKDILAR BOYNUNA VERDILER ADEM ATANIN KOYNUNA DÜNYA GELMEDİ AYNINA",
            "",
        ),
        "02. Allah Allah Dedik Ata Bindirdik": (
            "ALLAH ALLAH DEDİK ATA BİNDİRDİK (leyli can) HAYIR DUAYLA YOLA GÖNDERDİK GIBLE TARAFINDA ELDEN ALDIRDIK (leyli can)\n"
            "N'ETTİN KIZILIRMAK ALLI GELİNİ (ah Zilha gelini)\n"
            "EY MARTİN GETİR ŞU GARTALI VURALIM DALGIÇ GETİR ŞU GELİNİ BULALIM BİZ GELİNSİZ NASIL KÖYE VARALIM N'ETTİN KIZILIRMAK ZİLHA GELİNİ (aman aman gülümü)\n"
            "EY KIZILIRMAK BIRAKMAMIŞ HUYUNU KURBAN ETTİK SÜRÜLERİ KOYUNU GÖREMEDİM GÜVEYİNİN BOYUNU N'ETTİN KIZILIRMAK ZİLHA GELİNİ (aman aman gülümü)",
            "ZİLHA: Bir kadın adı, Zeliha. MARTİN: Bir tür tüfek.",
        ),
        "03. Amasya'nın Dağları": (
            "AMASYA'NIN DAĞLARI ÜZÜMLÜDÜR BAĞLARI PEK HOŞUMA GİDİYOR SAÇLARİNIN BAĞLARI\n"
            "HAYDİ HAYDİ CİMDALLI KIZLAR GİYER BİNDALLI GÖNÜL GÜZELE BAĞLI ŞİMDİ KIZLAR İLVANLI\n"
            "KÖŞE BAŞI MEYHANE ASMADANDIR KAPUSU BEN GÖZÜME ALDIRDIM ON BEŞ SENE MAPUSU",
            "İLVANLI: Gösterişli, süslü.",
        ),
        "04. Amasyalı Zileli": (
            "AMASYALI ZİLELİ PINARLARI LÜLELİ DE yar yar yar yar PINARA BİR KIZ GELMİŞ ELİ KOLU KINALI DA yar yar yar yar\n"
            "KARA TAVUK KAÇIYOR\n"
            "KANADINI AÇIYOR DA yar yar yar yar\n"
            "BILDIR Kİ SEVDİĞİM YAR\n"
            "BU YIL BENDEN KAÇIYOR DA yar yar yar yar\n"
            "ALTINI BOZDURAYIM SIRAYA DİZDİREYİM yar yar yar yar ELMA ARMUT DEĞİLSİN CEBİMDE GEZDİREYİM yar yar yar yar\n"
            "ÜZÜM KOYDUM SEPETE\n"
            "YAR OTURUR TEPEDE yar yar yar yar BEN BİR YENİ YAR SEVDİM ŞAN OLSUN MEMLEKETE yar yar yar yar",
            "",
        ),
        "05. Bahçeye Getirdi Bir Canan Bizi": (
            "(ah aman) BAHÇEYE GETİRDİ BİR CANAN BİZİ GÖRDÜM O BAHÇANIN GÜLLERİ SERHOŞ ESER BAD-I SABA YAĞAR YAĞMUR SALINIR SELVİNİN DALLARI SERHOŞ (yar yar güzelim yar)\n"
            "(ah aman) BÖĞÜN YAR GELİYOR YAR ÜSTÜNE HİÇ BAKMIYOR YARENİNE DOSTUNA YAZ GELİNCE ÇAYIR ÇİMEN ÜSTÜNE ÇAYIRIN ÇİMENİN ELLERİ SERHOŞ (yar yar güzelim yar)",
            "CANAN: Sevgili. BAD-I SABA: Sabah yeli. BÖĞÜN: Bu gün. YAREN: Dost, arkadaş.",
        ),
        "06. Bana Cevreyleyip Geyip Dokunma": (
            "BANA CEVREYLEYİP GEYİP DOKUNMA NAZ EDERKEN HATIRIMA DOKUNMA\n"
            "AĞAM DA GEL GEL\n"
            "PAŞAM DA GEL GEL\n"
            "GÜLÜMDE GEL GEL GEL\n"
            "GÜL YERİNE DİKENLERİ SOKUNMA SANA HASBAHÇADA GONCA GÜLLER VAR\n"
            "NEYLERSİN DE ELİN GÜLÜN ARARSIN SANA HASBAHÇADA GONCA GÜLLER VAR\n"
            "EĞİLİP DE SERÇEŞME'DEN SU İÇME SANA ABU HAYAT BUNCA GÖLLER VAR",
            "CEVREYLEMEK: Üzülmek, sıkıntıya sokmak. ABU HAYAT: Ebedi hayat veren su, Bengisu.",
        ),
        "07. Ben Bir Çakı Bıçağım": (
            "(Haleylim Sevdiğim) BEN BİR ÇAKI BIÇAĞIM (Haleylim Sevdiğim) YALAN DEĞİL GERÇEĞİM (Haleylim Sevdiğim) KİM OLSA SEVER BENİ (Haleylim Sevdiğim) BEN BİR CAHİL UŞAĞIM\n"
            "(Haleylim Sevdiğim) SARISIN SEÇEMEDİM (Haleylim Sevdiğim) GÜZELSİN GEÇEMEDİM (Haleylim Sevdiğim) SEVDAN BİR YEŞİL İPEK (Haleylim Sevdiğim) DOLAŞTI AÇAMADIM\n"
            "(Haleylim Sevdiğim) ELMA ATTIM NAR GELDİ (Haleylim Sevdiğim) DAR SOKAKTAN YAR GELDİ (Haleylim Sevdiğim) İLİŞMEYİN YARİME (Haleylim Sevdiğim) İKİ AYDA BİR GELDİ",
            "",
        ),
        "08. Ben De Çıktım Fodullu'nun Üstüne": (
            "BEN DE ÇIKTIM FODULLU'NUN ÜSTÜNE (ey) ŞAHİN GİBİ OTURMUŞDU POSTUNA (ey) GUŞLUK MEHELLERİ PUNAR ÜSTÜNE (ey) BİR SU GÖNDER GIZ TASINAN TASINAN\n"
            "VAR GİT OĞLAN VAR GİT DELİ OLMUŞSUN DELİ DEĞİL SEN MEYLİNİ BULMUŞSUN EL SÖZÜNE UYMUŞ BURAYA GELMİŞSİN CANIM ÇIKSA SUYU VERMEM TASINAN\n"
            "ÇOKTAN BERİ AT ÜSTÜNDE DURURUM (ey) YA SUYU ALIR YA BURDA ÖLÜRÜM (ey) ÇEKER SENİ GUBUR'UNAN VURURUM (ey) BİR SU GÖNDER GIZ TASINAN\n"
            "HİÇ BU EMANETE HİLE OLUR MU DOST OLAN DOST GUSURUNA GALUR MU OĞLAN ÇAL BAKALIM GUBUR ALIR MI CANIM ÇIKSA SUYU VERMEM TASINAN\n"
            "AÇI DEMEM BEN BU SUDAN İÇERİM (ey) TÜKMEN OLUR YAYLALARA GÖÇERİM (ey) GIZ SENİ ŞİMDİ PALAYNAN BİÇERİM (ey) BİR SU GÖNDER GIZ TASINAN\n"
            "TERZİ OLAN TÜRLÜ BİÇER LİBAYI OĞLAN BAŞIMA DA YIĞDIN OBAYI SU YERİNE ŞİMDİ İÇERSİN AĞIYI CANIM ÇIKSA SUYU VERMEM TASINAN",
            "MEHEL: Mahal, yer. MEYLİNİ BULMAK: Sevdiğini bulmak. GUBUR: Bir tür tabanca. LIBA: Elbise, giysi.",
        ),
        "09. Bugün Benim Efkarım Var": (
            "BUGÜN BENİM EFKARIM VAR ZARIM VAR DEĞME FELEK DEĞME (Değme) TELİME BENİM GÜLYÜZLÜ CANANI (Dost Dost) ELDEN ALDIRDIM ECEL OKU DEĞDİ (Değdi) GÜLÜME BENİM DEĞME ZALIM DEĞME (Değme) GÜLÜME BENİM\n"
            "LOKMAN HEKİM GELSE (Dost Dost) SARMAZ YARAYI HİLEBAZ DOSTUNAN (Dost Dost) AÇTIK ARAYI NE KÖŞKÜMÜ KOYDU (Dost Dost) NE DE SARAYI BAYKUŞLAR TÜNEDİ (Dost Dost) DALIMA BENİM DEĞME ZALIM DEĞME (Değme) DALIMA BENİM\n"
            "ÖZLEMİ'YEM BAŞIM (Dost Dost) DUMANLI DAĞLAR GÖZLERİN YAŞLI DA (Dost Dost) İÇİM KAN AĞLAR GÜZ AYLARI GELDİ (Hey Dost) BOZULDU BAĞLAR HAZAN YELİ DEĞDİ (Dost Dost) GÜLÜME BENİM DEĞME ZALIM DEĞME (Değme) GÜLÜME BENİM",
            "LOKMAN: Her türlü derdin çaresini bulduğuna inanılan efsanevi hekim. (Türkünün Öyküsü metni ayrıca saklanmıştır.)",
        ),
        "10. Bulguru Kaynatırlar": (
            "BULGURU KAYNATIRLAR GÜZELİ AĞLATIRLAR ŞU AMASYA GENÇLERİ SİNİ SİNİ OYNATIRLAR\n"
            "HEY GİDİ KENAN'IM\n"
            "AÇMA YORGANIM\n"
            "ÜŞÜR HER YANIM\n"
            "SARIL A CANIM DOLDUR İMANIM\n"
            "KÖŞE BAŞINDA DURDULAR MÜŞAVERE KURDULAR ON BEŞ YİĞİT İÇİNDE KENAN'IMI VURDULAR\n"
            "TOZANLI DÜZDE KALDI GÖZLERİM İZDE KALDI OĞLANI BİR DERT ALDI DERMANI KIZDA KALDI",
            "",
        ),
        "11. Çakallar'dan İner Vermiş Kömürü": (
            "ÇAKALLAR'DAN İNER VERMİŞ KÖMÜRÜ MEVLAM VERSİN NAFİYE ME ÖMÜRÜ ANAMA DA BABAMA DA VERSİN GAFİL ÖLÜMÜ\n"
            "AMAN DA BEYİM GEZDİR BENİ DOLAŞTIR BEN YANGINAM NAFİYE'ME ULAŞTIR NAFİYE'MİN BAKIŞLARI İLAÇTIR\n"
            "ÇAKALLAR'DAN KESMİŞLER DE ÜZÜMÜ BANA GÖSTER NAFİYE'MİN YÜZÜNÜ KARAR VERDİM ALMAM ARTIK SÖZÜMÜ",
            "ÇAKALLAR: Amasya'da bağlık bir tepe. VERMİŞ: Çakallar yakınında bir köy adı.",
        ),
        "12. Çıktım Gavak Dalına": (
            "ÇIKTIM GAVAK DALINA DALINI BUDAKLADIM ANNESİNİN YANINDA KIZINI GUCAKLADIM\n"
            "EY SARIGIZ SARIGIZ SEN TAVUK OL BEN HOROZ SEN ORADA BEN BURDA DURAMIYOM YALINIZ\n"
            "YAYLANIN ÇİMENİNDE OĞLAKLAR (KOYUNLAR) MELEŞİYOR YARİMİN DUDAKLARI BENİMLE SÖYLEŞİYOR",
            "",
        ),
        "13. Çıktım Yaylaları Gezdim": (
            "ÇIKTIM YAYLALARI GEZDİM LALELERDEN MERCAN DİZDİM BEN O GÜLDEN ÇOKTAN BEZDİM\n"
            "YANDIM DOLANA FIRLANA GÜLÜM SERHOŞ BEN DİVANA\n"
            "ÇIKTIM YAYLA OBASINA DÜŞTÜM AHU SEVDASINA YANDIM YARIN EDASINA",
            "BEZMEK: Usanmak, bıkmak. AHU: Ceylan. DİVANE / DIVANA: Çılgın, deli, divane.",
        ),
        "14. Dağdan Kestim Çınarı": (
            "DAĞDAN KESTİM ÇINARI (yavrum) ÇINARIN DALI SARI AĞLAMAKTAN KURUDU (yavrum) GÖZLERİMİN PINARI\n"
            "UYANAMIYOM YAVRUM UYANAMIYOM BEN DE BU GURBETLİĞE DAYANAMIYOM\n"
            "AY DOĞAR AYAZLANIR\n"
            "(yavrum) GÜN DOĞAR BEYAZLANIR O YAR BENİ GÖRÜNCE (yavrum) HEM GÜLER HEM NAZLANIR\n"
            "YANGIN BACALAR GİBİ YANIP TÜTMELİ BU SEVDANIN ELİNDEN NERE GİTMELİ\n"
            "KAPIDAN DIŞA BAKTIM (yavrum) BİR BÖLÜK KUŞA BAKTIM NE HAYIRSIZ YAR İDİN (yavrum) ARKANDAN BOŞA BAKTIM\n"
            "ÖYL'OLSUN DA KÖMÜR GÖZLÜM ÖYL'OLSUN KEDER ETME BU YILLIK DA BÖYL'OLSUN",
            "",
        ),
        "15. Dedem Beni Bir Bahçıya Gönderdi": (
            "DEDEM BENİ BİR BAHÇIYA GÖNDERDİ VARDIM O BAHÇANIN GÜLLERİ BİR HOŞ YEL ESER DE ÜĞRÜN ÜĞRÜN ÜĞRÜNÜR ÜĞRÜNÜR SELVİNİN DALLARI BİR HOŞ\n"
            "EĞER O BAHÇANIN BAĞBANI VARSA GÜLÜNÜ DERDİRMİŞ GERÇEK ER İSE EĞER O BAHÇANIN İSMİ DİL İSE SULTAN SERHOŞ OLMUŞ DİLLERİ BİR HOŞ",
            "ÜĞRÜNMEK: Sallanmak, salınmak. BAĞBAN: Bahçıvan. DERMEK: Toplanmak. DİL: Gönül.",
        ),
        "16. Değirmen Önünde Bir Böyük Tarla": (
            "DEĞİRMEN ÖNÜNDE BİR BÖYÜK TARLA BABA BEN ÖLÜYOM PARAYI YOLLA GENDİN GELEMEZSEN EMEMNEN YOLLA\n"
            "GIYMA MALİK GIYMA NAR DANESİYİM ANAMIN BABAMIN BİR DANESİYİM\n"
            "DEĞİRMEN ÖNÜNDE BİR SIRA SÖĞÜT HİÇ AHBABIM YOĞMUŞ VERMEDİ ÖĞÜT BABAMIN UĞRUNA ÖLEN BİR YİĞİT",
            "",
        ),
        "17. Dem Be Dem Garşıma Gelen Bülbül": (
            "(hey) DEM BE DEM GARŞIMA GELEN (bülbül bülbül bülbül bülbül)\n"
            "AKLIMI BAŞIMDAN ALAN (bülbül)\n"
            "SERİMİ SEVDAYA SALAN (ey bülbül oy bülbül bülbül oy) GÖZÜ GAŞI GARA BÜLBÜL\n"
            "YARİ GÖRDÜM OTAĞINDA (bülbül bülbül bülbül) SEVERİM HUBLAR ÇAĞINDA (bülbül) CENNETİN FİRDEVS BAĞINDA (ey bülbül oy bülbül bülbül) VAR GÜLÜNÜ ARA BÜLBÜL",
            "DEM BE DEM: Zaman zaman. SER: Baş. HUB: Güzel. FİRDEVS: (Cennet gibi) bahçe.",
        ),
        "18. Dostun Bahçasına Girsem": (
            "DOSTUN BAHÇASINA GİRSEM TOMURCUK GÜLLERİN DERSEM EL GÖĞÜSTE SELAM VERSEM DURUR DA NAZLANI NAZLANI\n"
            "BAK ŞU DİLBERİN NAZINA SÜRMELER ÇEKMİŞ GÖZÜNE ZİLİFLERİN YÜZÜNE DÖKER DE NAZLANI NAZLANI DÖNMELİ NAZLANI NAZLANI\n"
            "BENİM YARİM MERDANE GÜLLER İÇİNDE BİR DANE ZİLİFLERİN GERDANE DÖKER DE NAZLANI NAZLANI DÖNMELİ NAZLANI NAZLANI",
            "ZİLİF: Saç, zülüf. MERDANE: Yiğitçe, mertçe.",
        ),
        "19. Eğlen Sana Bir Nasihat Edeyim": (
            "EĞLEN SANA BİR NASİHAT EDEYİM HATIRDAN GÖNÜLDEN GEÇİCİ OLMA YİĞİDİN BAŞINA BİR HAL GELİNCE HALİN NADENLERE AÇICI OLMA\n"
            "ARİF OL MECLİSDE KELAMI DİNLE EL İKİ SÖYLERSE SEN BİRİN SÖYLE ELİNDEN GELDİKÇE SEN EYLİK EYLE DARILIP DA BAŞA GAKICI OLMA\n"
            "EL ARİFDİR GÖZEDİRLER FENDİNİ DAĞIDIRLAR DUZAĞINI BENDİNİ ALÇAKLARA OTUR GÖZET KENDİNİ GATI YÜKSEKLERDEN UÇUCU OLMA",
            "NADAN: Kaba, cahil. ARİF: Çok anlayışlı, bilgili. KELAM: Söz. BAŞA KAKMAK: İyiliği yüzüne vurmak. FENT: Hile, düzen. BENT / BEND: Engel.",
        ),
        "20. Eşimden Ayrıldım Yamandır Halim": (
            "EŞİMDEN AYRILDIM YAMANDIR HALIM ADETTİR AŞIĞIN HALİ BÖYL'OLUR YAR FİKRİMİ ÇELDİ ÇEVRİLDİ YOLUM MECNUN DEDİKLERİ DELİ BÖYL'OLUR\n"
            "CANA İLAÇ İMİŞ AŞKIN ZİRABI BÜLBÜL GÜL DALINDA ÇEKER GÜLABI BENİ MESTEYLEDİ AŞKIN ŞARABI DOST ELİNDEN GELEN DOLU DA BÖYL'OLUR\n"
            "MÜRAYİ OLANLAR BU SIRRA ERMEZ GÖĞSÜNDE İMAN OLAN AŞIĞA KIYMAZ YANINA YAKLAŞAN KOKUNA DOYMAZ FİRDEVS-İ ALANIN DA GÜLÜ BÖYL'OLUR",
            "ZİRAB: Beyaz şarap. GÜLAB: Gül suyu. DOLU: Aşk şarabı. MÜRAYİ: İki yüzlü. FİRDEVS-İ ALA: Cennette altınca sıradaki bahçe. MESTEYLEMEK: Serhoş etmek.",
        ),
        "21. Evleri Görünüyor": (
            "EVLERİ GÖRÜNÜYOR\n"
            "GÖNÜLDÜR YERİNİYOR EY ÇEKİLECEK DERT DEĞİL MEVLAM SABIR VERİYOR UYANAMIYOM ANAM DAYANAMIYOM\n"
            "YEMENİMİN YEŞİLİ BEN BULAMAM EŞİNİ EY AYRILAN KAVUŞMAZ MI SİL GÖZÜNÜN YAŞINI UYANAMIYOM ANAM DAYANAMIYOM\n"
            "EVLERİ YOL ÜSTÜDÜR KEMERİ BEL ÜSTÜDÜR HER GÜN GEL GEÇ BURADAN KOY DESİNLER DOSTUDUR UYANAMIYOM ANAM DAYANAMIYOM",
            "",
        ),
        "22. Evlerine Vardım Kapı Sürgülü": (
            "EVLERİNE VARDIM KAPI SÜRGÜLÜ\n"
            "SİYAH SAÇLAR SIRMA İLE ÖRGÜLÜ (a leylim bir tanem gel gel)\n"
            "BENİM YARİM ANNESİNDEN GÖRGÜLÜ\n"
            "HADİ YOSMAM BEYHUDE CİLVELENME (a leylim bir tanem gel gel)\n"
            "UZUN OLUR AMASYA'NIN SELVİSİ\n"
            "BEN DE BİLMEM BENİM YARİM HANGİSİ (a leylim bir tanem gel gel)\n"
            "İNCE BELLİ FİDAN BOYLU KENDİSİ\n"
            "HADİ YOSMAM BEYHUDE CİLVELENME (a leylim bir tanem gel gel)",
            "BEYHUDE: Boş yere.",
        ),
        "23. Felek Şad Olacak Günün Görmedim": (
            "FELEK ŞAD OLACAK GÜNÜN GÖRMEDİM görmedim) GARİP GÖNLÜM BİR EFKARA DÜŞÜRDÜN EL UZADIP GONCA GÜLÜN DERMEDİM BÜLBÜL GİBİ İNTİZARA DÜŞÜRDÜN (canan düşürdün)\n"
            "BİR ZÜLF-Ü SİYAHIM ELİMDEN ALDIN (cananım aldın) GÜNAHIM NEYİDİ HEY ZALIM N'OLDUN AHIRINDA BENI GURBETE SALDIN AKIL ERMEZ BİR DİYARA DÜŞÜRDÜN (canan düşürdün)\n"
            "AKIL ERMEZ ŞU FELEĞİN İŞİNE (canan işine) DOYULUR MU CÜNBÜŞÜNE CUŞUNA AHİRİNDE AĞU KATTI AŞIMA EYUB'A DERT VERİP YARA DÜŞÜRDÜN (canan düşürdün)",
            "AHİR: Son. ŞAD: Mutlu, sevinçli. EFKAR: Düşünce, sıkıntı. ZÜLF-İ SİYAH: Siyah saçlı. FELEK: Kader, talih, dünya, gökyüzü. EYUB: Hz. Eyüp Peygamber. CÜMBÜŞ: Eğlence. CUŞ: Coşku.",
        ),
        "24. Geldiğiniz Evler Dol'olsun Nurdan": (
            "GELDİĞİNİZ EVLER DOL'OLSUN NURDAN BİZ DE BÖYLE GÖRDÜK ULUDAN PİRDEN YARDIMCIMIZ OLSUN OL ŞAH-I MERDAN Serbest : GELSİN HİZMET EHLİ SEMAH EYLESİN\n"
            "ERENLER ÖNÜNDE UYUYUP YATTIM GÜHER DÜNYASINDA DERYAYA BATTIM KIRKLARIN ÖNÜNDE BİR SEMAH TUTTUM\n"
            "ON İKİ İMAM ŞAH-I MERDAN ÖNÜNDE\n"
            "BEN DE BİLİR İDİM KENDİ HALİMİ SÜKÜR KOKULADIM CENNET GÜLÜNÜ SERDİLER SOFRAYU SUNDUM ELİMİ ON İKİ İMAM ŞAH-I MERDAN ÖNÜNDE\n"
            "SEMAH EYLEYENLER HASLAR HASIDIR SEMAH EYLEMEYEN HAKK'IN NESİDİR ABDAL PİR SULTANIM ER NEFESİDİR GELSİN HİZMET EHLİ SEMAH EYLESİN\n"
            "YA MUHAMMET MUSTAFA\n"
            "YA ALİYEL MURTAZA HASAN HÜSEYİN AŞKINA YARDIM EYLE DÜŞKÜNE ZEYNEL ABİDİN AŞKINA\n"
            "GER DERDİME DERMAN EYLE\n"
            "GEL HAKK'TAN DİLEK DİLE MAHDİ SAHİP ZAMAN GELE DEDEMOĞLU SECDE KILA GER DERDİME DERMAN EYLE",
            "",
        ),
        "25. Geline Bakın Geline": (
            "GELİNE BAKIN GELİNE KINALAR YAKMIŞ ELINE GÖREN MAŞALLAH DESİN NAZAR DEĞMESİN GELİNE\n"
            "TUZ KABINI TUZSUZ KOYAN ANASINI KIZSIZ KOYAN KOCA EVİ ISSIZ KOYAN KIZIM KINAN KUTLU OLSUN\n"
            "BİNER ATIN İYİSİNE\n"
            "GİDER YOLUN KIYISINA\n"
            "SELAM EDİN DAYISINA\n"
            "KIZIM KINAN KUTLU OLSUN\n"
            "KIZ ANASI KIZ ANASI HANİ BUNUN ÖZ ANASI BAK KIZIN GELİN OLUYOR GEL AĞLA KIZIN ANASI",
            "",
        ),
        "26. Gelmiş İken Bu Elleri Gezerim": (
            "(ah) GELMİŞ İKEN BU ELLERİ GEZERİM ÖLÜM İLE AYRILIĞIN ELİNDEN (efendim ey ey) DERTLİ YOK Kİ ŞU DERDİMİ YAZAYIM ÖLÜMÜNEN AYRILIĞIN ELİNDEN (efendim ey ey)\n"
            "(ah) ÖLÜM YOLU ÜSTÜMÜZE UĞRATTI CİĞERİMİ DOĞUZ DOĞUZ DOĞRATTI (efendim ey ey) AYRILIK DA YAŞIN YAŞIN AĞLATTI ÖLÜMÜNEN AYRILIĞIN ELİNDEN (efendim ey ey)",
            "YAŞIN YAŞIN: Gizli gizli, için için, saklı olarak.",
        ),
        "27. Gidersen Göndüreyim": (
            "GİDERSEN GÖNDÜREYİM (eser yel) PABUCUN DÖNDÜREYİM (yar yar) YAR BENİ BİLE GÖTÜR (eser yel) YA KENDİM ÖLDÜREYİM (yar yar)\n"
            "ESER YEL ETTİN BENİ YAR YAR İNCE TEL ETTİN BENİ YAR YAR SEVİP DE ALAMADIM ESER YEL İREZİL ETTİN BENİ YAR YAR\n"
            "GİDİYOM SUVAZ'A BEN (eser yel) DAYANAMAM NAZA BEN (yar yar) YENİ YENİ VURULDUM (eser yel) GERDANI BEYAZA BEN (yar yar)\n"
            "GİDİYOM SÖZ OLMASIN (eser yel) MANGALDA KÖZ OLMASIN (yar yar) SU SERPEYİM YOLUNA (yar yar) FİSTANIN TOZ OLMASIN (eser yel)",
            "SUVAZ: Sivas. KÖZ: Küçük kor parçası. BİLE: Beraber.",
        ),
        "28. Gidiyom Deme Bana": (
            "GİDİYOM DEME BANA (da) GALIR HATIRIM SANA ALT'AYIN ÜÇ GECESİ (de) MİSAFİRİM BEN SANA\n"
            "Bağlantı: HAYDİN ESMERİM HAYDİ DE BAKIŞIN BENİ BAYDI DAL BOYUN BENİ BAYDI İLİN NAZLI YARİNE DE NASIL DİYELİM HAYDİ\n"
            "ERZURUM VAN DOLAŞTI (da) BÜLBÜL DALA DOLAŞTI MURAD ALACAK SIRADA GAHBE FELEK ULAŞTI\n"
            "İNCELDİM HİLAL OLDUM (da) BİLMEDİM NE HAL OLDUM GÜNDÜZ HAYALİN İLE (de) GECE UYKUDAN OLDUM",
            "İLİN: Elin. BAYMAK: Baygınlık vermek. MURAT / MURAD: Dilek, istek, arzu. DAL: Uzun.",
        ),
        "29. Gökyüzünde Bölük Bölük Durnalar": (
            "GÖKYÜZÜNDE BÖLÜK BÖLÜK DURNALAR (leyli leyli durnalar ey) NEREDEDİR MESKENİNİZ ELİNİZ BİR NAME YAZAYIM YARE GÖTÜRÜN (leyli leyli götürün ey) DOST ELİNE UĞRAR M'OLA YOLUNUZ\n"
            "TELLİ DURNAM GÖKYÜZÜNÜN GÜLÜDÜR (leyli leyli gülüdür ey) ESİP KÖNDUCAĞIN BAĞDAT ELİDİR GÖZÜM YAŞI MAHRAMALAR ÇÜRÜDÜR (leyli leyli çürüdür ey) AŞAMAZSAN TELLİ DURNAM DÖN GERİ",
            "NAME: Mektup. MAHRAMA: İşlemeli geniş örtü. TURNA / DURNA: Sadakat, sevgi, umut ve Alevi-Bektaşi inancında kutsal kuş sembolü.",
        ),
        "30. Halay Çekin Düzülsün": (
            "(uf aman ey) HALAY ÇEKİN DÜZÜLSÜN SÜRMELİ GÖZLER SÜZÜLSÜN HALEYE GİRMEYENİN VURUN BOYNUNDAN ÜZÜLSÜN\n"
            "(uf aman ey) İNDİM NANE BİÇMEĞE EĞİLDİM SU İÇMEĞE BAKTIM Kİ YAR GELİYO KANETLENDİM UÇMAYA\n"
            "(uf aman ey) YEMENİSİ ÇATMALI İÇİNE GÜL KATMALI YAR ORADA BEN BURDA NASIL YALUNUZ YATMALI",
            "HALEY: Halay. YALUNUZ: Yalnız. DÜZÜLSÜN: Sıralansın, dizilsin.",
        ),
        "31. Hay Edüben Meydan Harman Başında Duran": (
            "(hey) HAY EDÜBEN MEYDAN HARMAN BAŞINDA DURAN (canan bir duran) AĞLAR AĞASI YANIMDA GEREK BİR ELİYNEN YEDİ (aman) GEYİM NAL GIRAN BÖĞÜN DEMİRCİOĞLU YANIMDA GEREK\n"
            "(hey) PADİŞAH BAKIŞLI (aman) ELİ BARUTLU (canan barutlu)\n"
            "DEMİR ASLAN HUYLU GABLAN SUFATLU\n"
            "CİNTİYA KILIÇLI (aman) GOLU GUVVATLU\n"
            "BÖĞÜN KÖSE KENAN YANIMDA GEREK\n"
            "(hey) KÖROĞLU'YUM ADIM ADIM İRUŞEN ALİ AYVAZ'I GÖRMESEM OLURUM DELİ HEZERAN GALKANLI (aman) ELİ CİDALI (canan cidalı) BÖĞÜN EŞABALI YANIMDA GEREK",
            "HAY EDÜBEN: Hey hay diye bağırarak. HEZARAN: Bambu. CİDA: Mızrak, kargı.",
        ),
        "32. İnce Çayır Biçilmez": (
            "İNCE ÇAYIR BİÇİLMEZ (de) SU BULANIK İÇİLMEZ (de) BANA YARDAN GEÇ DERLER (de) YAR DATLIDIR GEÇİLMEZ (de)\n"
            "ELİF ÜSTÜNDE MİMLER (de) BÜLBÜL GAFESTE İNLER (de) BENİM GALBİMDE SENSİN (de) SENİN GALBİNDE KİMLER (de)\n"
            "SUYA GİDER YORULMAZ (da) SU YOLUNDA DURULMAZ (da) GEL BERABER GEZELİM (de) ANNEN BABAN DARILMAZ (da)",
            "",
        ),
        "33. Kaf U Nun Hitabı İzhar Olmadan": (
            "KAF U NUN HİTABI İZHAR OLMADAN BİZ BU KAİNATIN İBTİDASIYIZ KİMSELER VASIL-I DİDAR OLMADAN BİZ KABE-İ KAVSEYNİN EV EDNASIYIZ\n"
            "YOK İKEN ADEM'LE HAVVA ALEMDE HAK İLE HAK İDİK SIRR-I MÜPHEMDE BİR GECECİK MİHMAN KALDIK MERYEM'DE HAZRETİ İSA'NIN ÖZ BABASIYIZ\n"
            "\"KÜNTÜ KENZ\" SIRRININ OLDUK AGAHI AYN'EL YAKIN BİLDİK CEMALLULLAH'I EY HOCA BİZDEDİR SIRR-I İLAHİ BİZ HACI BEKTAŞ'IN FUKARASIYIZ\n"
            "BİZE \"PEDER\" DEDİ TIFL-I MESİHA \"RABBİ ERNU\" DİYE ÇAĞIRDI MUSA \"LEN TERANİ\" DİYEN İDİK BİZ SANA BİZ TUR-İ SİNA'NIN TECELLASIYIZ ZAHİDA AŞİNAMIZ \"İNNA FETAHNA\" HARABİ KEMTERİ SERSERİ SANMA BİR KILI KIRK YARAN KAMİLİZ AMMA\n"
            "PİR BALIM SULTAN'IN BUDALASIYIZ",
            "AÇIKLAMA: Edip Harabi'ye ait tasavvuf/tekke nefesidir; ilahî âlem ve yaratılış öncesi süreci işler.",
        ),
        "34. Karşıdadır Evleri": (
            "KARŞIDADIR EVLERİ Hele Yandım YAYILIR DEVELERİ Diley Diley Sallan Da Gel\n"
            "OTURMUŞ İNEK SAĞAR Hele Yandım TERLEMİŞ SİNELERİ Diley Diley Sallan Da Gel\n"
            "KÖPRÜDEN GEÇEMİYOM Hele Yandım DÜŞ GÖRDÜM SEÇEMİYOM Diley Diley Sallan Da Gel\n"
            "SEN BENDEN GEÇTİN AMMA Hele Yandım BEN SENDEN GEÇEMİYOM Diley Diley Sallan Da Gel",
            "SİNE: Göğüs. GEÇMEK: Bırakmak, vazgeçmek.",
        ),
        "35. Kız Pınar Başında Testi De Doldurur": (
            "KIZ PINAR BAŞINDA TESTİ DE DOLDURUR TESTİNİN KULPUNA (höngül de höngül höngül höngül de) ŞAHİN KONDURUR KIZ SENİN YAN BAKIŞIN İNSANI ÖLDÜRÜR\n"
            "LENGO LENGO LENGO (HÖNGÜL DE HÖNGÜL HÖNGÜL) DAYANAMIYOM GAYRI\n"
            "GECELERİ YALINIZ YATAMIYORUM GAYRI\n"
            "KIZ PINARIN BAŞINDA HARMANIN MI VAR SIRMANIN TELİNDEN YORGANIN MI VAR BENİ ÖLDÜRMEYE FERMANIN MI VAR",
            "",
        ),
        "36. Kilo Kilo Elmalar": (
            "KİLO KİLO ELMALAR PAZARLARDA SATARLAR AMASYA'NIN GENÇLERİ (ley ley ley leylam) YÜREKLERİ YAKARLAR (HEM OKUR HEM YAZARLAR)\n"
            "BAHÇELERE KAR GELİR KİLO KİLO NAR GELİR AMASYA'NIN GENÇLERİ (ley ley ley leylam) AKŞAM EVE ER GELİR\n"
            "AMASYA'NIN BARDAĞI BİRİ OLMASSA BİR DAĞI MEHMEDİYLE ŞAN DOLU (ley ley ley leylam) (Mehmetciği şanlıdır)\n"
            "CARCURUM ERAT YATAĞI\n"
            "PENCERESİ PERDELİ\n"
            "OLDUM BENDE BİR DELİ\n"
            "YARE KÜSMÜŞ GİDİYOR (ley ley ley leylam) MECNUN OLDUM DÖN GERİ\n"
            "(YARE KÜSÜP GİTMEZLER) (AMASYA'NIN GENÇLERİ)",
            "CARCURUM: 15. Er eğitim tugayının halk arasındaki adı. BARDAK: Çam ağacından yapılan su kabı.",
        ),
        "37. Mail Oldum Hub Cemale Bakmaya": (
            "MAİL OLDUM HUB CEMALE BAKMAYA ŞU DERTLİ SİNEMİ DOĞRAR GİDERİM HASİRET EYLEYİP MİHNET ÇEKMEDEN VARIP DOST ELİNE UĞRAR GİDERİM\n"
            "ÇOK CAHDETTİM YAR HALİMDEN BİLMEDİ NİÇİN ARZUHALİM GABUL OLMADI GUSURUM ÇOK ELDE VADEM DOLMADI OL SEBEPTEN GÜLMEZ AĞLAR GEZERİM",
            "MAİL / MAYİL: İstekli, hevesli, gönlü düşmüş. HUB: Güzel. CEMAL: Yüz güzelliği. MİHNET: Sıkıntı, eziyet. CAHDETMEK: Çabalamak. ARZUHAL: Dilekçe. VADESİ DOLMAK: Eceli gelmek.",
        ),
        "38. Meyrem Suya Gidiyor": (
            "MEYREM SUYA GİDİYOR SAÇLARI GEL GEL EDİYOR\n"
            "GIZ MEYREM MEYREM MEYREM GÖZLERİ YAŞLI MEYREM RASTIKLI KAŞLI MEYREM\n"
            "MEYREM İNEK SAĞIYOR SAÇLARI YERE DEĞİYOR\n"
            "GARŞIDADIR EVLERİ YAYILIR DEVELERİ",
            "",
        ),
        "39. Pencerede Perde": (
            "PENCEREDE PERDE BEN YENİ DÜŞTÜM DERDE BEN YARDAN EVVEL ÖLÜRSEM (Baygın Hamide'm) NASIL YATAM YERDE BEN\n"
            "HAYDİ DE TELLENİVER\n"
            "BİRAZICIK EYLENİVER\n"
            "ASKER OLDUM GİDİYOM (Baygın Hamide'm)\n"
            "KADERİNE SAYIVER\n"
            "EVLERİ GÖRÜNÜYOR\n"
            "GÖNÜLDÜR YERİNİYOR\n"
            "ÇEKİLECEK DERT DEĞİL (Baygın Hamide'm)\n"
            "MEVLAM SABIR VERİYOR\n"
            "KÜP İÇİNDE İREÇEL İYİ GÜN GELİR GEÇER KÖTÜYE MEYİL VERME (Baygın Hamide'm) AH İLE ÖMRÜN GEÇER",
            "DERDE DÜŞMEK: Âşık olmak, kara sevdaya tutulmak. YERİNMEK: Acınmak/pişman olmak. MEYİL VERMEK: Sevmek, gönül vermek. AH: İlenç, beddua.",
        ),
        "40. Pınarın Başına Daş Ben Olayım": (
            "PINARIN BAŞINA DAŞ BEN OLAYIM ALE GÖZ ÜSTÜNE GÁŞ BEN OLAYIM YALINIZ YATANA EŞ BEN OLAYIM ÖYL'OLUR BÖYL'OLUR KÖYLÜ GÜZELİ AL GEYER PUL GEYER AKŞAM UZERI\n"
            "GALENİN ARDINA EKELLER DARI EKELLER BIÇELLER EDELLER KARI YAR İÇİN SAKLARLAR HAYVAYI NARI ÖYL'OLUR BÖYL'OLUR İĞDELİ GELİN İĞDESİN ALDIRMIŞ SEVDALI GELİN\n"
            "HEY GARA MOLLA OKUYALIM YAZALIM SIRRIMIZI SIR BİLMEZE DÜZELİM BU YILLIK DA BÖYLE YARSIZ GEZELİM\n"
            "HEY DALLİKE DALLİKE KIZ DALLİKE DALLİKE\n"
            "DALLİKE DERLER ADIMA DOYAMADIM DADINA DALLİKENİN BABASI ÇAMURA DÜŞMÜŞ ABASI GIZIN GÖNLÜ OLUNCA NE HALT EDER BABASI",
            "",
        ),
        "41. Sabah Oldu Gaynanam Geldi": (
            "SABAH OLDU GAYNANAM GELDİ BU NE HALİN GELİN KIZIM DEDİ KAYNANACIĞIM CİĞERİ KEDİLER YEDİ OĞLUM GELSİN HALLEŞİN DEDİ\n"
            "AH O KEDİYİ TUTU TUTUVERSEM TÜYLERİNİ YOLU YOLU VERSEM SOKAĞA KATI KATIVERSEM\n"
            "ÖĞLEN OLDU GÖRÜMÜM GELDİ NEDİR HALİN YENGE HANIM DEDİ GÖZÜM CİCİM CİĞERİ KEDİLER YEDİ ABİM GELSİN SEN GÖRÜRSÜN DEDİ\n"
            "AKŞAM OLDU KOCAM GELDİ GETİR HANIM CİĞERİ YİYELİM DEDİ EFENDİM CİĞERİ KEDİLER YEDİ TOPLA EŞYALARINI ÇIK DIŞARI DEDİ\n"
            "YATSIYA DA GAYNATAM GELDİ NEDİR HALİN GELİN HANIM DEDİ GAYNATACIM CİĞERİ KEDİLER YEDİ ÇAĞIRIN İMAMI GELSİN DEDİ\n"
            "YATSIDA SONU İMAM GELDİ BU NE HAL GELİN HANIM DEDİ İMAM EFENDİ CİĞERİ KEDİLER YEDİ İKİ GURUŞ ON PARA NİKAHIN DEDİ",
            "HALLEŞMEK: Karşılıklı dertleşmek, anlaşmak. KATMAK: Koymak, bırakmak. GÖRÜM: Görümce. GAYNATA: Kayınpeder.",
        ),
        "42. Sabahtan Uğradım Pir Divanına": (
            "SABAHTAN UĞRADIM PİR DİVANINA PİR DİVANI GÜLDÜR GÜL OTURMUŞ TAHT-I SARAYINA TAHT-I SARAYI GÜLDÜR GÜL\n"
            "BÜLBÜLÜYEM CAN GÜLÜ YAR TATLI TATLI SEVGİLİYEM DALDAKİ BÜLBÜLÜYEM BÜLBÜLÜMÜZ GÜLÜMÜZ EFKARIMIZ PİRİMİZ\n"
            "SUNA BÜLBÜL CAN BÜLBÜL\n"
            "ŞU BÜLBÜL\n"
            "NAŞI BÜLBÜL\n"
            "GALEMLER GAŞI BÜLBÜL SEHER VAKTİ ÖTÜNCE AĞLADIR TAŞI BÜLBÜL YA BÜLBÜL\n"
            "BÜLBÜL BİR GARİP KUŞTUR ÖTÜŞÜYOR NE HOŞTUR BEN BÜLBÜLÜ GINAMAM AYRILIK ÇETİN İŞTİR\n"
            "GÜLDEN TERAZİ YAPTILAR GÜLÜ GÜLNEN DARTTILAR GÜL ALDILAR GÜL SATTILAR ÇARŞI PAZAR GÜLDÜR GÜL",
            "PİR: Yaşlı, tecrübeli/manevi önder. DİVAN: Meclis. TAHT-I SARAY: Sarayının tahtı. EFKAR: Düşünceler, endişe. NAŞ: İşleme, süsleme.",
        ),
        "43. Selam Verdik Kadem Bastık Bu Yere": (
            "(Ah Aman)\n"
            "SELAM VERDİK KADEM BASTIK BU YERE SÖYLE AŞIK BU KAMİLLER YERİDİR KURBAN OLAM YANINDAKİ ŞU PİR'E SÖYLE KARDEŞ BU KAMİLLER YERİDİR\n"
            "YAR YAR NAZENİM\n"
            "YAR YAR GÜZELİM\n"
            "YAR YAR BİREYLEN EYLEN\n"
            "(Ah Aman)\n"
            "CEHTEYLEKİ KAMİLLERE YETESİN METAİNİ KIYMETİYLE SATASIN ERBABININ NASİHATİN TUTASIN SÖYLE KARDEŞ BU KAMİLLER YERİDİR\n"
            "(Ah Aman) OŞMANİ'YİM PİRDEN DOLU İÇERİM DÖRT KİTABIN MANASINI SEÇERİM AĞZIMDAN DİLİMDEN CEVHER SAÇARIM BENDE BİLDİM BU KAMİLLER YERİDİR",
            "",
        ),
        "44. Tek Kapıdan Çıktım Yüzüm Peçeli": (
            "TEK KAPIDAN ÇIKTIM YÜZÜM PEÇELİ AHBAPLAR OTURMUŞ İKİ GEÇELİ (vay vay) HULUSİ'M DE ALNI SIRA PERÇEMLI\n"
            "Bağlantı: NEYLEYİM DÜNYADA DÜNYA MALINI GÖNÜL ARZEDİYOR ESKİ HALİNİ (vay vay)\n"
            "DAĞDAN YUVARLANDI KAYALARIMIZ GAM İLE YOĞRULDU MAYALARIMIZ (vay vay) N'OLA TAŞ DOGURSAYDI ANALARIMIZ\n"
            "MEZARIMI HELVACI'YA EŞSİNLER AL YEŞİLİ ÜZERİME ÖRTSÜNLER (vay vay) GELEN GEÇEN YAZIK OLMUŞ DESİNLER",
            "GEÇELİ: Karşılıklı iki yandan her biri, sıralı. HELVACI: Amasya'ya 7 km uzaklıkta bir yerleşim yeri.",
        ),
        "45. Tokat'ın Mezerliği": (
            "(ah) TOKAT'IN MEZERLİĞİ (de) TOP BİTER ÜZERLİĞİ DÜNYA GÜZELİNE BENZER YARİMİN GÜZELLİĞİ\n"
            "HOPTİNA NİNANAY TONBUL GELİN HOPTİNA NİNANAY ŞU KİMİN YARİ HOPTİNA NİNANAY SEN GEL BERİ\n"
            "(vay) TOKAT'A VARACAĞIM (da) İFADE VERECEĞİM DÜNYA GÜZELLE DOLSA (da) GIZ SENİ ALACAĞIM\n"
            "ARMUDUN DİBİ GUYU (da) UYU SEVDİĞİM UYU\n"
            "ADAM SARHOŞ MU OLUR (da) İÇDİĞİN ÜZÜM SUYU",
            "",
        ),
        "46. Türkiye'miz Şeref Buldu": (
            "TÜRKİYE'MİZ ŞEREF BULDU İNŞALLAH MEYDANI ALDI ANKARA'DAN EMİR GELDİ ÇOK YAŞASIN TÜRK MİLLETİ\n"
            "ATATÜRK'TEN İLHAM OLA TÜRKİYE ŞAD OLUP GÜLE CÜMLE AMİNLERİMİZ BİLE ÇOK YAŞASIN TÜRK MİLLETİ\n"
            "GELDİ ŞEN EYLEDİ BİZİ DİLDE ZİKREDELİM SİZİ İNÖNÜ İSMET ASLAN FEYZİ ÇOK YAŞASIN TÜRK MİLLETİ\n"
            "MERZİFON'DUR ŞİFA YURDU OTURANLAR MERTLER MERDİ DÖRT ALAYDIR BİR KOLORDU ÇOK YAŞASIN TÜRK MİLLETİ\n"
            "AŞIK MUSA MEDHE BAŞLAR ŞEN OLDU CÜMLE GARDAŞLAR HÜR YAŞADI BURDA GENÇLER ÇOK YAŞASIN TÜRK MİLLETİ",
            "İNÖNÜ İSMET: İsmet İnönü. ASLAN FEYZİ: Fevzi Çakmak.",
        ),
        "47. Yazı Yazdım Sokuya": (
            "YAZI YAZDIM SOKUYA GELEN GİDEN OKUYA ERGEN GEZEN GÜZELLER HALI KİLİM DOKUYA\n"
            "HEY KÜŞTAHLI KÜŞTAHLI OYNAMAYA İŞTAHLI\n"
            "BAHÇANIZDA GÜL VAR MI GÜL DİBİNDE YOL VAR MI BEN SİZE GELECEĞİM EVİNİZDE YER VAR MI\n"
            "ELİNDE BEYAZ MENDİL GALDIR GOLLARIN GALDIR YAR YANINA GELİNCE SAR BOYNUNA DOLANDIR",
            "SOKU: Taş dibek. ERGEN: Olgun, yetişmiş.",
        ),
        "48. Yüce Dağ Başında Koyun Güderken": (
            "YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN SALINI SALINI SUYA GİDERKEN BÜLBÜL GÜL DALINDA SUAL EDERKEN BİR DİLEK DİLEDİM YAR SENİN İÇİN\n"
            "AŞAĞIDAN GELİR YAVRUNUN GÖÇÜ GENE NERDEN GELİN CANIMIN İÇİ KOYNUMDA SAKLADIM VERDİĞİN SAÇI DÜŞÜRDÜN DİLLERE SEVDİĞİM BENİ\n"
            "PERVANE:\n"
            "YARİN EFKARINDAN YARİN GAMINDAN BANA BİR ACAYİP HAL OLDU BUGÜN BENİM BİR DERDİMİ BİNE GETİRDİN YANDI CİĞERCİĞİM KÜL OLDU BUGÜN\n"
            "DURNAMIN KANADI BİR KARIŞ TELDEN ÇEKERİM AYRILIK NE GELİR ELDEN GARİP BÜLBÜL GİBİ AYRILDIM YARDAN BÜLBÜLÜM GÜLMEDEN DUR OLDU BUGÜN",
            "DUR OLMAK: Uzakta kalmak, ayrılmak. TURNA / DURNA: Sadakat, sevgi, umut ve Alevi-Bektaşi inancında kutsal kuş sembolü.",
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


def classify_word_amasya(
    word: str,
    codebook: Dict[str, AmasyaThemeRule],
) -> Tuple[str, str, List[str]]:
    norm = normalize_tr_word(word)
    if len(norm) < 2 or norm in NON_THEMATIC_WORDS_TR:
        return "Tema Dışı (Ünlem / İşlevsel)", "Kural: Kısa sözcük, ünlem veya işlevsel sözcük", []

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
        return "Kodlanmamış (Amasya Aday Sözcük)", "Amasya sözlüğünde doğrudan eşleşme yok; araştırmacı kararı gerekir.", []

    primary = matched_themes[0]
    reason = f"Amasya kök eşleşmesi ({', '.join(matched_stems)}) -> {primary}"
    if len(matched_themes) > 1:
        reason += f" | Diğer aday temalar: {', '.join(matched_themes[1:])}"
    return primary, reason, notes


def extract_words_with_context(lyrics_text: str) -> List[Tuple[int, int, str, str]]:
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

    candidates = list(full_library.values()) if search_all_library else makam_profile.patterns

    best_pat: Optional[TetrachordPentachordDef] = None
    best_score = -1.0
    best_note = ""

    for pat in candidates:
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
            "Dörtlü/beşli sınırına ulaşmayan dar aralık; pencere genişletilebilir.",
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
    codebook: Dict[str, AmasyaThemeRule],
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
        suggested_theme, rule_reason, word_notes = classify_word_amasya(word_str, codebook)
        for m_note in word_notes:
            msg = f"Satır {line_no} ('{word_str}'): {m_note}"
            if msg not in mazmun_warnings:
                mazmun_warnings.append(msg)

        key = f"{word_order}:{normalize_tr_word(word_str)}"
        approved_theme = approved_map.get(key, suggested_theme)
        verification_status = (
            "Amasya Kuralı Korundu" if approved_theme == suggested_theme else "Araştırmacı Bağlamsal Doğrulaması"
        )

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
                "Doğrulama": verification_status,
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
        (76, "Mi5", 0.0, 1.0, 1.5, "Amasya'nın"),
        (74, "Re5", 1.0, 1.0, 1.0, "dağları"),
        (72, "Do5", 2.0, 1.0, 1.2, "üzümlüdür"),
        (71, "Si4", 3.0, 1.0, 1.0, "bağları"),
        (76, "Mi5", 4.0, 1.5, 1.5, "gönül"),
        (77, "Fa5", 5.5, 0.5, 1.0, "güzele"),
        (76, "Mi5", 6.0, 1.0, 1.3, "bağlı"),
        (74, "Re5", 7.0, 1.0, 1.0, "kızlar"),
        (72, "Do5", 8.0, 1.0, 1.2, "bindallı"),
        (71, "Si4", 9.0, 1.0, 1.0, "ilvanlı"),
        (69, "La4", 10.0, 2.0, 1.6, "Amasya"),
    ]
    return [NoteEvent(m, name, onset, dur, beat, lyr) for m, name, onset, dur, beat, lyr in raw]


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


st.title("🎵 TürküAnaliz — 48 Amasya Türküsü, Makam Dörtlü/Beşli ve Tematik Kontur")
st.caption("Amasya yöresi TRT repertuvarındaki 48 türküye dayalı tematik kodlama + seçilen makama göre dörtlü/beşli ve ezgisel kontur analizi.")

full_library = build_dortlu_besli_library()
catalog = build_makam_catalog()
corpus_48 = build_amasya_corpus_48()

if "amasya_codebook" not in st.session_state:
    st.session_state.amasya_codebook = build_amasya_codebook()
if "approved_themes" not in st.session_state:
    st.session_state.approved_themes = {}
if "selected_corpus_title" not in st.session_state:
    st.session_state.selected_corpus_title = "03. Amasya'nın Dağları"
if "lyrics_text" not in st.session_state:
    st.session_state.lyrics_text = corpus_48["03. Amasya'nın Dağları"][0]

theme_options = (
    list(st.session_state.amasya_codebook.keys())
    + ["Kodlanmamış (Amasya Aday Sözcük)", "Tema Dışı (Ünlem / İşlevsel)", "Diğer"]
)

with st.sidebar:
    st.header("1. Makam ve Nota Ayarları")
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
    st.header("2. Amasya Sözlüğü Kök Düzenleyici")
    edit_theme = st.selectbox("Tema Seçin", list(st.session_state.amasya_codebook.keys()))
    current_stems_str = ", ".join(st.session_state.amasya_codebook[edit_theme].stems)
    new_stems_str = st.text_area(
        "Amasya Kök / Gövde Sözcükler",
        value=current_stems_str,
        height=100,
        key=f"amasya_stems_{edit_theme}",
    )
    if st.button("Amasya Temasını Güncelle", use_container_width=True):
        st.session_state.amasya_codebook[edit_theme].stems = [
            s.strip() for s in new_stems_str.split(",") if s.strip()
        ]
        st.success(f"{edit_theme} kök listesi güncellendi.")

try:
    source_label = "Yerleşik Örnek Ezgi (Amasya Excerpt)"
    if uploaded_file is not None:
        notes, xml_title = parse_musicxml_bytes(uploaded_file.getvalue())
        source_label = f"Yüklenen Dosya: {uploaded_file.name}" + (f" — {xml_title}" if xml_title else "")
    else:
        notes = sample_melody()

    enriched = enrich_notes(notes)
    active_profile = catalog[selected_makam_name]

    st.info(
        f"**Yöre Korpusu:** Amasya (48 Türkü) | **Seçilen Makam:** **{active_profile.name}** "
        f"({active_profile.default_tonic_name}) | **Aktif Kaynak:** {source_label}"
    )

    with st.expander("📚 Amasya Korpus Kodlama Kitabı (48 Türkü — Tanım, Dahil/Hariç Ölçütleri ve Kökler)", expanded=False):
        cb_rows = [
            {
                "Tema": r.theme_name,
                "Korpus Dayanağı": r.corpus_basis,
                "Kuramsal Tanım": r.definition,
                "Dahil Etme Ölçütü": r.inclusion_rule,
                "Hariç Tutma Ölçütü": r.exclusion_rule,
                "Kökler": ", ".join(r.stems),
            }
            for r in st.session_state.amasya_codebook.values()
        ]
        st.dataframe(cb_rows, use_container_width=True, hide_index=True)

    with st.expander(f"🎼 {active_profile.name} Makamı — Kullanılan Dörtlü ve Beşli Kalıplar", expanded=False):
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
    st.subheader("1. Amasya Güfte Metni (48 Türkü) ve Bağlamlı Tematik Doğrulama")

    corpus_titles = list(corpus_48.keys())
    picked_corpus_title = st.selectbox(
        "48 Amasya Türküsü Arasından Seçin",
        options=corpus_titles,
        index=corpus_titles.index(st.session_state.selected_corpus_title)
        if st.session_state.selected_corpus_title in corpus_titles
        else 2,
    )
    if st.button("Seçili Türkünün Güftesini Yükle", use_container_width=False):
        st.session_state.selected_corpus_title = picked_corpus_title
        st.session_state.lyrics_text = corpus_48[picked_corpus_title][0]
        st.session_state.approved_themes = {}
        st.rerun()

    corpus_note = corpus_48.get(picked_corpus_title, ("", ""))[1]
    if corpus_note:
        st.caption(f"📝 **Kaynak / Sözlük / Öykü Notu:** {corpus_note}")

    lyrics_input = st.text_area(
        "Türkü Güftesi (Doğrudan analiz edilecek mısralar)",
        value=st.session_state.lyrics_text,
        height=140,
    )
    st.session_state.lyrics_text = lyrics_input

    words_ctx = extract_words_with_context(lyrics_input)

    col_a, col_b = st.columns([1, 2])
    if col_a.button("Amasya Kural Önerilerini Onayla", use_container_width=True):
        for w_order, _, w_str, _ in words_ctx:
            sugg_t, _, _ = classify_word_amasya(w_str, st.session_state.amasya_codebook)
            key = f"{w_order}:{normalize_tr_word(w_str)}"
            st.session_state.approved_themes[key] = sugg_t
            st.session_state[f"am_sel_{w_order}_{normalize_tr_word(w_str)}"] = sugg_t
        st.rerun()

    only_thematic = col_b.checkbox(
        "Tablo ve grafiklerde yalnızca kodlanmış temaları göster (Tema Dışı ve Kodlanmamış hariç)",
        value=False,
    )

    if words_ctx:
        grid_cols = st.columns(3)
        for idx, (w_order, line_no, w_str, line_ctx) in enumerate(words_ctx):
            sugg_t, rule_reason, _ = classify_word_amasya(w_str, st.session_state.amasya_codebook)
            key = f"{w_order}:{normalize_tr_word(w_str)}"
            w_key = f"am_sel_{w_order}_{normalize_tr_word(w_str)}"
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
        codebook=st.session_state.amasya_codebook,
        approved_map=st.session_state.approved_themes,
        window_mode=window_mode,
        search_all_library=search_all_library,
    )

    if mazmun_warnings:
        st.markdown("**Amasya Korpusu Çok Anlamlılık / Mazmun Bağlam Notları:**")
        for mw in mazmun_warnings:
            st.caption(f"• {mw}")

    st.divider()
    st.subheader(f"2. Ezgisel Kontur ve {active_profile.name} Dörtlü / Beşli Tespiti")

    if not df_contour.empty:
        view_df = df_contour.copy()
        if only_thematic:
            excluded = {"Tema Dışı (Ünlem / İşlevsel)", "Kodlanmamış (Amasya Aday Sözcük)"}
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

            with st.expander("Kodlama Gerekçesi, Dize Bağlamı ve Dörtlü/Beşli Analiz Notları"):
                st.dataframe(
                    view_df[
                        [
                            "Kelime",
                            "Dize Bağlamı",
                            "Onaylanan Tema",
                            "Kodlama Kuralı",
                            "Doğrulama",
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
                st.markdown("**Amasya Temalarına Göre Ortalama MIDI ve Kalıp Uyumu (%)**")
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
                label="Amasya Analiz Tablosunu CSV Olarak İndir",
                data=view_df.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"amasya_48_turku_analiz_{active_profile.name.lower()}.csv",
                mime="text/csv",
            )

        with st.expander("📄 Makale / Tez İçin Yöntem Taslağı (Amasya Yöresi 48 Türkü)"):
            manual_cnt = int((df_contour["Doğrulama"] != "Amasya Kuralı Korundu").sum())
            method_txt = (
                f"Çalışmanın tematik sözlüğü ve kodlama kitabı, Amasya yöresi TRT repertuvarındaki 48 türküden "
                f"türetilen altı tematik kategoriye (Sevgi, Naz ve Kavuşma; Ayrılık, Gurbet ve Hasret; Doğa, Mevsim ve Mekân; "
                f"Tasavvuf, İnanç ve Öğüt; Coğrafya, Yerleşim ve Tarih; Gelenek, Töre ve Yaşam) göre yapılandırılmıştır. "
                f"Ünlem, bağlantı ve işlevsel sözcükler ayrıştırıldıktan sonra sözcükler dize bağlamı ve mazmun notlarıyla "
                f"araştırmacı doğrulamasından geçirilmiş (toplam {len(df_contour)} sözcük, {manual_cnt} araştırmacı müdahalesi); "
                f"seçilen {active_profile.name} makamı çerçevesinde ({window_mode.lower()}) ezgisel kontur ve dörtlü/beşli kalıp "
                f"eşleşmeleri birlikte analiz edilmiştir."
            )
            st.code(method_txt, language=None)
    else:
        st.info("Analiz edilecek en az iki harfli bir sözcük girin.")

except Exception as exc:
    st.error("Analiz sırasında bir hata oluştu:")
    st.exception(exc)
