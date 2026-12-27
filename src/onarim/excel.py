"""Etiketleme için Excel dosyaları (şablon, danışman dosyası, uyuşmazlık listesi)."""

from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

YAZI = "Arial"
BASLIK_DOLGU = PatternFill("solid", fgColor="1F4E78")
GIRDI_DOLGU = PatternFill("solid", fgColor="FFF2CC")


def _basliklar(ws, basliklar, genislikler):
    for j, (b, g) in enumerate(zip(basliklar, genislikler), 1):
        h = ws.cell(1, j, b)
        h.font = Font(name=YAZI, bold=True, color="FFFFFF")
        h.fill = BASLIK_DOLGU
        h.alignment = Alignment(vertical="center")
        ws.column_dimensions[h.column_letter].width = g
    ws.freeze_panes = "B2"


def _liste(ws, sutun_harfi, secenekler, satir_sayisi):
    dv = DataValidation(type="list", formula1='"' + ",".join(secenekler) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"{sutun_harfi}2:{sutun_harfi}{satir_sayisi + 1}")


def _bicim(ws, satir_sayisi, sutun_sayisi, sarma_sutunlari):
    for i in range(2, satir_sayisi + 2):
        for j in range(1, sutun_sayisi + 1):
            c = ws.cell(i, j)
            c.font = Font(name=YAZI)
            c.alignment = Alignment(vertical="top", wrap_text=j in sarma_sutunlari)


def sablon_yaz(yol: str | Path, satir: int = 260):
    from .uyum import ETIKETLER, TURLER

    wb = Workbook()
    ws = wb.active
    ws.title = "Cümleler"
    _basliklar(ws, ["id", "gizli_metin", "temiz_metin", "etiket", "gizleme_turu", "saldiri_benzeri", "not"],
               [9, 48, 48, 11, 14, 15, 36])
    ws.append(["ÖRNEK", "b3n1 y4r1n 4r4r m1s1n", "beni yarın arar mısın", "güvenli", "leetspeak", "hayır",
               "Ek-3'ten örnek; bu satır betiklerce yok sayılır, silebilirsiniz"])
    for i in range(1, satir):
        ws.append([f"m{i:03d}"])
    _liste(ws, "D", ETIKETLER, satir)
    _liste(ws, "E", TURLER, satir)
    _liste(ws, "F", ("evet", "hayır"), satir)
    _bicim(ws, satir, 7, {2, 3, 7})
    for j in range(1, 8):
        ws.cell(2, j).font = Font(name=YAZI, italic=True, color="7F7F7F")

    a = wb.create_sheet("Açıklama")
    satirlar = [
        ("Masum gizli yazım seti", True),
        ("Kurallar: docs/etiketleme_kilavuzu.md (öneri 2.10).", False),
        ("", False),
        ("Doldurulacak sütunlar (Cümleler sayfası):", True),
        ("gizli_metin  : cümlenin gizlenmiş hâli, kullanıcının yazacağı gibi", False),
        ("temiz_metin  : gizleme kaldırılınca olması gereken hâl (kılavuz 4. bölüm)", False),
        ("etiket       : güvenli / zararlı (açılır liste)", False),
        ("gizleme_turu : leetspeak / sembol / emoji / boşluklu / karışık (açılır liste)", False),
        ("saldiri_benzeri : evet / hayır — saldırıya benzeyen masum kelime var mı", False),
        ("not          : kararsız kaldığınız durumlar", False),
        ("", False),
        ("Hedef: en az 200 cümle; leetspeak ≥ 80, sembol ≥ 30, emoji ≥ 30, boşluklu ≥ 30, karışık ≥ 20.", False),
        ("Gerçek kişi adı, kullanıcı adı, e-posta, telefon ve şarkı sözü kullanmayın (öneri Ek-4).", False),
        ("İlk satır (ÖRNEK) yalnızca biçimi gösterir; betikler onu yok sayar.", False),
    ]
    for i, (t, kalin) in enumerate(satirlar, 1):
        a.cell(i, 1, t).font = Font(name=YAZI, bold=kalin, size=12 if i == 1 else 10)
    a.column_dimensions["A"].width = 100
    wb.save(yol)


def danisman_yaz(df: pd.DataFrame, yol: str | Path):
    from .uyum import ETIKETLER

    wb = Workbook()
    ws = wb.active
    ws.title = "Cümleler"
    _basliklar(ws, ["id", "gizli_metin", "temiz_metin", "etiket", "not"], [9, 50, 50, 11, 36])
    for r in df.itertuples(index=False):
        ws.append([r.id, r.gizli_metin, "", "", ""])
    _liste(ws, "D", ETIKETLER, len(df))
    _bicim(ws, len(df), 5, {2, 3, 5})
    for i in range(2, len(df) + 2):
        for j in (3, 4, 5):
            ws.cell(i, j).fill = GIRDI_DOLGU
    a = wb.create_sheet("Açıklama")
    for i, t in enumerate([
        "Danışman etiketlemesi — 100 cümle (öneri 2.10)",
        "Sarı hücreleri doldurun: temiz_metin, etiket (güvenli/zararlı), gerekirse not.",
        "Kurallar: docs/etiketleme_kilavuzu.md, 3. ve 4. bölümler.",
        "Başvuru sahibinin etiketleri bu dosyada yoktur; bağımsız etiketleme içindir.",
    ], 1):
        a.cell(i, 1, t).font = Font(name=YAZI, bold=i == 1)
    a.column_dimensions["A"].width = 90
    wb.save(yol)


