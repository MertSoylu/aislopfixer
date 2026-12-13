# aislopfixer

**Landing sayfanızda gerçekte kaç tasarım kararı var?**

`aislopfixer`, bir web projesinin tasarımının ne kadarının her modelin vardığı
şablon olduğunu, ne kadarına birinin gerçekten karar verdiğini ölçer. Sonra
*bu* projeye ait bir tasarım sistemi türetip sınıf listelerini ona taşır. Tamamen
çevrimdışı ve deterministik çalışır; API anahtarı da LLM çağrısı da yoktur.

[![CI](https://github.com/MertSoylu/aislopfixer/actions/workflows/ci.yml/badge.svg)](https://github.com/MertSoylu/aislopfixer/actions/workflows/ci.yml)
[![npm](https://img.shields.io/npm/v/@mertsoylu/aislopfixer.svg)](https://www.npmjs.com/package/@mertsoylu/aislopfixer)
[![Python](https://img.shields.io/badge/python-%E2%89%A53.11-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Güncel sürüm: 1.0.0** · [English](README.md)

![aislopfixer üretilmiş bir landing sayfasını puanlıyor ve yeniden yazıyor](docs/media/demo.gif)

---

## Sorun

AI slop artık yazım hatası değil. Bugünün modelleri temiz, erişilebilir,
semantik kod yazıyor, ama çıktıların hepsi birbirine benziyor:

```html
<section class="py-20 bg-white">
  <div class="max-w-7xl mx-auto px-4 text-center">
    <h2 class="text-4xl font-bold text-gray-900 mb-4">Features</h2>
    <p class="text-lg text-gray-600 mb-12">Everything you need</p>
    <div class="grid md:grid-cols-3 gap-8">
      <div class="rounded-2xl border p-6 shadow-sm">…</div>
```

Bu blokta yanlış bir sınıf yok ve bir linter'ın söyleyecek bir şeyi yok. Yine de
şablonun ta kendisi:

- `py-20` dokuz bandın dokuzunda da var. **Ritim yok, tek değer var.**
- `max-w-7xl mx-auto px-4` her yerde. **Tek container kararı.**
- Her bölüm başlığı `text-center`.
- `grid-cols-3` üç yerde, hepsinde eşit kartlar.
- Dört yazı boyutu, hepsi Tailwind'in rampasından, dokunulmamış. **Tipografi kararı sıfır.**
- Her kartta aynı `rounded-2xl border shadow-sm`.

Slop tekil token'da değil, **dağılımda**. Araç bu yüzden eşleşme değil, dağılım sayar.

## Neyi ölçer

Her utility sınıfı ve her CSS bildirimi bir *eksene* (tipografi, renk, boşluk,
yerleşim, biçim, malzeme, hareket) ve bir *kökene* çözülür:

| köken | örnek | ağırlık | anlamı |
|---|---|---:|---|
| varsayılan | `py-20`, `text-xl`, `bg-gray-100`, `padding: 5rem 0` | 0.25 | framework seçmiş |
| literal | stil dosyasında ham bir değer | 1.0 | biri yazmış |
| arbitrary | `text-[2.75rem]`, `bg-(--brand)` | 1.0 | biri ekrana bakmış |
| token | `bg-surface`, `rounded-panel`, config'te yeniden tanımlanan anahtarlar | 1.5 | biri sistem kurmuş |

Buradan iki sayı çıkar:

- **Karar**: projenin kendi kelime dağarcığının ne kadarının *seçildiği*. Buna
  hiçbir değer tablosunun göremediği yapısal kararlar da eklenir: bant ritmi
  çeşitliliği, kırılan container, asimetrik kolonlar, hizalama çeşitliliği.
  Sayfa boyutuna değil kelime dağarcığına göre normalize edilir, yani
  framework'ten *daha fazla* değer kullanmak hiçbir zaman puanı iyileştirmez.
- **Tekrar**: projenin ne kadarının kendisinin kopyası olduğu. Örneğin her
  bantta tek ritim, özellik, fiyat *ve* yorum rolünü oynayan tek bir kart
  kalıbı, ya da kanonik hero → features → testimonials → pricing → CTA dizisi.

```
şablon skoru = (100 − karar) × (0.55 + 0.45 × tekrar/100) + şablon işaretleri (≤ 12)
```

Tek başına tekrar slop değildir, çünkü gerçek bir tasarım sistemi bilerek
tekrar eder. Tek başına az karar da slop değildir, çünkü küçük ve sade bir sayfa
az karar verir. Şablon, ikisinin birleşimidir.

HTML, JSX/TSX, Vue, Svelte, Astro ve MDX okur. Tailwind (v3 config ve v4 `@theme`),
düz CSS, CSS Modules ve styled-components'i de anlar. Bileşenler onları
kullanan sayfanın içine açılır ve Next.js layout'ları sayfalarıyla birleştirilir.
Böylece bileşenlere bölünmüş bir şablon, kopyala-yapıştır ikiziyle aynı puanı alır.

## Kurulum

```bash
pipx install aislopfixer           # önerilen
pip install aislopfixer            # kendi yönettiğiniz bir ortama
npx @mertsoylu/aislopfixer .       # Python kurulumuyla uğraşmadan: ilk çalıştırmada kendi venv'ini kurar
```

Python 3.11 veya üstü gerekir. npm başlatıcısı makinenizdeki Python'u bulur ve
kendi sanal ortamını `~/.aislopfixer/` altında tutar.

## Kullanım

```bash
aislopfixer ./site                       # etkileşimli arayüz
aislopfixer score ./site                 # skor ve onu ne belirliyor
aislopfixer score ./site --json          # makine okunur çıktı (şema 1)
aislopfixer fix ./site                   # sistemi türet, yeniden yazımı ve skorunu önizle
aislopfixer fix ./site --diff out.patch  # git apply ile temiz uygulanan yama, başka hiçbir şey yazmaz
aislopfixer fix ./site --apply           # yaz (önce sorar); --axis color ile tek eksene sınırla
aislopfixer undo ./site                  # her dosyayı geri koy
aislopfixer brief ./site -o BRIEF.md     # yaratıcı kısmı bir insana ya da kodlama ajanına devret
aislopfixer badge ./site                 # README için SVG rozet
aislopfixer score ./monorepo --pages "apps/web/app/(marketing)"   # repo içindeki tek bir site
```

Türkçe çıktı için `--lang tr` (ya da `AISLOPFIXER_LANG=tr`) kullanın. Arayüzde `l` tuşu dili değiştirir.

| rapor | yeniden yazım |
|---|---|
| ![rapor ekranı](docs/media/tui-report.png) | ![yeniden yazım ekranı](docs/media/tui-fix.png) |

Arayüzde `f` yeniden yazımı açar, `1`–`7` tek bir eksene sınırlar, `n` başka bir
arketip dener, `d` yamayı yazar, `a` uygular, `u` geri alır, `b` brief'i yazar.
`a` ilk basışta asla yazmaz: önce kaç dosyada kaç düzenleme olacağını söyler,
ölçülen kazanç küçükse bunu da söyler. Yazmak için ikinci kez basılır.

### Proje ayarları

```toml
# .aislopfixer.toml
ignore  = ["legacy/**", "src/stories/**"]
pages   = ["app/(marketing)"]
disable = ["copy.stock_headings"]
```

## Yeniden yazım

`fix` altı arketipten birini seçer: editorial, swiss, terminal, warmcraft,
contrast, archive. Seçim projenin kendi adından tohumlanır, yani **aynı proje her
seferinde aynı sistemi alır**. Projede sizin yazdığınız bir renk tonu varsa o,
tohumun önüne geçer. Arketipten bir tip ölçeği, kroma tabanlı renk rampaları,
bant ritmi, köşe yarıçapları, gölge ve hareket türetilir. Hepsi tek bir
`design-system.css` dosyasına yazılır (Tailwind v4 `@theme` ve düz `:root`),
ardından sınıf listeleri bu token'lara taşınır.

![aynı üretilmiş sayfa, aislopfixer fix öncesi ve sonrası](docs/media/before-after.png)

Kapsamı bilerek dardır:

- **Yalnızca sınıf listeleri değişir.** Hiçbir etiket eklenmez, silinmez,
  sarmalanmaz ya da yeri değiştirilmez. Sonuç her zaman parse edilir; en kötü
  ihtimalle sayfa yanlış görünür, build kırılmaz. Her yeniden yazım bayt bayt
  kontrol edilir: sınıf özniteliklerinin dışındaki her şey aynı kalmalıdır.
- Uygulamadan önce gösterilen skor **tahmin değil, ölçümdür**. Yeniden yazım
  bellekte uygulanır ve proje yeniden taranır.
- İdempotenttir, yani ikinci geçiş sıfır düzenleme yapar. Satır sonlarını ve
  BOM'u korur. `className={cn(…)}` gibi ifadelere dokunmaz; tahmin yürütmek
  yerine onları *sayar*.
- Bitmiş bir tasarım değil, bir başlangıç noktasıdır. Yukarıdaki görselde
  doktrin "blokları kart yerine çizgiyle ayır" diyor, ama kartlar hâlâ kart,
  çünkü bir kartı kaldırmak markup değişikliğidir. Aracın asla yapmayacağı
  işler brief'te listelenir, böylece bir insan ya da ajan bunları yapabilir.

## GitHub Action

Her pull request'e tek bir yorum yazar ve onu güncel tutar: skor, eksenler,
önce neyin düzeltileceği ve base dala göre değişim.

```yaml
# .github/workflows/design-slop.yml
on: pull_request
permissions: { contents: read, pull-requests: write }
jobs:
  aislopfixer:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: MertSoylu/aislopfixer@v1
        with:
          path: .
          lang: tr
```

Skor yüzünden build'i asla kırmaz. Girdiler ve çıktılar için [docs/github-action.md](docs/github-action.md).

## İşe yarıyor mu?

İki devre var. **Korpus** (`bench/cases/`, bu araç için yazılmış 17 sayfa)
ölçümün tutarlı olduğunu kontrol eder. Üretilmiş sayfalar 81.5–88 arasına, elle
yapılmışlar 5.8–46.0 arasına düşer, yani **ayrım marjı 35.5 puan**. Her
üretilmiş sayfanın başka teknolojilerde ikizleri var (HTML, React, Vue,
styled-components, Türkçe metin) ve bunlar birbirine 5 puan içinde kalmak
zorunda. Kalıyorlar. Bunlardan biri kayarsa CI kırılır.

**Saha** (`python -m bench.field`) açık devredir: bu araç için kimsenin
yazmadığı on beş açık kaynak repo, her biri belirli bir commit'e sabitlenmiş.
Sonuç: 13/13 doğru tarafta, 2 repoda ise yeterli markup olmadığı için hüküm
verilmedi. Tablonun tamamı [README.md](README.md#does-it-work)'de, commit
hash'leri ve her reponun neden o tarafta olduğu da [bench/field.md](bench/field.md)'de.

`crafted` bilinçli olarak üçüncü bir taraftır. Tasarım stüdyolarının sattığı
kitler gerçekten *tasarlanmıştır* (kendi tip rampası, gerçek hareket); onları
şablon yapan, kaç sitenin onları kopyalayacağıdır, ve bunu kaynak kodu
taramak göremez.

## Ne değildir

Bu bir linter değil: ESLint bozuk kodu bulur, bu araç çalışan ama herkesinki
gibi görünen kodu bulur. CI kapısı ya da eşik değeri yoktur, çünkü bir tasarım
skoruna eşik koymak ölçümü oyuna getirmeyi ödüllendirir. LLM çağrısı, tarayıcı
render'ı ya da piksel karşılaştırması yapmaz ve DOM yapınızı asla değiştirmez.

## Geliştirme

```bash
pip install -e ".[dev]"
pytest
python -m bench.run       # korpus kalibrasyonu ve ayrım marjı
python -m bench.field     # saha repolarını ~/.cache altına klonla, bench/field.md'yi yeniden üret
```

## Lisans

MIT
