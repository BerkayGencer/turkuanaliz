from io import BytesIO
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
import pandas as pd
import streamlit as st

try:
    import pypdfium2 as pdfium  # type: ignore

    HAS_PDFIUM = True
except Exception:
    HAS_PDFIUM = False

st.set_page_config(page_title="TürküAnaliz", page_icon="🎼", layout="wide")
st.title("🎼 TürküAnaliz")
st.caption("Türk halk müziği eserlerinde tematik sözcük ve makam/dizi konum analizi")

st.info(
    "Araştırmacı denetimli analiz aracıdır. MusicXML dosyalarından hece–nota–süre "
    "tablosu otomatik çıkarılabilir veya türkü sözlerinden otomatik taslak eşleştirme "
    "üretilebilir. PDF/görseller referans inceleme için gösterilir; kesin analiz "
    "tablo ve makam/dizi dereceleri (1, 2, 3...) üzerinden yapılır."
)

# ------------------------------------------------------------
# 1. Nota normalizasyonu ve yardımcı ayrıştırıcı
# ------------------------------------------------------------
NOTE_BASE = {
    "C": 0, "DO": 0, "C#": 1, "DO#": 1, "DB": 1,
    "D": 2, "RE": 2, "D#": 3, "RE#": 3, "EB": 3,
    "E": 4, "MI": 4, "F": 5, "FA": 5,
    "F#": 6, "FA#": 6, "GB": 6, "G": 7, "SOL": 7,
    "G#": 8, "SOL#": 8, "AB": 8, "A": 9, "LA": 9,
    "A#": 10, "LA#": 10, "BB": 10, "B": 11, "SI": 11, "H": 11,
}

STEP_TO_TURKISH = {
    "C": "Do",
    "D": "Re",
    "E": "Mi",
    "F": "Fa",
    "G": "Sol",
    "A": "La",
    "B": "Si",
}


def canonical_note_key(note: str) -> str:
    """Nota adını standart anahtara çevirir (ör. 'La4', 'Sib3', 'Fa#4', 'Si3k')."""
    if not isinstance(note, str) or not note.strip():
        return ""
    s = note.strip().replace("♯", "#").replace("♭", "b")
    lower_s = s.lower()
    for prefix_tr, canonical_tr in [
        ("sol", "Sol"),
        ("si", "Si"),
        ("la", "La"),
        ("fa", "Fa"),
        ("mi", "Mi"),
        ("re", "Re"),
        ("do", "Do"),
    ]:
        if lower_s.startswith(prefix_tr):
            rest = s[len(prefix_tr) :]
            return re.sub(r"\s+", "", canonical_tr + rest)
    return re.sub(r"\s+", "", s[0].upper() + s[1:])


def note_to_midi_approx(note: str) -> float:
    """Yaklaşık MIDI değeri üretir (sıralama ve en yakın dizi derecesi için)."""
    s = canonical_note_key(note).upper()
    m = re.fullmatch(r"([A-ZÇĞİÖŞÜ]+[#B]?)(-?\d+)([A-Z0-9#B]*)", s)
    if not m:
        raise ValueError(f"'{note}' nota biçimi tanınmadı. Örnek: La3, Si3, Fa#4, Sib3.")
    name, octave_text, suffix = m.groups()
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
# 2. Türkçe normalizasyon, esnek çekim eşleşmesi ve heceleme
# ------------------------------------------------------------
VOWELS_TR = set("aeıioöuüâîû")

COMMON_TR_SUFFIXES = (
    "iyorum", "iyor", "uyor", "üyor", "urum", "ürüm",
    "larimiz", "lerimiz", "lariniz", "leriniz",
    "larim", "lerim", "larin", "lerin", "lari", "leri",
    "lardan", "lerden", "larda", "lerde", "lara", "lere",
    "imiz", "umuz", "umuz", "umuz", "iniz", "unuz", "ünüz",
    "mizi", "müzi", "nizi", "nüzi", "leri", "lari",
    "dan", "den", "tan", "ten", "nda", "nde", "ndan", "nden",
    "lar", "ler", "dim", "dim", "dum", "düm", "tim", "tim", "tum", "tüm",
    "di", "di", "du", "dü", "ti", "ti", "tu", "tü",
    "mis", "mis", "mus", "mus", "mus", "mus",
    "im", "im", "um", "um", "in", "in", "un", "un",
    "si", "si", "su", "su", "yi", "yi", "yu", "yu",
    "da", "de", "ta", "te", "ya", "ye", "a", "e", "i", "u",
)


