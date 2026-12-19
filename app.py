
from __future__ import annotations

import re
import json
import unicodedata
import xml.etree.ElementTree as ET

from collections import Counter
from dataclasses import dataclass
from typing import Optional

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt


# =========================================================
# 1. SAYFA AYARLARI
# =========================================================

st.set_page_config(
    page_title="TürküAnaliz | Amasya Türküleri",
    page_icon="🎼",
    layout="wide"
)

st.title("🎼 TürküAnaliz")
st.caption(
    "Amasya Türkülerinde Akademik Tematik ve Makamsal Ezgi Analizi"
)


# =========================================================
# 2. TÜRKÜ KÜTÜPHANESİ
# =========================================================

SONG_DATA = [
    ("Adem Havvayı Yarattı", "Hüseyni"),
    ("Allah Allah Dedik Ata Bindirdik", "Hüseyni"),
    ("Amasyanın Dağları", "Uşşak + Hicaz"),
    ("Amasyalı Zileli", "Uşşak"),
    ("Bahçeye Getirdi Bir Canan Bizi", "Hüseyni"),
    ("Bana Cevreyleyip Geyip Dokunma", "Uşşak"),
    ("Ben Bir Çakı Bıçağıyım", "Uşşak"),
    ("Ben De Çıktım Fodullunun Üstüne", "Hüseyni"),
    ("Bugün Benim Efkârım Var Zarım Var", "Hicaz"),
    ("Bulguru Kaynatırlar", "Hüseyni"),
    ("Çakallardan İner Vermiş Kömürü", "Bayati Şiraz"),
    ("Çıktım Kavak Dalına", "Karciğar"),
    ("Çıktım Yaylaları Gezdim", "Hüseyni"),
    ("Dağdan Kestim Çınarı", "Gülizar"),
    ("Dedem Beni Bir Bahçeye Gönderdi", "Hüseyni"),
    ("Değirmen Önünde Bir Böyük Tarla", "Uşşak"),
    ("Dem Be Dem Karşıma Gelen Bülbül", "Uşşak"),
    ("Dostun Bahçasına Girsem", "Hüseyni"),
    ("Eğlen Sana Bir Nasihat Edeyim", "Gülizar"),
    ("Eşimden Ayrıldım Yamandır Halim", "Uşşak"),
    ("Evleri Görünüyor", "Çargah"),
    ("Evlerine Vardım Kapı Sürgülü", "Karciğar"),
    ("Felek Şad Olacak Günün Görmedim", "Hüseyni"),
    ("Geldiğiniz Evler Dolu Olsun Nurdan", "Hüseyni"),
    ("Geline Bakın Geline", "Karciğar"),
    ("Gelmiş İken Bu Elleri Gezerim", "Nikriz"),
    ("Gidersen Göndereyim", "Hüseyni"),
    ("Gidiyom Deme Bana", "Uşşak"),
    ("Gökyüzünde Bölük Bölük Turnalar", "Hüseyni"),
    ("Halay Çekin Düzülsün", "Karciğar"),
    ("Hay Edüben Meydan Harman Başında Duran", "Hüseyni"),
    ("İnce Çayır Biçilmez", "Hicaz"),
    ("Kafunun Hitabı İzhar Olmadan", "Uşşak"),
    ("Karşıdadır Evleri", "Hüseyni"),
    ("Kız Pınar Başında Testi Doldurur", "Karciğar"),
    ("Kilo Kilo Elmalar", "Rast"),
    ("Mail Oldum Hub Cemale Bakmaya", "Muhalif"),
    ("Meryem Suya Gidiyor", "Çargah + Bayati Şiraz"),
    ("Pencerede Perde Ben", "Mahur"),
    ("Pınarın Balına Taş Ben Olayım", "Hüseyni"),
    ("Sabah Oldu Kaynanam Geldi", "Karciğar"),
    ("Sabahtan Uğradım Pir Divanına", "Kürdi (Si alterasyonlu)"),
    ("Selam Verdik Kadem Bastık", "Hüseyni"),
    ("Tek Kapıdan Çıktım Yüzüm Peçeli", "Hicaz"),
    ("Tokatın Mezerliği", "Uşşak"),
    ("Türkiyemiz Şeref Buldu", "Hüseyni"),
    ("Yazı Yazdım Sokuya", "Karciğar"),
    ("Yüce Dağ Başında Koyun Güderken", "Basit Suzinak"),
]


