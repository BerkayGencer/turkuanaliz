
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import re
from io import BytesIO

st.set_page_config(page_title="TürküAnaliz", page_icon="🎼", layout="wide")

st.title("🎼 TürküAnaliz")
st.caption("Türk halk müziği eserlerinde tematik sözcük ve ezgisel konum analizi — ilk prototip")

st.info(
    "Bu sürüm araştırmacı denetimli bir prototiptir. Nota görselini arşivler "
    "ve görüntüler; notaları/heceleri otomatik okumaz."
)

NOTE_BASE = {
    "C": 0, "DO": 0, "C#": 1, "DO#": 1, "DB": 1,
    "D": 2, "RE": 2, "D#": 3, "RE#": 3, "EB": 3,
    "E": 4, "MI": 4, "F": 5, "FA": 5,
    "F#": 6, "FA#": 6, "GB": 6, "G": 7, "SOL": 7,
    "G#": 8, "SOL#": 8, "AB": 8, "A": 9, "LA": 9,
    "A#": 10, "LA#": 10, "BB": 10, "B": 11, "SI": 11, "H": 11,
}

def note_to_midi(note):
    if not isinstance(note, str):
        raise ValueError("Nota metin olmalıdır.")

    s = note.strip().upper().replace("♯", "#").replace("♭", "B")
    m = re.fullmatch(r"([A-ZÇĞİÖŞÜ]+#?|[A-G]B?)(-?\d+)", s)

    if not m:
        raise ValueError(
            f"'{note}' okunamadı. Örnek: Si3, Do4, Fa#4 veya C4."
        )

    name, octave_text = m.groups()

    if name not in NOTE_BASE:
        raise ValueError(f"'{name}' nota adı tanınmadı.")

    octave = int(octave_text)
    return (octave + 1) * 12 + NOTE_BASE[name]


THEMES = {
    "Sevgi / Aşk": [
        "sevgi", "aşk", "sevdim", "sevdiğim", "seviyorum",
        "severim", "yâr", "yar", "canan", "canım",
        "gül yüzlüm", "güzelim", "maşuk"
    ],
    "Ayrılık": [
        "ayrılık", "ayrıldım", "ayrıldık", "elveda",
        "gittin", "gitti", "terk"
    ],
    "Hasret": [
        "hasret", "özlem", "özledim", "özledik",
        "bekledim", "beklerim"
    ],
    "Gurbet": ["gurbet", "sıla", "diyar", "yabancı", "elden"],
    "Doğa": ["dağ", "çiçek", "dere", "ırmak", "su", "turna", "gül", "orman"],
    "İnanç": ["allah", "hak", "pir", "semah", "nefes", "ilahî", "ilahi", "dua"],
    "Sabır": ["sabır", "sabrettim", "dayan", "dayandım", "katlandım"],
    "Ölüm": ["ölüm", "öldüm", "mezar", "toprak", "kefen", "ecel"],
}


with st.sidebar:
    st.header("Eser bilgileri")
    title = st.text_input("Türkü adı", placeholder="Örn. İrafa Koydum Narı")
    compiler = st.text_input("Derleyen / kaynak")
    decision = st.text_input("Karar sesi", placeholder="Örn. Si")
    makam = st.text_input("Makam / ayak", placeholder="Örn. Segâh")
    st.caption("Makam ve ayak bilgisi araştırmacı tarafından girilir.")


left, right = st.columns(2)

with left:
    st.subheader("1. Nota görseli")
    image_file = st.file_uploader(
        "Nota fotoğrafını yükleyin",
        type=["png", "jpg", "jpeg", "webp"]
    )
    if image_file:
        st.image(image_file, caption=image_file.name, use_container_width=True)

with right:
    st.subheader("2. Türkü sözleri")
    lyrics = st.text_area(
        "Sözleri girin",
        height=220,
        placeholder="Türkü sözlerini buraya yapıştırın..."
    )


st.subheader("3. Tematik sözcük tespiti")

