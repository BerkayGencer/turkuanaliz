# TürküAnaliz — İlk Prototip (MVP)

Türk halk müziği eserlerinde tematik sözcükleri ve bu sözcüklerin hece düzeyindeki ezgisel konumlarını araştırmacı denetiminde incelemek için hazırlanmış Streamlit prototipi.

## Neler yapar?
- Nota fotoğrafı yükleme ve uygulama içinde görüntüleme
- Türkü sözlerinde seçilen temalara ait sözlük eşleşmelerini bulma
- Hece–nota–süre eşleştirmelerini CSV biçiminde girme
- Eser içindeki farklı perdeleri pestten tize 1, 2, 3... şeklinde sıralama
- Kelime ve tema bazında süre ağırlıklı ezgisel ortalama hesaplama
- Grafik üretme ve analiz tablosunu CSV olarak indirme
- Makam/ayak, karar sesi ve derleyen bilgilerini kaydetmek üzere alanlar

## Önemli sınırlar
Bu ilk sürüm nota fotoğrafını otomatik olarak okumaz. Fotoğraf, araştırmacının nota kaynağını görmesi ve arşivlemesi içindir. Nota, hece ve süre eşleştirmeleri araştırmacı tarafından girilir. Otomatik nota tanıma, OCR/OMR ve makam çözümlemesi sonraki sürümlerde ele alınacaktır.

Tematik sözlükler başlangıç listesidir; bağlamı tek başına çözemez. Örneğin "gül" sözcüğü çiçek anlamında veya sevgiliye hitap olarak kullanılabilir. Her eşleşme araştırmacı tarafından doğrulanmalıdır.

## Kurulum
Python 3.10 veya üzeri önerilir.

```bash
pip install -r requirements.txt
streamlit run app.py
```

Tarayıcıda açılan yerel adrese gidin (genellikle http://localhost:8501).

## İlk deneme
1. Sol panelden eser bilgilerini girin.
2. Bir nota fotoğrafı yükleyin.
3. Türkü sözlerini yapıştırın.
4. Analiz edilecek temaları seçin.
5. Eşleştirme tablosundaki örnek satırları kendi eserinize göre değiştirin.
6. "Analizi hesapla" düğmesine basın.

CSV başlıkları:
`word,syllable,note,duration`

Nota örnekleri: `Si3`, `Do4`, `Fa#4`, `C4`.
Süreler aynı birimde olmalıdır. Örnek: dörtlük=1, sekizlik=0.5, ikilik=2.

## Yöntemsel not
Eser içindeki perde sıralaması, girilen notaların mutlak perde değerlerine göre yapılır. Bu sıra numarası eser içi göreli bir ölçüdür; farklı eserlerde doğrudan karşılaştırılmamalıdır. Eserler arası karşılaştırma için karar sesine göre yarım ses uzaklığı, normalize edilmiş ses konumu, ses alanı ve makam/ayak bağlamı ayrıca raporlanmalıdır.

Makam alanı kullanıcı tarafından girilir. Prototip otomatik makam teşhisi yaptığını iddia etmez.
