from __future__ import annotations

import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from io import BytesIO
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st


st.set_page_config(
    page_title="TürküAnaliz — MusicXML Tematik Ezgi Analizi",
    page_icon="🎼",
    layout="wide",
)

st.title("🎼 TürküAnaliz — MusicXML Tematik Ezgi Analizi")
st.caption(
    "Deneme sürümü: MusicXML içindeki nota ve hece verilerini okur; "
    "araştırmacının girdiği tematik kelimelerle eşleştirir."
)
st.warning(
    "Bilimsel kontrol notu: Bu sürümde ses derecesi, yüklenen eserdeki farklı "
    "perdelerin pestten tize sıralanmasıyla geçici olarak hesaplanır. "
    "Bu değer henüz Hüseyni makamının kuramsal dizi derecesi değildir. "
    "Makamsal dörtlü/beşli kütüphanesi doğrulanmış aralık verileri girilene kadar boştur."
)


@dataclass
class NoteEvent:
    measure: str
    order: int
    pitch_value: float | None
    pitch_label: str
    lyric: str
    duration: float
    is_rest: bool


STEP_TO_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
NOTE_NAMES_TR = {
    "C": "Do", "D": "Re", "E": "Mi", "F": "Fa",
    "G": "Sol", "A": "La", "B": "Si",
}


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def child_text(element: ET.Element, name: str, default: str = "") -> str:
    for child in element:
        if local_name(child.tag) == name:
            return child.text or default
    return default


def pitch_to_value_and_label(note: ET.Element) -> tuple[float | None, str]:
    pitch = next((x for x in note if local_name(x.tag) == "pitch"), None)
    if pitch is None:
        return None, ""
    step = child_text(pitch, "step")
    octave = child_text(pitch, "octave")
    alter_text = child_text(pitch, "alter", "0")
    try:
        alter = float(alter_text)
        octv = int(octave)
    except (ValueError, TypeError):
        return None, f"{step}{alter_text}/{octave}"

    # MIDI eşdeğeri; kesirli alterasyonlar (koma değerleri) korunur.
    value = 12 * (octv + 1) + STEP_TO_SEMITONE.get(step, 0) + alter
    alter_label = "" if abs(alter) < 1e-8 else f" ({alter:+g})"
    label = f"{NOTE_NAMES_TR.get(step, step)}{alter_label}{octv}"
    return value, label


def parse_musicxml(uploaded_file: Any) -> tuple[list[NoteEvent], dict[str, Any]]:
    raw = uploaded_file.getvalue()
    root = ET.fromstring(raw)
    divisions = 1
    events: list[NoteEvent] = []
    note_count = 0
    pitched_count = 0
    rest_count = 0
    lyric_count = 0
    order = 0

    for part in (x for x in root if local_name(x.tag) == "part"):
        for measure in (x for x in part if local_name(x.tag) == "measure"):
            measure_no = measure.attrib.get("number", "?")
            for item in measure:
                tag = local_name(item.tag)
                if tag == "attributes":
                    div_text = child_text(item, "divisions", "")
                    if div_text:
                        try:
                            divisions = max(float(div_text), 1.0)
                        except ValueError:
                            pass
                elif tag == "note":
                    note_count += 1
                    is_rest = any(local_name(x.tag) == "rest" for x in item)
                    pitch_value, pitch_label = pitch_to_value_and_label(item)
                    if is_rest:
                        rest_count += 1
                    elif pitch_value is not None:
                        pitched_count += 1

                    duration_text = child_text(item, "duration", "1")
                    try:
                        duration = float(duration_text) / divisions
                    except ValueError:
                        duration = 1.0

                    lyric_parts = []
                    for lyric in (x for x in item if local_name(x.tag) == "lyric"):
                        text_value = child_text(lyric, "text", "").strip()
                        if text_value:
                            lyric_parts.append(text_value)
                    lyric = " ".join(lyric_parts)
                    if lyric:
                        lyric_count += 1

                    order += 1
                    events.append(
                        NoteEvent(
                            measure=measure_no,
                            order=order,
                            pitch_value=pitch_value,
                            pitch_label=pitch_label,
                            lyric=lyric,
                            duration=duration,
                            is_rest=is_rest,
                        )
                    )

    metadata = {
        "format": root.attrib.get("version", "bilinmiyor"),
        "notes": note_count,
        "pitched": pitched_count,
        "rests": rest_count,
        "lyrics": lyric_count,
    }
    return events, metadata


def normalize_tr(text: str) -> str:
    text = text.casefold().replace("İ", "i").replace("I", "ı")
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[^\wçğıöşüâîû]+", "", text, flags=re.IGNORECASE)
    return text


def make_pitch_ranks(events: list[NoteEvent]) -> dict[float, int]:
    pitches = sorted({e.pitch_value for e in events if e.pitch_value is not None})
    return {pitch: i + 1 for i, pitch in enumerate(pitches)}


def parse_theme_lines(raw: str) -> dict[str, list[str]]:
    themes: dict[str, list[str]] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        theme, words = line.split(":", 1)
        theme = theme.strip()
        terms = [x.strip() for x in words.split(",") if x.strip()]
        if theme and terms:
            themes[theme] = terms
    return themes