# Her türkü için kalıcı kayıt oluşturulur.
SONGS = {}

for number, (title, makam) in enumerate(SONG_DATA, start=1):
    SONGS[number] = {
        "title": title,
        "makam": makam,

        # Özgün türkü sözleri buraya yerleştirilecek.
        "lyrics": "",

        # Yerel kelime açıklamaları.
        "glossary": {},

        # Akademik olarak doğrulanmış temalar.
        "themes": [],

        # Anlatı, tarihsel ve folklorik bilgiler.
        "context": "",

        # Kaynak ve araştırmacı notları.
        "sources": [],
    }


# =========================================================
# 3. AKADEMİK TEMA VERİ TABANI
# =========================================================

# Her türküye özgü temalar burada tutulacak.
#
# ÖRNEK VERİ YAPISI:
#
# 1: [
#     {
#         "name": "İnanç",
#         "subtheme": "Yaratılış",
#         "keywords": ["Allah", "yarattı", "Havva"],
#         "explanation": "Folklorik ve bağlamsal açıklama.",
#         "sources": [
#             {
#                 "author": "Yazar",
#                 "year": 2020,
#                 "work": "Eser adı",
#                 "page": "25"
#             }
#         ],
#         "rationale": "Bu türkünün sözlerinde ...",
#         "confidence": "Yüksek"
#     }
# ]
#
# Önemli: Bu örnek şema dışında doğrulanmamış tema ataması
# yapılmamıştır.

ACADEMIC_THEMES = {}


# =========================================================
# 4. MAKAMSAL DÖRTLÜ VE BEŞLİ KÜTÜPHANESİ
# =========================================================

# Aralıklar sent cinsinden tutulur.
# Bu sayede aynı yapı başka bir perde üzerine aktarılmış
# olsa bile aralık örüntüsü karşılaştırılabilir.
#
# Henüz kaynakla doğrulanmış değer eklenmemiştir.
#
# ÖRNEK ŞEMA:
#
# {
#     "name": "Çargah beşlisi",
#     "kind": "beşli",
#     "intervals_cents": [ ... ],
#     "source": "Kaynak bilgisi",
#     "page": "Sayfa"
# }

MAKAM_PATTERNS = []


# =========================================================
# 5. NOTA VERİ YAPISI
# =========================================================

@dataclass
class NoteEvent:
    measure: str
    order: int
    midi: Optional[float]
    note_name: str
    lyric: str
    syllabic: str
    duration: float
    is_rest: bool


STEP_SEMITONES = {
    "C": 0,
    "D": 2,
    "E": 4,
    "F": 5,
    "G": 7,
    "A": 9,
    "B": 11
}

NOTE_NAMES = {
    "C": "Do",
    "D": "Re",
    "E": "Mi",
    "F": "Fa",
    "G": "Sol",
    "A": "La",
    "B": "Si"
}


# =========================================================
# 6. YARDIMCI FONKSİYONLAR
# =========================================================

def xml_child(element, name):
    for child in element:
        if child.tag.split("}")[-1] == name:
            return child
    return None


def xml_text(element, name, default=""):
    child = xml_child(element, name)

    if child is None:
        return default

    return child.text or default


def normalize_text(value):
    value = str(value).casefold()

    value = value.replace("İ", "i")
    value = value.replace("I", "ı")

    value = unicodedata.normalize("NFC", value)

    value = re.sub(
        r"[^\wçğıöşüâîû]",
        "",
        value,
        flags=re.IGNORECASE
    )

    return value


def pitch_to_midi(note_element):

    pitch = xml_child(note_element, "pitch")

    if pitch is None:
        return None, ""

    step = xml_text(pitch, "step")
    octave = xml_text(pitch, "octave")

    alter_text = xml_text(pitch, "alter", "0")

    try:
        alter = float(alter_text)
        octave = int(octave)
    except (ValueError, TypeError):
        return None, ""

    midi = (
        12 * (octave + 1)
        + STEP_SEMITONES.get(step, 0)
        + alter
    )

    accidental = ""

    if alter != 0:
        accidental = f" ({alter:+g})"

    name = (
        f"{NOTE_NAMES.get(step, step)}"
        f"{accidental}{octave}"
    )

    return midi, name