def normalize_text(value: object) -> str:
    """Büyük/küçük harf, Türkçe I/İ, şapkalı ve nadir Latin/Türkçe karakterleri sadeleştirir."""
    text = str(value).replace("İ", "i").replace("I", "ı")
    text = (
        text.replace("Ţ", "t")
        .replace("ţ", "t")
        .replace("Ń", "n")
        .replace("ń", "n")
    )
    text = text.lower().replace("ı", "i")
    text = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def tokenize(value: object) -> list[str]:
    return re.findall(r"[a-z0-9]+", normalize_text(value))


def stem_variants_tr(word_token: str) -> set[str]:
    """Basit kural tabanlı Türkçe kök/çekim varyantları üretir."""
    variants = {word_token}
    if len(word_token) >= 4:
        for suf in sorted(COMMON_TR_SUFFIXES, key=len, reverse=True):
            if word_token.endswith(suf) and len(word_token) - len(suf) >= 2:
                stem = word_token[: -len(suf)]
                variants.add(stem)
                # Ünsüz yumuşaması / sertleşmesi dönüşümleri
                if stem.endswith("b"):
                    variants.add(stem[:-1] + "p")
                if stem.endswith("c"):
                    variants.add(stem[:-1] + "c")
                if stem.endswith("d"):
                    variants.add(stem[:-1] + "t")
                if stem.endswith("g"):
                    variants.add(stem[:-1] + "k")
                if stem.endswith("p"):
                    variants.add(stem[:-1] + "b")
                if stem.endswith("t"):
                    variants.add(stem[:-1] + "d")
                if stem.endswith("k"):
                    variants.add(stem[:-1] + "g")
    return variants


def form_matches_token(form_token: str, lyric_token: str) -> bool:
    """Sözlükteki biçim veya köküyle metindeki sözcüğün uyuşup uyuşmadığını kontrol eder."""
    if form_token == lyric_token:
        return True
    if len(form_token) >= 3 and lyric_token.startswith(form_token) and len(lyric_token) - len(form_token) <= 6:
        return True
    form_vars = stem_variants_tr(form_token)
    lyric_vars = stem_variants_tr(lyric_token)
    return bool(form_vars & lyric_vars)


def syllabify_turkish_word(word: str) -> list[str]:
    """Türkçe hece yapısına göre sözcüğü hecelere ayırır."""
    clean = re.sub(r"[^A-Za-zÇçĞğİıÖöŞşÜüÂâÎîÛûŢţŃń']", "", word.strip())
    if not clean:
        return []

    lower_chars = list(clean.lower())
    n = len(lower_chars)
    vowel_positions = [i for i, ch in enumerate(lower_chars) if ch in VOWELS_TR]
    if len(vowel_positions) <= 1:
        return [clean]

    breaks: list[int] = []
    for idx in range(len(vowel_positions) - 1):
        v1 = vowel_positions[idx]
        v2 = vowel_positions[idx + 1]
        cons_between = v2 - v1 - 1
        if cons_between <= 0:
            breaks.append(v1 + 1)
        elif cons_between == 1:
            breaks.append(v1 + 1)
        else:
            breaks.append(v2 - 1)

    syllables: list[str] = []
    start = 0
    for b in breaks:
        if b > start:
            syllables.append(clean[start:b])
            start = b
    if start < n:
        syllables.append(clean[start:])
    return syllables if syllables else [clean]