selected_themes = st.multiselect(
    "Analiz edilecek temalar",
    list(THEMES.keys()),
    default=["Sevgi / Aşk"]
)

if lyrics.strip():
    words = re.findall(
        r"[A-Za-zÇĞİÖŞÜçğıöşüâîû]+",
        lyrics.lower()
    )
    found = []

    for theme in selected_themes:
        for term in THEMES[theme]:
            term_norm = term.lower()

            if " " in term_norm:
                if term_norm in lyrics.lower():
                    found.append({
                        "Tema": theme,
                        "Sözcük/ifade": term,
                        "Eşleşme": "Bulundu"
                    })
            elif term_norm in words:
                found.append({
                    "Tema": theme,
                    "Sözcük/ifade": term,
                    "Eşleşme": "Bulundu"
                })

    if found:
        st.dataframe(
            pd.DataFrame(found).drop_duplicates(),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.warning("Seçilen temalar için eşleşme bulunamadı.")


st.subheader("4. Hece–nota–süre eşleştirmesi")

st.markdown(
    "Her satır bir heceyi temsil eder. word sözcüğü, syllable heceyi, "
    "note notayı, duration süreyi belirtir."
)

example = (
    "word,syllable,note,duration\n"
    "sevdiğim,sev,Re4,1\n"
    "sevdiğim,di,Mi4,2\n"
    "sevdiğim,ğim,Sol4,3\n"
    "yâr,yâr,Do4,2"
)

mapping_text = st.text_area(
    "Eşleştirme tablosu (CSV)",
    value=example,
    height=150
)

st.caption("Nota örnekleri: Si3, Do4, Fa#4 veya C4.")


if st.button("Analizi hesapla", type="primary"):

    try:
        df = pd.read_csv(BytesIO(mapping_text.encode("utf-8")))

        required = {"word", "syllable", "note", "duration"}

        if not required.issubset(df.columns):
            st.error("CSV başlıkları word, syllable, note, duration olmalıdır.")
            st.stop()

        df["duration"] = pd.to_numeric(df["duration"], errors="raise")

        if df.empty:
            st.error("Analiz tablosu boş.")
            st.stop()

        if (df["duration"] <= 0).any():
            st.error("Süre değerleri sıfırdan büyük olmalıdır.")
            st.stop()

        if df[["word", "syllable", "note"]].isna().any().any():
            st.error("Sözcük, hece ve nota alanları boş bırakılamaz.")
            st.stop()

        df["midi"] = df["note"].apply(note_to_midi)

        unique_pitches = sorted(df["midi"].unique())

        rank_map = {
            pitch: i + 1
            for i, pitch in enumerate(unique_pitches)
        }

        df["pitch_rank"] = df["midi"].map(rank_map)

        # Pest - Orta - Tiz sınıflandırması
        pitch_min = df["midi"].min()
        pitch_max = df["midi"].max()
        pitch_range = pitch_max - pitch_min

        if pitch_range == 0:
            df["register"] = "Orta"
        else:
            lower_limit = pitch_min + pitch_range / 3
            upper_limit = pitch_min + 2 * pitch_range / 3

            def classify_register(pitch):
                if pitch <= lower_limit:
                    return "Pest"
                elif pitch <= upper_limit:
                    return "Orta"
                return "Tiz"

            df["register"] = df["midi"].apply(classify_register)

        # Sözcüklerin süre ağırlıklı analizi
        word_summary = (
            df.groupby("word")
            .apply(
                lambda g: pd.Series({
                    "Süre ağırlıklı ortalama": (
                        g["pitch_rank"] * g["duration"]
                    ).sum() / g["duration"].sum(),
                    "Toplam süre": g["duration"].sum(),
                    "Hece sayısı": len(g)
                }),
                include_groups=False
            )
            .reset_index()
        )

        # Pest - Orta - Tiz süre dağılımı
        register_order = ["Pest", "Orta", "Tiz"]

        register_duration = df.pivot_table(
            index="word",
            columns="register",
            values="duration",
            aggfunc="sum",
            fill_value=0
        )

        for category in register_order:
            if category not in register_duration.columns:
                register_duration[category] = 0

        register_duration = register_duration[register_order]

        register_percent = (
            register_duration.div(
                register_duration.sum(axis=1), axis=0
            ) * 100
        )

        register_percent.columns = [
            f"{category} (%)"
            for category in register_order
        ]

        word_summary = word_summary.merge(
            register_percent.reset_index(),
            on="word",
            how="left"
        )

        st.success("Hesaplama tamamlandı.")

        c1, c2, c3 = st.columns(3)
        c1.metric("Eşleştirilen hece", len(df))
        c2.metric("Farklı ses", len(unique_pitches))
        c3.metric("Makam / ayak", makam if makam else "Belirtilmedi")

        st.markdown("### Nota sıralaması")

        pitch_table = pd.DataFrame([
            {
                "Nota": next(
                    (n for n in df["note"]
                     if note_to_midi(n) == p),
                    str(p)
                ),
                "Sayısal konum": rank_map[p],
                "Perde değeri": p
            }
            for p in unique_pitches
        ])

        st.dataframe(
            pitch_table,
            use_container_width=True,
            hide_index=True
        )

        st.markdown("### Hece bazında veri")

        display_cols = [
            "word", "syllable", "note",
            "duration", "pitch_rank", "register"
        ]

        st.dataframe(
            df[display_cols],
            use_container_width=True,
            hide_index=True
        )

        st.markdown("### Sözcük bazında ezgisel analiz")

        st.dataframe(
            word_summary.round(3),
            use_container_width=True,
            hide_index=True
        )

        st.markdown("### Pest–Orta–Tiz dağılımı")

        register_chart = word_summary.set_index("word")[
            ["Pest (%)", "Orta (%)", "Tiz (%)"]
        ]

        st.bar_chart(register_chart)

        st.markdown("### Süre ağırlıklı ezgisel konum")

        chart_df = word_summary.set_index("word")[
            ["Süre ağırlıklı ortalama"]
        ]

        st.bar_chart(chart_df)

        # Tema analizi
        def themes_for_word(word):
            w = str(word).lower().strip()
            result = []

            for theme in selected_themes:
                if w in [x.lower() for x in THEMES[theme]]:
                    result.append(theme)

            return result

        df["themes"] = df["word"].apply(themes_for_word)

        theme_rows = []

        for theme in selected_themes:
            terms = [x.lower() for x in THEMES[theme]]

            subset = df[
                df["word"].astype(str).str.lower().isin(terms)
            ]

            if not subset.empty:
                avg = (
                    subset["pitch_rank"] * subset["duration"]
                ).sum() / subset["duration"].sum()

                theme_rows.append({
                    "Tema": theme,
                    "Süre ağırlıklı ortalama": avg,
                    "Toplam süre": subset["duration"].sum(),
                    "Hece sayısı": len(subset)
                })

        if theme_rows:
            st.markdown("### Tema bazında karşılaştırma")
            tdf = pd.DataFrame(theme_rows)

            st.dataframe(
                tdf.round(3),
                use_container_width=True,
                hide_index=True
            )

        st.download_button(
            "Analiz tablosunu CSV olarak indir",
            data=df[display_cols].to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="turkuanaliz_hece_nota_analizi.csv",
            mime="text/csv"
        )

        st.caption(
            "Yöntem notu: Perde sıralaması eser içindeki farklı seslere "
            "göre oluşturulur. Pest–orta–tiz bölgeleri ise eserin en pest "
            "ve en tiz perdeleri arasındaki aralığın üçe bölünmesiyle "
            "belirlenir. Sonuçlar araştırmacı denetimi gerektirir."
        )

    except Exception as exc:
        st.error(f"Veri okunamadı veya hesaplanamadı: {exc}")


st.divider()
st.caption(
    "TürküAnaliz MVP · Araştırmacı denetimli prototip · "
    "Bilimsel sonuçlar için veri ve sınıflandırma kontrolü gereklidir."
)
