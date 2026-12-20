# -*- coding: utf-8 -*-
"""app.py — Amasya Türküleri tema ve makam analizi (Streamlit).

app.py ile aynı kök dizinde bulunması gerekenler:
    sozler.py, nazariye.py, tema.py, musicxml.py, analiz.py, requirements.txt

veri_olustur.py GEREKMEZ: makam tablosu ve kayıt üretimi bu dosyanın içinde.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

BURASI = Path(__file__).resolve().parent

GEREKLI = ["app.py", "sozler.py", "nazariye.py", "tema.py",
           "musicxml.py", "analiz.py", "requirements.txt"]

# ------------------------------------------------------------------ import
_MODUL_HATA = None
try:
    import analiz
    import musicxml
    import nazariye
    import tema
    from sozler import SOZLER
except Exception as _h:                                    # noqa: BLE001
    _MODUL_HATA = f"Proje modülleri import edilemedi: {_h}"
    analiz = musicxml = nazariye = tema = None
    SOZLER = {}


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
    if _MODUL_HATA:
        return {"turkuler": [], "_hata": _MODUL_HATA}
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


def dosya_paneli(turkuler: list, hata) -> None:
    """Sol menüdeki dosya denetimi; st.stop() çağrılmadan önce çizilir."""
    with st.sidebar.expander("Dosya denetimi", expanded=bool(hata)):
        eksik = []
        for ad in GEREKLI:
            var = (BURASI / ad).exists()
            if not var:
                eksik.append(ad)
            st.write(("✅ " if var else "❌ ") + f"`{ad}`")

        try:
            adlar = sorted(p.name for p in BURASI.iterdir()
                           if p.name not in (".git", "__pycache__"))
        except OSError as e:
            adlar = [f"(okunamadı: {e})"]

        if eksik:
            st.markdown("**Sunucudaki gerçek adlar**")
            st.code("\n".join(adlar) if adlar else "(dizin boş)")
            for ad in eksik:
                hedef = ad.lower().replace("-", "_").replace(" ", "")
                yakin = [a for a in adlar
                         if a.lower().replace("-", "_").replace(" ", "") == hedef]
                if yakin:
                    st.warning(f"`{ad}` yerine şunlar var: "
                               + ", ".join(f"`{x}`" for x in yakin))

        if not _MODUL_HATA:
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
        if hata:
            st.error(hata)
        if st.button("Önbelleği temizle"):
            st.cache_data.clear()
            st.rerun()


def main() -> None:
    st.title("Amasya Türküleri — Tema ve Makam Analizi")

    veri = veri_yukle()
    turkuler = veri.get("turkuler", [])
    hata = veri.get("_hata")
    dosya_paneli(turkuler, hata or _MODUL_HATA)

    if _MODUL_HATA:
        st.error(_MODUL_HATA)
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

    soz_tema = tema.soz_temalari(turku.get("sozler", ""))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Makam", turku.get("makam", "—"))
    c2.metric("Dizi perdesi", len(dizi))
    c3.metric("Tespit edilen tema", len(soz_tema))
    c4.metric("Tema vuruşu",
              sum(sum(v["kelimeler"].values()) for v in soz_tema.values()))

    t_dizi, t_soz, t_nota, t_cesni, t_yontem = st.tabs(
        ["Makam dizisi", "Tema analizi (söz)", "Nota analizi (MusicXML)",
         "Çeşni kütüphanesi", "Yöntem"])

    with t_dizi:
        st.subheader(f"{turku.get('makam', '—')} dizisi — pesten tize")
        st.dataframe(dizi_cercevesi(dizi), hide_index=True)

        st.markdown("**Diziyi oluşturan çeşniler**")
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
            st.info("Sözlükteki temalara denk gelen kelime bulunamadı.")
        for tk, v in sorted(soz_tema.items(),
                            key=lambda x: -sum(x[1]["kelimeler"].values())):
            vurus = sum(v["kelimeler"].values())
            with st.expander(f"{v['tema']} — {vurus} vuruş, "
                             f"{len(v['dizeler'])} dize"):
                st.write("**Anahtar kelimeler:** " + ", ".join(
                    f"{k} ({n})" for k, n in
                    sorted(v["kelimeler"].items(), key=lambda x: -x[1])))
                st.caption("Dayanak: " + tema.TEMALAR[tk]["dayanak"])
                for d in v["dizeler"][:8]:
                    st.write("· " + d)

        if soz_tema:
            st.markdown("### Tema vuruş frekansları")
            st.dataframe(pd.DataFrame([
                {"Tema": v["tema"], "Vuruş": sum(v["kelimeler"].values()),
                 "Farklı kelime": len(v["kelimeler"]),
                 "Dize": len(v["dizeler"])}
                for v in soz_tema.values()
            ]).sort_values("Vuruş", ascending=False), hide_index=True)

        if len(turkuler) > 1:
            with st.expander("Korpus düzeyinde tema frekansları"):
                kdf = pd.DataFrame(tema.korpus_tablosu(turkuler))
                if not kdf.empty:
                    ozet = (kdf.groupby(["tema", "tema_ad"])
                            .agg(turku_sayisi=("id", "nunique"),
                                 vurus=("vurus", "sum"))
                            .reset_index()
                            .sort_values("turku_sayisi", ascending=False))
                    ozet["oran_%"] = (100 * ozet["turku_sayisi"]
                                      / len(turkuler)).round(1)
                    st.dataframe(ozet.rename(columns={
                        "tema": "Anahtar", "tema_ad": "Tema",
                        "turku_sayisi": "Türkü sayısı"}), hide_index=True)

    with t_nota:
        st.subheader("MusicXML nota analizi")
        yuklenen = st.file_uploader("MusicXML / XML / MXL yükle",
                                   type=["xml", "musicxml", "mxl"])
        yontem = "lyric"
        if st.checkbox("Lyric etiketi yoksa sezgisel hizalama kullan "
                       "(deneysel)"):
            yontem = "sezgi"

        if yuklenen is None:
            st.info("Analiz için bir MusicXML dosyası yükle.")
        else:
            try:
                nota = musicxml.parse(yuklenen.getvalue())
            except Exception as h:                          # noqa: BLE001
                st.error(f"Dosya ayrıştırılamadı: {h}")
                st.stop()

            st.write(f"**{len(nota['notes'])} nota** ayrıştırıldı. "
                     f"Lyric: {'var' if nota.get('has_lyrics') else 'yok'}")
            for u in nota.get("uyarilar", []):
                st.warning(u)

            try:
                kelime_df = analiz.nota_tablosu(
                    nota, dizi, yontem=yontem, sozler=turku.get("sozler", ""))
            except Exception as h:                          # noqa: BLE001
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

                g = tema_ortalamalari(kelime_df)
                if g.empty:
                    st.info("Nota hizalaması ile tema sözlüğü kesişmedi.")
                else:
                    st.markdown("### Tema bazlı nota ortalamaları")
                    st.dataframe(g[["tema_ad", "n", "ort_derece", "ss_derece",
                                    "ort_koma", "ss_koma"]].rename(columns={
                        "tema_ad": "Tema", "n": "Nota sayısı",
                        "ort_derece": "Ort. dizi derecesi",
                        "ss_derece": "SS (derece)", "ort_koma": "Ort. koma",
                        "ss_koma": "SS (koma)"}), hide_index=True)

                    st.plotly_chart(cubuk_grafik(
                        g, "ort_derece", "ss_derece",
                        "Ortalama dizi derecesi", "#4c72b0",
                        "Tema bazlı nota ortalamaları"))
                    st.plotly_chart(cubuk_grafik(
                        g, "ort_koma", "ss_koma", "Karardan uzaklık (koma)",
                        "#dd8452", "Tema bazlı koma ortalamaları"))

                    kutu = kelime_df.copy()
                    kutu["tema"] = kutu["kelime"].apply(tema.tema_bul)
                    kutu = kutu.explode("tema").dropna(subset=["tema"])
                    if not kutu.empty:
                        fig = go.Figure()
                        for tk, alt in kutu.groupby("tema"):
                            fig.add_trace(go.Box(y=alt["derece"], name=tk,
                                                 boxpoints="all", jitter=0.4))
                        fig.update_layout(height=420, showlegend=False,
                                          yaxis_title="Dizi derecesi",
                                          title="Tema bazlı dağılım")
                        st.plotly_chart(fig)

                    st.markdown("### Tema → dörtlü / beşli eşleşmesi")
                    for tk in sorted(
                            soz_tema,
                            key=lambda x: -sum(soz_tema[x]["kelimeler"].values())):
                        with st.expander(tema.TEMALAR[tk]["ad"]):
                            alt_g = g[g["tema"] == tk]
                            if not alt_g.empty:
                                s = alt_g.iloc[0]
                                st.write(
                                    f"**Ortalama:** {s['ort_derece']:.2f}. "
                                    f"derece (SS {s['ss_derece']:.2f}) · "
                                    f"{s['ort_koma']:.1f} koma "
                                    f"(SS {s['ss_koma']:.1f}) · n = {int(s['n'])}")
                            cdf = tema_cesni_tablosu(kelime_df, tk)
                            if cdf.empty:
                                st.caption("Bu tema için çeşni eşleşmesi yok.")
                            else:
                                st.dataframe(cdf, hide_index=True)

                    st.download_button(
                        "Analiz tablosunu CSV indir",
                        kelime_df.to_csv(index=False).encode("utf-8"),
                        file_name=f"{turku['id']:02d}_analiz.csv",
                        mime="text/csv")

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
            "tema vuruş frekansı ve dizelerle raporlanır. Gövde karşılaştırması "
            "Türkçe ek alan biçimleri yakalar; yanlış pozitifler elle "
            "denetlenmelidir.\n\n"
            "**Dizi derecesi.** Dizi pesten tize 1'den numaralandırılır; "
            "ortalama, kelimeye denk gelen notaların derece numaraları üzerinden "
            "alınır. İkinci ölçü olarak karar perdesine göre koma değeri "
            "hesaplanır, çünkü makam dizilerinde aralıklar eşit değildir.\n\n"
            "**Çeşni eşleştirmesi.** Her tema için toplanan perdeler, "
            "kütüphanedeki dörtlü ve beşlilerin tüm aktarımlarıyla "
            "karşılaştırılır; *skor* (çeşninin ne kadarı gözlemde var) ve "
            "*kapsam* (gözlemin ne kadarı çeşniyle açıklanıyor) ayrı sütunlarda "
            "verilir.\n\n"
            "**Belirsizlikler.** `el` ve `can` maddeleri ayıklandı; `gül` hem "
            "çiçek hem sevgili anlamında geçtiği için iki temada bırakıldı ve "
            "belirsizlik olarak raporlanmalıdır.\n\n"
            "**Sınırlılık.** Söz–nota hizalaması `<lyric><text>` etiketlerine "
            "dayanır; etiket yoksa sezgisel hizalama deneyseldir. Kayıtlar arası "
            "diapazon farkı, notaların diziye hizalanmasıyla kısmen telafi "
            "edilir. Perde koma değerleri doğrulanmadan sayısal sonuç "
            "paylaşılmamalıdır.")


if __name__ == "__main__":
    main()