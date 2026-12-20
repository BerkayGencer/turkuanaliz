from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from typing import Any


# ---------------------------------------------------------------------------
# 1. Veri Şeması ve Metin Ayrıştırma
# ---------------------------------------------------------------------------

SOZLUK_SATIR_DESENI = re.compile(r"^([A-ZÇĞİÖŞÜİ\s\-]+?)\s*:\s*(.*)$")
NAKARAT_PARANTEZ_DESENI = re.compile(r"\(([^)]+)\)")


@dataclass
class TurküKaydi:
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
    temalar: list[dict[str, Any]] = field(default_factory=list)
    makam_dizisi: dict[str, Any] = field(
        default_factory=lambda: {"makam_adi": None, "dereceler_pest_tiz": [], "karar_derecesi": 1}
    )
    xml_dosyasi: str | None = None
    eksik_alan_uyarilari: list[str] = field(default_factory=list)


def ham_metni_ayristir(turku_id: int, ham_blok: str) -> TurküKaydi:
    """Sözlük/öykü/nakarat ayrımı yapar; 48. türküdeki boş PERVANE: satırını raporlar."""
    satirlar = [s.strip() for s in ham_blok.strip().splitlines() if s.strip()]
    baslik = satirlar[0] if satirlar else f"Turku_{turku_id}"
    kayit = TurküKaydi(id=turku_id, baslik=baslik, xml_dosyasi=f"turku_{turku_id:02d}.musicxml")

    mod = "govde"
    oyku_parcalari: list[str] = []
    aciklama_parcalari: list[str] = []

    for idx, satir in enumerate(satirlar[1:], start=1):
        üst = satir.upper()
        if üst.startswith("TÜRKÜNÜN ÖYKÜSÜ"):
            mod = "oyku"
            continue
        if üst.startswith("KAYNAKLAR"):
            mod = "kaynaklar"
            continue
        if üst.startswith("AÇIKLAMA"):
            mod = "aciklama"
            rest = satir.split(":", 1)[1].strip() if ":" in satir else ""
            if rest:
                aciklama_parcalari.append(rest)
            continue
        if üst.startswith("NOT:"):
            kayit.sozluk_ve_oyku["notlar"].append(satir.split(":", 1)[1].strip())
            continue

        if mod == "oyku":
            oyku_parcalari.append(satir)
            continue
        if mod == "kaynaklar":
            kayit.sozluk_ve_oyku["kaynaklar"].append(satir)
            continue
        if mod == "aciklama":
            aciklama_parcalari.append(satir)
            continue

        m = SOZLUK_SATIR_DESENI.match(satir)
        if m and not satir.startswith("("):
            terim, tanim = m.group(1).strip(), m.group(2).strip()
            if not tanim:
                kayit.eksik_alan_uyarilari.append(f"Bos/eksik alan: {terim} (satir {idx})")
            kayit.sozluk_ve_oyku["sozluk"][terim] = tanim
            continue

        # Bağlama / nakarat ünlemlerini ayrı etikette tut
        unlemler = [u.strip() for u in NAKARAT_PARANTEZ_DESENI.findall(satir)]
        for u in unlemler:
            kayit.nakarat_unlemler.append({"satir": idx, "ifade": u})

        temiz_dize = NAKARAT_PARANTEZ_DESENI.sub("", satir)
        temiz_dize = re.sub(r"\s{2,}", " ", temiz_dize).strip()
        if temiz_dize:
            kayit.ana_sozler.append(temiz_dize)

    if oyku_parcalari:
        kayit.sozluk_ve_oyku["oyku"] = " ".join(oyku_parcalari)
    if aciklama_parcalari:
        kayit.sozluk_ve_oyku["aciklama"] = " ".join(aciklama_parcalari)

    return kayit


# ---------------------------------------------------------------------------
# 2. Arel-Ezgi-Uzdilek Dörtlü / Beşli Kütüphanesi ve Aktarım
# ---------------------------------------------------------------------------

# Koma/değişiklik adımı (ör. 9 koma = tam ses yaklaşımı; gerçek uygulamada holden/koma tablosu kullanılır)
DORTLU_BESLI_KUTUPHANESI: dict[str, dict[str, Any]] = {
    "cargah_5li": {"tip": "besli", "araliklar_koma": [9, 9, 4, 9]},
    "buselik_4lu": {"tip": "dortlu", "araliklar_koma": [9, 4, 9]},
    "kurdi_4lu": {"tip": "dortlu", "araliklar_koma": [4, 9, 9]},
    "hicaz_4lu": {"tip": "dortlu", "araliklar_koma": [5, 12, 5]},
    "ussak_4lu": {"tip": "dortlu", "araliklar_koma": [8, 5, 9]},
    "rast_5li": {"tip": "besli", "araliklar_koma": [9, 8, 5, 9]},
}


