"""Every user-visible sentence, in English and Turkish.

Findings carry an id and the numbers they measured; the words live here. A
finding without a prescription is noise, so every id has a ``fix``.

Language: ``--lang``, else ``AISLOPFIXER_LANG``, else English.
"""

from __future__ import annotations

import os

LANGS = ("en", "tr")
_lang = os.environ.get("AISLOPFIXER_LANG", "en").lower()[:2]
if _lang not in LANGS:
    _lang = "en"


def set_lang(lang: str | None) -> None:
    global _lang
    if lang and lang.lower()[:2] in LANGS:
        _lang = lang.lower()[:2]


def lang() -> str:
    return _lang


def t(key: str, **kw) -> str:
    entry = UI.get(key)
    if entry is None:
        return key
    text = entry.get(_lang) or entry["en"]
    try:
        return text.format(**kw)
    except (KeyError, IndexError, ValueError):
        return text


UI: dict[str, dict[str, str]] = {
    "axis.type": {"en": "Typography", "tr": "Tipografi"},
    "axis.color": {"en": "Color", "tr": "Renk"},
    "axis.space": {"en": "Space & rhythm", "tr": "Boşluk / Ritim"},
    "axis.layout": {"en": "Layout", "tr": "Yerleşim"},
    "axis.shape": {"en": "Shape", "tr": "Biçim"},
    "axis.material": {"en": "Material & depth", "tr": "Malzeme / Derinlik"},
    "axis.motion": {"en": "Motion", "tr": "Hareket"},
    "axis.copy": {"en": "Copy", "tr": "Kopya"},
    "grade.template": {"en": "template", "tr": "şablon"},
    "grade.near-template": {"en": "near-template", "tr": "şablona yakın"},
    "grade.mixed": {"en": "mixed", "tr": "karışık"},
    "grade.designed": {"en": "designed", "tr": "tasarlanmış"},
    "grade.unmeasured": {"en": "unmeasured", "tr": "ölçülemedi"},
    "verdict.unmeasured": {"en": "Nothing to measure: no readable design code in this folder.",
                           "tr": "Ölçülemedi: bu klasörde okunabilir tasarım kodu yok."},
    "verdict.partial": {"en": "Partial scan — the score describes the fragment that could be read, not the whole project.",
                        "tr": "Kısmi tarama — skor okunabilen parça için geçerli, projenin tamamı için değil."},
    "verdict.template": {"en": "Template: this is the generated landing-page pattern itself.",
                         "tr": "Şablon: bu proje üretilmiş landing kalıbının kendisi."},
    "verdict.near-template": {"en": "Near-template: most decisions are defaults and the structure repeats.",
                              "tr": "Şablona yakın: kararların çoğu varsayılan, yapı tekrar ediyor."},
    "verdict.mixed.repeat": {"en": "Mixed: the structure repeats and the visual system is missing.",
                             "tr": "Karışık: yapı tekrar ediyor, görsel sistem eksik."},
    "verdict.mixed.plain": {"en": "Plain: the structure is its own, the visual system is not built yet.",
                            "tr": "Sade: yapı kendine ait, görsel sistem kurulmamış."},
    "verdict.designed": {"en": "Designed: far from the template.", "tr": "Tasarlanmış: kalıptan uzak."},
    "label.template": {"en": "template score", "tr": "şablon skoru"},
    "label.decisions": {"en": "decisions", "tr": "karar"},
    "label.repetition": {"en": "repetition", "tr": "tekrar"},
    "label.findings": {"en": "findings", "tr": "bulgu"},
    "label.fixable": {"en": "the rewrite closes this", "tr": "dönüşüm bunu kendisi kapatır"},
    "label.worth": {"en": "worth ≈{drop} pts", "tr": "≈{drop} puan değerinde"},
    "label.unused": {"en": "unused", "tr": "kullanılmıyor"},
    "label.coverage": {"en": "Coverage", "tr": "Kapsam"},
    "coverage.line": {"en": "{markup} markup files · {pages} pages · {elements} elements ({rendered} rendered) · {rewritable} rewritable",
                      "tr": "{markup} işaretleme dosyası · {pages} sayfa · {elements} eleman ({rendered} render) · {rewritable} yeniden yazılabilir"},
    "note.foreign": {"en": "{n} pages are in a template language this tool does not read ({kinds}); the score is about the files it could read.",
                     "tr": "{n} sayfa bu aracın okumadığı bir şablon dilinde ({kinds}); skor okunabilen dosyalar hakkında."},
    "note.prose": {"en": "{n} Markdown pages were counted, not scanned: their design belongs to the theme that renders them.",
                   "tr": "{n} Markdown sayfa sayıldı ama taranmadı: tasarımları onları render eden temaya ait."},
    "note.generated": {"en": "{n} compiled framework stylesheets were skipped (they would count every shipped utility as the project's vocabulary).",
                       "tr": "{n} derlenmiş framework stylesheet'i atlandı (okunsaydı framework'ün tüm utility'leri projenin sözlüğü sayılırdı)."},
    "note.minified": {"en": "{n} bundled or minified files were skipped.", "tr": "{n} paketlenmiş/minify edilmiş dosya atlandı."},
    "note.capped": {"en": "{n} pages hit an expansion cap and are measured as *less* repetitive than they are: {pages}",
                    "tr": "{n} sayfa açılım sınırına çarptı ve olduğundan *daha az* tekrarlı ölçüldü: {pages}"},
    "note.unread_styles": {"en": "{n} CSS-in-JS values sit behind an interpolation and were not measured.",
                           "tr": "{n} CSS-in-JS değeri bir interpolasyonun arkasında, ölçülmedi."},
    "note.dynamic": {"en": "{n} elements build their class list from an expression; they are measured but the rewrite will not edit them.",
                     "tr": "{n} eleman sınıf listesini bir ifadeden kuruyor; ölçülüyorlar ama dönüşüm onlara dokunmaz."},
    "note.config": {"en": "Config error: {error}", "tr": "Yapılandırma hatası: {error}"},
    "fix.system": {"en": "Derived system", "tr": "Türetilen sistem"},
    "fix.archetype": {"en": "archetype", "tr": "arketip"},
    "fix.type": {"en": "type", "tr": "yazı"},
    "fix.accent": {"en": "accent", "tr": "aksan"},
    "fix.accent.kept": {"en": "kept from the project", "tr": "projeden alındı"},
    "fix.accent.derived": {"en": "derived", "tr": "türetildi"},
    "fix.rhythm": {"en": "band rhythm", "tr": "bant ritmi"},
    "fix.measures": {"en": "measures", "tr": "ölçüler"},
    "fix.radius": {"en": "radius", "tr": "yarıçap"},
    "fix.doctrine": {"en": "Doctrine", "tr": "Doktrin"},
    "fix.plan": {"en": "{edits} class-list edits in {files} files", "tr": "{files} dosyada {edits} sınıf listesi düzenlemesi"},
    "fix.by_axis": {"en": "by axis", "tr": "eksene göre"},
    "fix.creates": {"en": "creates {path}", "tr": "{path} oluşturur"},
    "fix.wires": {"en": "adds one @import line to {path}", "tr": "{path} dosyasına tek bir @import satırı ekler"},
    "fix.manual": {"en": "you still need to: {hint}", "tr": "elle yapman gereken: {hint}"},
    "fix.dynamic": {"en": "{n} elements build their classes from an expression and are left alone",
                    "tr": "{n} eleman sınıflarını bir ifadeden kuruyor, dokunulmadı"},
    "fix.refused": {"en": "{n} files cannot be round-tripped byte for byte and are left alone: {files}",
                    "tr": "{n} dosya bayt bayt geri yazılamıyor, dokunulmadı: {files}"},
    "fix.score": {"en": "template score {before} → {after} (measured by re-running the scan on the result)",
                  "tr": "şablon skoru {before} → {after} (sonuç üzerinde tarama yeniden çalıştırılarak ölçüldü)"},
    "fix.up": {"en": "The score goes up: this project already has a system, and the derived one is narrower. Do not apply.",
               "tr": "Skor yükseliyor: bu projenin zaten bir sistemi var ve türetilen daha dar. Uygulama."},
    "fix.small": {"en": "The gain is small ({drop} points) for {edits} edits. Probably not worth it.",
                  "tr": "Kazanç küçük ({drop} puan), {edits} düzenleme için. Muhtemelen değmez."},
    "fix.verify.ok": {"en": "verified: element tree unchanged, no contradictory classes",
                      "tr": "doğrulandı: eleman ağacı aynı, çelişen sınıf yok"},
    "fix.verify.bad": {"en": "verification FAILED — refusing to write: {why}",
                       "tr": "doğrulama BAŞARISIZ — yazılmayacak: {why}"},
    "fix.nothing": {"en": "Nothing to rewrite: no class list here maps onto the system.",
                    "tr": "Yeniden yazılacak bir şey yok: buradaki hiçbir sınıf listesi sisteme eşlenmiyor."},
    "fix.next": {"en": "Nothing was written. See the patch with --diff, write it with --apply.",
                 "tr": "Hiçbir şey yazılmadı. Yamayı --diff ile gör, --apply ile yaz."},
    "fix.confirm": {"en": "Write {edits} edits to {files} files? A copy of every original is kept for `aislopfixer undo`. [y/N] ",
                    "tr": "{files} dosyaya {edits} düzenleme yazılsın mı? Her orijinalin kopyası `aislopfixer undo` için saklanır. [e/H] "},
    "fix.noninteractive": {"en": "Not a terminal: pass --yes to write without a prompt.",
                           "tr": "Terminal değil: sorusuz yazmak için --yes ver."},
    "fix.aborted": {"en": "Aborted. Nothing was written.", "tr": "Vazgeçildi. Hiçbir şey yazılmadı."},
    "fix.written": {"en": "Wrote {files} files. Undo with: aislopfixer undo {path}",
                    "tr": "{files} dosya yazıldı. Geri almak için: aislopfixer undo {path}"},
    "fix.diff.written": {"en": "Patch written to {path} (git apply-clean). Nothing else was touched.",
                         "tr": "Yama {path} dosyasına yazıldı (git apply ile temiz uygulanır). Başka hiçbir şeye dokunulmadı."},
    "hint.fix": {"en": "Preview the rewrite with: aislopfixer fix {path}",
                 "tr": "Dönüşümü önizlemek için: aislopfixer fix {path}"},
    "md.title": {"en": "Design slop", "tr": "Tasarım kalıbı"},
    "md.score": {"en": "template score", "tr": "şablon skoru"},
    "md.vs": {"en": "vs base", "tr": "taban dala göre"},
    "md.axis": {"en": "Axis", "tr": "Eksen"},
    "md.top": {"en": "What moves the score most", "tr": "Skoru en çok oynatanlar"},
    "md.more": {"en": "{n} more findings", "tr": "{n} bulgu daha"},
    "md.details": {"en": "Coverage and notes", "tr": "Kapsam ve notlar"},
    "md.fixable": {"en": "`aislopfixer fix` closes this", "tr": "`aislopfixer fix` bunu kapatır"},
    "md.footer": {"en": "Measured offline by [aislopfixer]({url}) {version}. Lower is better; this is not a gate.",
                  "tr": "[aislopfixer]({url}) {version} ile çevrimdışı ölçüldü. Düşük olan iyidir; bu bir kapı değildir."},
    "md.unchanged": {"en": "unchanged", "tr": "değişmedi"},
    "brief.title": {"en": "Design brief: {name}", "tr": "Tasarım brifi: {name}"},
    "brief.intro": {"en": "This brief comes from a measurement, not a taste. The project scores **{score}/100** on the template scale ({grade}): decisions {decisions}/100, repetition {repetition}/100. Every item below has a measured number and a place in the source. Work top to bottom; each item states roughly how many points it is worth.",
                    "tr": "Bu brif bir zevkten değil, bir ölçümden geliyor. Proje şablon ölçeğinde **{score}/100** ({grade}): karar {decisions}/100, tekrar {repetition}/100. Aşağıdaki her maddenin ölçülmüş bir sayısı ve kaynakta bir yeri var. Yukarıdan aşağı çalış; her madde yaklaşık kaç puan değerinde olduğunu söylüyor."},
    "brief.auto": {"en": "What `aislopfixer fix` does by itself", "tr": "`aislopfixer fix` komutunun kendi yaptıkları"},
    "brief.auto.note": {"en": "Run it first, review the diff, then do the rest by hand. It only rewrites class lists; it never adds, removes or moves an element.",
                        "tr": "Önce bunu çalıştır, diff'i incele, gerisini elle yap. Yalnızca sınıf listelerini yeniden yazar; hiçbir elemanı eklemez, silmez, taşımaz."},
    "brief.manual": {"en": "What needs a person (or an agent)", "tr": "Bir insan (ya da ajan) gerektirenler"},
    "brief.never": {"en": "What the tool will never do", "tr": "Aracın asla yapmayacağı"},
    "brief.measured": {"en": "Measured", "tr": "Ölçülen"},
    "brief.where": {"en": "Where", "tr": "Nerede"},
    "brief.do": {"en": "Do", "tr": "Yap"},
    "brief.system": {"en": "The system to build on", "tr": "Üzerine kurulacak sistem"},
    "brief.system.note": {"en": "Derived for this project and reproducible. Use these names; do not reach back for the framework's stock palette, size ramp or radius.",
                          "tr": "Bu proje için türetildi ve yeniden üretilebilir. Bu isimleri kullan; framework'ün hazır paletine, boyut rampasına ya da yarıçapına geri dönme."},
    "brief.rules": {"en": "Rules", "tr": "Kurallar"},
    "brief.rule.1": {"en": "Name colours by role (paper, ink, accent, rule), never by shade.",
                     "tr": "Renkleri tonla değil rolle adlandır (paper, ink, accent, rule)."},
    "brief.rule.2": {"en": "Give each band the rhythm of what it is: hero and statements open, dense lists close.",
                     "tr": "Her banda ne olduğuna göre ritim ver: hero ve beyanlar açık, yoğun listeler sıkı."},
    "brief.rule.3": {"en": "Break the column at least once per page, and never twice in a row.",
                     "tr": "Sütunu her sayfada en az bir kez kır, ama asla arka arkaya iki kez değil."},
    "brief.rule.4": {"en": "Do not reuse one card shape for features, prices and quotes.",
                     "tr": "Özellikler, fiyatlar ve alıntılar için aynı kart biçimini tekrar kullanma."},
    "brief.rule.5": {"en": "Write headings that could only be about this product.",
                     "tr": "Yalnızca bu ürün hakkında olabilecek başlıklar yaz."},
    "brief.clean": {"en": "Nothing to brief: the measurement found no template pattern worth fixing.",
                    "tr": "Brif gerekmiyor: ölçüm düzeltmeye değer bir şablon kalıbı bulmadı."},
    "badge.label": {"en": "design slop", "tr": "tasarım kalıbı"},
    "badge.written": {"en": "Badge written to {path}. Markdown:", "tr": "Rozet {path} dosyasına yazıldı. Markdown:"},
    "tui.scanning": {"en": "Reading {path}", "tr": "{path} okunuyor"},
    "tui.failed": {"en": "The scan failed: {error}", "tr": "Tarama başarısız: {error}"},
    "tui.retry": {"en": "retry", "tr": "tekrar dene"},
    "tui.quit": {"en": "quit", "tr": "çık"},
    "tui.fix": {"en": "rewrite", "tr": "dönüştür"},
    "tui.brief": {"en": "brief", "tr": "brif"},
    "tui.lang": {"en": "türkçe", "tr": "english"},
    "tui.rescan": {"en": "rescan", "tr": "yeniden tara"},
    "tui.back": {"en": "back", "tr": "geri"},
    "tui.apply": {"en": "apply", "tr": "uygula"},
    "tui.diff": {"en": "write diff", "tr": "diff yaz"},
    "tui.undo": {"en": "undo", "tr": "geri al"},
    "tui.next": {"en": "next archetype", "tr": "sonraki arketip"},
    "tui.prev": {"en": "previous", "tr": "önceki"},
    "tui.axes": {"en": "axes", "tr": "eksenler"},
    "tui.findings": {"en": "Findings", "tr": "Bulgular"},
    "tui.no_findings": {"en": "No findings: nothing here reads as a template.", "tr": "Bulgu yok: burada şablon gibi okunan bir şey yok."},
    "tui.evidence": {"en": "Where", "tr": "Nerede"},
    "tui.prescription": {"en": "Do", "tr": "Yap"},
    "tui.fixable": {"en": "⚡ the rewrite closes this", "tr": "⚡ dönüşüm bunu kapatır"},
    "tui.brief.saved": {"en": "Brief saved to {path}", "tr": "Brif {path} dosyasına kaydedildi"},
    "tui.measuring": {"en": "measuring the result…", "tr": "sonuç ölçülüyor…"},
    "tui.plan": {"en": "Plan", "tr": "Plan"},
    "tui.after": {"en": "after", "tr": "sonra"},
    "tui.before": {"en": "now", "tr": "şimdi"},
    "tui.armed": {"en": "Press a again to write {edits} edits to {files} files.", "tr": "{files} dosyaya {edits} düzenleme yazmak için a'ya tekrar bas."},
    "tui.disarmed": {"en": "Not recommended: {why} Press a twice to write anyway.", "tr": "Önerilmez: {why} Yine de yazmak için a'ya iki kez bas."},
    "tui.written": {"en": "Wrote {files} files: {before} → {after}. Press u to undo.", "tr": "{files} dosya yazıldı: {before} → {after}. Geri almak için u."},
    "tui.diff.saved": {"en": "Patch saved to {path}; nothing else was touched.", "tr": "Yama {path} dosyasına kaydedildi; başka hiçbir şeye dokunulmadı."},
    "tui.undone": {"en": "Restored {n} files.", "tr": "{n} dosya geri yüklendi."},
    "tui.nothing_to_undo": {"en": "Nothing to undo.", "tr": "Geri alınacak bir şey yok."},
    "tui.unmeasured": {"en": "Nothing to measure here.", "tr": "Burada ölçülecek bir şey yok."},
    "tui.swatches": {"en": "palette", "tr": "palet"},
    "undo.done": {"en": "Restored {n} files from the last apply.", "tr": "Son uygulamadan {n} dosya geri yüklendi."},
    "undo.none": {"en": "Nothing to undo here.", "tr": "Burada geri alınacak bir şey yok."},
}