def parse_musicxml_to_df(uploaded_file) -> pd.DataFrame:
    """MusicXML veya MXL dosyasından hece–nota–süre tablosu üretir."""
    raw = uploaded_file.getvalue()
    if uploaded_file.name.lower().endswith(".mxl"):
        with zipfile.ZipFile(BytesIO(raw), "r") as zf:
            xml_names = [
                name for name in zf.namelist()
                if name.lower().endswith(".xml") and "container" not in name.lower()
            ]
            if not xml_names:
                raise ValueError("MXL arşivi içinde MusicXML dosyası bulunamadı.")
            xml_bytes = zf.read(xml_names[0])
    else:
        xml_bytes = raw

    root = ET.fromstring(xml_bytes)
    divisions = 1.0
    div_el = root.find(".//divisions")
    if div_el is not None and div_el.text:
        try:
            divisions = max(float(div_el.text.strip()), 1.0)
        except ValueError:
            divisions = 1.0

    rows = []
    current_word = "hece"
    word_counter = 0
    word_occurrence_map: dict[str, int] = {}
    pending_syllable_parts: list[str] = []

    for note_el in root.findall(".//note"):
        if note_el.find("rest") is not None:
            continue
        if note_el.find("chord") is not None:
            continue

        step_el = note_el.find("./pitch/step")
        oct_el = note_el.find("./pitch/octave")
        if step_el is None or oct_el is None or not step_el.text or not oct_el.text:
            continue

        step_tr = STEP_TO_TURKISH.get(step_el.text.strip().upper(), step_el.text.strip())
        alter_el = note_el.find("./pitch/alter")
        alter_val = 0.0
        if alter_el is not None and alter_el.text:
            try:
                alter_val = float(alter_el.text.strip())
            except ValueError:
                alter_val = 0.0

        accidental = ""
        if alter_val >= 0.75:
            accidental = "#"
        elif alter_val > 0:
            accidental = "k"
        elif alter_val < 0:
            accidental = "b"

        note_str = f"{step_tr}{accidental}{oct_el.text.strip()}"

        dur_el = note_el.find("./duration")
        dur_beats = 1.0
        if dur_el is not None and dur_el.text:
            try:
                dur_beats = max(round(float(dur_el.text.strip()) / divisions, 3), 0.125)
            except ValueError:
                dur_beats = 1.0

        lyric_el = note_el.find("./lyric")
        if lyric_el is not None:
            syllabic_el = lyric_el.find("./syllabic")
            text_el = lyric_el.find("./text")
            syl_text = (text_el.text or "").strip() if text_el is not None else ""
            syl_type = (syllabic_el.text or "").strip().lower() if syllabic_el is not None else "single"

            if syl_type in ("begin", "single"):
                if pending_syllable_parts:
                    current_word = "".join(pending_syllable_parts)
                    word_counter += 1
                pending_syllable_parts = [syl_text] if syl_text else []
                current_word = syl_text if syl_type == "single" and syl_text else f"sozcuk_{word_counter + 1}"
                syl_label = syl_text if syl_text else "~"
            elif syl_type in ("middle", "end"):
                if syl_text:
                    pending_syllable_parts.append(syl_text)
                syl_label = syl_text if syl_text else "~"
                if syl_type == "end":
                    current_word = "".join(pending_syllable_parts) if pending_syllable_parts else current_word
                    pending_syllable_parts = []
            else:
                syl_label = syl_text if syl_text else "~"
                if syl_text:
                    current_word = syl_text
        else:
            syl_label = "~"

        norm_w = normalize_text(current_word)
        if syl_label != "~" and current_word.startswith("sozcuk_"):
            occ = 1
        else:
            if lyric_el is not None and (
                lyric_el.find("./syllabic") is None
                or (lyric_el.find("./syllabic").text or "").strip().lower() in ("begin", "single")
            ):
                word_occurrence_map[norm_w] = word_occurrence_map.get(norm_w, 0) + 1
            occ = max(word_occurrence_map.get(norm_w, 1), 1)

        rows.append({
            "occurrence": occ,
            "word": current_word,
            "syllable": syl_label,
            "note": note_str,
            "duration": dur_beats,
        })

    if not rows:
        raise ValueError("MusicXML dosyasında işlenebilir nota bulunamadı.")
    return pd.DataFrame(rows)


