# -*- coding: utf-8 -*-
"""tema.py — söz düzeyi tema kodlaması (10 tema, gövde karşılaştırmalı).

İki ayıklama yapıldı:
  * "el"/"eller" ayrılık listesinden çıkarıldı — metinde el (organ) anlamında
    geçiyor; "elden" ve "gurbet" ayrılık temasını taşımaya devam ediyor.
  * "can"/"canım" sevgi listesinden çıkarıldı — neredeyse her nakaratta
    seslenme ünlemi; sevgi teması "canan", "yar", "sevda" ile yakalanıyor.
"gül" hem çiçek hem sevgili anlamında geçtiği için iki temada bırakıldı;
belirsizlik yöntem bölümünde raporlanmalı.

Her tema bir yayın dayanağına bağlanmıştır. Dayanağı olmayan tema analize
sokulmaz: soz_temalari_destekli() bunları eler, böylece uygulama dayanaksız
bir tasnifi sonuç gibi sunmaz.
"""

from __future__ import annotations

import re
import unicodedata

TEMALAR: dict[str, dict] = {
    "sevgi": {
        "ad": "Sevgi / sevgili / güzellik",
        "kelimeler": [
            "sevda", "sevdiğim", "sevgili", "sevdalı", "yar", "yarim", "yaren",
            "canan", "gönül", "gül", "bülbül", "zülüf", "zilif", "saç", "kaş",
            "göz", "sürmeli", "nazlı", "naz", "dilber", "hub", "cemal", "ahu",
            "elma", "nar", "haleylim", "yandım", "yanıyom", "meyil", "divane",
            "mecnun", "serhoş", "güzel", "güzellik", "boy", "sarı", "siyah",
            "örgü", "kekil", "yanağı", "dudak",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "ayrilik": {
        "ad": "Ayrılık / hasret / özlem",
        "kelimeler": [
            "ayrılık", "ayrılan", "ayrıldım", "firak", "hasret", "hasiret",
            "özlem", "gurbet", "gurbete", "elden", "ağla", "ağlar", "yaş",
            "kan", "dert", "dertli", "efkar", "gam", "keder", "sabır",
            "dayanamıyom", "uyanamıyom", "yol", "gidiyom", "giden", "küs",
            "yalunuz", "yalınız", "kimsesiz", "mihnet", "arzu", "ferman",
            "yazgı", "intizar",
        ],
        "dayanak": "Tema kodlaması + dize bazlı duygu çıkarımı",
    },
    "olum": {
        "ad": "Ölüm / ecel / derman",
        "kelimeler": [
            "ölüm", "ölüyom", "ölürsem", "ecel", "mezar", "kabir", "toprak",
            "cenaze", "derman", "dermansız", "lokman", "yara", "ağu", "zehir",
            "hazan", "hücre", "sabah", "yatsı", "imam", "helvacı", "ağıt",
            "ölmek", "ciger", "ciğer",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "goc_yol": {
        "ad": "Göç / yol / haberleşme",
        "kelimeler": [
            "göç", "göçü", "durna", "turna", "name", "mektup", "oba", "yolcu",
            "gelin", "sıla", "katar", "menzil", "haber", "selam", "kervan",
            "bağdat", "yolunuz",
        ],
        "dayanak": "Dize bazlı duygu çıkarımı + duygu sınıflandırma",
    },
    "doga": {
        "ad": "Doğa / mevsim / yayla",
        "kelimeler": [
            "dağ", "yayla", "yaylanın", "pınar", "punar", "çayır", "çimen",
            "bağ", "bahçe", "bahça", "üzüm", "nar", "selvi", "servi", "kavak",
            "gavak", "çınar", "söğüt", "lale", "mercan", "koyun", "kuzu",
            "oğlak", "ay", "gün", "yel", "yağmur", "kar", "menevşe",
            "karanfil", "gül", "bülbül", "değirmen", "harman", "dere", "kaya",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "dugun_gelin": {
        "ad": "Düğün / gelin / kına",
        "kelimeler": [
            "gelin", "kına", "düğün", "nikah", "duvak", "bindallı", "ilvanlı",
            "güveyi", "oğlan", "kaynana", "görüm", "yenge", "gaynata", "kız",
            "evlen", "gerdek", "kutlu", "yüzük", "kavil", "ikrar", "çeyiz",
            "halay", "sema", "meclis",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "askerlik_vatan": {
        "ad": "Askerlik / silah / vatan",
        "kelimeler": [
            "asker", "tüfek", "martin", "gubur", "kılıç", "cida", "padişah",
            "kolordu", "alay", "millet", "ordu", "mehmetçik", "er", "vurdular",
            "vuruldum", "savaş", "düşman", "bayrak", "cenk", "kurşun",
            "carcırum", "tugay", "meydan",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "tasavvuf": {
        "ad": "Tasavvuf / erkân / nefes",
        "kelimeler": [
            "pir", "semah", "hak", "hakk", "melek", "cennet", "firdevs",
            "imam", "şah", "erenler", "kırklar", "cem", "abdal", "nefes",
            "divan", "dolu", "şarap", "mest", "zahid", "kamil", "arif", "sır",
            "meydan", "secde", "muhammet", "mustafa", "ali", "hasan",
            "hüseyin", "bektaş", "balım", "tecelli", "aşina", "küntü",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "is_imece": {
        "ad": "İş / imece / gündelik yaşam",
        "kelimeler": [
            "bulgur", "kaynat", "değirmen", "tarla", "ekin", "orak", "biç",
            "inek", "testi", "küp", "güğüm", "odun", "köz", "mangal", "terzi",
            "liba", "dokuy", "kilim", "halı", "soku", "pazar", "çuval",
            "kağnı", "düven", "sürü", "çoban",
        ],
        "dayanak": "Tema kodlaması — eleştirel söylem analizi",
    },
    "mizah_yergi": {
        "ad": "Mizah / yergi / toplumsal eleştiri",
        "kelimeler": [
            "kedi", "ciğer", "dallike", "beyhude", "cahil", "nadan", "mürai",
            "hilebaz", "zalim", "felek", "kahpe", "gammaz", "muhbir", "kaynana",
            "görüm", "alay", "maskara", "divane", "hezeran", "gahbe",
        ],
        "dayanak": "Tema kodlaması + duygu sınıflandırma",
    },
}

_TR = str.maketrans({"İ": "i", "I": "ı", "Ş": "ş", "Ğ": "ğ",
                     "Ü": "ü", "Ö": "ö", "Ç": "ç"})
_KELIME = re.compile(r"[a-zçğıöşü]+")


def normal(s: str) -> str:
    s = str(s).translate(_TR).lower()
    s = unicodedata.normalize("NFC", s)
    return " ".join(_KELIME.findall(s))


def satirlar(sozler: str) -> list[str]:
    return [l.strip() for l in str(sozler).splitlines() if l.strip()]


def kok_eslesme(token: str, kelime: str) -> bool:
    t, k = normal(token), normal(kelime)
    if not t or not k:
        return False
    if t == k:
        return True
    if len(k) <= 3 or len(t) <= 2:
        return False
    kok = k[:max(4, len(k) - 2)]
    return t.startswith(kok) or (k.startswith(t) and len(t) >= 4)


def tema_bul(token: str) -> list[str]:
    return [tk for tk, v in TEMALAR.items()
            if any(kok_eslesme(token, k) for k in v["kelimeler"])]


def soz_temalari(sozler: str) -> dict:
    out = {tk: {"tema": v["ad"], "kelimeler": {}, "dizeler": []}
           for tk, v in TEMALAR.items()}
    for line in satirlar(sozler):
        for w in normal(line).split():
            for tk in tema_bul(w):
                out[tk]["kelimeler"][w] = out[tk]["kelimeler"].get(w, 0) + 1
                if line not in out[tk]["dizeler"]:
                    out[tk]["dizeler"].append(line)
    return {k: v for k, v in out.items() if v["kelimeler"]}


def korpus_tablosu(turkuler: list) -> list:
    rows = []
    for t in turkuler:
        for tk, v in soz_temalari(t.get("sozler", "")).items():
            rows.append({"id": t.get("id"), "tema": tk, "tema_ad": v["tema"],
                         "vurus": sum(v["kelimeler"].values()),
                         "dize": len(v["dizeler"])})
    return rows


# ------------------------------------------------------- literatür dayanakları
KAYNAKLAR: dict[str, dict] = {
    "kurtaslan_2024": {
        "kisa": "İncetaş & Kurtaslan (2024), Yozgat yöresi kadın ağzı türküleri",
        "ne": "Konular ağıt, gurbet, iş, asker, sevda, kına-düğün ve mizahi "
              "türküler başlıklarıyla tasnif edilmiş; aynı türküde birden çok "
              "konu bulunabildiği belirtiliyor.",
    },
    "donmez_2024": {
        "kisa": "Dönmez (2024), İzmir türkülerinin bağlama kitaplarındaki yeri",
        "ne": "Aşk, sevgi, özlem, ayrılık, gurbet ve kahramanlık gibi duygu ve "
              "yaşantılar halk müziğinin öne çıkan konuları olarak sayılıyor; "
              "doğa olayları, iklim şartları ve coğrafi özellikler de konular "
              "arasında yer alıyor.",
    },
    "kinik_2020": {
        "kisa": "Kınık (2020), türkü üretiminde duygu durumu",
        "ne": "TRT repertuvarında aşk, sevda, ayrılık, gurbetlik, sıla "
              "özlemi ve ölüm konularının ana konuyu oluşturduğu belirtiliyor.",
    },
    "yucel_2022": {
        "kisa": "Yücel (2022), türkülerde gurbet teması",
        "ne": "TRT kırık ve uzun hava repertuvarındaki türkülerde gurbetin "
              "nedenleri ve etkileri sınıflandırılmış.",
    },
    "karaca_2026": {
        "kisa": "Karaca (2026), Erzurum türkülerinde mekân temsili",
        "ne": "Göç (gurbet) ve beraberindeki ayrılık, özlem, yabancılaşma "
              "duygularının sayısız türkünün ana teması olduğu belirtiliyor.",
    },
    "tahtaisleyen_2017": {
        "kisa": "Tahtaişleyen (2017), ağıtların edebî özellikleri",
        "ne": "TRT Halk Müziği Repertuvarındaki ölüm konulu türküler biçim, "
              "konu, işlev ve müzik bakımından incelenmiş.",
    },
    "ozturkmen_2019": {
        "kisa": "Ulusan Öztürkmen (2019), Anadolu Türkmen ağıtlarının yapısı",
        "ne": "Ağıtların ölüm haberini veren, ölüm sonrası dengeyi kuran "
              "işlevi tanımlanıyor.",
    },
    "alpyildiz_2020": {
        "kisa": "Alpyıldız (2020), gelin ağlatma-alma havâları",
        "ne": "Kına türkülerinde ayrılık ve gurbet temasının icra sırasında "
              "belleğe çağrıldığı gösteriliyor.",
    },
    "donmez_2023": {
        "kisa": "Dönmez (2023), Muğla'dan bir kına türküsü",
        "ne": "Türkülerin konuya göre sıla/gurbet, aşk/sevda, kahramanlık, "
              "askerlik, kına/düğün başlıklarıyla adlandırıldığı belirtiliyor.",
    },
    "yigit_2022": {
        "kisa": "Yiğit (2022), türkülere yansıyan yönleriyle askerlik",
        "ne": "Askerlikle özdeşleşen hasretlik, gurbet ve ölüm acısının "
              "Anadolu türkülerinde sıkça işlendiği saptanmış.",
    },
    "akdagoglu_2025": {
        "kisa": "Akdağoğlu (2025), Alevilikte nefes ve semah",
        "ne": "Nefeslerin öğüt, ilahi aşk, insan-ı kâmil ve toplumsal "
              "eleştiri temalarını taşıdığı aktarılıyor.",
    },
    "emektar_2022": {
        "kisa": "Emektar (2022), Alevi Bektaşi kültüründe tevhit temalı nefesler",
        "ne": "Alevi Bektaşi musikisinin temelini nefeslerin oluşturduğu ve "
              "inanç konularının bu formda işlendiği gösteriliyor.",
    },
    "dagdeviren_2022": {
        "kisa": "Dağdeviren (2022), Sivas İlbeyli Türkmen avazları",
        "ne": "İş şarkılarının tarım işleri, ürün kaldırma ve değirmen "
              "işlerinde söylendiği; ritmin beden ritmiyle eşleştiği "
              "belirtiliyor.",
    },
    "korkmaz_2021": {
        "kisa": "Korkmaz (2021), fındık imece türküleri",
        "ne": "İmece türkülerinde bahçe tarımı, iş bölümü ve toplumsal "
              "cinsiyetin sözlü folklor kuramlarıyla incelendiği bir çalışma.",
    },
    "ozdal_2024": {
        "kisa": "Özdal (2024), gülme kuramları ve lakaplar",
        "ne": "Türküler, mizahın önemli örneklerini içeren sözlü kültür "
              "varlıkları arasında sayılıyor.",
    },
}

TEMA_KAYNAKLARI: dict[str, list] = {
    "sevgi": ["kurtaslan_2024", "donmez_2024", "kinik_2020"],
    "ayrilik": ["kurtaslan_2024", "yucel_2022", "karaca_2026"],
    "olum": ["tahtaisleyen_2017", "ozturkmen_2019", "kurtaslan_2024"],
    "goc_yol": ["yucel_2022", "karaca_2026", "kinik_2020"],
    "doga": ["donmez_2024"],
    "dugun_gelin": ["alpyildiz_2020", "donmez_2023"],
    "askerlik_vatan": ["yigit_2022", "kurtaslan_2024"],
    "tasavvuf": ["akdagoglu_2025", "emektar_2022", "kurtaslan_2024"],
    "is_imece": ["dagdeviren_2022", "korkmaz_2021", "kurtaslan_2024"],
    "mizah_yergi": ["ozdal_2024", "kurtaslan_2024"],
}


def tema_kaynaklari(tk: str) -> list:
    """Temanın dayandığı kaynaklar; atanmamışsa boş liste."""
    return [KAYNAKLAR[k] for k in TEMA_KAYNAKLARI.get(tk, []) if k in KAYNAKLAR]


def desteklenen_temalar() -> set:
    """Dayanağı olan temalar. Dayanaksız tema analize sokulmaz."""
    return {tk for tk in TEMALAR if TEMA_KAYNAKLARI.get(tk)}


def soz_temalari_destekli(sozler: str) -> dict:
    return {k: v for k, v in soz_temalari(sozler).items()
            if k in desteklenen_temalar()}


def kaynak_panosu() -> list:
    satirlar_ = []
    for tk, v in TEMALAR.items():
        kaynaklar = tema_kaynaklari(tk)
        satirlar_.append({
            "Anahtar": tk, "Tema": v["ad"],
            "Dayanak sayısı": len(kaynaklar),
            "Dayanaklar": "; ".join(k["kisa"] for k in kaynaklar)
                          or "dayanak atanmadı",
        })
    return satirlar_