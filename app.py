from __future__ import annotations

import re
import tempfile
import unicodedata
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


def tr_normalize(metin: str) -> str:
    """Türkçe karakter ve aksan farklarını normalize eder."""
    metin = metin.replace("İ", "i").replace("I", "ı").replace("İ", "i").casefold()
    metin = unicodedata.normalize("NFKD", metin)
    metin = "".join(ch for ch in metin if not unicodedata.combining(ch))
    metin = re.sub(r"[^a-z0-9\s-]", " ", metin)
    return re.sub(r"\s+", " ", metin).strip()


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
    taban = PERDE_KOMA_TABLOSU.get(step.upper(), 0)
    try:
        alter_val = float(alter_str)
    except ValueError:
        alter_val = 0.0
    return taban + round(alter_val * 4.5)


def eslesen_yapilari_bul(dereceler_koma: list[int], min_ortak: int = 1) -> list[dict[str, Any]]:
    hedef = set(dereceler_koma)
    aday_eksenler = sorted(hedef)
    eslesmeler: list[dict[str, Any]] = []
    for ad in DORTLU_BESLI_KUTUPHANESI:
        for eksen in aday_eksenler:
            aktarilmis = set(yapiyi_aktar(ad, eksen))
            ortak = sorted(hedef & aktarilmis)
            if len(ortak) >= min_ortak:
                eslesmeler.append(
                    {
                        "Yapı": ad,
                        "Aktarım Ekseni (koma)": eksen,
                        "Ortak Perdeler": str(ortak),
                        "Örtüşme": f"{len(ortak)}/{len(aktarilmis)}",
                    }
                )
    eslesmeler.sort(key=lambda x: int(x["Örtüşme"].split("/")[0]), reverse=True)
    return eslesmeler[:15]


# ---------------------------------------------------------------------------
# 3. MusicXML Okuma, Kayan Pencere Birleştirme ve Kelime Tespiti
# ---------------------------------------------------------------------------

ORNEK_MUSICXML = """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="3.1">
  <part id="P1">
    <measure number="1">
      <note><pitch><step>A</step><octave>4</octave></pitch><lyric><syllabic>begin</syllabic><text>A</text></lyric></note>
      <note><pitch><step>E</step><octave>4</octave></pitch><lyric><syllabic>end</syllabic><text>dem</text></lyric></note>
      <note><pitch><step>F</step><octave>4</octave></pitch><lyric><syllabic>begin</syllabic><text>Hav</text></lyric></note>
      <note><pitch><step>C</step><octave>4</octave></pitch><lyric><syllabic>end</syllabic><text>va</text></lyric></note>
      <note><pitch><step>G</step><octave>4</octave></pitch><lyric><syllabic>single</syllabic><text>Hak</text></lyric></note>
      <note><pitch><step>D</step><octave>4</octave></pitch><lyric><syllabic>single</syllabic><text>gelin</text></lyric></note>
      <note><pitch><step>C</step><octave>4</octave></pitch><lyric><syllabic>single</syllabic><text>düğün</text></lyric></note>
    </measure>
  </part>
</score-partwise>
"""


def _lyric_metni_topla(lyric_el: ET.Element) -> str:
    parcalar: list[str] = []
    for child in lyric_el.iter():
        tag = child.tag.split("}")[-1]
        if tag == "text" and child.text:
            parcalar.append(child.text.strip())
        elif tag == "elision" and child.text:
            parcalar.append(child.text.strip())
    return "".join(parcalar).strip()