def generate_draft_mapping_from_lyrics(
    lyrics_text: str, scale_notes_list: list[str], default_dur: float = 1.0
) -> str:
    """Türkü sözlerini otomatik heceleyip dizi sesleriyle taslak CSV üretir."""
    raw_words = re.findall(r"[A-Za-zÇçĞğİıÖöŞşÜüÂâÎîÛûŢţŃń']+", lyrics_text)
    if not raw_words:
        return "occurrence,word,syllable,note,duration\n"

    notes_pool = scale_notes_list if scale_notes_list else ["La3", "Si3", "Do4", "Re4", "Mi4"]
    occ_counter: dict[str, int] = {}
    lines = ["occurrence,word,syllable,note,duration"]
    step_idx = 0

    for w in raw_words:
        norm_w = normalize_text(w)
        occ_counter[norm_w] = occ_counter.get(norm_w, 0) + 1
        occ = occ_counter[norm_w]
        syls = syllabify_turkish_word(w)
        for syl in syls:
            note_val = notes_pool[step_idx % len(notes_pool)]
            step_idx += 1
            lines.append(f"{occ},{w},{syl},{note_val},{default_dur}")

    return "\n".join(lines)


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
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "yanmak", "Biçimler": "yanarım, yanarsın, yandım, yanıyorum, yanmasın"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "yâr", "Biçimler": "yâr, yârim, yârin, yar, yarim, yarimi, yarin"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "canan", "Biçimler": "canan, cananı"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "güzel", "Biçimler": "güzelim, güzel, güzeli"},
    {"Tema": "Ayrılık", "Ana sözcük": "ayrılık", "Biçimler": "ayrılık, ayrıldım, ayrıldık, ayrılığın, yitirdim, yitirmek"},
    {"Tema": "Ayrılık", "Ana sözcük": "gitmek", "Biçimler": "gittin, gitti, gittim, gidiyorum, gideceğim"},
    {"Tema": "Ayrılık", "Ana sözcük": "elveda", "Biçimler": "elveda"},
    {"Tema": "Hasret", "Ana sözcük": "hasret", "Biçimler": "hasret, hasretim, hasretin"},
    {"Tema": "Hasret", "Ana sözcük": "özlemek", "Biçimler": "özlem, özledim, özledik, özlüyorum, özlemişim"},
    {"Tema": "Hasret", "Ana sözcük": "beklemek", "Biçimler": "bekledim, beklerim, bekliyorum, bekle"},
    {"Tema": "Gurbet", "Ana sözcük": "gurbet", "Biçimler": "gurbet, gurbette, gurbetin"},
    {"Tema": "Gurbet", "Ana sözcük": "sıla", "Biçimler": "sıla, sılam"},
    {"Tema": "Gurbet", "Ana sözcük": "diyar", "Biçimler": "diyar, diyarlar"},
    {"Tema": "Doğa", "Ana sözcük": "dağ", "Biçimler": "dağ, dağlar, dağların, dağım"},
    {"Tema": "Doğa", "Ana sözcük": "çiçek", "Biçimler": "çiçek, çiçeğim, çiçekler"},
    {"Tema": "Doğa", "Ana sözcük": "dere", "Biçimler": "dere, dereler"},
    {"Tema": "Doğa", "Ana sözcük": "turna", "Biçimler": "turna, turnalar"},
    {"Tema": "Doğa", "Ana sözcük": "gül", "Biçimler": "gül, gülüm, güller, gülüm"},
    {"Tema": "İnanç", "Ana sözcük": "Allah", "Biçimler": "allah, allahtan, allahım"},
    {"Tema": "İnanç", "Ana sözcük": "Hak", "Biçimler": "hak, hakk, hakka"},
    {"Tema": "İnanç", "Ana sözcük": "pir", "Biçimler": "pir, pirim"},
    {"Tema": "İnanç", "Ana sözcük": "semah", "Biçimler": "semah, semahı"},
    {"Tema": "İnanç", "Ana sözcük": "nefes", "Biçimler": "nefes, nefesi"},
    {"Tema": "İnanç", "Ana sözcük": "dua", "Biçimler": "dua, duam, dualar"},
    {"Tema": "Sabır", "Ana sözcük": "sabır", "Biçimler": "sabır, sabrettim, sabrederim, sabırlı, zulüm, zülüm"},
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
if "approved_candidates" not in st.session_state:
    st.session_state.approved_candidates = pd.DataFrame(
        columns=["Onay", "Tema", "Ana sözcük", "Metinde bulunan biçim", "Geçiş sayısı", "Geçişler"]
    )
