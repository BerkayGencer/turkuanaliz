from __future__ import annotations

import re
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st


# ---------------------------------------------------------------------------
# 1. Veri Şeması ve Metin Ayrıştırma
# ---------------------------------------------------------------------------

SOZLUK_SATIR_DESENI = re.compile(r"^([A-ZÇĞİÖŞÜİ\s\-]+?)\s*:\s*(.*)$")
NAKARAT_PARANTEZ_DESENI = re.compile(r"\(([^)]+)\)")


@dataclass
class TurkuKaydi:
    id: int
    baslik: str
    ana_sozler: list[str] = field(default_factory=list)
    sozluk_ve_oyku: dict[str, Any] = field(
        default_factory=lambda: {
            "sozluk": {},
            "oyku": None,
            "aciklama": None,
            "kaynaklar": [],
            "notlar": [],
        }
    )
    nakarat_unlemler: list[dict[str, Any]] = field(default_factory=list)
    eksik_alan_uyarilari: list[str] = field(default_factory=list)


def ham_metni_ayristir(turku_id: int, ham_blok: str) -> TurkuKaydi:
    """Sözlük/öykü/nakarat ayrımı yapar; boş sözlük satırlarını (ör. PERVANE:) raporlar."""
    satirlar = [s.strip() for s in ham_blok.strip().splitlines() if s.strip()]
    baslik = satirlar[0] if satirlar else f"Turku_{turku_id}"
    kayit = TurkuKaydi(id=turku_id, baslik=baslik)

    for idx, satir in enumerate(satirlar[1:], start=1):
        m = SOZLUK_SATIR_DESENI.match(satir)
        if m and not satir.startswith("("):
            terim, tanim = m.group(1).strip(), m.group(2).strip()
            if not tanim:
                kayit.eksik_alan_uyarilari.append(f"Boş/eksik alan: {terim} (satır {idx})")
            kayit.sozluk_ve_oyku["sozluk"][terim] = tanim
            continue

        unlemler = [u.strip() for u in NAKARAT_PARANTEZ_DESENI.findall(satir)]
        for u in unlemler:
            kayit.nakarat_unlemler.append({"satir": idx, "ifade": u})

        temiz = NAKARAT_PARANTEZ_DESENI.sub("", satir)
        temiz = re.sub(r"\s{2,}", " ", temiz).strip()
        if temiz:
            kayit.ana_sozler.append(temiz)

    return kayit


# ---------------------------------------------------------------------------
# 2. Arel-Ezgi-Uzdilek Koma Tablosu ve Dörtlü/Beşli Aktarım
# ---------------------------------------------------------------------------

# 1 Oktav = 53 Holderian koma yaklaşımı (C = 0)
PERDE_KOMA_TABLOSU: dict[str, int] = {
    "C": 0,   # Çargâh / Do
    "D": 9,   # Re / Nevâ
    "E": 18,  # Mi / Hüseynî
    "F": 22,  # Fa / Acem
    "G": 31,  # Sol / Gerdâniye
    "A": 40,  # La / Dügâh (tiz)
    "B": 49,  # Si / Segâh bölgesi
}

DORTLU_BESLI_KUTUPHANESI: dict[str, dict[str, Any]] = {
    "Çargâh Beşlisi": {"tip": "Beşli", "araliklar_koma": [9, 9, 4, 9]},
    "Buselik Dörtlüsü": {"tip": "Dörtlü", "araliklar_koma": [9, 4, 9]},
    "Kürdî Dörtlüsü": {"tip": "Dörtlü", "araliklar_koma": [4, 9, 9]},
    "Hicaz Dörtlüsü": {"tip": "Dörtlü", "araliklar_koma": [5, 12, 5]},
    "Uşşak Dörtlüsü": {"tip": "Dörtlü", "araliklar_koma": [8, 5, 9]},
    "Rast Beşlisi": {"tip": "Beşli", "araliklar_koma": [9, 8, 5, 9]},
}