# --------------------------------------------------------------- findings
# title / detail / fix. Details are formatted with the finding's params.
FINDINGS: dict[str, dict[str, dict[str, str]]] = {
    "type.no_decisions": {
        "title": {"en": "Typography: almost no decisions", "tr": "Tipografi: karar yok denecek kadar az"},
        "detail": {"en": "{entries} distinct type values, {defaults}% of uses straight from the framework scale. Weighted decisions {weight} against {goal} expected for a vocabulary this size. Most used: {top}.",
                   "tr": "{entries} farklı tipografi değeri, kullanımların %{defaults}'i doğrudan framework ölçeğinden. Bu büyüklükte bir sözlük için beklenen {goal}, ağırlıklı karar {weight}. En sık: {top}."},
        "fix": {"en": "Define your own type scale: pick a ratio (1.2, 1.25, 1.333), derive display / title / body / meta from it, and give display sizes negative tracking and tight leading.",
                "tr": "Kendi tip ölçeğini tanımla: bir oran seç (1.2, 1.25, 1.333), display / başlık / gövde / meta rollerini ondan türet, display boyutlarına negatif tracking ve sıkı leading ver."},
    },
    "color.no_decisions": {
        "title": {"en": "Color: almost no decisions", "tr": "Renk: karar yok denecek kadar az"},
        "detail": {"en": "{entries} distinct color values, {defaults}% of uses from the shipped palette. Weighted decisions {weight} against {goal} expected. Most used: {top}.",
                   "tr": "{entries} farklı renk değeri, kullanımların %{defaults}'i hazır paletten. Beklenen {goal}, ağırlıklı karar {weight}. En sık: {top}."},
        "fix": {"en": "Name roles instead of shades (paper / ink / ink-muted / accent / rule), tint the neutral ramp toward your hue, and call colors by role.",
                "tr": "Shade yerine rol isimlendir (paper / ink / ink-muted / accent / rule), nötr rampayı kendi tonuna kaydır, renkleri rolle çağır."},
    },
    "space.no_decisions": {
        "title": {"en": "Spacing: almost no decisions", "tr": "Boşluk: karar yok denecek kadar az"},
        "detail": {"en": "{entries} distinct spacing values, {defaults}% from the stock scale, and the bands do not form a rhythm. Most used: {top}.",
                   "tr": "{entries} farklı boşluk değeri, %{defaults}'i hazır ölçekten, ve bantlar bir ritim kurmuyor. En sık: {top}."},
        "fix": {"en": "Build rhythm by role: a hero that breathes, dense bands that do not, at least three band paddings and two container widths.",
                "tr": "Ritmi role göre kur: geniş bir hero, sıkı yoğun bantlar; en az üç bant boşluğu ve iki container genişliği."},
    },
    "layout.no_decisions": {
        "title": {"en": "Layout: almost no decisions", "tr": "Yerleşim: karar yok denecek kadar az"},
        "detail": {"en": "{entries} distinct layout values, {defaults}% stock, and no structural choices to speak of. Most used: {top}.",
                   "tr": "{entries} farklı yerleşim değeri, %{defaults}'i hazır, kayda değer yapısal karar yok. En sık: {top}."},
        "fix": {"en": "Do not put every band in the same centred container: add an asymmetric split (7/5), one full-bleed band, and left-aligned section heads.",
                "tr": "Her bandı aynı ortalanmış container'a koyma: asimetrik bir bölünme (7/5), bir tam genişlik bant ve sola hizalı başlıklar ekle."},
    },
    "shape.no_decisions": {
        "title": {"en": "Shape: almost no decisions", "tr": "Biçim: karar yok denecek kadar az"},
        "detail": {"en": "{entries} distinct radius/border values, {defaults}% stock. Most used: {top}.",
                   "tr": "{entries} farklı köşe/kenarlık değeri, %{defaults}'i hazır. En sık: {top}."},
        "fix": {"en": "Choose a shape language: one container radius, one control radius, one sharp edge — and borders only where separation is needed.",
                "tr": "Bir biçim dili seç: bir container yarıçapı, bir kontrol yarıçapı, bir keskin kenar — kenarlık yalnızca ayrım gereken yerde."},
    },
    "material.no_decisions": {
        "title": {"en": "Material: almost no decisions", "tr": "Malzeme: karar yok denecek kadar az"},
        "detail": {"en": "{entries} distinct depth values, {defaults}% stock. Most used: {top}.",
                   "tr": "{entries} farklı derinlik değeri, %{defaults}'i hazır. En sık: {top}."},
        "fix": {"en": "Define elevation levels (surface / raised / floating) and do not raise every card. Use depth to separate, not to decorate.",
                "tr": "Yükseklik katmanları tanımla (yüzey / kalkık / yüzen), her kartı kaldırma. Derinliği ayırmak için kullan, süslemek için değil."},
    },
    "motion.no_decisions": {
        "title": {"en": "Motion: almost no decisions", "tr": "Hareket: karar yok denecek kadar az"},
        "detail": {"en": "{entries} distinct motion values, {defaults}% stock. Most used: {top}.",
                   "tr": "{entries} farklı hareket değeri, %{defaults}'i hazır. En sık: {top}."},
        "fix": {"en": "Motion by role: colour changes fast, layout changes slower, one easing curve of your own, and a prefers-reduced-motion answer.",
                "tr": "Role göre hareket: renk geçişleri hızlı, düzen geçişleri yavaş, kendi easing eğrin ve prefers-reduced-motion karşılığı."},
    },
    "space.uniform_rhythm": {
        "title": {"en": "One vertical rhythm on every band", "tr": "Her bantta aynı dikey ritim"},
        "detail": {"en": "{count} of {total} bands use the same vertical padding ({value}); {distinct} distinct values in all. A page that breathes the same everywhere has no emphasis.",
                   "tr": "{total} bandın {count}'i aynı dikey boşluğu ({value}) kullanıyor; toplam {distinct} farklı değer. Her yerde aynı nefes alan sayfanın vurgusu yoktur."},
        "fix": {"en": "Give bands rhythm by role: open (hero) generous, dense (lists, logos) tight, closing short. Three values at least.",
                "tr": "Bantlara role göre ritim ver: açılış (hero) geniş, yoğun (liste, logo) sıkı, kapanış kısa. En az üç değer."},
    },
    "space.single_container": {
        "title": {"en": "One container width for everything", "tr": "Her şey için tek container genişliği"},
        "detail": {"en": "{count} containers, all {value}. Prose, grids and heroes share one measure.",
                   "tr": "{count} container, hepsi {value}. Metin, grid ve hero aynı ölçüyü paylaşıyor."},
        "fix": {"en": "Use at least two measures: a reading width for prose (~65ch) and a wide one for grids and media.",
                "tr": "En az iki ölçü kullan: metin için okuma genişliği (~65ch), grid ve medya için geniş bir tane."},
    },
    "space.shared_band_wrapper": {
        "title": {"en": "One wrapper styles every band", "tr": "Tek bir sarmalayıcı her bandı biçimliyor"},
        "detail": {"en": "One authored band element renders {count} different roles ({roles}). A rhythm fix there lands once and every band gets the same value — the rewrite cannot vary it without changing the component's API.",
                   "tr": "Tek bir bant elemanı {count} farklı rolü render ediyor ({roles}). Oradaki ritim düzeltmesi bir kez uygulanır ve her bant aynı değeri alır — dönüşüm bunu bileşenin API'sini değiştirmeden çeşitlendiremez."},
        "fix": {"en": "Give the wrapper a `rhythm` (or `tone`) prop and pass a different value per role, or let each band set its own padding.",
                "tr": "Sarmalayıcıya bir `rhythm` (ya da `tone`) prop'u ekle ve her role farklı değer geçir, ya da her bant kendi boşluğunu versin."},
    },
    "layout.symmetric_grids": {
        "title": {"en": "Every grid is a row of equal cards", "tr": "Her grid eşit kartlardan bir sıra"},
        "detail": {"en": "{count} of {total} grids are {columns} equal columns with no spans. Symmetry everywhere means nothing is more important than anything else.",
                   "tr": "{total} gridin {count}'i {columns} eşit sütun, hiç span yok. Her yerde simetri, hiçbir şeyin diğerinden önemli olmadığı demektir."},
        "fix": {"en": "Break at least one grid: a 12-column split with 7/5 or 8/4 spans, a featured item that spans two, or a list instead of cards.",
                "tr": "En az bir gridi kır: 7/5 ya da 8/4 span'li 12 sütunlu bölünme, iki hücre kaplayan öne çıkan bir öğe, ya da kart yerine liste."},
    },
    "layout.center_monoculture": {
        "title": {"en": "Every heading is centred", "tr": "Her başlık ortalanmış"},
        "detail": {"en": "{count} of {total} section headings are centred. Centred is the default reading of a generated page.",
                   "tr": "{total} bölüm başlığının {count}'i ortalanmış. Ortalamak, üretilmiş sayfanın varsayılan duruşudur."},
        "fix": {"en": "Left-align section heads and keep centring for the one moment that deserves it (a closing statement, say).",
                "tr": "Bölüm başlıklarını sola hizala, ortalamayı bunu hak eden tek ana bırak (örneğin kapanış cümlesi)."},
    },
    "layout.no_break": {
        "title": {"en": "Nothing ever leaves the column", "tr": "Hiçbir şey kolondan çıkmıyor"},
        "detail": {"en": "None of {total} bands breaks the container or uses an asymmetric grid. Every band is the same box at the same width.",
                   "tr": "{total} bandın hiçbiri container'ı kırmıyor ya da asimetrik grid kullanmıyor. Her bant aynı genişlikte aynı kutu."},
        "fix": {"en": "Let one band run full-bleed (an image, a statement, a colour field) and give another an asymmetric split.",
                "tr": "Bir bandı tam genişliğe taşı (görsel, söz, renk alanı) ve bir diğerine asimetrik bölünme ver."},
    },
    "repeat.block_shape": {
        "title": {"en": "The same block plays every part", "tr": "Aynı blok her rolü oynuyor"},
        "detail": {"en": "One block shape appears {count} times across {role_count} different roles ({roles}). A feature, a price and a quote are different things and should not look identical.",
                   "tr": "Tek bir blok biçimi {role_count} farklı rolde ({roles}) {count} kez görünüyor. Bir özellik, bir fiyat ve bir alıntı farklı şeylerdir ve aynı görünmemeli."},
        "fix": {"en": "Give each role its own form: features as a list or split, quotes as large type, prices as a table.",
                "tr": "Her role kendi biçimini ver: özellikler liste ya da bölünme, alıntılar büyük tipografi, fiyatlar tablo."},
    },
    "repeat.canonical_order": {
        "title": {"en": "The canonical landing-page sequence", "tr": "Kanonik landing sırası"},
        "detail": {"en": "{page} runs {count} bands of the template sequence in order: {run}.",
                   "tr": "{page} şablon dizisinin {count} bandını sırayla çalıştırıyor: {run}."},
        "fix": {"en": "Cut what the page does not need and lead with what is specific to you: the work, the product, a number — not the generic hero → features → testimonials chain.",
                "tr": "Sayfanın ihtiyaç duymadığını kes ve sana özgü olanla başla: iş, ürün, bir sayı — genel hero → özellikler → yorumlar zinciri değil."},
    },
    "repeat.page_skeleton": {
        "title": {"en": "Pages share one skeleton", "tr": "Sayfalar tek bir iskeleti paylaşıyor"},
        "detail": {"en": "{a} and {b} are {ratio}% the same sequence of bands ({pairs} similar pairs).",
                   "tr": "{a} ve {b} bant dizisi olarak %{ratio} aynı ({pairs} benzer çift)."},
        "fix": {"en": "Let each page's content decide its structure: a pricing page is a table, an about page is prose.",
                "tr": "Her sayfanın yapısını içeriği belirlesin: fiyat sayfası bir tablodur, hakkında sayfası metindir."},
    },
    "color.stock_palette": {
        "title": {"en": "The shipped palette, untouched", "tr": "Hazır palet, el değmemiş"},
        "detail": {"en": "{share}% of {total} colour uses are stock framework shades ({families}).",
                   "tr": "{total} renk kullanımının %{share}'i framework'ün hazır tonları ({families})."},
        "fix": {"en": "Derive a palette from one hue of your own: a tinted neutral ramp plus an accent, exposed as role tokens.",
                "tr": "Kendine ait bir tondan palet türet: tonlanmış bir nötr rampa artı bir aksan, rol token'ları olarak."},
    },
    "color.default_accent": {
        "title": {"en": "The accent every model reaches for", "tr": "Her modelin uzandığı aksan"},
        "detail": {"en": "{family} carries {share}% of the chromatic colour ({count} uses). Blue-to-violet is the most recognisable tell of a generated page.",
                   "tr": "Kromatik rengin %{share}'ini {family} taşıyor ({count} kullanım). Maviden mora aksan, üretilmiş sayfanın en tanınır işaretidir."},
        "fix": {"en": "Pick an accent that belongs to the subject — and use it sparingly, for action only.",
                "tr": "Konuya ait bir aksan seç ve onu tutumlu, yalnızca eylem için kullan."},
    },
    "color.low_contrast": {
        "title": {"en": "Text below readable contrast", "tr": "Okunabilir kontrastın altında metin"},
        "detail": {"en": "{count} text elements fall below WCAG AA against their declared background (worst {worst}:1). Only pairs whose colours are known exactly are checked.",
                   "tr": "{count} metin elemanı tanımlı arka planına karşı WCAG AA'nın altında (en kötü {worst}:1). Yalnızca renkleri kesin bilinen çiftler kontrol edildi."},
        "fix": {"en": "Use a muted-ink token that clears 4.5:1 on every surface it sits on.",
                "tr": "Durduğu her yüzeyde 4.5:1'i geçen bir muted-ink token'ı kullan."},
    },
    "color.partial_dark": {
        "title": {"en": "Dark mode, half finished", "tr": "Karanlık mod yarıda kalmış"},
        "detail": {"en": "Only {covered} of {total} coloured elements have a dark: counterpart; {missing} stay light in dark mode.",
                   "tr": "Renk taşıyan {total} elemanın yalnızca {covered}'inde dark: karşılığı var; {missing} tanesi karanlık modda açık kalıyor."},
        "fix": {"en": "Define colour per role, once for both modes (paper / ink / rule tokens), instead of adding dark: element by element.",
                "tr": "Rengi eleman başına değil rol başına, iki mod için bir kez tanımla (paper / ink / rule token'ları)."},
    },
    "color.partial_focus": {
        "title": {"en": "Focus styling only on some controls", "tr": "Odak hâli yalnızca bazı kontrollerde"},
        "detail": {"en": "{covered} of {total} interactive elements have a visible focus state; {stripped} remove the browser ring with outline-none and put nothing back.",
                   "tr": "{total} etkileşimli elemanın {covered}'inde görünür odak hâli var; {stripped} tanesi tarayıcı halkasını outline-none ile kaldırıp yerine bir şey koymuyor."},
        "fix": {"en": "Write one focus recipe (focus-visible:ring-2 focus-visible:ring-offset-2) and apply it to every control.",
                "tr": "Tek bir odak reçetesi yaz (focus-visible:ring-2 focus-visible:ring-offset-2) ve her kontrole uygula."},
    },
    "type.untuned_display": {
        "title": {"en": "Display type straight off the ramp", "tr": "Display tipografi doğrudan rampadan"},
        "detail": {"en": "{count} of {total} display headings use a stock size with stock tracking and leading — set at the size the framework chose, untouched.",
                   "tr": "{total} display başlığın {count}'i hazır boyut, hazır tracking ve leading kullanıyor — framework'ün seçtiği boyutta, dokunulmamış."},
        "fix": {"en": "Size display type on your own scale and tune it: negative tracking (≈ -0.02em) and tight leading (≈ 1.05).",
                "tr": "Display tipografiyi kendi ölçeğinde boyutlandır ve ayarla: negatif tracking (≈ -0.02em), sıkı leading (≈ 1.05)."},
    },
    "shape.mono_radius": {
        "title": {"en": "One radius on everything", "tr": "Her şeyde tek köşe yarıçapı"},
        "detail": {"en": "rounded-{value} covers {share}% of {count} rounded elements.",
                   "tr": "rounded-{value}, {count} yuvarlatılmış elemanın %{share}'ini kaplıyor."},
        "fix": {"en": "Separate container and control radii, and leave something square.",
                "tr": "Container ve kontrol yarıçaplarını ayır, bir şeyi de köşeli bırak."},
    },
    "material.mono_shadow": {
        "title": {"en": "One shadow on everything", "tr": "Her şeyde tek gölge"},
        "detail": {"en": "shadow-{value} covers {share}% of {count} shadows.",
                   "tr": "shadow-{value}, {count} gölgenin %{share}'ini kaplıyor."},
        "fix": {"en": "Use elevation levels, and let most surfaces sit flat.", "tr": "Yükseklik katmanları kullan, yüzeylerin çoğu düz dursun."},
    },
    "motion.stock_transition": {
        "title": {"en": "transition-all everywhere", "tr": "Her yerde transition-all"},
        "detail": {"en": "{count} of {total} transitions animate every property, mostly at {duration}ms.",
                   "tr": "{total} geçişin {count}'i her özelliği animasyonla değiştiriyor, çoğunlukla {duration}ms."},
        "fix": {"en": "Transition only what changes (colors, opacity, transform), fast for colour, with your own easing.",
                "tr": "Yalnızca değişeni (renk, opaklık, transform) geçir; renk için hızlı, kendi easing eğrinle."},
    },
    "copy.stock_headings": {
        "title": {"en": "Headings every landing page writes", "tr": "Her landing sayfasının yazdığı başlıklar"},
        "detail": {"en": "{count} stock phrases, e.g. {examples}.", "tr": "{count} hazır kalıp, örn. {examples}."},
        "fix": {"en": "Say what is specific: the number, the customer, the thing only you do.",
                "tr": "Özgül olanı söyle: sayıyı, müşteriyi, yalnızca senin yaptığın şeyi."},
    },
    "copy.triplet_tagline": {
        "title": {"en": "The three-beat tagline", "tr": "Üç vuruşlu slogan"},
        "detail": {"en": "“{example}” — three short sentences in a row is a generated hero's signature.",
                   "tr": "“{example}” — art arda üç kısa cümle, üretilmiş bir hero'nun imzası."},
        "fix": {"en": "Write one sentence that could only be about you.", "tr": "Yalnızca senin hakkında olabilecek tek bir cümle yaz."},
    },
    "copy.uniform_length": {
        "title": {"en": "Every card says the same amount", "tr": "Her kart aynı miktarda konuşuyor"},
        "detail": {"en": "{count} of {total} card groups have copy of near-identical length. Real content is uneven.",
                   "tr": "{total} kart grubunun {count}'inde metin uzunlukları neredeyse aynı. Gerçek içerik düzensizdir."},
        "fix": {"en": "Write each item to its own length; cut the ones that have nothing to say.",
                "tr": "Her öğeyi kendi uzunluğunda yaz; söyleyecek şeyi olmayanları çıkar."},
    },
}


def finding_text(fid: str, part: str, params: dict | None = None) -> str:
    entry = FINDINGS.get(fid, {}).get(part)
    if entry is None:
        return fid if part == "title" else ""
    text = entry.get(_lang) or entry["en"]
    try:
        return text.format(**(params or {}))
    except (KeyError, IndexError, ValueError):
        return text


def axis_label(axis) -> str:
    return t(f"axis.{getattr(axis, 'value', axis)}")