def find_term_matches(
    events: list[NoteEvent],
    terms: list[str],
    ranks: dict[float, int],
) -> list[dict[str, Any]]:
    # MusicXML'de her hece ayrı bir <lyric> olabilir. Sözcük sınırı yoksa
    # eşleşme bitişik hecelerin birleştirilmesiyle tahmin edilir ve denetlenmelidir.
    lyric_events = [e for e in events if e.lyric and e.pitch_value is not None]
    normalized_terms = {normalize_tr(t): t for t in terms if normalize_tr(t)}
    matches: list[dict[str, Any]] = []

    for start in range(len(lyric_events)):
        joined = ""
        selected: list[NoteEvent] = []
        for end in range(start, min(start + 8, len(lyric_events))):
            # Ölçüler arasında ya da sözsüz notalar üzerinden otomatik atlama yapılmaz.
            if end > start and lyric_events[end].order != lyric_events[end - 1].order + 1:
                break
            selected.append(lyric_events[end])
            joined += normalize_tr(lyric_events[end].lyric)
            if joined in normalized_terms:
                original = normalized_terms[joined]
                for e in selected:
                    matches.append(
                        {
                            "Tema sözcüğü": original,
                            "Ölçü": e.measure,
                            "Nota sırası": e.order,
                            "Hece": e.lyric,
                            "Nota": e.pitch_label,
                            "Ses değeri": e.pitch_value,
                            "Derece": ranks[e.pitch_value],
                            "Süre (göreli)": e.duration,
                        }
                    )
                break
            if not any(term.startswith(joined) for term in normalized_terms):
                break

    # Aynı nota birden fazla olası sözcük eşleşmesinde yinelenirse koru;
    # tema/kelime bazında raporlama bunu görünür kılar.
    return matches


def load_interval_library(raw: str) -> list[dict[str, Any]]:
    if not raw.strip():
        return []
    data = json.loads(raw)
    if not isinstance(data, list):
        raise ValueError("Kütüphane JSON'u bir liste olmalıdır.")
    for item in data:
        if not {"name", "kind", "intervals_cents"} <= set(item):
            raise ValueError("Her kayıtta name, kind ve intervals_cents alanları bulunmalı.")
        if item["kind"] not in ("dörtlü", "beşli"):
            raise ValueError("kind alanı 'dörtlü' veya 'beşli' olmalı.")
    return data


def detect_transposed_patterns(
    pitch_values: list[float],
    library: list[dict[str, Any]],
    tolerance_cents: float = 35.0,
) -> list[str]:
    """Melodik bitişik notalarda aralık dizisiyle örüntü arar.
    Kütüphaneye yalnızca kaynakla doğrulanmış aralıklar eklenmelidir.
    """
    found = []
    if not library or len(pitch_values) < 2:
        return found

    cents = [p * 100 for p in pitch_values]
    for item in library:
        intervals = item["intervals_cents"]
        width = len(intervals) + 1
        for i in range(len(cents) - width + 1):
            segment = cents[i:i + width]
            observed = [round(segment[j + 1] - segment[j], 2) for j in range(width - 1)]
            if all(abs(a - b) <= tolerance_cents for a, b in zip(observed, intervals)):
                found.append(f"{item['name']} ({item['kind']}) — aktarılmış yapı eşleşmesi")
                break
    return found


uploaded = st.file_uploader("MusicXML dosyasını yükleyin", type=["musicxml", "xml"])

with st.expander("Makamsal dörtlü/beşli kütüphanesi (kaynakla doğrulanmış aralıklar)", expanded=False):
    st.write(
        "Şimdilik boş bırakılmıştır. Buraya her yapının kök perdeden bağımsız "
        "aralıklarını sent cinsinden gireceğiz. Böylece yapı başka perdeye aktarılsa "
        "da aralık örüntüsü tanınabilir."
    )
    library_default = """[
  {
    "name": "Örnek yapı adı — kaynak doğrulaması bekliyor",
    "kind": "dörtlü",
    "intervals_cents": [0, 200, 100]
  }
]"""
    st.caption(
        "Yukarıdaki örnek yalnızca JSON biçimini gösterir; gerçek makamsal veri değildir. "
        "Bilimsel analizde kullanmadan önce silin ve kaynakla doğrulanmış değerleri girin."
    )
    library_text = st.text_area(
        "Aralık kütüphanesi JSON",
        value="[]",
        height=120,
        help='Örnek biçim: [{"name":"...","kind":"beşli","intervals_cents":[...]}]',
    )