def yapiyi_aktar(yapi_adi: str, eksen_koma: int = 0) -> list[int]:
    tanim = DORTLU_BESLI_KUTUPHANESI[yapi_adi]
    konum = eksen_koma
    perdeler = [konum]
    for adim in tanim["araliklar_koma"]:
        konum += adim
        perdeler.append(konum)
    return perdeler


def musicxml_alter_to_koma(step: str, alter_str: str) -> int:
    """MusicXML <step> ve <alter> (yarım ses = ~4.5 koma, 1 koma ≈ 0.22) değerini komaya çevirir."""
    taban = PERDE_KOMA_TABLOSU.get(step.upper(), 0)
    try:
        alter_val = float(alter_str)
    except ValueError:
        alter_val = 0.0
    # -0.22 (1 koma bemol) -> -1 koma; -1.0 (tam bemol) -> -4 koma (yaklaşık)
    koma_farki = round(alter_val * 4.5)
    return taban + koma_farki


def eslesen_yapilari_bul(dereceler_koma: list[int]) -> list[dict[str, Any]]:
    hedef = set(dereceler_koma)
    aday_eksenler = sorted(hedef)
    eslesmeler: list[dict[str, Any]] = []
    for ad in DORTLU_BESLI_KUTUPHANESI:
        for eksen in aday_eksenler:
            aktarilmis = set(yapiyi_aktar(ad, eksen))
            ortak = sorted(hedef & aktarilmis)
            if len(ortak) >= 3:
                eslesmeler.append(
                    {
                        "Yapı": ad,
                        "Aktarım Ekseni (koma)": eksen,
                        "Ortak Perdeler": str(ortak),
                        "Örtüşme": f"{len(ortak)}/{len(aktarilmis)}",
                    }
                )
    return eslesmeler


# ---------------------------------------------------------------------------
# 3. Geçici Örnek MusicXML Üretici & Hizalayıcı (Uçtan Uca Test)
# ---------------------------------------------------------------------------

ORNEK_MUSICXML = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1">
  <part id="P1">
    <measure number="1">
      <note><pitch><step>C</step><octave>4</octave></pitch><lyric><text>Yüce</text></lyric></note>
      <note><pitch><step>D</step><octave>4</octave></pitch><lyric><text>dağ</text></lyric></note>
      <note><pitch><step>E</step><alter>-0.22</alter><octave>4</octave></pitch><lyric><text>başında</text></lyric></note>
      <note><pitch><step>F</step><octave>4</octave></pitch><lyric><text>ayrılık</text></lyric></note>
      <note><pitch><step>G</step><octave>4</octave></pitch><lyric><text>sevgi</text></lyric></note>
      <note><pitch><step>D</step><octave>4</octave></pitch><lyric><text>yar</text></lyric></note>
      <note><pitch><step>C</step><octave>4</octave></pitch><lyric><text>bülbül</text></lyric></note>
    </measure>
  </part>
</score-partwise>
"""


def musicxml_oku(xml_yolu: Path) -> list[dict[str, Any]]:
    root = ET.parse(xml_yolu).getroot()
    sonuc: list[dict[str, Any]] = []
    aktif_hece = ""

    # Pesten tize 1, 2, 3... indekslemesi için önce tüm koma değerlerini topla
    ham_notalar = []
    for note in root.iter("note"):
        if note.find("rest") is not None:
            continue
        lyric_el = note.find("./lyric/text")
        if lyric_el is not None and lyric_el.text:
            aktif_hece = lyric_el.text.strip()
        pitch = note.find("pitch")
        if pitch is None:
            continue
        step = (pitch.findtext("step") or "C").strip()
        alter = (pitch.findtext("alter") or "0").strip()
        koma = musicxml_alter_to_koma(step, alter)
        ham_notalar.append((aktif_hece, step, alter, koma))

    benzersiz_komalar = sorted({n[3] for n in ham_notalar})
    derece_haritasi = {k: i + 1 for i, k in enumerate(benzersiz_komalar)}

    for hece, step, alter, koma in ham_notalar:
        sonuc.append(
            {
                "hece": hece,
                "perde": step,
                "alter": alter,
                "koma": koma,
                "derece": derece_haritasi[koma],
            }
        )
    return sonuc


# ---------------------------------------------------------------------------
# 4. Örnek Veri Seti ve Streamlit Arayüzü
# ---------------------------------------------------------------------------

ORNEK_TURKULER = {
    1: """1. ADEM HAVVA'YI YARATTI