# =========================================================
# 7. MUSICXML OKUMA
# =========================================================

def parse_musicxml(uploaded_file):

    root = ET.fromstring(uploaded_file.getvalue())

    events = []

    order = 0
    divisions = 1

    for part in root:

        if part.tag.split("}")[-1] != "part":
            continue

        for measure in part:

            if measure.tag.split("}")[-1] != "measure":
                continue

            measure_number = measure.attrib.get(
                "number", "?"
            )

            for item in measure:

                tag = item.tag.split("}")[-1]

                if tag == "attributes":

                    div = xml_text(
                        item,
                        "divisions",
                        ""
                    )

                    if div:
                        try:
                            divisions = max(float(div), 1)
                        except ValueError:
                            pass

                elif tag == "note":

                    order += 1

                    is_rest = (
                        xml_child(item, "rest")
                        is not None
                    )

                    midi, note_name = pitch_to_midi(item)

                    duration_text = xml_text(
                        item,
                        "duration",
                        "1"
                    )

                    try:
                        duration = (
                            float(duration_text) / divisions
                        )
                    except ValueError:
                        duration = 1.0

                    lyric_parts = []

                    syllabic = ""

                    for lyric_element in item:

                        if lyric_element.tag.split("}")[-1] != "lyric":
                            continue

                        text_value = xml_text(
                            lyric_element,
                            "text",
                            ""
                        ).strip()

                        syllabic_value = xml_text(
                            lyric_element,
                            "syllabic",
                            ""
                        )

                        if text_value:
                            lyric_parts.append(text_value)

                        if syllabic_value:
                            syllabic = syllabic_value

                    lyric = " ".join(lyric_parts)

                    events.append(
                        NoteEvent(
                            measure=str(measure_number),
                            order=order,
                            midi=midi,
                            note_name=note_name,
                            lyric=lyric,
                            syllabic=syllabic,
                            duration=duration,
                            is_rest=is_rest
                        )
                    )

    return events


# =========================================================
# 8. PERDE DERECELENDİRME
# =========================================================

def calculate_pitch_ranks(events):

    pitches = sorted({
        event.midi
        for event in events
        if event.midi is not None
    })

    return {
        pitch: index + 1
        for index, pitch in enumerate(pitches)
    }


# =========================================================
# 9. MUSICXML SÖZLERİNİ BİRLEŞTİRME
# =========================================================

def build_lyric_words(events):

    words = []

    current_word = []
    current_notes = []

    for event in events:

        if event.midi is None:
            continue

        if not event.lyric:

            # Melisma: önceki hecenin devamı olabilecek
            # sözsüz nota, otomatik olarak kelimeye eklenmez.
            continue

        syllable = event.lyric.strip()

        current_word.append(syllable)
        current_notes.append(event)

        if event.syllabic in ("end", "single"):

            words.append({
                "word": "".join(current_word),
                "events": list(current_notes)
            })

            current_word = []
            current_notes = []

    if current_word:

        words.append({
            "word": "".join(current_word),
            "events": list(current_notes)
        })

    return words


# =========================================================
# 10. TEMATİK KELİME EŞLEŞTİRME
# =========================================================

def match_theme_words(events, keywords, ranks):

    words = build_lyric_words(events)

    normalized_keywords = {
        normalize_text(word): word
        for word in keywords
    }

    results = []

    for word_data in words:

        normalized_word = normalize_text(
            word_data["word"]
        )

        if normalized_word not in normalized_keywords:
            continue

        original_word = normalized_keywords[
            normalized_word
        ]

        for event in word_data["events"]:

            results.append({
                "Tematik kelime": original_word,
                "Ölçü": event.measure,
                "Nota": event.note_name,
                "Perde değeri": event.midi,
                "Perde derecesi": ranks.get(event.midi),
                "Hece": event.lyric,
                "Nota süresi": event.duration
            })

    return results


# =========================================================
# 11. ORTALAMA HESAPLAMA
# =========================================================

