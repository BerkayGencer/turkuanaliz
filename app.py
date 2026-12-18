from __future__ import annotations

import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — 48 Amasya Türküsü (Gömülü Külliyat)",
    page_icon="🎵",
    layout="wide",
)

STEP_TO_SEMITONE: Dict[str, int] = {
    "C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11
}
NOTE_NAMES_TR: List[str] = [
    "Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"
]
STOPWORDS_TR = {
    "ve", "ile", "de", "da", "ki", "bir", "bu", "şu", "o", "ben", "sen", "biz", "siz",
    "için", "gibi", "kadar", "diye", "ama", "hem", "ya", "ey", "ah", "aman", "of", "uf",
    "var", "yok", "olan", "oldu", "olur", "dedi", "bana", "sana", "mi", "mı", "mu", "mü",
}
MAKAM_LISTESI = [
    "Uşşak", "Hüseyni", "Beyati", "Hicaz", "Rast", "Kürdi",
    "Buselik", "Segâh", "Hüzzam", "Saba", "Nihavend", "Nikriz", "Çargâh",
]

EMBEDDED_CORPUS_48: List[Tuple[int, str, str, str]] = [
    (1, "ADEM HAVVA'YI YARATTI", "ADEM HAVVA'YI YARATTI ADEM HAVVA'YA EL UZATTI HAK TEALADAN NIDA ERDI\nHAVVA ANAYI GELİN ETTİLER CENETTE DÜĞÜN ETTİLER\nÜÇ MELEK ORTAYA ÇIKARTTILAR YAKUT MÜCEVHER TAKTILAR YÜZÜNÜN NİKABINI AÇTILAR\nELİNE GINA YAKTILAR GÖZÜNE SÜRME ÇEKTİLER YANAĞINA KEKÜLLER KESTİLER\nİNCİ TAKDILAR BOYNUNA VERDILER ADEM ATANIN KOYNUNA DÜNYA GELMEDİ AYNINA", ""),
    (2, "ALLAH ALLAH DEDİK ATA BİNDİRDİK", "ALLAH ALLAH DEDİK ATA BİNDİRDİK HAYIR DUAYLA YOLA GÖNDERDİK N'ETTİN KIZILIRMAK ALLI GELİNİ ZİLHA GELİNİ", "ZİLHA: Zeliha | MARTİN: Tüfek"),
    (3, "AMASYA'NIN DAĞLARI", "AMASYA'NIN DAĞLARI ÜZÜMLÜDÜR BAĞLARI HAYDİ CİMDALLI KIZLAR GİYER BİNDALLI GÖNÜL GÜZELE BAĞLI", "İLVANLI: Gösterişli"),
    (4, "AMASYALI ZİLELİ PINARLARI LÜLELİ", "AMASYALI ZİLELİ PINARLARI LÜLELİ PINARA BİR KIZ GELMİŞ ELİ KOLU KINALI YAR ELMA ARMUT ÜZÜM", ""),
    (5, "BAHÇEYE GETİRDİ BİR CANAN BİZİ", "BAHÇEYE GETİRDİ BİR CANAN BİZİ GÜLLERİ SERHOŞ SELVİNİN DALLARI YAREN DOST", "CANAN: Sevgili"),
    (6, "BANA CEVREYLEYİP GEYİP DOKUNMA", "BANA CEVREYLEYİP GEYİP DOKUNMA GÜL YERİNE DİKENLERİ SOKUNMA GONCA GÜLLER SU İÇME", "CEVREYLEMEK: Sıkıntıya sokmak"),
    (7, "BEN BİR ÇAKI BIÇAĞIM", "BEN BİR ÇAKI BIÇAĞIM SEVDAN BİR YEŞİL İPEK ELMA ATTIM NAR GELDİ DAR SOKAKTAN YAR GELDİ", ""),
    (8, "BEN DE ÇIKTIM FODULLU'NUN ÜSTÜNE", "BEN DE ÇIKTIM FODULLU'NUN ÜSTÜNE PUNAR ÜSTÜNE SU GÖNDER YAYLALARA GÖÇERİM", "MEHEL: Yer"),
    (9, "BUGÜN BENİM EFKARIM VAR ZARIM VAR", "BUGÜN BENİM EFKARIM VAR ZARIM VAR CANANI ELDEN ALDIRDIM DUMANLI DAĞLAR GÜZ AYLARI", "Muammer Badem öyküsü"),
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


@dataclass(frozen=True)
class SongRecord:
    sira: int
    eser_adi: str
    lyrics: str
    corpus_note: str = ""


@dataclass(frozen=True)
class ThemeSpec:
    tema: str
    cerceve: str
    kokler: Tuple[str, ...]


@dataclass(frozen=True)
class CinsSpec:
    ad: str
    tur: str
    aeu_formul: str
    adimlar_12tet: Tuple[int, ...]
    genislik_yarim_ton: int


@dataclass
class XmlNote:
    sira: int
    midi: float
    nota_adi: str
    onset: float
    duration: float
    lyric_raw: str
    lyric_norm: str
    alter: float
    cents: float


@dataclass
class XmlParseResult:
    dosya_adi: str
    baslik: Optional[str]
    notalar: List[XmlNote] = field(default_factory=list)
    komali_nota_sayisi: int = 0
    donanim_alterleri: List[str] = field(default_factory=list)


def tr_lower(text: str) -> str:
    return (text or "").replace("İ", "i").replace("I", "ı").lower()


def fold_tr_ascii(text: str) -> str:
    low = tr_lower(text)
    folded = unicodedata.normalize("NFKD", low)
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return folded.replace("ğ", "g").replace("ü", "u").replace("ş", "s").replace("ı", "i").replace("ö", "o").replace("ç", "c")


def normalize_token(token: str) -> str:
    return re.sub(r"[^\wçğıöşüâîû'\-]", "", tr_lower(token)).strip("'-")


def default_themes() -> List[ThemeSpec]:
    return [
        ThemeSpec("Aşk, Ayrılık ve Hasret", "Lirik Halk Şiiri", ("sevda", "yar", "hasret", "ayrilik", "gurbet", "agla", "gonul", "canan", "efkar", "zar", "mecnun", "dert", "naz", "goz", "dost")),
        ThemeSpec("Tören, Kına ve Bellek", "İşlevsel Halkbilimi", ("kina", "gina", "dugun", "gelin", "agit", "semah", "halay", "haley", "nikah", "melek", "bindalli")),
        ThemeSpec("Doğa, Mekân ve Yöre", "Yerel Coğrafya Göstergebilimi", ("dag", "irmak", "kizilirmak", "bahce", "pinar", "punar", "yayla", "selvi", "cinar", "sogut", "gul", "lale", "amasya", "zile", "merzifon", "fodullu", "tokat", "suvaz", "helvaci", "cakallar", "bulbul", "durna", "cayir")),
        ThemeSpec("Dinî, Tasavvufi ve Öğüt", "Tekke/Alevi-Bektaşi Geleneği", ("hak", "allah", "nida", "adem", "havva", "mevla", "dua", "sabir", "nasihat", "arif", "pir", "eren", "imam", "cennet", "iman", "eyub", "musa", "isa", "kamil", "felek")),
        ThemeSpec("Mizah, Gündelik ve Tarih", "Gündelik Hayat & Taşlama", ("bulgur", "komur", "elma", "armut", "uzum", "nar", "kaynana", "gaynana", "koca", "asker", "ataturk", "turkiye", "soku", "hali", "kilim", "testi", "degirmen", "sac", "dudak")),
    ]


def default_cins_library() -> List[CinsSpec]:
    return [
        CinsSpec("Çargâh Dörtlüsü", "Dörtlü", "T - T - B", (2, 2, 1), 5),
        CinsSpec("Buselik Dörtlüsü", "Dörtlü", "T - B - T", (2, 1, 2), 5),
        CinsSpec("Kürdî Dörtlüsü", "Dörtlü", "B - T - T", (1, 2, 2), 5),
        CinsSpec("Rast Dörtlüsü", "Dörtlü", "T - K - S", (2, 2, 1), 5),
        CinsSpec("Uşşak Dörtlüsü", "Dörtlü", "K - S - T", (2, 1, 2), 5),
        CinsSpec("Hicaz Dörtlüsü", "Dörtlü", "S - A - B", (1, 3, 1), 5),
        CinsSpec("Saba Dörtlüsü", "Dörtlü", "K - S - B", (2, 1, 1), 4),
        CinsSpec("Segâh Dörtlüsü", "Dörtlü", "S - T - K", (1, 2, 2), 5),
        CinsSpec("Çargâh Beşlisi", "Beşli", "T - T - B - T", (2, 2, 1, 2), 7),
        CinsSpec("Buselik Beşlisi", "Beşli", "T - B - T - T", (2, 1, 2, 2), 7),
        CinsSpec("Kürdî Beşlisi", "Beşli", "B - T - T - T", (1, 2, 2, 2), 7),
        CinsSpec("Rast Beşlisi", "Beşli", "T - K - S - T", (2, 2, 1, 2), 7),
        CinsSpec("Hüseyni Beşlisi", "Beşli", "K - S - T - T", (2, 1, 2, 2), 7),
        CinsSpec("Hicaz Beşlisi", "Beşli", "S - A - B - T", (1, 3, 1, 2), 7),
        CinsSpec("Muhayyer Beşlisi", "Beşli", "K - S - T - T", (2, 1, 2, 2), 7),
        CinsSpec("Segâh Beşlisi", "Beşli", "S - T - K - T", (1, 2, 2, 2), 7),
    ]


def load_corpus_songs() -> Tuple[List[SongRecord], str]:
    json_path = Path(__file__).with_name("corpus_48.json")
    if json_path.exists():
        raw = json.loads(json_path.read_text(encoding="utf-8"))
        songs = [
            SongRecord(
                sira=int(item["sira"]),
                eser_adi=str(item["eser_adi"]),
                lyrics=str(item.get("lyrics", "")),
                corpus_note=str(item.get("corpus_note", "")),
            )
            for item in raw
        ]
        return songs, f"Harici corpus_48.json ({len(songs)} eser)"

    songs = [
        SongRecord(sira=s, eser_adi=ad, lyrics=lyr, corpus_note=not_metni)
        for s, ad, lyr, not_metni in EMBEDDED_CORPUS_48
    ]
    return songs, f"Gömülü 48'lik külliyat ({len(songs)} eser)"


def parse_musicxml(file_name: str, xml_bytes: bytes) -> XmlParseResult:
    root = ET.fromstring(xml_bytes)
    title_el = root.find(".//work/work-title")
    title = title_el.text.strip() if (title_el is not None and title_el.text) else None
    part = root.find(".//part")
    if part is None:
        raise ValueError("MusicXML içinde <part> bulunamadı.")

    notes: List[XmlNote] = []
    key_alters: List[str] = []
    onset = 0.0
    divisions = 1.0
    coma_count = 0
    idx = 1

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

        for child in list(measure):
            if child.tag != "note":
                continue
            dur_el = child.find("duration")
            q_dur = max(0.05, float(dur_el.text.strip()) / divisions) if (dur_el is not None and dur_el.text) else 1.0
            if child.find("rest") is not None:
                onset += q_dur
                continue
            pitch = child.find("pitch")
            if pitch is None:
                onset += q_dur
                continue
            st_el, oc_el, al_el = pitch.find("step"), pitch.find("octave"), pitch.find("alter")
            if st_el is None or oc_el is None or not st_el.text or not oc_el.text:
                onset += q_dur
                continue
            step = st_el.text.strip().upper()
            octv = int(oc_el.text.strip())
            alter = float(al_el.text.strip()) if (al_el is not None and al_el.text) else 0.0
            if abs(alter % 1.0) > 1e-3:
                coma_count += 1
            midi_val = (octv + 1) * 12 + STEP_TO_SEMITONE.get(step, 0) + alter
            lyric_raw = " ".join(
                tx.text.strip()
                for ly in child.findall("lyric")
                for tx in [ly.find("text")]
                if tx is not None and tx.text and tx.text.strip()
            )
            m_int = int(round(midi_val))
            nota_adi = f"{NOTE_NAMES_TR[m_int % 12]}{(m_int // 12) - 1}"
            notes.append(
                XmlNote(
                    sira=idx,
                    midi=midi_val,
                    nota_adi=nota_adi,
                    onset=round(onset, 3),
                    duration=round(q_dur, 3),
                    lyric_raw=lyric_raw,
                    lyric_norm=fold_tr_ascii(lyric_raw),
                    alter=alter,
                    cents=round(alter * 100.0, 1),
                )
            )
            idx += 1
            onset += q_dur

    return XmlParseResult(
        dosya_adi=file_name,
        baslik=title,
        notalar=notes,
        komali_nota_sayisi=coma_count,
        donanim_alterleri=key_alters,
    )


def _match_cins_from_notes(notes: List[XmlNote], cins_lib: List[CinsSpec]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    if len(notes) < 2:
        return None, None, None
    midis = [int(round(n.midi)) for n in notes]
    span = max(midis) - min(midis)
    steps = [abs(midis[i] - midis[i - 1]) for i in range(1, len(midis)) if abs(midis[i] - midis[i - 1]) > 0]
    has_coma = any(abs(n.alter % 1.0) > 1e-3 for n in notes)
    mode_tag = "12-TET yaklaşık (koma var)" if has_coma else "12-TET yaklaşık"

    best_spec: Optional[CinsSpec] = None
    best_score = -1.0
    for spec in cins_lib:
        span_fit = max(0.0, 1.0 - abs(span - spec.genislik_yarim_ton) / 4.0)
        step_fit = (sum(1 for s in steps if s in spec.adimlar_12tet) / len(steps)) if steps else 0.0
        score = 0.55 * span_fit + 0.45 * step_fit
        if score > best_score:
            best_score = score
            best_spec = spec

    if best_spec is None or best_score < 0.45:
        return None, None, None
    return best_spec.ad, f"{best_spec.tur} ({best_spec.aeu_formul})", f"{mode_tag}, uyum={int(round(best_score * 100))}%"


def run_clean_analysis(
    selected_songs: List[SongRecord],
    assigned_makams: List[str],
    themes: List[ThemeSpec],
    cins_lib: List[CinsSpec],
    xml_result: Optional[XmlParseResult],
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    records: List[Dict[str, object]] = []
    audit_rows: List[Dict[str, object]] = []
    assigned_str = ", ".join(assigned_makams) if assigned_makams else "Atanmadı"
    xml_notes = xml_result.notalar if xml_result else []

    for seq_no, song in enumerate(selected_songs, start=1):
        lines = [ln.strip() for ln in (song.lyrics or "").splitlines() if ln.strip()]
        all_tokens: List[str] = []
        matched_any: List[str] = []

        for theme in themes:
            matched_tokens: List[str] = []
            matched_stems: List[str] = []
            evidence_lines: List[str] = []
            line_positions: List[float] = []

            for l_idx, line in enumerate(lines, start=1):
                tokens = [t for t in (normalize_token(tok) for tok in line.split()) if t and t not in STOPWORDS_TR]
                if seq_no == 1 and theme == themes[0]:
                    all_tokens.extend(tokens)
                hits_pairs = [
                    (t, stem)
                    for t in tokens
                    for stem in theme.kokler
                    if stem in fold_tr_ascii(t)
                ]
                if hits_pairs:
                    matched_tokens.extend(t for t, _ in hits_pairs)
                    matched_stems.extend(s for _, s in hits_pairs)
                    evidence_lines.append(f"[{l_idx}] {line}")
                    line_positions.append(float(l_idx))

            if not matched_tokens:
                continue

            matched_any.extend(matched_tokens)
            aligned_notes: List[XmlNote] = []
            if xml_notes:
                folded_hits = {fold_tr_ascii(t) for t in matched_tokens}
                aligned_notes = [
                    n for n in xml_notes
                    if n.lyric_norm and any(fh in n.lyric_norm or n.lyric_norm in fh for fh in folded_hits)
                ]

            if aligned_notes:
                midi_ort: Optional[float] = round(float(np.mean([n.midi for n in aligned_notes])), 2)
                cins_ad, cins_detay, cins_not = _match_cins_from_notes(aligned_notes, cins_lib)
                nota_durumu = f"XML hizalı ({len(aligned_notes)} nota)"
                makam_durumu = assigned_str if assigned_makams else "XML var, makam atanmadı"
            else:
                midi_ort = None
                cins_ad = None
                cins_detay = None
                cins_not = "XML yok veya söz hizalanmadı; cins üretilmedi"
                nota_durumu = "Nota verisi yok"
                makam_durumu = "Makam üretilmedi (XML yok)"

            records.append({
                "dizi_no": seq_no,
                "turku_no": song.sira,
                "eser_adi": song.eser_adi,
                "tema": theme.tema,
                "tetiklenen_kokler": ", ".join(sorted(set(matched_stems))),
                "eslesen_kelimeler": ", ".join(sorted(set(matched_tokens))),
                "kelime_gecis_n": len(matched_tokens),
                "dize_sira_ort": round(float(np.mean(line_positions)), 2),
                "midi_ort": midi_ort,
                "nota_durumu": nota_durumu,
                "atanan_makam": assigned_str,
                "makam_durumu": makam_durumu,
                "cins_adi": cins_ad or "—",
                "cins_turu": cins_detay or "—",
                "analiz_notu": cins_not,
                "kanit_dizeleri": " || ".join(evidence_lines),
            })

        song_tokens = [
            t for ln in lines
            for t in (normalize_token(tok) for tok in ln.split())
            if t and t not in STOPWORDS_TR
        ]
        audit_rows.append({
            "dizi_no": seq_no,
            "turku_no": song.sira,
            "eser_adi": song.eser_adi,
            "toplam_sozcuk": len(song_tokens),
            "eslesen_adet": len(matched_any),
            "ornek_sozcukler": ", ".join(sorted(set(song_tokens))[:14]),
        })

    return pd.DataFrame(records), pd.DataFrame(audit_rows)


def main() -> None:
    st.title("🎵 TürküAnaliz — 48 Amasya Türküsü (Tek Dosya)")

    songs, corpus_source = load_corpus_songs()
    st.caption(f"Külliyat kaynağı: **{corpus_source}** | `corpus_note` analizden izole.")

    label_to_song = {f"{s.sira}. {s.eser_adi}": s for s in songs}
    labels = list(label_to_song.keys())

    with st.sidebar:
        selected_labels = st.multiselect("Türkü Seç (Çoklu)", labels, default=labels[:5])
        assigned_makams = st.multiselect("Makam Ata (Çoklu)", MAKAM_LISTESI, default=["Uşşak"])
        xml_file = st.file_uploader("MusicXML Yükle (.xml / .musicxml)", type=["xml", "musicxml"])

    if not selected_labels:
        st.info("Analiz için sol menüden en az bir türkü seçin.")
        return

    xml_result: Optional[XmlParseResult] = None
    if xml_file is not None:
        try:
            xml_result = parse_musicxml(xml_file.name, xml_file.getvalue())
            st.success(
                f"XML okundu: **{xml_result.dosya_adi}** | Nota: {len(xml_result.notalar)} | "
                f"Komalı nota: {xml_result.komali_nota_sayisi}"
            )
        except Exception as exc:
            st.error(f"MusicXML ayrıştırılamadı: {exc}")
            xml_result = None

    selected_songs = [label_to_song[lbl] for lbl in selected_labels]
    themes = default_themes()
    cins_lib = default_cins_library()
    df, audit_df = run_clean_analysis(selected_songs, assigned_makams, themes, cins_lib, xml_result)

    with st.expander("Sözcük Tespit Tanısı (Seçili Türkülerde Ham Sözcükler)", expanded=False):
        st.dataframe(audit_df, use_container_width=True, hide_index=True)

    if df.empty:
        st.info("Seçili türkülerde tanımlı tema kökleriyle eşleşen satır bulunmadı.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)

        st.markdown("### Tema Bazlı Özet (Ayrı Sütunlar)")
        for t_spec in themes:
            sub = df[df["tema"] == t_spec.tema]
            if sub.empty:
                continue
            st.subheader(t_spec.tema)
            c1, c2 = st.columns(2)
            with c1:
                fig, ax = plt.subplots(figsize=(6, 2.8))
                ax.bar(sub["eser_adi"], sub["kelime_gecis_n"], color="#1d4ed8")
                ax.set_ylabel("Kelime Geçişi (n)")
                ax.set_title("Güfte Eşleşme Sayısı")
                plt.xticks(rotation=25, ha="right")
                plt.tight_layout()
                st.pyplot(fig, clear_figure=True)
            with c2:
                xml_sub = sub.dropna(subset=["midi_ort"])
                if not xml_sub.empty:
                    fig2, ax2 = plt.subplots(figsize=(6, 2.8))
                    ax2.bar(xml_sub["eser_adi"], xml_sub["midi_ort"], color="#0f766e")
                    ax2.set_ylabel("MIDI Ortalaması")
                    ax2.set_title("XML Hizalı Perde Ortalaması")
                    plt.xticks(rotation=25, ha="right")
                    plt.tight_layout()
                    st.pyplot(fig2, clear_figure=True)
                else:
                    st.caption("XML hizalı nota yok; MIDI grafiği çizilmedi.")
            st.dataframe(sub, use_container_width=True, hide_index=True)

    with st.expander("Kaynak Notları (corpus_note — Analiz Dışı)"):
        for s in selected_songs:
            st.markdown(f"**{s.sira}. {s.eser_adi}:** {s.corpus_note or '(Not yok)'}")


if __name__ == "__main__":
    main()