def yapiyi_aktar(yapi_adi: str, eksen_koma: int = 0) -> list[int]:
    """Dörtlü/beşli aralığını sabit perdeye bağlı kalmadan istenen eksene aktarır."""
    tanim = DORTLU_BESLI_KUTUPHANESI[yapi_adi]
    konum = eksen_koma
    dereceler = [konum]
    for adim in tanim["araliklar_koma"]:
        konum += adim
        dereceler.append(konum)
    return dereceler


def eslesen_yapilari_bul(dereceler_pest_tiz: list[int], eksen_adaylari: list[int] | None = None) -> list[dict[str, Any]]:
    """Verilen derece kümesiyle örtüşen aktarılmış dörtlü/beşli yapıları listeler."""
    hedef_kume = set(dereceler_pest_tiz)
    adaylar = eksen_adaylari if eksen_adaylari is not None else sorted(set(dereceler_pest_tiz))
    eslesmeler: list[dict[str, Any]] = []

    for ad in DORTLU_BESLI_KUTUPHANESI:
        for eksen in adaylar:
            aktarilmis = set(yapiyi_aktar(ad, eksen_koma=eksen))
            ortak = sorted(hedef_kume & aktarilmis)
            if len(ortak) >= 3:
                eslesmeler.append(
                    {
                        "yapi": ad,
                        "aktarim_ekseni": eksen,
                        "ortak_dereceler": ortak,
                        "ortusme_orani": round(len(ortak) / len(aktarilmis), 2),
                    }
                )
    return eslesmeler


# ---------------------------------------------------------------------------
# 3. MusicXML Hizalama ve Tema Özeti (Örnek Doğrulama Katmanı)
# ---------------------------------------------------------------------------

def musicxml_hece_derecelerini_oku(xml_yolu: Path, makam_derece_haritasi: dict[str, int]) -> list[tuple[str, int]]:
    """Toleranslı lyric-to-note okuma: uzatmalar/süslemeler önceki heceye bağlanır."""
    root = ET.parse(xml_yolu).getroot()
    sonuc: list[tuple[str, int]] = []
    aktif_hece = ""

    for note in root.iter("note"):
        if note.find("rest") is not None:
            continue
        lyric_el = note.find("./lyric/text")
        if lyric_el is not None and lyric_el.text:
            aktif_hece = lyric_el.text.strip()
        pitch = note.find("pitch")
        if pitch is None:
            continue
        step = (pitch.findtext("step") or "").strip()
        alter = (pitch.findtext("alter") or "0").strip()
        anahtar = f"{step}:{alter}"
        derece = makam_derece_haritasi.get(anahtar, makam_derece_haritasi.get(step, 1))
        if aktif_hece:
            sonuc.append((aktif_hece, derece))
    return sonuc


def tema_ozeti_uret(
    kayit: TurküKaydi,
    hizalanan_notalar: list[tuple[str, int]],
    tema_kelimeleri: dict[str, set[str]],
) -> dict[str, Any]:
    """Arayüzde (açılır liste altında) gösterilecek tema bazlı ortalama ve yapı özetini üretir."""
    rapor: dict[str, Any] = {"turku": kayit.baslik, "uyarilar": kayit.eksik_alan_uyarilari, "temalar": {}}

    for tema, kelimeler in tema_kelimeleri.items():
        eslesen_dereceler = [
            derece for hece, derece in hizalanan_notalar if any(k in hece.upper() for k in kelimeler)
        ]
        ort = round(sum(eslesen_dereceler) / len(eslesen_dereceler), 2) if eslesen_dereceler else None
        yapilar = eslesen_yapilari_bul(eslesen_dereceler) if eslesen_dereceler else []
        rapor["temalar"][tema] = {
            "derece_ortalamasi": ort,
            "eslesen_yapi_sayisi": len(yapilar),
            "eslesen_yapilar": yapilar[:5],
        }
    return rapor


if __name__ == "__main__":
    ornek_48 = """48.YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN
YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN
PERVANE:
DUR OLMAK: Uzakta kalmak"""
    rec = ham_metni_ayristir(48, ornek_48)
    print("Uyarilar:", rec.eksik_alan_uyarilari)
    print("Cargah 5li (eksen 9):", yapiyi_aktar("cargah_5li", eksen_koma=9))
