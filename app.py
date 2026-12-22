# -*- coding: utf-8 -*-
"""app.py — Amasya Türküleri tema ve makam analizi (Streamlit).

Modüller tek tek yüklenir: biri eksik veya bozuksa yalnızca ona bağlı sekme
kapanır; uygulamanın geri kalanı (48 kayıt, söz analizi, makam dizisi)
çalışmaya devam eder. Böylece tek bir eksik dosya bütün uygulamayı düşürmez.
"""

from __future__ import annotations

import importlib
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

BURASI = Path(__file__).resolve().parent

# ------------------------------------------------------------------ import
_ADLAR = ("analiz", "kelime_nota", "musicxml", "nazariye", "tema", "usul")

_MODUL: dict = {}
_SORUN: dict = {}
for _ad in _ADLAR:
    try:
        _MODUL[_ad] = importlib.import_module(_ad)
    except Exception as _h:                                # noqa: BLE001
        _MODUL[_ad] = None
        _SORUN[_ad] = f"{type(_h).__name__}: {_h}"

analiz = _MODUL["analiz"]
kelime_nota = _MODUL["kelime_nota"]
musicxml = _MODUL["musicxml"]
nazariye = _MODUL["nazariye"]
tema = _MODUL["tema"]
usul = _MODUL["usul"]

try:
    from sozler import SOZLER
except Exception as _h:                                    # noqa: BLE001
    SOZLER = {}
    _SORUN["sozler"] = f"{type(_h).__name__}: {_h}"

# Bunlar yoksa uygulama anlamlı çalışamaz; geri kalanı opsiyonel.
KRITIK = ("nazariye", "tema", "sozler")
_KRITIK_EKSIK = [a for a in KRITIK if a in _SORUN]


# ------------------------------------------------------------ makam tablosu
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

# Dosya Batı notası olarak yazıldığı için Dügâh'ın hangi notaya denk geldiği
# dosyadan dosyaya değişir; seçim bütün koma değerlerini kaydırır.
REFERANSLAR = {
    "Dügâh = La4 (A4) — varsayılan": 69,
    "Dügâh = Sol4 (G4)": 67,
    "Dügâh = Re4 (D4)": 62,
    "Dügâh = La3 (A3)": 57,
    "Dügâh = Do4 (C4)": 60,
}


def turkuleri_uret() -> list:
    """48 kaydı bellekte üretir; diske hiçbir şey yazmaz."""
    turkuler = []
    for i, ad, makam, ikincil in MAKAM_LISTESI:
        kayit = {
            "id": i,
            "adi": ad,
            "makam": makam,
            "karar": "",
            "dizi": [],
            "sozler": str(SOZLER.get(i, "")).strip(),
        }
        if ikincil:
            kayit["ikincil_makam"] = ikincil
        turkuler.append(kayit)
    return turkuler


def veri_eksikleri() -> list:
    """Denetim paneli: boş söz, tanınmayan makam adı."""
    if nazariye is None:
        return ["nazariye.py yüklenmediği için makam adları denetlenemedi"]
    bilinen = {m.casefold() for m in nazariye.MAKAMLAR}
    sorun = []
    for i, ad, makam, ikincil in MAKAM_LISTESI:
        if not str(SOZLER.get(i, "")).strip():
            sorun.append(f"{i:02d} · söz boş")
        for m in (makam, ikincil):
            if m and m.casefold() not in bilinen:
                sorun.append(f"{i:02d} · '{m}' tanınmıyor")
    return sorun


st.set_page_config(page_title="Amasya Türküleri Analizi",
                   page_icon="🎵", layout="wide")


# ------------------------------------------------------------------ veri
@st.cache_data(show_spinner=False)
def veri_yukle() -> dict:
    try:
        turkuler = turkuleri_uret()
    except Exception as hata:                              # noqa: BLE001
        return {"turkuler": [], "_hata": f"Veri üretilemedi: {hata}"}
    if not turkuler:
        return {"turkuler": [], "_hata": "Kayıt listesi boş."}
    return {"turkuler": turkuler}


@st.cache_data(show_spinner=False)
def perde_tablosu() -> pd.DataFrame:
    return pd.DataFrame(nazariye.perde_tablosu())


def dizi_al(turku: dict) -> list:
    if turku.get("dizi"):
        return list(turku["dizi"])
    return nazariye.dizi(turku["makam"])


def dizi_cercevesi(dizi: list) -> pd.DataFrame:
    karar = dizi[0]
    return pd.DataFrame([{"Sıra": i, "Perde": p,
                          "Porte adı": nazariye.yazim_adi(p),
                          "Karara göre koma": nazariye.koma_farki(karar, p)}
                         for i, p in enumerate(dizi, start=1)])


