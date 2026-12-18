from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TürküAnaliz — Akademik Tematik Kelime Konturu & Makam",
    page_icon="🎵",
    layout="wide",
)

STOPWORDS_TR = {
    "ve", "ile", "de", "da", "ki", "bir", "bu", "şu", "o", "ben", "sen", "biz", "siz", "onlar",
    "için", "gibi", "kadar", "diye", "ama", "ancak", "hem", "ya", "ey", "ah", "aman", "of", "uf",
    "leyli", "can", "yarim", "var", "yok", "olan", "oldu", "olur", "dedi", "geldi", "gitti",
    "bana", "sana", "beni", "seni", "çok", "daha", "en", "her", "hiç", "mi", "mı", "mu", "mü",
    "ne", "nasıl", "neden", "nerede", "üzere", "üzerine", "tarafında", "eden", "ettim",
}

VOWELS_TR = set("aeıioöuüâîû")
NOTE_NAMES_TR = ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"]
STEP_TO_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


@dataclass
class NoteEvent:
    pitch_midi: float
    pitch_name: str
    onset: float
    duration: float
    lyric: str = ""
    alter_semitones: float = 0.0
    cents_offset: float = 0.0


@dataclass
class AcademicThemeSchema:
    theme: str
    framework: str
    seeds: List[str]
    inclusion: str
    exclusion: str


def tr_lower(text: str) -> str:
    text = text.replace("İ", "i").replace("I", "ı")
    return text.lower()


def tokenize_tr(text: str) -> List[str]:
    cleaned = re.sub(r"[^\wçğıöşüâîû'\-]", " ", tr_lower(text or ""))
    tokens = []
    for raw in cleaned.split():
        tok = raw.strip("'-")
        if len(tok) < 2 or tok in STOPWORDS_TR:
            continue
        tokens.append(tok)
    return tokens


def stem_tr_heuristic(tok: str) -> str:
    # Hafif, şeffaf kural tabanlı Türkçe gövdeleme (akademik denetlenebilirlik için)
    suffixes = [
        "larından", "lerinden", " larından", "lerinden", "larımız", "lerimiz",
        " larımız", "lerimiz", "daki", "deki", "taki", "teki",
        "ların", "lerin", "ının", "inin", "unun", "ünün",
        "ları", "leri", "lar", "ler", "dan", "den", "tan", "ten",
        "ıma", "ime", "ımı", "imi", "uma", "üme", "umu", "ümü",
        "ım", "im", "um", "üm", "da", "de", "ta", "te", "ya", "ye",
    ]
    base = tok
    for suf in sorted(suffixes, key=len, reverse=True):
        suf_clean = suf.strip()
        if len(base) > len(suf_clean) + 2 and base.endswith(suf_clean):
            base = base[: -len(suf_clean)]
            break
    return base