def musicxml_oku(xml_yolu: Path, uzatma_mirasi: bool = True) -> list[dict[str, Any]]:
    root = ET.parse(xml_yolu).getroot()
    ham_notalar: list[dict[str, Any]] = []
    aktif_hece = ""
    aktif_syllabic = "single"
    aktif_kelime_miras = ""

    for note in root.iter("note"):
        if note.find("rest") is not None:
            continue

        lyrics = note.findall("./lyric")
        hece_bu_notada = ""
        syl_bu_notada = "single"
        extend_var = False

        for lyric_el in lyrics:
            metin = _lyric_metni_topla(lyric_el)
            if metin:
                hece_bu_notada = f"{hece_bu_notada} {metin}".strip() if hece_bu_notada else metin
            syl_el = lyric_el.find("syllabic")
            if lyric_el.find("extend") is not None:
                extend_var = True
            if syl_el is not None and syl_el.text:
                syl_bu_notada = syl_el.text.strip().lower()

        if hece_bu_notada:
            aktif_hece = hece_bu_notada
            aktif_syllabic = syl_bu_notada
        elif uzatma_mirasi and (
            extend_var
            or note.find("./tie[@type='stop']") is not None
            or note.find("./notations/tied[@type='stop']") is not None
            or aktif_hece
        ):
            hece_bu_notada = aktif_hece
            syl_bu_notada = aktif_syllabic
        else:
            aktif_hece = ""
            aktif_syllabic = "single"

        pitch = note.find("pitch")
        if pitch is None:
            continue
        step = (pitch.findtext("step") or "C").strip()
        alter = (pitch.findtext("alter") or "0").strip()
        koma = musicxml_alter_to_koma(step, alter)
        ham_notalar.append(
            {
                "hece": hece_bu_notada,
                "syllabic": syl_bu_notada,
                "perde": step,
                "alter": alter,
                "koma": koma,
            }
        )

    # Ardışık heceleri birleştir + kayan pencere (1-4 hece) kelime adayları üret
    kelime_buffer: list[str] = []
    kelime_indeksleri: list[tuple[int, int]] = []
    kelimeler: list[str] = []
    start_idx: int | None = None

    for i, n in enumerate(ham_notalar):
        hece = n["hece"]
        syl = n["syllabic"]
        if not hece:
            if kelime_buffer and start_idx is not None:
                kelimeler.append("".join(kelime_buffer))
                kelime_indeksleri.append((start_idx, i - 1))
                kelime_buffer = []
                start_idx = None
            continue

        if syl in ("begin", "single") and kelime_buffer and start_idx is not None:
            kelimeler.append("".join(kelime_buffer))
            kelime_indeksleri.append((start_idx, i - 1))
            kelime_buffer = []
            start_idx = None

        if start_idx is None:
            start_idx = i
        kelime_buffer.append(hece.rstrip("-"))

        if syl == "end" or (syl == "single" and not hece.endswith("-")):
            kelimeler.append("".join(kelime_buffer))
            kelime_indeksleri.append((start_idx, i))
            kelime_buffer = []
            start_idx = None

    if kelime_buffer and start_idx is not None:
        kelimeler.append("".join(kelime_buffer))
        kelime_indeksleri.append((start_idx, len(ham_notalar) - 1))

    nota_kelime_haritasi: dict[int, str] = {}
    for kelime, (s, e) in zip(kelimeler, kelime_indeksleri):
        for idx in range(s, e + 1):
            nota_kelime_haritasi[idx] = kelime

    benzersiz_komalar = sorted({n["koma"] for n in ham_notalar})
    derece_haritasi = {k: i + 1 for i, k in enumerate(benzersiz_komalar)}

    sonuc: list[dict[str, Any]] = []
    for i, n in enumerate(ham_notalar):
        kelime = nota_kelime_haritasi.get(i, n["hece"])
        if kelime:
            aktif_kelime_miras = kelime
        elif uzatma_mirasi and aktif_kelime_miras:
            kelime = f"{aktif_kelime_miras} (uzatma)"

        pencere_heceler = [
            ham_notalar[j]["hece"].rstrip("-")
            for j in range(max(0, i - 2), min(len(ham_notalar), i + 4))
            if ham_notalar[j]["hece"]
        ]
        pencere_birlesik = tr_normalize("".join(pencere_heceler))
        kelime_temiz = kelime.replace("(uzatma)", "").strip()
        kelime_norm = tr_normalize(kelime_temiz)

        sonuc.append(
            {
                "hece": n["hece"],
                "kelime": kelime,
                "kelime_norm": kelime_norm,
                "pencere_norm": f"{kelime_norm} {pencere_birlesik}".strip(),
                "perde": n["perde"],
                "alter": n["alter"],
                "koma": n["koma"],
                "derece": derece_haritasi[n["koma"]],
            }
        )
    return sonuc


def kelime_temaya_uyuyor_mu(kayit_nota: dict[str, Any], kok_norm: set[str]) -> bool:
    """Tek harfli/kısa hecelerin gürültüsünü sınırlarken kayan pencere ile kök yakalar."""
    metin = kayit_nota.get("pencere_norm") or kayit_nota.get("kelime_norm") or ""
    if len(metin) < 3:
        return False
    for kok in kok_norm:
        if len(kok) < 3:
            continue
        if kok in metin:
            return True
    return False


# ---------------------------------------------------------------------------
# 4. Örnek Veri Seti, Tema Sözlüğü ve Streamlit Arayüzü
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

TEMA_SOZLUGU: dict[str, set[str]] = {
    "Sevgi": {"sevgi", "sevd", "yar", "gul", "bulbul", "canan", "gonul", "ask", "anay"},
    "Ayrılık": {"ayril", "derd", "gam", "hasret", "gurbet", "uzak", "figan"},
    "Doğa / Mekân": {"dag", "pinar", "bahce", "ova", "yayla", "selvi", "cennet", "dunya"},
    "Tasavvuf / Nefes": {"adem", "havva", "hak", "nida", "pir", "eren", "teala", "melek", "yakut", "inci"},
    "Tören / Düğün": {"gelin", "dugun", "kina", "nikah", "toy", "halay", "surme", "nikab"},
}


