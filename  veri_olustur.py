# -*- coding: utf-8 -*-
"""veri_olustur.py — 48 türkünün sözü ve makamı gömülü; veri.json üretir.

Kullanım:
    python veri_olustur.py            # veri.json üret
    python veri_olustur.py --kontrol  # üretileni denetle

sozler.txt gerekmez. Sözleri düzeltmek istediğinde SOZLER içindeki ilgili
numaranın metnini değiştir ve komutu yeniden çalıştır.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BURASI = Path(__file__).resolve().parent
VERI = BURASI / "veri.json"

# (id, türkü adı, anamakam, ikincil makam)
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

SOZLER: dict[int, str] = {
    1: """
ADEM HAVVA'YI YARATTI ADEM HAVVA'YA EL UZATTI HAK TEALADAN NIDA ERDI

HAVVA ANAYI GELİN ETTİLER CENETTE DÜĞÜN ETTİLER
ÜÇ MELEK ORTAYA ÇIKARTTILAR YAKUT MÜCEVHER TAKTILAR YÜZÜNÜN NİKABINI AÇTILAR

ELİNE GINA YAKTILAR GÖZÜNE SÜRME ÇEKTİLER YANAĞINA KEKÜLLER KESTİLER

İNCİ TAKDILAR BOYNUNA VERDILER ADEM ATANIN KOYNUNA DÜNYA GELMEDİ AYNINA
""",
    2: """
ALLAH ALLAH DEDİK ATA BİNDİRDİK (leyli can) HAYIR DUAYLA YOLA GÖNDERDİK GIBLE TARAFINDA ELDEN ALDIRDIK (leyli can)
N'ETTİN KIZILIRMAK ALLI GELİNİ (ah Zilha gelini)
EY MARTİN GETİR ŞU GARTALI VURALIM DALGIÇ GETİR ŞU GELİNİ BULALIM BİZ GELİNSİZ NASIL KÖYE VARALIM N'ETTİN KIZILIRMAK ZİLHA GELİNİ (aman aman gülümü)
EY KIZILIRMAK BIRAKMAMIŞ HUYUNU KURBAN ETTİK SÜRÜLERİ KOYUNU GÖREMEDİM GÜVEYİNİN BOYUNU N'ETTİN KIZILIRMAK ZİLHA GELİNİ (aman aman gülümü)
""",
    3: """
AMASYA'NIN DAĞLARI ÜZÜMLÜDÜR BAĞLARI PEK HOŞUMA GİDİYOR SAÇLARİNİN BAĞLARI

HAYDİ HAYDİ CİMDALLI KIZLAR GİYER BİNDALLI GÖNÜL GÜZELE BAĞLI ŞİMDİ KIZLAR İLVANLI

KÖŞE BAŞI MEYHANE ASMADANDIR KAPUSU BEN GÖZÜME ALDIRDIM ON BEŞ SENE MAPUSU
""",
    4: """
AMASYALI ZİLELİ PINARLARI LÜLELİ DE yar yar yar yar PINARA BİR KIZ GELMİŞ ELİ KOLU KINALI DA yar yar yar yar

KARA TAVUK KAÇIYOR

KANADINI AÇIYOR DA yar yar yar yar

BILDIR Kİ SEVDİĞİM YAR

BU YIL BENDEN KAÇIYOR DA yar yar yar yar

ALTINI BOZDURAYIM SIRAYA DİZDİREYİM yar yar yar yar ELMA ARMUT DEĞİLSİN CEBİMDE GEZDİREYİM yar yar yar yar

ÜZÜM KOYDUM SEPETE

YAR OTURUR TEPEDE yar yar yar yar BEN BİR YENİ YAR SEVDİM ŞAN OLSUN MEMLEKETE yar yar yar yar
""",
    5: """
(ah aman) BAHÇEYE GETİRDİ BİR CANAN BİZİ GÖRDÜM O BAHÇANIN GÜLLERİ SERHOŞ ESER BAD-I SABA YAĞAR YAĞMUR SALINIR SELVİNİN DALLARI SERHOŞ (yar yar güzelim yar)

(ah aman) BÖĞÜN YAR GELİYOR YAR ÜSTÜNE HİÇ BAKMIYOR YARENİNE DOSTUNA YAZ GELİNCE ÇAYIR ÇİMEN ÜSTÜNE ÇAYIRIN ÇİMENİN ELLERİ SERHOŞ (yar yar güzelim yar)
""",
    6: """
BANA CEVREYLEYİP GEYİP DOKUNMA NAZ EDERKEN HATIRIMA DOKUNMA

AĞAM DA GEL GEL

PAŞAM DA GEL GEL

GÜLÜMDE GEL GEL GEL

GÜL YERİNE DİKENLERİ SOKUNMA SANA HASBAHÇADA GONCA GÜLLER VAR

NEYLERSİN DE ELİN GÜLÜN ARARSIN SANA HASBAHÇADA GONCA GÜLLER VAR

EĞİLİP DE SERÇEŞME'DEN SU İÇME SANA ABU HAYAT BUNCA GÖLLER VAR
""",
    7: """
(Haleylim Sevdiğim) BEN BİR ÇAKI BIÇAĞIM (Haleylim Sevdiğim) YALAN DEĞİL GERÇEĞİM (Haleylim Sevdiğim) KİM OLSA SEVER BENİ (Haleylim Sevdiğim) BEN BİR CAHİL UŞAĞIM

(Haleylim Sevdiğim) SARISIN SEÇEMEDİM (Haleylim Sevdiğim) GÜZELSİN GEÇEMEDİM (Haleylim Sevdiğim) SEVDAN BİR YEŞİL İPEK (Haleylim Sevdiğim) DOLAŞTI AÇAMADIM