def build_academic_schemas() -> List[AcademicThemeSchema]:
    return [
        AcademicThemeSchema(
            theme="Aşk, Ayrılık ve Hasret",
            framework="Lirik Halk Şiiri / Ayrılık-Vuslat İzleği",
            seeds=["sevda", "yar", "hasret", "ayrılık", "gurbet", "ağla", "gönül", "canan", "efkar", "zar", "mecnun", "dert", "küs", "naz"],
            inclusion="Birincil güftede özlem, vuslat, sitem veya ayrılık bildiren ad/eylem gövdeleri.",
            exclusion="corpus_note içindeki sözlük, öykü ve derleme notları.",
        ),
        AcademicThemeSchema(
            theme="Tören, Kına ve Toplumsal Bellek",
            framework="İşlevsel Halkbilimi (Rite of Passage)",
            seeds=["kına", "düğün", "gelin", "ağıt", "semah", "halay", "haley", "nikah", "melek", "bayram", "oyun", "bindallı", "güveyi"],
            inclusion="Geçiş törenleri, düğün/kına pratikleri ve kolektif icra terimleri.",
            exclusion="Dipnot ve künye açıklamaları.",
        ),
        AcademicThemeSchema(
            theme="Doğa, Mekân ve Yerel İmgelem",
            framework="Ekoeleştiri & Yerel Coğrafya Göstergebilimi",
            seeds=["dağ", "ırmak", "kızılırmak", "bahçe", "bahça", "pınar", "yayla", "selvi", "çınar", "söğüt", "gül", "lale", "amasya", "zile", "suluova", "merzifon", "fodullu", "tokat", "suvaz", "helvacı", "çakallar", "köy", "yol"],
            inclusion="Peyzaj, flora/fauna ve Amasya/çevre yer adları.",
            exclusion="Sadece üstveride geçen yöre etiketleri.",
        ),
        AcademicThemeSchema(
            theme="Dinî, Tasavvufi ve Ahlaki Öğüt",
            framework="Tekke-Alevi/Bektaşi Mazmun & Hikmet Geleneği",
            seeds=["hak", "allah", "nida", "adem", "havva", "mevla", "dua", "sabır", "nasihat", "arif", "pir", "eren", "imam", "cennet", "iman", "eyub", "musa", "isa", "kamil"],
            inclusion="İlahi hitap, nefes/deyiş mazmunları ve ahlaki öğüt sözcükleri.",
            exclusion="Tarihsel/editoryal açıklama metinleri.",
        ),
        AcademicThemeSchema(
            theme="Mizah, Gündelik Yaşam ve Tarih",
            framework="Gündelik Hayat Sosyolojisi & Taşlama",
            seeds=["kahve", "bulgur", "kömür", "elma", "armut", "üzüm", "nar", "kaynana", "koca", "asker", "atatürk", "türkiye", "soku", "halı", "kilim", "testi", "değirmen", "çarşı"],
            inclusion="Mutfak/ev eşyası, taşlama, aile rolleri ve tarihsel göndermeler.",
            exclusion="Açıklama notları.",
        ),
    ]