def main() -> None:
    st.set_page_config(page_title="Amasya Türküleri Makam Analizi", layout="wide")
    st.title("Amasya Türküleri — Metin-Müzik ve Makam Analiz Arayüzü")

    turku_secenekleri = {f"{tid} - {metin.splitlines()[0]}": tid for tid, metin in ORNEK_TURKULER.items()}
    secim = st.selectbox("İncelemek istediğiniz türküyü seçin:", list(turku_secenekleri.keys()))
    turku_id = turku_secenekleri[secim]
    kayit = ham_metni_ayristir(turku_id, ORNEK_TURKULER[turku_id])

    for u in kayit.eksik_alan_uyarilari:
        st.warning(f"Veri Kalitesi Uyarısı: {u}")

    st.subheader("MusicXML Yükleme / Örnek Test")
    col_u1, col_u2 = st.columns([3, 1])
    with col_u1:
        yuklenen = st.file_uploader(
            "Kendi .musicxml / .xml dosyanızı yükleyin (boş bırakırsanız örnek test çalışır):",
            type=["musicxml", "xml"],
        )
    with col_u2:
        uzatma_mirasi = st.checkbox("Boş notalara uzatma mirası ver", value=True)
        min_ortak = st.number_input("Min. ortak dörtlü/beşli perde", min_value=1, max_value=5, value=1)

    if yuklenen is not None:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xml") as tmp:
            tmp.write(yuklenen.read())
            xml_yolu = Path(tmp.name)
    else:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xml", mode="w", encoding="utf-8") as tmp:
            tmp.write(ORNEK_MUSICXML)
            xml_yolu = Path(tmp.name)

    hizalanan = musicxml_oku(xml_yolu, uzatma_mirasi=uzatma_mirasi)
    df = pd.DataFrame(hizalanan)

    heceli_sayisi = sum(1 for n in hizalanan if n["hece"])
    benzersiz_kelimeler = list(
        dict.fromkeys(n["kelime"].replace(" (uzatma)", "") for n in hizalanan if n["kelime"])
    )
    st.caption(
        f"Toplam nota: {len(hizalanan)} | Lyric içeren nota: {heceli_sayisi} | "
        f"Örnek kelimeler: {', '.join(benzersiz_kelimeler[:25])}"
    )

    with st.expander("Hizalanan Notalar, Birleşik Kelimeler ve Dizi Dereceleri (Pesten Tize 1, 2, 3...)"):
        st.dataframe(df[["hece", "kelime", "perde", "alter", "koma", "derece"]], use_container_width=True)

    st.subheader("Temalara Göre Ortalama Derece ve Dörtlü/Beşli Eşleşmeleri")
    for tema, kokler in TEMA_SOZLUGU.items():
        with st.container(border=True):
            st.markdown(f"### {tema}")
            kok_norm = {tr_normalize(k) for k in kokler}
            eslesen = [n for n in hizalanan if kelime_temaya_uyuyor_mu(n, kok_norm)]
            if not eslesen:
                st.info("Seçili MusicXML dosyasında bu temaya uyan tam/kök kelime bulunamadı.")
                continue

            ort_derece = round(sum(n["derece"] for n in eslesen) / len(eslesen), 2)
            tespit_edilen_kelimeler = list(
                dict.fromkeys(
                    n["kelime"].replace(" (uzatma)", "")
                    for n in eslesen
                    if len(tr_normalize(n["kelime"])) >= 3
                )
            )

            col1, col2 = st.columns([1, 2])
            with col1:
                st.metric("Ortalama Dizi Derecesi", ort_derece)
                st.write("**Tespit edilen kelimeler:**", ", ".join(tespit_edilen_kelimeler))
            with col2:
                grafik_df = pd.DataFrame(
                    {"Derece": [n["derece"] for n in eslesen]},
                    index=[f"{n['kelime']} ({n['hece'] or 'uzatma'})" for n in eslesen],
                )
                st.bar_chart(grafik_df)

            yapilar = eslesen_yapilari_bul([n["koma"] for n in eslesen], min_ortak=int(min_ortak))
            if yapilar:
                st.dataframe(pd.DataFrame(yapilar), use_container_width=True)
            else:
                st.caption("Bu tema için seçilen eşikte aktarılmış dörtlü/beşli örtüşmesi oluşmadı.")


if __name__ == "__main__":
    main()
