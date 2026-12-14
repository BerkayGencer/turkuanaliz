from io import BytesIO
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
import pandas as pd
import streamlit as st

st.set_page_config(page_title="TürküAnaliz · MusicXML", page_icon="🎼", layout="wide")
st.title("🎼 TürküAnaliz")
st.caption("MusicXML üzerinden seyir/durak/güçlü tabanlı makam tespiti, pest–tiz derece ataması ve tematik ses hareketi analizi")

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
            rest = s[len(prefix_tr) :]
            return re.sub(r"\s+", "", canonical_tr + rest)
    return re.sub(r"\s+", "", s[0].upper() + s[1:])


def note_pitch_class(note: str) -> str:
    """Oktav numarası olmadan temel perde sınıfını döndürür (örn. 'La4' -> 'La', 'Sol3' -> 'Sol')."""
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
    """Perdeleri pestten tize (düşük MIDI'den yüksek MIDI'ye) sıralar."""
    unique_notes = [n for n in dict.fromkeys(canonical_note_key(x) for x in notes if x and x.strip())]
    return sorted(unique_notes, key=lambda n: note_to_midi_approx(n))


# ------------------------------------------------------------
# 2. Türkçe Normalizasyon ve Kök/Biçim Eşleşmesi
# ------------------------------------------------------------
COMMON_TR_SUFFIXES = (
    "iyorum", "iyor", "uyor", "üyor", "urum", "ürüm",
    "larimiz", "lerimiz", "lariniz", "leriniz",
    "larim", "lerim", "larin", "lerin", "lari", "leri",
    "lardan", "lerden", "larda", "lerde", "lara", "lere",
    "imiz", "umuz", "umuz", "umuz", "iniz", "unuz", "ünüz",
    "dan", "den", "tan", "ten", "nda", "nde", "ndan", "nden",
    "lar", "ler", "dim", "dim", "dum", "düm", "tim", "tim", "tum", "tüm",
    "di", "di", "du", "dü", "ti", "ti", "tu", "tü",
    "mis", "mis", "mus", "mus",
    "im", "im", "um", "um", "in", "in", "un", "un",
    "si", "si", "su", "su", "yi", "yi", "yu", "yu",
    "da", "de", "ta", "te", "ya", "ye", "a", "e", "i", "u",
)