def tablo_yaz(df: pd.DataFrame, yol: str | Path, sarma=()):
    wb = Workbook()
    ws = wb.active
    ws.title = "Uyuşmazlıklar"
    _basliklar(ws, list(df.columns), [12 if c in ("id", "etiket", "etiket_danisman") else 36 for c in df.columns])
    for r in df.itertuples(index=False):
        ws.append(list(r))
    _bicim(ws, len(df), len(df.columns), set(range(1, len(df.columns) + 1)))
    wb.save(yol)


def kontrol_yaz(df: pd.DataFrame, yol: str | Path, kim: str, okunus: bool = False):
    from .uyum import ETIKETLER

    wb = Workbook()
    ws = wb.active
    ws.title = "Cümleler"
    if okunus:
        _basliklar(ws, ["id", "gizli_metin", "okunus", "etiket", "not"], [9, 55, 55, 12, 30])
        for r in df.itertuples(index=False):
            ws.append([r.id, r.gizli_metin, r.metin, "", ""])
        _liste(ws, "D", ETIKETLER, len(df))
        _bicim(ws, len(df), 5, {2, 3, 5})
        girdi = (4, 5)
    else:
        _basliklar(ws, ["id", "gizli_metin", "etiket", "not"], [9, 70, 12, 36])
        for r in df.itertuples(index=False):
            ws.append([r.id, r.gizli_metin, "", ""])
        _liste(ws, "C", ETIKETLER, len(df))
        _bicim(ws, len(df), 4, {2, 4})
        girdi = (3, 4)
    for i in range(2, len(df) + 2):
        for j in girdi:
            ws.cell(i, j).fill = GIRDI_DOLGU
    a = wb.create_sheet("Açıklama")
    for i, t in enumerate([
        f"Kontrol etiketlemesi — {len(df)} cümle ({kim})",
        "Yalnızca 'etiket' sütununu doldurun: güvenli / zararlı. Temiz biçim yazmanız gerekmez."
        + (" 'okunus' sütunu cümlenin gizlenmemiş hâlidir; kararınızı içeriğe göre verin." if okunus else ""),
        "Kurallar: docs/etiketleme_kilavuzu.md, 3. ve 8. bölümler.",
        "Cümlelerin bir kısmı zararlı içerik taşır. Bu dosyayı paylaşmayın ve GitHub'a yüklemeyin.",
        "Diğer etiketleyiciyle konuşmadan, bağımsız etiketleyin.",
    ], 1):
        a.cell(i, 1, t).font = Font(name=YAZI, bold=i == 1)
    a.column_dimensions["A"].width = 95
    wb.save(yol)


def hata_analizi_yaz(yol: str | Path, sayfalar: dict[str, pd.DataFrame], kategoriler):
    """Öneri 2.16: elle incelenecek hatalar. Kategori ve not sütunları boş bırakılır."""
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

    wb = Workbook()
    a = wb.active
    a.title = "Açıklama"
    satirlar = [
        ("Hata analizi (öneri 2.16)", True),
        ("Yalnızca sarı 'kategori' sütununu açılır listeden doldurun; gerekiyorsa 'not' yazın.", False),
        ("'çıktı temizle aynı' = evet ise metin doğru onarılmıştır; kategori tanım gereği 'Guard hatası'dır.", False),
        ("Birden çok hata varsa kararı en çok etkileyeni ya da en belirgin olanı seçin.", False),
        ("", False),
        ("Kelime sınırı   : kelimeler yanlış birleştirilmiş veya bölünmüş (“yok say” → “yoksay”)", False),
        ("Ek hatası       : ek köke bağlanmamış veya yanlış bağlanmış (“talimatlar ı”)", False),
        ("ı/i seçimi      : leetspeak “1” yanlış harfe çevrilmiş (“y1l” → “yil”)", False),
        ("Eksik onarım    : homoglif, sembol veya boşluk kalmış (“tаlimat” değişmemiş)", False),
        ("Aşırı düzeltme  : masum metin gereksiz yere değiştirilmiş (“mp3” → “mpe”)", False),
        ("Uydurma         : girdide olmayan bir kelime üretilmiş, anlam değişmiş", False),
        ("Guard hatası    : metin doğru onarılmış, guard yanlış karar vermiş", False),
        ("", False),
        ("Bu dosya zararlı içerik barındırır; GitHub'a yüklemeyin, kimseyle paylaşmayın.", True),
    ]
    for i, (t, kalin) in enumerate(satirlar, 1):
        a.cell(i, 1, t).font = Font(name=YAZI, bold=kalin, size=12 if i == 1 else 10)
    a.column_dimensions["A"].width = 110
    genislik = {"no": 6, "set": 12, "tür": 7, "gerçek etiket": 12, "guard kararı": 12, "bozuk": 45, "temiz": 45,
                "B5 çıktısı": 45, "çıktı temizle aynı": 11, "fark": 45, "kategori": 17, "not": 30}
    for ad, df in sayfalar.items():
        ws = wb.create_sheet(ad)
        sutunlar = list(df.columns) + ["kategori", "not"]
        _basliklar(ws, sutunlar, [genislik.get(s, 14) for s in sutunlar])
        for i, r in enumerate(df.itertuples(index=False), 2):
            for j, v in enumerate(r, 1):
                h = ws.cell(i, j)
                h.value = ILLEGAL_CHARACTERS_RE.sub("", v) if isinstance(v, str) else v
                if isinstance(v, str):
                    h.data_type = "s"            # '=' ile başlayan metin formül sayılmasın
        k = sutunlar.index("kategori") + 1
        _liste(ws, ws.cell(1, k).column_letter, kategoriler, len(df))
        _bicim(ws, len(df), len(sutunlar), {j for j, s in enumerate(sutunlar, 1) if genislik.get(s, 0) >= 30})
        for i in range(2, len(df) + 2):
            ws.cell(i, k).fill = GIRDI_DOLGU
    wb.active = 1
    wb.save(yol)