def calculate_statistics(data):

    if not data:
        return None

    df = pd.DataFrame(data)

    degrees = df["Perde derecesi"].astype(float)

    durations = df["Nota süresi"].astype(float)

    arithmetic_mean = degrees.mean()

    total_duration = durations.sum()

    if total_duration > 0:

        weighted_mean = (
            degrees * durations
        ).sum() / total_duration

    else:

        weighted_mean = arithmetic_mean

    return {
        "count": len(df),
        "arithmetic_mean": arithmetic_mean,
        "weighted_mean": weighted_mean,
        "dataframe": df
    }


# =========================================================
# 12. MAKAMSAL DÖRTLÜ / BEŞLİ EŞLEŞTİRME
# =========================================================

def find_makam_patterns(midi_values):

    matches = []

    if not MAKAM_PATTERNS:
        return matches

    if len(midi_values) < 2:
        return matches

    values = [
        value * 100
        for value in midi_values
    ]

    for pattern in MAKAM_PATTERNS:

        intervals = pattern["intervals_cents"]

        width = len(intervals) + 1

        for start in range(
            len(values) - width + 1
        ):

            segment = values[
                start:start + width
            ]

            observed = [
                segment[i + 1] - segment[i]
                for i in range(width - 1)
            ]

            tolerance = pattern.get(
                "tolerance_cents",
                35
            )

            if all(
                abs(a - b) <= tolerance
                for a, b in zip(observed, intervals)
            ):

                matches.append({
                    "name": pattern["name"],
                    "kind": pattern["kind"],
                    "source": pattern.get(
                        "source",
                        ""
                    )
                })

                break

    return matches


# =========================================================
# 13. TÜRKÜ SEÇİM EKRANI
# =========================================================

st.sidebar.header("Türkü Kütüphanesi")

song_numbers = list(SONGS.keys())

selected_number = st.sidebar.selectbox(
    "Türkü seçiniz",
    song_numbers,
    format_func=lambda number: (
        f"{number}. {SONGS[number]['title']}"
    )
)

song = SONGS[selected_number]

st.header(song["title"])

col1, col2 = st.columns(2)

col1.metric(
    "Türkü numarası",
    selected_number
)

col2.metric(
    "Makam",
    song["makam"]
)


# =========================================================
# 14. TÜRKÜ BİLGİLERİ
# =========================================================

tab1, tab2, tab3, tab4 = st.tabs([
    "Türkü sözleri",
    "Akademik temalar",
    "MusicXML analizi",
    "Makam kütüphanesi"
])


# ---------------------------------------------------------
# TAB 1: SÖZLER
# ---------------------------------------------------------

