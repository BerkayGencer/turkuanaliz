
from __future__ import annotations

import io
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt


# =========================================================
# SAYFA AYARLARI
# =========================================================

st.set_page_config(
    page_title="TürküAnaliz | Akademik Analiz Sistemi",
    page_icon="🎼",
    layout="wide"
)

st.title("🎼 TürküAnaliz")
st.caption(
    "Türk halk müziği eserlerinde kelime temelli tematik ve ezgisel analiz"
)


# =========================================================
# ESER KÜTÜPHANESİ
# Veri dosyası: songs_data.py
# =========================================================

try:
    from songs_data import SONGS
except ImportError:
    st.error(
        "songs_data.py dosyası bulunamadı. "
        "Bu dosya eserlerin sözlerini ve açıklamalarını içerir."
    )
    st.stop()

if not SONGS:
    st.error("Eser kütüphanesi boş.")
    st.stop()


# =========================================================
# TEMA SÖZLÜĞÜ
# Bunlar otomatik öneridir; akademik kesinlik taşımaz.
# =========================================================

THEME_LEXICON = {
    "Aşk ve sevgi": [
        "aşk", "sevda", "sevmek", "sevdalı", "sevgili",
        "yar", "yâr", "canan", "güzel", "gönül",
        "muhabbet", "hasret", "özlem", "dost"
    ],
    "Ayrılık ve gurbet": [
        "ayrılık", "ayrılmak", "gurbet", "uzak",
        "gitmek", "dönmek", "hasret", "elden",
        "kavuşmak", "göç", "yol"
    ],
    "Ölüm ve yas": [
        "ölüm", "ölmek", "ecel", "mezar", "mezarlık",
        "ağlamak", "yas", "ağıt", "kan", "yaralı"
    ],
    "İnanç ve din": [
        "hak", "allah", "mevla", "pir", "eren",
        "imam", "muhammet", "ali", "dua", "secde",
        "cennet", "kıyamet", "mahdî", "kurban"
    ],
    "Tasavvuf": [
        "cemal", "vahdet", "sır", "hakikat", "kamil",
        "nefes", "divan", "derviş", "ikrar", "kabe",
        "ruh", "aşk", "pir", "eren"
    ],
    "Doğa ve çevre": [
        "dağ", "taş", "su", "pınar", "ırmak",
        "gül", "çiçek", "bülbül", "turna", "durna",
        "kuş", "yayla", "çayır", "bağ", "bahçe",
        "elma", "üzüm", "ağaç", "selvi"
    ],
    "Toplumsal yaşam": [
        "köy", "memleket", "asker", "padişah",
        "millet", "devlet", "düğün", "gelin",
        "damat", "ana", "baba", "kardeş"
    ],
    "Keder ve çaresizlik": [
        "dert", "efkar", "gam", "keder", "acı",
        "çare", "derman", "felek", "zalim",
        "yanmak", "mahzun", "garip"
    ]
}


# =========================================================
# TÜRKÇE METİN İŞLEME
# =========================================================

def normalize_for_search(text: str) -> str:
    """Arama amacıyla sadeleştirme. Kaynak metin değiştirilmez."""
    text = text.casefold()
    text = text.replace("ı", "i")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(
        c for c in text
        if not unicodedata.combining(c)
    )
    return text


def tokenize(text: str) -> list[str]:
    """Noktalama işaretlerini ayırarak kelimeleri çıkarır."""
    return re.findall(
        r"[A-Za-zÇĞİÖŞÜçğıöşüÂâÎîÛû]+(?:['’][A-Za-zÇĞİÖŞÜçğıöşü]+)?",
        text
    )


def find_word_occurrences(text: str, selected_word: str) -> list[dict]:
    """Seçilen kelimenin metindeki bütün geçişlerini bulur."""
    words = tokenize(text)
    target = normalize_for_search(selected_word)

    found = []

    for index, word in enumerate(words):
        if normalize_for_search(word) == target:
            start = max(0, index - 5)
            end = min(len(words), index + 6)

            found.append({
                "Kelime": word,
                "Sıra": index + 1,
                "Bağlam": " ".join(words[start:end])
            })

    return found