(Haleylim Sevdiğim) ELMA ATTIM NAR GELDİ (Haleylim Sevdiğim) DAR SOKAKTAN YAR GELDİ (Haleylim Sevdiğim) İLİŞMEYİN YARİME (Haleylim Sevdiğim) İKİ AYDA BİR GELDİ
""",
    8: """
BEN DE ÇIKTIM FODULLU'NUN ÜSTÜNE (ey) ŞAHİN GİBİ OTURMUŞDU POSTUNA (ey) GUŞLUK MEHELLERİ PUNAR ÜSTÜNE (ey) BİR SU GÖNDER GIZ TASINAN TASINAN

VAR GİT OĞLAN VAR GİT DELİ OLMUŞSUN DELİ DEĞİL SEN MEYLİNİ BULMUŞSUN EL SÖZÜNE UYMUŞ BURAYA GELMİŞSİN CANIM ÇIKSA SUYU VERMEM TASINAN

ÇOKTAN BERİ AT ÜSTÜNDE DURURUM (ey) YA SUYU ALIR YA BURDA ÖLÜRÜM (ey) ÇEKER SENİ GUBUR'UNAN VURURUM (ey) BİR SU GÖNDER GIZ TASINAN

HİÇ BU EMANETE HİLE OLUR MU DOST OLAN DOST GUSURUNA GALUR MU OĞLAN ÇAL BAKALIM GUBUR ALIR MI CANIM ÇIKSA SUYU VERMEM TASINAN

AÇI DEMEM BEN BU SUDAN İÇERİM (ey) TÜKMEN OLUR YAYLALARA GÖÇERİM (ey) GIZ SENİ ŞİMDİ PALAYNAN BİÇERİM (ey) BİR SU GÖNDER GIZ TASINAN

TERZİ OLAN TÜRLÜ BİÇER LİBAYI OĞLAN BAŞIMA DA YIĞDIN OBAYI SU YERİNE ŞİMDİ İÇERSİN AĞIYI CANIM ÇIKSA SUYU VERMEM TASINAN
""",
    9: """
BUGÜN BENİM EFKARIM VAR ZARIM VAR DEĞME FELEK DEĞME (Değme) TELİME BENİM GÜLYÜZLÜ CANANI (Dost Dost) ELDEN ALDIRDIM ECEL OKU DEĞDİ (Değdi) GÜLÜME BENİM DEĞME ZALIM DEĞME (Değme) GÜLÜME BENİM

LOKMAN HEKİM GELSE (Dost Dost) SARMAZ YARAYI HİLEBAZ DOSTUNAN (Dost Dost) AÇTIK ARAYI NE KÖŞKÜMÜ KOYDU (Dost Dost) NE DE SARAYI BAYKUŞLAR TÜNEDİ (Dost Dost) DALIMA BENİM DEĞME ZALIM DEĞME (Değme) DALIMA BENİM

ÖZLEMİ'YEM BAŞIM (Dost Dost) DUMANLI DAĞLAR GÖZLERİN YAŞLI DA (Dost Dost) İÇİM KAN AĞLAR GÜZ AYLARI GELDİ (Hey Dost) BOZULDU BAĞLAR HAZAN YELİ DEĞDİ (Dost Dost) GÜLÜME BENİM DEĞME ZALIM DEĞME (Değme) GÜLÜME BENİM
""",
    10: """
BULGURU KAYNATIRLAR GÜZELİ AĞLATIRLAR ŞU AMASYA GENÇLERİ SİNİ SİNİ OYNATIRLAR

HEY GİDİ KENAN'IM

AÇMA YORGANIM

ÜŞÜR HER YANIM

SARIL A CANIM DOLDUR İMANIM

KÖŞE BAŞINDA DURDULAR MÜŞAVERE KURDULAR ON BEŞ YİĞİT İÇİNDE KENAN'IMI VURDULAR

TOZANLI DÜZDE KALDI GÖZLERİM İZDE KALDI OĞLANI BİR DERT ALDI DERMANI KIZDA KALDI
""",
    11: """
ÇAKALLAR'DAN İNER VERMİŞ KÖMÜRÜ MEVLAM VERSİN NAFİYE ME ÖMÜRÜ ANAMA DA BABAMA DA VERSİN GAFİL ÖLÜMÜ

AMAN DA BEYİM GEZDİR BENİ DOLAŞTIR BEN YANGINAM NAFİYE'ME ULAŞTIR NAFİYE'MİN BAKIŞLARI İLAÇTIR

ÇAKALLAR'DAN KESMİŞLER DE ÜZÜMÜ BANA GÖSTER NAFİYE'MİN YÜZÜNÜ KARAR VERDİM ALMAM ARTIK SÖZÜMÜ
""",
    12: """
ÇIKTIM GAVAK DALINA DALINI BUDAKLADIM ANNESİNİN YANINDA KIZINI GUCAKLADIM

EY SARIGIZ SARIGIZ SEN TAVUK OL BEN HOROZ SEN ORADA BEN BURDA DURAMIYOM YALINIZ

YAYLANIN ÇİMENİNDE OĞLAKLAR (KOYUNLAR) MELEŞİYOR YARİMİN DUDAKLARI BENİMLE SÖYLEŞİYOR
""",
    13: """
ÇIKTIM YAYLALARI GEZDİM LALELERDEN MERCAN DİZDİM BEN O GÜLDEN ÇOKTAN BEZDİM

YANDIM DOLANA FIRLANA GÜLÜM SERHOŞ BEN DİVANA

ÇIKTIM YAYLA OBASINA DÜŞTÜM AHU SEVDASINA YANDIM YARIN EDASINA
""",
    14: """