if "mapping_csv_text" not in st.session_state:
    st.session_state.mapping_csv_text = (
        "occurrence,word,syllable,note,duration\n"
        "1,sevdiğim,sev,La3,1\n"
        "1,sevdiğim,di,Si3,2\n"
        "1,sevdiğim,ğim,Mi4,3\n"
        "1,yâr,yâr,La4,2\n"
        "1,yâr,~,Sol4,2"
    )

# ------------------------------------------------------------
# Kenar çubuğu: Eser ve makam / dizi dereceleri
# ------------------------------------------------------------
with st.sidebar:
    st.header("Eser ve makam / dizi")
    title = st.text_input("Türkü adı", placeholder="Örn. Gesi Bağları")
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
        help="Dizideki ilk ses 1. derece, sonraki sesler 2, 3, 4... derece olarak numaralandırılır.",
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
# 4. Tematik sözcük tespiti (çoklu geçiş destekli)
# ------------------------------------------------------------
st.subheader("4. Tematik sözcük tespiti")
if lyrics.strip():
    raw_words_in_lyrics = re.findall(r"[A-Za-zÇçĞğİıÖöŞşÜüÂâÎîÛûŢţŃń']+", lyrics)
    lyric_entries: list[tuple[str, int, str]] = []
    occ_tracker: dict[str, int] = {}
    for rw in raw_words_in_lyrics:
        nt = normalize_text(rw)
        if not nt:
            continue
        occ_tracker[nt] = occ_tracker.get(nt, 0) + 1
        lyric_entries.append((nt, occ_tracker[nt], rw))

    lyric_tokens = [x[0] for x in lyric_entries]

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

            matched_occurrences: list[str] = []
            matched_surface_forms: list[str] = []

            if len(norm_tokens) == 1:
                ft = norm_tokens[0]
                for lt, l_occ, l_raw in lyric_entries:
                    if form_matches_token(ft, lt):
                        matched_occurrences.append(f"{l_raw} (#{l_occ})")
                        matched_surface_forms.append(l_raw)
            else:
                n = len(norm_tokens)
                for i in range(len(lyric_entries) - n + 1):
                    window_tokens = [lyric_entries[j][0] for j in range(i, i + n)]
                    if all(form_matches_token(norm_tokens[k], window_tokens[k]) for k in range(n)):
                        phrase_raw = " ".join(lyric_entries[j][2] for j in range(i, i + n))
                        phrase_occ = lyric_entries[i][1]
                        matched_occurrences.append(f"{phrase_raw} (#{phrase_occ})")
                        matched_surface_forms.append(phrase_raw)

            if matched_occurrences:
                surface_label = matched_surface_forms[0] if len(set(matched_surface_forms)) == 1 else ", ".join(dict.fromkeys(matched_surface_forms))
                candidates.append({
                    "Onay": False,
                    "Tema": theme,
                    "Ana sözcük": main_word,
                    "Metinde bulunan biçim": surface_label,
                    "Geçiş sayısı": len(matched_occurrences),
                    "Geçişler": ", ".join(matched_occurrences),
                    "_norm_matched": sorted({normalize_text(x) for x in matched_surface_forms} | {normalize_text(form)}),
                })

    if candidates:
        candidate_df = (
            pd.DataFrame(candidates)
            .drop_duplicates(subset=["Tema", "Ana sözcük", "Metinde bulunan biçim"])
            .reset_index(drop=True)
        )
        display_candidate_df = candidate_df.drop(columns=["_norm_matched"])

        c_btn1, c_btn2, _ = st.columns([1.2, 1.4, 3.4])
        select_all_clicked = c_btn1.button("Tüm adayları seç")
        clear_all_clicked = c_btn2.button("Seçimleri temizle")

        if select_all_clicked:
            display_candidate_df["Onay"] = True
        elif clear_all_clicked:
            display_candidate_df["Onay"] = False

        approved_df = st.data_editor(
            display_candidate_df,
            use_container_width=True,
            hide_index=True,
            disabled=["Tema", "Ana sözcük", "Metinde bulunan biçim", "Geçiş sayısı", "Geçişler"],
            key="candidate_editor",
        )
        if st.button("Araştırmacı onaylarını kaydet"):
            chosen = approved_df[approved_df["Onay"]].copy()
            # Eşleşen normalize biçimleri de ekle ki tablo senkronizasyonu eksiksiz çalışsın
            norm_lookup = {
                (r["Tema"], r["Ana sözcük"], r["Metinde bulunan biçim"]): r["_norm_matched"]
                for _, r in candidate_df.iterrows()
            }
            expanded_rows = []
            for _, cr in chosen.iterrows():
                key = (cr["Tema"], cr["Ana sözcük"], cr["Metinde bulunan biçim"])
                for nw in norm_lookup.get(key, [normalize_text(cr["Metinde bulunan biçim"])]):
                    expanded_rows.append({
                        "Tema": cr["Tema"],
                        "Ana sözcük": cr["Ana sözcük"],
                        "Metinde bulunan biçim": cr["Metinde bulunan biçim"],
                        "norm_match_key": nw,
                        "Geçiş sayısı": cr["Geçiş sayısı"],
                        "Geçişler": cr["Geçişler"],
                    })
            st.session_state.approved_candidates = pd.DataFrame(expanded_rows)
            st.success(f"{len(chosen)} aday satır onaylandı ve analiz tablosuyla senkronize edildi.")

        if "approved_candidates" in st.session_state and not st.session_state.approved_candidates.empty:
            st.markdown("**Onaylanmış tematik sözcükler**")
            shown_approved = st.session_state.approved_candidates[
                ["Tema", "Ana sözcük", "Metinde bulunan biçim", "Geçiş sayısı", "Geçişler"]
            ].drop_duplicates()
            st.dataframe(shown_approved, use_container_width=True, hide_index=True)
    else:
        st.warning("Sözlükteki biçimlerle eşleşme bulunamadı.")
