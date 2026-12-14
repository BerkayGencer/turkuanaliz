import streamlit as st
import pandas as pd
import re
import unicodedata
from io import BytesIO

st.set_page_config(page_title="TürküAnaliz", page_icon="🎼", layout="wide")
st.title("🎼 TürküAnaliz")
st.caption("Türk halk müziği eserlerinde tematik sözcük ve ezgisel konum analizi")

st.info(
    "Bu sürüm araştırmacı denetimli bir prototiptir. Sözcük eşleşmeleri "
    "yalnızca aday gösterir; tematik anlamı araştırmacı bağlam içinde doğrular. "
    "Nota görseli otomatik okunmaz."
)

# ------------------------------------------------------------
# 1. Nota dönüştürme
# ------------------------------------------------------------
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
        raise ValueError(f"'{note}' okunamadı. Örnek: Si3, Do4, Fa#4 veya C4.")
    name, octave_text = m.groups()
    if name not in NOTE_BASE:
        raise ValueError(f"'{name}' nota adı tanınmadı.")
    return (int(octave_text) + 1) * 12 + NOTE_BASE[name]

# ------------------------------------------------------------
# 2. Türkçe sözcük normalizasyonu
# ------------------------------------------------------------
def normalize_text(value):
    """Büyük/küçük harf, Türkçe I/İ ve şapkalı harf farklılıklarını sadeleştirir."""
    value = str(value).replace("İ", "i").replace("I", "ı")
    value = value.lower().replace("ı", "i")
    value = unicodedata.normalize("NFKD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return value

def tokenize(value):
    return re.findall(r"[a-z0-9]+", normalize_text(value))

# ------------------------------------------------------------
# 3. Araştırmacı sözlüğü
# Her satır: tema, ana sözcük, virgülle ayrılmış biçimler
# ------------------------------------------------------------
DEFAULT_ROWS = [
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "sevgi", "Biçimler": "sevgi, sevgim, sevgisi, sevdi, sevdim, sevdiğim, sevdiğini, seviyorum, severim, seversin, sevilen"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "aşk", "Biçimler": "aşk, aşkı, aşkım, aşkın, aşkla, aşkına, aşktan"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "yanmak", "Biçimler": "yanarım, yanarsın, yandım, yanıyorum"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "yâr", "Biçimler": "yâr, yârim, yârin, yar, yarim, yarin"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "canan", "Biçimler": "canan, cananı"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "güzel", "Biçimler": "güzelim, güzel, güzeli"},
    {"Tema": "Ayrılık", "Ana sözcük": "ayrılık", "Biçimler": "ayrılık, ayrıldım, ayrıldık, ayrılığın"},
    {"Tema": "Ayrılık", "Ana sözcük": "gitmek", "Biçimler": "gittin, gitti, gittim, gidiyorum, gideceğim"},
    {"Tema": "Ayrılık", "Ana sözcük": "elveda", "Biçimler": "elveda"},
    {"Tema": "Hasret", "Ana sözcük": "hasret", "Biçimler": "hasret, hasretim, hasretin"},
    {"Tema": "Hasret", "Ana sözcük": "özlemek", "Biçimler": "özlem, özledim, özledik, özlüyorum, özlemişim"},
    {"Tema": "Hasret", "Ana sözcük": "beklemek", "Biçimler": "bekledim, beklerim, bekliyorum, bekle"},
    {"Tema": "Gurbet", "Ana sözcük": "gurbet", "Biçimler": "gurbet, gurbette, gurbetin"},
    {"Tema": "Gurbet", "Ana sözcük": "sıla", "Biçimler": "sıla, sılam"},
    {"Tema": "Gurbet", "Ana sözcük": "diyar", "Biçimler": "diyar, diyarlar"},
    {"Tema": "Doğa", "Ana sözcük": "dağ", "Biçimler": "dağ, dağlar, dağım"},
    {"Tema": "Doğa", "Ana sözcük": "çiçek", "Biçimler": "çiçek, çiçeğim, çiçekler"},
    {"Tema": "Doğa", "Ana sözcük": "dere", "Biçimler": "dere, dereler"},
    {"Tema": "Doğa", "Ana sözcük": "turna", "Biçimler": "turna, turnalar"},
    {"Tema": "Doğa", "Ana sözcük": "gül", "Biçimler": "gül, güller, gülüm"},
    {"Tema": "İnanç", "Ana sözcük": "Allah", "Biçimler": "allah, allahım"},
    {"Tema": "İnanç", "Ana sözcük": "Hak", "Biçimler": "hak, hakk, hakka"},
    {"Tema": "İnanç", "Ana sözcük": "pir", "Biçimler": "pir, pirim"},
    {"Tema": "İnanç", "Ana sözcük": "semah", "Biçimler": "semah, semahı"},
    {"Tema": "İnanç", "Ana sözcük": "nefes", "Biçimler": "nefes, nefesi"},
    {"Tema": "İnanç", "Ana sözcük": "dua", "Biçimler": "dua, duam, dualar"},
    {"Tema": "Sabır", "Ana sözcük": "sabır", "Biçimler": "sabır, sabrettim, sabrederim, sabırlı"},
    {"Tema": "Sabır", "Ana sözcük": "dayanmak", "Biçimler": "dayan, dayandım, dayanırım, dayanamadım"},
    {"Tema": "Ölüm", "Ana sözcük": "ölüm", "Biçimler": "ölüm, ölüme, ölümüm"},
    {"Tema": "Ölüm", "Ana sözcük": "ölmek", "Biçimler": "öldüm, öldü, ölüyorum"},
    {"Tema": "Ölüm", "Ana sözcük": "mezar", "Biçimler": "mezar, mezarım, mezarlar"},
    {"Tema": "Ölüm", "Ana sözcük": "ecel", "Biçimler": "ecel, ecelim"},
]