ADEM HAVVA'YI YARATTI HAK TEALADAN NIDA ERDI
HAVVA ANAYI GELİN ETTİLER CENETTE DÜĞÜN ETTİLER""",
    48: """48. YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN
YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN (leyli can)
BÜLBÜL GÜL DALINDA SUAL EDERKEN
PERVANE:
DUR OLMAK: Uzakta kalmak, ayrılmak""",
}

TEMA_SOZLUGU = {
    "Sevgi": {"SEVGİ", "YAR", "GÜL", "BÜLBÜL"},
    "Ayrılık": {"AYRILIK", "DERD", "GAM", "YÜCE", "DAĞ"},
    "Doğa / Mekân": {"DAĞ", "BAŞINDA", "GÜL", "BÜLBÜL"},
}


def main() -> None:
    st.set_page_config(page_title="Amasya Türküleri Makam Analizi", layout="wide")
    st.title("Amasya Türküleri — Metin-Müzik ve Makam Analiz Arayüzü")

    turku_secenekleri = {f"{tid} - {metin.splitlines()[0]}": tid for tid, metin in ORNEK_TURKULER.items()}
    secim = st.selectbox("İncelemek istediğiniz türküyü seçin:", list(turku_secenekleri.keys()))
    turku_id = turku_secenekleri[secim]
    kayit = ham_metni_ayristir(turku_id, ORNEK_TURKULER[turku_id])

    if kayit.eksik_alan_uyarilari:
        for u in kayit.eksik_alan_uyarilari:
            st.warning(f"Veri Kalitesi Uyarısı: {u}")

    st.subheader("MusicXML Yükleme / Örnek Test")
    yuklenen = st.file_uploader("Kendi .musicxml / .xml dosyanızı yükleyin (boş bırakırsanız örnek test çalışır):", type=["musicxml", "xml"])

    if yuklenen is not None:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xml") as tmp:
            tmp.write(yuklenen.read())
            xml_yolu = Path(tmp.name)
    else:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xml", mode="w", encoding="utf-8") as tmp:
            tmp.write(ORNEK_MUSICXML)
            xml_yolu = Path(tmp.name)

    hizalanan = musicxml_oku(xml_yolu)
    df = pd.DataFrame(hizalanan)

    with st.expander("Hizalanan Notalar ve Dizi Dereceleri (Pesten Tize 1, 2, 3...)"):
        st.dataframe(df, use_container_width=True)

    st.subheader("Temalara Göre Ortalama Derece ve Dörtlü/Beşli Eşleşmeleri")
    for tema, kelimeler in TEMA_SOZLUGU.items():
        with st.container(border=True):
            st.markdown(f"### {tema}")
            eslesen = [n for n in hizalanan if any(k in n["hece"].upper() for k in kelimeler)]
            if not eslesen:
                st.info("Bu örnek MusicXML içinde bu temaya uyan hece bulunamadı.")
                continue

            ort_derece = round(sum(n["derece"] for n in eslesen) / len(eslesen), 2)
            col1, col2 = st.columns([1, 2])
            with col1:
                st.metric("Ortalama Dizi Derecesi", ort_derece)
                st.write("**Eşleşen heceler:**", ", ".join(n["hece"] for n in eslesen))
            with col2:
                st.bar_chart(pd.DataFrame({"Derece": [n["derece"] for n in eslesen]}, index=[n["hece"] for n in eslesen]))

            yapilar = eslesen_yapilari_bul([n["koma"] for n in eslesen])
            if yapilar:
                st.dataframe(pd.DataFrame(yapilar), use_container_width=True)


if __name__ == "__main__":
    main()