DAĞDAN KESTİM ÇINARI (yavrum) ÇINARIN DALI SARI AĞLAMAKTAN KURUDU (yavrum) GÖZLERİMİN PINARI

UYANAMIYOM YAVRUM UYANAMIYOM BEN DE BU GURBETLİĞE DAYANAMIYOM

AY DOĞAR AYAZLANIR

(yavrum) GÜN DOĞAR BEYAZLANIR O YAR BENİ GÖRÜNCE (yavrum) HEM GÜLER HEM NAZLANIR

YANGIN BACALAR GİBİ YANIP TÜTMELİ BU SEVDANIN ELİNDEN NERE GİTMELİ

KAPIDAN DIŞA BAKTIM (yavrum) BİR BÖLÜK KUŞA BAKTIM NE HAYIRSIZ YAR İDİN (yavrum) ARKANDAN BOŞA BAKTIM

ÖYL'OLSUN DA KÖMÜR GÖZLÜM ÖYL'OLSUN KEDER ETME BU YILLIK DA BÖYL'OLSUN
""",
    15: """
DEDEM BENİ BİR BAHÇIYA GÖNDERDİ VARDIM O BAHÇANIN GÜLLERİ BİR HOŞ YEL ESER DE ÜĞRÜN ÜĞRÜN ÜĞRÜNÜR ÜĞRÜNÜR SELVİNİN DALLARI BİR HOŞ
EĞER O BAHÇANIN BAĞBANI VARSA GÜLÜNÜ DERDİRMİŞ GERÇEK ER İSE EĞER O BAHÇANIN İSMİ DİL İSE SULTAN SERHOŞ OLMUŞ DİLLERİ BİR HOŞ
""",
    16: """
DEĞİRMEN ÖNÜNDE BİR BÖYÜK TARLA BABA BEN ÖLÜYOM PARAYI YOLLA GENDİN GELEMEZSEN EMEMNEN YOLLA

GIYMA MALİK GIYMA NAR DANESİYİM ANAMIN BABAMIN BİR DANESİYİM

DEĞİRMEN ÖNÜNDE BİR SIRA SÖĞÜT HİÇ AHBABIM YOĞMUŞ VERMEDİ ÖĞÜT BABAMIN UĞRUNA ÖLEN BİR YİĞİT
""",
    17: """
(hey) DEM BE DEM GARŞIMA GELEN (bülbül bülbül bülbül bülbül)

AKLIMI BAŞIMDAN ALAN (bülbül)

SERİMİ SEVDAYA SALAN (ey bülbül oy bülbül bülbül oy) GÖZÜ GAŞI GARA BÜLBÜL

YARİ GÖRDÜM OTAĞINDA (bülbül bülbül bülbül) SEVERİM HUBLAR ÇAĞINDA (bülbül) CENNETİN FİRDEVS BAĞINDA (ey bülbül oy bülbül bülbül) VAR GÜLÜNÜ ARA BÜLBÜL
""",
    18: """
DOSTUN BAHÇASINA GİRSEM TOMURCUK GÜLLERİN DERSEM EL GÖĞÜSTE SELAM VERSEM DURUR DA NAZLANI NAZLANI

BAK ŞU DİLBERİN NAZINA SÜRMELER ÇEKMİŞ GÖZÜNE ZİLİFLERİN YÜZÜNE DÖKER DE NAZLANI NAZLANI DÖNMELİ NAZLANI NAZLANI

BENİM YARİM MERDANE GÜLLER İÇİNDE BİR DANE ZİLİFLERİN GERDANE DÖKER DE NAZLANI NAZLANI DÖNMELİ NAZLANI NAZLANI
""",
    19: """
EĞLEN SANA BİR NASİHAT EDEYİM HATIRDAN GÖNÜLDEN GEÇİCİ OLMA YİĞİDİN BAŞINA BİR HAL GELİNCE HALİN NADENLERE AÇICI OLMA

ARİF OL MECLİSDE KELAMI DİNLE EL İKİ SÖYLERSE SEN BİRİN SÖYLE ELİNDEN GELDİKÇE SEN EYLİK EYLE DARILIP DA BAŞA GAKICI OLMA

EL ARİFDİR GÖZEDİRLER FENDİNİ DAĞIDIRLAR DUZAĞINI BENDİNİ ALÇAKLARA OTUR GÖZET KENDİNİ GATI YÜKSEKLERDEN UÇUCU OLMA
""",
    20: """
EŞİMDEN AYRILDIM YAMANDIR HALIM ADETTİR AŞIĞIN HALİ BÖYL'OLUR YAR FİKRİMİ ÇELDİ ÇEVRİLDİ YOLUM MECNUN DEDİKLERİ DELİ BÖYL'OLUR

CANA İLAÇ İMİŞ AŞKIN ZİRABI BÜLBÜL GÜL DALINDA ÇEKER GÜLABI BENİ MESTEYLEDİ AŞKIN ŞARABI DOST ELİNDEN GELEN DOLU DA BÖYL'OLUR

MÜRAYI OLANLAR BU SIRRA ERMEZ GÖĞSÜNDE İMAN OLAN AŞIĞA KIYMAZ YANINA YAKLAŞAN KOKUNA DOYMAZ FİRDEVS-İ ALANIN DA GÜLÜ BÖYL'OLUR
""",
    21: """
EVLERİ GÖRÜNÜYOR

GÖNÜLDÜR YERİNİYOR EY ÇEKİLECEK DERT DEĞİL MEVLAM SABIR VERİYOR UYANAMIYOM ANAM DAYANAMIYOM

