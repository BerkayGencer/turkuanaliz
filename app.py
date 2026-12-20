# -*- coding: utf-8 -*-
"""Amasya Turkuleri - tema ve makam analiz uygulamasi.

    streamlit run app.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import analiz
import musicxml
import nazariye
import tema
import veri

BURASI = Path(__file__).resolve().parent

st.set_page_config(page_title="Amasya Türküleri Analizi", page_icon="🎵", layout="wide")


@st.cache_data(show_spinner=False)
def veri_yukle(mtime: float) -> dict:
    return veri.yukle()


def veri_mtime() -> float:
    return veri.SOZ_DOSYASI.stat().st_mtime if veri.SOZ_DOSYASI.exists() else 0.0


@st.cache_data(show_spinner=False)
def perde_tablosu() -> pd.DataFrame:
    return pd.DataFrame(nazariye.perde_tablosu())


def dizi_al(turku):
    return list(turku["dizi"]) if turku.get("dizi") else nazariye.dizi(turku["makam"])


def dizi_cercevesi(dizi):
    karar = dizi[0]
    return pd.DataFrame([
        {"Sıra": i, "Perde": p, "Karara göre koma": nazariye.koma_farki(karar, p)}
        for i, p in enumerate(dizi, start=1)
    ])


def tema_ortalamalari(kelime_df):
    if kelime_df is None or kelime_df.empty:
        return pd.DataFrame()
    df = kelime_df.copy()
    df["tema"] = df["kelime"].apply(tema.tema_bul)
    df = df.explode("tema").dropna(subset=["tema"])
    if df.empty:
        return pd.DataFrame()
    g = df.groupby("tema").agg(
        n=("derece", "size"), ort_derece=("derece", "mean"),
        ss_derece=("derece", "std"), ort_koma=("koma", "mean"),
        ss_koma=("koma", "std"),
    ).reset_index()
    g["tema_ad"] = g["tema"].map(lambda k: tema.TEMALAR[k]["ad"])
    g[["ss_derece", "ss_koma"]] = g[["ss_derece", "ss_koma"]].fillna(0.0)
    return g.sort_values("ort_derece", ascending=False)


def cubuk(g, eksen, hata, etiket, renk, baslik):
    fig = go.Figure()
    fig.add_trace(go.Bar(x=g["tema_ad"], y=g[eksen],
                         error_y=dict(type="data", array=g[hata], visible=True),
                         marker_color=renk))
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=50, b=10),
                      showlegend=False, yaxis_title=etiket, title=baslik)
    return fig


def tema_cesni_tablosu(kelime_df, tk):
    df = kelime_df.copy()
    df["tema"] = df["kelime"].apply(tema.tema_bul)
    alt = df.explode("tema")
    alt = alt[alt["tema"] == tk]
    if alt.empty:
        return pd.DataFrame()
    esles = analiz.cesni_esles(alt["perde"].tolist())
    if not esles:
        return pd.DataFrame()
    return pd.DataFrame(esles).sort_values("skor", ascending=False).head(10)


def main():
    veri_dict = veri_yukle(veri_mtime())
    turkuler = veri_dict.get("turkuler", [])

    st.title("Amasya Türküleri — Tema ve Makam Analizi")

    if not turkuler:
        st.error("Türkü listesi boş. `veri.py` ve `sozler.txt` dosyalarının "
                 "`app.py` ile aynı klasörde olduğunu kontrol et.")
        st.stop()

    if getattr(nazariye, "DOGRULANDI", True) is False:
        st.warning("Perde ızgarası ve çeşni kütüphanesi **doğrulanmadı** "
                   "(`nazariye.DOGRULANDI = False`). Koma değerlerini tez "
                   "kaynağınla karşılaştırmadan makaleye sayı olarak aktarma.")

    adlar = [f"{t['id']:02d} · {t['adi']} ({t.get('makam', '—')})" for t in turkuler]
    secim = st.sidebar.selectbox("Türkü seç", adlar)
    turku = turkuler[adlar.index(secim)]

    st.sidebar.markdown(
        f"**Makam:** {turku.get('makam', '—')}  \n"
        f"**Dize:** {len(tema.satirlar(turku.get('sozler', '')))}")
    if turku.get("ikincil_makam"):
        st.sidebar.markdown(f"**İkincil makam:** {turku['ikincil_makam']}")

    with st.sidebar.expander("Veri denetimi"):
        e = veri.eksikler(veri_dict)
        bilinen = {k.casefold() for k in nazariye.MAKAMLAR}
        bilinmeyen = [f"{t['id']:02d} · {t.get(a)}" for t in turkuler
                      for a in ("makam", "ikincil_makam")
                      if t.get(a) and str(t[a]).casefold() not in bilinen]
        st.write(f"Kayıt: **{len(turkuler)}**")
        st.write("Sözü boş: " + (", ".join(map(str, e["soz_yok"])) or "—"))
        st.write("Nota dosyası yok: " + (", ".join(map(str, e["nota_yok"])) or "—"))
        st.write("Tanınmayan makam: " + ("; ".join(bilinmeyen) or "—"))
        st.write("Doğrulanmamış makam: " + (", ".join(nazariye.dogrulanmamis()) or "—"))

    try:
        dizi = dizi_al(turku)
    except KeyError:
        st.error(f"`{turku.get('makam')}` makamı `nazariye.MAKAMLAR` içinde yok.")
        st.stop()

    soz_tema = tema.soz_temalari(turku.get("sozler", ""))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Makam", turku.get("makam", "—"))
    c2.metric("Dizi perdesi", len(dizi))
    c3.metric("Tespit edilen tema", len(soz_tema))
    c4.metric("Tema vuruşu", sum(sum(v["kelimeler"].values()) for v in soz_tema.values()))

    t_dizi, t_soz, t_nota, t_cesni, t_yontem = st.tabs(
        ["Makam dizisi", "Tema analizi (söz)", "Nota analizi (MusicXML)",
         "Çeşni kütüphanesi", "Yöntem"])

    with t_dizi:
        st.subheader(f"{turku.get('makam', '—')} dizisi — pesten tize")
        st.dataframe(dizi_cercevesi(dizi), hide_index=True, use_container_width=True)
        st.markdown("**Diziyi oluşturan çeşniler**")
        d = analiz.cesni_esles(dizi)
        if d:
            st.dataframe(pd.DataFrame(d), hide_index=True, use_container_width=True)
        else:
            st.info("Bu dizi için çeşni eşleşmesi bulunamadı.")
        with st.expander("AEU perde ızgarası"):
            st.dataframe(perde_tablosu(), hide_index=True, use_container_width=True)

    with t_soz:
        st.subheader("Söz düzeyi tema kodlaması")
        if not soz_tema:
            st.info("Bu türküde sözlükteki temalara denk gelen kelime yok.")
        for tk, v in sorted(soz_tema.items(),
                            key=lambda x: -sum(x[1]["kelimeler"].values())):
            n = sum(v["kelimeler"].values())
            with st.expander(f"{v['tema']} — {n} vuruş, {len(v['dizeler'])} dize"):
                st.write("**Anahtar kelimeler:** " +
                         ", ".join(f"{k} ({c})" for k, c in
                                   sorted(v["kelimeler"].items(), key=lambda x: -x[1])))
                st.caption("Kuramsal dayanak: " + tema.TEMALAR[tk]["kaynak"])
                for s in v["dizeler"][:8]:
                    st.write("· " + s)
        if soz_tema:
            st.markdown("### Tema vuruş frekansları")
            st.dataframe(pd.DataFrame([
                {"Tema": v["tema"], "Vuruş": sum(v["kelimeler"].values()),
                 "Farklı kelime": len(v["kelimeler"]), "Dize": len(v["dizeler"])}
                for v in soz_tema.values()]).sort_values("Vuruş", ascending=False),
                hide_index=True, use_container_width=True)

    with t_nota:
        st.subheader("MusicXML nota analizi")
        varsayilan = turku.get("musicxml")
        if varsayilan and (BURASI / varsayilan).exists():
            st.success(f"Kayıtlı nota bulundu: `{varsayilan}`")

        yuklenen = st.file_uploader("MusicXML / XML yükle",
                                    type=["xml", "musicxml", "mxl"])
        c1, c2 = st.columns(2)
        with c1:
            yontem = "lyric"
            if st.checkbox("Lyric etiketi yoksa sezgisel hizalama (deneysel)"):
                yontem = "sezgi"
        with c2:
            oto = st.checkbox("Son notayı karara oturt (ahenk kaydırması)")

        kaynak = yuklenen.getvalue() if yuklenen is not None else None
        if kaynak is None and varsayilan and (BURASI / varsayilan).exists():
            kaynak = BURASI / varsayilan

        if kaynak is None:
            st.info("Analiz için bir MusicXML dosyası yükle.")
        else:
            try:
                nota = musicxml.parse(kaynak)
            except Exception as hata:
                st.error(f"Dosya ayrıştırılamadı: {hata}")
                st.stop()

            st.write(f"**{len(nota['notes'])} nota** ayrıştırıldı. "
                     f"Lyric: {'var' if nota.get('has_lyrics') else 'yok'}")
            for u in nota.get("uyarilar", []):
                st.warning(u)

            try:
                kt = analiz.nota_tablosu(nota, dizi, yontem=yontem,
                                         sozler=turku.get("sozler", ""),
                                         son_nota_karar=oto)
            except Exception as hata:
                st.error(f"Analiz çalışmadı: {hata}")
                st.stop()

            if kt is None or kt.empty:
                st.info("Hizalanmış kelime–nota çifti üretilemedi.")
            else:
                st.markdown("**Kelime → nota hizalaması (ilk 30 satır)**")
                st.dataframe(kt.head(30), hide_index=True, use_container_width=True)

                g = tema_ortalamalari(kt)
                if g.empty:
                    st.info("Nota hizalaması ile tema sözlüğü kesişmedi.")
                else:
                    st.markdown("### Tema bazlı nota ortalamaları")
                    st.dataframe(
                        g[["tema_ad", "n", "ort_derece", "ss_derece",
                           "ort_koma", "ss_koma"]].rename(columns={
                            "tema_ad": "Tema", "n": "Nota sayısı",
                            "ort_derece": "Ort. dizi derecesi",
                            "ss_derece": "SS (derece)", "ort_koma": "Ort. koma",
                            "ss_koma": "SS (koma)"}),
                        hide_index=True, use_container_width=True)

                    st.plotly_chart(cubuk(g, "ort_derece", "ss_derece",
                                          "Ortalama dizi derecesi", "#4c72b0",
                                          "Tema bazlı nota ortalamaları"),
                                    use_container_width=True)
                    st.plotly_chart(cubuk(g, "ort_koma", "ss_koma",
                                          "Karardan uzaklık (koma)", "#dd8452",
                                          "Tema bazlı koma ortalamaları"),
                                    use_container_width=True)

                    kutu = kt.copy()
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
                        st.plotly_chart(fig, use_container_width=True)

                    st.markdown("### Tema → makamsal dörtlü / beşli eşleşmesi")
                    for tk, v in sorted(soz_tema.items(),
                                        key=lambda x: -sum(x[1]["kelimeler"].values())):
                        with st.expander(tema.TEMALAR[tk]["ad"]):
                            alt_g = g[g["tema"] == tk]
                            if not alt_g.empty:
                                s = alt_g.iloc[0]
                                st.write(f"**Ortalama:** {s['ort_derece']:.2f}. derece "
                                         f"(SS {s['ss_derece']:.2f}) · "
                                         f"{s['ort_koma']:.1f} koma "
                                         f"(SS {s['ss_koma']:.1f}) · n = {int(s['n'])}")
                            cdf = tema_cesni_tablosu(kt, tk)
                            if cdf.empty:
                                st.caption("Bu tema için çeşni eşleşmesi yok.")
                            else:
                                st.dataframe(cdf, hide_index=True,
                                             use_container_width=True)

                    st.download_button("Analiz tablosunu CSV indir",
                                       kt.to_csv(index=False).encode("utf-8"),
                                       file_name=f"{turku['id']:02d}.csv",
                                       mime="text/csv")

    with t_cesni:
        st.subheader("Çeşni kütüphanesi — dörtlü ve beşli yapıları")
        st.caption("Her çeşni 27 perdenin her biri üzerine aktarılabilir; "
                   "kütüphane sabit bir kök perdeye bağlı değil.")
        st.dataframe(pd.DataFrame(nazariye.CESNILER), hide_index=True,
                     use_container_width=True)

        c1, c2 = st.columns(2)
        with c1:
            cesni_ad = st.selectbox("Çeşni", [c["ad"] for c in nazariye.CESNILER])
        with c2:
            kok = st.selectbox("Kök perde", nazariye.perde_adlari())

        cesni = next(c for c in nazariye.CESNILER if c["ad"] == cesni_ad)
        st.write(f"**{cesni_ad} / {kok}:** " +
                 " – ".join(nazariye.cesni_uygula(cesni, kok)))
        st.caption(f"Izgaraya oturma sapması: {nazariye.cesni_sapma(cesni, kok)} koma")

        st.markdown("**Tüm kök perdeler üzerinde aktarım matrisi**")
        matris = []
        for c in nazariye.CESNILER:
            satir = {"Çeşni": c["ad"], "Tip": c["tip"]}
            for p in nazariye.perde_adlari():
                satir[p] = "-".join(nazariye.cesni_uygula(c, p))
            matris.append(satir)
        st.dataframe(pd.DataFrame(matris), hide_index=True, use_container_width=True)

    with t_yontem:
        st.subheader("Yöntem notları")
        st.markdown(
            "**Tema kodlaması.** Sözler kapalı tema sözlüğüyle kodlanır; her tema "
            "frekans ve dizelerle raporlanır. `kok_eslesme` Türkçe ek alan biçimleri "
            "yakalar; yanlış pozitifler elle denetlenmelidir.\n\n"
            "**Dizi derecesi.** Dizi pesten tize 1'den numaralandırılır; ortalama, "
            "kelimeye denk gelen notaların derece numaraları üzerinden alınır. İkinci "
            "ölçü olarak karar perdesine göre koma değeri hesaplanır, çünkü makam "
            "dizilerinde aralıklar eşit değildir.\n\n"
            "**Çeşni eşleştirmesi.** Her tema için toplanan perdeler, kütüphanedeki "
            "dörtlü ve beşlilerin tüm aktarımlarıyla karşılaştırılır; `skor` (çeşninin "
            "ne kadarı gözlemde var) ve `kapsam` (gözlemin ne kadarı çeşniyle "
            "açıklanıyor) ayrı sütunlarda verilir.\n\n"
            "**Sınırlılık.** Söz–nota hizalaması `<lyric><text>` etiketlerine dayanır; "
            "etiket yoksa sezgisel hizalama deneyseldir ve sonuçlar yaklaşık "
            "sayılmalıdır. Kayıtlar arası diapazon farkı, 'son notayı karara oturt' "
            "seçeneğiyle kısmen telafi edilir ve `sapma` sütununda izlenir. Perde koma "
            "değerleri doğrulanmadan sayısal sonuç paylaşılmamalıdır.")


if __name__ == "__main__":
    main()