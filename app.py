from io import BytesIO
import re
import unicodedata
import pandas as pd
import streamlit as st

# Opsiyonel PDF -> görsel desteği (kuruluysa aktif olur)
try:
    import pypdfium2 as pdfium  # type: ignore

    HAS_PDFIUM = True
except Exception:
    HAS_PDFIUM = False

st.set_page_config(page_title="TürküAnaliz", page_icon="🎼", layout="wide")
st.title("🎼 TürküAnaliz")
st.caption("Türk halk müziği eserlerinde tematik sözcük ve makam/dizi konum analizi")

st.info(
    "Araştırmacı denetimli analiz aracıdır. Nota PDF/görselleri referans ve "
    "inceleme amaçlı yüklenir; kesin sayısal hesaplama hece–nota–süre tablosu "
    "ve tanımlanan makam/dizi dereceleri (1, 2, 3...) üzerinden yapılır. "
    "Farklı ses genişliğindeki eserler için 0–1 (%) normalize konum kullanılır."
)

# ------------------------------------------------------------
# 1. Nota normalizasyonu ve AEU / Batı yardımcı ayrıştırıcı
# ------------------------------------------------------------
NOTE_BASE = {
    "C": 0, "DO": 0, "C#": 1, "DO#": 1, "DB": 1,
    "D": 2, "RE": 2, "D#": 3, "RE#": 3, "EB": 3,
    "E": 4, "MI": 4, "F": 5, "FA": 5,
    "F#": 6, "FA#": 6, "GB": 6, "G": 7, "SOL": 7,
    "G#": 8, "SOL#": 8, "AB": 8, "A": 9, "LA": 9,
    "A#": 10, "LA#": 10, "BB": 10, "B": 11, "SI": 11, "H": 11,
}


def canonical_note_key(note: str) -> str:
    """Nota adını standart anahtara çevirir (ör. 'La4', 'Sib3', 'Fa#4', 'Si3k')."""
    if not isinstance(note, str) or not note.strip():
        return ""
    s = note.strip().replace("♯", "#").replace("♭", "b")
    # Türkçe İ/I duyarlı baş harf normalizasyonu
    if s[:2].lower() == "si":
        prefix = "Si" + s[2:]
    elif s[:2].lower() == "la":
        prefix = "La" + s[2:]
    elif s[:3].lower() == "sol":
        prefix = "Sol" + s[3:]
    elif s[:2].lower() == "fa":
        prefix = "Fa" + s[2:]
    elif s[:2].lower() == "mi":
        prefix = "Mi" + s[2:]
    elif s[:2].lower() == "re":
        prefix = "Re" + s[2:]
    elif s[:2].lower() == "do":
        prefix = "Do" + s[2:]
    else:
        prefix = s[0].upper() + s[1:]
    return re.sub(r"\s+", "", prefix)


def note_to_midi_approx(note: str) -> float:
    """Yaklaşık MIDI değeri üretir (sıralama/yedek hesap için)."""
    s = canonical_note_key(note).upper()
    # Koma/değiştirici eklerini ayrıştır (ör. SIB3 -> B, 3; FA#4 -> F#, 4)
    m = re.fullmatch(r"([A-ZÇĞİÖŞÜ]+[#B]?)(-?\d+)([A-Z0-9#B]*)", s)
    if not m:
        raise ValueError(f"'{note}' nota biçimi tanınmadı. Örnek: La3, Si3, Fa#4, Sib3.")
    name, octave_text, suffix = m.groups()
    # Eğer 'SIB3' gibi sonda B geldiyse ve adı SI ise bemol say
    if name.endswith("B") and name not in NOTE_BASE:
        name = name[:-1]
        suffix = "B" + suffix
    if name not in NOTE_BASE:
        raise ValueError(f"'{name}' nota adı tanınmadı.")

    offset = 0.0
    if "B" in suffix or "BEMOL" in suffix:
        offset -= 0.5
    if "#" in suffix or "DIYEZ" in suffix or "DİYEZ" in suffix:
        offset += 0.5
    if "K" in suffix:
        offset += 0.25
    return (int(octave_text) + 1) * 12 + NOTE_BASE[name] + offset


# ------------------------------------------------------------
# 2. Türkçe sözcük normalizasyonu
# ------------------------------------------------------------
def normalize_text(value: object) -> str:
    text = str(value).replace("İ", "i").replace("I", "ı")
    text = text.lower().replace("ı", "i")
    text = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def tokenize(value: object) -> list[str]:
    return re.findall(r"[a-z0-9]+", normalize_text(value))