else:
    st.caption("Tematik sözcük taraması için önce türkü sözlerini girin.")

# ------------------------------------------------------------
# 5. Otomatik eşleştirme üretici + makam / dizi analizi
# ------------------------------------------------------------
st.subheader("5. Hece–nota–süre eşleştirmesi ve makam/dizi analizi")

scale_notes_preview = list(
    dict.fromkeys(canonical_note_key(x) for x in re.split(r"[,\n;]+", scale_text) if x.strip())
)

gen_col1, gen_col2 = st.columns(2)
with gen_col1:
    st.markdown("**Seçenek A: MusicXML / MXL dosyasından otomatik çıkar**")
    mxl_file = st.file_uploader("MusicXML dosyası yükleyin", type=["musicxml", "xml", "mxl"], key="mxl_upload")
    if mxl_file is not None and st.button("MusicXML'den tabloyu otomatik oluştur"):
        try:
            mxl_df = parse_musicxml_to_df(mxl_file)
            st.session_state.mapping_csv_text = mxl_df.to_csv(index=False)
            st.success(f"MusicXML'den {len(mxl_df)} satır otomatik çıkarıldı ve tabloya aktarıldı.")
        except Exception as exc:
            st.error(f"MusicXML okunamadı: {exc}")

with gen_col2:
    st.markdown("**Seçenek B: Sözlerden otomatik taslak üret**")
    draft_dur = st.number_input("Varsayılan hece süresi", min_value=0.25, max_value=8.0, value=1.0, step=0.25)
    if st.button("Sözleri hecele ve taslak tablo üret"):
        if not lyrics.strip():
            st.warning("Önce 2. adıma türkü sözlerini girin.")
        else:
            st.session_state.mapping_csv_text = generate_draft_mapping_from_lyrics(
                lyrics, scale_notes_preview, default_dur=float(draft_dur)
            )
            st.success("Türkü sözleri hecelendi ve makam/dizi sesleriyle taslak tablo oluşturuldu.")

mapping_text = st.text_area(
    "Eşleştirme tablosu (CSV — otomatik üretilir veya doğrudan düzenlenebilir)",
    key="mapping_csv_text",
    height=170,
)

