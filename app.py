from io import BytesIO
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
import pandas as pd
import streamlit as st

st.set_page_config(page_title="TürküAnaliz · MusicXML", page_icon="🎼", layout="wide")
st.title("🎼 TürküAnaliz")
st.caption("MusicXML üzerinden makam tespiti, pest–tiz derece ataması, tematik sınıflandırma ve temasal ezgi dağılımı")

# ------------------------------------------------------------
# 1. Nota ve Perde Yardımcıları (Pesten Tize Sıralama)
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
            rest = s[len(prefix_tr):]
            return re.sub(r"\s+", "", canonical_tr + rest)
    return re.sub(r"\s+", "", s[0].upper() + s[1:])


def note_pitch_class(note: str) -> str:
    ck = canonical_note_key(note)
    m = re.match(r"^([A-Za-z]+)", ck)
    return m.group(1).capitalize() if m else ck


def note_to_midi_approx(note: str) -> float:
    s = canonical_note_key(note).upper()
    m = re.fullmatch(r"([A-ZÇĞİÖŞÜ]+[#B]?)(-?\d+)([A-Z0-9#B]*)", s)
    if not m:
        raise ValueError(f"'{note}' nota biçimi tanınmadı.")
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


def sort_notes_low_to_high(notes: list[str]) -> list[str]:
    unique_notes = [n for n in dict.fromkeys(canonical_note_key(x) for x in notes if x and x.strip())]
    return sorted(unique_notes, key=lambda n: note_to_midi_approx(n))


# ------------------------------------------------------------
# 2. Türkçe Normalizasyon (a/â, i/î, u/û Denklik Dönüşümü)
# ------------------------------------------------------------
COMMON_TR_SUFFIXES = (
    "iyorum", "iyor", "uyor", "üyor", "urum", "ürüm",
    "larimiz", "lerimiz", "lariniz", "leriniz",
    "larim", "lerim", "larin", "lerin", "lari", "leri",
    "lardan", "lerden", "larda", "lerde", "lara", "lere",
    "imiz", "umuz", "iniz", "unuz", "ünüz",
    "dan", "den", "tan", "ten", "nda", "nde", "ndan", "nden",
    "lar", "ler", "dim", "dum", "düm", "tim", "tum", "tüm",
    "di", "du", "dü", "ti", "tu", "tü",
    "mis", "mus", "im", "um", "in", "un",
    "si", "su", "yi", "yu", "da", "de", "ta", "te", "ya", "ye",
    "a", "e", "i", "u",
)

CIRCUMFLEX_MAP = str.maketrans({
    "â": "a", "Â": "a",
    "î": "i", "Î": "i",
    "û": "u", "Û": "u",
    "ê": "e", "Ê": "e",
    "ô": "o", "Ô": "o",
})


def normalize_text(value: object) -> str:
    text = str(value).translate(CIRCUMFLEX_MAP)
    text = text.replace("İ", "i").replace("I", "ı")
    text = (
        text.replace("Ţ", "t")
        .replace("ţ", "t")
        .replace("Ń", "n")
        .replace("ń", "n")
    )
    text = text.lower().replace("ı", "i")
    text = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def tokenize_letters_only(value: object) -> list[str]:
    cleaned = re.sub(r"[^a-zA-ZçğıöşüÇĞİÖŞÜâîûêôÂÎÛÊÔ']+", " ", str(value))
    words = []
    for w in cleaned.split():
        w_clean = w.strip("'")
        if len(normalize_text(w_clean)) >= 2:
            words.append(w_clean)
    return words


def stem_variants_tr(word_token: str) -> set[str]:
    variants = {word_token}
    if len(word_token) >= 4:
        for suf in sorted(COMMON_TR_SUFFIXES, key=len, reverse=True):
            if word_token.endswith(suf) and len(word_token) - len(suf) >= 2:
                stem = word_token[:-len(suf)]
                variants.add(stem)
                for a, b in [("b", "p"), ("d", "t"), ("g", "k"), ("p", "b"), ("t", "d"), ("k", "g")]:
                    if stem.endswith(a):
                        variants.add(stem[:-1] + b)
    return variants


def form_matches_token(form_token: str, lyric_token: str) -> bool:
    if not form_token or not lyric_token:
        return False
    if form_token == lyric_token:
        return True
    if len(form_token) >= 3 and lyric_token.startswith(form_token) and len(lyric_token) - len(form_token) <= 6:
        return True
    return bool(stem_variants_tr(form_token) & stem_variants_tr(lyric_token))