if "dictionary_df" not in st.session_state:
    st.session_state.dictionary_df = pd.DataFrame(DEFAULT_ROWS)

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
    image_file = st.file_uploader("Nota fotoğrafını yükleyin", type=["png", "jpg", "jpeg", "webp"])
    if image_file:
        st.image(image_file, caption=image_file.name, use_container_width=True)

with right:
    st.subheader("2. Türkü sözleri")
    lyrics = st.text_area(
        "Sözleri girin",
        height=220,
        placeholder="Türkü sözlerini buraya yapıştırın...",
        key="lyrics_input"
    )

# ------------------------------------------------------------
# 4. Sözlük yönetimi ve içe/dışa aktarma
# ------------------------------------------------------------
st.subheader("3. Araştırmacı sözlüğü")
st.caption(
    "Her satırda bir tema ve ana sözcük bulunur. 'Biçimler' alanına "
    "virgülle ayırarak ekli biçimleri yazın. Eşleştirme aday üretir; "
    "sözcüğün bağlamdaki tematik işlevini araştırmacı kararlaştırır."
)

upload_col, download_col = st.columns(2)
with upload_col:
    dict_upload = st.file_uploader("Önceden kaydettiğiniz sözlük CSV dosyasını yükleyin", type=["csv"], key="dict_upload")
    if dict_upload is not None:
        try:
            loaded = pd.read_csv(dict_upload, encoding="utf-8-sig")
            needed = {"Tema", "Ana sözcük", "Biçimler"}
            if needed.issubset(loaded.columns):
                st.session_state.dictionary_df = loaded[list(needed)].fillna("")
                st.success("Sözlük yüklendi. Aşağıdaki tabloda kontrol edip uygulayın.")
            else:
                st.error("CSV sütunları Tema, Ana sözcük ve Biçimler olmalıdır.")
        except Exception as exc:
            st.error(f"Sözlük dosyası okunamadı: {exc}")

edited_dictionary = st.data_editor(
    st.session_state.dictionary_df,
    num_rows="dynamic",
    use_container_width=True,
    hide_index=True,
    key="dictionary_editor"
)
if st.button("Sözlük değişikliklerini uygula"):
    st.session_state.dictionary_df = edited_dictionary.copy()
    st.success("Sözlük bu oturum için güncellendi. Kalıcı saklamak için CSV olarak indirin.")

with download_col:
    st.download_button(
        "Sözlüğü CSV olarak indir",
        data=st.session_state.dictionary_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="turkuanaliz_arastirmaci_sozlugu.csv",
        mime="text/csv"
    )