if st.button("Makam ve tematik konum analizini hesapla", type="primary"):
    try:
        scale_notes = scale_notes_preview
        if len(scale_notes) < 2:
            st.error("Makam / dizi için en az 2 ses tanımlayın (örn. La3, Si3, Do4, Re4, Mi4).")
            st.stop()

        degree_map: dict[str, int] = {n: idx + 1 for idx, n in enumerate(scale_notes)}
        min_deg = 1
        max_deg = len(scale_notes)
        deg_span = max_deg - min_deg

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
        scale_midi_pairs = sorted((note_to_midi_approx(n), degree_map[n]) for n in scale_notes)

        def resolve_degree(n_key: str) -> int:
            if n_key in degree_map:
                return degree_map[n_key]
            approx = note_to_midi_approx(n_key)
            return min(scale_midi_pairs, key=lambda pair: abs(pair[0] - approx))[1]

        df["dizi_derecesi"] = df["norm_note"].apply(resolve_degree)
        df["standart_konum_0_1"] = (df["dizi_derecesi"] - min_deg) / deg_span
        df["standart_konum_pct"] = df["standart_konum_0_1"] * 100.0

        def classify_band(val_0_1: float) -> str:
            if val_0_1 <= 1 / 3:
                return "Pest bölge"
            if val_0_1 <= 2 / 3:
                return "Orta bölge"
            return "Tiz bölge"

        df["bolge"] = df["standart_konum_0_1"].apply(classify_band)

        # Onaylanmış tematik sözcükleri hem doğrudan hem kök/biçim eşleşmesiyle senkronize et
        approved_entries: list[tuple[str, str]] = []
        if "approved_candidates" in st.session_state and not st.session_state.approved_candidates.empty:
            for _, r in st.session_state.approved_candidates.iterrows():
                tag = f"{r['Tema']} ({r['Ana sözcük']})"
                key_w = normalize_text(r.get("norm_match_key") or r.get("Metinde bulunan biçim") or "")
                if key_w:
                    approved_entries.append((key_w, tag))

        def match_thematic_context(raw_word: object) -> str:
            nw = normalize_text(raw_word)
            if not nw or not approved_entries:
                return "Tematik dışı"
            matched_tags = sorted({
                tag for key_w, tag in approved_entries
                if form_matches_token(key_w, nw) or form_matches_token(nw, key_w)
            })
            return ", ".join(matched_tags) if matched_tags else "Tematik dışı"

        df["norm_word"] = df["word"].apply(normalize_text)
        df["Tematik bağlam"] = df["word"].apply(match_thematic_context)
        df["is_new_syllable"] = df["syllable"].astype(str).str.strip() != "~"
        df["w_deg"] = df["dizi_derecesi"] * df["duration"]
        df["w_norm"] = df["standart_konum_0_1"] * df["duration"]

        # Her (occurrence, word, Tematik bağlam) geçişini ayrı satırda hesapla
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
        occ_df = occ_df.drop(columns=["w_deg_sum", "w_norm_sum"]).sort_values(["occurrence", "word"])

        # Sözcük genel ortalaması (tüm geçişlerin süre ağırlıklı toplamı)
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

        thematic_only = df[df["Tematik bağlam"] != "Tematik dışı"].copy()
        if not thematic_only.empty:
            theme_df = (
                thematic_only.groupby("Tematik bağlam", as_index=False)
                .agg(
                    w_deg_sum=("w_deg", "sum"),
                    w_norm_sum=("w_norm", "sum"),
                    Toplam_sure=("duration", "sum"),
                    Sozcuk_sayisi=("word", "nunique"),
                    Gecis_sayisi=("occurrence", "nunique"),
                )
            )
            theme_df["Ort. derece (1..N)"] = theme_df["w_deg_sum"] / theme_df["Toplam_sure"]
            theme_df["Standart konum (0–1)"] = theme_df["w_norm_sum"] / theme_df["Toplam_sure"]
            theme_df["Standart konum (%)"] = theme_df["Standart konum (0–1)"] * 100.0
            theme_df = theme_df.drop(columns=["w_deg_sum", "w_norm_sum"])
        else:
            theme_df = pd.DataFrame()

        st.success("Analiz tamamlandı.")
        if title or compiler:
            st.caption(
                f"Eser: {title or 'Belirtilmedi'}"
                + (f" · Kaynak/Derleyen: {compiler}" if compiler else "")
            )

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

        st.markdown("### Geçiş bazında detaylı tablo (occurrence)")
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