# ------------------------------------------------------------
# 3. Makam Şablonları (Durak, Güçlü, Seyir, Dizi)
# ------------------------------------------------------------
MAKAM_PROFILES = {
    "Hüseyni": {
        "durak": "La3",
        "guclu": "Mi4",
        "seyir": "Çıkıcı / İn-çık",
        "scale": ["La3", "Si3", "Do4", "Re4", "Mi4", "Fa#4", "Sol4", "La4"],
    },
    "Uşşak": {
        "durak": "La3",
        "guclu": "Re4",
        "seyir": "Çıkıcı",
        "scale": ["La3", "Sib3", "Do4", "Re4", "Mi4", "Fa4", "Sol4", "La4"],
    },
    "Hicaz": {
        "durak": "La3",
        "guclu": "Re4",
        "seyir": "Çıkıcı / İn-çık",
        "scale": ["La3", "Sib3", "Do#4", "Re4", "Mi4", "Fa4", "Sol4", "La4"],
    },
    "Karcığar": {
        "durak": "La3",
        "guclu": "Re4",
        "seyir": "İnici-çıkıcı",
        "scale": ["La3", "Sib3", "Do#4", "Re4", "Mi4", "Fa4", "Sol4", "La4"],
    },
    "Kürdî": {
        "durak": "La3",
        "guclu": "Re4",
        "seyir": "İnici / İn-çık",
        "scale": ["La3", "Sib3", "Do4", "Re4", "Mi4", "Fa4", "Sol4", "La4"],
    },
    "Rast": {
        "durak": "Sol3",
        "guclu": "Re4",
        "seyir": "Çıkıcı",
        "scale": ["Sol3", "La3", "Si3", "Do4", "Re4", "Mi4", "Fa#4", "Sol4"],
    },
    "Segâh": {
        "durak": "Si3k",
        "guclu": "Re4",
        "seyir": "Çıkıcı / İn-çık",
        "scale": ["Si3k", "Do4", "Re4", "Mi4", "Fa#4", "Sol4", "La4", "Sib4"],
    },
    "Saba": {
        "durak": "La3",
        "guclu": "Do4",
        "seyir": "İnici-çıkıcı",
        "scale": ["La3", "Sib3", "Do4", "Reb4", "Mi4", "Fa4", "Sol4", "La4"],
    },
}