def suggest_themes(word: str) -> list[str]:
    """Kelime için ön tema önerileri üretir."""
    normalized = normalize_for_search(word)
    suggestions = []

    for theme, keywords in THEME_LEXICON.items():
        normalized_keywords = [
            normalize_for_search(k) for k in keywords
        ]

        if normalized in normalized_keywords:
            suggestions.append(theme)

    return suggestions


# =========================================================
# MUSICXML OKUMA
# =========================================================

def local_name(tag: str) -> str:
    return tag.split("}")[-1]


def child(element, name):
    if element is None:
        return None

    for item in element:
        if local_name(item.tag) == name:
            return item

    return None


def children(element, name):
    if element is None:
        return []

    return [
        item for item in element
        if local_name(item.tag) == name
    ]


def parse_pitch(note):
    pitch = child(note, "pitch")

    if pitch is None:
        return None

    step_element = child(pitch, "step")
    octave_element = child(pitch, "octave")
    alter_element = child(pitch, "alter")

    if step_element is None or octave_element is None:
        return None

    step = step_element.text
    octave = int(octave_element.text)
    alter = float(alter_element.text) if alter_element is not None else 0.0

    base = {
        "C": 0, "D": 2, "E": 4, "F": 5,
        "G": 7, "A": 9, "B": 11
    }

    midi = 12 * (octave + 1) + base[step] + alter

    return {
        "step": step,
        "octave": octave,
        "alter": alter,
        "midi": midi
    }


def parse_musicxml(uploaded_file):
    """
    MusicXML içindeki nota, süre, ölçü ve hece bilgilerini okur.

    Not: Bu sürüm score-partwise dosyalarını işler.
    Backup/forward ve çok sesli part yapıları için araştırmacı
    kontrolü gereklidir.
    """

    raw = uploaded_file.getvalue()
    root = ET.fromstring(raw)

    if local_name(root.tag) != "score-partwise":
        raise ValueError(
            "Bu sürüm score-partwise MusicXML dosyalarını destekler."
        )

    records = []
    divisions = 1
    measure_number = 0
    note_index = 0

    parts = children(root, "part")

    for part_index, part in enumerate(parts, start=1):

        for measure in children(part, "measure"):
            measure_number += 1

            attributes = child(measure, "attributes")
            div_element = child(attributes, "divisions")

            if div_element is not None and div_element.text:
                divisions = int(div_element.text)

            for note in children(measure, "note"):
                note_index += 1

                duration_element = child(note, "duration")
                duration_raw = (
                    int(duration_element.text)
                    if duration_element is not None
                    and duration_element.text
                    else 0
                )

                duration_quarters = (
                    duration_raw / divisions if divisions else 0
                )

                pitch = parse_pitch(note)
                is_rest = child(note, "rest") is not None

                lyric_elements = children(note, "lyric")
                lyric_texts = []

                for lyric in lyric_elements:
                    text_element = child(lyric, "text")
                    syllabic_element = child(lyric, "syllabic")

                    lyric_texts.append({
                        "text": (
                            text_element.text
                            if text_element is not None
                            and text_element.text
                            else ""
                        ),
                        "syllabic": (
                            syllabic_element.text
                            if syllabic_element is not None
                            else ""
                        )
                    })

                records.append({
                    "Part": part_index,
                    "Ölçü": measure.get("number", str(measure_number)),
                    "Nota sıra no": note_index,
                    "Ses": (
                        f"{pitch['step']}{pitch['octave']}"
                        if pitch else "Es"
                    ),
                    "MIDI": pitch["midi"] if pitch else None,
                    "Alterasyon": pitch["alter"] if pitch else None,
                    "Süre (dörtlük)": duration_quarters,
                    "Hece bilgisi": lyric_texts,
                    "Es": is_rest,
                    "Bağ": child(note, "tie") is not None
                })

    return pd.DataFrame(records)


# =========================================================
# MUSICXML HECE BİLGİSİNDEN KELİME OLUŞTURMA
# =========================================================