# ------------------------------------------------------------
# 3. Varsayılan makam / dizi tanımları ve sözlük
# ------------------------------------------------------------
MAKAM_PRESETS = {
    "Hüseyni (La kararlı örnek dizi)": "La3, Si3, Do4, Re4, Mi4, Fa#4, Sol4, La4",
    "Uşşak (La kararlı örnek dizi)": "La3, Sib3, Do4, Re4, Mi4, Fa4, Sol4, La4",
    "Hicaz (La kararlı örnek dizi)": "La3, Sib3, Do#4, Re4, Mi4, Fa4, Sol4, La4",
    "Karcığar (La kararlı örnek dizi)": "La3, Sib3, Do#4, Re4, Mi4, Fa4, Sol4, La4",
    "Özel / Serbest dizi": "Re4, Mi4, Fa4, Sol4, La4",
}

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
# Kenar çubuğu: Eser ve makam / dizi dereceleri
# ------------------------------------------------------------
with st.sidebar:
    st.header("Eser ve makam / dizi")
    title = st.text_input("Türkü adı", placeholder="Örn. Hüseyni Türkü")
    compiler = st.text_input("Derleyen / kaynak")
    makam_preset = st.selectbox("Makam / dizi şablonu", list(MAKAM_PRESETS.keys()))
    makam_adi = st.text_input(
        "Makam / ayak adı",
        value=makam_preset.split(" (")[0],
        placeholder="Örn. Hüseyni",
    )
    scale_text = st.text_area(
        "Makam / dizi sesleri (1, 2, 3... sırasıyla)",
        value=MAKAM_PRESETS[makam_preset],
        height=90,
        help="Dizideki ilk ses 1. derece (karar/başlangıç), sonraki sesler 2, 3, 4... derece olarak numaralandırılır.",
    )

# ------------------------------------------------------------
# 1. Nota PDF / Görseli ve Sözler
# ------------------------------------------------------------
left, right = st.columns(2)
with left:
    st.subheader("1. Nota görseli veya PDF")
    nota_file = st.file_uploader(
        "Nota dosyası yükleyin",
        type=["pdf", "png", "jpg", "jpeg", "webp"],
    )
    if nota_file is not None:
        if nota_file.name.lower().endswith(".pdf"):
            if HAS_PDFIUM:
                pdf_doc = pdfium.PdfDocument(nota_file.getvalue())
                page_count = len(pdf_doc)
                page_idx = st.number_input(
                    "PDF sayfa numarası",
                    min_value=1,
                    max_value=max(1, page_count),
                    value=1,
                    step=1,
                )
                bitmap = pdf_doc[int(page_idx) - 1].render(scale=2.0)
                pil_img = bitmap.to_pil()
                st.image(
                    pil_img,
                    caption=f"{nota_file.name} — Sayfa {int(page_idx)}/{page_count}",
                    use_container_width=True,
                )
            else:
                st.warning(
                    "PDF görselleştirme için 'pypdfium2' kurulu değil (`pip install pypdfium2`). "
                    "PNG/JPG görsel yükleyebilir veya PDF sayfasını görsele çevirebilirsiniz."
                )
        else:
            st.image(nota_file, caption=nota_file.name, use_container_width=True)

with right:
    st.subheader("2. Türkü sözleri")
    lyrics = st.text_area(
        "Sözleri girin",
        height=220,
        placeholder="Türkü sözlerini buraya yapıştırın...",
        key="lyrics_input",
    )

# ------------------------------------------------------------
# 3. Araştırmacı sözlüğü
# ------------------------------------------------------------
st.subheader("3. Araştırmacı sözlüğü")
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
                    st.success("Sözlük yüklendi.")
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
    st.success("Sözlük güncellendi.")

with download_col:
    st.download_button(
        "Sözlüğü CSV olarak indir",
        data=st.session_state.dictionary_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="turkuanaliz_arastirmaci_sozlugu.csv",
        mime="text/csv",
    )