# ------------------------------------------------------------
# 4. MusicXML Ayrıştırıcı ve Karakter-Nota Hizalama Motoru
# ------------------------------------------------------------
def parse_musicxml_notes_and_syllables(uploaded_file) -> tuple[pd.DataFrame, dict]:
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

    work_title = ""
    title_el = root.find(".//work/work-title") or root.find(".//movement-title")
    if title_el is not None and title_el.text:
        work_title = title_el.text.strip()

    divisions = 1.0
    div_el = root.find(".//divisions")
    if div_el is not None and div_el.text:
        try:
            divisions = max(float(div_el.text.strip()), 1.0)
        except ValueError:
            divisions = 1.0

    rows = []
    measure_end_notes: list[str] = []
    event_idx = 0

    measures = root.findall(".//measure")
    if not measures:
        measures = [root]

    for m_idx, m_el in enumerate(measures, start=1):
        m_num_attr = m_el.attrib.get("number", str(m_idx))
        last_pitched_in_measure = ""

        for note_el in m_el.findall(".//note"):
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

            note_str = canonical_note_key(f"{step_tr}{accidental}{oct_el.text.strip()}")
            last_pitched_in_measure = note_str

            dur_el = note_el.find("./duration")
            dur_beats = 1.0
            if dur_el is not None and dur_el.text:
                try:
                    dur_beats = max(round(float(dur_el.text.strip()) / divisions, 3), 0.125)
                except ValueError:
                    dur_beats = 1.0

            lyric_el = note_el.find("./lyric")
            raw_syl = ""
            if lyric_el is not None:
                text_el = lyric_el.find("./text")
                if text_el is not None and text_el.text:
                    raw_syl = text_el.text.strip()

            clean_syl = re.sub(r"[^a-zA-ZçğıöşüÇĞİÖŞÜâîûêôÂÎÛÊÔ]", "", raw_syl)
            norm_syl = normalize_text(clean_syl)

            event_idx += 1
            rows.append({
                "event_idx": event_idx,
                "measure": m_num_attr,
                "raw_syllable": raw_syl if raw_syl else "~",
                "clean_syllable": clean_syl if clean_syl else "~",
                "norm_syllable": norm_syl,
                "note": note_str,
                "midi_approx": note_to_midi_approx(note_str),
                "duration": dur_beats,
            })

        if last_pitched_in_measure:
            measure_end_notes.append(last_pitched_in_measure)

    if not rows:
        raise ValueError("MusicXML dosyasında işlenebilir nota bulunamadı.")

    df = pd.DataFrame(rows)

    dur_by_note = df.groupby("note")["duration"].sum().to_dict()
    sorted_by_dur = sorted(dur_by_note.items(), key=lambda x: x[1], reverse=True)

    final_note = df.iloc[-1]["note"]
    first_note = df.iloc[0]["note"]
    peak_note = df.loc[df["midi_approx"].idxmax(), "note"]
    lowest_note = df.loc[df["midi_approx"].idxmin(), "note"]

    end_counts: dict[str, float] = {}
    for mn in measure_end_notes[:-1]:
        end_counts[mn] = end_counts.get(mn, 0.0) + 1.0

    strong_candidates = [
        (n, dur + end_counts.get(n, 0.0) * 1.5)
        for n, dur in dur_by_note.items()
        if note_pitch_class(n) != note_pitch_class(final_note)
    ]
    strong_candidates.sort(key=lambda x: x[1], reverse=True)
    guclu_note = strong_candidates[0][0] if strong_candidates else (sorted_by_dur[1][0] if len(sorted_by_dur) > 1 else final_note)

    n_total = len(df)
    q1 = df.iloc[: max(1, n_total // 4)]["midi_approx"].mean()
    q_mid = df.iloc[max(1, n_total // 4): max(2, (3 * n_total) // 4)]["midi_approx"].mean()
    q_end = df.iloc[max(1, (3 * n_total) // 4):]["midi_approx"].mean()

    if q_end > q1 + 1.5 and q_mid >= q1:
        seyir_tipi = "Çıkıcı seyir"
    elif q_end < q1 - 1.5 and q_mid <= q1:
        seyir_tipi = "İnici seyir"
    elif q_mid > max(q1, q_end) + 1.0:
        seyir_tipi = "Çıkıcı-İnici (İn-çık / Zirve) seyir"
    elif q_mid < min(q1, q_end) - 1.0:
        seyir_tipi = "İnici-Çıkıcı seyir"
    else:
        seyir_tipi = "Dalgalı / Dengeli seyir"

    meta = {
        "work_title": work_title,
        "first_note": first_note,
        "final_note": final_note,
        "guclu_note": guclu_note,
        "peak_note": peak_note,
        "lowest_note": lowest_note,
        "seyir_tipi": seyir_tipi,
        "dur_by_note": dur_by_note,
        "all_notes_low_to_high": sort_notes_low_to_high(df["note"].tolist()),
    }
    return df, meta


def align_selected_words_to_xml(
    df_notes: pd.DataFrame,
    selected_words: list[str],
    word_theme_map: dict[str, str],
) -> pd.DataFrame:
    char_stream_parts: list[str] = []
    char_to_row_idx: list[int] = []

    for row_idx, r in df_notes.iterrows():
        nsyl = str(r["norm_syllable"])
        if nsyl:
            char_stream_parts.append(nsyl)
            char_to_row_idx.extend([row_idx] * len(nsyl))

    full_char_stream = "".join(char_stream_parts)
    if not full_char_stream or not selected_words:
        return pd.DataFrame()

    aligned_records = []
    for display_word in selected_words:
        norm_target = normalize_text(re.sub(r"[^a-zA-ZçğıöşüÇĞİÖŞÜâîûêôÂÎÛÊÔ]", "", display_word))
        if not norm_target:
            continue

        occ_num = 0
        search_start = 0
        while True:
            pos = full_char_stream.find(norm_target, search_start)
            if pos == -1:
                break
            occ_num += 1
            end_pos = pos + len(norm_target) - 1
            matched_row_indices = sorted(set(char_to_row_idx[pos : end_pos + 1]))

            last_idx = matched_row_indices[-1]
            next_idx = last_idx + 1
            while next_idx < len(df_notes) and df_notes.loc[next_idx, "norm_syllable"] == "":
                matched_row_indices.append(next_idx)
                next_idx += 1

            for r_idx in matched_row_indices:
                note_row = df_notes.loc[r_idx].to_dict()
                note_row["word"] = display_word
                note_row["norm_word"] = norm_target
                note_row["occurrence"] = occ_num
                note_row["Tema"] = word_theme_map.get(norm_target, "Genel / Diğer")
                aligned_records.append(note_row)

            search_start = pos + len(norm_target)

    if not aligned_records:
        return pd.DataFrame()

    return pd.DataFrame(aligned_records)


def detect_makam_from_xml(meta: dict) -> tuple[str, list[dict]]:
    final_n = canonical_note_key(meta["final_note"])
    guclu_n = canonical_note_key(meta["guclu_note"])
    final_pc = note_pitch_class(final_n)
    guclu_pc = note_pitch_class(guclu_n)
    seyir_t = meta["seyir_tipi"]
    dur_map = meta["dur_by_note"]
    total_dur = max(sum(dur_map.values()), 1e-6)

    pc_dur_map: dict[str, float] = {}
    for n, dur in dur_map.items():
        pc = note_pitch_class(n)
        pc_dur_map[pc] = pc_dur_map.get(pc, 0.0) + dur

    scored = []
    for m_name, prof in MAKAM_PROFILES.items():
        score = 0.0
        reasons = []

        p_durak = canonical_note_key(prof["durak"])
        p_guclu = canonical_note_key(prof["guclu"])
        p_durak_pc = note_pitch_class(p_durak)
        p_guclu_pc = note_pitch_class(p_guclu)
        p_scale_pcs = {note_pitch_class(x) for x in prof["scale"]}

        if final_n == p_durak:
            score += 42.0
            reasons.append(f"Karar perdesi birebir uyumlu ({final_n})")
        elif final_pc == p_durak_pc:
            score += 36.0
            reasons.append(f"Karar perdesi uyumlu ({final_pc} ≈ {p_durak_pc})")

        if guclu_n == p_guclu:
            score += 26.0
            reasons.append(f"Güçlü birebir uyumlu ({guclu_n})")
        elif guclu_pc == p_guclu_pc:
            score += 22.0
            reasons.append(f"Güçlü perde sınıfı uyumlu ({guclu_pc} ≈ {p_guclu_pc})")
        elif pc_dur_map.get(p_guclu_pc, 0.0) / total_dur >= 0.12:
            score += 14.0
            reasons.append(f"Makam güçlüsü ({p_guclu_pc}) eserde ağırlıklı")

        seyir_low = seyir_t.lower()
        prof_seyir_low = prof["seyir"].lower()
        if ("çıkıcı" in seyir_low and "çıkıcı" in prof_seyir_low) or (
            "inici" in seyir_low and "inici" in prof_seyir_low
        ):
            score += 12.0
            reasons.append(f"Seyir ({seyir_t}) uyumlu")

        matched_dur = sum(dur for n, dur in dur_map.items() if note_pitch_class(n) in p_scale_pcs)
        coverage_pct = (matched_dur / total_dur) * 100.0
        score += (coverage_pct / 100.0) * 20.0
        reasons.append(f"Perde uyumu %{coverage_pct:.1f}")

        scored.append({
            "Makam": m_name,
            "Uyum Puanı": round(score, 1),
            "Durak": prof["durak"],
            "Güçlü": prof["guclu"],
            "Seyir": prof["seyir"],
            "Gerekçe": " · ".join(reasons),
            "scale": sort_notes_low_to_high(prof["scale"]),
        })

    scored.sort(key=lambda x: x["Uyum Puanı"], reverse=True)
    best_makam = scored[0]["Makam"] if scored else "Hüseyni"
    return best_makam, scored


# ------------------------------------------------------------
# 5. Varsayılan Tematik Sözlük ve Otomatik Tema Sınıflandırıcı
# ------------------------------------------------------------
DEFAULT_THEMATIC_ROWS = [
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "sevgi", "Biçimler": "sevgi, sevgim, sevgisi, sevdi, sevdim, sevdiğim, sevdiğini, seviyorum, severim, seversin, gül, gülüm, gülü"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "aşk", "Biçimler": "aşk, aşkı, aşkım, aşkın, aşkla, aşkına, aşktan"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "yâr", "Biçimler": "yâr, yârim, yârimi, yârin, yar, yarim, yarimi, yarin, yari"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "yanmak", "Biçimler": "yanarım, yanarsın, yandım, yanıyorum, yanmasın"},
    {"Tema": "Ayrılık / Özlem", "Ana sözcük": "hasret", "Biçimler": "hasret, hasretim, hasretin, hasreti, özlem, özledim, özlemin, ayrılık, ayrıldım, ayrıldık, ayrılığın, yitirdim, yitirdin"},
    {"Tema": "Ayrılık / Özlem", "Ana sözcük": "gitmek", "Biçimler": "gittin, gitti, gittim, gidiyorum, elveda, kalmak, kaldım"},
    {"Tema": "Doğa", "Ana sözcük": "dağ", "Biçimler": "dağ, dağlar, dağların, çiçek, turna, dere, bağ, bağlar, bağlarında, su, rüzgar, yel, bahar"},
    {"Tema": "Gurbet / Sıla", "Ana sözcük": "gurbet", "Biçimler": "gurbet, gurbette, gurbetin, sıla, sılam, diyar, yol, yollar"},
    {"Tema": "İnanç / Sabır", "Ana sözcük": "Allah", "Biçimler": "allah, allahtan, hak, hakk, pir, nefes, dua, sabır, zülüm, zulüm"},
    {"Tema": "Ölüm", "Ana sözcük": "ölüm", "Biçimler": "ölüm, ölüme, öldüm, öldü, mezar, ecel, fani"},
]

FALLBACK_THEME_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Sevgi / Aşk": ("sev", "ask", "yar", "gul", "canan", "gonul", "sevdali", "vuslat", "buse", "busen"),
    "Ayrılık / Özlem": ("hasret", "ozle", "ayril", "yitir", "hicran", "figan", "agla", "gozyas", "acim", "aci", "keder", "dert"),
    "Gurbet / Sıla": ("gurbet", "sila", "diyar", "yolcu", "uzak", "memleket", "il"),
    "Doğa": ("dag", "cicek", "turna", "dere", "bag", "bahce", "orman", "deniz", "irmak", "kar", "boran", "ruzgar"),
    "İnanç / Sabır": ("allah", "hak", "pir", "sabir", "dua", "kader", "kismet", "medet", "insaf"),
    "Ölüm": ("olum", "olmek", "oldu", "oldum", "mezar", "kabir", "toprak", "kara", "fani"),
}


def classify_word_theme(word: str, dict_df: pd.DataFrame) -> str:
    """Kelimeyi önce tematik sözlüğe, eşleşmezse çağrışım/kök kurallarına göre sınıflandırır."""
    nw = normalize_text(word)
    if not nw:
        return "Genel / Diğer"

    for _, drow in dict_df.fillna("").iterrows():
        tema = str(drow.get("Tema", "")).strip() or "Genel / Diğer"
        ana = str(drow.get("Ana sözcük", "")).strip()
        bicimler = [b.strip() for b in str(drow.get("Biçimler", "")).split(",") if b.strip()]
        for f in bicimler + ([ana] if ana else []):
            nf = normalize_text(re.sub(r"[^a-zA-ZçğıöşüÇĞİÖŞÜâîûêôÂÎÛÊÔ]", "", f))
            if nf and form_matches_token(nf, nw):
                return tema

    for tema, roots in FALLBACK_THEME_KEYWORDS.items():
        for rt in roots:
            if nw.startswith(rt) or rt in nw:
                return tema

    return "Genel / Diğer"


if "dict_df" not in st.session_state:
    st.session_state.dict_df = pd.DataFrame(DEFAULT_THEMATIC_ROWS)
if "xml_notes_df" not in st.session_state:
    st.session_state.xml_notes_df = None
if "xml_meta" not in st.session_state:
    st.session_state.xml_meta = None
if "makam_candidates" not in st.session_state:
    st.session_state.makam_candidates = []
if "selected_makam" not in st.session_state:
    st.session_state.selected_makam = "Hüseyni"
if "scale_notes_ordered" not in st.session_state:
    st.session_state.scale_notes_ordered = sort_notes_low_to_high(MAKAM_PROFILES["Hüseyni"]["scale"])


# ------------------------------------------------------------
# Kenar Çubuğu: Tematik Sözlük Yönetimi
# ------------------------------------------------------------
with st.sidebar:
    st.header("Tematik Sınıflandırma Sözlüğü")
    st.caption("Kelimeler tema ve biçimlere göre sınıflandırılır; sözlükte olmayanlar otomatik temaya atanır.")
    edited_dict = st.data_editor(
        st.session_state.dict_df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        height=320,
        key="thematic_dict_editor",
    )
    if st.button("Sözlüğü güncelle", use_container_width=True):
        st.session_state.dict_df = edited_dict.copy()
        st.success("Tematik sözlük güncellendi.")


# ------------------------------------------------------------
# ADIM 1: MusicXML Yükleme ve Makam Tespiti
# ------------------------------------------------------------
st.header("1. MusicXML Yükleme ve Makam Tespiti")
mxl_upload = st.file_uploader(
    "Analiz edilecek MusicXML veya MXL dosyasını yükleyin",
    type=["musicxml", "xml", "mxl"],
    key="main_mxl_file",
)

if mxl_upload is not None:
    try:
        df_notes_xml, meta_xml = parse_musicxml_notes_and_syllables(mxl_upload)
        st.session_state.xml_notes_df = df_notes_xml
        st.session_state.xml_meta = meta_xml
        best_m, candidates_m = detect_makam_from_xml(meta_xml)
        st.session_state.makam_candidates = candidates_m
        if st.session_state.get("last_loaded_mxl_name") != mxl_upload.name:
            st.session_state.last_loaded_mxl_name = mxl_upload.name
            st.session_state.selected_makam = best_m
            combined = sort_notes_low_to_high(
                MAKAM_PROFILES[best_m]["scale"] + meta_xml["all_notes_low_to_high"]
            )
            st.session_state.scale_notes_ordered = combined
    except Exception as exc:
        st.error(f"MusicXML ayrıştırılamadı: {exc}")

if st.session_state.xml_notes_df is not None and st.session_state.xml_meta is not None:
    meta = st.session_state.xml_meta
    df_notes_xml = st.session_state.xml_notes_df

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Başlangıç / İlk Ses", meta["first_note"])
    c2.metric("Durak / Son Ses", meta["final_note"])
    c3.metric("Güçlü / Ağırlık Sesi", meta["guclu_note"])
    c4.metric("Pest – Tiz Sınır", f"{meta['lowest_note']} – {meta['peak_note']}")
    c5.metric("Tespit Edilen Seyir", meta["seyir_tipi"])

    makam_names = list(MAKAM_PROFILES.keys())
    default_idx = makam_names.index(st.session_state.selected_makam) if st.session_state.selected_makam in makam_names else 0
    chosen_makam = st.selectbox(
        "Tespit edilen / uygulanacak makam",
        makam_names,
        index=default_idx,
        key="chosen_makam_select",
    )

    col_m1, col_m2 = st.columns([1.4, 2.6])
    with col_m1:
        scale_mode = st.radio(
            "Dizi ses kaynağı (pestten tize sıralanır)",
            [
                "Seçili makam dizisi + MusicXML'de geçen tüm notalar",
                "Yalnızca seçili makam dizisi",
                "Yalnızca MusicXML'de geçen notalar",
            ],
            index=0,
        )
        if st.button("Makam dizisini uygula ve pestten tize numarala", type="primary"):
            st.session_state.selected_makam = chosen_makam
            m_scale = MAKAM_PROFILES[chosen_makam]["scale"]
            xml_notes = meta["all_notes_low_to_high"]
            if scale_mode == "Yalnızca seçili makam dizisi":
                st.session_state.scale_notes_ordered = sort_notes_low_to_high(m_scale)
            elif scale_mode == "Yalnızca MusicXML'de geçen notalar":
                st.session_state.scale_notes_ordered = sort_notes_low_to_high(xml_notes)
            else:
                st.session_state.scale_notes_ordered = sort_notes_low_to_high(m_scale + xml_notes)
            st.success(f"{chosen_makam} makamı ve pestten tize dizi dereceleri güncellendi.")

    with col_m2:
        if st.session_state.makam_candidates:
            cand_table = pd.DataFrame([
                {
                    "Makam": x["Makam"],
                    "Uyum Puanı": x["Uyum Puanı"],
                    "Durak": x["Durak"],
                    "Güçlü": x["Güçlü"],
                    "Seyir": x["Seyir"],
                    "Gerekçe": x["Gerekçe"],
                }
                for x in st.session_state.makam_candidates
            ])
            st.dataframe(cand_table, use_container_width=True, hide_index=True, height=180)

    # ------------------------------------------------------------
    # ADIM 2: Pestten Tize Dizi Sayı Ataması (1..N)
    # ------------------------------------------------------------
    st.header("2. Makam Dizisine Pestten Tize Sayı Ataması")
    ordered_scale = st.session_state.scale_notes_ordered
    n_deg = len(ordered_scale)
    deg_span = max(n_deg - 1, 1)

    deg_df = pd.DataFrame([
        {
            "Sayısal Derece (Pest → Tiz)": i + 1,
            "Nota / Perde": note_name,
            "Yaklaşık MIDI": note_to_midi_approx(note_name),
            "Standart Konum (0–1)": round(i / deg_span, 3),
            "Standart Konum (%)": round((i / deg_span) * 100.0, 1),
            "Toplam Süre (vuruş)": round(meta["dur_by_note"].get(note_name, 0.0), 3),
        }
        for i, note_name in enumerate(ordered_scale)
    ])
    st.dataframe(deg_df, use_container_width=True, hide_index=True)

    # ------------------------------------------------------------
    # ADIM 3: Türkü Sözleri, Tematik Sınıflandırma ve Ezgi Analizi
    # ------------------------------------------------------------
    st.header("3. Türkü Sözlerinden Kelime Seçimi ve Tematik Sınıflandırma")

    lyrics_input = st.text_area(
        "Türkü sözlerini buraya yapıştırın",
        placeholder="Örn:\nGesi bağlarında dolanıyorum\nYitirdim yârimi, hasretim sana gülüm...",
        height=150,
        key="lyrics_text_area",
    )

    if not lyrics_input.strip():
        st.info("Yukarıdaki kutuya türkü sözlerini yapıştırdığınızda kelimeler tespit edilip tematik sınıflandırma ve seçim kutucukları listelenecektir.")
    else:
        raw_tokens = tokenize_letters_only(lyrics_input)
        unique_words: list[str] = []
        seen_norms: set[str] = set()
        for tok in raw_tokens:
            nt = normalize_text(tok)
            if nt not in seen_norms:
                seen_norms.add(nt)
                unique_words.append(tok)

        dict_active = st.session_state.dict_df.fillna("")
        available_themes = sorted({
            str(r.get("Tema", "")).strip()
            for _, r in dict_active.iterrows()
            if str(r.get("Tema", "")).strip()
        } | {"Sevgi / Aşk", "Ayrılık / Özlem", "Gurbet / Sıla", "Doğa", "İnanç / Sabır", "Ölüm", "Genel / Diğer"})

        auto_theme_map: dict[str, str] = {}
        for uw in unique_words:
            nuw = normalize_text(uw)
            auto_theme_map[nuw] = classify_word_theme(uw, dict_active)

        st.markdown("#### Kelime Seçimi ve Tematik Sınıflandırma")
        st.caption("Her kelime otomatik temasına göre etiketlenir; analiz etmek istediğiniz kelimeleri işaretleyebilir ve temasını isterseniz değiştirebilirsiniz.")

        selected_words: list[str] = []
        word_theme_overrides: dict[str, str] = {}

        for uw in unique_words:
            nuw = normalize_text(uw)
            default_theme = auto_theme_map[nuw]
            chk_key = f"chk_word_{nuw}"
            sel_theme_key = f"theme_sel_{nuw}"

            if chk_key not in st.session_state:
                st.session_state[chk_key] = default_theme != "Genel / Diğer"
            if sel_theme_key not in st.session_state or st.session_state[sel_theme_key] not in available_themes:
                st.session_state[sel_theme_key] = default_theme

            c_chk, c_thm = st.columns([1.4, 1.6])
            with c_chk:
                checked = st.checkbox(f"**{uw}**", key=chk_key)
            with c_thm:
                chosen_t = st.selectbox(
                    f"{uw} teması",
                    options=available_themes,
                    key=sel_theme_key,
                    label_visibility="collapsed",
                )

            if checked:
                selected_words.append(uw)
                word_theme_overrides[nuw] = chosen_t

        if not selected_words:
            st.warning("Analiz için yukarıdaki kutucuklardan en az bir kelime işaretleyin.")
        else:
            degree_lookup = {n: idx + 1 for idx, n in enumerate(ordered_scale)}
            midi_pairs = sorted((note_to_midi_approx(n), degree_lookup[n]) for n in ordered_scale)

            def map_note_to_degree(n_str: str) -> int:
                ck = canonical_note_key(n_str)
                if ck in degree_lookup:
                    return degree_lookup[ck]
                approx = note_to_midi_approx(ck)
                return min(midi_pairs, key=lambda pair: abs(pair[0] - approx))[1]

            df_aligned = align_selected_words_to_xml(df_notes_xml, selected_words, word_theme_overrides)

            if df_aligned.empty:
                st.warning(
                    "İşaretlediğiniz kelimeler MusicXML içindeki hece akışıyla eşleşmedi. "
                    "MusicXML dosyasındaki sözlerin yapıştırdığınız metinle aynı yazıma sahip olduğundan emin olun."
                )
            else:
                df_aligned["sayi_derecesi"] = df_aligned["note"].apply(map_note_to_degree)
                df_aligned["standart_konum_0_1"] = (df_aligned["sayi_derecesi"] - 1) / deg_span
                df_aligned["standart_konum_pct"] = df_aligned["standart_konum_0_1"] * 100.0

                all_tot_dur = df_aligned["duration"].sum()
                overall_avg_deg = float((df_aligned["sayi_derecesi"] * df_aligned["duration"]).sum() / max(all_tot_dur, 1e-6))
                overall_avg_pct = float((df_aligned["standart_konum_pct"] * df_aligned["duration"]).sum() / max(all_tot_dur, 1e-6))

                m1, m2, m3, m4 = st.columns(4)
                m1.metric("İşaretli Kelime", f"{df_aligned['word'].nunique()} kelime")
                m2.metric("Tema Sayısı", f"{df_aligned['Tema'].nunique()} tema")
                m3.metric("Genel Ort. Derece (1..N)", f"{overall_avg_deg:.2f}")
                m4.metric("Genel Ort. Konum (%)", f"%{overall_avg_pct:.1f}")

                occ_records = []
                for (nw, w_raw, occ, tema), grp in df_aligned.groupby(
                    ["norm_word", "word", "occurrence", "Tema"], as_index=False
                ):
                    grp = grp.sort_values("event_idx")
                    tot_dur = grp["duration"].sum()
                    w_avg_deg = float((grp["sayi_derecesi"] * grp["duration"]).sum() / max(tot_dur, 1e-6))
                    w_avg_pct = float((grp["standart_konum_pct"] * grp["duration"]).sum() / max(tot_dur, 1e-6))

                    first_deg = float(grp.iloc[0]["sayi_derecesi"])
                    last_deg = float(grp.iloc[-1]["sayi_derecesi"])
                    net_shift = last_deg - first_deg

                    diffs = grp["sayi_derecesi"].diff().dropna()
                    up_steps = int((diffs > 0).sum())
                    down_steps = int((diffs < 0).sum())

                    if abs(net_shift) < 0.25 and up_steps == 0 and down_steps == 0:
                        yon = "Durağan (↔)"
                    elif net_shift > 0.25 and up_steps >= down_steps:
                        yon = f"Tize doğru (↑ +{net_shift:.1f} derece)"
                    elif net_shift < -0.25 and down_steps >= up_steps:
                        yon = f"Pese doğru (↓ {net_shift:.1f} derece)"
                    else:
                        yon = f"Dalgalı (↕ net {net_shift:+.1f} derece)"

                    occ_records.append({
                        "Geçiş (#)": int(occ),
                        "Seçili Kelime": w_raw,
                        "Tema": tema,
                        "Ort. Sayısal Değer (1..N)": round(w_avg_deg, 2),
                        "Ort. Konum (%)": round(w_avg_pct, 1),
                        "İlk Derece": int(first_deg),
                        "Son Derece": int(last_deg),
                        "Ses Hareket Yönü": yon,
                        "Toplam Süre": round(float(tot_dur), 2),
                        "Heceler": " - ".join(grp["raw_syllable"].tolist()),
                        "Nota Dizisi": " → ".join(grp["note"].tolist()),
                    })

                occ_summary_df = pd.DataFrame(occ_records).sort_values(["Tema", "Seçili Kelime", "Geçiş (#)"])

                word_summary_df = (
                    occ_summary_df.groupby(["Tema", "Seçili Kelime"], as_index=False)
                    .agg(
                        Ort_Sayisal_Deger=("Ort. Sayısal Değer (1..N)", "mean"),
                        Ort_Konum_Pct=("Ort. Konum (%)", "mean"),
                        Gecis_Sayisi=("Geçiş (#)", "nunique"),
                        Toplam_Sure=("Toplam Süre", "sum"),
                        Baskin_Hareket=("Ses Hareket Yönü", lambda s: s.mode().iloc[0] if not s.mode().empty else s.iloc[0]),
                    )
                    .round({"Ort_Sayisal_Deger": 2, "Ort_Konum_Pct": 1, "Toplam_Sure": 2})
                )

                # Temasal Dağılım Özeti (Süre Ağırlıklı)
                theme_dist_rows = []
                for tema_name, t_grp in df_aligned.groupby("Tema"):
                    t_dur = float(t_grp["duration"].sum())
                    t_avg_deg = float((t_grp["sayi_derecesi"] * t_grp["duration"]).sum() / max(t_dur, 1e-6))
                    t_avg_pct = float((t_grp["standart_konum_pct"] * t_grp["duration"]).sum() / max(t_dur, 1e-6))
                    t_occ_df = occ_summary_df[occ_summary_df["Tema"] == tema_name]
                    baskin_yon = (
                        t_occ_df["Ses Hareket Yönü"].mode().iloc[0]
                        if not t_occ_df.empty and not t_occ_df["Ses Hareket Yönü"].mode().empty
                        else "-"
                    )
                    kelimeler_str = ", ".join(sorted(t_grp["word"].unique().tolist()))
                    theme_dist_rows.append({
                        "Tema": tema_name,
                        "Kelimeler": kelimeler_str,
                        "Kelime Sayısı": int(t_grp["word"].nunique()),
                        "Geçiş Sayısı": int(t_occ_df["Geçiş (#)"].count()),
                        "Toplam Süre (vuruş)": round(t_dur, 2),
                        "Süre Payı (%)": round((t_dur / max(float(all_tot_dur), 1e-6)) * 100.0, 1),
                        "Ort. Sayısal Değer (1..N)": round(t_avg_deg, 2),
                        "Ort. Konum (%)": round(t_avg_pct, 1),
                        "Baskın Ses Hareketi": baskin_yon,
                    })

                theme_dist_df = pd.DataFrame(theme_dist_rows).sort_values(
                    "Ort. Sayısal Değer (1..N)", ascending=False
                )

                st.markdown("### Temasal Dağılım (Sayısal Ezgi Analizi Sonuçlarına Göre)")
                st.dataframe(theme_dist_df, use_container_width=True, hide_index=True)

                st.markdown("#### Temalara Göre Ortalama Sayısal Değer Karşılaştırması (Pest → Tiz)")
                st.bar_chart(
                    theme_dist_df.set_index("Tema")[["Ort. Sayısal Değer (1..N)"]],
                    height=220,
                )

                st.markdown("### Seçili Kelimelerin Ortalama Sayısal Değerleri (Pest → Tiz)")
                st.dataframe(word_summary_df, use_container_width=True, hide_index=True)

                st.markdown("### Geçiş Bazında Sayısal Değer, Hece ve Ses Hareket Yönü")
                st.dataframe(occ_summary_df, use_container_width=True, hide_index=True)

                # ------------------------------------------------------------
                # ADIM 4: Seçili Kelimelerin Ses Hareket Grafiği
                # ------------------------------------------------------------
                st.header("4. Seçili Kelimelerin Ses Hareket Grafiği")

                for tw in selected_words:
                    sub = df_aligned[df_aligned["word"] == tw].sort_values("event_idx").copy()
                    if sub.empty:
                        continue
                    sub["Adım / Hece"] = [
                        f"{i+1}. {r['raw_syllable']} ({r['note']})"
                        for i, (_, r) in enumerate(sub.iterrows())
                    ]
                    avg_val = occ_summary_df[occ_summary_df["Seçili Kelime"] == tw]["Ort. Sayısal Değer (1..N)"].mean()
                    dir_label = occ_summary_df[occ_summary_df["Seçili Kelime"] == tw]["Ses Hareket Yönü"].iloc[0]
                    tema_label = sub["Tema"].iloc[0]

                    st.subheader(f"🎵 '{tw}' [{tema_label}] — Ortalama Değer: {avg_val:.2f} | {dir_label}")
                    chart_df = sub.set_index("Adım / Hece")[["sayi_derecesi"]]
                    chart_df = chart_df.rename(columns={"sayi_derecesi": "Sayısal Derece (Pest → Tiz)"})
                    st.line_chart(chart_df, height=220)

                    st.dataframe(
                        sub[["measure", "occurrence", "Tema", "raw_syllable", "note", "sayi_derecesi", "standart_konum_pct", "duration"]],
                        use_container_width=True,
                        hide_index=True,
                    )

                st.download_button(
                    "Temasal dağılım ve kelime analiz tablosunu indir (CSV)",
                    data=occ_summary_df.to_csv(index=False).encode("utf-8-sig"),
                    file_name="turkuanaliz_temasal_dagilim_analizi.csv",
                    mime="text/csv",
                )
else:
    st.info("Başlamak için yukarıdan bir **MusicXML (.musicxml / .xml)** veya **MXL (.mxl)** dosyası yükleyin.")