with tab1:

    st.subheader("Özgün türkü metni")

    if song["lyrics"]:

        st.text(song["lyrics"])

    else:

        st.info(
            "Bu türkünün özgün sözleri henüz "
            "uygulamanın veri kütüphanesine aktarılmadı."
        )

    st.subheader("Yerel kelime açıklamaları")

    if song["glossary"]:

        glossary_df = pd.DataFrame(
            list(song["glossary"].items()),
            columns=["Yerel kelime", "Açıklama"]
        )

        st.dataframe(
            glossary_df,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.caption(
            "Bu türkü için yerel kelime sözlüğü henüz eklenmedi."
        )

    if song["context"]:

        st.subheader("Folklorik ve tarihsel bağlam")

        st.write(song["context"])


# ---------------------------------------------------------
# TAB 2: AKADEMİK TEMALAR
# ---------------------------------------------------------

with tab2:

    st.subheader("Akademik tematik sınıflandırma")

    themes = ACADEMIC_THEMES.get(
        selected_number,
        []
    )

    if not themes:

        st.warning(
            "Bu türkü için kaynakları ve gerekçeleri "
            "doğrulanmış tema ataması henüz tamamlanmadı."
        )

        st.write(
            "Tema atamaları tamamlandığında ana tema, "
            "alt tema, tematik kelimeler, folklorik açıklama "
            "ve akademik kaynaklar burada görüntülenecek."
        )

    else:

        for theme in themes:

            with st.expander(
                theme["name"],
                expanded=True
            ):

                st.markdown(
                    f"**Alt tema:** "
                    f"{theme.get('subtheme', '-')}"
                )

                st.markdown("**Tematik kelimeler**")

                st.write(
                    ", ".join(
                        theme.get("keywords", [])
                    )
                )

                st.markdown("**Folklorik açıklama**")

                st.write(
                    theme.get("explanation", "")
                )

                st.markdown("**Sınıflandırma gerekçesi**")

                st.write(
                    theme.get("rationale", "")
                )

                st.markdown("**Akademik kaynaklar**")

                for source in theme.get(
                    "sources",
                    []
                ):

                    st.write(
                        f"{source.get('author', '')} "
                        f"({source.get('year', '')}). "
                        f"{source.get('work', '')}. "
                        f"{source.get('page', '')}"
                    )

                st.caption(
                    "Değerlendirme güven düzeyi: "
                    + theme.get("confidence", "Belirtilmedi")
                )


# ---------------------------------------------------------
# TAB 3: MUSICXML ANALİZİ
# ---------------------------------------------------------

with tab3:

    st.subheader("MusicXML nota analizi")

    st.write(
        "Yalnızca seçili türküye ait nota dosyasını yükleyiniz."
    )

    uploaded_file = st.file_uploader(
        "MusicXML dosyası",
        type=["musicxml", "xml"],
        key=f"musicxml_{selected_number}"
    )

    if uploaded_file:

        try:

            events = parse_musicxml(uploaded_file)

            ranks = calculate_pitch_ranks(events)

            lyric_events = [
                event
                for event in events
                if event.lyric
            ]

            note_events = [
                event
                for event in events
                if event.midi is not None
            ]

            c1, c2, c3, c4 = st.columns(4)

            c1.metric(
                "Nota nesnesi",
                len(events)
            )

            c2.metric(
                "Ses içeren nota",
                len(note_events)
            )

            c3.metric(
                "Söz/hece bağlantısı",
                len(lyric_events)
            )

            c4.metric(
                "Farklı perde",
                len(ranks)
            )

            st.divider()

            # MusicXML söz kontrolü

            st.subheader(
                "MusicXML söz kontrolü"
            )

            if not lyric_events:

                st.error(
                    "MusicXML dosyasında söz/hece bağlantısı bulunamadı. "
                    "Tematik kelimeler notalarla otomatik eşleştirilemez."
                )

            else:

                xml_words = build_lyric_words(
                    events
                )

                st.write(
                    "MusicXML içerisinden okunan kelimeler:"
                )

                st.write(
                    ", ".join(
                        word["word"]
                        for word in xml_words
                    )
                )

            # Perde tablosu

            st.subheader(
                "Eserdeki perdelerin pestten tize sıralaması"
            )

            pitch_rows = []

            for pitch, rank in ranks.items():

                note_name = next(
                    event.note_name
                    for event in note_events
                    if event.midi == pitch
                )

                pitch_rows.append({
                    "Derece": rank,
                    "Nota": note_name,
                    "Sayısal perde": pitch
                })

            pitch_df = pd.DataFrame(
                pitch_rows
            ).sort_values("Derece")

            st.dataframe(
                pitch_df,
                use_container_width=True,
                hide_index=True
            )

            st.caption(
                "Bu sıralama mevcut eserdeki mutlak perde "
                "sıralamasıdır. Makamın kuramsal dizi "
                "dereceleriyle karıştırılmamalıdır."
            )

            # Tematik analiz

            st.divider()

            st.subheader(
                "Temalara göre ezgisel analiz"
            )

            themes = ACADEMIC_THEMES.get(
                selected_number,
                []
            )

            if not themes:

                st.warning(
                    "Bu türkünün akademik tema kütüphanesi "
                    "henüz doldurulmadığından tematik ezgi "
                    "analizi başlatılamıyor."
                )

            else:

                all_results = []

                for theme in themes:

                    theme_name = theme["name"]

                    keywords = theme.get(
                        "keywords",
                        []
                    )

                    results = match_theme_words(
                        events,
                        keywords,
                        ranks
                    )

                    st.markdown(
                        f"### {theme_name}"
                    )

                    if not results:

                        st.info(
                            "Bu temaya ait kelimeler "
                            "MusicXML sözleriyle eşleşmedi."
                        )

                        continue

                    statistics = calculate_statistics(
                        results
                    )

                    df = statistics["dataframe"]

                    all_results.append(
                        df.assign(Tema=theme_name)
                    )

                    m1, m2, m3 = st.columns(3)

                    m1.metric(
                        "Eşleşen nota/hece",
                        statistics["count"]
                    )

                    m2.metric(
                        "Aritmetik ortalama",
                        round(
                            statistics["arithmetic_mean"],
                            3
                        )
                    )

                    m3.metric(
                        "Süre ağırlıklı ortalama",
                        round(
                            statistics["weighted_mean"],
                            3
                        )
                    )

                    # Grafik

                    counts = (
                        df["Perde derecesi"]
                        .value_counts()
                        .sort_index()
                    )

                    fig, ax = plt.subplots(
                        figsize=(9, 4)
                    )

                    ax.bar(
                        counts.index.astype(str),
                        counts.values
                    )

                    ax.set_xlabel(
                        "Perde derecesi (pest → tiz)"
                    )

                    ax.set_ylabel(
                        "Nota/hece sayısı"
                    )

                    ax.set_title(
                        f"{theme_name} teması"
                    )

                    ax.grid(
                        axis="y",
                        alpha=0.2
                    )

                    st.pyplot(fig)

                    plt.close(fig)

                    # Nota dökümü

                    st.write(
                        "Tematik kelimelere karşılık gelen notalar"
                    )

                    st.dataframe(
                        df,
                        use_container_width=True,
                        hide_index=True
                    )

                    # Makamsal yapı

                    pattern_matches = find_makam_patterns(
                        df["Perde değeri"].tolist()
                    )

                    if pattern_matches:

                        st.write(
                            "Makamsal yapı eşleşmeleri"
                        )

                        st.dataframe(
                            pd.DataFrame(pattern_matches),
                            use_container_width=True,
                            hide_index=True
                        )

                    else:

                        st.caption(
                            "Kaynakla doğrulanmış dörtlü/beşli "
                            "kütüphanesi henüz doldurulmadığı "
                            "veya eşleşme bulunmadığı için "
                            "makamsal yapı sonucu üretilmedi."
                        )

                # CSV indirme

                if all_results:

                    combined = pd.concat(
                        all_results,
                        ignore_index=True
                    )

                    st.download_button(
                        "Analiz sonuçlarını CSV indir",
                        combined.to_csv(
                            index=False
                        ).encode("utf-8-sig"),
                        file_name=(
                            f"{song['title']}_analiz.csv"
                        ),
                        mime="text/csv"
                    )

            # Ham nota ve hece kontrolü

            with st.expander(
                "MusicXML ham nota/hece dökümü"
            ):

                raw_rows = []

                for event in events:

                    raw_rows.append({
                        "Ölçü": event.measure,
                        "Nota": event.note_name,
                        "Hece": event.lyric,
                        "Hece türü": event.syllabic,
                        "Perde derecesi": ranks.get(
                            event.midi,
                            ""
                        ),
                        "Süre": event.duration,
                        "Sus": event.is_rest
                    })

                st.dataframe(
                    pd.DataFrame(raw_rows),
                    use_container_width=True,
                    hide_index=True
                )

        except Exception as error:

            st.error(
                "MusicXML dosyası okunurken hata oluştu."
            )

            st.exception(error)


# ---------------------------------------------------------
# TAB 4: MAKAM KÜTÜPHANESİ
# ---------------------------------------------------------

with tab4:

    st.subheader(
        "Makamsal dörtlü ve beşli kütüphanesi"
    )

    st.write(
        "Bu kütüphane, makamsal yapıların farklı perdeler "
        "üzerine aktarılmasını destekleyecek şekilde "
        "aralık temelli tasarlanmıştır."
    )

    if not MAKAM_PATTERNS:

        st.warning(
            "Makamsal dörtlü ve beşli kütüphanesi henüz "
            "akademik kaynaklarla doğrulanarak eklenmedi."
        )

    else:

        pattern_df = pd.DataFrame([
            {
                "Yapı": item["name"],
                "Tür": item["kind"],
                "Kaynak": item.get("source", "")
            }
            for item in MAKAM_PATTERNS
        ])

        st.dataframe(
            pattern_df,
            use_container_width=True,
            hide_index=True
        )


# =========================================================
# 15. ALT BİLGİ
# =========================================================

st.divider()

st.caption(
    "TürküAnaliz — Araştırmacı denetimli akademik analiz prototipi. "
    "Otomatik eşleşmeler, nota-hece bağlantıları ve makamsal "
    "yorumlar araştırmacı tarafından kontrol edilmelidir."
)