# ------------------------------------------------------------
# 4. Tematik sözcük tespiti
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
            norm_tokens = tokenize(form)
            if not norm_tokens:
                continue
            if len(norm_tokens) == 1:
                count = token_counts.get(norm_tokens[0], 0)
            else:
                n = len(norm_tokens)
                count = sum(
                    1
                    for i in range(len(lyric_tokens) - n + 1)
                    if lyric_tokens[i : i + n] == norm_tokens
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
        approved_df = st.data_editor(
            candidate_df,
            use_container_width=True,
            hide_index=True,
            disabled=["Tema", "Ana sözcük", "Metinde bulunan biçim", "Geçiş sayısı"],
            key="candidate_editor",
        )
        if st.button("Araştırmacı onaylarını kaydet"):
            st.session_state.approved_candidates = approved_df[approved_df["Onay"]].copy()
            st.success(f"{len(st.session_state.approved_candidates)} eşleşme onaylandı.")

        if "approved_candidates" in st.session_state and not st.session_state.approved_candidates.empty:
            st.markdown("**Onaylanmış tematik sözcükler**")
            st.dataframe(st.session_state.approved_candidates, use_container_width=True, hide_index=True)
    else:
        st.warning("Sözlükteki biçimlerle eşleşme bulunamadı.")
else:
    st.caption("Tematik sözcük taraması için önce türkü sözlerini girin.")

# ------------------------------------------------------------
# 5. Hece–nota–süre eşleştirmesi ve makam / dizi analizi
# ------------------------------------------------------------
st.subheader("5. Hece–nota–süre eşleştirmesi ve makam/dizi analizi")
st.markdown(
    "Her satır bir heceyi veya melizm (`~`) notasını temsil eder. "
    "Sayısal derece (`1, 2, 3...`), sol taraftaki **Makam / dizi sesleri** listesindeki sıraya göre verilir. "
    "5 seslik ve 11 seslik eserlerin kıyaslanabilmesi için **0–1 (%) normalize konum** da hesaplanır."
)

example = (
    "occurrence,word,syllable,note,duration\n"
    "1,sevdiğim,sev,La3,1\n"
    "1,sevdiğim,di,Si3,2\n"
    "1,sevdiğim,ğim,Mi4,3\n"
    "1,yâr,yâr,La4,2\n"
    "1,yâr,~,Sol4,2"
)
mapping_text = st.text_area("Eşleştirme tablosu (CSV)", value=example, height=160)

if st.button("Makam ve tematik konum analizini hesapla", type="primary"):
    try:
        # 1) Makam / dizi derece haritasını kur (1, 2, 3...)
        scale_notes = [canonical_note_key(x) for x in re.split(r"[,\n;]+", scale_text) if x.strip()]
        scale_notes = list(dict.fromkeys(scale_notes))
        if len(scale_notes) < 2:
            st.error("Makam / dizi için en az 2 ses tanımlayın (örn. La3, Si3, Do4, Re4, Mi4).")
            st.stop()

        degree_map: dict[str, int] = {n: idx + 1 for idx, n in enumerate(scale_notes)}
        min_deg = 1
        max_deg = len(scale_notes)
        deg_span = max_deg - min_deg

        # 2) Eşleştirme tablosunu oku ve doğrula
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
        if df.empty or (df["duration"] <= 0).any():
            st.error("Tablo boş olamaz ve süre değerleri sıfırdan büyük olmalıdır.")
            st.stop()
        if df[["word", "syllable", "note"]].isna().any().any():
            st.error("Sözcük, hece ve nota alanları boş bırakılamaz.")
            st.stop()

        df["norm_note"] = df["note"].apply(canonical_note_key)

        # Dizide doğrudan bulunmayan notalar varsa en yakın perdeden derece ata
        scale_midi_pairs = sorted((note_to_midi_approx(n), degree_map[n]) for n in scale_notes)

        def resolve_degree(n_key: str) -> int:
            if n_key in degree_map:
                return degree_map[n_key]
            approx = note_to_midi_approx(n_key)
            closest_deg = min(scale_midi_pairs, key=lambda pair: abs(pair[0] - approx))[1]
            return closest_deg

        df["dizi_derecesi"] = df["norm_note"].apply(resolve_degree)
        # 0.0 (en pest / 1. derece) .. 1.0 (en tiz / son derece) standart konum
        df["standart_konum_0_1"] = (df["dizi_derecesi"] - min_deg) / deg_span
        df["standart_konum_pct"] = df["standart_konum_0_1"] * 100.0

        def classify_band(val_0_1: float) -> str:
            if val_0_1 <= 1 / 3:
                return "Pest bölge"
            if val_0_1 <= 2 / 3:
                return "Orta bölge"
            return "Tiz bölge"

        df["bolge"] = df["standart_konum_0_1"].apply(classify_band)

        # 3) Onaylanan tematik kelimeleri eşleştir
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
        df["w_deg"] = df["dizi_derecesi"] * df["duration"]
        df["w_norm"] = df["standart_konum_0_1"] * df["duration"]

        # 4) Geçiş (occurrence + word) bazlı özet
        occ_df = (
            df.groupby(["occurrence", "word", "Tematik bağlam"], as_index=False)
            .agg(
                w_deg_sum=("w_deg", "sum"),
                w_norm_sum=("w_norm", "sum"),
                Toplam_sure=("duration", "sum"),
                Hece_sayisi=("is_new_syllable", "sum"),
            )
        )
        occ_df["Ort. derece (1..N)"] = occ_df["w_deg_sum"] / occ_df["Toplam_sure"]
        occ_df["Standart konum (0–1)"] = occ_df["w_norm_sum"] / occ_df["Toplam_sure"]
        occ_df["Standart konum (%)"] = occ_df["Standart konum (0–1)"] * 100.0
        occ_df = occ_df.drop(columns=["w_deg_sum", "w_norm_sum"])

        # 5) Sözcük bazlı özet (aynı sözcüğün tüm geçişlerinin süre ağırlıklı ortalaması)
        word_df = (
            df.groupby(["word", "Tematik bağlam"], as_index=False)
            .agg(
                w_deg_sum=("w_deg", "sum"),
                w_norm_sum=("w_norm", "sum"),
                Toplam_sure=("duration", "sum"),
                Gecis_sayisi=("occurrence", "nunique"),
            )
        )
        word_df["Ort. derece (1..N)"] = word_df["w_deg_sum"] / word_df["Toplam_sure"]
        word_df["Standart konum (0–1)"] = word_df["w_norm_sum"] / word_df["Toplam_sure"]
        word_df["Standart konum (%)"] = word_df["Standart konum (0–1)"] * 100.0
        word_df = word_df.drop(columns=["w_deg_sum", "w_norm_sum"])

        # 6) Tematik bağlam bazlı özet (sadece tematik olanlar + genel kıyas)
        thematic_only = df[df["Tematik bağlam"] != "Tematik dışı"].copy()
        if not thematic_only.empty:
            theme_df = (
                thematic_only.groupby("Tematik bağlam", as_index=False)
                .agg(
                    w_deg_sum=("w_deg", "sum"),
                    w_norm_sum=("w_norm", "sum"),
                    Toplam_sure=("duration", "sum"),
                    Sozcuk_sayisi=("word", "nunique"),
                )
            )
            theme_df["Ort. derece (1..N)"] = theme_df["w_deg_sum"] / theme_df["Toplam_sure"]
            theme_df["Standart konum (0–1)"] = theme_df["w_norm_sum"] / theme_df["Toplam_sure"]
            theme_df["Standart konum (%)"] = theme_df["Standart konum (0–1)"] * 100.0
            theme_df = theme_df.drop(columns=["w_deg_sum", "w_norm_sum"])
        else:
            theme_df = pd.DataFrame()

        # Üst özet metrikleri
        st.success("Analiz tamamlandı.")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Makam / dizi", makam_adi or "Belirtilmedi")
        m2.metric("Dizi genişliği (ses sayısı)", f"{max_deg} ses (1–{max_deg})")
        m3.metric("Gerçek hece sayısı", int(df["is_new_syllable"].sum()))
        m4.metric("Tematik satır sayısı", int((df["Tematik bağlam"] != "Tematik dışı").sum()))

        with st.expander("Tanımlanan makam / dizi derece tablosu (1, 2, 3...)"):
            deg_table = pd.DataFrame([
                {
                    "Derece": idx + 1,
                    "Ses": n,
                    "Standart konum (0–1)": round(idx / deg_span, 3),
                    "Standart konum (%)": round((idx / deg_span) * 100, 1),
                }
                for idx, n in enumerate(scale_notes)
            ])
            st.dataframe(deg_table, use_container_width=True, hide_index=True)

        if not theme_df.empty:
            st.markdown("### Tematik kelime / bağlam ortalamaları (farklı genişlikler için standartlaştırılmış)")
            st.dataframe(theme_df.round(3), use_container_width=True, hide_index=True)
            st.bar_chart(theme_df.set_index("Tematik bağlam")[["Standart konum (%)", "Ort. derece (1..N)"]])
        else:
            st.info(
                "Henüz onaylanmış tematik sözcük yok veya sözlükteki kelimeler tabloyla eşleşmedi. "
                "Aşağıdaki sözcük ve geçiş tabloları tüm sözcükler için hesaplandı."
            )

        st.markdown("### Sözcük bazında ortalama (1..N derece ve %0–%100 standart konum)")
        st.dataframe(word_df.round(3), use_container_width=True, hide_index=True)
        st.bar_chart(word_df.set_index("word")[["Standart konum (%)", "Ort. derece (1..N)"]])

        st.markdown("### Geçiş bazında detaylı tablo")
        st.dataframe(occ_df.round(3), use_container_width=True, hide_index=True)

        st.markdown("### Hece–nota satır verisi")
        st.dataframe(
            df[["occurrence", "word", "syllable", "note", "dizi_derecesi", "standart_konum_0_1", "bolge", "duration", "Tematik bağlam"]].round(3),
            use_container_width=True,
            hide_index=True,
        )

        st.download_button(
            "Sözcük bazlı analiz CSV indir",
            data=word_df.round(3).to_csv(index=False).encode("utf-8-sig"),
            file_name="turkuanaliz_sozcuk_konum_analizi.csv",
            mime="text/csv",
        )

    except Exception as exc:
        st.error(f"Hesaplama sırasında hata oluştu: {exc}")

st.divider()
st.caption(
    "TürküAnaliz · Araştırmacı denetimli makam/dizi ve tematik sözcük konum analizi"
)