if uploaded is not None:
    try:
        events, metadata = parse_musicxml(uploaded)
        ranks = make_pitch_ranks(events)
        st.subheader("Dosya kontrolü")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Nota nesnesi", metadata["notes"])
        c2.metric("Ses içeren nota", metadata["pitched"])
        c3.metric("Sus", metadata["rests"])
        c4.metric("Söz/hece bağlantısı", metadata["lyrics"])

        if metadata["lyrics"] == 0:
            st.error("Dosyada okunabilir söz/hece bağlantısı bulunamadı.")
        else:
            st.info(
                "Söz/hece bağlantıları bulundu. Ancak bazı nota yazılımlarında "
                "kelime sınırları MusicXML'e açık biçimde aktarılmayabilir. "
                "Bulunan sözcük eşleşmelerini nota nota kontrol edin."
            )

        pitch_table = []
        for pitch, rank in ranks.items():
            label = next(e.pitch_label for e in events if e.pitch_value == pitch)
            pitch_table.append({"Geçici derece": rank, "Perde": label, "Sayısal değer": pitch})
        pitch_df = pd.DataFrame(pitch_table).sort_values("Geçici derece")
        st.subheader("Eserdeki perdelerin geçici pestten-tize sıralaması")
        st.dataframe(pitch_df, use_container_width=True, hide_index=True)

        st.subheader("Tematik sözcükler")
        st.write(
            "Her satıra bir tema yazın. İki nokta üst üste sonrasında o temaya ait "
            "aranacak kelimeleri virgülle ayırın. Bu aşamada tema ve sözcükleri araştırmacı belirler."
        )
        theme_text = st.text_area(
            "Tema: kelimeler",
            value="",
            height=100,
            placeholder="Örnek biçim — kendi akademik sınıflandırmanıza göre doldurun:\nYaratılış: adem, havva, yarattı\nİnanç: hak, Allah, peygamber",
        )
        themes = parse_theme_lines(theme_text)

        try:
            library = load_interval_library(library_text)
        except Exception as exc:
            st.error(f"Makamsal kütüphane biçimi okunamadı: {exc}")
            library = []

        all_results = []
        if st.button("Tematik ezgi analizini çalıştır", type="primary"):
            for theme, terms in themes.items():
                matches = find_term_matches(events, terms, ranks)
                if not matches:
                    st.warning(f"{theme}: Girilen sözcüklerle eşleşme bulunamadı.")
                    continue

                df = pd.DataFrame(matches)
                all_results.append((theme, df))
                degrees = df["Derece"].astype(float)
                durations = df["Süre (göreli)"].astype(float)
                arithmetic_mean = degrees.mean()
                weighted_mean = (degrees * durations).sum() / durations.sum() if durations.sum() else arithmetic_mean

                st.markdown(f"### {theme}")
                a, b, c = st.columns(3)
                a.metric("Eşleşen nota/hece", len(df))
                b.metric("Aritmetik ortalama", f"{arithmetic_mean:.2f}")
                c.metric("Süre ağırlıklı ortalama", f"{weighted_mean:.2f}")

                counts = df["Derece"].value_counts().sort_index()
                fig, ax = plt.subplots()
                ax.bar(counts.index.astype(str), counts.values)
                ax.set_xlabel("Geçici perde derecesi (pest → tiz)")
                ax.set_ylabel("Nota/hece sayısı")
                ax.set_title(f"{theme} teması — ezgisel derece dağılımı")
                st.pyplot(fig)
                plt.close(fig)

                st.write("Eşleşen nota/hece dökümü")
                st.dataframe(df, use_container_width=True, hide_index=True)

                # Melodik yapı eşleşmesi yalnızca kaynakla doğrulanmış kütüphane doluysa yapılır.
                pitch_sequence = df["Ses değeri"].astype(float).tolist()
                pattern_hits = detect_transposed_patterns(pitch_sequence, library)
                if pattern_hits:
                    st.write("Makamsal yapı adayları:", ", ".join(pattern_hits))
                else:
                    st.caption(
                        "Doğrulanmış dörtlü/beşli kütüphanesi boş veya bu tema verisinde "
                        "eşleşme yok. Makamsal yapı sonucu üretilmedi."
                    )

            if all_results:
                combined = pd.concat(
                    [df.assign(Tema=theme) for theme, df in all_results],
                    ignore_index=True,
                )
                st.download_button(
                    "Analiz tablosunu CSV indir",
                    combined.to_csv(index=False).encode("utf-8-sig"),
                    file_name="turku_tema_ezgi_analizi.csv",
                    mime="text/csv",
                )

        with st.expander("MusicXML'den okunan söz/hece ve nota listesi"):
            raw_rows = []
            for e in events:
                if e.pitch_value is not None or e.lyric:
                    raw_rows.append(
                        {
                            "Ölçü": e.measure,
                            "Nota sırası": e.order,
                            "Hece": e.lyric,
                            "Nota": e.pitch_label,
                            "Geçici derece": ranks.get(e.pitch_value, ""),
                            "Süre (göreli)": e.duration,
                            "Sus": e.is_rest,
                        }
                    )
            st.dataframe(pd.DataFrame(raw_rows), use_container_width=True, hide_index=True)

    except Exception as exc:
        st.exception(exc)
else:
    st.info("Başlamak için bir MusicXML dosyası yükleyin.")

st.divider()
st.caption(
    "Araştırma prototipi. Sonuçlar yayıma hazır bilimsel bulgu değildir; "
    "hece-kelime eşleşmeleri, makam perdeleri ve dörtlü/beşli aralıkları uzman denetimi gerektirir."
)