def build_word_note_map(note_df):
    """
    MusicXML syllabic alanlarını kullanarak heceleri kelimelere bağlar.
    'begin-middle-end' yapısını destekler.

    MusicXML'de hece işaretleri yoksa otomatik kelime eşleştirmesi
    yapılmaz; araştırmacı kontrolü gerekir.
    """

    events = []
    current_parts = defaultdict(list)

    for _, row in note_df.iterrows():
        for lyric in row["Hece bilgisi"]:
            text = lyric["text"].strip()
            syllabic = lyric["syllabic"].strip().lower()

            if not text:
                continue

            item = {
                "text": text,
                "note_index": row["Nota sıra no"],
                "midi": row["MIDI"],
                "duration": row["Süre (dörtlük)"],
                "measure": row["Ölçü"],
                "part": row["Part"]
            }

            part = row["Part"]

            if syllabic == "begin":
                current_parts[part] = [item]

            elif syllabic == "middle":
                current_parts[part].append(item)

            elif syllabic == "end":
                current_parts[part].append(item)

                word = "".join(
                    x["text"] for x in current_parts[part]
                )

                events.append({
                    "Kelime": word,
                    "Notalar": current_parts[part].copy()
                })

                current_parts[part] = []

            else:
                # single veya syllabic bilgisi olmayan kayıt
                if current_parts[part]:
                    current_parts[part].append(item)
                    word = "".join(
                        x["text"] for x in current_parts[part]
                    )

                    events.append({
                        "Kelime": word,
                        "Notalar": current_parts[part].copy()
                    })

                    current_parts[part] = []
                else:
                    events.append({
                        "Kelime": text,
                        "Notalar": [item]
                    })

    return events


# =========================================================
# KELİME EZGİSEL ANALİZİ
# =========================================================

def analyze_word_notes(word_events, selected_word):
    target = normalize_for_search(selected_word)

    matching = []

    for event in word_events:
        if normalize_for_search(event["Kelime"]) == target:
            matching.extend(event["Notalar"])

    valid = [
        n for n in matching
        if n["midi"] is not None
    ]

    if not valid:
        return None, matching

    midi_values = [float(n["midi"]) for n in valid]
    durations = [
        max(float(n["duration"]), 0)
        for n in valid
    ]

    total_duration = sum(durations)

    arithmetic_mean = sum(midi_values) / len(midi_values)

    weighted_mean = (
        sum(p * d for p, d in zip(midi_values, durations))
        / total_duration
        if total_duration > 0
        else None
    )

    unique_pitches = sorted(set(midi_values))
    rank_map = {
        pitch: index + 1
        for index, pitch in enumerate(unique_pitches)
    }

    ranks = [rank_map[p] for p in midi_values]

    if len(unique_pitches) <= 2:
        position_labels = ["Pest", "Tiz"]
    else:
        low = unique_pitches[0]
        high = unique_pitches[-1]
        middle_low = low + (high - low) / 3
        middle_high = low + 2 * (high - low) / 3

        position_labels = []

        for pitch in midi_values:
            if pitch <= middle_low:
                position_labels.append("Pest")
            elif pitch <= middle_high:
                position_labels.append("Orta")
            else:
                position_labels.append("Tiz")

    position_counts = Counter(position_labels)

    result = {
        "Kelime": selected_word,
        "Nota sayısı": len(valid),
        "En düşük MIDI": min(midi_values),
        "En yüksek MIDI": max(midi_values),
        "Aritmetik ortalama MIDI": arithmetic_mean,
        "Süre ağırlıklı ortalama MIDI": weighted_mean,
        "Ortalama ses sırası": sum(ranks) / len(ranks),
        "Toplam süre": total_duration,
        "Pest nota sayısı": position_counts["Pest"],
        "Orta nota sayısı": position_counts["Orta"],
        "Tiz nota sayısı": position_counts["Tiz"]
    }

    details = []

    for n in valid:
        details.append({
            "Kelime": selected_word,
            "Ölçü": n["measure"],
            "Nota sıra no": n["note_index"],
            "MIDI": n["midi"],
            "Süre": n["duration"],
            "Ses sırası": rank_map[float(n["midi"])]
        })

    return result, details