RAW_CORPUS_48_ENTRIES: List[Tuple[int, str, Optional[str], str, str]] = [
    (1, "ADEM HAVVA'YI YARATTI", "Uşşak", "ADEM HAVVA'YI YARATTI ADEM HAVVA'YA EL UZATTI HAK TEALADAN NIDA ERDI\nHAVVA ANAYI GELİN ETTİLER CENETTE DÜĞÜN ETTİLER\nÜÇ MELEK ORTAYA ÇIKARTTILAR YAKUT MÜCEVHER TAKTILAR YÜZÜNÜN NİKABINI AÇTILAR\nELİNE GINA YAKTILAR GÖZÜNE SÜRME ÇEKTİLER YANAĞINA KEKÜLLER KESTİLER\nİNCİ TAKDILAR BOYNUNA VERDILER ADEM ATANIN KOYNUNA DÜNYA GELMEDİ AYNINA", ""),
    (2, "ALLAH ALLAH DEDİK ATA BİNDİRDİK", None, "ALLAH ALLAH DEDİK ATA BİNDİRDİK HAYIR DUAYLA YOLA GÖNDERDİK N'ETTİN KIZILIRMAK ALLI GELİNİ ZİLHA GELİNİ", "ZİLHA: Zeliha | MARTİN: Tüfek"),
    (3, "AMASYA'NIN DAĞLARI", None, "AMASYA'NIN DAĞLARI ÜZÜMLÜDÜR BAĞLARI HAYDİ CİMDALLI KIZLAR GİYER BİNDALLI GÖNÜL GÜZELE BAĞLI", "İLVANLI: Gösterişli, süslü"),
    (4, "AMASYALI ZİLELİ PINARLARI LÜLELİ", None, "AMASYALI ZİLELİ PINARLARI LÜLELİ PINARA BİR KIZ GELMİŞ ELİ KOLU KINALI YAR ELMA ARMUT ÜZÜM", ""),
    (5, "BAHÇEYE GETİRDİ BİR CANAN BİZİ", None, "BAHÇEYE GETİRDİ BİR CANAN BİZİ GÜLLERİ SERHOŞ SELVİNİN DALLARI YAREN DOST", "CANAN: Sevgili | BAD-I SABA: Sabah yeli"),
    (6, "BANA CEVREYLEYİP GEYİP DOKUNMA", None, "BANA CEVREYLEYİP GEYİP DOKUNMA GÜL YERİNE DİKENLERİ SOKUNMA GONCA GÜLLER SU İÇME", "CEVREYLEMEK: Sıkıntıya sokmak"),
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


def compute_corpus_idf(entries: List[Tuple[int, str, Optional[str], str, str]]) -> Dict[str, float]:
    n_docs = len(entries)
    df_counter: Counter = Counter()
    for _, _, _, lyrics, _ in entries:
        stems = {stem_tr_heuristic(t) for t in tokenize_tr(lyrics)}
        for s in stems:
            df_counter[s] += 1
    return {term: math.log((1 + n_docs) / (1 + df)) + 1.0 for term, df in df_counter.items()}


def analyze_song_academic(
    lyrics: str,
    schemas: List[AcademicThemeSchema],
    idf: Dict[str, float],
) -> Tuple[pd.DataFrame, List[Dict[str, object]], List[Dict[str, object]]]:
    lines = [ln.strip() for ln in (lyrics or "").splitlines() if ln.strip()]
    n_lines = max(1, len(lines))

    all_tokens = tokenize_tr(lyrics)
    stem_counts = Counter(stem_tr_heuristic(t) for t in all_tokens)
    surface_by_stem: Dict[str, Counter] = {}
    for tok in all_tokens:
        st_val = stem_tr_heuristic(tok)
        surface_by_stem.setdefault(st_val, Counter())[tok] += 1

    seed_to_themes: Dict[str, List[str]] = {}
    for sc in schemas:
        for sd in sc.seeds:
            seed_to_themes.setdefault(stem_tr_heuristic(sd), []).append(sc.theme)

    # Kelime bazlı kontur verisi (normalize dize konumu: 0.0 -> 1.0)
    contour_points: List[Dict[str, object]] = []
    word_line_positions: Dict[str, List[float]] = {}

    rows = []
    theme_summary: List[Dict[str, object]] = []
    theme_scores: Counter = Counter()

    for st_val, tf in stem_counts.items():
        matched_themes = []
        for sc in schemas:
            if any(st_val.startswith(stem_tr_heuristic(sd)) or stem_tr_heuristic(sd).startswith(st_val) for sd in sc.seeds):
                matched_themes.append(sc.theme)
        # Tümevarımsal öne çıkma (TF-IDF)
        tfidf = tf * idf.get(st_val, 1.0)
        theory_boost = 1.35 if matched_themes else 1.0
        salience = round(tfidf * theory_boost, 3)

        top_surface = surface_by_stem[st_val].most_common(1)[0][0]
        rows.append({
            "Kelime (Yüzey)": top_surface,
            "Gövde": st_val,
            "TF": tf,
            "IDF": round(idf.get(st_val, 1.0), 3),
            "Salience": salience,
            "Tema": ", ".join(matched_themes) if matched_themes else "Tümevarımsal Anahtar",
            "Dayanak": "Kuram + TF-IDF" if matched_themes else "TF-IDF (Külliyat-Özgün)",
        })
        for th in matched_themes:
            theme_scores[th] += salience

    for idx, ln in enumerate(lines):
        pos = idx / max(1, n_lines - 1) if n_lines > 1 else 0.5
        ln_tokens = tokenize_tr(ln)
        for tok in ln_tokens:
            st_val = stem_tr_heuristic(tok)
            if st_val in stem_counts:
                word_line_positions.setdefault(st_val, []).append(pos)
                contour_points.append({"dize": idx + 1, "pos": pos, "govde": st_val, "kelime": tok})

    df_words = pd.DataFrame(rows).sort_values(["Salience", "TF"], ascending=False).reset_index(drop=True)
    for sc in schemas:
        sc_hits = df_words[df_words["Tema"].str.contains(sc.theme, na=False)]
        if not sc_hits.empty:
            theme_summary.append({
                "Tema": sc.theme,
                "Kuramsal Çerçeve": sc.framework,
                "Skor": round(float(sc_hits["Salience"].sum()), 2),
                "Kelimeler": ", ".join(sc_hits["Kelime (Yüzey)"].head(6).tolist()),
            })

    # Kontur tablosunu gövde ortalamasıyla zenginleştir
    pos_map = {k: float(np.mean(v)) for k, v in word_line_positions.items()}
    if not df_words.empty:
        df_words["Ort. Konum (0-1)"] = df_words["Gövde"].map(lambda g: round(pos_map.get(g, 0.5), 2))
    return df_words, theme_summary, contour_points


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
    coma_notes = 0
    for measure in part.findall("measure"):
        div_el = measure.find("attributes/divisions")
        if div_el is not None and div_el.text:
            try:
                divisions = max(1.0, float(div_el.text.strip()))
            except ValueError:
                pass
        for child in list(measure):
            if child.tag != "note" or child.find("rest") is not None:
                if child.tag == "note":
                    d_el = child.find("duration")
                    onset += max(0.05, float(d_el.text.strip()) / divisions) if (d_el is not None and d_el.text) else 1.0
                continue
            d_el = child.find("duration")
            q_dur = max(0.05, float(d_el.text.strip()) / divisions) if (d_el is not None and d_el.text) else 1.0
            p_el = child.find("pitch")
            if p_el is not None:
                step_el, oct_el, alt_el = p_el.find("step"), p_el.find("octave"), p_el.find("alter")
                if step_el is not None and oct_el is not None and step_el.text and oct_el.text:
                    step = step_el.text.strip().upper()
                    octv = int(oct_el.text.strip())
                    alter = float(alt_el.text.strip()) if (alt_el is not None and alt_el.text) else 0.0
                    if abs(alter % 1.0) > 1e-3:
                        coma_notes += 1
                    midi_val = (octv + 1) * 12 + STEP_TO_SEMITONE.get(step, 0) + alter
                    notes.append(NoteEvent(midi_val, f"{NOTE_NAMES_TR[int(round(midi_val))%12]}{octv}", round(onset, 3), round(q_dur, 3), alter_semitones=alter, cents_offset=round(alter * 100, 1)))
            onset += q_dur
    return notes, title, {"notes_count": len(notes), "coma_notes": coma_notes}


# ---------------- ARAYÜZ ----------------
st.title("🎵 TürküAnaliz — Akademik Tematik Kelime Tespiti, Kontur & Makam")

schemas = build_academic_schemas()
idf_map = compute_corpus_idf(RAW_CORPUS_48_ENTRIES)
corpus_df = pd.DataFrame(
    [{"sira": s, "eser_adi": t, "makam_kaydi": m, "lyrics": l, "corpus_note": n} for s, t, m, l, n in RAW_CORPUS_48_ENTRIES]
)

with st.sidebar:
    theme_filter = st.multiselect("Kuramsal Tema Filtresi", [s.theme for s in schemas])
    search_q = st.text_input("Türkü Ara (No / Ad / Güfte)").strip().lower()
    uploaded_xml = st.file_uploader("MusicXML (.xml / .musicxml)", type=["xml", "musicxml"])

filtered_rows = []
for _, r in corpus_df.iterrows():
    df_w, _, _ = analyze_song_academic(str(r["lyrics"]), schemas, idf_map)
    themes_in_song = set(t.strip() for ts in df_w["Tema"].dropna() for t in str(ts).split(","))
    if theme_filter and not any(th in themes_in_song for th in theme_filter):
        continue
    if search_q and search_q not in str(r["sira"]) and search_q not in str(r["eser_adi"]).lower() and search_q not in str(r["lyrics"]).lower():
        continue
    filtered_rows.append(r)

view_df = pd.DataFrame(filtered_rows) if filtered_rows else corpus_df.iloc[:0].copy()

left, right = st.columns([1.1, 2.1])
with left:
    st.subheader("48 Amasya Türküsü")
    if view_df.empty:
        st.warning("Filtreye uyan kayıt yok.")
        selected = corpus_df.iloc[0]
    else:
        labels = [f"{int(r['sira'])}. {r['eser_adi']}" for _, r in view_df.iterrows()]
        picked = st.radio("Türkü Seçin", labels, label_visibility="collapsed")
        sira_no = int(picked.split(".", 1)[0])
        selected = view_df[view_df["sira"] == sira_no].iloc[0]

with right:
    st.subheader(f"{int(selected['sira'])}. {selected['eser_adi']}")
    makam_kaydi = selected["makam_kaydi"]
    st.info(f"**Makamsal Yapı:** {makam_kaydi}" if makam_kaydi else "**Makamsal Yapı:** Kayıtlı makam yok (MusicXML ile sembolik eşleştirme yapılır).")

    df_words, theme_summary, contour_points = analyze_song_academic(str(selected["lyrics"]), schemas, idf_map)

    st.markdown("### 1. Akademik Tematik Kelime Tespiti & Ağırlık Grafiği")
    if theme_summary:
        st.dataframe(pd.DataFrame(theme_summary), use_container_width=True, hide_index=True)

    c_g1, c_g2 = st.columns(2)
    with c_g1:
        fig_s, ax_s = plt.subplots(figsize=(6.2, 3.6))
        top_df = df_words.head(10).iloc[::-1]
        ax_s.barh(top_df["Kelime (Yüzey)"], top_df["Salience"], color="#1d4ed8")
        ax_s.set_title("Tematik Kelime Salience (TF-IDF × Kuram)")
        ax_s.set_xlabel("Ağırlık Skoru")
        plt.tight_layout()
        st.pyplot(fig_s, clear_figure=True)

    with c_g2:
        fig_k, ax_k = plt.subplots(figsize=(6.2, 3.6))
        if contour_points:
            top_stems = set(df_words.head(8)["Gövde"].tolist())
            pts = [p for p in contour_points if p["govde"] in top_stems]
            y_labels = sorted({p["govde"] for p in pts})
            y_idx = {k: i for i, k in enumerate(y_labels)}
            ax_k.scatter([p["pos"] for p in pts], [y_idx[p["govde"]] for p in pts], c="#b45309", s=42)
            ax_k.set_yticks(range(len(y_labels)))
            ax_k.set_yticklabels(y_labels)
            ax_k.set_xlim(-0.05, 1.05)
            ax_k.set_xlabel("Dize İçi / Eser Boyu Normalize Konum (0→1)")
            ax_k.set_title("Kelime Konum Konturu")
        else:
            ax_k.text(0.5, 0.5, "Kontur noktası yok", ha="center", va="center")
        plt.tight_layout()
        st.pyplot(fig_k, clear_figure=True)

    st.markdown("### 2. Tespit Edilen Kelimeler Tablosu (Kanıt & Konum)")
    st.dataframe(df_words, use_container_width=True, hide_index=True)

    st.markdown("### 3. Hesaplamalı Ezgi Konturu (MusicXML)")
    if uploaded_xml is not None:
        notes, xml_title, meta = parse_musicxml_bytes(uploaded_xml.getvalue())
        st.caption(f"Dosya: {uploaded_xml.name} ({xml_title or '-'}) | Nota: {meta['notes_count']} | Komalı Nota: {meta['coma_notes']}")
        fig_m, ax_m = plt.subplots(figsize=(11, 3.0))
        ax_m.plot([n.onset for n in notes], [n.pitch_midi for n in notes], color="#0f766e", linewidth=1.5)
        ax_m.set_xlabel("Zaman (Çeyrek Nota)")
        ax_m.set_ylabel("MIDI Perde")
        ax_m.set_title("Sembolik Perde Konturu")
        plt.tight_layout()
        st.pyplot(fig_m, clear_figure=True)
    else:
        lines = [ln.strip() for ln in str(selected["lyrics"]).splitlines() if ln.strip()]
        counts = [len(tokenize_tr(ln)) for ln in lines] or [0]
        fig_l, ax_l = plt.subplots(figsize=(11, 2.4))
        ax_l.plot(range(1, len(counts) + 1), counts, marker="o", color="#475569")
        ax_l.set_title("Dize Bazlı İçerik Kelimesi Konturu (MusicXML Yüklenmedi)")
        ax_l.set_xlabel("Dize No")
        ax_l.set_ylabel("Anahtar Kelime Sayısı")
        plt.tight_layout()
        st.pyplot(fig_l, clear_figure=True)

    with st.expander("Birincil Güfte (`lyrics`) ve İzole Not (`corpus_note`)"):
        e1, e2 = st.columns(2)
        e1.text_area("lyrics", value=str(selected["lyrics"]), height=180, disabled=True)
        e2.text_area("corpus_note (analiz dışı)", value=str(selected["corpus_note"]) or "(Not yok)", height=180, disabled=True)