YEMENİMİN YEŞİLİ BEN BULAMAM EŞİNİ EY AYRILAN KAVUŞMAZ MI SİL GÖZÜNÜN YAŞINI UYANAMIYOM ANAM DAYANAMIYOM

EVLERİ YOL ÜSTÜDÜR KEMERİ BEL ÜSTÜDÜR HER GÜN GEL GEÇ BURADAN KOY DESİNLER DOSTUDUR UYANAMIYOM ANAM DAYANAMIYOM
""",
    22: """
EVLERİNE VARDIM KAPI SÜRGÜLÜ

SİYAH SAÇLAR SIRMA İLE ÖRGÜLÜ (a leylim bir tanem gel gel)

BENİM YARİM ANNESİNDEN GÖRGÜLÜ

HADİ YOSMAM BEYHUDE CİLVELENME (a leylim bir tanem gel gel)

UZUN OLUR AMASYA'NIN SELVİSİ

BEN DE BİLMEM BENİM YARİM HANGİSİ (a leylim bir tanem gel gel)

İNCE BELLİ FİDAN BOYLU KENDİSİ

HADİ YOSMAM BEYHUDE CİLVELENME (a leylim bir tanem gel gel)
""",
    23: """
FELEK ŞAD OLACAK GÜNÜN GÖRMEDİM (görmedim) GARİP GÖNLÜM BİR EFKARA DÜŞÜRDÜN EL UZADIP GONCA GÜLÜN DERMEDİM BÜLBÜL GİBİ İNTİZARA DÜŞÜRDÜN (canan düşürdün)

BİR ZÜLF-Ü SİYAHIM ELİMDEN ALDIN (cananım aldın) GÜNAHIM NEYİDİ HEY ZALIM N'OLDUN AHIRINDA BENI GURBETE SALDIN AKIL ERMEZ BİR DİYARA DÜŞÜRDÜN (canan düşürdün)

AKIL ERMEZ ŞU FELEĞİN İŞİNE (canan işine) DOYULUR MU CÜNBÜŞÜNE CUŞUNA AHİRİNDE AĞU KATTI AŞIMA EYUB'A DERT VERİP YARA DÜŞÜRDÜN (canan düşürdün)
""",
    24: """
GELDİĞİNİZ EVLER DOL'OLSUN NURDAN BİZ DE BÖYLE GÖRDÜK ULUDAN PİRDEN YARDIMCIMIZ OLSUN OL ŞAH-I MERDAN Serbest : GELSİN HİZMET EHLİ SEMAH EYLESİN

ERENLER ÖNÜNDE UYUYUP YATTIM GÜHER DÜNYASINDA DERYAYA BATTIM KIRKLARIN ÖNÜNDE BİR SEMAH TUTTUM ON İKİ İMAM ŞAH-I MERDAN ÖNÜNDE

BEN DE BİLİR İDİM KENDİ HALİMİ SÜKÜR KOKULADIM CENNET GÜLÜNÜ SERDİLER SOFRAYU SUNDUM ELİMİ ON İKİ İMAM ŞAH-I MERDAN ÖNÜNDE

SEMAH EYLEYENLER HASLAR HASIDIR SEMAH EYLEMEYEN HAKK'IN NESİDİR ABDAL PİR SULTANIM ER NEFESİDİR GELSİN HİZMET EHLİ SEMAH EYLESİN

YA MUHAMMET MUSTAFA

YA ALİYEL MURTAZA HASAN HÜSEYİN AŞKINA YARDIM EYLE DÜŞKÜNE ZEYNEL ABİDİN AŞKINA

GER DERDİME DERMAN EYLE

GEL HAKK'TAN DİLEK DİLE MAHDİ SAHİP ZAMAN GELE DEDEMOĞLU SECDE KILA GER DERDİME DERMAN EYLE
""",
    25: """
GELİNE BAKIN GELİNE KINALAR YAKMIŞ ELINE GÖREN MAŞALLAH DESİN NAZAR DEĞMESİN GELİNE
TUZ KABINI TUZSUZ KOYAN ANASINI KIZSIZ KOYAN KOCA EVİ ISSIZ KOYAN KIZIM KINAN KUTLU OLSUN

BİNER ATIN İYİSİNE
GİDER YOLUN KIYISINA
SELAM EDİN DAYISINA
KIZIM KINAN KUTLU OLSUN

KIZ ANASI KIZ ANASI HANİ BUNUN ÖZ ANASI BAK KIZIN GELİN OLUYOR GEL AĞLA KIZIN ANASI
""",
    26: """
(ah) GELMİŞ İKEN BU ELLERİ GEZERİM ÖLÜM İLE AYRILIĞIN ELİNDEN (efendim ey ey) DERTLİ YOK Kİ ŞU DERDİMİ YAZAYIM ÖLÜMÜNEN AYRILIĞIN ELİNDEN (efendim ey ey)

(ah) ÖLÜM YOLU ÜSTÜMÜZE UĞRATTI CİĞERİMİ DOĞUZ DOĞUZ DOĞRATTI (efendim ey ey) AYRILIK DA YAŞIN YAŞIN AĞLATTI ÖLÜMÜNEN AYRILIĞIN ELİNDEN (efendim ey ey)
""",
    27: """
GİDERSEN GÖNDÜREYİM (eser yel) PABUCUN DÖNDÜREYİM (yar yar) YAR BENİ BİLE GÖTÜR (eser yel) YA KENDİM ÖLDÜREYİM (yar yar)

ESER YEL ETTİN BENİ YAR YAR İNCE TEL ETTİN BENİ YAR YAR SEVİP DE ALAMADIM ESER YEL İREZİL ETTİN BENİ YAR YAR

GİDİYOM SUVAZ'A BEN (eser yel) DAYANAMAM NAZA BEN (yar yar) YENİ YENİ VURULDUM (eser yel) GERDANI BEYAZA BEN (yar yar)

