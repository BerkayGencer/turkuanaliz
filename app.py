# -*- coding: utf-8 -*-
"""app.py — Amasya Türküleri tema ve makam analizi (Streamlit).

Depoda aynı kök dizinde olması gerekenler:
    app.py, veri_olustur.py, sozler.py, nazariye.py, tema.py,
    musicxml.py, analiz.py, requirements.txt
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import analiz
import musicxml
import nazariye
import tema
import veri_olustur

st.set_page_config(page_title="Amasya Türküleri Analizi",
                   page_icon="🎵", layout="wide")


@st.cache_data(show_spinner=False)
def veri_yukle() -> dict:
    try:
        turkuler = veri_olustur.turkuleri_uret()
    except Exception as hata:                          # noqa: BLE001
        return {"turkuler": [], "_hata": f"Veri üretilemedi: {hata}"}
    if not turkuler:
        return {"turkuler": [], "_hata": "veri_olustur.py boş liste döndürdü."}
    return {"turkuler": turkuler}


@st.cache_data(show_spinner=False)
def perde_tablosu() -> pd.DataFrame:
    return pd.DataFrame(nazariye.perde_tablosu())


def dizi_al(turku: dict) -> list[str]:
    if turku.get("dizi"):
        return list(turku["dizi"])
    return nazariye.dizi(turku["makam"])


def dizi_cercevesi(dizi: list[str]) -> pd.DataFrame:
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


def main():
    veri = veri_yukle()
    turkuler = veri.get("turkuler", [])

    st.title("Amasya Türküleri — Tema ve Makam Analizi")

    if veri.get("_hata"):
        st.error(veri["_hata"])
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

    with st.sidebar.expander("Veri denetimi"):
        st.write(f"Kayıt sayısı: **{len(turkuler)}**")
        sorun = veri_olustur.eksikler()
        st.write("Sorun: " + ("; ".join(sorun) if sorun else "yok"))
        st.write("Doğrulanmamış makam: " +
                 (", ".join(nazariye.dogrulanmamis_makamlar()) or "—"))
        if st.button("Önbelleği temizle"):
            st.cache_data.clear()
            st.rerun()

    try:
        dizi = dizi_al(turku)
    except KeyError as hata:
        st.error(f"Makam dizisi alınamadı: {hata}")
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
        if st.checkbox("Lyric etiketi yoksa sezgisel hizalama kullan (deneysel)"):
            yontem = "sezgi"

        if yuklenen is None:
            st.info("Analiz için bir MusicXML dosyası yükle.")
        else:
            try:
                nota = musicxml.parse(yuklenen.getvalue())
            except Exception as hata:                  # noqa: BLE001
                st.error(f"Dosya ayrıştırılamadı: {hata}")
                st.stop()

            st.write(f"**{len(nota['notes'])} nota** ayrıştırıldı. "
                     f"Lyric: {'var' if nota.get('has_lyrics') else 'yok'}")
            for u in nota.get("uyarilar", []):
                st.warning(u)

            try:
                kelime_df = analiz.nota_tablosu(
                    nota, dizi, yontem=yontem, sozler=turku.get("sozler", ""))
            except Exception as hata:                  # noqa: BLE001
                st.error(f"Analiz çalışmadı: {hata}")
                st.stop()

            if kelime_df is None or kelime_df.empty:
                st.info("Hizalanmış kelime–nota çifti üretilemedi.")
            else:
                st.markdown("**Kelime → nota hizalaması (ilk 30 satır)**")
                st.dataframe(kelime_df.head(30), hide_index=True)
                st.markdown("**Hizalama kalitesi**")
                st.dataframe(analiz.hizalama_raporu(kelime_df), hide_index=True)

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
                                    f"**Ortalama:** {s['ort_derece']:.2f}. derece "
                                    f"(SS {s['ss_derece']:.2f}) · "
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
            cesni_ad = st.selectbox("Çeşni", [c["ad"] for c in nazariye.CESNILER])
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
            "**Dizi derecesi.** Dizi pesten tize 1'den numaralandırılır; ortalama, "
            "kelimeye denk gelen notaların derece numaraları üzerinden alınır. "
            "İkinci ölçü olarak karar perdesine göre koma değeri hesaplanır, çünkü "
            "makam dizilerinde aralıklar eşit değildir.\n\n"
            "**Çeşni eşleştirmesi.** Her tema için toplanan perdeler, "
            "kütüphanedeki dörtlü ve beşlilerin tüm aktarımlarıyla karşılaştırılır; "
            "*skor* (çeşninin ne kadarı gözlemde var) ve *kapsam* (gözlemin ne "
            "kadarı çeşniyle açıklanıyor) ayrı sütunlarda verilir.\n\n"
            "**Belirsizlikler.** `el` ve `can` maddeleri ayıklandı; `gül` hem "
            "çiçek hem sevgili anlamında geçtiği için iki temada bırakıldı ve "
            "belirsizlik olarak raporlanmalıdır.\n\n"
            "**Sınırlılık.** Söz–nota hizalaması `<lyric><text>` etiketlerine "
            "dayanır; etiket yoksa sezgisel hizalama deneyseldir. Kayıtlar arası "
            "diapazon farkı, notaların diziye hizalanmasıyla kısmen telafi edilir. "
            "Perde koma değerleri doğrulanmadan sayısal sonuç paylaşılmamalıdır.")


if __name__ == "__main__":
    main()