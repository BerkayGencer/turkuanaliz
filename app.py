from io import BytesIO
import re
import unicodedata
import pandas as pd
import streamlit as st

st.set_page_config(page_title="TürküAnaliz", page_icon="🎼", layout="wide")
st.title("🎼 TürküAnaliz")
st.caption("Türk halk müziği eserlerinde tematik sözcük ve ezgisel konum analizi")

st.info(
    "Bu sürüm araştırmacı denetimli bir prototiptir. Sözcük eşleşmeleri "
    "yalnızca aday gösterir; tematik anlamı araştırmacı bağlam içinde doğrular. "
    "Nota görseli otomatik okunmaz. Melizm (tek heceye birden fazla nota) "
    "için hece sütununa '~' yazılabilir."
)

# ------------------------------------------------------------
# 1. Nota dönüştürme ve karar sesi mesafesi
# ------------------------------------------------------------
NOTE_BASE = {
    "C": 0, "DO": 0, "C#": 1, "DO#": 1, "DB": 1,
    "D": 2, "RE": 2, "D#": 3, "RE#": 3, "EB": 3,
    "E": 4, "MI": 4, "F": 5, "FA": 5,
    "F#": 6, "FA#": 6, "GB": 6, "G": 7, "SOL": 7,
    "G#": 8, "SOL#": 8, "AB": 8, "A": 9, "LA": 9,
    "A#": 10, "LA#": 10, "BB": 10, "B": 11, "SI": 11, "H": 11,
}


def note_to_midi(note: str) -> int:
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
def normalize_text(value: object) -> str:
    """Büyük/küçük harf, Türkçe I/İ ve şapkalı harf farklılıklarını sadeleştirir."""
    text = str(value).replace("İ", "i").replace("I", "ı")
    text = text.lower().replace("ı", "i")
    text = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def tokenize(value: object) -> list[str]:
    return re.findall(r"[a-z0-9]+", normalize_text(value))


# ------------------------------------------------------------
# 3. Varsayılan araştırmacı sözlüğü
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
if "loaded_dict_signature" not in st.session_state:
    st.session_state.loaded_dict_signature = None

# ------------------------------------------------------------
# Kenar çubuğu: Eser ve makam bilgileri
# ------------------------------------------------------------
with st.sidebar:
    st.header("Eser bilgileri")
    title = st.text_input("Türkü adı", placeholder="Örn. İrafa Koydum Narı")
    compiler = st.text_input("Derleyen / kaynak")
    decision_note = st.text_input("Karar sesi (opsiyonel)", placeholder="Örn. La3 veya Si3")
    makam = st.text_input("Makam / ayak", placeholder="Örn. Segâh veya Kerem Ayağı")
    st.caption("Karar sesine oktav eklenirse (ör. La3) yarım ton cinsinden uzaklık hesaplanır.")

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
        key="lyrics_input",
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
    dict_upload = st.file_uploader(
        "Önceden kaydettiğiniz sözlük CSV dosyasını yükleyin",
        type=["csv"],
        key="dict_upload",
    )
    if dict_upload is not None:
        file_sig = (dict_upload.name, dict_upload.size)
        if file_sig != st.session_state.loaded_dict_signature:
            try:
                loaded = pd.read_csv(dict_upload, encoding="utf-8-sig")
                needed = {"Tema", "Ana sözcük", "Biçimler"}
                if needed.issubset(loaded.columns):
                    st.session_state.dictionary_df = loaded[list(needed)].fillna("")
                    st.session_state.loaded_dict_signature = file_sig
                    st.success("Sözlük yüklendi. Tabloyu inceleyip düzenleyebilirsiniz.")
                else:
                    st.error("CSV sütunları Tema, Ana sözcük ve Biçimler olmalıdır.")
            except Exception as exc:
                st.error(f"Sözlük dosyası okunamadı: {exc}")

edited_dictionary = st.data_editor(
    st.session_state.dictionary_df,
    num_rows="dynamic",
    use_container_width=True,
    hide_index=True,
    key="dictionary_editor",
)
if st.button("Sözlük değişikliklerini uygula"):
    st.session_state.dictionary_df = edited_dictionary.copy()
    st.success("Sözlük bu oturum için güncellendi. Kalıcı saklamak için CSV olarak indirin.")

with download_col:
    st.download_button(
        "Sözlüğü CSV olarak indir",
        data=st.session_state.dictionary_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="turkuanaliz_arastirmaci_sozlugu.csv",
        mime="text/csv",
    )