def tema_ortalamalari(kelime_df: pd.DataFrame) -> pd.DataFrame:
    if kelime_df is None or kelime_df.empty:
        return pd.DataFrame()
    df = kelime_df.copy()
    df["tema"] = df["kelime"].apply(tema.tema_bul)
    df = df.explode("tema").dropna(subset=["tema"])
    if df.empty:
        return pd.DataFrame()
    g = df.groupby("tema").agg(n=("derece", "size"),
                               ort_derece=("derece", "mean"),
                               ss_derece=("derece", "std"),
                               ort_koma=("koma", "mean"),
                               ss_koma=("koma", "std")).reset_index()
    g["tema_ad"] = g["tema"].map(lambda k: tema.TEMALAR[k]["ad"])
    g[["ss_derece", "ss_koma"]] = g[["ss_derece", "ss_koma"]].fillna(0.0)
    return g.sort_values("ort_derece", ascending=False)


def cubuk_grafik(g: pd.DataFrame, eksen: str, hata: str, etiket: str,
                 renk: str, baslik: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=g["tema_ad"], y=g[eksen],
                         error_y=dict(type="data", array=g[hata], visible=True),
                         marker_color=renk))
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=50, b=10),
                      showlegend=False, yaxis_title=etiket, title=baslik)
    return fig


def tema_cesni_tablosu(kelime_df: pd.DataFrame, tk: str) -> pd.DataFrame:
    df = kelime_df.copy()
    df["tema"] = df["kelime"].apply(tema.tema_bul)
    df = df.explode("tema")
    alt = df[df["tema"] == tk]
    if alt.empty:
        return pd.DataFrame()
    esles = analiz.cesni_esles(alt["perde"].tolist())
    return pd.DataFrame(esles).head(10) if esles else pd.DataFrame()


def modul_paneli(turkuler: list) -> None:
    """Sol menü: hangi modül yüklendi, hangisi yüklenemedi ve neden."""
    with st.sidebar.expander("Modül denetimi", expanded=bool(_SORUN)):
        for ad in ("sozler",) + _ADLAR:
            if ad in _SORUN:
                st.write(f"❌ `{ad}.py` — {_SORUN[ad]}")
            else:
                st.write(f"✅ `{ad}.py`")

        if _SORUN:
            try:
                adlar = sorted(p.name for p in BURASI.iterdir()
                               if p.name not in (".git", "__pycache__"))
            except OSError as e:
                adlar = [f"(okunamadı: {e})"]
            st.markdown("**Kök dizindeki dosyalar**")
            st.code("\n".join(adlar) if adlar else "(dizin boş)")
            for ad in _SORUN:
                yakin = [a for a in adlar if a.lower().startswith(ad.lower())]
                yakin = [a for a in yakin if not a.endswith(".py")]
                if yakin:
                    st.warning(f"`{ad}.py` yerine şunlar var: "
                               + ", ".join(f"`{x}`" for x in yakin))

        if nazariye is not None and SOZLER:
            try:
                sorun = veri_eksikleri()
                st.write("Veri sorunu: "
                         + ("; ".join(sorun) if sorun else "yok"))
            except Exception as h:                          # noqa: BLE001
                st.write(f"Veri denetimi çalışmadı: {h}")

        st.write(f"Kayıt sayısı: **{len(turkuler)}**")
        if nazariye is not None:
            st.write("Doğrulanmamış makam: "
                     + (", ".join(nazariye.dogrulanmamis_makamlar()) or "—"))
            st.caption("Bu satır hata değil: o makamların dizi tanımı "
                       "`dogrulandi: False` olarak işaretli, yani koma "
                       "değerleri kaynakla karşılaştırılmadan sayı olarak "
                       "kullanılmamalı.")
        if st.button("Önbelleği temizle"):
            st.cache_data.clear()
            st.rerun()