GİDİYOM SÖZ OLMASIN (eser yel) MANGALDA KÖZ OLMASIN (yar yar) SU SERPEYİM YOLUNA (yar yar) FİSTANIN TOZ OLMASIN (eser yel)
""",
    28: """
GİDİYOM DEME BANA (da) GALIR HATIRIM SANA ALT'AYIN ÜÇ GECESİ (de) MİSAFİRİM BEN SANA

Bağlantı: HAYDİN ESMERİM HAYDİ DE BAKIŞIN BENİ BAYDI DAL BOYUN BENİ BAYDI İLİN NAZLI YARİNE DE NASIL DİYELİM HAYDİ

ERZURUM VAN DOLAŞTI (da) BÜLBÜL DALA DOLAŞTI MURAD ALACAK SIRADA GAHBE FELEK ULAŞTI

İNCELDİM HİLAL OLDUM (da) BİLMEDİM NE HAL OLDUM GÜNDÜZ HAYALİN İLE (de) GECE UYKUDAN OLDUM
""",
    29: """
GÖKYÜZÜNDE BÖLÜK BÖLÜK DURNALAR (leyli leyli durnalar ey) NEREDEDİR MESKENİNİZ ELİNİZ BİR NAME YAZAYIM YARE GÖTÜRÜN (leyli leyli götürün ey) DOST ELİNE UĞRAR M'OLA YOLUNUZ

TELLİ DURNAM GÖKYÜZÜNÜN GÜLÜDÜR (leyli leyli gülüdür ey) ESİP KÖNDUCAĞIN BAĞDAT ELİDİR GÖZÜM YAŞI MAHRAMALAR ÇÜRÜDÜR (leyli leyli çürüdür ey) AŞAMAZSAN TELLİ DURNAM DÖN GERİ
""",
    30: """
(uf aman ey) HALAY ÇEKİN DÜZÜLSÜN SÜRMELİ GÖZLER SÜZÜLSÜN HALEYE GİRMEYENİN VURUN BOYNUNDAN ÜZÜLSÜN

(uf aman ey) İNDİM NANE BİÇMEĞE EĞİLDİM SU İÇMEĞE BAKTIM Kİ YAR GELİYO KANETLENDİM UÇMAYA

(uf aman ey) YEMENİSİ ÇATMALI İÇİNE GÜL KATMALI YAR ORADA BEN BURDA NASIL YALUNUZ YATMALI
""",
    31: """
(hey) HAY EDÜBEN MEYDAN HARMAN BAŞINDA DURAN (canan bir duran) AĞLAR AĞASI YANIMDA GEREK BİR ELİYNEN YEDİ (aman) GEYİM NAL GIRAN BÖĞÜN DEMİRCİOĞLU YANIMDA GEREK

(hey) PADİŞAH BAKIŞLI (aman) ELİ BARUTLU (canan barutlu)

DEMİR ASLAN HUYLU GABLAN SUFATLU

CİNTİYA KILIÇLI (aman) GOLU GUVVATLU (guvvatlu)

BÖĞÜN KÖSE KENAN YANIMDA GEREK

(hey) KÖROĞLU'YUM ADIM ADIM İRUŞEN ALİ AYVAZ'I GÖRMESEM OLURUM DELİ HEZERAN GALKANLI (aman) ELİ CİDALI (canan cidalı) BÖĞÜN EŞABALI YANIMDA GEREK
""",
    32: """
İNCE ÇAYIR BİÇİLMEZ (de) SU BULANIK İÇİLMEZ (de) BANA YARDAN GEÇ DERLER (de) YAR DATLIDIR GEÇİLMEZ (de)
ELİF ÜSTÜNDE MİMLER (de) BÜLBÜL GAFESTE İNLER (de) BENİM GALBİMDE SENSİN (de) SENİN GALBİNDE KİMLER (de)
SUYA GİDER YORULMAZ (da) SU YOLUNDA DURULMAZ (da) GEL BERABER GEZELİM (de) ANNEN BABAN DARILMAZ (da)
""",
    33: """
KAF U NUN HİTABI İZHAR OLMADAN BİZ BU KAİNATIN İBTİDASIYIZ KİMSELER VASIL-I DİDAR OLMADAN BİZ KABE-İ KAVSEYNİN EV EDNASIYIZ
YOK İKEN ADEM'LE HAVVA ALEMDE HAK İLE HAK İDİK SIRR-I MÜPHEMDE BİR GECECİK MİHMAN KALDIK MERYEM'DE HAZRETİ İSA'NIN ÖZ BABASIYIZ
"KÜNTÜ KENZ" SIRRININ OLDUK AGAHI AYN'EL YAKIN BİLDİK CEMALLULLAH'I EY HOCA BİZDEDİR SIRR-I İLAHİ BİZ HACI BEKTAŞ'IN FUKARASIYIZ
BİZE "PEDER" DEDİ TIFL-I MESİHA "RABBİ ERNU" DİYE ÇAĞIRDI MUSA "LEN TERANİ" DİYEN İDİK BİZ SANA BİZ TUR-İ SİNA'NIN TECELLASIYIZ
ZAHİDA AŞİNAMIZ "İNNA FETAHNA" HARABİ KEMTERİ SERSERİ SANMA BİR KILI KIRK YARAN KAMİLİZ AMMA PİR BALIM SULTAN'IN BUDALASIYIZ
""",
    34: """
KARŞIDADIR EVLERİ Hele Yandım YAYILIR DEVELERİ Diley Diley Sallan Da Gel

OTURMUŞ İNEK SAĞAR Hele Yandım TERLEMİŞ SİNELERİ Diley Diley Sallan Da Gel