def normalize_text(value: object) -> str:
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
    variants = {word_token}
    if len(word_token) >= 4:
        for suf in sorted(COMMON_TR_SUFFIXES, key=len, reverse=True):
            if word_token.endswith(suf) and len(word_token) - len(suf) >= 2:
                stem = word_token[: -len(suf)]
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
# 4. MusicXML Ayrıştırıcı ve Makam Tespit Motoru
# ------------------------------------------------------------
def parse_musicxml_full(uploaded_file, merge_syllables: bool = True) -> tuple[pd.DataFrame, dict]:
    """MusicXML/MXL dosyasından nota-hece-sözcük-ölçü tablosu ve makam ipuçlarını çıkarır."""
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
    current_word = ""
    word_seq = 0
    pending_syllable_parts: list[str] = []
    has_explicit_syllabic_chain = False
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
            if lyric_el is not None:
                syllabic_el = lyric_el.find("./syllabic")
                text_el = lyric_el.find("./text")
                syl_text = (text_el.text or "").strip() if text_el is not None else ""
                syl_type = (syllabic_el.text or "").strip().lower() if syllabic_el is not None else ""

                if syl_type == "begin":
                    has_explicit_syllabic_chain = True
                    word_seq += 1
                    pending_syllable_parts = [syl_text] if syl_text else []
                    current_word = syl_text if syl_text else f"sozcuk_{word_seq}"
                    syl_label = syl_text if syl_text else "~"
                elif syl_type in ("middle", "end"):
                    has_explicit_syllabic_chain = True
                    if syl_text:
                        pending_syllable_parts.append(syl_text)
                    syl_label = syl_text if syl_text else "~"
                    if syl_type == "end" and pending_syllable_parts:
                        resolved_w = "".join(pending_syllable_parts)
                        target_seq = word_seq
                        for prev_r in reversed(rows):
                            if prev_r["_word_seq"] == target_seq:
                                prev_r["word"] = resolved_w
                            else:
                                break
                        current_word = resolved_w
                        pending_syllable_parts = []
                elif syl_type == "single":
                    word_seq += 1
                    pending_syllable_parts = []
                    current_word = syl_text if syl_text else f"sozcuk_{word_seq}"
                    syl_label = syl_text if syl_text else "~"
                else:
                    # <syllabic> etiketi yoksa: merge_syllables açıksa ardışık heceleri birleştirir
                    if syl_text:
                        cleaned_syl = re.sub(r"[-_]+$", "", syl_text).strip()
                        ends_with_hyphen = syl_text.endswith("-") or syl_text.endswith("_")
                        if merge_syllables and current_word and not has_explicit_syllabic_chain:
                            # Önceki parça tireyle bitiyorsa veya kısa hece parçasıysa birleştir
                            prev_ends_hyphen = rows and str(rows[-1].get("_raw_syl_text", "")).endswith(("-", "_"))
                            is_short_fragment = len(normalize_text(cleaned_syl)) <= 3 and len(normalize_text(current_word)) <= 8
                            if prev_ends_hyphen or is_short_fragment:
                                merged = normalize_text(current_word)
                                if not merged.isupper() or len(cleaned_syl) <= 3:
                                    prev_clean = re.sub(r"[-_]+$", "", str(rows[-1].get("_raw_syl_text", "") or current_word))
                                    new_word = prev_clean + cleaned_syl
                                    target_seq = word_seq
                                    for prev_r in reversed(rows):
                                        if prev_r["_word_seq"] == target_seq:
                                            prev_r["word"] = new_word
                                        else:
                                            break
                                    current_word = new_word
                                else:
                                    word_seq += 1
                                    current_word = cleaned_syl
                            else:
                                word_seq += 1
                                current_word = cleaned_syl
                        else:
                            word_seq += 1
                            current_word = cleaned_syl if cleaned_syl else f"sozcuk_{word_seq}"
                        syl_label = cleaned_syl if cleaned_syl else "~"
                    else:
                        syl_label = "~"
            else:
                if not current_word:
                    word_seq = max(word_seq, 1)
                    current_word = f"sozcuk_{word_seq}"
                syl_label = "~"

            raw_syl_attr = ""
            if lyric_el is not None and lyric_el.find("./text") is not None and lyric_el.find("./text").text:
                raw_syl_attr = lyric_el.find("./text").text.strip()

            event_idx += 1
            rows.append({
                "event_idx": event_idx,
                "measure": m_num_attr,
                "_word_seq": word_seq,
                "_raw_syl_text": raw_syl_attr,
                "word": current_word,
                "syllable": syl_label,
                "note": note_str,
                "midi_approx": note_to_midi_approx(note_str),
                "duration": dur_beats,
            })

        if last_pitched_in_measure:
            measure_end_notes.append(last_pitched_in_measure)

    if not rows:
        raise ValueError("MusicXML dosyasında işlenebilir nota bulunamadı.")

    df = pd.DataFrame(rows)

    # Her sözcük geçişine (occurrence) numara ver
    occ_counter: dict[tuple[str, int], int] = {}
    occurrences = []
    for _, r in df.iterrows():
        key = (normalize_text(r["word"]), int(r["_word_seq"]))
        if key not in occ_counter:
            nw = normalize_text(r["word"])
            prev_same_word_seqs = {k[1] for k in occ_counter if k[0] == nw}
            occ_counter[key] = len(prev_same_word_seqs) + 1
        occurrences.append(occ_counter[key])
    df["occurrence"] = occurrences

    # Seyir, Durak, Güçlü özet metrikleri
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
    q_mid = df.iloc[max(1, n_total // 4) : max(2, (3 * n_total) // 4)]["midi_approx"].mean()
    q_end = df.iloc[max(1, (3 * n_total) // 4) :]["midi_approx"].mean()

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


def detect_makam_from_xml(meta: dict) -> tuple[str, list[dict]]:
    """Oktavdan bağımsız durak, güçlü, seyir ve perde sınıfı örtüşmesine göre makam puanlar."""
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

        # 1. Durak / karar uyumu (oktav bağımsız perde sınıfı + tam nota bonusu)
        if final_n == p_durak:
            score += 42.0
            reasons.append(f"Karar perdesi birebir uyumlu ({final_n})")
        elif final_pc == p_durak_pc:
            score += 36.0
            reasons.append(f"Karar perdesi uyumlu ({final_pc} ≈ {p_durak_pc})")

        # 2. Güçlü / yoğunluk perdesi uyumu (oktav bağımsız)
        if guclu_n == p_guclu:
            score += 26.0
            reasons.append(f"Güçlü birebir uyumlu ({guclu_n})")
        elif guclu_pc == p_guclu_pc:
            score += 22.0
            reasons.append(f"Güçlü perde sınıfı uyumlu ({guclu_pc} ≈ {p_guclu_pc})")
        elif pc_dur_map.get(p_guclu_pc, 0.0) / total_dur >= 0.12:
            score += 14.0
            reasons.append(f"Makam güçlüsü ({p_guclu_pc}) eserde ağırlıklı")

        # 3. Seyir karakteri uyumu
        seyir_low = seyir_t.lower()
        prof_seyir_low = prof["seyir"].lower()
        if ("çıkıcı" in seyir_low and "çıkıcı" in prof_seyir_low) or (
            "inici" in seyir_low and "inici" in prof_seyir_low
        ):
            score += 12.0
            reasons.append(f"Seyir ({seyir_t}) uyumlu")

        # 4. Perde sınıfı süre kapsama oranı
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
# 5. Varsayılan Tematik Sözlük
# ------------------------------------------------------------
DEFAULT_THEMATIC_ROWS = [
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "sevgi", "Biçimler": "sevgi, sevgim, sevgisi, sevdi, sevdim, sevdiğim, sevdiğini, seviyorum, severim, seversin"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "aşk", "Biçimler": "aşk, aşkı, aşkım, aşkın, aşkla, aşkına, aşktan"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "yâr", "Biçimler": "yâr, yârim, yârin, yar, yarim, yarimi, yarin, yari"},
    {"Tema": "Sevgi / Aşk", "Ana sözcük": "yanmak", "Biçimler": "yanarım, yanarsın, yandım, yanıyorum, yanmasın"},
    {"Tema": "Ayrılık / Hasret", "Ana sözcük": "ayrılık", "Biçimler": "ayrılık, ayrıldım, ayrıldık, ayrılığın, hasret, hasretim, yitirdim"},
    {"Tema": "Ayrılık / Hasret", "Ana sözcük": "gitmek", "Biçimler": "gittin, gitti, gittim, gidiyorum, elveda"},
    {"Tema": "Doğa", "Ana sözcük": "dağ", "Biçimler": "dağ, dağlar, dağların, gül, gülüm, çiçek, turna, dere"},
    {"Tema": "Gurbet / Sıla", "Ana sözcük": "gurbet", "Biçimler": "gurbet, gurbette, gurbetin, sıla, sılam, diyar"},
    {"Tema": "İnanç / Sabır", "Ana sözcük": "Allah", "Biçimler": "allah, allahtan, hak, hakk, pir, nefes, dua, sabır, zülüm, zulüm"},
    {"Tema": "Ölüm", "Ana sözcük": "ölüm", "Biçimler": "ölüm, ölüme, öldüm, öldü, mezar, ecel"},
]

if "dict_df" not in st.session_state:
    st.session_state.dict_df = pd.DataFrame(DEFAULT_THEMATIC_ROWS)
if "xml_df" not in st.session_state:
    st.session_state.xml_df = None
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
    st.header("Tematik Sözlük")
    st.caption("MusicXML'deki sözcükler yalnızca bu sözlükteki tematik kelimelerle eşleştirilir.")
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
# ADIM 1: MusicXML Yükleme ve Seyir / Durak / Güçlü Makam Tespiti
# ------------------------------------------------------------
st.header("1. MusicXML Yükleme ve Makam Tespiti")
merge_syl_toggle = st.checkbox(
    "Ayrı gelen heceleri sözcükte otomatik birleştir (örn. Yi + tir + dim → yitirdim)",
    value=True,
    key="merge_syl_toggle",
)
mxl_upload = st.file_uploader(
    "Analiz edilecek MusicXML veya MXL dosyasını yükleyin",
    type=["musicxml", "xml", "mxl"],
    key="main_mxl_file",
)

if mxl_upload is not None:
    try:
        df_xml, meta_xml = parse_musicxml_full(mxl_upload, merge_syllables=merge_syl_toggle)
        st.session_state.xml_df = df_xml
        st.session_state.xml_meta = meta_xml
        best_m, candidates_m = detect_makam_from_xml(meta_xml)
        st.session_state.makam_candidates = candidates_m
        if (
            st.session_state.get("last_loaded_mxl_name") != mxl_upload.name
            or st.session_state.get("last_merge_state") != merge_syl_toggle
        ):
            st.session_state.last_loaded_mxl_name = mxl_upload.name
            st.session_state.last_merge_state = merge_syl_toggle
            st.session_state.selected_makam = best_m
            combined = sort_notes_low_to_high(
                MAKAM_PROFILES[best_m]["scale"] + meta_xml["all_notes_low_to_high"]
            )
            st.session_state.scale_notes_ordered = combined
    except Exception as exc:
        st.error(f"MusicXML ayrıştırılamadı: {exc}")

if st.session_state.xml_df is not None and st.session_state.xml_meta is not None:
    meta = st.session_state.xml_meta
    df_xml = st.session_state.xml_df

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
    # ADIM 3: MusicXML Üzerinden Yalnızca Tematik Kelime Tespiti
    # ------------------------------------------------------------
    st.header("3. MusicXML Üzerinden Tematik Kelime Tespiti")

    degree_lookup = {n: idx + 1 for idx, n in enumerate(ordered_scale)}
    midi_pairs = sorted((note_to_midi_approx(n), degree_lookup[n]) for n in ordered_scale)

    def map_note_to_degree(n_str: str) -> int:
        ck = canonical_note_key(n_str)
        if ck in degree_lookup:
            return degree_lookup[ck]
        approx = note_to_midi_approx(ck)
        return min(midi_pairs, key=lambda pair: abs(pair[0] - approx))[1]

    df_analiz = df_xml.copy()
    df_analiz["sayi_derecesi"] = df_analiz["note"].apply(map_note_to_degree)
    df_analiz["standart_konum_0_1"] = (df_analiz["sayi_derecesi"] - 1) / deg_span
    df_analiz["standart_konum_pct"] = df_analiz["standart_konum_0_1"] * 100.0
    df_analiz["norm_word"] = df_analiz["word"].apply(normalize_text)

    dict_active = st.session_state.dict_df.fillna("")
    matched_theme_map: dict[str, set[str]] = {}

    unique_xml_words = [w for w in df_analiz["word"].unique() if not normalize_text(w).startswith("sozcuk_")]
    for xw in unique_xml_words:
        xtoks = tokenize(xw)
        if not xtoks:
            continue
        x_main = xtoks[0]
        for _, drow in dict_active.iterrows():
            tema = str(drow.get("Tema", "")).strip() or "Tema"
            ana = str(drow.get("Ana sözcük", "")).strip()
            bicimler = [b.strip() for b in str(drow.get("Biçimler", "")).split(",") if b.strip()]
            all_forms = bicimler + ([ana] if ana else [])
            for f in all_forms:
                ftoks = tokenize(f)
                if ftoks and form_matches_token(ftoks[0], x_main):
                    label = f"{tema} ({ana})" if ana else tema
                    matched_theme_map.setdefault(normalize_text(xw), set()).add(label)

    df_analiz["Tema"] = df_analiz["norm_word"].map(
        lambda nw: ", ".join(sorted(matched_theme_map[nw])) if nw in matched_theme_map else ""
    )
    df_thematic = df_analiz[df_analiz["Tema"] != ""].copy()

    if df_thematic.empty:
        st.warning(
            "MusicXML içindeki hece/sözcük verilerinde güncellenmiş tematik sözlükle eşleşen kelime bulunamadı. "
            "Kenar çubuğundaki tematik sözlüğe MusicXML'deki sözcük biçimlerini ekleyip 'Sözlüğü güncelle' butonuna basabilirsin."
        )
        with st.expander("MusicXML'de tespit edilen tüm sözcükleri gör"):
            st.write(", ".join(unique_xml_words) if unique_xml_words else "Sözcük etiketi (<lyric>) bulunamadı.")
    else:
        occ_records = []
        for (nw, w_raw, occ, tema), grp in df_thematic.groupby(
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
                "Tematik Sözcük": w_raw,
                "Tema": tema,
                "Ort. Sayısal Değer (1..N)": round(w_avg_deg, 2),
                "Ort. Konum (%)": round(w_avg_pct, 1),
                "İlk Derece": int(first_deg),
                "Son Derece": int(last_deg),
                "Ses Hareket Yönü": yon,
                "Toplam Süre": round(float(tot_dur), 2),
                "Nota Dizisi": " → ".join(grp["note"].tolist()),
            })

        occ_summary_df = pd.DataFrame(occ_records).sort_values(["Geçiş (#)", "Tematik Sözcük"])

        word_summary_df = (
            occ_summary_df.groupby(["Tematik Sözcük", "Tema"], as_index=False)
            .agg(
                Ort_Sayisal_Deger=("Ort. Sayısal Değer (1..N)", "mean"),
                Ort_Konum_Pct=("Ort. Konum (%)", "mean"),
                Gecis_Sayisi=("Geçiş (#)", "nunique"),
                Baskin_Hareket=("Ses Hareket Yönü", lambda s: s.mode().iloc[0] if not s.mode().empty else s.iloc[0]),
            )
            .round({"Ort_Sayisal_Deger": 2, "Ort_Konum_Pct": 1})
        )

        st.markdown("### Tematik Kelime Ortalama Sayısal Değerleri (Pest → Tiz)")
        st.dataframe(word_summary_df, use_container_width=True, hide_index=True)

        st.markdown("### Geçiş Bazında Ortalama Sayısal Değer ve Ses Hareket Yönü")
        st.dataframe(occ_summary_df, use_container_width=True, hide_index=True)

        # ------------------------------------------------------------
        # ADIM 4: Tematik Kelimelerin Ses Hareket Grafiği (Tize mi, Pese mi?)
        # ------------------------------------------------------------
        st.header("4. Tematik Kelimelerin Ses Hareket Grafiği")

        thematic_word_options = sorted(df_thematic["word"].unique().tolist())
        selected_t_words = st.multiselect(
            "Ses grafiğini incelemek istediğiniz tematik kelimeleri seçin",
            options=thematic_word_options,
            default=thematic_word_options,
        )

        if selected_t_words:
            for tw in selected_t_words:
                sub = df_thematic[df_thematic["word"] == tw].sort_values("event_idx").copy()
                sub["Adım / Hece"] = [
                    f"{i+1}. {r['syllable']} ({r['note']})"
                    for i, (_, r) in enumerate(sub.iterrows())
                ]
                avg_val = occ_summary_df[occ_summary_df["Tematik Sözcük"] == tw]["Ort. Sayısal Değer (1..N)"].mean()
                dir_label = occ_summary_df[occ_summary_df["Tematik Sözcük"] == tw]["Ses Hareket Yönü"].iloc[0]

                st.subheader(f"🎵 '{tw}' — Ortalama Değer: {avg_val:.2f} | {dir_label}")
                chart_df = sub.set_index("Adım / Hece")[["sayi_derecesi"]]
                chart_df = chart_df.rename(columns={"sayi_derecesi": "Sayısal Derece (Pest → Tiz)"})
                st.line_chart(chart_df, height=220)

                st.dataframe(
                    sub[["measure", "occurrence", "syllable", "note", "sayi_derecesi", "standart_konum_pct", "duration"]],
                    use_container_width=True,
                    hide_index=True,
                )

        st.download_button(
            "Tematik kelime sayısal değer ve hareket tablosunu indir (CSV)",
            data=occ_summary_df.to_csv(index=False).encode("utf-8-sig"),
            file_name="turkuanaliz_tematik_ses_hareketi.csv",
            mime="text/csv",
        )
else:
    st.info("Başlamak için yukarıdan bir **MusicXML (.musicxml / .xml)** veya **MXL (.mxl)** dosyası yükleyin.")