def main() -> None:
    st.title("Amasya Türküleri — Tema ve Makam Analizi")

    veri = veri_yukle()
    turkuler = veri.get("turkuler", [])
    hata = veri.get("_hata")
    modul_paneli(turkuler)

    if _KRITIK_EKSIK:
        st.error("Şu modüller yüklenemedi: **" + ", ".join(_KRITIK_EKSIK)
                 + "**. Uygulama bu dosyalar olmadan çalışamaz.")
        for ad in _KRITIK_EKSIK:
            st.code(f"{ad}: {_SORUN[ad]}")
        st.stop()
    if hata:
        st.error(hata)
        st.stop()

    if getattr(nazariye, "DOGRULANDI", True) is False:
        st.warning(
            "Perde ızgarası ve çeşni kütüphanesi **doğrulanmadı** "
            "(`nazariye.DOGRULANDI = False`). Koma değerlerini kaynağınla "
            "karşılaştırmadan makaleye sayı olarak aktarma.")

    adlar = [f"{t['id']:02d} · {t['adi']} ({t.get('makam', '—')})"
             for t in turkuler]
    secim = st.sidebar.selectbox("Türkü seç", adlar)
    turku = turkuler[adlar.index(secim)]

    st.sidebar.markdown(
        f"**Makam:** {turku.get('makam', '—')}  \n"
        f"**Dize:** {len(tema.satirlar(turku.get('sozler', '')))}")
    if turku.get("ikincil_makam"):
        st.sidebar.markdown(f"**İkincil makam:** {turku['ikincil_makam']}")
    st.sidebar.divider()

    try:
        dizi = dizi_al(turku)
    except KeyError as h:
        st.error(f"Makam dizisi alınamadı: {h}")
        st.stop()

    soz_tema = tema.soz_temalari_destekli(turku.get("sozler", ""))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Makam", turku.get("makam", "—"))
    c2.metric("Dizi perdesi", len(dizi))
    c3.metric("Tespit edilen tema", len(soz_tema))
    c4.metric("Tema vuruşu",
              sum(sum(v["kelimeler"].values()) for v in soz_tema.values()))

    (t_dizi, t_soz, t_nota, t_kelime, t_usul, t_cesni,
     t_yontem) = st.tabs(
        ["Makam dizisi", "Tema analizi (söz)", "Nota analizi (MusicXML)",
         "Kelime → nota", "Usul / tür", "Çeşni kütüphanesi", "Yöntem"])

    with t_dizi:
        st.subheader(f"{turku.get('makam', '—')} dizisi — pesten tize")
        st.dataframe(dizi_cercevesi(dizi), hide_index=True)
        st.caption("`Porte adı` notada yazılan addır; `Perde` kuramsal addır. "
                   "Hüseyni'de 2. derece kuramda Segâh, portede Si bemol'dür.")

        st.markdown("**Diziyi oluşturan çeşniler**")
        if analiz is None:
            st.info("Çeşni eşleşmesi için `analiz.py` gerekiyor.")
        else:
            dilimler = analiz.cesni_esles(dizi)
            if dilimler:
                st.dataframe(pd.DataFrame(dilimler), hide_index=True)
            else:
                st.info("Bu dizi için çeşni eşleşmesi bulunamadı.")

        with st.expander("Perde ızgarası"):
            st.dataframe(perde_tablosu(), hide_index=True)

    with t_soz:
        st.subheader("Söz düzeyi tema kodlaması")
        if not soz_tema:
            st.info("Dayanağı olan temalara denk gelen kelime bulunamadı.")
        for tk, v in sorted(soz_tema.items(),
                            key=lambda x: -sum(x[1]["kelimeler"].values())):
            vurus = sum(v["kelimeler"].values())
            with st.expander(f"{v['tema']} — {vurus} vuruş, "
                             f"{len(v['dizeler'])} dize"):
                st.write("**Anahtar kelimeler:** " + ", ".join(
                    f"{k} ({n})" for k, n in
                    sorted(v["kelimeler"].items(), key=lambda x: -x[1])))
                st.caption("Dayanak: " + tema.TEMALAR[tk]["dayanak"])
                kaynaklar = tema.tema_kaynaklari(tk)
                if kaynaklar:
                    for k in kaynaklar:
                        st.caption(f"**{k['kisa']}** — {k['ne']}")
                else:
                    st.caption("**Kaynak atanmadı** — bu tema analize "
                               "alınmadı.")
                for d in v["dizeler"][:8]:
                    st.write("· " + d)

        if soz_tema:
            st.markdown("### Tema oranları")
            ozet = pd.DataFrame([
                {"Anahtar": tk, "Tema": v["tema"],
                 "Vuruş": sum(v["kelimeler"].values()),
                 "Farklı kelime": len(v["kelimeler"]),
                 "Dize": len(v["dizeler"]),
                 "Dayanak": "; ".join(x["kisa"]
                                      for x in tema.tema_kaynaklari(tk))}
                for tk, v in soz_tema.items()
            ])
            toplam_vurus = int(ozet["Vuruş"].sum()) or 1
            ozet["Oran_%"] = (100 * ozet["Vuruş"] / toplam_vurus).round(1)
            ozet = ozet.sort_values("Vuruş", ascending=False)
            st.dataframe(ozet, hide_index=True)

            fig = go.Figure(go.Bar(x=ozet["Tema"], y=ozet["Oran_%"],
                                   marker_color="#4c72b0",
                                   text=ozet["Oran_%"],
                                   textposition="outside"))
            fig.update_layout(height=360, showlegend=False,
                              yaxis_title="Vuruş oranı (%)",
                              title="Türkü içi tema oranları",
                              margin=dict(l=10, r=10, t=50, b=10))
            st.plotly_chart(fig)

            fig2 = go.Figure(go.Pie(labels=ozet["Tema"],
                                    values=ozet["Vuruş"], hole=0.45))
            fig2.update_layout(height=360, title="Tema payları",
                               margin=dict(l=10, r=10, t=50, b=10))
            st.plotly_chart(fig2)

            with st.expander("On temanın literatür dayanakları"):
                st.dataframe(pd.DataFrame(tema.kaynak_panosu()),
                             hide_index=True)
                st.caption("Dayanağı olmayan tema analize alınmaz. `gül` hem "
                           "çiçek hem sevgili anlamında geçtiği için sevgi ve "
                           "doğa temalarında birlikte sayılır; bu belirsizlik "
                           "yöntemde raporlanmalıdır.")

        if len(turkuler) > 1:
            with st.expander("Korpus düzeyinde tema frekansları"):
                kdf = pd.DataFrame(tema.korpus_tablosu(turkuler))
                if not kdf.empty:
                    ozet2 = (kdf.groupby(["tema", "tema_ad"])
                             .agg(turku_sayisi=("id", "nunique"),
                                  vurus=("vurus", "sum"))
                             .reset_index()
                             .sort_values("turku_sayisi", ascending=False))
                    ozet2["oran_%"] = (100 * ozet2["turku_sayisi"]
                                       / len(turkuler)).round(1)
                    ozet2["Dayanak"] = ozet2["tema"].apply(
                        lambda k: "; ".join(x["kisa"]
                                            for x in tema.tema_kaynaklari(k))
                        or "dayanak atanmadı")
                    st.dataframe(ozet2.rename(columns={
                        "tema": "Anahtar", "tema_ad": "Tema",
                        "turku_sayisi": "Türkü sayısı"}), hide_index=True)

    with t_nota:
        st.subheader("MusicXML nota analizi")
        if musicxml is None or analiz is None:
            st.error("Bu sekme için `musicxml.py` ve `analiz.py` gerekiyor.")
            for ad in ("musicxml", "analiz"):
                if ad in _SORUN:
                    st.code(f"{ad}: {_SORUN[ad]}")
        else:
            st.caption(f"Seçili türkü: **{turku['id']:02d} · {turku['adi']}** "
                       f"— makam **{turku.get('makam', '—')}**, dizi: "
                       + " – ".join(dizi))

            yuklenen = st.file_uploader("MusicXML / XML / MXL dosyası seç",
                                       type=["xml", "musicxml", "mxl"])
            if yuklenen is not None:
                st.session_state["nota_bayt"] = yuklenen.getvalue()
                st.session_state["nota_ad"] = yuklenen.name

            referans = st.selectbox(
                "Dügâh hangi notaya karşılık geliyor?", list(REFERANSLAR),
                key="referans_secim",
                help="Bu seçim yalnızca koma değerlerinin sıfır noktasını "
                     "kaydırır. Yanlış seçilirse bütün sayılar aynı miktarda "
                     "kayar ama birbirine göre uzaklıklar değişmez.")
            referans_midi = REFERANSLAR[referans]

            yontem = "lyric"
            if st.checkbox("Lyric etiketi yoksa sezgisel hizalama kullan "
                           "(deneysel)", key="sezgi_zorla"):
                yontem = "sezgi"

            if yuklenen is None:
                st.info("Dosya yüklenince nota sayısı, ses genişliği, perde "
                        "dağılımı, kelime–nota hizalaması ve tema bazlı dizi "
                        "dereceleri burada görünecek.")
                st.markdown("**Deneme sırası**")
                st.markdown(
                    "1. Soldan **01 · Adem Havva'yı Yarattı (Hüseyni)** "
                    "seç.\n"
                    "2. Bu sekmeye dönüp dosyayı yükle.\n"
                    "3. **Perde dağılımı** tablosuna bak: en sık tekrar eden "
                    "değer karar perdesidir ve 0 koma civarında olmalı. "
                    "Değilse yukarıdaki referans perdeyi değiştir.\n"
                    "4. **Lyric: var** yazıyorsa hizalama doğrudan okunur; "
                    "**yok** ise hizalama tahminidir.")
            else:
                st.write(f"**Dosya:** `{yuklenen.name}` · "
                         f"{yuklenen.size / 1024:.1f} KB")

                try:
                    nota = musicxml.parse(yuklenen.getvalue(),
                                          referans_midi=referans_midi)
                except Exception as h:                      # noqa: BLE001
                    st.error(f"Dosya ayrıştırılamadı: {h}")
                    st.code(f"{type(h).__name__}: {h}")
                    st.stop()

                df_nota = nota["notes"]
                karar_koma = nazariye.koma(dizi[0])
                genislik = float(df_nota["koma"].max() - df_nota["koma"].min())

                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Nota", len(df_nota))
                m2.metric("Farklı perde",
                          int(df_nota["koma"].round(1).nunique()))
                m3.metric("Ses genişliği (koma)", round(genislik, 1))
                m4.metric("Lyric", "var" if nota.get("has_lyrics") else "yok")

                for u in nota.get("uyarilar", []):
                    st.warning(u)

                st.markdown("**Perde dağılımı**")
                st.caption("`koma (Dügâh=0)` sütunu dosyadaki perdenin "
                           "ızgaradaki konumudur; `karara göre` sütunu "
                           "dizinin ilk perdesine olan uzaklığıdır. En sık "
                           "tekrar eden değer karar perdesi olmalı, yani "
                           "`karara göre` sütununda 0.")
                dagilim = (df_nota.assign(koma=df_nota["koma"].round(1))
                           .groupby("koma").size().reset_index(name="nota")
                           .sort_values("koma"))
                dagilim["karara göre"] = (dagilim["koma"] - karar_koma).round(1)
                st.dataframe(dagilim.rename(columns={"koma": "koma (Dügâh=0)",
                                                     "nota": "Nota sayısı"}),
                             hide_index=True)

                fig_dag = go.Figure(go.Bar(x=dagilim["karara göre"],
                                           y=dagilim["nota"],
                                           marker_color="#55a868"))
                fig_dag.update_layout(height=300, showlegend=False,
                                      xaxis_title="Karar perdesine göre koma",
                                      yaxis_title="Nota sayısı",
                                      title="Perde dağılımı",
                                      margin=dict(l=10, r=10, t=50, b=10))
                st.plotly_chart(fig_dag)

                try:
                    kelime_df = analiz.nota_tablosu(
                        nota, dizi, yontem=yontem,
                        sozler=turku.get("sozler", ""))
                except Exception as h:                      # noqa: BLE001
                    st.error(f"Analiz çalışmadı: {h}")
                    st.stop()

                if kelime_df is None or kelime_df.empty:
                    st.info("Hizalanmış kelime–nota çifti üretilemedi.")
                else:
                    st.markdown("**Kelime → nota hizalaması (ilk 30 satır)**")
                    st.dataframe(kelime_df.head(30), hide_index=True)
                    st.markdown("**Hizalama kalitesi**")
                    st.dataframe(analiz.hizalama_raporu(kelime_df),
                                 hide_index=True)

                    st.markdown("**Dizi derecelerinin dağılımı**")
                    derece_say = (kelime_df.groupby(["derece", "perde"])
                                  .size().reset_index(name="nota")
                                  .sort_values("derece"))
                    st.dataframe(derece_say.rename(columns={
                        "derece": "Dizi derecesi", "perde": "Perde",
                        "nota": "Nota sayısı"}), hide_index=True)

                    g = tema_ortalamalari(kelime_df)
                    if g.empty:
                        st.info("Nota hizalaması ile tema sözlüğü kesişmedi.")
                    else:
                        st.markdown("### Tema bazlı nota ortalamaları")
                        st.dataframe(g[["tema_ad", "n", "ort_derece",
                                        "ss_derece", "ort_koma",
                                        "ss_koma"]].rename(columns={
                            "tema_ad": "Tema", "n": "Nota sayısı",
                            "ort_derece": "Ort. dizi derecesi",
                            "ss_derece": "SS (derece)",
                            "ort_koma": "Ort. koma",
                            "ss_koma": "SS (koma)"}), hide_index=True)

                        st.plotly_chart(cubuk_grafik(
                            g, "ort_derece", "ss_derece",
                            "Ortalama dizi derecesi", "#4c72b0",
                            "Tema bazlı nota ortalamaları"))
                        st.plotly_chart(cubuk_grafik(
                            g, "ort_koma", "ss_koma",
                            "Karardan uzaklık (koma)", "#dd8452",
                            "Tema bazlı koma ortalamaları"))

                        kutu = kelime_df.copy()
                        kutu["tema"] = kutu["kelime"].apply(tema.tema_bul)
                        kutu = kutu.explode("tema").dropna(subset=["tema"])
                        if not kutu.empty:
                            fig = go.Figure()
                            for tk, alt in kutu.groupby("tema"):
                                fig.add_trace(go.Box(y=alt["derece"], name=tk,
                                                     boxpoints="all",
                                                     jitter=0.4))
                            fig.update_layout(height=420, showlegend=False,
                                              yaxis_title="Dizi derecesi",
                                              title="Tema bazlı dağılım")
                            st.plotly_chart(fig)

                        st.markdown("### Tema → dörtlü / beşli eşleşmesi")
                        for tk in sorted(
                                soz_tema,
                                key=lambda x: -sum(
                                    soz_tema[x]["kelimeler"].values())):
                            with st.expander(tema.TEMALAR[tk]["ad"]):
                                alt_g = g[g["tema"] == tk]
                                if not alt_g.empty:
                                    s = alt_g.iloc[0]
                                    st.write(
                                        f"**Ortalama:** "
                                        f"{s['ort_derece']:.2f}. derece "
                                        f"(SS {s['ss_derece']:.2f}) · "
                                        f"{s['ort_koma']:.1f} koma "
                                        f"(SS {s['ss_koma']:.1f}) · "
                                        f"n = {int(s['n'])}")
                                cdf = tema_cesni_tablosu(kelime_df, tk)
                                if cdf.empty:
                                    st.caption("Bu tema için çeşni "
                                               "eşleşmesi yok.")
                                else:
                                    st.dataframe(cdf, hide_index=True)

                    st.download_button(
                        "Analiz tablosunu CSV indir",
                        kelime_df.to_csv(index=False).encode("utf-8"),
                        file_name=f"{turku['id']:02d}_analiz.csv",
                        mime="text/csv")

    with t_kelime:
        st.subheader("Kelime → nota: süre ağırlıklı makam derecesi")
        st.caption("Derece karar perdesinden başlar (karar = 1) ve oktav "
                   "boyunca sürer. Ortalama, nota süreleri ağırlık olarak "
                   "kullanılıp süre toplamına bölünerek alınır; böylece ezgi "
                   "sekizliklerle de dörtlüklerle de yazılsa sayı değişmez.")

        if kelime_nota is None or musicxml is None:
            st.error("Bu sekme için `kelime_nota.py` gerekiyor; dosya henüz "
                     "yüklenemedi. `app.py`, `nazariye.py`, `analiz.py`, "
                     "`musicxml.py` ile aynı kök dizinde olmalı.")
            st.code(_SORUN.get("kelime_nota", "kelime_nota: yüklenemedi"))
        elif st.session_state.get("nota_bayt") is None:
            st.info("Önce **Nota analizi (MusicXML)** sekmesinden bir dosya "
                    "yükle.")
        else:
            referans_secim = st.session_state.get("referans_secim",
                                                  list(REFERANSLAR)[0])
            try:
                nota_k = musicxml.parse(
                    st.session_state["nota_bayt"],
                    referans_midi=REFERANSLAR.get(referans_secim, 69))
            except Exception as h:                          # noqa: BLE001
                st.error(f"Dosya ayrıştırılamadı: {h}")
                st.stop()

            yontem_k = ("sezgi"
                        if st.session_state.get("sezgi_zorla") else "lyric")
            kdf = kelime_nota.kelime_tablosu(
                nota_k, dizi, sozler=turku.get("sozler", ""), yontem=yontem_k)

            if kdf.empty:
                st.info("Kelime–nota çifti üretilemedi.")
            else:
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Kelime", len(kdf))
                m2.metric("Ortalama derece",
                          round(float(kdf["Ortalama derece"].mean()), 2))
                m3.metric("Çeşni tespit edilen",
                          int((kdf["Çeşni"] != "belirsiz").sum()))
                m4.metric("Hizalama", kdf["Hizalama"].iloc[0])

                if kdf["Hizalama"].iloc[0] == "sezgi":
                    st.warning("Hizalama sezgisel: kelime–nota eşleşmesi "
                               "tahminidir, sayılar kesin sonuç değildir.")

                if (kdf["Uyarı"] != "").any():
                    st.warning(
                        f"{int((kdf['Uyarı'] != '').sum())} kelimede bir nota "
                        "diziye oturmuyor (sapma 1.5 komanın üstünde). "
                        "**Nota nota döküm** kutusundaki `Sapma (koma)` "
                        "sütununa bak.")

                st.markdown("**Kelime tablosu**")
                st.dataframe(kdf, hide_index=True)

                fig1 = go.Figure(go.Bar(
                    x=kdf["Kelime"], y=kdf["Ortalama derece"],
                    marker_color="#4c72b0",
                    text=kdf["Ortalama derece"], textposition="outside"))
                fig1.update_layout(height=360, showlegend=False,
                                   yaxis_title="Süre ağırlıklı ortalama "
                                               "derece",
                                   title="Kelime başına ortalama dizi "
                                         "derecesi",
                                   margin=dict(l=10, r=10, t=50, b=10))
                st.plotly_chart(fig1)

                dag = kelime_nota.cesni_dagilimi(kdf)
                if not dag.empty:
                    st.markdown("### Kelimelere düşen çeşniler")
                    st.dataframe(dag, hide_index=True)
                    fig3 = go.Figure(go.Bar(
                        x=dag["Çeşni"] + " / " + dag["Çeşni kökü"],
                        y=dag["Kelime"], marker_color="#55a868"))
                    fig3.update_layout(height=340, showlegend=False,
                                       yaxis_title="Kelime sayısı",
                                       title="Çeşni dağılımı",
                                       margin=dict(l=10, r=10, t=50, b=10))
                    st.plotly_chart(fig3)

                with st.expander("Nota nota döküm ve diziye sapma"):
                    st.dataframe(kelime_nota.nota_dokumu(nota_k, dizi),
                                 hide_index=True)
                    st.caption(
                        "`Yazım` sütunu notanın porte adı, `Perde` sütunu "
                        "kuramsal adıdır. Hüseyni'de 2. derece kuramda "
                        "Segâh, yazımda Si bemol'dür; ikisi aynı perdedir. "
                        "`Sapma` 1.5 komanın üstündeyse nota diziye "
                        "oturmuyor demektir — ya dizinin dizilişi ya da "
                        "dosyanın referans perdesi gözden geçirilmelidir.")

                st.download_button(
                    "Kelime tablosunu CSV indir",
                    kdf.to_csv(index=False).encode("utf-8"),
                    file_name=f"{turku['id']:02d}_kelime.csv",
                    mime="text/csv")

    with t_usul:
        st.subheader("Usul ve tür ayrımı — kırık hava / uzun hava")
        st.caption("Ayrımın ölçütü usuldür: usulü belli olan ezgi kırık hava, "
                   "usulsüz (serbest ritimli) ezgi uzun havadır. Karar yalnızca "
                   "dosyadaki ölçü çizgileri ve zaman imlerinden çıkarılır; "
                   "bu yüzden bir denetim aracıdır, sınıflandırıcı değil.")

        if usul is None:
            st.error("Bu sekme için `usul.py` gerekiyor.")
        elif st.session_state.get("nota_bayt") is None:
            st.info("Önce **Nota analizi (MusicXML)** sekmesinden bir dosya "
                    "yükle; ölçüler ve zaman imleri burada okunacak.")
        else:
            st.write(f"**Dosya:** `{st.session_state.get('nota_ad', '—')}`")
            try:
                cozum = usul.coz(st.session_state["nota_bayt"])
            except Exception as h:                          # noqa: BLE001
                st.error(f"Ölçüler okunamadı: {h}")
                st.stop()

            tablo = cozum["tablo"]
            for u in cozum.get("uyarilar", []):
                st.warning(u)

            oz = usul.ozetle(cozum)
            karar = usul.ayir(oz)

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Ölçü", oz["olcu"])
            m2.metric("Baskın zaman imi", oz["baskin"])
            m3.metric("Farklı zaman imi", len(oz["imler"]))
            m4.metric("Değişim katsayısı", f"{oz['cv']:.3f}")

            if karar["tur"] == "Kırık hava":
                st.success(f"**Kırık hava** — güven: {karar['guven']}")
            elif karar["tur"] == "Uzun hava":
                st.info(f"**Uzun hava** — güven: {karar['guven']}")
            else:
                st.warning(f"**Belirsiz** — güven: {karar['guven']}")

            usul_bilgi = usul.USULLER.get(oz["baskin"])
            if usul_bilgi:
                st.markdown(
                    f"**Usul:** {usul_bilgi['ad']} · {oz['baskin']} · "
                    f"{usul_bilgi['vurus']} vuruş · kırılım "
                    f"{usul_bilgi['kirilma']}"
                    + ("" if usul_bilgi["dogrulandi"]
                       else " · *bu karşılık doğrulanmadı*"))

            st.markdown("**Kararın gerekçeleri**")
            st.markdown("\n".join("· " + g for g in karar["gerekce"]))
            st.caption(f"Kırık hava puanı {karar['kirik_puan']} · "
                       f"uzun hava puanı {karar['uzun_puan']}")

            st.markdown("**Ölçü tablosu**")
            st.dataframe(tablo, hide_index=True)

            if not tablo.empty:
                fig_u = go.Figure(go.Bar(x=tablo["Ölçü"],
                                         y=tablo["Uzunluk (vuruş)"],
                                         marker_color="#4c72b0"))
                fig_u.update_layout(height=320, showlegend=False,
                                    xaxis_title="Ölçü",
                                    yaxis_title="Vuruş",
                                    title="Ölçü uzunlukları",
                                    margin=dict(l=10, r=10, t=50, b=10))
                st.plotly_chart(fig_u)
                st.caption("Çubuklar aynı hizada kalıyorsa ölçü düzenli; "
                           "zıplıyorsa ezgi usulsüz yazılmıştır.")

            st.caption("Usul karşılıkları (`usul.USULLER`) kaynakla "
                       "karşılaştırılmadan makaleye sayı olarak "
                       "aktarılmamalıdır.")

    with t_cesni:
        st.subheader("Çeşni kütüphanesi — dörtlü ve beşliler")
        st.caption("Her çeşni ızgaradaki perdelerle tanımlı; 27 perdenin her "
                   "biri üzerine aktarılabilir.")
        st.dataframe(pd.DataFrame(nazariye.CESNILER), hide_index=True)

        c1, c2 = st.columns(2)
        with c1:
            cesni_ad = st.selectbox("Çeşni",
                                    [c["ad"] for c in nazariye.CESNILER])
        with c2:
            kok = st.selectbox("Kök perde", nazariye.perde_adlari())

        cesni = next(c for c in nazariye.CESNILER if c["ad"] == cesni_ad)
        st.write(f"**{cesni_ad} / {kok}:** "
                 + " – ".join(nazariye.cesni_uygula(cesni, kok))
                 + f"  \nsapma: {nazariye.cesni_sapma(cesni, kok)} koma")

        st.markdown("**Aktarım matrisi**")
        matris = []
        for c in nazariye.CESNILER:
            satir = {"Çeşni": c["ad"], "Tip": c["tip"]}
            for p in nazariye.perde_adlari():
                satir[p] = "-".join(nazariye.cesni_uygula(c, p))
            matris.append(satir)
        st.dataframe(pd.DataFrame(matris), hide_index=True)

    with t_yontem:
        st.subheader("Yöntem notları")
        st.markdown(
            "**Tema kodlaması.** Sözler kapalı tema sözlüğüyle kodlanır; her "
            "tema vuruş frekansı, oranı ve dizeleriyle raporlanır. Gövde "
            "karşılaştırması Türkçe ek alan biçimleri yakalar; yanlış "
            "pozitifler elle denetlenmelidir. Her tema bir yayın dayanağına "
            "bağlanmıştır ve dayanağı olmayan tema analize alınmaz. Kelime "
            "düzeyindeki eşleşme bir kanıttır, türkünün teması değildir: konu "
            "sınıflaması metnin bütünü üzerinden yapılır.\n\n"
            "**Dizi derecesi.** Dizi karar perdesinden (1) başlar ve oktav "
            "boyunca sürer; bir oktav üstteki karar, dizi uzunluğuna göre "
            "devam eden numarayı alır. Kelimeye denk gelen notaların derece "
            "ortalaması, nota süreleri ağırlık olarak kullanılıp süre "
            "toplamına bölünerek alınır; ağırlıksız ortalama ritim "
            "yoğunluğunu ölçüye soktuğu için tercih edilmemiştir.\n\n"
            "**Perde adlandırması.** Hüseyni'de durak Dügâh, güçlü Hüseyni; "
            "ikinci derece kuramda Segâh'tır ve portede Si bemol yazılır. "
            "Halk müziği notaları kuramsal perde adıyla değil porte adıyla "
            "yazıldığı için tablolarda iki ad yan yana verilir. İcra ile "
            "nazariyat arasındaki fark bilinen bir tartışmadır; ayak ile "
            "makam adlandırması üzerine görüş birliği yoktur.\n\n"
            "**Çeşni eşleştirmesi.** Her kelimenin notaları ve çevresindeki "
            "nota penceresi, kütüphanedeki dörtlü ve beşlilerin tüm "
            "aktarımlarıyla karşılaştırılır. Karar için en az 3 farklı perde "
            "ve çeşninin en az 3 perdesinin gözlemde bulunması şarttır; "
            "sağlanmazsa sonuç *belirsiz* yazılır.\n\n"
            "**Belirsizlikler.** `el` ve `can` maddeleri ayıklandı; `gül` hem "
            "çiçek hem sevgili anlamında geçtiği için iki temada bırakıldı ve "
            "belirsizlik olarak raporlanmalıdır.\n\n"
            "**Sınırlılık.** Söz–nota hizalaması `<lyric><text>` etiketlerine "
            "dayanır; etiket yoksa sezgisel hizalama deneyseldir. Usul tespiti "
            "nota yazımından çıkarılır, icra kaydıyla doğrulanmalıdır. Perde "
            "koma değerleri doğrulanmadan sayısal sonuç paylaşılmamalıdır.")


if __name__ == "__main__":
    main()