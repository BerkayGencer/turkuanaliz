# -*- coding: utf-8 -*-
"""veri_olustur.py — makam tablosu; 48 kaydı doğrudan üretir.

app.py bu dosyadan turkuleri_uret() çağırır. veri.json, sozler.txt gibi ara
dosya yoktur; sözler sozler.py içindedir.
"""

from __future__ import annotations

from sozler import SOZLER

MAKAM_LISTESI = [
    (1, "Adem Havva'yı Yarattı", "Hüseyni", ""),
    (2, "Allah Allah Dedik Ata Bindirdik", "Hüseyni", ""),
    (3, "Amasya'nın Dağları", "Uşşak", "Hicaz"),
    (4, "Amasyalı Zileli", "Uşşak", ""),
    (5, "Bahçeye Getirdi Bir Canan Bizi", "Hüseyni", ""),
    (6, "Bana Cevreyleyip Geyip Dokunma", "Uşşak", ""),
    (7, "Ben Bir Çakı Bıçağıyım", "Uşşak", ""),
    (8, "Ben De Çıktım Fodullu'nun Üstüne", "Hüseyni", ""),
    (9, "Bugün Benim Efkarım Var Zarım Var", "Hicaz", ""),
    (10, "Bulguru Kaynatırlar", "Hüseyni", ""),
    (11, "Çakallar'dan İner Vermiş Kömürü", "Bayati Şiraz", ""),
    (12, "Çıktım Kavak Dalına", "Karcığar", ""),
    (13, "Çıktım Yaylaları Gezdim", "Hüseyni", ""),
    (14, "Dağdan Kestim Çınarı", "Gülizar", ""),
    (15, "Dedem Beni Bir Bahçeye Gönderdi", "Hüseyni", ""),
    (16, "Değirmen Önünde Bir Böyük Tarla", "Uşşak", ""),
    (17, "Dem Be Dem Karşıma Gelen Bülbül", "Uşşak", ""),
    (18, "Dostun Bahçasına Girsem", "Hüseyni", ""),
    (19, "Eğlen Sana Bir Nasihat Edeyim", "Gülizar", ""),
    (20, "Eşimden Ayrıldım Yamandır Halim", "Uşşak", ""),
    (21, "Evleri Görünüyor", "Çargâh", ""),
    (22, "Evlerine Vardım Kapı Sürgülü", "Karcığar", ""),
    (23, "Felek Şad Olacak Günün Görmedim", "Hüseyni", ""),
    (24, "Geldiğiniz Evler Dolu Olsun Nurdan", "Hüseyni", ""),
    (25, "Geline Bakın Geline", "Karcığar", ""),
    (26, "Gelmiş İken Bu Elleri Gezerim", "Nikriz", ""),
    (27, "Gidersen Göndereyim", "Hüseyni", ""),
    (28, "Gidiyom Deme Bana", "Uşşak", ""),
    (29, "Gökyüzünde Bölük Bölük Turnalar", "Hüseyni", ""),
    (30, "Halay Çekin Düzülsün", "Karcığar", ""),
    (31, "Hay Edüben Meydan Harman Başında Duran", "Hüseyni", ""),
    (32, "İnce Çayır Biçilmez", "Hicaz", ""),
    (33, "Kafunun Hitabı İzhar Olmadan", "Uşşak", ""),
    (34, "Karşıdadır Evleri", "Hüseyni", ""),
    (35, "Kız Pınar Başında Testi Doldurur", "Karcığar", ""),
    (36, "Kilo Kilo Elmalar", "Rast", ""),
    (37, "Mail Oldum Hub Cemale Bakmaya", "Muhalif", ""),
    (38, "Meryem Suya Gidiyor", "Çargâh", "Bayati Şiraz"),
    (39, "Pencerede Perde Ben", "Mahur", ""),
    (40, "Pınarın Başına Taş Ben Olayım", "Hüseyni", ""),
    (41, "Sabah Oldu Kaynanam Geldi", "Karcığar", ""),
    (42, "Sabahtan Uğradım Pir Divanına", "Kürdi", ""),
    (43, "Selam Verdik Kadem Bastık", "Hüseyni", ""),
    (44, "Tek Kapıdan Çıktım Yüzüm Peçeli", "Hicaz", ""),
    (45, "Tokat'ın Mezerliği", "Uşşak", ""),
    (46, "Türkiyemiz Şeref Buldu", "Hüseyni", ""),
    (47, "Yazı Yazdım Sokuya", "Karcığar", ""),
    (48, "Yüce Dağ Başında Koyun Güderken", "Basit Suzinak", ""),
]


def turkuleri_uret() -> list[dict]:
    """Uygulamanın okuyacağı 48 kayıt. Diske yazmaz, listeyi döndürür."""
    turkuler = []
    for i, ad, makam, ikincil in MAKAM_LISTESI:
        kayit = {
            "id": i,
            "adi": ad,
            "makam": makam,
            "karar": "",
            "dizi": [],
            "sozler": SOZLER.get(i, "").strip(),
        }
        if ikincil:
            kayit["ikincil_makam"] = ikincil
        turkuler.append(kayit)
    return turkuler


def eksikler() -> list[str]:
    """Arayüzdeki denetim paneli için: boş söz, tanınmayan makam."""
    import nazariye
    bilinen = {m.casefold() for m in nazariye.MAKAMLAR}
    sorun = []
    for i, ad, makam, ikincil in MAKAM_LISTESI:
        if not SOZLER.get(i, "").strip():
            sorun.append(f"{i:02d} · söz boş")
        for m in (makam, ikincil):
            if m and m.casefold() not in bilinen:
                sorun.append(f"{i:02d} · '{m}' tanınmıyor")
    return sorun


if __name__ == "__main__":
    t = turkuleri_uret()
    print(f"{len(t)} kayıt")
    print("eksik:", eksikler() or "—")