# ------------------------------------------------------------
# 5. Tematik aday tespiti
# ------------------------------------------------------------
st.subheader("4. Tematik sözcük tespiti")
if lyrics.strip():
    lyric_tokens = tokenize(lyrics)
    token_counts: dict[str, int] = {}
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
                count = token_counts.get(normalized_form_tokens[0], 0)
            else:
                n = len(normalized_form_tokens)
                count = sum(
                    1
                    for i in range(len(lyric_tokens) - n + 1)
                    if lyric_tokens[i : i + n] == normalized_form_tokens
                )
            if count:
                candidates.append({
                    "Onay": False,
                    "Tema": theme,
                    "Ana sözcük": main_word,
                    "Metinde bulunan biçim": form,
                    "Geçiş sayısı": count,
                })

    if candidates:
        candidate_df = (
            pd.DataFrame(candidates)
            .drop_duplicates(subset=["Tema", "Ana sözcük", "Metinde bulunan biçim"])
            .reset_index(drop=True)
        )
        st.write("Aşağıdaki liste otomatik sınıflandırma değil, sözlük temelli aday listesidir.")
        approved_df = st.data_editor(
            candidate_df,
            use_container_width=True,
            hide_index=True,
            disabled=["Tema", "Ana sözcük", "Metinde bulunan biçim", "Geçiş sayısı"],
            key="candidate_editor",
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
st.subheader("5. Hece–nota–süre eşleştirmesi ve ezgisel analiz")
st.markdown(
    "Her satır bir heceyi veya melizm devam notasını temsil eder. "
    "`occurrence` (opsiyonel) aynı sözcüğün eserdeki farklı geçişlerini ayırır (örn. 1, 2). "
    "Melizm devam notalarında `syllable` alanına `~` yazabilirsiniz."
)
example = (
    "occurrence,word,syllable,note,duration\n"
    "1,sevdiğim,sev,Re4,1\n"
    "1,sevdiğim,di,Mi4,2\n"
    "1,sevdiğim,ğim,Sol4,3\n"
    "1,yâr,yâr,La4,2\n"
    "1,yâr,~,Sol4,2"
)
mapping_text = st.text_area("Eşleştirme tablosu (CSV)", value=example, height=160)
st.caption("Nota örnekleri: Si3, Do4, Fa#4 veya C4.")

if st.button("Ezgi analizini hesapla", type="primary"):
    try:
        df = pd.read_csv(BytesIO(mapping_text.encode("utf-8")))
        required = {"word", "syllable", "note", "duration"}
        if not required.issubset(df.columns):
            st.error("CSV başlıkları word, syllable, note, duration olmalıdır.")
            st.stop()

        if "occurrence" not in df.columns:
            df["occurrence"] = 1
        else:
            df["occurrence"] = pd.to_numeric(df["occurrence"], errors="coerce").fillna(1).astype(int)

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

        # Karar sesi (opsiyonel)
        decision_midi: int | None = None
        if decision_note.strip():
            decision_midi = note_to_midi(decision_note.strip())

        df["midi"] = df["note"].apply(note_to_midi)
        unique_pitches = sorted(df["midi"].unique())
        rank_map = {pitch: i + 1 for i, pitch in enumerate(unique_pitches)}
        df["pitch_rank"] = df["midi"].map(rank_map)

        pitch_min, pitch_max = int(df["midi"].min()), int(df["midi"].max())
        pitch_range = pitch_max - pitch_min

        if pitch_range == 0:
            df["register"] = "Orta"
            df["norm_pitch"] = 0.5
        else:
            lower_limit = pitch_min + pitch_range / 3
            upper_limit = pitch_min + 2 * pitch_range / 3

            def classify_register(pitch: int) -> str:
                if pitch <= lower_limit:
                    return "Pest"
                if pitch <= upper_limit:
                    return "Orta"
                return "Tiz"

            df["register"] = df["midi"].apply(classify_register)
            df["norm_pitch"] = (df["midi"] - pitch_min) / pitch_range

        if decision_midi is not None:
            df["karar_farki_yarim_ton"] = df["midi"] - decision_midi

        # Onaylanmış tematik kelimeleri eşleştir
        approved_map: dict[str, set[str]] = {}
        if "approved_candidates" in st.session_state and not st.session_state.approved_candidates.empty:
            for _, r in st.session_state.approved_candidates.iterrows():
                norm_w = normalize_text(r["Metinde bulunan biçim"])
                approved_map.setdefault(norm_w, set()).add(f"{r['Tema']} ({r['Ana sözcük']})")

        df["norm_word"] = df["word"].apply(normalize_text)
        df["Tematik bağlam"] = df["norm_word"].map(
            lambda w: ", ".join(sorted(approved_map[w])) if w in approved_map else "Tematik dışı"
        )
        df["is_new_syllable"] = df["syllable"].astype(str).str.strip() != "~"
        df["weighted_rank"] = df["pitch_rank"] * df["duration"]
        df["weighted_norm_pitch"] = df["norm_pitch"] * df["duration"]

        # Geçiş bazlı özet (aynı kelimenin farklı geçişleri ayrı satırda)
        total_song_duration = float(df["duration"].sum())
        agg_dict: dict[str, tuple[str, str]] = {
            "weighted_rank_sum": ("weighted_rank", "sum"),
            "weighted_norm_pitch_sum": ("weighted_norm_pitch", "sum"),
            "Toplam süre": ("duration", "sum"),
            "Hece sayısı": ("is_new_syllable", "sum"),
        }
        if decision_midi is not None:
            df["weighted_decision_diff"] = df["karar_farki_yarim_ton"] * df["duration"]
            agg_dict["weighted_decision_sum"] = ("weighted_decision_diff", "sum")

        occ_summary = df.groupby(
            ["occurrence", "word", "Tematik bağlam"], as_index=False
        ).agg(**agg_dict)

        occ_summary["Süre ağırlıklı sıra"] = (
            occ_summary["weighted_rank_sum"] / occ_summary["Toplam süre"]
        )
        avg_norm_pitch = occ_summary["weighted_norm_pitch_sum"] / occ_summary["Toplam süre"]
        duration_share = occ_summary["Toplam süre"] / total_song_duration
        occ_summary["Öne çıkma skoru"] = avg_norm_pitch * (duration_share ** 0.5) * 100

        if decision_midi is not None:
            occ_summary["Ort. karar farkı (yarım ton)"] = (
                occ_summary["weighted_decision_sum"] / occ_summary["Toplam süre"]
            )

        # Pest / Orta / Tiz süre yüzdeleri (geçiş bazında)
        register_order = ["Pest", "Orta", "Tiz"]
        reg_pivot = df.pivot_table(
            index=["occurrence", "word"],
            columns="register",
            values="duration",
            aggfunc="sum",
            fill_value=0.0,
        )
        for cat in register_order:
            if cat not in reg_pivot.columns:
                reg_pivot[cat] = 0.0
        reg_pivot = reg_pivot[register_order]
        reg_pct = reg_pivot.div(reg_pivot.sum(axis=1), axis=0) * 100
        reg_pct.columns = [f"{cat} (%)" for cat in register_order]
        occ_summary = occ_summary.merge(reg_pct.reset_index(), on=["occurrence", "word"], how="left")

        drop_cols = ["weighted_rank_sum", "weighted_norm_pitch_sum"]
        if decision_midi is not None:
            drop_cols.append("weighted_decision_sum")
        occ_summary = occ_summary.drop(columns=drop_cols)

        st.success("Hesaplama tamamlandı.")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Eşleştirilen satır", len(df))
        c2.metric("Gerçek hece sayısı", int(df["is_new_syllable"].sum()))
        c3.metric("Farklı ses", len(unique_pitches))
        c4.metric("Makam / ayak", makam if makam else "Belirtilmedi")

        st.markdown("### Nota sıralaması")
        pitch_rows = []
        for p in unique_pitches:
            sample_note = next((n for n in df["note"] if note_to_midi(n) == p), str(p))
            row_item = {
                "Nota": sample_note,
                "Sayısal konum": rank_map[p],
                "MIDI": p,
            }
            if decision_midi is not None:
                row_item["Karar farkı (yarım ton)"] = int(p - decision_midi)
            pitch_rows.append(row_item)
        st.dataframe(pd.DataFrame(pitch_rows), use_container_width=True, hide_index=True)

        st.markdown("### Hece / nota satır verisi")
        hece_cols = ["occurrence", "word", "syllable", "note", "duration", "pitch_rank", "register", "Tematik bağlam"]
        if decision_midi is not None:
            hece_cols.insert(6, "karar_farki_yarim_ton")
        st.dataframe(df[hece_cols], use_container_width=True, hide_index=True)

        st.markdown("### Sözcük geçişi bazında ezgisel analiz")
        st.dataframe(occ_summary.round(3), use_container_width=True, hide_index=True)

        occ_summary["Etiket"] = occ_summary["word"] + " (#" + occ_summary["occurrence"].astype(str) + ")"

        st.markdown("### Pest–Orta–Tiz süre dağılımı (%)")
        st.bar_chart(occ_summary.set_index("Etiket")[["Pest (%)", "Orta (%)", "Tiz (%)"]])

        st.markdown("### Süre ağırlıklı ezgisel sıra ve öne çıkma skoru")
        st.bar_chart(occ_summary.set_index("Etiket")[["Süre ağırlıklı sıra", "Öne çıkma skoru"]])

        st.download_button(
            "Geçiş analiz tablosunu CSV olarak indir",
            data=occ_summary.round(3).to_csv(index=False).encode("utf-8-sig"),
            file_name="turkuanaliz_gecis_analizi.csv",
            mime="text/csv",
        )

        st.caption(
            "Yöntem notu: Perde sıralaması eser içindeki farklı seslere göre oluşturulur. "
            "Pest–orta–tiz bölgeleri eserin en pest ve en tiz perdeleri arasındaki "
            "aralığın üçe bölünmesiyle belirlenir. Öne çıkma skoru, normalize perde "
            "yüksekliği ile süre payının karekökünün çarpımıyla türetilmiştir."
        )
    except Exception as exc:
        st.error(f"Veri okunamadı veya hesaplanamadı: {exc}")

st.divider()
st.caption(
    "TürküAnaliz MVP · Araştırmacı denetimli prototip · "
    "Bilimsel sonuçlar için veri, sözlük ve bağlamsal sınıflandırma kontrolü gereklidir."
)