# ------------------------------------------------------------
# 5. Tematik aday tespiti - tüm temalar taranır
# ------------------------------------------------------------
st.subheader("4. Tematik sözcük tespiti")
if lyrics.strip():
    lyric_tokens = tokenize(lyrics)
    token_counts = {}
    for token in lyric_tokens:
        token_counts[token] = token_counts.get(token, 0) + 1

    candidates = []
    dictionary = st.session_state.dictionary_df.fillna("")
    for _, row in dictionary.iterrows():
        theme = str(row.get("Tema", "")).strip()
        main_word = str(row.get("Ana sözcük", "")).strip()
        forms = [x.strip() for x in str(row.get("Biçimler", "")).split(",") if x.strip()]
        forms = list(dict.fromkeys(forms + ([main_word] if main_word else [])))
        for form in forms:
            normalized_form_tokens = tokenize(form)
            if not normalized_form_tokens:
                continue
            if len(normalized_form_tokens) == 1:
                form_norm = normalized_form_tokens[0]
                count = token_counts.get(form_norm, 0)
                if count:
                    candidates.append({
                        "Onay": False,
                        "Tema": theme,
                        "Ana sözcük": main_word,
                        "Metinde bulunan biçim": form,
                        "Geçiş sayısı": count
                    })
            else:
                # Çok sözcüklü ifadelerde ardışık token dizisi aranır.
                n = len(normalized_form_tokens)
                count = sum(
                    1 for i in range(len(lyric_tokens) - n + 1)
                    if lyric_tokens[i:i+n] == normalized_form_tokens
                )
                if count:
                    candidates.append({
                        "Onay": False,
                        "Tema": theme,
                        "Ana sözcük": main_word,
                        "Metinde bulunan biçim": form,
                        "Geçiş sayısı": count
                    })

    if candidates:
        candidate_df = pd.DataFrame(candidates).drop_duplicates(
            subset=["Tema", "Ana sözcük", "Metinde bulunan biçim"]
        ).reset_index(drop=True)
        st.write("Aşağıdaki liste otomatik sınıflandırma değil, sözlük temelli aday listesidir.")
        approved_df = st.data_editor(
            candidate_df,
            use_container_width=True,
            hide_index=True,
            disabled=["Tema", "Ana sözcük", "Metinde bulunan biçim", "Geçiş sayısı"],
            key="candidate_editor"
        )
        if st.button("Araştırmacı onaylarını kaydet"):
            st.session_state.approved_candidates = approved_df[approved_df["Onay"]].copy()
            st.success(f"{len(st.session_state.approved_candidates)} eşleşme araştırmacı tarafından onaylandı.")
        if "approved_candidates" in st.session_state and not st.session_state.approved_candidates.empty:
            st.markdown("**Onaylanmış eşleşmeler**")
            st.dataframe(st.session_state.approved_candidates, use_container_width=True, hide_index=True)
    else:
        st.warning("Sözlükteki biçimlerle eşleşme bulunamadı.")
else:
    st.caption("Tematik sözcük taraması için önce türkü sözlerini girin.")

# ------------------------------------------------------------
# 6. Hece-nota-süre eşleştirmesi ve ezgisel analiz
# ------------------------------------------------------------
st.subheader("5. Hece–nota–süre eşleştirmesi")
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
mapping_text = st.text_area("Eşleştirme tablosu (CSV)", value=example, height=150)
st.caption("Nota örnekleri: Si3, Do4, Fa#4 veya C4.")

if st.button("Ezgi analizini hesapla", type="primary"):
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

        word_summary = df.groupby("word").apply(
            lambda g: pd.Series({
                "Süre ağırlıklı ortalama": (g["pitch_rank"] * g["duration"]).sum() / g["duration"].sum(),
                "Toplam süre": g["duration"].sum(),
                "Hece sayısı": len(g)
            })
        ).reset_index()

        register_order = ["Pest", "Orta", "Tiz"]
        register_duration = df.pivot_table(
            index="word", columns="register", values="duration",
            aggfunc="sum", fill_value=0
        )
        for category in register_order:
            if category not in register_duration.columns:
                register_duration[category] = 0
        register_duration = register_duration[register_order]
        register_percent = register_duration.div(register_duration.sum(axis=1), axis=0) * 100
        register_percent.columns = [f"{category} (%)" for category in register_order]
        word_summary = word_summary.merge(register_percent.reset_index(), on="word", how="left")

        st.success("Hesaplama tamamlandı.")
        c1, c2, c3 = st.columns(3)
        c1.metric("Eşleştirilen hece", len(df))
        c2.metric("Farklı ses", len(unique_pitches))
        c3.metric("Makam / ayak", makam if makam else "Belirtilmedi")

        st.markdown("### Nota sıralaması")
        pitch_table = pd.DataFrame([
            {
                "Nota": next((n for n in df["note"] if note_to_midi(n) == p), str(p)),
                "Sayısal konum": rank_map[p],
                "Perde değeri": p
            } for p in unique_pitches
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

        st.download_button(
            "Hece-nota analiz tablosunu CSV olarak indir",
            data=df[display_cols].to_csv(index=False).encode("utf-8-sig"),
            file_name="turkuanaliz_hece_nota_analizi.csv",
            mime="text/csv"
        )
        st.caption(
            "Yöntem notu: Perde sıralaması eser içindeki farklı seslere göre oluşturulur. "
            "Pest–orta–tiz bölgeleri eserin en pest ve en tiz perdeleri arasındaki "
            "aralığın üçe bölünmesiyle belirlenir. Eserler arası karşılaştırmada "
            "bu sıra değerleri tek başına kullanılmamalıdır."
        )
    except Exception as exc:
        st.error(f"Veri okunamadı veya hesaplanamadı: {exc}")

st.divider()
st.caption(
    "TürküAnaliz MVP · Araştırmacı denetimli prototip · "
    "Bilimsel sonuçlar için veri, sözlük ve bağlamsal sınıflandırma kontrolü gereklidir."
)