# =========================================================
# ESER SEÇİMİ
# =========================================================

st.sidebar.header("Eser kütüphanesi")

song_names = [
    song["title"] for song in SONGS
]

selected_title = st.sidebar.selectbox(
    "Analiz edilecek eseri seçin",
    song_names
)

selected_song = next(
    song for song in SONGS
    if song["title"] == selected_title
)

st.header(selected_song["title"])

col1, col2 = st.columns(2)

with col1:
    st.metric(
        "Kütüphane sıra numarası",
        selected_song.get("number", "-")
    )

with col2:
    st.metric(
        "Makam bilgisi",
        selected_song.get("makam", "Belirtilmemiş")
    )

tab_text, tab_glossary, tab_context, tab_analysis = st.tabs([
    "Eser metni",
    "Yerel sözlük",
    "Bağlam ve kaynaklar",
    "Ezgi analizi"
])

with tab_text:
    st.subheader("Türkü sözleri")
    lyrics = selected_song.get("lyrics", "")

    if lyrics.strip():
        st.text_area(
            "Özgün metin",
            value=lyrics,
            height=350,
            disabled=True
        )
    else:
        st.warning(
            "Bu eser için söz metni veri dosyasında bulunamadı."
        )

with tab_glossary:
    glossary = selected_song.get("glossary", {})

    if glossary:
        glossary_df = pd.DataFrame(
            [
                {"Yerel ifade": k, "Açıklama": v}
                for k, v in glossary.items()
            ]
        )
        st.dataframe(glossary_df, use_container_width=True)
    else:
        st.info("Bu eser için sözlük kaydı bulunmuyor.")

with tab_context:
    context = selected_song.get("context", "")
    st.write(context if context else "Bağlam açıklaması bulunmuyor.")

    sources = selected_song.get("sources", [])

    if sources:
        st.subheader("Kaynak bilgileri")
        for source in sources:
            st.write(f"- {source}")

