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
# 2. Türkçe normalizasyon ve otomatik heceleme
# ------------------------------------------------------------
VOWELS_TR = set("aeıioöuüâîû")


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


def syllabify_turkish_word(word: str) -> list[str]:
    """Türkçe hece yapısına göre sözcüğü hecelere ayırır."""
    clean = re.sub(r"[^A-Za-zÇçĞğİıÖöŞşÜüÂâÎîÛû']", "", word.strip())
    if not clean:
