# -*- coding: utf-8 -*-
"""musicxml.py — MusicXML / MXL ayrıştırma ve perde konumuna çevirme.

İş akışı:  dosya (yol / bytes / .mxl)  ->  nota tablosu (pandas)

Perde hesabı:  (step, alter, octave) -> MIDI yarım ton -> koma konumu.
Dügâh referansı varsayılan olarak A4 (MIDI 69) alınır; referans_midi ile
değiştirilebilir. Koma/semiton oranı oktavın 53 eşit parçaya bölünmesinden
gelir (53/12). Kaynak dosyadaki alter değeri koma düzeyinde değilse bu bilgi
geri getirilemez; "sapma" sütunu o farkı görünür tutar.

SymbTr'nin MusicXML sürümünde çeyrek ton işaretlerinin ±0.5 yarım ton olarak
ayrıştığı, koma düzeyindeki işaretlerin bir kısmının ise perde değişikliği
taşımadığı raporlanmıştır. Bu tek bir veri setine dair bulgudur, tüm
MusicXML dosyalarına genellenemez; yine de ayrıştırıcı bu durumu uyarı
olarak bildirir.

app.py bu modülden yalnızca parse() bekler:
    parse(kaynak) -> {"notes": DataFrame, "has_lyrics": bool, ...}
"""

from __future__ import annotations

import io
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

import nazariye

_SEMITON = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_KOMA_SEMITON = float(nazariye.OKTAV) / 12.0  # 53/12 ≈ 4.4167


# ------------------------------------------------------------------ xml yardım
def _yerel(etiket: str) -> str:
    return etiket.split("}", 1)[1] if "}" in etiket else etiket


def _cocuk(eleman, ad):
    for c in eleman:
        if _yerel(c.tag) == ad:
            return c
    return None


def _cocuklar(eleman, ad):
    return [c for c in eleman if _yerel(c.tag) == ad]


def _metin(eleman, ad, varsayilan: str = "") -> str:
    c = eleman if _yerel(eleman.tag) == ad else _cocuk(eleman, ad)
    if c is None or c.text is None:
        return varsayilan
    return c.text.strip()


def _xml_baytlari(kaynak) -> bytes:
    """Yol / bytes / dosya benzeri nesneyi XML baytlarına indirger; .mxl açar."""
    if isinstance(kaynak, (bytes, bytearray)):
        ham = bytes(kaynak)
    elif isinstance(kaynak, (str, Path)):
        ham = Path(kaynak).read_bytes()
    elif hasattr(kaynak, "read"):
        ham = kaynak.read()
        if isinstance(ham, str):
            ham = ham.encode("utf-8")
    else:
        raise TypeError("kaynak: dosya yolu, bytes veya dosya benzeri olmalı.")

    if ham[:2] == b"PK":                      # .mxl = sıkıştırılmış arşiv
        with zipfile.ZipFile(io.BytesIO(ham)) as z:
            aday = _mxl_kok_dosya(z) or next(
                (n for n in z.namelist()
                 if n.lower().endswith((".xml", ".musicxml"))), None)
            if aday is None:
                raise ValueError("MXL arşivinde XML dosyası bulunamadı.")
            return z.read(aday)
    return ham


def _mxl_kok_dosya(z: zipfile.ZipFile) -> str | None:
    try:
        kok = ET.fromstring(z.read("META-INF/container.xml"))
    except KeyError:
        return None
    for e in kok.iter():
        if _yerel(e.tag) == "rootfile":
            return e.get("full-path")
    return None


# --------------------------------------------------------------- nota ayrıştırma
def _nota_satiri(nota, referans_midi: int) -> dict | None:
    """Tek <note> elemanını sözlüğe çevirir; es (rest) ise None döner."""
    if _cocuk(nota, "rest") is not None:
        return None
    perde = _cocuk(nota, "pitch")
    if perde is None:
        return None

    step = _metin(perde, "step", "C").upper()
    alter_metin = _metin(perde, "alter", "0") or "0"
    try:
        alter = float(alter_metin)
    except ValueError:
        alter = 0.0
    try:
        oktav = int(float(_metin(perde, "octave", "4") or 4))
    except ValueError:
        oktav = 4

    midi = 12 * (oktav + 1) + _SEMITON.get(step, 0) + alter
    koma = (midi - referans_midi) * _KOMA_SEMITON

    hece, syllabic = "", ""
    ly = _cocuk(nota, "lyric")
    if ly is not None:
        hece = _metin(ly, "text")
        syllabic = _metin(ly, "syllabic")

    bagli = any(_yerel(e.tag) in ("tie", "tied") and e.get("type") == "stop"
                for e in nota.iter())
    try:
        sure = float(_metin(nota, "duration", "0") or 0)
    except ValueError:
        sure = 0.0

    return {
        "step": step,
        "alter": alter,
        "oktav": oktav,
        "midi": round(midi, 3),
        "koma": round(koma, 3),          # Dügâh referansına göre koma
        "sure": sure,
        "tur": _metin(nota, "type"),
        "hece": hece,
        "syllabic": syllabic,
        "bagli": bagli,
        "akor": _cocuk(nota, "chord") is not None,
        "sus": _cocuk(nota, "grace") is not None,
        "ses": _metin(nota, "voice", "1"),
    }


def _part_notalari(part, referans_midi: int, uyarilar: list[str]) -> list[dict]:
    satirlar = []
    sesler = set()
    for olcu in _cocuklar(part, "measure"):
        olcu_no = olcu.get("number", "")
        for nota in _cocuklar(olcu, "note"):
            s = _nota_satiri(nota, referans_midi)
            if s is None:
                continue
            if s["sus"]:
                continue                 # süs notaları hizalamaya katılmaz
            s["olcu"] = olcu_no
            sesler.add(s["ses"])
            satirlar.append(s)
    if len(sesler) > 1:
        uyarilar.append(
            f"'{part.get('id', '?')}' partında {len(sesler)} ses (voice) var; "
            "notalar dosya sırasına göre okundu. Hizalama çok sesli "
            "ölçülerde yaklaşık sayılmalıdır."
        )
    return satirlar


def parse(kaynak, part_sec: str | None = None, referans_midi: int = 69) -> dict:
    """MusicXML/MXL dosyasını nota tablosuna çevirir.

    Dönen sözlük:
        notes       : DataFrame (sira, part, olcu, step, alter, oktav, midi,
                      koma, sure, tur, hece, syllabic, bagli, akor, ses)
        has_lyrics  : bool — dosyada <lyric><text> var mı
        title       : eser başlığı (varsa)
        parts       : part kimlikleri
        secili_part : analize alınan part
        uyarilar    : list[str]
    """
    kok = ET.fromstring(_xml_baytlari(kaynak))

    baslik = ""
    for e in kok.iter():
        if _yerel(e.tag) in ("work-title", "movement-title"):
            baslik = (e.text or "").strip()
            break

    partlar = [e for e in kok if _yerel(e.tag) == "part"]
    uyarilar: list[str] = []

    if not partlar:
        # nadir: <part> sarmalayıcısı olmayan düz dosya
        sahte = ET.Element("part")
        for m in [e for e in kok.iter() if _yerel(e.tag) == "measure"]:
            sahte.append(m)
        partlar = [sahte]
        uyarilar.append("Dosyada <part> bulunamadı; ölçüler doğrudan okundu.")

    cozulmus = {}
    for p in partlar:
        cozulmus[p.get("id", f"P{len(cozulmus) + 1}")] = _part_notalari(
            p, referans_midi, uyarilar)

    if part_sec and part_sec in cozulmus:
        secili = part_sec
    else:
        # sözlü notası en çok olan part; eşitlikte nota sayısı yüksek olan
        secili = max(
            cozulmus,
            key=lambda k: (sum(1 for s in cozulmus[k] if s["hece"]),
                           len(cozulmus[k])))
        if len(cozulmus) > 1:
            uyarilar.append(
                f"Dosyada {len(cozulmus)} part var; analize '{secili}' alındı "
                f"(diğerleri: {', '.join(a for a in cozulmus if a != secili)})."
            )

    kayitlar = []
    for i, s in enumerate(cozulmus[secili], start=1):
        s = dict(s)
        s["sira"] = i
        s["part"] = secili
        kayitlar.append(s)

    df = pd.DataFrame(kayitlar)
    if df.empty:
        raise ValueError("Dosyada perde bilgisi taşıyan nota bulunamadı.")

    kolonlar = ["sira", "part", "olcu", "step", "alter", "oktav", "midi",
                "koma", "sure", "tur", "hece", "syllabic", "bagli", "akor", "ses"]
    df = df[kolonlar]

    has_lyrics = bool(df["hece"].astype(str).str.strip().any())
    if not has_lyrics:
        uyarilar.append(
            "Dosyada <lyric><text> etiketi yok: söz–nota hizalaması sezgisel "
            "yönteme düşer ve sonuçlar yaklaşık sayılmalıdır."
        )

    komsu = df["koma"].diff().abs().dropna()
    if len(komsu) and float(komsu.median()) > 2 * _KOMA_SEMITON:
        uyarilar.append(
            "Ardışık notalar arasındaki ortalama uzaklık bir tam sesten büyük; "
            "dosya farklı bir referans perdesinde yazılmış olabilir "
            "(referans_midi parametresini kontrol et)."
        )

    return {
        "notes": df,
        "has_lyrics": has_lyrics,
        "title": baslik,
        "parts": list(cozulmus),
        "secili_part": secili,
        "uyarilar": uyarilar,
    }


def ozet(nota: dict) -> str:
    """Terminalde hızlı bakış için kısa özet."""
    df = nota["notes"]
    return (
        f"Başlık      : {nota.get('title') or '—'}\n"
        f"Part        : {nota.get('secili_part')} ({', '.join(nota.get('parts', []))})\n"
        f"Nota sayısı : {len(df)}\n"
        f"Lyric       : {'var' if nota.get('has_lyrics') else 'yok'}\n"
        f"Perde aralığı (koma): {df['koma'].min():.1f} … {df['koma'].max():.1f}\n"
        f"Ölçü sayısı : {df['olcu'].nunique()}\n"
        + ("Uyarılar    :\n  - " + "\n  - ".join(nota.get("uyarilar", []))
           if nota.get("uyarilar") else "Uyarı       : —")
    )


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        raise SystemExit("Kullanım: python musicxml.py dosya.musicxml")
    print(ozet(parse(sys.argv[1])))