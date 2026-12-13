import streamlit as st
import pandas as pd
import re
from io import BytesIO

st.set_page_config(page_title="TürküAnaliz", page_icon="🎼", layout="wide")
st.title("🎼 TürküAnaliz")
st.caption("Türk halk müziği eserlerinde tematik sözcük ve ezgisel konum analizi")

st.info(
    "Araştırmacı denetimli prototip: Sistem tematik sözcük adayları önerir; "
    "nihai sınıflandırma araştırmacı tarafından yapılmalıdır. Nota görseli otomatik okunmaz."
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
    match = re.fullmatch(r"([A-ZÇĞİÖŞÜ]+#?|[A-G]B?)(-?\d+)", s)
    if not match:
        raise ValueError(f"'{note}' okunamadı. Örnek: Si3, Do4, Fa#4 veya C4.")
    name, octave_text = match.groups()
    if name not in NOTE_BASE:
        raise ValueError(f"'{name}' nota adı tanınmadı.")
    return (int(octave_text) + 1) * 12 + NOTE_BASE[name]

DEFAULT_ROWS = [
    ("Sevgi / Aşk", "sevgi", "sevgi,sevgim,sevgiden,sevgiyi"),
    ("Sevgi / Aşk", "sevmek", "sevdim,sevdiğim,sevdiğini,seviyorum,severim,seversin"),
    ("Sevgi / Aşk", "aşk", "aşkın,aşkla,aşktan,aşkına,aşkım"),
    ("Sevgi / Aşk", "yâr", "yar,yârim,yarım,yâre,yare"),
    ("Sevgi / Aşk", "canan", "canan,cananı"),
    ("Sevgi / Aşk", "güzel", "güzelim,güzeli,güzele"),
    ("Ayrılık", "ayrılmak", "ayrıldım,ayrıldık,ayrılık,ayrılırsam"),
    ("Ayrılık", "gitmek", "gittin,gitti,gidiyorum,gideceğim"),
    ("Ayrılık", "terk", "terk,terk ettim"),
    ("Hasret", "özlemek", "özledim,özledik,özlerim,özlüyorum,özlemişim"),
    ("Hasret", "hasret", "hasret,hasretim,hasrete"),
    ("Hasret", "beklemek", "bekledim,beklerim,bekliyorum"),
    ("Gurbet", "gurbet", "gurbet,gurbette,gurbete"),
    ("Gurbet", "sıla", "sıla,sılam,sılaya"),
    ("Gurbet", "diyar", "diyar,diyarlar,diyarda"),
    ("Doğa", "dağ", "dağ,dağlar,dağda,dağlara"),
    ("Doğa", "çiçek", "çiçek,çiçeğim,çiçekler"),
    ("Doğa", "dere", "dere,dereler,derede"),
    ("Doğa", "turna", "turna,turnalar,turnam"),
    ("Doğa", "gül", "gül,güller,gülüm"),
    ("İnanç", "Allah", "allah,allahım"),
    ("İnanç", "hak", "hak,hakkın,hakka"),
    ("İnanç", "dua", "dua,duam,dualar"),
    ("İnanç", "pir", "pir,pirim"),
    ("İnanç", "semah", "semah,semaha"),
    ("Sabır", "sabır", "sabır,sabrettim,sabırlı"),
    ("Sabır", "dayanmak", "dayan,dayandım,dayanırım"),
    ("Ölüm", "ölüm", "ölüm,ölümü,ölümden"),
    ("Ölüm", "ölmek", "öldüm,öldü,ölürüm,ölmüş"),
    ("Ölüm", "ecel", "ecel,ecelim"),
    ("Ölüm", "mezar", "mezar,mezarım,mezara"),
]

def default_dictionary():
    return pd.DataFrame(DEFAULT_ROWS, columns=["Tema", "Ana sözcük", "Biçimler"])

def normalize_word(value):
    return str(value).strip().lower().replace("’", "'")

if "dictionary" not in st.session_state:
    st.session_state.dictionary = default_dictionary()

with st.sidebar:
    st.header("Eser bilgileri")
    title = st.text_input("Türkü adı", placeholder="Örn. İrafa Koydum Narı")
    compiler = st.text_input("Derleyen / kaynak")
    decision = st.text_input("Karar sesi", placeholder="Örn. Si")
    makam = st.text_input("Makam / ayak", placeholder="Örn. Segâh")
    st.caption("Makam ve ayak bilgisi araştırmacı tarafından girilir.")

st.subheader("1. Nota görseli")
image_file = st.file_uploader("Nota fotoğrafını yükleyin (arşiv amaçlı)", type=["png", "jpg", "jpeg", "webp"])
if image_file:
    st.image(image_file, caption=image_file.name, use_container_width=True)

st.subheader("2. Türkü sözleri")
lyrics = st.text_area("Türkü sözlerini girin", height=180, placeholder="Türkü sözlerini buraya yapıştırın...")

st.subheader("3. Genişletilebilir araştırmacı sözlüğü")
st.write(
    "Her satır bir ana sözcük/kavramdır. “Biçimler” alanına virgülle ayrılmış yazım ve çekim biçimlerini girin. "
    "Yeni satır ekleyebilir, tema veya sözcükleri değiştirebilirsiniz."
)

with st.expander("Sözlüğü düzenle / içe aktar / dışa aktar", expanded=True):
    uploaded_dict = st.file_uploader("Daha önce kaydettiğiniz sözlük CSV dosyasını yükleyin", type=["csv"], key="dict_upload")
    if uploaded_dict is not None:
        try:
            imported = pd.read_csv(uploaded_dict).fillna("")
            needed = {"Tema", "Ana sözcük", "Biçimler"}
            if needed.issubset(imported.columns):
                st.session_state.dictionary = imported[["Tema", "Ana sözcük", "Biçimler"]].copy()
                st.success("Sözlük içe aktarıldı. Aşağıdaki tabloyu kontrol edin.")
            else:
                st.error("CSV sütunları Tema, Ana sözcük, Biçimler olmalıdır.")
        except Exception as exc:
            st.error(f"Sözlük dosyası okunamadı: {exc}")

    edited_dictionary = st.data_editor(
        st.session_state.dictionary,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        column_config={
            "Tema": st.column_config.TextColumn("Tema", required=True),
            "Ana sözcük": st.column_config.TextColumn("Ana sözcük", required=True),
            "Biçimler": st.column_config.TextColumn("Biçimler (virgülle ayırın)"),
        },
        key="dictionary_editor"
    )
    if st.button("Sözlük değişikliklerini uygula", key="apply_dictionary"):
        clean = edited_dictionary.fillna("").copy()
        clean = clean[clean["Tema"].astype(str).str.strip().ne("") & clean["Ana sözcük"].astype(str).str.strip().ne("")]
        st.session_state.dictionary = clean.reset_index(drop=True)
        st.success("Sözlük bu oturum için güncellendi. Kalıcı saklamak için CSV olarak indirin.")
        st.rerun()

    st.download_button(
        "Mevcut sözlüğü CSV olarak indir",
        data=st.session_state.dictionary.to_csv(index=False).encode("utf-8-sig"),
        file_name="turkuanaliz_temasal_sozluk.csv",
        mime="text/csv"
    )

dictionary = st.session_state.dictionary.copy()
themes = sorted(dictionary["Tema"].dropna().astype(str).unique().tolist())
st.subheader("4. Tematik sözcük tespiti")
selected_themes = st.multiselect("Analiz edilecek temalar", themes, default=themes)

candidate_rows = []
if lyrics.strip():
    tokens = re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşüâîû’']+", lyrics.lower())
    token_set = set(normalize_word(x) for x in tokens)
    for _, row in dictionary.iterrows():
        theme = str(row["Tema"]).strip()
        if theme not in selected_themes:
            continue
        variants = [normalize_word(row["Ana sözcük"])]
        variants += [normalize_word(x) for x in str(row["Biçimler"]).split(",") if x.strip()]
        matches = sorted(token_set.intersection(set(variants)))
        # Çok sözcüklü ifadeler ayrıca tam metin içinde aranır.
        phrases = [v for v in variants if " " in v]
        for phrase in phrases:
            if phrase and phrase in lyrics.lower():
                matches.append(phrase)
        for found in sorted(set(matches)):
            candidate_rows.append({
                "Onay": True,
                "Tema": theme,
                "Ana sözcük": str(row["Ana sözcük"]),
                "Metinde bulunan biçim": found
            })

if candidate_rows:
    st.caption("Aşağıdaki eşleşmeler otomatik adaydır. Onay kutusunu araştırmacı değerlendirmesine göre değiştirin.")
    candidates_df = pd.DataFrame(candidate_rows)
    approved_df = st.data_editor(
        candidates_df,
        use_container_width=True,
        hide_index=True,
        disabled=["Tema", "Ana sözcük", "Metinde bulunan biçim"],
        column_config={"Onay": st.column_config.CheckboxColumn("Araştırmacı onayı")},
        key="candidate_editor"
    )
    st.download_button(
        "Tematik adayları CSV olarak indir",
        data=approved_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="turkuanaliz_tematik_adaylar.csv",
        mime="text/csv"
    )
elif lyrics.strip():
    st.warning("Seçilen temalarda sözlük eşleşmesi bulunamadı.")
else:
    st.caption("Tematik adayları görmek için önce türkü sözlerini girin.")

st.subheader("5. Hece–nota–süre eşleştirmesi")
st.markdown(
    "Her satır bir heceyi temsil eder. word sözcüğü, syllable heceyi, "
    "note notayı, duration süreyi belirtir."
)
example = (
    "word,syllable,note,duration\n"
    "sevdiğim,sev,Re4,1\n"
    "sevdiğim,di,Mi4,2\n"
    "sevdiğim,ğim,Sol4,3"
)
mapping_text = st.text_area("Eşleştirme tablosu (CSV)", value=example, height=150)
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

        df["midi"] = df["note"].apply(note_to_midi)
        unique_pitches = sorted(df["midi"].unique())
        rank_map = {pitch: i + 1 for i, pitch in enumerate(unique_pitches)}
        df["pitch_rank"] = df["midi"].map(rank_map)

        pitch_min, pitch_max = df["midi"].min(), df["midi"].max()
        pitch_range = pitch_max - pitch_min
        if pitch_range == 0:
            df["register"] = "Orta"
        else:
            lower_limit = pitch_min + pitch_range / 3
            upper_limit = pitch_min + 2 * pitch_range / 3
            def classify_register(pitch):
                if pitch <= lower_limit:
                    return "Pest"
                if pitch <= upper_limit:
                    return "Orta"
                return "Tiz"
            df["register"] = df["midi"].apply(classify_register)

        grouped = df.groupby("word", sort=False)
        word_summary = grouped.agg(
            **{"Toplam süre": ("duration", "sum"), "Hece sayısı": ("syllable", "count")}
        ).reset_index()
        weighted = (
            (df.assign(weighted=df["pitch_rank"] * df["duration"])
             .groupby("word")["weighted"].sum()
             / df.groupby("word")["duration"].sum())
        )
        word_summary["Süre ağırlıklı ortalama"] = word_summary["word"].map(weighted)

        register_duration = df.pivot_table(index="word", columns="register", values="duration", aggfunc="sum", fill_value=0)
        for category in ["Pest", "Orta", "Tiz"]:
            if category not in register_duration.columns:
                register_duration[category] = 0
        register_duration = register_duration[["Pest", "Orta", "Tiz"]]
        register_percent = register_duration.div(register_duration.sum(axis=1), axis=0) * 100
        register_percent.columns = [f"{x} (%)" for x in register_percent.columns]
        word_summary = word_summary.merge(register_percent.reset_index(), on="word", how="left")

        st.success("Hesaplama tamamlandı.")
        c1, c2, c3 = st.columns(3)
        c1.metric("Eşleştirilen hece", len(df))
        c2.metric("Farklı ses", len(unique_pitches))
        c3.metric("Makam / ayak", makam if makam else "Belirtilmedi")

        st.markdown("### Nota sıralaması")
        pitch_table = pd.DataFrame([
            {"Nota": next((n for n in df["note"] if note_to_midi(n) == p), str(p)),
             "Sayısal konum": rank_map[p], "Perde değeri": p}
            for p in unique_pitches
        ])
        st.dataframe(pitch_table, use_container_width=True, hide_index=True)

        st.markdown("### Hece bazında veri")
        display_cols = ["word", "syllable", "note", "duration", "pitch_rank", "register"]
        st.dataframe(df[display_cols], use_container_width=True, hide_index=True)

        st.markdown("### Sözcük bazında ezgisel analiz")
        st.dataframe(word_summary.round(3), use_container_width=True, hide_index=True)
        st.markdown("### Pest–Orta–Tiz dağılımı")
        st.bar_chart(word_summary.set_index("word")[["Pest (%)", "Orta (%)", "Tiz (%)"]])
        st.markdown("### Süre ağırlıklı ezgisel konum")
        st.bar_chart(word_summary.set_index("word")[["Süre ağırlıklı ortalama"]])

        # Tematik eşleştirme, yalnızca araştırmacının onayladığı adaylar üzerinden yapılır.
        if candidate_rows and "approved_df" in locals():
            approved = approved_df[approved_df["Onay"] == True]
            theme_rows = []
            for theme in selected_themes:
                accepted_terms = set(
                    normalize_word(x) for x in approved.loc[approved["Tema"] == theme, "Metinde bulunan biçim"]
                )
                subset = df[df["word"].astype(str).map(normalize_word).isin(accepted_terms)]
                if not subset.empty:
                    avg = (subset["pitch_rank"] * subset["duration"]).sum() / subset["duration"].sum()
                    theme_rows.append({
                        "Tema": theme,
                        "Süre ağırlıklı ortalama": avg,
                        "Toplam süre": subset["duration"].sum(),
                        "Hece sayısı": len(subset)
                    })
            if theme_rows:
                st.markdown("### Onaylanan sözcüklere göre tema karşılaştırması")
                st.dataframe(pd.DataFrame(theme_rows).round(3), use_container_width=True, hide_index=True)

        st.download_button(
            "Hece–nota analiz tablosunu CSV olarak indir",
            data=df[display_cols].to_csv(index=False).encode("utf-8-sig"),
            file_name="turkuanaliz_hece_nota_analizi.csv",
            mime="text/csv"
        )
        st.caption(
            "Yöntem notu: Perde sıralaması eser içindeki farklı seslere göre oluşturulur. "
            "Pest–orta–tiz bölgeleri eserin en pest ve en tiz perdeleri arasındaki aralığın "
            "üçe bölünmesiyle belirlenir. Sonuçlar araştırmacı denetimi gerektirir."
        )
    except Exception as exc:
        st.error(f"Veri okunamadı veya hesaplanamadı: {exc}")

st.divider()
st.caption("TürküAnaliz · Araştırmacı denetimli prototip · Bilimsel sonuçlar için veri ve sınıflandırma kontrolü gereklidir.")
