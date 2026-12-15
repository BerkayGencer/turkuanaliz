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
            "YEMENİMİN YEŞİLİ BEN BULAMAM EŞİNİ EY AYRILAN KAVUŞMAZ MI S