with tab_analysis:
    st.subheader("1. Kelime temelli metin analizi")

    if not lyrics.strip():
        st.warning(
            "Kelime analizi için seçilen eserin sözleri gereklidir."
        )
    else:
        all_words = tokenize(lyrics)
        word_counts = Counter(all_words)

        unique_words = sorted(
            set(all_words),
            key=lambda x: normalize_for_search(x)
        )

        word_options = sorted(
            unique_words,
            key=lambda x: normalize_for_search(x)
        )

        selected_word = st.selectbox(
            "Analiz edilecek kelimeyi seçin",
            word_options
        )

        occurrences = find_word_occurrences(
            lyrics,
            selected_word
        )

        st.write(
            f"**{selected_word}** kelimesinin metindeki "
            f"tekrar sayısı: **{len(occurrences)}**"
        )

        if occurrences:
            st.dataframe(
                pd.DataFrame(occurrences),
                use_container_width=True
            )

        suggestions = suggest_themes(selected_word)

        st.markdown("#### Otomatik tema önerileri")

        if suggestions:
            st.write(", ".join(suggestions))
        else:
            st.info(
                "Sözlükte doğrudan eşleşme bulunamadı. "
                "Bu durum kelimenin tematik değer taşımadığı anlamına gelmez."
            )

        theme_options = list(THEME_LEXICON.keys()) + [
            "Diğer / Araştırmacı değerlendirmesi"
        ]

        default_theme = (
            suggestions[0] if suggestions else theme_options[-1]
        )

        selected_theme = st.selectbox(
            "Araştırmacı tarafından belirlenecek ana tema",
            theme_options,
            index=theme_options.index(default_theme)
        )

        secondary_themes = st.multiselect(
            "İkincil temalar",
            theme_options
        )

        researcher_note = st.text_area(
            "Araştırmacı notu / bağlamsal gerekçe"
        )

        approved = st.checkbox(
            "Tema sınıflandırmasını araştırmacı olarak onaylıyorum."
        )

        st.divider()
        st.subheader("2. MusicXML ile kelime-nota analizi")

        uploaded_xml = st.file_uploader(
            "Seçilen eserin MusicXML dosyasını yükleyin",
            type=["xml", "musicxml"]
        )

        if uploaded_xml is not None:
            try:
                note_df = parse_musicxml(uploaded_xml)

                st.success(
                    f"MusicXML okundu: {len(note_df)} nota kaydı."
                )

                st.dataframe(
                    note_df.drop(columns=["Hece bilgisi"]),
                    use_container_width=True
                )

                word_events = build_word_note_map(note_df)

                st.markdown("#### Seçilen kelimenin ezgisel analizi")

                result, note_details = analyze_word_notes(
                    word_events,
                    selected_word
                )

                if result is None:
                    st.warning(
                        "Seçilen kelime MusicXML içinde güvenilir "
                        "biçimde eşleştirilemedi. Hece/kelime bağlantısını "
                        "kontrol edin."
                    )
                else:
                    metrics = st.columns(4)

                    metrics[0].metric(
                        "Nota sayısı",
                        result["Nota sayısı"]
                    )

                    metrics[1].metric(
                        "En düşük ses",
                        round(result["En düşük MIDI"], 2)
                    )

                    metrics[2].metric(
                        "En yüksek ses",
                        round(result["En yüksek MIDI"], 2)
                    )

                    metrics[3].metric(
                        "Süre ağırlıklı ortalama",
                        round(
                            result["Süre ağırlıklı ortalama MIDI"],
                            3
                        )
                    )

                    st.dataframe(
                        pd.DataFrame([result]),
                        use_container_width=True
                    )

                    st.markdown("#### Kelimeye bağlanan nota ayrıntıları")

                    detail_df = pd.DataFrame(note_details)
                    st.dataframe(
                        detail_df,
                        use_container_width=True
                    )

                    st.markdown("#### Pest–orta–tiz dağılımı")

                    distribution = pd.DataFrame({
                        "Konum": ["Pest", "Orta", "Tiz"],
                        "Nota sayısı": [
                            result["Pest nota sayısı"],
                            result["Orta nota sayısı"],
                            result["Tiz nota sayısı"]
                        ]
                    })

                    fig, ax = plt.subplots()
                    ax.bar(
                        distribution["Konum"],
                        distribution["Nota sayısı"]
                    )
                    ax.set_ylabel("Nota sayısı")
                    ax.set_title(
                        f"{selected_word} kelimesinin ses alanı dağılımı"
                    )
                    st.pyplot(fig)
                    plt.close(fig)

                    csv = detail_df.to_csv(
                        index=False
                    ).encode("utf-8-sig")

                    st.download_button(
                        "Kelime-nota analizini CSV indir",
                        data=csv,
                        file_name="kelime_nota_analizi.csv",
                        mime="text/csv"
                    )

            except Exception as exc:
                st.error(
                    f"MusicXML okunurken hata oluştu: {exc}"
                )

        st.divider()
        st.subheader("3. Araştırmacı değerlendirme kaydı")

        approval_record = {
            "Eser": selected_title,
            "Kelime": selected_word,
            "Tekrar sayısı": len(occurrences),
            "Ana tema": selected_theme,
            "İkincil temalar": "; ".join(secondary_themes),
            "Araştırmacı notu": researcher_note,
            "Onay": "Onaylandı" if approved else "Onay bekliyor"
        }

        st.dataframe(
            pd.DataFrame([approval_record]),
            use_container_width=True
        )

        approval_csv = pd.DataFrame(
            [approval_record]
        ).to_csv(index=False).encode("utf-8-sig")

        st.download_button(
            "Araştırmacı değerlendirme kaydını indir",
            data=approval_csv,
            file_name="arastirmaci_degerlendirmesi.csv",
            mime="text/csv"
        )


# =========================================================
# KÜTÜPHANE GENEL BİLGİSİ
# =========================================================

st.sidebar.divider()
st.sidebar.caption(
    f"Kütüphanede {len(SONGS)} eser kayıtlı."
)
st.sidebar.caption(
    "Analiz birimi: Kelime"
)
st.sidebar.caption(
    "Nota eşleştirmesi: MusicXML"
)