KÖPRÜDEN GEÇEMİYOM Hele Yandım DÜŞ GÖRDÜM SEÇEMİYOM Diley Diley Sallan Da Gel

SEN BENDEN GEÇTİN AMMA Hele Yandım BEN SENDEN GEÇEMİYOM Diley Diley Sallan Da Gel
""",
    35: """
KIZ PINAR BAŞINDA TESTİ DE DOLDURUR TESTİNİN KULPUNA (höngül de höngül höngül höngül de) ŞAHİN KONDURUR KIZ SENİN YAN BAKIŞIN İNSANI ÖLDÜRÜR

LENGO LENGO LENGO (HÖNGÜL DE HÖNGÜL HÖNGÜL) DAYANAMIYOM GAYRI

GECELERİ YALINIZ YATAMIYORUM GAYRI

KIZ PINARIN BAŞINDA HARMANIN MI VAR SIRMANIN TELİNDEN YORGANIN MI VAR BENİ ÖLDÜRMEYE FERMANIN MI VAR
""",
    36: """
KİLO KİLO ELMALAR PAZARLARDA SATARLAR AMASYA'NIN GENÇLERİ (ley ley ley leylam) YÜREKLERİ YAKARLAR (HEM OKUR HEM YAZARLAR)
BAHÇELERE KAR GELİR KİLO KİLO NAR GELİR AMASYA'NIN GENÇLERİ (ley ley ley leylam) AKŞAM EVE ER GELİR
AMASYA'NIN BARDAĞI BİRİ OLMASSA BİR DAĞI MEHMEDİYLE ŞAN DOLU (ley ley ley leylam) (Mehmetciği şanlıdır)
CARCURUM ERAT YATAĞI
PENCERESİ PERDELİ
OLDUM BENDE BİR DELİ
YARE KÜSMÜŞ GİDİYOR (ley ley ley leylam) MECNUN OLDUM DÖN GERİ (YARE KÜSÜP GİTMEZLER) (AMASYA'NIN GENÇLERİ)
""",
    37: """
MAİL OLDUM HUB CEMALE BAKMAYA ŞU DERTLİ SİNEMİ DOĞRAR GİDERİM HASİRET EYLEYİP MİHNET ÇEKMEDEN VARIP DOST ELİNE UĞRAR GİDERİM

ÇOK CAHDETTİM YAR HALİMDEN BİLMEDİ NİÇİN ARZUHALİM GABUL OLMADI GUSURUM ÇOK ELDE VADEM DOLMADI OL SEBEPTEN GÜLMEZ AĞLAR GEZERİM
""",
    38: """
MEYREM SUYA GİDİYOR SAÇLARI GEL GEL EDİYOR

GIZ MEYREM MEYREM MEYREM GÖZLERİ YAŞLI MEYREM RASTIKLI KAŞLI MEYREM

MEYREM İNEK SAĞIYOR SAÇLARI YERE DEĞİYOR

GARŞIDADIR EVLERİ YAYILIR DEVELERİ
""",
    39: """
PENCEREDE PERDE BEN YENİ DÜŞTÜM DERDE BEN YARDAN EVVEL ÖLÜRSEM (Baygın Hamide'm) NASIL YATAM YERDE BEN

HAYDİ DE TELLENİVER

BİRAZICIK EYLENİVER

ASKER OLDUM GİDİYOM (Baygın Hamide'm)

KADERİNE SAYIVER

EVLERİ GÖRÜNÜYOR

GÖNÜLDÜR YERİNİYOR

ÇEKİLECEK DERT DEĞİL (Baygın Hamide'm)

MEVLAM SABIR VERİYOR

KÜP İÇİNDE İREÇEL İYİ GÜN GELİR GEÇER KÖTÜYE MEYİL VERME (Baygın Hamide'm) AH İLE ÖMRÜN GEÇER
""",
    40: """
PINARIN BAŞINA DAŞ BEN OLAYIM ALE GÖZ ÜSTÜNE GÁŞ BEN OLAYIM YALINIZ YATANA EŞ BEN OLAYIM ÖYL'OLUR BÖYL'OLUR KÖYLÜ GÜZELİ AL GEYER PUL GEYER AKŞAM UZERI
GALENİN ARDINA EKELLER DARI EKELLER BIÇELLER EDELLER KARI YAR İÇİN SAKLARLAR HAYVAYI NARI ÖYL'OLUR BÖYL'OLUR İĞDELİ GELİN İĞDESİN ALDIRMIŞ SEVDALI GELİN

HEY GARA MOLLA OKUYALIM YAZALIM SIRRIMIZI SIR BİLMEZE DÜZELİM BU YILLIK DA BÖYLE YARSIZ GEZELİM
HEY DALLİKE DALLİKE KIZ DALLİKE DALLİKE
DALLİKE DERLER ADIMA DOYAMADIM DADINA DALLİKENİN BABASI ÇAMURA DÜŞMÜŞ ABASI GIZIN GÖNLÜ OLUNCA NE HALT EDER BABASI
""",
    41: """
SABAH OLDU GAYNANAM GELDİ BU NE HALİN GELİN KIZIM DEDİ KAYNANACIĞIM CİĞERİ KEDİLER YEDİ OĞLUM GELSİN HALLEŞİN DEDİ

AH O KEDİYİ TUTU TUTUVERSEM TÜYLERİNİ YOLU YOLU VERSEM SOKAĞA KATI KATIVERSEM

ÖĞLEN OLDU GÖRÜMÜM GELDİ NEDİR HALİN YENGE HANIM DEDİ GÖZÜM CİCİM CİĞERİ KEDİLER YEDİ ABİM GELSİN SEN GÖRÜRSÜN DEDİ

AKŞAM OLDU KOCAM GELDİ GETİR HANIM CİĞERİ YİYELİM DEDİ EFENDİM CİĞERİ KEDİLER YEDİ TOPLA EŞYALARINI ÇIK DIŞARI DEDİ

YATSIYA DA GAYNATAM GELDİ NEDİR HALİN GELİN HANIM DEDİ GAYNATACIM CİĞERİ KEDİLER YEDİ ÇAĞIRIN İMAMI GELSİN DEDİ

YATSIDA SONU İMAM GELDİ BU NE HAL GELİN HANIM DEDİ İMAM EFENDİ CİĞERİ KEDİLER YEDİ İKİ GURUŞ ON PARA NİKAHIN DEDİ
""",
    42: """
SABAHTAN UĞRADIM PİR DİVANINA PİR DİVANI GÜLDÜR GÜL OTURMUŞ TAHT-I SARAYINA TAHT-I SARAYI GÜLDÜR GÜL

BÜLBÜLÜYEM CAN GÜLÜ YAR TATLI TATLI SEVGİLİYEM DALDAKİ BÜLBÜLÜYEM BÜLBÜLÜMÜZ GÜLÜMÜZ EFKARIMIZ PİRİMİZ

SUNA BÜLBÜL CAN BÜLBÜL

ŞU BÜLBÜL

NAŞI BÜLBÜL

GALEMLER GAŞI BÜLBÜL SEHER VAKTİ ÖTÜNCE AĞLADIR TAŞI BÜLBÜL YA BÜLBÜL

BÜLBÜL BİR GARİP KUŞTUR ÖTÜŞÜYOR NE HOŞTUR BEN BÜLBÜLÜ GINAMAM AYRILIK ÇETİN İŞTİR

GÜLDEN TERAZİ YAPTILAR GÜLÜ GÜLNEN DARTTILAR GÜL ALDILAR GÜL SATTILAR ÇARŞI PAZAR GÜLDÜR GÜL
""",
    43: """
(Ah Aman)
SELAM VERDİK KADEM BASTIK BU YERE SÖYLE AŞIK BU KAMİLLER YERİDİR KURBAN OLAM YANINDAKİ ŞU PİR'E SÖYLE KARDEŞ BU KAMİLLER YERİDİR

YAR YAR NAZENİM
YAR YAR GÜZELİM
YAR YAR BİREYLEN EYLEN
(Ah Aman)
CEHTEYLEKİ KAMİLLERE YETESİN METAİNİ KIYMETİYLE SATASIN ERBABININ NASİHATİN TUTASIN SÖYLE KARDEŞ BU KAMİLLER YERİDİR

(Ah Aman) OŞMANİ'YİM PİRDEN DOLU İÇERİM DÖRT KİTABIN MANASINI SEÇERİM AĞZIMDAN DİLİMDEN CEVHER SAÇARIM BENDE BİLDİM BU KAMİLLER YERİDİR
""",
    44: """
TEK KAPIDAN ÇIKTIM YÜZÜM PEÇELİ AHBAPLAR OTURMUŞ İKİ GEÇELİ (vay vay) HULUSİ'M DE ALNI SIRA PERÇEMLI

Bağlantı: NEYLEYİM DÜNYADA DÜNYA MALINI GÖNÜL ARZEDİYOR ESKİ HALİNİ (vay vay)

DAĞDAN YUVARLANDI KAYALARIMIZ GAM İLE YOĞRULDU MAYALARIMIZ (vay vay) N'OLA TAŞ DOGURSAYDI ANALARIMIZ

MEZARIMI HELVACI'YA EŞSİNLER AL YEŞİLİ ÜZERİME ÖRTSÜNLER (vay vay) GELEN GEÇEN YAZIK OLMUŞ DESİNLER
""",
    45: """
(ah) TOKAT'IN MEZERLİĞİ (de) TOP BİTER ÜZERLİĞİ DÜNYA GÜZELİNE BENZER YARİMİN GÜZELLİĞİ

HOPTİNA NİNANAY TONBUL GELİN HOPTİNA NİNANAY ŞU KİMİN YARİ HOPTİNA NİNANAY SEN GEL BERİ

(vay) TOKAT'A VARACAĞIM (da) İFADE VERECEĞİM DÜNYA GÜZELLE DOLSA (da) GIZ SENİ ALACAĞIM

ARMUDUN DİBİ GUYU (da) UYU SEVDİĞİM UYU

ADAM SARHOŞ MU OLUR (da) İÇDİĞİN ÜZÜM SUYU
""",
    46: """
TÜRKİYE'MİZ ŞEREF BULDU İNŞALLAH MEYDANI ALDI ANKARA'DAN EMİR GELDİ ÇOK YAŞASIN TÜRK MİLLETİ

ATATÜRK'TEN İLHAM OLA TÜRKİYE ŞAD OLUP GÜLE CÜMLE AMİNLERİMİZ BİLE ÇOK YAŞASIN TÜRK MİLLETİ

GELDİ ŞEN EYLEDİ BİZİ DİLDE ZİKREDELİM SİZİ İNÖNÜ İSMET ASLAN FEYZİ ÇOK YAŞASIN TÜRK MİLLETİ

MERZİFON'DUR ŞİFA YURDU OTURANLAR MERTLER MERDİ DÖRT ALAYDIR BİR KOLORDU ÇOK YAŞASIN TÜRK MİLLETİ

AŞIK MUSA MEDHE BAŞLAR ŞEN OLDU CÜMLE GARDAŞLAR HÜR YAŞADI BURDA GENÇLER ÇOK YAŞASIN TÜRK MİLLETİ
""",
    47: """
YAZI YAZDIM SOKUYA GELEN GİDEN OKUYA ERGEN GEZEN GÜZELLER HALI KİLİM DOKUYA

HEY KÜŞTAHLI KÜŞTAHLI OYNAMAYA İŞTAHLI

BAHÇANIZDA GÜL VAR MI GÜL DİBİNDE YOL VAR MI BEN SİZE GELECEĞİM EVİNİZDE YER VAR MI

ELİNDE BEYAZ MENDİL GALDIR GOLLARIN GALDIR YAR YANINA GELİNCE SAR BOYNUNA DOLANDIR
""",
    48: """
YÜCE DAĞ BAŞINDA KOYUN GÜDERKEN SALINI SALINI SUYA GİDERKEN BÜLBÜL GÜL DALINDA SUAL EDERKEN BİR DİLEK DİLEDİM YAR SENİN İÇİN

AŞAĞIDAN GELİR YAVRUNUN GÖÇÜ GENE NERDEN GELİN CANIMIN İÇİ KOYNUMDA SAKLADIM VERDİĞİN SAÇI DÜŞÜRDÜN DİLLERE SEVDİĞİM BENi

YARİN EFKARINDAN YARİN GAMINDAN BANA BİR ACAYİP HAL OLDU BUGÜN BENİM BİR DERDİMİ BİNE GETİRDİN YANDI CİĞERCİĞİM KÜL OLDU BUGÜN

DURNAMIN KANADI BİR KARIŞ TELDEN ÇEKERİM AYRILIK NE GELİR ELDEN GARİP BÜLBÜL GİBİ AYRILDIM YARDAN BÜLBÜLÜM GÜLMEDEN DUR OLDU BUGÜN
""",
}


def olustur() -> None:
    ids = [i for i, _, _, _ in MAKAM_LISTESI]
    if sorted(ids) != list(range(1, 49)):
        sys.exit(f"MAKAM_LISTESI bozuk: id'ler 1-48 olmalı, bulunan {sorted(ids)}")
    eksik = [i for i in ids if not SOZLER.get(i, "").strip()]
    if eksik:
        sys.exit(f"SOZLER içinde boş blok var: {eksik}")

    turkuler = []
    for i, ad, makam, ikincil in MAKAM_LISTESI:
        kayit = {
            "id": i,
            "adi": ad,
            "makam": makam,
            "karar": "",
            "dizi": [],
            "sozler": SOZLER[i].strip(),
            "musicxml": f"nota/{i:02d}.musicxml",
        }
        if ikincil:
            kayit["ikincil_makam"] = ikincil
        turkuler.append(kayit)

    VERI.write_text(json.dumps({"turkuler": turkuler},
                               ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"veri.json yazıldı — {len(turkuler)} türkü, "
          f"{VERI.stat().st_size / 1024:.0f} KB")
    print("Denetle:  python veri_olustur.py --kontrol")


def kontrol() -> None:
    if not VERI.exists():
        sys.exit("veri.json yok. Önce 'python veri_olustur.py' çalıştır.")
    try:
        veri = json.loads(VERI.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as hata:
        sys.exit(f"SÖZDİZİMİ HATASI — satır {hata.lineno}, kolon {hata.colno}: "
                 f"{hata.msg}")

    turkuler = veri.get("turkuler", [])
    sorun = []
    if len(turkuler) != 48:
        sorun.append(f"48 yerine {len(turkuler)} kayıt var.")

    try:
        import nazariye
        bilinen = {m.casefold() for m in nazariye.MAKAMLAR}
        for t in turkuler:
            for anahtar in ("makam", "ikincil_makam"):
                m = t.get(anahtar)
                if m and m.casefold() not in bilinen:
                    sorun.append(f"{t['id']:02d} · '{m}' MAKAMLAR'da yok.")
    except ImportError:
        print("(nazariye.py bulunamadı — makam adları denetlenmedi.)")

    for t in turkuler:
        for alan in ("id", "adi", "makam", "sozler"):
            if not t.get(alan):
                sorun.append(f"{t.get('id', '?')} · '{alan}' boş.")
        dize = [l for l in str(t.get("sozler", "")).splitlines() if l.strip()]
        if len(dize) <= 1:
            sorun.append(f"{t['id']:02d} · söz girilmemiş (tek satır).")

    print(f"JSON geçerli — {len(turkuler)} kayıt.")
    if sorun:
        print("\n".join("  - " + s for s in sorun))
    else:
        print("Sorun yok: 48 kayıt, sözler dolu, makam adları tanınıyor.")

    eksik_nota = [t["id"] for t in turkuler
                  if t.get("musicxml")
                  and not (BURASI / t["musicxml"]).exists()]
    if eksik_nota:
        print(f"\nNota dosyası olmayan {len(eksik_nota)} türkü: "
              f"{', '.join(map(str, eksik_nota))}")
        print("(Nota analizi sekmesi bu türküler için dosya yükleme kutusu açar; "
              "hata değil.)")

def turkuleri_uret() -> list[dict]:
    """Uygulamanın okuyacağı kayıt listesi. Diske yazmaz, doğrudan döndürür."""
    turkuler = []
    for i, ad, makam, ikincil in MAKAM_LISTESI:
        kayit = {
            "id": i,
            "adi": ad,
            "makam": makam,
            "karar": "",
            "dizi": [],
            "sozler": SOZLER.get(i, "").strip(),
            "musicxml": f"nota/{i:02d}.musicxml",
        }
        if ikincil:
            kayit["ikincil_makam"] = ikincil
        turkuler.append(kayit)
    return turkuler
if __name__ == "__main__":
    kontrol() if "--kontrol" in sys.argv else olustur()