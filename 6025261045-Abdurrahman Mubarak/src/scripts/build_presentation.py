"""Generator presentasi PowerPoint (.pptx) + speaker notes 5 bagian untuk paper MAF-PPVO."""

from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.xmlchemy import OxmlElement

ROOT = Path(__file__).resolve().parent.parent
OUT_PPTX = ROOT / "draft-paper" / "presentasi_maf_ppvo.pptx"
ASSETS_DIR = Path(
    r"C:\Users\HP\.gemini\antigravity-cli\brain\a2423c17-6f42-466d-9631-d7b3e41e3c29\scratch\pptx_assets"
)

# Palet warna akademik bersih (16:9 widescreen)
BG_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
NAVY = RGBColor(0x0F, 0x29, 0x42)
NAVY_SOFT = RGBColor(0x1E, 0x3A, 0x5F)
BLUE = RGBColor(0x1D, 0x4E, 0xD8)
BLUE_BG = RGBColor(0xEF, 0xF6, 0xFF)
TEAL = RGBColor(0x0F, 0x76, 0x6E)
TEAL_BG = RGBColor(0xF0, 0xFD, 0xFA)
AMBER = RGBColor(0xB4, 0x53, 0x09)
AMBER_BG = RGBColor(0xFF, 0xFB, 0xEB)
RED = RGBColor(0xB9, 0x1C, 0x1C)
RED_BG = RGBColor(0xFE, 0xF2, 0xF2)
SLATE_BG = RGBColor(0xF1, 0xF5, 0xF9)
INK = RGBColor(0x0F, 0x17, 0x2A)
MUTED = RGBColor(0x47, 0x55, 0x69)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)

FONT_MAIN = "Segoe UI"
FONT_MATH = "Cambria Math"


def set_slide_bg(slide, color: RGBColor):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, title: str, badge: str = "", subtitle: str = "", is_backup: bool = False, footer_label: str = ""):
    set_slide_bg(slide, BG_LIGHT)
    # Bilah aksen atas tipis
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = AMBER if is_backup else NAVY
    bar.line.fill.background()

    # Garis pemisah header
    sep = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(1.05), Inches(12.23), Inches(0.02))
    sep.fill.solid()
    sep.fill.fore_color.rgb = BORDER
    sep.line.fill.background()

    # Judul utama slide
    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.18), Inches(10.5), Inches(0.55))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = title
    r.font.name = FONT_MAIN
    r.font.size = Pt(23)
    r.font.bold = True
    r.font.color.rgb = NAVY

    # Subjudul / pesan 1 baris
    if subtitle:
        stb = slide.shapes.add_textbox(Inches(0.55), Inches(0.68), Inches(10.8), Inches(0.34))
        stf = stb.text_frame
        stf.word_wrap = True
        stf.margin_left = stf.margin_right = stf.margin_top = stf.margin_bottom = 0
        sp = stf.paragraphs[0]
        sr = sp.add_run()
        sr.text = subtitle
        sr.font.name = FONT_MAIN
        sr.font.size = Pt(12.5)
        sr.font.color.rgb = MUTED

    # Badge kanan atas (utama atau BACKUP Bx)
    if badge:
        bw = Inches(1.85) if is_backup else Inches(2.2)
        bx = Inches(13.333 - 0.55) - bw
        pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, bx, Inches(0.24), bw, Inches(0.36))
        pill.fill.solid()
        pill.fill.fore_color.rgb = AMBER if is_backup else BLUE_BG
        pill.line.color.rgb = AMBER if is_backup else BLUE
        pill.line.width = Pt(1.0)
        ptf = pill.text_frame
        ptf.word_wrap = False
        ptf.vertical_anchor = MSO_ANCHOR.MIDDLE
        pp = ptf.paragraphs[0]
        pp.alignment = PP_ALIGN.CENTER
        pr = pp.add_run()
        pr.text = badge
        pr.font.name = FONT_MAIN
        pr.font.size = Pt(11)
        pr.font.bold = True
        pr.font.color.rgb = WHITE if is_backup else BLUE

    # Footer halus
    ft = slide.shapes.add_textbox(Inches(0.55), Inches(7.12), Inches(9.5), Inches(0.26))
    ftf = ft.text_frame
    ftf.margin_left = ftf.margin_top = 0
    fp = ftf.paragraphs[0]
    fr = fp.add_run()
    fr.text = "Adaptasi Bobot & Optimasi Parameter Antar-Layer MAF-PPVO | Teknik Informatika ITS"
    fr.font.name = FONT_MAIN
    fr.font.size = Pt(9.5)
    fr.font.color.rgb = MUTED

    if footer_label:
        nb = slide.shapes.add_textbox(Inches(11.3), Inches(7.12), Inches(1.48), Inches(0.26))
        ntf = nb.text_frame
        ntf.margin_right = ntf.margin_top = 0
        np_ = ntf.paragraphs[0]
        np_.alignment = PP_ALIGN.RIGHT
        nr = np_.add_run()
        nr.text = footer_label
        nr.font.name = FONT_MAIN
        nr.font.size = Pt(9.5)
        nr.font.bold = True
        nr.font.color.rgb = NAVY


def add_card(
    slide,
    x,
    y,
    w,
    h,
    bg=WHITE,
    border_color=BORDER,
    border_w=1.0,
    rounded=True,
    title="",
    title_color=NAVY,
    title_size=14,
    body="",
    body_color=INK,
    body_size=12,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    card = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        try:
            card.adjustments[0] = 0.04
        except Exception:
            pass
    card.fill.solid()
    card.fill.fore_color.rgb = bg
    if border_color is None:
        card.line.fill.background()
    else:
        card.line.color.rgb = border_color
        card.line.width = Pt(border_w)

    tf = card.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.16)
    tf.margin_right = Inches(0.16)
    tf.margin_top = Inches(0.12)
    tf.margin_bottom = Inches(0.10)

    first = True
    if title:
        p = tf.paragraphs[0]
        p.alignment = align
        p.space_after = Pt(4)
        r = p.add_run()
        r.text = title
        r.font.name = FONT_MAIN
        r.font.size = Pt(title_size)
        r.font.bold = True
        r.font.color.rgb = title_color
        first = False

    if body:
        for line in body.split("\n"):
            p = tf.paragraphs[0] if first else tf.add_paragraph()
            first = False
            p.alignment = align
            p.space_after = Pt(3)
            r = p.add_run()
            r.text = line
            r.font.name = FONT_MAIN
            r.font.size = Pt(body_size)
            r.font.color.rgb = body_color
    return card


def add_arrow_right(slide, x, y, w=0.38, h=0.28, color=NAVY_SOFT):
    arr = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    arr.fill.solid()
    arr.fill.fore_color.rgb = color
    arr.line.fill.background()
    return arr


def add_arrow_down(slide, x, y, w=0.28, h=0.26, color=NAVY_SOFT):
    arr = slide.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    arr.fill.solid()
    arr.fill.fore_color.rgb = color
    arr.line.fill.background()
    return arr


def set_cell_border(cell, border_color="CBD5E1", border_width="6350"):
    tcPr = cell._tc.get_or_add_tcPr()
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        for existing in tcPr.findall(f"{{{tcPr.nsmap['a']}}}{tag.split(':')[1]}"):
            tcPr.remove(existing)
        ln = OxmlElement(tag)
        ln.set("w", border_width)
        ln.set("cap", "flat")
        ln.set("cmpd", "sng")
        ln.set("algn", "ctr")
        solidFill = OxmlElement("a:solidFill")
        srgbClr = OxmlElement("a:srgbClr")
        srgbClr.set("val", border_color)
        solidFill.append(srgbClr)
        ln.append(solidFill)
        tcPr.append(ln)


def add_styled_table(
    slide,
    x,
    y,
    w,
    h,
    headers,
    rows,
    col_widths=None,
    header_bg=NAVY,
    font_size=10.5,
    header_size=10.5,
    highlight_rows=None,
    col_aligns=None,
):
    highlight_rows = highlight_rows or {}
    n_rows = len(rows) + 1
    n_cols = len(headers)
    shape = slide.shapes.add_table(n_rows, n_cols, Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shape.table
    if col_widths:
        for i, cw in enumerate(col_widths):
            tbl.columns[i].width = Inches(cw)

    # Header
    for c_idx, htext in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = header_bg
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.margin_left = Inches(0.08)
        cell.margin_right = Inches(0.08)
        cell.margin_top = Inches(0.04)
        cell.margin_bottom = Inches(0.04)
        set_cell_border(cell, "94A3B8")
        p = cell.text_frame.paragraphs[0]
        p.alignment = col_aligns[c_idx] if col_aligns else (PP_ALIGN.LEFT if c_idx == 0 else PP_ALIGN.CENTER)
        r = p.add_run()
        r.text = htext
        r.font.name = FONT_MAIN
        r.font.size = Pt(header_size)
        r.font.bold = True
        r.font.color.rgb = WHITE

    # Isi baris
    for r_idx, row in enumerate(rows):
        row_bg = highlight_rows.get(r_idx, WHITE if r_idx % 2 == 0 else SLATE_BG)
        is_hl = r_idx in highlight_rows
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = row_bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            set_cell_border(cell, "CBD5E1")
            p = cell.text_frame.paragraphs[0]
            p.alignment = col_aligns[c_idx] if col_aligns else (PP_ALIGN.LEFT if c_idx == 0 else PP_ALIGN.CENTER)
            r = p.add_run()
            r.text = val
            r.font.name = FONT_MAIN
            r.font.size = Pt(font_size)
            r.font.bold = is_hl or (c_idx == 0 and is_hl)
            r.font.color.rgb = NAVY if is_hl else INK
    return shape


def add_picture_fit(slide, img_path: Path, x, y, max_w, max_h, frame_bg=None):
    from PIL import Image

    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    pw = iw * ratio
    ph = ih * ratio
    px = x + (max_w - pw) / 2.0
    py = y + (max_h - ph) / 2.0
    if frame_bg is not None:
        box = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x - 0.06), Inches(y - 0.05), Inches(max_w + 0.12), Inches(max_h + 0.10)
        )
        try:
            box.adjustments[0] = 0.02
        except Exception:
            pass
        box.fill.solid()
        box.fill.fore_color.rgb = frame_bg
        box.line.color.rgb = BORDER
        box.line.width = Pt(1.0)
    slide.shapes.add_picture(str(img_path), Inches(px), Inches(py), Inches(pw), Inches(ph))


def set_notes(slide, text: str):
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = text.strip()


def build_deck():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: JUDUL + NAMA + AFILIASI
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, NAVY)
    acc = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.45), Inches(1.1), Inches(0.08))
    acc.fill.solid()
    acc.fill.fore_color.rgb = RGBColor(0x38, 0xBD, 0xF8)
    acc.line.fill.background()

    pill = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(0.82), Inches(4.5), Inches(0.42))
    pill.fill.solid()
    pill.fill.fore_color.rgb = NAVY_SOFT
    pill.line.color.rgb = RGBColor(0x38, 0xBD, 0xF8)
    pill.line.width = Pt(1.0)
    ptf = pill.text_frame
    ptf.vertical_anchor = MSO_ANCHOR.MIDDLE
    pp = ptf.paragraphs[0]
    pp.alignment = PP_ALIGN.CENTER
    pr = pp.add_run()
    pr.text = "PRESENTASI PAPER PENELITIAN | 32 CITRA"
    pr.font.name = FONT_MAIN
    pr.font.size = Pt(11.5)
    pr.font.bold = True
    pr.font.color.rgb = RGBColor(0xBA, 0xE6, 0xFD)

    tb1 = s1.shapes.add_textbox(Inches(0.8), Inches(1.75), Inches(11.6), Inches(2.5))
    tf1 = tb1.text_frame
    tf1.word_wrap = True
    p1 = tf1.paragraphs[0]
    p1.space_after = Pt(14)
    r1 = p1.add_run()
    r1.text = "Optimasi Parameter Dinamis Antar-Layer dan\nAdaptasi Bobot Multi-Atribut pada Penyisipan Data\nReversibel Berbasis MAF-PPVO"
    r1.font.name = FONT_MAIN
    r1.font.size = Pt(31)
    r1.font.bold = True
    r1.font.color.rgb = WHITE

    tb_auth = s1.shapes.add_textbox(Inches(0.8), Inches(4.65), Inches(11.4), Inches(1.3))
    tfa = tb_auth.text_frame
    tfa.word_wrap = True
    pa = tfa.paragraphs[0]
    pa.space_after = Pt(4)
    ra = pa.add_run()
    ra.text = "Abdurrahman Mubarak"
    ra.font.name = FONT_MAIN
    ra.font.size = Pt(21)
    ra.font.bold = True
    ra.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)

    pa2 = tfa.add_paragraph()
    ra2 = pa2.add_run()
    ra2.text = "Departemen Teknik Informatika — Institut Teknologi Sepuluh Nopember (ITS), Surabaya"
    ra2.font.name = FONT_MAIN
    ra2.font.size = Pt(15)
    ra2.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)

    bar_bot = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(6.25), Inches(11.73), Inches(0.02))
    bar_bot.fill.solid()
    bar_bot.fill.fore_color.rgb = NAVY_SOFT
    bar_bot.line.fill.background()

    tb_sub = s1.shapes.add_textbox(Inches(0.8), Inches(6.42), Inches(11.7), Inches(0.45))
    tfs = tb_sub.text_frame
    ps = tfs.paragraphs[0]
    rs = ps.add_run()
    rs.text = "Acuan Utama: MAF-PPVO [5]  •  Evaluasi: USC-SIPI (5 + 3 Konfirmasi) & Kodak (24 Citra)  •  Durasi: 15 Menit"
    rs.font.name = FONT_MAIN
    rs.font.size = Pt(12.5)
    rs.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    set_notes(
        s1,
        """ALOKASI WAKTU (TOTAL 15,0 MENIT UNTUK 15 SLIDE UTAMA):
- Slide 1 (Judul): 0,5 menit
- Slide 2 (Masalah & RDH): 1,0 menit
- Slide 3 (Evolusi PVO -> PPVO -> MAF-PPVO): 1,0 menit
- Slide 4 (Cara Kerja MAF-PPVO): 1,25 menit
- Slide 5 (Dua Celah MAF-PPVO): 1,0 menit
- Slide 6 (Gambaran Umum Usulan): 1,0 menit
- Slide 7 (Kontribusi 1: Adaptasi Bobot lambda): 1,25 menit
- Slide 8 (Kontribusi 2: Optimasi (n, t) per Layer): 1,25 menit
- Slide 9 (Biaya Side Info & Penalti PSNR): 0,75 menit
- Slide 10 (Setup Eksperimen & Protokol Jujur): 1,0 menit
- Slide 11 (Hasil K1 - lambda): 1,5 menit
- Slide 12 (Hasil K2 - H1 & Waktu): 1,25 menit
- Slide 13 (Keterbatasan Jujur): 1,0 menit
- Slide 14 (Kesimpulan & Arah Lanjut): 1,0 menit
- Slide 15 (Penutup & Tanya Jawab): 0,25 menit

1. NASKAH UCAP
Selamat pagi/siang Bapak/Ibu Dosen. Saya Abdurrahman Mubarak dari Departemen Teknik Informatika ITS. Pada kesempatan ini saya akan memaparkan penelitian berjudul "Optimasi Parameter Dinamis Antar-Layer dan Adaptasi Bobot Multi-Atribut pada Penyisipan Data Reversibel Berbasis MAF-PPVO". Secara singkat, kami memperbaiki dua pengaturan kaku pada metode penyisipan data tanpa cacat dan menguji keduanya baik secara terpisah maupun gabungan penuh 3x3 pada 32 citra. Presentasi ini akan berlangsung sekitar 15 menit.

2. PENJELASAN UNTUK SAYA
Judul ini terdengar panjang, tetapi intinya sangat sederhana:
- "Penyisipan Data Reversibel": menaruh pesan rahasia ke dalam gambar sedemikian rupa sehingga gambar aslinya bisa dikembalikan 100% persis seperti semula saat pesan diambil.
- "MAF-PPVO": nama metode rujukan terbaru yang menjadi dasar kerja kita (dari Mao dkk., referensi [5]).
- "Adaptasi Bobot Multi-Atribut" (Kontribusi 1): mengubah bobot cara memilih piksel tetangga pembanding sesuai karakter masing-masing gambar.
- "Optimasi Parameter Dinamis Antar-Layer" (Kontribusi 2): memperbarui ukuran tetangga pembanding di setiap tahapan lapisan penyisipan, bukan memakai angka lama terus-menerus.

3. ISTILAH PENTING
- MAF-PPVO: Metode penyisipan data reversibel berbasis pengurutan nilai piksel dan fusi multi-atribut (multi-attribute fusion pixel-based pixel value ordering).
- Layer: Salah satu dari empat kelompok posisi piksel terpisah dalam pola papan catur 2x2.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Apa kontribusi utama Anda dibandingkan paper acuan [5]?
  J: Ada dua: (1) penyesuaian bobot fusi lambda lewat Aturan B (tetap 0 bit) dan Aturan C (adaptif per citra 4 bit), serta (2) pencarian parameter (n, t) secara mandiri di tiap layer lewat H1a dan H1b.

5. SUMBER DI PAPER
- Halaman judul, Penulis/Afiliasi, serta Bagian III.A & III.C–D (main.tex baris 19–24, 60–169).""",
    )

    # =========================================================================
    # SLIDE 2: MASALAH — APA ITU RDH & MENGAPA PERLU
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header(
        s2,
        "Mengapa Penyisipan Data Reversibel (RDH)?",
        badge="MASALAH & KONTEKS",
        subtitle="Citra medis dan forensik menuntut data rahasia tersisip sekaligus citra asli pulih 100% tanpa cacat.",
        footer_label="2 / 15",
    )

    # Alur 3 kotak besar
    add_card(
        s2, 0.7, 1.55, 3.3, 2.55,
        bg=WHITE, border_color=NAVY_SOFT, border_w=1.5,
        title="1. Citra Cover Asli", title_color=NAVY, title_size=16,
        body="• Foto medis (rontgen/MRI)\n• Citra forensik / satelit\n• Bebas distorsi awal",
        body_size=13.5, valign=MSO_ANCHOR.MIDDLE,
    )
    add_arrow_right(s2, 4.18, 2.68, w=0.55, h=0.34, color=BLUE)
    add_card(
        s2, 4.92, 1.55, 3.45, 2.55,
        bg=BLUE_BG, border_color=BLUE, border_w=1.5,
        title="2. Citra Stego", title_color=BLUE, title_size=16,
        body="• Pesan rahasia tersisip\n• Piksel berubah sangat halus\n• Tetap terbaca wajar secara visual",
        body_size=13.5, valign=MSO_ANCHOR.MIDDLE,
    )
    add_arrow_right(s2, 8.55, 2.68, w=0.55, h=0.34, color=TEAL)
    add_card(
        s2, 9.28, 1.55, 3.4, 2.55,
        bg=TEAL_BG, border_color=TEAL, border_w=1.8,
        title="3. Pemulihan Eksak", title_color=TEAL, title_size=16,
        body="• Pesan terambil utuh\n• Citra asli pulih 100%\n• Galat pemulihan = 0 (EER = 0)",
        body_size=13.5, valign=MSO_ANCHOR.MIDDLE,
    )

    # Analogi sederhana
    add_card(
        s2, 0.7, 4.55, 11.98, 2.05,
        bg=AMBER_BG, border_color=AMBER, border_w=1.5,
        title="Analogi Sederhana: Catatan Pensil Tipis di Foto Rontgen",
        title_color=AMBER, title_size=16,
        body="Steganografi biasa seperti menandai foto dengan spidol permanen (gambar rusak selamanya).\nRDH seperti menulis catatan pensil super tipis di foto rontgen: saat dihapus di penerima, catatan terbaca dan foto kembali 100% utuh.",
        body_size=14, valign=MSO_ANCHOR.MIDDLE,
    )

    set_notes(
        s2,
        """1. NASKAH UCAP
Mengapa kita membutuhkan Reversible Data Hiding atau RDH? Pada penyisipan data biasa, gambar mengalami perubahan permanen sehingga citra aslinya hilang. Padahal pada aplikasi sensitif seperti pencitraan medis, forensik hukum, atau penginderaan jauh, kerusakan sekecil satu bit pun tidak dapat ditoleransi. RDH memungkinkan penerima mengekstrak pesan rahasia sekaligus memulihkan citra asli 100 persen tanpa galat. Tantangan risetnya adalah menjaga kualitas gambar stego setinggi mungkin saat membawa pesan tersebut.

2. PENJELASAN UNTUK SAYA
Kalau saya menyembunyikan teks ke file JPG/PNG dengan cara menimpa bit piksel sembarangan, penerima memang bisa baca pesannya, tapi nilai piksel gambar aslinya berubah selamanya. Di dunia medis atau hukum (barang bukti pengadilan), gambar yang berubah 1 piksel saja bisa dianggap tidak valid. RDH memecahkan ini: semua perubahan piksel dicatat secara matematis yang rapi dan dapat dibalikkan (reversible). Analogi paling gampang: menulis di atas plastik transparan yang menempel pas di foto rontgen—setelah difotokopi/dibaca pesannya, plastiknya dilepas dan fotonya bersih 100%.

3. ISTILAH PENTING
- RDH (Reversible Data Hiding): Teknik menyembunyikan data di dalam citra yang menjamin citra asli dapat dipulihkan 100% persis setelah data diekstrak.
- Citra Cover & Citra Stego: Cover adalah gambar asli sebelum disisipi pesan; Stego adalah gambar sesudah disisipi pesan.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Kenapa tidak mengirim pesan di file terpisah atau metadata header saja?
  J: Metadata header mudah terhapus saat file diproses/diubah namanya atau dicurigai, sedangkan in-image RDH menyatukan data kepemilikan/rekam medis langsung ke piksel citra secara aman dan tetap bisa pulih bersih.

5. SUMBER DI PAPER
- Bagian I (Pendahuluan — motivasi RDH pada kerangka Bab I di kerangka_bab1_2.md) & Bagian III.A/F (jaminan EER = 0 di main.tex baris 216).""",
    )

    # =========================================================================
    # SLIDE 3: EVOLUSI METODE PVO -> PPVO -> MAF-PPVO
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header(
        s3,
        "Evolusi Metode: PVO → PPVO → MAF-PPVO",
        badge="DASAR METODE",
        subtitle="Arah perkembangan bergerak dari prediksi per blok ekstrem menuju prediksi per piksel dengan seleksi konteks multi-atribut.",
        footer_label="3 / 15",
    )

    add_card(
        s3, 0.65, 1.55, 3.65, 3.9,
        bg=WHITE, border_color=BORDER, border_w=1.4,
        title="1. PVO [2] & Peng [3]", title_color=NAVY, title_size=16.5,
        body="• Citra dibagi blok kecil\n• Nilai piksel blok diurutkan\n• Sisip bit hanya di piksel min & maks\n\nBatas: kapasitas per blok sempit",
        body_size=13.5, valign=MSO_ANCHOR.MIDDLE,
    )
    add_arrow_right(s3, 4.44, 3.3, w=0.45, h=0.35, color=BLUE)
    add_card(
        s3, 5.03, 1.55, 3.65, 3.9,
        bg=BLUE_BG, border_color=BLUE, border_w=1.4,
        title="2. PPVO [4] + 2D PEH [6]", title_color=BLUE, title_size=16.5,
        body="• Prediksi langsung per piksel\n• Pakai konteks piksel terurut lokal\n• Pemetaan galat berpasangan 2D [6]\n\nHasil: kapasitas naik & distorsi turun",
        body_size=13.5, valign=MSO_ANCHOR.MIDDLE,
    )
    add_arrow_right(s3, 8.82, 3.3, w=0.45, h=0.35, color=TEAL)
    add_card(
        s3, 9.41, 1.55, 3.35, 3.9,
        bg=TEAL_BG, border_color=TEAL, border_w=1.8,
        title="3. MAF-PPVO [5]", title_color=TEAL, title_size=16.5,
        body="• Partisi 4 layer saling lepas\n• 16 tetangga (fusi AWP + TMP)\n• Seleksi konteks 3 atribut (L = 40)\n\nDasar langsung penelitian ini",
        body_size=13.5, valign=MSO_ANCHOR.MIDDLE,
    )

    add_card(
        s3, 0.65, 5.78, 12.11, 0.95,
        bg=SLATE_BG, border_color=BORDER, border_w=1.0,
        body="Inti gagasan lintas generasi [1]–[6]: semakin akurat prediksi dari tetangga yang seragam, semakin rapat galat ke 0–1 sehingga distorsi penyisipan makin kecil.",
        body_color=NAVY, body_size=13, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )

    set_notes(
        s3,
        """1. NASKAH UCAP
Secara historis, metode keluarga PVO berevolusi dalam tiga tahap utama. Dimulai dari PVO oleh Li dkk. dan penyempurnaannya oleh Peng dkk., citra dibagi menjadi blok dan bit hanya disisipkan pada nilai maksimum atau minimum blok. Kemudian PPVO oleh Qu dan Kim memindahkan prediksi ke level tiap piksel, dipadukan dengan histogram galat berpasangan 2D oleh Ou dkk. Terakhir, MAF-PPVO dari Mao dkk. menyempurnakannya memakai partisi 4 layer, 16 tetangga, dan seleksi konteks berbasis fusi multi-atribut yang menjadi fondasi riset kami.

2. PENJELASAN UNTUK SAYA
Mengapa ada PVO, PPVO, lalu MAF-PPVO? Pikirkan cara menyembunyikan angka tanpa ketahuan: kalau Anda punya 4 teman dengan tinggi 170, 171, 172, 175 cm, Anda bisa menebak si paling tinggi pasti dekat dengan urutan keduanya (172). Jika tebakan pas (selisih kecil), kita geser +1 saja untuk menaruh bit '1'.
- PVO [2],[3]: harus kerja per blok kotak (misal 2x2), jadi tiap kotak cuma menyisip sedikit bit.
- PPVO [4]: tiap piksel boleh menebak dirinya sendiri memakai beberapa tetangga terdekat yang nilainya sudah diurutkan. Ditambah 2D PEH [6], dua galat dipasangkan agar geserannya lebih hemat.
- MAF-PPVO [5]: saat mencari "tetangga terbaik" untuk pembanding, metode ini tidak cuma melihat kedekatan angka prediksi, tetapi menggabungkan 3 ukuran kemiripan sekaligus.

3. ISTILAH PENTING
- PVO (Pixel-Value Ordering): Pengurutan nilai piksel dalam blok untuk memprediksi dan menyisipkan bit pada nilai ekstrem.
- PPVO (Pixel-Based PVO): Perluasan PVO yang memprediksi secara individual per piksel memakai piksel konteks tetangga.
- 2D PEH: Pemetaan histogram galat prediksi secara berpasangan dalam kisi 2 dimensi untuk menekan distorsi.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Kenapa harus urutkan konteks dan menyisip di selisih 0 atau 1?
  J: Karena pada citra alami, mayoritas piksel mirip dengan tetangganya sehingga galat 0 dan 1 sangat banyak; menaruh pesan di puncak histogram galat menghasilkan kapasitas tinggi dengan geseran minimal.

5. SUMBER DI PAPER
- Referensi [1]–[6] (references.bib), kerangka Bab II (kerangka_bab1_2.md & bahan_bab2.md), serta Bagian III.B (main.tex baris 72–106).""",
    )

    # =========================================================================
    # SLIDE 4: CARA KERJA MAF-PPVO (TANPA PERSAMAAN)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header(
        s4,
        "Cara Kerja MAF-PPVO (Tanpa Persamaan)",
        badge="MEKANISME DASAR",
        subtitle="Empat langkah inti memastikan konteks tetangga selalu dapat direkonstruksi identik saat pemulihan.",
        footer_label="4 / 15",
    )

    # Kolom kiri: 4 langkah vertikal
    steps = [
        ("1. Partisi 4 Layer & Amankan Tepi", "Geser piksel 0/255 agar aman ±1; bagi domain ke 4 layer terpisah."),
        ("2. Prediksi dari 16 Tetangga", "Gabungkan prediktor AWP + TMP dan hitung kompleksitas lokal."),
        ("3. Pilih n Konteks Terbaik (MAF)", "Urutkan L = 40 kandidat lewat skor fusi 3 atribut, ambil n teratas."),
        ("4. Sisip Bit (±1) via 2D PEH", "Hitung galat terhadap batas [xl, xu] dan geser pasangan galat ±1."),
    ]
    y0 = 1.35
    for idx, (st, sb) in enumerate(steps):
        bg = BLUE_BG if idx == 2 else (TEAL_BG if idx == 3 else WHITE)
        bd = BLUE if idx == 2 else (TEAL if idx == 3 else BORDER)
        add_card(
            s4, 0.55, y0, 5.55, 1.15,
            bg=bg, border_color=bd, border_w=1.2,
            title=st, title_color=NAVY, title_size=13.5,
            body=sb, body_color=INK, body_size=11.5,
            valign=MSO_ANCHOR.MIDDLE,
        )
        if idx < 3:
            add_arrow_down(s4, 3.18, y0 + 1.18, w=0.28, h=0.22, color=NAVY_SOFT)
        y0 += 1.43

    # Kolom kanan: Gambar partisi 4-layer & 16 tetangga
    add_picture_fit(s4, ASSETS_DIR / "fig_partition_neighbors.png", 6.38, 1.42, 6.35, 5.15, frame_bg=WHITE)
    add_card(
        s4, 6.32, 6.62, 6.47, 0.42,
        bg=SLATE_BG, border_color=None, rounded=False,
        body="Saat 1 layer diubah, 16 tetangga dari 3 layer lain tetap utuh (tidak ikut berubah).",
        body_color=NAVY, body_size=10.5, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )

    set_notes(
        s4,
        """1. NASKAH UCAP
Bagaimana cara kerja MAF-PPVO tanpa melihat persamaan rumitnya? Ada empat langkah sederhana. Pertama, piksel batas 0 dan 255 digeser selangkah agar aman, lalu citra dipartisi ke dalam 4 layer terpisah seperti pola kisi di sebelah kanan. Kedua, setiap piksel diprediksi menggunakan 16 piksel tetangga yang berada di tiga layer lain sehingga tidak ikut berubah saat penyisipan. Ketiga, dari 40 kandidat konteks yang tersedia, sistem memilih n konteks paling mirip memakai skor multi-atribut. Terakhir, bit pesan disisipkan dengan menggeser piksel paling banyak plus atau minus satu lewat pemetaan pasangan galat 2D.

2. PENJELASAN UNTUK SAYA
Kenapa citra harus dipotong jadi 4 layer seperti papan catur? Bayangkan Anda mau memodifikasi ubin lantai biru (L1), tetapi Anda memakai warna 16 ubin merah/hijau/kuning di sekelilingnya untuk menebak warna asli si ubin biru. Selama Anda cuma mengubah ubin biru, warna 16 tetangganya tidak berubah sama sekali! Nanti saat penerima mau mengembalikan warna ubin biru, ia melihat 16 ubin tetangga yang persis sama. Urutannya selalu per piksel: prediksi -> skor fusi pilih konteks -> cari batas atas & bawah -> kalau pas, geser ±1 untuk menitipkan bit pesan.

3. ISTILAH PENTING
- AWP & TMP: Dua metode prediksi tetangga (AWP berbobot arah gradien; TMP rata-rata terpangkas yang membuang nilai ekstrem).
- 16 Tetangga Kontekstual: Enam belas piksel tetangga dalam jendela 5x5 yang tidak berada pada layer yang sama dengan piksel target.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Kenapa batas 0 dan 255 perlu digeser ke 1 dan 254 dulu?
  J: Karena piksel 8-bit nilainya hanya 0–255; jika piksel 255 digeser +1 menjadi 256 (overflow) atau 0 menjadi -1 (underflow), gambar akan rusak. Koordinatnya dicatat di Location Map (LM) supaya bisa dibalikkan.

5. SUMBER DI PAPER
- Bagian III.B Preliminaries MAF-PPVO & Gambar partisi 4-layer (main.tex baris 72–106; draft-paper/figures/fig_partition_neighbors.pdf).""",
    )

    # =========================================================================
    # SLIDE 5: DUA CELAH PADA MAF-PPVO ASLI [5]
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header(
        s5,
        "Dua Celah pada MAF-PPVO Asli [5]",
        badge="IDENTIFIKASI CELAH",
        subtitle="Dua parameter penting masih dipasang seragam dan statis meskipun karakter citra dan layer terus berubah.",
        footer_label="5 / 15",
    )

    # Kartu Kiri: Celah 1
    add_card(
        s5, 0.65, 1.45, 5.8, 5.15,
        bg=BLUE_BG, border_color=BLUE, border_w=1.8,
        title="Celah 1: Bobot Fusi λ Seragam", title_color=BLUE, title_size=18,
        body=(
            "Asumsi Statis [5]:\n"
            "• Satu bobot tetap (0,40; 0,40; 0,20) untuk semua jenis citra.\n\n"
            "Mengapa Ini Masalah:\n"
            "• Citra halus vs bertekstur kasar memprioritaskan atribut yang berbeda.\n"
            "• Pada area tepi kontras tinggi, galat prediksi lokal (λ₂) membesar sehingga interval prediksi melebar dan distorsi ikut naik.\n"
            "• Bobot acuan [5] rata-rata hanya berada di peringkat 6,91 / 10 pada 32 citra uji."
        ),
        body_size=13, valign=MSO_ANCHOR.TOP,
    )

    # Kartu Kanan: Celah 2
    add_card(
        s5, 6.88, 1.45, 5.8, 5.15,
        bg=TEAL_BG, border_color=TEAL, border_w=1.8,
        title="Celah 2: Parameter (n, t) Statis Lintas Layer", title_color=TEAL, title_size=18,
        body=(
            "Asumsi Statis [5]:\n"
            "• Ukuran konteks optimal (n*, t*) hanya dicari di Layer 1 lalu disalin ke Layer 2–4.\n\n"
            "Mengapa Ini Masalah:\n"
            "• Penyisipan Layer 1 menggeser intensitas piksel (±1).\n"
            "• Citra masukan untuk Layer 2–4 berubah sehingga distribusi gradien dan galatnya bergeser.\n"
            "• Parameter optimal nyata berubah pada >84% kasus di 5 citra standar."
        ),
        body_size=13, valign=MSO_ANCHOR.TOP,
    )

    set_notes(
        s5,
        """1. NASKAH UCAP
Saat mengkaji metode MAF-PPVO asli pada referensi [5], kami menemukan dua celah rancangan yang bersifat statis. Celah pertama ada pada bobot fusi lambda: bobot tunggal 0,40; 0,40; 0,20 dipakai pukul rata untuk semua jenis gambar, padahal gambar yang sangat bertekstur tidak cocok memberi porsi besar pada selisih prediksi lokal—bahkan bobot acuan itu hanya menempati peringkat rata-rata 6,91 dari 10 kandidat pada 32 citra kami. Celah kedua adalah parameter ukuran konteks n dan t hanya dicari pada Layer 1 lalu disalin statis ke Layer 2 sampai 4, padahal proses penyisipan di Layer 1 sudah mengubah nilai piksel gambar yang masuk ke layer berikutnya.

2. PENJELASAN UNTUK SAYA
Bayangkan Anda memasak 4 porsi sup dan menyetel ukuran api hanya di panci pertama, padahal bahan panci kedua sudah berubah—itu Celah 2. Sedangkan Celah 1 seperti memakai resep bumbu yang persis sama untuk ikan dan kue manis:
- Saat memilih piksel tetangga terbaik, kita menimbang 3 kriteria: mirip lingkungannya (F_d), dekat tebakannya (DAA), dan sama kekasaran teksturnya (CPAA).
- Di gambar pemandangan kasar seperti bulu/bebatuan, tebakan nilai tunggal gampang meleset; mengutamakan kesamaan tekstur (lambda_3) jauh lebih membantu.
- Setelah Layer 1 selesai disisipi (±1), "tetangga" bagi piksel Layer 2 sudah terisi piksel yang bergeser, sehingga kombinasi (n, t) terbaiknya tidak lagi sama dengan Layer 1.

3. ISTILAH PENTING
- Bobot Fusi λ = (λ₁; λ₂; λ₃): Tiga angka pengali (total = 1) yang menentukan porsi kepentingan ketiga atribut konteks.
- Pasangan (n, t): n adalah banyaknya piksel konteks terpilih (8–40), t adalah jumlah piksel ekstrem tepi bawah/atas untuk menghitung batas [xl, xu].

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Seberapa sering parameter optimal Layer 2–4 berbeda dari Layer 1?
  J: Pada evaluasi 5 citra standar, H1a memilih parameter berbeda dari Layer 1 sebesar 86,0% (43 dari 50 kasus) dan H1b sebesar 84,0% (42 dari 50 kasus).

5. SUMBER DI PAPER
- Bagian III.C (main.tex baris 121), Bagian III.D (baris 154–158), Bagian IV.B (baris 299), dan Bagian IV.C (baris 351).""",
    )

    # =========================================================================
    # SLIDE 6: GAMBARAN UMUM METODE USULAN (GAMBAR 1 ARSITEKTUR)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header(
        s6,
        "Metode Usulan: Gambaran Umum Arsitektur",
        badge="ARSITEKTUR",
        subtitle="Dua modul adaptif disisipkan langsung ke dalam loop 4-layer MAF-PPVO tanpa mengubah mekanisme pemulihan eksak.",
        footer_label="6 / 15",
    )

    add_picture_fit(s6, ASSETS_DIR / "fig_arch_encoder.png", 0.55, 1.25, 12.23, 4.75, frame_bg=WHITE)

    add_card(
        s6, 0.65, 6.12, 5.85, 0.86,
        bg=BLUE_BG, border_color=BLUE, border_w=1.4,
        title="Blok Biru — K1: Adaptasi Bobot λ", title_color=BLUE, title_size=12.5,
        body="Menentukan pembobotan skor J_λ (Aturan B 0 bit atau Aturan C 4 bit).",
        body_size=11, valign=MSO_ANCHOR.MIDDLE,
    )
    add_card(
        s6, 6.83, 6.12, 5.85, 0.86,
        bg=TEAL_BG, border_color=TEAL, border_w=1.4,
        title="Blok Hijau — K2: Optimasi H1 (n*, t*) per Layer", title_color=TEAL, title_size=12.5,
        body="Mencari ulang (n*_l, t*_l) dari citra perantara I^(l-1) di setiap layer l = 1..4.",
        body_size=11, valign=MSO_ANCHOR.MIDDLE,
    )

    set_notes(
        s6,
        """1. NASKAH UCAP
Gambar ini memperlihatkan diagram blok arsitektur metode usulan kami pada sisi pengirim. Alur dasar MAF-PPVO tetap dipertahankan: mulai dari prapemrosesan Location Map hingga penyisipan 2D PEH di tiap layer L1 sampai L4. Letak kontribusi kami ditandai jelas oleh dua kotak berwarna di dalam loop per layer: kotak biru adalah K1 untuk adaptasi bobot fusi lambda melalui Aturan B atau Aturan C, dan kotak hijau adalah K2 yang menjalankan optimasi parameter H1 untuk mencari pasangan n dan t secara mandiri memakai citra perantara terbaru. Sementara sisi penerima berjalan mundur L4 ke L1 untuk menjamin pemulihan eksak.

2. PENJELASAN UNTUK SAYA
Slide ini adalah peta besarnya. Jangan bingung melihat banyak panah; fokus pada jalannya saja:
1) Gambar asli masuk -> diamankan piksel 0 dan 255-nya.
2) Masuk ke lingkaran putus-putus (Loop Layer l = 1 sampai 4): tiap putaran mengerjakan seperempat gambar.
3) Di kotak biru (Inovasi 1), kita menentukan aturan bobot mana yang dipakai menilai kandidat konteks.
4) Di kotak hijau (Inovasi 2), kita mencari ukuran konteks (n, t) terbaik KHUSUS untuk gambar hasil putaran sebelumnya.
5) Hasil keluaran berputar kembali jadi masukan layer berikutnya; semua angka keputusan penting dikirim lewat kotak oranye (Aliran Metadata Sisi) ke penerima agar penerima bisa membongkar persis terbalik (ditunjukkan lengkap di Backup B2).

3. ISTILAH PENTING
- Citra Perantara I^(l-1): Kondisi gambar tepat sebelum layer ke-l mulai disisipi pesan.
- Metadata Sisi (Side Information): Informasi konfigurasi kecil (parameter & peta lokasi) yang dibutuhkan penerima agar proses ekstraksi sinkron.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Apakah modifikasi ini merusak reversibilitas atau membutuhkan perubahan pada decoder?
  J: Tidak merusak reversibilitas sama sekali. Decoder cukup membaca parameter (n*_l, t*_l) tiap layer dan bobot lambda dari metadata sisi, lalu menjalankan proses mundur L4 ke L1 persis sama.

5. SUMBER DI PAPER
- Bagian III.A dan Gambar 1 (fig_architecture_block.pdf, main.tex baris 60–70). Alur lengkap Decoder ada di Backup B2 / Algoritma 2 (bahan_suplemen.md).""",
    )

    # =========================================================================
    # SLIDE 7: KONTRIBUSI 1 — ADAPTASI BOBOT LAMBDA
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header(
        s7,
        "Kontribusi 1: Adaptasi Bobot Multi-Atribut (λ)",
        badge="KONTRIBUSI K1",
        subtitle="Bobot λ adalah tingkat kepercayaan pada tiga atribut konteks saat mengurutkan kandidat piksel.",
        footer_label="7 / 15",
    )

    # Kotak Persamaan Kunci #1
    eq1 = s7.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.65), Inches(1.32), Inches(12.03), Inches(1.18))
    try:
        eq1.adjustments[0] = 0.06
    except Exception:
        pass
    eq1.fill.solid()
    eq1.fill.fore_color.rgb = BLUE_BG
    eq1.line.color.rgb = BLUE
    eq1.line.width = Pt(1.8)
    etf = eq1.text_frame
    etf.word_wrap = True
    etf.vertical_anchor = MSO_ANCHOR.MIDDLE
    ep = etf.paragraphs[0]
    ep.alignment = PP_ALIGN.CENTER
    ep.space_after = Pt(4)
    er = ep.add_run()
    er.text = "J_λ(i + j)  =  λ₁ · S_norm(i + j)  +  λ₂ · D_norm(i + j)  +  λ₃ · Δ_norm(i + j)"
    er.font.name = FONT_MATH
    er.font.size = Pt(21)
    er.font.bold = True
    er.font.color.rgb = NAVY

    ep2 = etf.add_paragraph()
    ep2.alignment = PP_ALIGN.CENTER
    er2 = ep2.add_run()
    er2.text = "dengan  λ₁ + λ₂ + λ₃ = 1,0  |  S_norm: fitur lingkungan 13-D (F_d)  •  D_norm: selisih prediksi (DAA)  •  Δ_norm: kesamaan tekstur (CPAA)"
    er2.font.name = FONT_MAIN
    er2.font.size = Pt(11.5)
    er2.font.color.rgb = MUTED

    # Kartu intuisi 3 atribut
    add_card(
        s7, 0.65, 2.68, 12.03, 0.72,
        bg=AMBER_BG, border_color=AMBER, border_w=1.2,
        body="Intuisi: pada citra rapat/kasar, residu DAA mudah membesar — menurunkan porsi λ₂ dan menaikkan kompleksitas λ₃ (atau fitur λ₁) mempersempit batas [xl, xu].",
        body_color=INK, body_size=12, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )

    # Tabel perbandingan 3 aturan
    add_styled_table(
        s7, 0.65, 3.60, 12.03, 3.15,
        headers=["Skema", "Nilai λ = (λ₁; λ₂; λ₃)", "Mekanisme Pemilihan", "Biaya Bit", "Karakteristik Operasional"],
        rows=[
            ["Baseline A [5]", "(0,40; 0,40; 0,20)", "Tetap seragam untuk semua citra", "0 bit", "Tanpa kalibrasi; λ₂ masih tinggi"],
            ["Aturan B (Usulan)", "(0,40; 0,20; 0,40)", "Tetap terevisi (+0,20 ke tekstur λ₃)", "0 bit", "Opsi aman tanpa kalibrasi awal"],
            ["Aturan C (Usulan)", "λ* ∈ Λ₁₀ per citra", "Adaptif dari uji awal Seed 0 (jika Δ ≥ 10⁻⁴ dB)", "4 bit", "Menyesuaikan profil tiap citra"],
        ],
        col_widths=[2.1, 2.25, 3.35, 1.15, 3.18],
        header_bg=NAVY,
        font_size=11.5,
        header_size=11.5,
        highlight_rows={1: TEAL_BG, 2: BLUE_BG},
    )

    set_notes(
        s7,
        """1. NASKAH UCAP
Kontribusi pertama kami berfokus pada bobot fusi lambda. Skor J_lambda di atas menentukan peringkat kandidat piksel konteks dari yang terbaik hingga terburuk, di mana lambda 1, lambda 2, dan lambda 3 adalah tingkat kepercayaan terhadap kemiripan fitur lingkungan, selisih tebakan, dan keseragaman tekstur. Karena bobot acuan Baseline A terlalu berat pada selisih tebakan, kami mengusulkan dua aturan dari himpunan 10 kandidat yang sama dengan paper rujukan. Pertama, Aturan B menggeser bobot 0,20 ke kompleksitas tekstur secara tetap dengan biaya nol bit. Kedua, Aturan C memilih bobot terbaik khusus per citra lewat uji singkat pada Seed 0 dengan biaya pengkodean hanya 4 bit.

2. PENJELASAN UNTUK SAYA
Anggap Anda ingin menilai 40 calon piksel untuk diajak menebak nilai piksel target. Skor J_lambda adalah nilai rapor gabungan dari 3 mata pelajaran (yang nilainya sudah disetarakan ke skala 0 sampai 1):
- S_norm (fitur lingkungan 13-D): apakah lingkungan sekitar calon tetangga mirip?
- D_norm (selisih prediksi): apakah nilai calon tetangga dekat dengan tebakan awal target?
- Delta_norm (keseragaman tekstur): apakah calon tetangga sama-sama mulus atau sama-sama kasarnya?
Bobot lambda adalah persentase nilai rapor: Baseline A pakai 40% fitur, 40% tebakan, 20% tekstur. Aturan B membalik porsinya jadi 40% fitur, 20% tebakan, 40% tekstur untuk SEMUA gambar (gratis 0 bit). Aturan C mencoba kesepuluh kombinasi bobot pada sebuah pesan referensi (Seed 0), memilih yang PSNR-nya tertinggi untuk gambar itu, dan menandai pilihannya dengan 4 bit indeks (cukup untuk 10 pilihan karena 2^4 = 16).

3. ISTILAH PENTING
- Normalisasi Min-Max (S_norm, D_norm, Δ_norm): Menyetarakan tiga atribut yang skalanya berbeda ke rentang 0 sampai 1 dalam jendela L = 40.
- Λ₁₀: Himpunan 10 kombinasi kandidat bobot lambda yang diuji (selaras dengan paper [5]).
- Tie-breaker ΔPSNR₀ ≥ 10⁻⁴ dB: Aturan C baru mengganti Baseline A apabila keunggulannya di Seed 0 melampaui selisih pembulatan kecil ini.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Untuk Aturan C, apakah bobot yang dipilih dari Seed 0 tidak curang jika diuji di Seed 0 lagi?
  J: Benar, kalau diuji di Seed 0 tentu curang (in-sample). Karena itu dalam evaluasi kami, pilihan lambda* dibekukan di Seed 0, lalu diuji murni pada pesan baru yang belum pernah dilihat yaitu Seed 1 dan Seed 2 (out-of-message).

5. SUMBER DI PAPER
- Bagian III.C, Persamaan (6)–(8), serta daftar 10 kombinasi di bahan_suplemen.md Bagian B.1 (main.tex baris 108–135).""",
    )

    # =========================================================================
    # SLIDE 8: KONTRIBUSI 2 — OPTIMASI (n, t) PER LAYER (H1)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header(
        s8,
        "Kontribusi 2: Optimasi (n, t) per Layer (H1)",
        badge="KONTRIBUSI K2",
        subtitle="Setelah Layer 1 disisipi, citra perantara bergeser — parameter terbaik Layer 2–4 dicari ulang dari data aktual.",
        footer_label="8 / 15",
    )

    # Kolom kiri: intuisi + Persamaan kunci #2 + perbandingan H1a vs H1b
    add_card(
        s8, 0.55, 1.30, 6.2, 1.02,
        bg=TEAL_BG, border_color=TEAL, border_w=1.4,
        title="Intuisi Pergeseran Antar-Layer", title_color=TEAL, title_size=13.5,
        body="Masukan layer ke-l sudah mengandung geseran ±1 dari layer sebelumnya, sehingga pasangan optimal (n*, t*) ikut bergeser.",
        body_size=11.5, valign=MSO_ANCHOR.MIDDLE,
    )

    eq2 = s8.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.55), Inches(2.45), Inches(6.2), Inches(1.42))
    try:
        eq2.adjustments[0] = 0.06
    except Exception:
        pass
    eq2.fill.solid()
    eq2.fill.fore_color.rgb = BLUE_BG
    eq2.line.color.rgb = BLUE
    eq2.line.width = Pt(1.5)
    e2tf = eq2.text_frame
    e2tf.word_wrap = True
    e2tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p_e2 = e2tf.paragraphs[0]
    p_e2.alignment = PP_ALIGN.CENTER
    p_e2.space_after = Pt(4)
    r_e2 = p_e2.add_run()
    r_e2.text = "ACC(n, t)  =  2 · P_l  /  ( FVAl(P_l) + BVAl(P_l) )"
    r_e2.font.name = FONT_MATH
    r_e2.font.size = Pt(17.5)
    r_e2.font.bold = True
    r_e2.font.color.rgb = NAVY
    p_e2b = e2tf.add_paragraph()
    p_e2b.alignment = PP_ALIGN.CENTER
    r_e2b = p_e2b.add_run()
    r_e2b.text = "untuk CL(n, t) > P_l  (jika semua gagal: fallback ke argmax CL)"
    r_e2b.font.name = FONT_MAIN
    r_e2b.font.size = Pt(11)
    r_e2b.font.color.rgb = MUTED

    add_styled_table(
        s8, 0.55, 4.05, 6.2, 2.75,
        headers=["Varian", "Strategi Pencarian (L1 → L4)", "Kandidat"],
        rows=[
            ["V0 [5]", "Cari di L1 saja; hasilnya disalin ke L2–L4", "39 total"],
            ["H1a (Usulan)", "Cari penuh 39 pasangan mandiri di tiap layer", "4 × 39 = 156"],
            ["H1b (Usulan)", "Penuh di L1; jendela sempit |Δn| ≤ 8, |Δt| ≤ 2 di L2–L4", "6–15 / layer\n(rata2 11,0)"],
        ],
        col_widths=[1.45, 3.3, 1.45],
        header_bg=NAVY,
        font_size=10.5,
        header_size=10.5,
        highlight_rows={1: BLUE_BG, 2: TEAL_BG},
    )

    # Kolom kanan: panel (a) grid 39 & jendela H1b
    add_picture_fit(s8, ASSETS_DIR / "fig_h1_grid_panel_a.png", 7.0, 1.30, 5.75, 5.5, frame_bg=WHITE)

    set_notes(
        s8,
        """1. NASKAH UCAP
Kontribusi kedua menjawab masalah parameter konteks statis. Skor ACC di sini mengukur seberapa padat galat bernilai 0 dan 1 yang dihasilkan pasangan n dan t untuk memenuhi kuota muatan layer P_l. Jika baseline V0 hanya menjalankan pencarian ini di Layer 1, metode H1a mengevaluasi ulang seluruh 39 kandidat di keempat layer secara mandiri. Agar komputasi lebih cepat, varian H1b memakai pilihan Layer 1 sebagai jangkar, lalu di Layer 2 sampai 4 hanya mencari di kotak jendela hijau sempit di sekitarnya—sekitar 6 hingga 15 kandidat saja per layer.

2. PENJELASAN UNTUK SAYA
Mengapa rumus ACC bentuknya seperti pembagian begitu?
- P_l adalah target jumlah bit yang harus masuk ke satu layer (seperempat total pesan).
- FVAl(P_l) dan BVAl(P_l) adalah seberapa panjang antrean piksel terurut yang harus ditempuh agar terkumpul P_l piksel yang galatnya bersih (0 atau 1).
- Makin KECIL penyebutnya, berarti galat 0 dan 1 sangat rapat dan mudah ditemukan di awal antrean—sehingga nilai ACC menjadi BESAR (bagus!).
- Syarat CL(n, t) > P_l memastikan stok piksel ber-galat {0, 1} cukup; kalau citranya terlalu kasar hingga stok tak cukup, sistem otomatis lari ke mekanisme darurat (fallback) memilih pasangan yang stoknya paling banyak.
- Bedanya H1a dan H1b terlihat jelas di gambar kanan: H1a mencari di semua 39 titik abu-abu+hijau tiap layer, sedangkan H1b setelah dapat titik merah di L1 hanya memeriksa kotak hijau (|Δn| ≤ 8, |Δt| ≤ 2). Kadang titik optimal L2 atau L3 lari keluar kotak hijau (seperti berlian oranye di Baboon), itulah kompromi kecepatan vs akurasi H1b.

3. ISTILAH PENTING
- Ω (Ruang Kandidat): Tepat 39 pasangan (n, t) dengan n kelipatan 4 dari 8 sampai 40 dan t genap sampai min(floor(n/2), 10).
- ACC (Accuracy Capacity Criterion): Skor pemaksimal kepadatan galat prediksi {0, 1} dalam pemilihan pasangan (n, t).
- Fallback deterministik: Pengaman bila tidak ada satu pun dari 39 kandidat yang memenuhi kuota proksi CL > P_l.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Kenapa jendela H1b dibatasi ±8 pada n dan ±2 pada t?
  J: Karena n berjarak langkah 4 (sehingga ±8 berarti ±2 langkah grid) dan t berjarak langkah 2 (±1 langkah grid). Itu memberi jendela lokal 5x3 di sekitar jangkar L1 tanpa mengorbankan terlalu banyak waktu pencarian.

5. SUMBER DI PAPER
- Bagian III.D, Persamaan (9)–(12), dan Gambar 2(a) (main.tex baris 138–176).""",
    )

    # =========================================================================
    # SLIDE 9: BIAYA — OVERHEAD SIDE INFO & EFEKNYA PADA PSNR
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header(
        s9,
        "Biaya: Overhead Side Information & Efek PSNR",
        badge="ANALISIS BIAYA",
        subtitle="Tambahan K1 amat ringan (0 atau 4 bit), sedangkan biaya +18 bit metode H1 hampir impas pada muatan 20k.",
        footer_label="9 / 15",
    )

    add_card(
        s9, 0.65, 1.38, 4.9, 5.25,
        bg=WHITE, border_color=BORDER, border_w=1.5,
        title="Rincian Tambahan Bit Sisi (vs V0)", title_color=NAVY, title_size=15,
        body=(
            "• Aturan B + V0: +0 bit (0,0000 dB)\n"
            "• Aturan C + V0: +4 bit (indeks 1 dari 10)\n"
            "  → Penalti: −0,0040 dB (10k), −0,0001 dB (20k)\n"
            "• H1a / H1b (+A atau +B): +18 bit (24 vs 6 bit)\n"
            "  → Penalti: −0,0184 dB (10k), −0,0103 dB (20k)\n"
            "• Gabungan Penuh Aturan C + H1: +22 bit\n"
            "  → Penalti: −0,0192 dB (10k), −0,0132 dB (20k)\n\n"
            "Catatan: Metadata sisi disimpan terpisah; efek in-band dimodelkan lewat uji +20b & +32b."
        ),
        body_size=11.8, valign=MSO_ANCHOR.TOP,
    )

    add_styled_table(
        s9, 5.85, 1.38, 6.83, 3.65,
        headers=["Cakupan (+18 bit, 5 Citra Standar)", "Muatan", "Gain Kotor", "Penalti*", "Net Gain"],
        rows=[
            ["H1a (Semua 5 citra)", "10k", "+0,0449", "−0,0184", "+0,0265 dB"],
            ["H1a (Tanpa Baboon)", "10k", "+0,0280", "−0,0184", "+0,0096 dB"],
            ["H1b (Semua 5 citra)", "10k", "+0,0340", "−0,0184", "+0,0156 dB"],
            ["H1a (Semua 5 citra)", "20k", "+0,0113", "−0,0103", "+0,0010 dB"],
            ["H1b (Semua 5 citra)", "20k", "+0,0065", "−0,0103", "−0,0038 dB"],
        ],
        col_widths=[2.73, 0.85, 1.05, 1.05, 1.15],
        header_bg=NAVY,
        font_size=11,
        header_size=10.5,
        highlight_rows={0: TEAL_BG, 3: AMBER_BG, 4: RED_BG},
    )

    add_card(
        s9, 5.85, 5.25, 6.83, 1.38,
        bg=AMBER_BG, border_color=AMBER, border_w=1.4,
        title="Model Penalti Dua Titik pada V0 (+20b & +32b)", title_color=AMBER, title_size=12.5,
        body="*Penalti V0 terukur: −0,0188 / −0,0213 dB (10k) dan −0,0118 / −0,0205 dB (20k).\nPada muatan 20k, net gain H1a nyaris nol (+0,0010 dB) dan H1b sedikit negatif.",
        body_size=11.5, valign=MSO_ANCHOR.MIDDLE,
    )

    set_notes(
        s9,
        """1. NASKAH UCAP
Setiap parameter tambahan yang dipilih di sisi pengirim harus diketahui oleh sisi penerima, sehingga muncul biaya overhead side information. Pada adaptasi bobot, Aturan B membutuhkan nol bit, sedangkan Aturan C memerlukan 4 bit untuk indeks kandidat terbaik dengan penalti sangat tipis (-0,0040 dB pada 10k dan -0,0001 dB pada 20k). Pada H1, pemilihan parameter per layer menambah +18 bit biaya. Bila Aturan C dan H1 digabungkan penuh seperti Gambar 1, total overheadnya +22 bit (estimasi penalti -0,0192 dB pada 10k dan -0,0132 dB pada 20k), sehingga di muatan 20k maupun gabungan net gain C+H1 sedikit kalah efisien dibanding C+V0 saja.

2. PENJELASAN UNTUK SAYA
Mengapa bit tambahan itu menurunkan kualitas gambar (PSNR)? Karena jika bit konfigurasi (+18 atau +22 bit) ikut dititipkan ke dalam piksel tepi gambar (secara in-band), otomatis ada lebih banyak piksel yang harus digeser.
- Aturan C + V0 hanya menambah +4 bit (penalti rata-rata cuma sekitar -0,0021 dB), jauh lebih murah dibanding +18 bit H1 (atau +22 bit kalau digabung).
- Di lab, kami memodelkan efek in-band lewat dua titik uji V0 (+20 bit dan +32 bit) lalu memproyeksikan biayanya. Itulah sebabnya C+V0 unggul di net gain (+0,0679 dB vs C+H1a +0,0630 dB).

3. ISTILAH PENTING
- Side Information (Metadata Sisi): Data kecil berisi parameter penyisipan (lambda, n, t, ambang T, peta lokasi) agar decoder dapat bekerja identik.
- Overhead Gabungan (+22 bit): Jumlah tambahan 4 bit indeks lambda (Aturan C) dan +18 bit parameter per layer (H1) relatif terhadap baseline V0.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Kalau di 20k net gain H1 saja nyaris impas, lalu bagaimana jika H1 digabung dengan Aturan C?
  J: Secara kotor C+H1a tertinggi (+0,0792 dB), namun karena total biayanya +22 bit, net gain C+H1a (+0,0630 dB) dan C+H1b (+0,0601 dB) tetap sedikit di bawah C+V0 (+0,0679 dB).

5. SUMBER DI PAPER
- Bagian III.E, Persamaan (13)–(14), Tabel II, dan Bagian IV.D Tabel IX (final-paper/main.tex baris 180–210, 395–435).""",
    )

    # =========================================================================
    # SLIDE 10: SETUP EKSPERIMEN & KEJUJURAN PROTOKOL
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header(
        s10,
        "Setup Eksperimen & Kejujuran Protokol",
        badge="RANCANGAN UJI",
        subtitle="Diujikan pada 32 citra dari tiga kelompok dengan pembedaan jujur antara pra-registrasi dan perluasan eksternal.",
        footer_label="10 / 15",
    )

    add_card(
        s10, 0.65, 1.35, 3.8, 3.15,
        bg=WHITE, border_color=NAVY_SOFT, border_w=1.4,
        title="1. USC-SIPI Standar (5)", title_color=NAVY, title_size=15,
        body="• 512 × 512 piksel, BMP grayscale\n• Airplane, Baboon, Barbara,\n  Boat, Peppers\n• Kelompok acuan eksplorasi awal",
        body_size=12.5, valign=MSO_ANCHOR.TOP,
    )
    add_card(
        s10, 4.76, 1.35, 3.8, 3.15,
        bg=TEAL_BG, border_color=TEAL, border_w=1.8,
        title="2. USC-SIPI Konfirmasi (3)", title_color=TEAL, title_size=15,
        body="• 512 × 512 piksel, BMP (dari TIFF)\n• 5.2.08 Couple, 5.2.09 Aerial,\n  5.2.10 Stream and bridge\n• Pra-registrasi ketat: Seed 0 dibekukan pada riwayat versi terpisah sebelum Seed 1–2",
        body_size=12, valign=MSO_ANCHOR.TOP,
    )
    add_card(
        s10, 8.87, 1.35, 3.8, 3.15,
        bg=BLUE_BG, border_color=BLUE, border_w=1.8,
        title="3. Kodak Eksternal (24)", title_color=BLUE, title_size=15,
        body="• kodim01–kodim24 (PNG RGB → 8-bit grayscale ITU-R BT.601)\n• 18 buah 768×512 & 6 buah 512×768\n• Perluasan eksternal out-of-message (beku otomatis 1 skrip, bukan pra-registrasi)",
        body_size=12, valign=MSO_ANCHOR.TOP,
    )

    # Strip bawah: parameter & integritas
    add_styled_table(
        s10, 0.65, 4.75, 12.02, 2.0,
        headers=["Aspek Uji", "Konfigurasi Eksperimen", "Skala & Audit Integritas"],
        rows=[
            ["Muatan & Seed", "10.000 & 20.000 bit target (riil 9.996 / 19.996 bit) • 5 seed (0..4); evaluasi bebas-kalibrasi Aturan C pada Seed 1–4", "Uji faktor (1.920) + matriks gabungan 3×3 (2.880 evaluasi; 320 kalibrasi 20k) + ablasi & waktu"],
            ["Metrik & Audit", "PSNR (dB), SSIM, kapasitas, dan EER • Uji single-thread Intel i7-12700H", "320/320 pesan identik • 2.865/2.865 uji valid pulih 100% (EER = 0) • 64/64 cocok silang"],
        ],
        col_widths=[1.85, 5.25, 4.92],
        header_bg=NAVY,
        font_size=11,
        header_size=11,
        highlight_rows={1: SLATE_BG},
    )

    set_notes(
        s10,
        """1. NASKAH UCAP
Untuk memastikan hasil tidak hanya berlaku di segelintir citra standar, kami menguji total 32 citra dari tiga kelompok: 5 citra standar USC-SIPI, 3 citra konfirmasi USC-SIPI, dan 24 citra Kodak yang dikonversi ke grayscale ITU-R BT.601. Pengujian menggunakan dua target muatan, yaitu 10.000 dan 20.000 bit, dengan total 1.920 eksekusi utama. Penting untuk kami tekankan secara jujur: hanya 3 citra konfirmasi yang menjalani protokol pra-registrasi ketat dengan pembekuan keputusan Seed 0 di riwayat versi terpisah, sedangkan 24 citra Kodak diperlakukan sebagai perluasan eksternal out-of-message karena pembekuan lambda berjalan otomatis dalam satu skrip sebelum Seed 1 dan 2.

2. PENJELASAN UNTUK SAYA
Kenapa pembagian 5 + 3 + 24 citra dan aturan Seed 0 vs Seed 1–2 ini penting?
- Bayangkan Anda menebak nilai ujian: kalau Anda lihat soalnya dulu (Seed 0) baru menentukan aturan, itu bisa dituding menghafal soal.
- Di 3 citra konfirmasi, kami "mengunci jawaban" Aturan C berdasarkan Seed 0 dan mencatatnya secara terpisah dulu sebelum menguji Seed 1 dan Seed 2—itulah pra-registrasi ketat (luar-sampel sejati).
- Di 24 citra Kodak, skrip komputer otomatis mencari lambda* di Seed 0 lalu langsung mengujinya di Seed 1 dan Seed 2. Walaupun Seed 1 dan Seed 2 berisi pesan acak yang benar-benar baru (out-of-message), karena tidak ada jeda penguncian manual seperti citra konfirmasi, kami bersikap transparan dan menyebut Kodak sebagai perluasan eksternal out-of-message.
- Audit integritas kami memastikan seluruh 960 uji H1 bisa kembali 100% identik ke gambar asli (EER = 0).

3. ISTILAH PENTING
- Seed Acak: Bilangan pemicu generator pesan acak agar tiap percobaan membawa deretan bit rahasia yang berbeda dan dapat diulang.
- Out-of-Message: Evaluasi memakai pesan rahasia baru (Seed 1–2) yang berbeda dari pesan yang dipakai saat menentukan parameter (Seed 0).
- ITU-R BT.601: Rumus standar internasional untuk mengubah gambar berwarna RGB menjadi intensitas abu-abu 8-bit.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Kenapa Kodak dikonversi ke grayscale dulu, tidak langsung per kanal warna R, G, B?
  J: Karena metode acuan MAF-PPVO [5] dirancang untuk citra grayscale 8-bit. Konversi BT.601 menyamakan perlakuan antar-dataset agar sebanding dengan USC-SIPI.

5. SUMBER DI PAPER
- Bagian IV.A Setup Eksperimen (main.tex baris 245–251) dan Tabel Penyelarasan di docs/KODAK_AND_UNIFIED_RESULTS.md.""",
    )

    # =========================================================================
    # SLIDE 11: HASIL K1 (LAMBDA) — AGREGAT 32 CITRA & KASUS USC-SIPI
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    add_header(
        s11,
        "Hasil K1 (λ): Agregat 32 Citra & Lingkup USC-SIPI",
        badge="HASIL K1 (10k S1–2)",
        subtitle="Pada 32 citra, Aturan C unggul atas Aturan B; klaim 'B positif 8/8' hanya berlaku di USC-SIPI dan melemah di Kodak.",
        footer_label="11 / 15",
    )

    add_styled_table(
        s11, 0.55, 1.25, 12.23, 2.28,
        headers=[
            "Cakupan (Seed 1–2)",
            "Aturan B (0 bit)",
            "Menang/Kalah/Imbang B",
            "Aturan C (4 bit)",
            "Net C (−0,004)",
            "Selisih C − B",
        ],
        rows=[
            ["Gabungan-32 (N=32)", "+0,0377 dB", "21 / 4 / 7 (p = 4,60×10⁻³)", "+0,0728 dB (25/2/5)", "+0,0688 dB", "+0,0351 dB (p = 3,51×10⁻³)"],
            ["Kodak-24 (N=24)", "+0,0145 dB", "13 / 4 / 7 (p = 0,0984)", "+0,0544 dB (17/2/5)", "+0,0504 dB", "+0,0399 dB (p = 6,58×10⁻³)"],
            ["USC-SIPI-5 / Konf.-3 (N=8)", "+0,0341 / +0,2298 dB", "8/8 positif (tanpa 5.2.10: +0,0340)", "+0,0603 / +0,2411 dB", "+0,0563 / +0,2371", "+0,0262 / +0,0113 dB"],
        ],
        col_widths=[2.55, 1.85, 2.45, 2.0, 1.48, 1.9],
        header_bg=NAVY,
        font_size=10,
        header_size=10,
        highlight_rows={0: BLUE_BG, 1: AMBER_BG},
    )

    add_picture_fit(s11, ASSETS_DIR / "fig_lambda_sensitivity.png", 0.55, 3.68, 12.23, 3.30, frame_bg=WHITE)

    set_notes(
        s11,
        """1. NASKAH UCAP
Tabel atas merangkum hasil K1 pada pesan baru Seed 1 dan 2 lintas seluruh 32 citra. Secara agregat, Aturan C tampil paling kuat dengan rata-rata gain +0,0728 dB atau estimasi bersih +0,0688 dB, dan mengungguli Aturan B sebesar +0,0351 dB. Yang sangat penting dilaporkan secara jujur adalah perbedaan cakupan dataset: klaim bahwa Aturan B selalu positif 8 dari 8 citra hanya berlaku di lingkup 8 citra USC-SIPI. Saat diperluas ke 24 citra Kodak yang jauh lebih heterogen, Aturan B melemah menjadi +0,0145 dB dan turun pada 4 citra, sementara Aturan C tetap unggul signifikan karena bisa menyesuaikan bobot ekstrem untuk citra seperti kodim24.

2. PENJELASAN UNTUK SAYA
Mengapa di awal riset Aturan B terlihat sempurna (positif 8/8 citra), lalu berubah ceritanya setelah 24 citra Kodak masuk?
- Di 8 citra USC-SIPI (lihat grafik bawah: hampir semua garis naik di titik Aturan B dibanding Baseline A di paling kanan, terutama lonjakan +0,621 dB di 5.2.10), menaikkan bobot tekstur (lambda_3) memang pas.
- Tapi ketika diuji ke 24 foto alami Kodak, isi fotonya bermacam-macam: ada potret halus, gedung, laut, dinding batu. Akibatnya pada 4 citra Kodak Aturan B justru turun (paling dalam -0,0580 dB di kodim04), dan secara statistik pada Kodak saja Aturan B tidak signifikan (p = 0,0984).
- Di situlah nilai Aturan C bersinar: pada Kodak-24, Aturan C mencetak +0,0544 dB (+0,0504 dB net) dengan p = 1,91 x 10^-5. Jadi narasi kita jujur: Aturan B = opsi 0-bit aman secara rata-rata 32 citra tetapi tidak universal; Aturan C = unggul adaptif lintas keragaman citra.

3. ISTILAH PENTING
- p_W (Wilcoxon Signed-Rank Test): Uji statistik non-parametrik untuk mengecek apakah selisih antar dua metode pada citra berpasangan bermakna nyata (umumnya p < 0,05).
- Argmax Match: Seberapa sering bobot pilihan Seed 0 tetap menjadi juara #1 di Seed 1 atau Seed 2 (tercapai 29 dari 64 pasang citra-seed di 32 citra).

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Apakah Aturan B gagal di Kodak karena metodenya salah?
  J: Tidak salah, justru temuan ini membuktikan inti argumen K1: satu bobot tetap apa pun (termasuk Baseline A yang rata-rata peringkatnya 7,42/10 di Kodak, maupun Aturan B) tidak bisa optimal untuk semua citra alami. Citra yang sangat heterogen butuh adaptasi per citra (Aturan C).
- T: Kenapa rata-rata 3 citra konfirmasi melonjak tinggi ke +0,2298 dB?
  J: Itu ditarik oleh satu citra ekstrem yaitu 5.2.10 Stream and bridge (+0,6214 dB pada B dan +0,6530 dB pada C). Tanpa 5.2.10, dua citra lain tetap moderat di +0,0340 dB (B) dan +0,0351 dB (C).

5. SUMBER DI PAPER
- Bagian IV.B, Tabel IV, dan Gambar 3 (fig_lambda_sensitivity.pdf, main.tex baris 253–301).""",
    )

    # =========================================================================
    # SLIDE 12: HASIL K2 (H1) — GAIN KECIL KONSISTEN & EFISIENSI WAKTU
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    add_header(
        s12,
        "Hasil H1 & Matriks Terpadu 3×3 (Alur Gambar 1)",
        badge="HASIL H1 & GABUNGAN",
        subtitle="H1 positif tipis; gabungan C+H1a tertinggi kotor (+0,0792 dB), namun C+V0 tertinggi net (+0,0679 dB, 30/0/2 citra).",
        footer_label="12 / 15",
    )

    # Kiri atas: Ringkas H1 & kombinasi utama (Seed 1-4 out-of-message)
    add_styled_table(
        s12, 0.55, 1.25, 6.80, 2.38,
        headers=["Skema (ALL_32, S1–4)", "Δ Kotor", "Penalti", "Net Gain", "Citra (n=32)"],
        rows=[
            ["A+H1a / A+H1b (+18b)", "+0,0185 / +0,0145", "−0,0144", "+0,0041 / +0,0002", "27/3/2 | 27/2/3"],
            ["B+V0 / B+H1b (252/256)", "+0,0337 / +0,0510", "0 / −0,0144", "+0,0337 / +0,0366", "22/7/3 | 26/5/1"],
            ["C+V0 (+4b)", "+0,0699 dB", "−0,0021", "+0,0679 dB", "30/0/2 (1,86×10⁻⁹)"],
            ["C+H1a / C+H1b (+22b)", "+0,0792 / +0,0764", "−0,0162", "+0,0630 / +0,0601", "30/1/1 (2,79×10⁻⁹)"],
        ],
        col_widths=[1.92, 1.44, 0.90, 1.32, 1.22],
        header_bg=NAVY,
        font_size=8.8,
        header_size=9.2,
        highlight_rows={2: BLUE_BG, 3: TEAL_BG},
    )

    # Kanan atas: Grafik batang waktu pencarian t_search bersih (buatan native)
    t_card = add_card(
        s12, 7.52, 1.25, 5.26, 2.38,
        bg=WHITE, border_color=BORDER, border_w=1.2,
        title="Waktu Pencarian t_search (Single-Thread / 150 Run)",
        title_color=NAVY, title_size=11.5,
    )
    bars = [
        ("V0", 0.5299, "0,5299 s  (0,595 s)", SLATE_BG, NAVY_SOFT),
        ("H1b", 1.5714, "1,5714 s (1,791 s) • Hemat 23,4%–24,7%", TEAL_BG, TEAL),
        ("H1a", 2.0869, "2,0869 s (2,338 s) • 3,94× V0", BLUE_BG, BLUE),
    ]
    by = 1.75
    for label, val, txt, _, bar_col in bars:
        lbl = s12.shapes.add_textbox(Inches(7.65), Inches(by), Inches(0.55), Inches(0.45))
        ltf = lbl.text_frame
        ltf.margin_left = ltf.margin_top = 0
        ltf.vertical_anchor = MSO_ANCHOR.MIDDLE
        lp = ltf.paragraphs[0]
        lr = lp.add_run()
        lr.text = label
        lr.font.name = FONT_MAIN
        lr.font.size = Pt(11)
        lr.font.bold = True
        lr.font.color.rgb = INK

        bw = max(0.32, 1.85 * (val / 2.0869))
        bshape = s12.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.22), Inches(by + 0.06), Inches(bw), Inches(0.32))
        try:
            bshape.adjustments[0] = 0.15
        except Exception:
            pass
        bshape.fill.solid()
        bshape.fill.fore_color.rgb = bar_col
        bshape.line.fill.background()

        vt = s12.shapes.add_textbox(Inches(8.30 + bw), Inches(by), Inches(12.72 - (8.30 + bw)), Inches(0.45))
        vtf = vt.text_frame
        vtf.word_wrap = True
        vtf.margin_left = vtf.margin_top = 0
        vtf.vertical_anchor = MSO_ANCHOR.MIDDLE
        vp = vtf.paragraphs[0]
        vr = vp.add_run()
        vr.text = txt
        vr.font.name = FONT_MAIN
        vr.font.size = Pt(9.2)
        vr.font.bold = (label == "H1b")
        vr.font.color.rgb = TEAL if label == "H1b" else INK
        by += 0.56

    # Bawah: Gambar lintasan parameter L1-L4
    add_picture_fit(s12, ASSETS_DIR / "fig_layer_param_trajectories.png", 0.55, 3.78, 12.23, 3.12, frame_bg=WHITE)

    set_notes(
        s12,
        """1. NASKAH UCAP
Pada pengujian H1 maupun matriks terpadu 3×3 sesuai Gambar 1 (Seed 1–4 bebas kebocoran), dua temuan penting terlihat jelas. Pertama, kombinasi penuh C+H1a mencapai kenaikan kotor tertinggi (+0,0792 dB; 30/1/1 citra) dengan C+H1b di +0,0764 dB sambil memotong waktu pencarian 23,4 hingga 24,7 persen. Namun setelah dikurangi proyeksi penalti gabungan +22 bit (-0,0162 dB rata-rata), net gain tertinggi tetap dipegang oleh C+V0 sebesar +0,0679 dB (30/0/2 citra, tanpa satu citra pun yang turun). Kedua, seluruh varian Aturan B gagal kapasitas di Baboon 20k (252/256 valid), sedangkan Aturan C lolos 100 persen.

2. PENJELASAN UNTUK SAYA
Slide ini sekarang menjawab pertanyaan paling krusial: "Gambar 1 menggabungkan adaptasi lambda dan H1 sekaligus—bagaimana hasil gabungannya di 32 citra?"
- Jawabannya terang benderang di tabel kiri atas (lihat rincian lengkap di Backup B8):
  1) Kalau melihat skor KOTOR, C+H1a menang (+0,0792 dB vs C+V0 +0,0699 dB). Jadi H1 memang menambah sedikit gain (+0,0093 dB) di atas Aturan C.
  2) TAPI kalau sudah dipotong biaya bit tambahan (+4 bit untuk C+V0 vs +22 bit untuk C+H1a), net gain C+V0 (+0,0679 dB) justru mengungguli C+H1a (+0,0630 dB) dan C+H1b (+0,0601 dB)!
  3) Selain itu, ketika Aturan B diuji di muatan 20.000 bit, ia gagal memuat di Baboon 20k (sehingga valid cuma 252/256), sedangkan C+V0, C+H1a, dan C+H1b lolos 256/256.
- Grafik lintasan di bawah tetap menunjukkan alasan mekanistiknya: parameter optimal per layer memang bergeser, namun tambahan +18 bit H1 lebih berat daripada manfaat bersihnya saat Aturan C sudah aktif.

3. ISTILAH PENTING
- Matriks Terpadu 3×3: Uji faktorial penuh menggabungkan {Baseline A, Aturan B, Aturan C} × {V0, H1a, H1b} pada 32 citra × 2 muatan × 5 seed (evaluasi bebas-kalibrasi di Seed 1–4).
- Cost-Benefit Net Gain: Kenaikan PSNR kotor dikurangi proyeksi penalti overhead bit sisi in-band.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Apakah H1 berarti tidak berguna jika digabung dengan Aturan C?
  J: Secara bersih rata-rata 32 citra, penambahan H1 memang kalah efisien dibanding C+V0 saja (tambahan kotor +0,0093 dB pada C+H1a vs tambahan penalti sekitar -0,0141 dB). Nilai H1 terutama terlihat di analisis mekanistik dan pada citra bertekstur tertentu seperti Baboon 10k atau kodim15 20k.

5. SUMBER DI PAPER
- Bagian IV.C–D, Tabel V, Tabel VI, Tabel IX, dan Gambar 4 (main.tex baris 300–435).""",
    )

    # =========================================================================
    # SLIDE 13: KETERBATASAN PENELITIAN (JUJUR)
    # =========================================================================
    s13 = prs.slides.add_slide(blank)
    add_header(
        s13,
        "Keterbatasan Penelitian (Jujur)",
        badge="BATASAN & RUANG LINGKUP",
        subtitle="Empat batasan teknis dan cakupan uji yang teridentifikasi secara transparan dari evaluasi 32 citra.",
        footer_label="13 / 15",
    )

    cards_13 = [
        (0.65, 1.40, RED_BG, RED, "1. Efek H1 Kecil & Penalti Gabungan +22 Bit",
         "• Penambahan H1 (+18 bit) menurunkan net gain C+H1a (+0,0630) & C+H1b (+0,0601) sedikit di bawah C+V0 (+0,0679 dB).\n• Biaya pencarian H1a 3,94× V0; side info masih di luar piksel."),
        (6.88, 1.40, AMBER_BG, AMBER, "2. Batas Kapasitas Aturan B & Piksel Jenuh",
         "• Aturan B (λ₂ = 0,20) gagal muat di Baboon 20k (0/5 seed pada B+V0/H1a/H1b); H1 fallback 45/45.\n• kodim20 punya 61.484 piksel 255 (≈15,6%) membatasi lantai PSNR."),
        (0.65, 4.18, BLUE_BG, BLUE, "3. Biaya & Sensitivitas 1-Seed Aturan C",
         "• Kalibrasi Seed 0 membutuhkan 10× eksekusi encoder.\n• Peka derau pesan pada sebaran sempit (Aerial 5.2.09: +0,0046 dB; Seed 1: −0,0069 dB)."),
        (6.88, 4.18, SLATE_BG, NAVY_SOFT, "4. Ruang Lingkup Spasial Lossless",
         "• Hanya diuji pada domain spasial tanpa gangguan kanal.\n• Belum menguji distorsi histogram/PDF, kompresi lossy, steganalisis, atau BOSSbase/BOWS-2."),
    ]
    for cx, cy, cbg, cbd, ct, cb in cards_13:
        add_card(
            s13, cx, cy, 5.80, 2.52,
            bg=cbg, border_color=cbd, border_w=1.5,
            title=ct, title_color=cbd, title_size=14.5,
            body=cb, body_color=INK, body_size=12,
            valign=MSO_ANCHOR.TOP,
        )

    set_notes(
        s13,
        """1. NASKAH UCAP
Secara jujur, evaluasi penuh 32 citra menunjukkan lima batasan utama. Pertama, tambahan H1 (+18 bit) membuat biaya gabungan Aturan C dan H1 menjadi +22 bit sehingga net gain C+H1a (+0,0630 dB) dan C+H1b (+0,0601 dB) turun tipis di bawah C+V0 (+0,0679 dB), di samping metadata sisi masih di luar piksel. Kedua, pada Baboon 20k, Aturan B gagal kapasitas (0/5 seed pada B+V0, B+H1a, B+H1b) dan H1 kembali ke V0 via fallback, sedangkan kodim20 dibatasi Location Map. Ketiga, Aturan C butuh 10 kali eksekusi encoder saat kalibrasi Seed 0 dan peka derau 1-seed di Aerial. Terakhir, uji terbatas pada domain spasial lossless.

2. PENJELASAN UNTUK SAYA
Tambahan temuan penting dari uji gabungan penuh 2.880 run ada di poin 1, 2, dan 3:
1) Mengapa Aturan B gagal muat di Baboon 20k? Karena Aturan B menurunkan bobot selisih prediksi (lambda_2) dari 0,40 ke 0,20, sehingga stok piksel galat kecil pada gambar bertekstur ekstrem seperti Baboon tak cukup menampung 20.000 bit (kapasitas = 0). Sebaliknya Aturan C lolos 100% karena di Seed 0 ia hanya boleh memilih kandidat yang berkapasitas penuh!
2) Aturan C juga harus diakui jujur membutuhkan 10× proses penyisipan pada pesan uji Seed 0 untuk memilih bobot terbaiknya—ini cocok sebagai bukti konsep, bukan solusi real-time sebelum diganti prediktor berbasis fitur citra cover.
3) Soal kodim20 dan domain spasial lossless: tetap sama seperti dijelaskan di paper.

3. ISTILAH PENTING
- Gagal Kapasitas Baboon 20k (0/5 Seed): Pada Aturan B (λ₂ = 0,20), seluruh varian B+V0, B+H1a, dan B+H1b tidak sanggup menampung 19.996 bit di Baboon.
- Overhead Kalibrasi 10×: Biaya komputasi awal Aturan C karena menguji kesepuluh kombinasi pada Seed 0 sebelum menentukan λ*.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Jika Baboon 20k Aturan B gagal, mengapa tidak masuk rata-rata B?
  J: Untuk keadilan statistik, kami membandingkan memakai matched delta hanya pada kasus yang sama-sama lolos (252/256 uji out-of-message), sekaligus melaporkan kegagalan 0/5 pada Baboon 20k secara terbuka di tabel dan keterbatasan.

5. SUMBER DI PAPER
- Bagian IV.D (Tabel IX) dan Bagian IV.G Pembahasan & Keterbatasan (final-paper/main.tex baris 395–435, 503).""",
    )

    # =========================================================================
    # SLIDE 14: KESIMPULAN + ARAH LANJUT (MAKS. 3 POIN, MAKS. 3 ANGKA)
    # =========================================================================
    s14 = prs.slides.add_slide(blank)
    add_header(
        s14,
        "Kesimpulan & Arah Lanjut",
        badge="PENUTUP INTI",
        subtitle="Adaptasi bobot berdasar karakter citra memberi dampak terbesar dibanding optimasi ukuran konteks antar-layer.",
        footer_label="",
    )

    # Catatan kepatuhan aturan Slide 14: MAKS. 3 POIN, MAKS. 3 ANGKA TOTAL pada seluruh teks slide!
    # Tiga angka yang dipakai: +0,0679 dB | +0,0792 dB | +0,0337 dB (hindari angka lain termasuk nomor 1, 2, 3!)
    concl = [
        (0.65, BLUE_BG, BLUE, "C+V0 Terbaik Secara Cost-Benefit", "+0,0679 dB", "Estimasi net lintas citra uji;\nmenang atau imbang di seluruh\ncitra tanpa gagal kapasitas."),
        (4.76, TEAL_BG, TEAL, "Gabungan Penuh Tertinggi Kotor", "+0,0792 dB", "Capaian kotor C+H1a,\nnamun biaya tambah membuat nilai\nbersihnya di bawah C+V0."),
        (8.87, SLATE_BG, NAVY_SOFT, "Aturan B Opsi Tanpa Tambah Bit", "+0,0337 dB", "Rata-rata pada kasus valid,\nnamun gagal muat pada tekstur\nsangat kasar di muatan tinggi."),
    ]
    for cx, bg, bd, title, num_str, desc in concl:
        card = add_card(
            s14, cx, 1.38, 3.81, 3.55,
            bg=bg, border_color=bd, border_w=1.8,
            title=title, title_color=bd, title_size=14.5,
        )
        # Angka sorotan besar (tepat 1 angka per kartu = total 3 angka di seluruh slide)
        ntb = s14.shapes.add_textbox(Inches(cx + 0.16), Inches(2.05), Inches(3.49), Inches(0.85))
        ntf = ntb.text_frame
        ntf.vertical_anchor = MSO_ANCHOR.MIDDLE
        np_ = ntf.paragraphs[0]
        np_.alignment = PP_ALIGN.CENTER
        nr = np_.add_run()
        nr.text = num_str
        nr.font.name = FONT_MAIN
        nr.font.size = Pt(30)
        nr.font.bold = True
        nr.font.color.rgb = NAVY

        dtb = s14.shapes.add_textbox(Inches(cx + 0.18), Inches(2.98), Inches(3.45), Inches(1.75))
        dtf = dtb.text_frame
        dtf.word_wrap = True
        dp = dtf.paragraphs[0]
        dp.alignment = PP_ALIGN.CENTER
        dr = dp.add_run()
        dr.text = desc
        dr.font.name = FONT_MAIN
        dr.font.size = Pt(12.5)
        dr.font.color.rgb = INK

    add_card(
        s14, 0.65, 5.20, 12.03, 1.48,
        bg=AMBER_BG, border_color=AMBER, border_w=1.5,
        title="Arah Penelitian Lanjut", title_color=AMBER, title_size=14,
        body="• Memprediksi bobot adaptif langsung dari fitur citra cover tanpa fase kalibrasi awal.\n• Mengintegrasikan metadata sisi penuh ke dalam piksel tepi serta menguji ketahanan dan steganalisis pada korpus skala ribuan citra.",
        body_size=12.5, valign=MSO_ANCHOR.MIDDLE,
    )

    set_notes(
        s14,
        """1. NASKAH UCAP
Sebagai kesimpulan dari evaluasi faktorial penuh 3×3 lintas 32 citra pada kedua muatan, ada tiga temuan utama. Pertama, berdasarkan rasio biaya-manfaat terbaik adalah C+V0 dengan estimasi peningkatan bersih +0,0679 dB serta menang atau imbang di seluruh 32 citra tanpa kegagalan kapasitas. Kedua, kombinasi penuh C+H1a meraih kenaikan kotor tertinggi (+0,0792 dB), namun tambahan biaya 18 bit membuatnya lebih rendah secara bersih dibanding C+V0. Ketiga, Aturan B memberi opsi nol bit rata-rata +0,0337 dB pada kasus valid, namun melemah di Kodak dan gagal memuat beban tinggi pada Baboon 20k. Ke depan, fokus diarahkan pada prediksi bobot langsung dari fitur cover dan integrasi in-band penuh.

2. PENJELASAN UNTUK SAYA
Tiga angka utama yang wajib diingat dari kesimpulan terpadu sekarang adalah:
- +0,0679 dB = juara cost-benefit (C+V0, menang/imbang 30/0/2 citra, biaya hanya +4 bit).
- +0,0792 dB = juara kotor (C+H1a, tapi bersihnya +0,0630 dB karena penalti +22 bit).
- +0,0337 dB = Aturan B+V0 pada kasus valid (tapi gagal di Baboon 20k dan lemah di Kodak).

3. ISTILAH PENTING
- Net Gain C+V0 (+0,0679 dB): Kenaikan kotor +0,0699 dB dikurangi proyeksi penalti rata-rata 4 bit (-0,0021 dB).

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Jadi konfigurasi mana yang akhirnya direkomendasikan dari arsitektur Gambar 1?
  J: Untuk efisiensi bersih terbaik: Aturan C + V0; untuk kualitas kotor maksimum bila side info di luar piksel: Aturan C + H1a/H1b; sedangkan untuk opsi nol bit pada muatan moderat non-ekstrem: Aturan B.

5. SUMBER DI PAPER
- Bagian IV.D (Tabel IX) dan Bagian IV.G (final-paper/main.tex baris 395–435, 503).""",
    )

    # =========================================================================
    # SLIDE 15: PENUTUP / TANYA JAWAB
    # =========================================================================
    s15 = prs.slides.add_slide(blank)
    set_slide_bg(s15, NAVY)

    acc15 = s15.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(5.9), Inches(2.15), Inches(1.5), Inches(0.07))
    acc15.fill.solid()
    acc15.fill.fore_color.rgb = RGBColor(0x38, 0xBD, 0xF8)
    acc15.line.fill.background()

    tb15 = s15.shapes.add_textbox(Inches(1.0), Inches(2.45), Inches(11.33), Inches(1.7))
    tf15 = tb15.text_frame
    tf15.word_wrap = True
    p15 = tf15.paragraphs[0]
    p15.alignment = PP_ALIGN.CENTER
    p15.space_after = Pt(12)
    r15 = p15.add_run()
    r15.text = "Terima Kasih — Sesi Tanya Jawab"
    r15.font.name = FONT_MAIN
    r15.font.size = Pt(38)
    r15.font.bold = True
    r15.font.color.rgb = WHITE

    p15b = tf15.add_paragraph()
    p15b.alignment = PP_ALIGN.CENTER
    r15b = p15b.add_run()
    r15b.text = "Abdurrahman Mubarak  •  Departemen Teknik Informatika, ITS"
    r15b.font.name = FONT_MAIN
    r15b.font.size = Pt(16)
    r15b.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    cue = slide_cue = s15.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.4), Inches(5.35), Inches(10.53), Inches(0.95))
    try:
        cue.adjustments[0] = 0.08
    except Exception:
        pass
    cue.fill.solid()
    cue.fill.fore_color.rgb = NAVY_SOFT
    cue.line.color.rgb = RGBColor(0x38, 0xBD, 0xF8)
    cue.line.width = Pt(1.0)
    ctf = cue.text_frame
    ctf.word_wrap = True
    ctf.vertical_anchor = MSO_ANCHOR.MIDDLE
    cp = ctf.paragraphs[0]
    cp.alignment = PP_ALIGN.CENTER
    cr = cp.add_run()
    cr.text = "Slide Backup (B1–B8): B1 Glosarium • B2 Decoder • B3 Contoh • B4 Statistik • B5 Ablasi • B6 [5] • B7 Kodak • B8 Matriks 3×3"
    cr.font.name = FONT_MAIN
    cr.font.size = Pt(12.5)
    cr.font.color.rgb = RGBColor(0xBA, 0xE6, 0xFD)

    set_notes(
        s15,
        """1. NASKAH UCAP
Demikian pemaparan penelitian kami. Seluruh pengujian menunjukkan jaminan pemulihan 100 persen tanpa galat di semua skenario, dengan kontribusi terkuat pada adaptasi bobot multi-atribut Aturan C serta tren peningkatan moderat pada optimasi parameter antar-layer H1. Terima kasih atas perhatian Bapak/Ibu Dosen, saya siap menerima pertanyaan dan masukan.

2. PENJELASAN UNTUK SAYA
Saat masuk ke sesi tanya jawab, tetap tenang dan gunakan slide backup B1–B7 di belakang slide ini kalau dosen menanyakan detail teknis:
- Kalau ditanya "Bagaimana cara kerja decoder?", loncat ke Slide B2.
- Kalau ditanya contoh hitungan angka nyatanya, loncat ke Slide B3.
- Kalau ditanya soal uji statistik, pseudo-replication, atau Bonferroni, loncat ke Slide B4.
- Kalau ditanya kontribusi komponen (ablasi) atau perbandingan dengan paper [5], loncat ke Slide B5 atau B6.
- Kalau ditanya foto Kodak mana yang paling unik atau kenapa kodim20 aneh, loncat ke Slide B7.

3. ISTILAH PENTING
- Slide Backup: Slide cadangan setelah penutup yang hanya ditampilkan apabila ditanyakan saat diskusi.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Apa yang paling perlu diperbaiki sebelum naskah paper ini dikumpulkan lengkap?
  J: Menuntaskan penulisan Bab I (Pendahuluan), Bab II (Penelitian Terkait), Abstrak, dan Bab V (Kesimpulan) menyusul persetujuan akhir isi Bab III dan IV.

5. SUMBER DI PAPER
- Ringkasan struktur seluruh berkas di draft-paper/main.tex dan draft-paper/bahan_suplemen.md.""",
    )

    # =========================================================================
    # BACKUP B1: GLOSARIUM ISTILAH
    # =========================================================================
    b1 = prs.slides.add_slide(blank)
    add_header(
        b1,
        "Glosarium Istilah Inti",
        badge="BACKUP B1",
        subtitle="Definisi ringkas 14 istilah utama yang digunakan dalam paper dan presentasi.",
        is_backup=True,
        footer_label="BACKUP B1",
    )

    left_terms = [
        ["RDH", "Penyisipan pesan di citra yang memulihkan citra asli 100% tanpa galat."],
        ["PVO", "Prediksi berbasis pengurutan nilai piksel blok pada nilai min/maks [2]."],
        ["PPVO", "Perluasan PVO yang memprediksi langsung tiap piksel dari tetangga [4]."],
        ["PSNR", "Ukuran kesamaan piksel citra stego vs asli dalam desibel (dB)."],
        ["SSIM", "Indeks kemiripan struktur citra antara citra stego dan asli (0–1)."],
        ["bpp", "Kepadatan muatan pesan rata-rata dalam satuan bit per piksel."],
        ["λ (Lambda)", "Bobot kepercayaan tiga atribut konteks (total = 1,0)."],
    ]
    right_terms = [
        ["n", "Banyaknya piksel tetangga konteks terpilih (8 s.d. 40)."],
        ["t", "Jumlah piksel ekstrem ujung untuk menghitung batas [xl, xu]."],
        ["ACC", "Skor kepadatan galat {0, 1} untuk memilih pasangan optimal (n*, t*)."],
        ["CPM", "Kompleksitas rata-rata konteks (CP_M) sebagai kunci penyaringan ambang T*."],
        ["Layer", "Salah satu dari 4 kisi posisi piksel yang saling lepas pada blok 2×2."],
        ["Side Info", "Metadata konfigurasi (λ, parameter layer, LM) agar dekoder sinkron."],
        ["Bonferroni", "Koreksi ambang α uji statistik (α_adj = 0,05/2 = 0,025) cegah positif palsu."],
    ]
    add_styled_table(
        b1, 0.55, 1.32, 5.95, 5.45,
        headers=["Istilah", "Arti Singkat"],
        rows=left_terms,
        col_widths=[1.35, 4.60],
        header_bg=NAVY,
        font_size=10.5,
        header_size=11,
    )
    add_styled_table(
        b1, 6.83, 1.32, 5.95, 5.45,
        headers=["Istilah", "Arti Singkat"],
        rows=right_terms,
        col_widths=[1.45, 4.50],
        header_bg=NAVY,
        font_size=10.5,
        header_size=11,
    )

    set_notes(
        b1,
        """1. NASKAH UCAP
Slide backup ini merangkum 14 istilah utama penelitian kami dalam kalimat singkat, mulai dari konsep dasar RDH, PVO, dan PPVO hingga parameter adaptasi seperti lambda, n, t, skor ACC, dan koreksi Bonferroni. Silakan Bapak/Ibu Dosen merujuk jika diperlukan klarifikasi definisi tertentu.

2. PENJELASAN UNTUK SAYA
Halaman ini adalah "kamus kilat" Anda saat ditanya dosen:
- PSNR & SSIM: makin tinggi nilainya berarti kualitas gambar stego makin mirip gambar asli (PSNR > 50 dB nyaris mustahil dibedakan mata).
- bpp: pada gambar 512x512 (262.144 piksel), 10.000 bit = 10.000 / 262.144 = 0,0381 bpp; pada Kodak (393.216 piksel), 10.000 bit = 0,0254 bpp.
- ACC memilih (n*, t*); sedangkan CPM dipakai menentukan piksel mana yang cukup mulus (≤ T*) untuk disisipi duluan.

3. ISTILAH PENTING
- EER (Extraction Error Rate): Laju kesalahan saat mengambil pesan kembali (pada semua uji kami EER = 0).

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Apa beda CPM dengan theta (ϑ)?
  J: Theta (ϑ) mengukur kekasaran lokal satu piksel di jendela 5x5, sedangkan CPM (CP_M) adalah rata-rata kekasaran piksel target beserta n piksel konteks terpilihnya.

5. SUMBER DI PAPER
- Bagian III.B–E dan IV.C (main.tex baris 72–210, 353).""",
    )

    # =========================================================================
    # BACKUP B2: ALUR DECODER — MENGAPA PEMULIHAN 100% BISA DIJAMIN
    # =========================================================================
    b2 = prs.slides.add_slide(blank)
    add_header(
        b2,
        "Alur Decoder: Jaminan Pemulihan Eksak 100%",
        badge="BACKUP B2",
        subtitle="Urutan terbalik antar-layer dan dekode mundur menjaga 16 tetangga serta L = 40 konteks selalu identik.",
        is_backup=True,
        footer_label="BACKUP B2",
    )

    dec_cards = [
        ("1. Urutan Layer Terbalik", "Mulai dari l = 4 turun ke l = 1.\nMuat λ & metadata layer\n(n*_l, t*_l, T*_l, a, last, M*_l)."),
        ("2. 16 Tetangga Tetap Asli", "Ekstrak 16 tetangga pada L_l.\nKarena 3 layer lain sudah/belum\nterubah, nilai x̂, ϑ, F(x) identik."),
        ("3. Dekode Mundur L = 40", "Pindai i = last_l turun ke 1.\n40 piksel konteks di belakangnya\nsudah pulih → J_λ & CP_M sama persis."),
        ("4. Balik 2D PEH & LM", "Ambil K_pair pasangan akhir & balik\ngeser SS (e ← e' − 1), tarik bit\npesan M_l, lalu pulihkan 0/255 via LM."),
    ]
    dx = 0.55
    for idx, (dt, db) in enumerate(dec_cards):
        add_card(
            b2, dx, 1.55, 2.72, 3.35,
            bg=TEAL_BG if idx == 3 else WHITE, border_color=TEAL if idx == 3 else NAVY_SOFT, border_w=1.5,
            title=dt, title_color=TEAL if idx == 3 else NAVY, title_size=14,
            body=db, body_color=INK, body_size=12,
            valign=MSO_ANCHOR.MIDDLE,
        )
        if idx < 3:
            add_arrow_right(b2, dx + 2.81, 3.05, w=0.32, h=0.28, color=NAVY_SOFT)
        dx += 3.17

    add_card(
        b2, 0.55, 5.25, 12.23, 1.35,
        bg=BLUE_BG, border_color=BLUE, border_w=1.5,
        title="Bukti Verifikasi Eksperimen", title_color=BLUE, title_size=14,
        body="Seluruh 960 dari 960 eksekusi H1 (32 citra × 2 muatan × 5 seed × 3 metode) memenuhi kapasitas penuh dan memulihkan citra identik 100% (EER = 0).",
        body_size=13, valign=MSO_ANCHOR.MIDDLE,
    )

    set_notes(
        b2,
        """1. NASKAH UCAP
Slide ini menjelaskan secara ringkas mengapa sisi penerima atau decoder dapat menjamin pemulihan citra asli 100 persen tanpa galat. Kuncinya ada dua: pertama, urutan eksekusi antar-layer dibalik dari Layer 4 ke Layer 1 sehingga 16 tetangga tiap piksel selalu sama persis seperti saat penyisipan; kedua, di dalam setiap sub-sekuens, dekoder memindai mundur dari indeks terakhir ke indeks pertama sehingga 40 kandidat konteks di belakang piksel target selalu sudah dipulihkan sebelum dipakai. Setelah tabel pemetaan 2D dibalik dan Location Map memulihkan piksel 0 dan 255, citra pulih eksak dengan EER = 0 pada semua 960 uji.

2. PENJELASAN UNTUK SAYA
Mengapa harus "dekode mundur" (dari indeks terakhir back to 1)?
- Di sisi pengirim (encoder), piksel nomor 1 memilih konteksnya dari 40 piksel SESUDAHNYA (nomor 2..41). Baru setelah selesai, pengirim maju mengubah piksel 2, 3, dst.
- Berarti saat piksel 1 diubah, piksel 2..41 belum diubah saat itu! Namun sesudah pengirim jalan terus sampai selesai, piksel 2..41 ikut berubah.
- Nah, kalau penerima membongkarnya mulai dari PIKSEL PALING BELAKANG (indeks last), piksel sesudah indeks last memang tidak pernah disisipi (masih asli!). Setelah piksel paling belakang pulih jadi asli, penerima mundur satu langkah—sekarang seluruh 40 piksel sesudahnya sudah kembali asli! Begitu seterusnya mundur sampai piksel nomor 1. Jenius dan kausal!

3. ISTILAH PENTING
- Dekode Mundur: Pemindaian dari elemen terakhir sub-sekuens kembali ke elemen pertama agar konteks masa depan selalu berstatus sudah pulih.
- K_pair = min(a₁, a₂): Banyaknya pasangan ekspansi aktif yang harus dibaca balik sebelum pointer berhenti.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Bagaimana jika Location Map (LM) sendiri besar sekali pada citra dengan banyak nilai 0 atau 255?
  J: Lokasi piksel batas dikompresi ke aliran metadata sisi LM agar ringkas, namun memang pada citra sangat jenuh seperti kodim20 (61.484 piksel bernilai 255), pergeseran awal 255→254 mematok batas bawah distorsi awal gambar.

5. SUMBER DI PAPER
- Bagian III.F Prosedur Algoritmik (main.tex baris 213–217), Gambar 1 paruh bawah, dan Algoritma 2 di bahan_suplemen.md Bagian A.3.""",
    )

    # =========================================================================
    # BACKUP B3: TOY EXAMPLE NUMERIK (RINGKAS)
    # =========================================================================
    b3 = prs.slides.add_slide(blank)
    add_header(
        b3,
        "Contoh Numerik Ringkas (Toy Example)",
        badge="BACKUP B3",
        subtitle="Ilustrasi 1 piksel target (x = 123) pada Layer 1, dari prediksi hingga pemulihan eksak.",
        is_backup=True,
        footer_label="BACKUP B3",
    )

    toy_cards = [
        ("1. Prediksi AWP+TMP", BLUE_BG, BLUE,
         "Target: x = 123 (tetangga P₁..P₁₆).\n• Gradien 4 arah → α = 0,3846\n• x̂_A = 121,8171; x̂_T = 121,8333\n• Fusi bulat: x̂ = 122; tekstur ϑ = 51"),
        ("2. Seleksi MAF (A vs B)", TEAL_BG, TEAL,
         "Kandidat: K₁(122,61), K₂(124,52),\nK₃(121,51), K₄(126,62).\n• Baseline A pilih {K₃, K₁} (ϑ=61)\n• Aturan B pilih {K₃, K₂} lebih seragam!"),
        ("3. Sisip Bit (n=8, t=2)", AMBER_BG, AMBER,
         "Konteks terurut → xl = 120, xu = 123.\n• x = 123 ≥ xu → e₁ = 0, Sig₁ = +1\n• Pasangan (e₁,e₂) = (0,0), mapID 129\n• Sisip bit b = 0 → x' = 123 + 1 = 124"),
        ("4. Dekode Mundur (Pulih)", WHITE, NAVY,
         "Tetangga & konteks belakang pulih.\n• xu = 123 rekonstruksi persis sama\n• e₁' = 124 − 123 = 1 (dari b = 0)\n• Pulih x̂ = 124 − (+1) = 123 (EER=0)"),
    ]
    tx = 0.55
    for idx, (tt, tbg, tbd, tb) in enumerate(toy_cards):
        row = idx // 2
        col = idx % 2
        cx = 0.55 + col * 6.28
        cy = 1.38 + row * 2.75
        add_card(
            b3, cx, cy, 5.95, 2.45,
            bg=tbg, border_color=tbd, border_w=1.5,
            title=tt, title_color=tbd, title_size=14.5,
            body=tb, body_color=INK, body_size=12.5,
            valign=MSO_ANCHOR.MIDDLE,
        )

    set_notes(
        b3,
        """1. NASKAH UCAP
Untuk memperjelas mekanisme komputasinya secara numerik, berikut contoh satu piksel target bernilai x = 123. Pertama, dari 16 tetangganya diperoleh prediksi fusi x-topi = 122 dan skor kekasaran 51. Kedua, saat memilih konteks, Baseline A ikut membawa kandidat kasar K1 bernilai kekasaran 61 karena bobot selisih prediksinya besar, sedangkan Aturan B menukarnya ke K2 yang kekasarannya seragam di 52. Ketiga, dengan batas PPVO 120 sampai 123, galat piksel bernilai 0 dan saat disisipi bit 0 nilai piksel menjadi 124. Terakhir, di sisi dekoder batas atas 123 direkonstruksi persis sama, bit 0 diekstrak, dan 124 dikurangi 1 kembali menjadi 123.

2. PENJELASAN UNTUK SAYA
Ikuti angka 123 di contoh ini supaya betul-betul klik:
- Mengapa Aturan B lebih pintar di langkah 2? Karena kandidat K1 nilainya dekat (122) tapi lingkungannya kasar sekali (ϑ=61), sedangkan piksel target kita mulus (ϑ=51). Aturan B menaikkan bobot tekstur (lambda_3=0,40), jadi ia lebih memilih K2 (ϑ=52) sehingga kelompok tetangga konteksnya jauh lebih seragam.
- Di langkah 3 & 4: pengirim punya x=123 dan batas atas xu=123 -> selisihnya 0. Untuk menyisip bit '0' pada peta 129, aturan memindahkannya sejauh +1 menjadi 124. Penerima menghitung selisih baru 124 - 123 = 1. Di tabel arah peta 129, posisi 1 hanya bisa dicapai jika asalnya posisi 0 yang disisipi bit '0'. Maka penerima langsung tahu pesannya '0' dan mengembalikan pikselnya 124 - 1 = 123!

3. ISTILAH PENTING
- mapID = 129: Salah satu indeks pemetaan 2D PEH klasik yang memetakan kombinasi pasangan galat dan bit pesan secara dapat-dibalik (invertible).

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Kalau piksel berada di dalam interval terbuka (120 < x < 123), misalnya x = 121, apa yang terjadi?
  J: Piksel tersebut dilompati tanpa dimodifikasi (tidak menyisip bit), sehingga tidak menimbulkan distorsi dan langsung aman saat pemulihan.

5. SUMBER DI PAPER
- Bagian A.4 (Toy Example) dan Gambar 7 di draft-paper/bahan_suplemen.md serta draft-paper/figures/fig_toy_example.pdf.""",
    )

    # =========================================================================
    # BACKUP B4: TABEL STATISTIK UJI (N=32 CITRA VS N=64 SEL, PSEUDO-REPLICATION)
    # =========================================================================
    b4 = prs.slides.add_slide(blank)
    add_header(
        b4,
        "Uji Statistik Formal H1 (Unit Citra vs Sel)",
        badge="BACKUP B4",
        subtitle="Uji independen per-citra (n = 32) mencegah pseudo-replication antar-muatan; ambang Bonferroni α_adj = 0,025.",
        is_backup=True,
        footer_label="BACKUP B4",
    )

    add_styled_table(
        b4, 0.55, 1.28, 12.23, 4.15,
        headers=["Cakupan (Unit Uji)", "Banding", "Mean Δ (dB)", "+ / − / 0", "Sign p", "Paired t (p)", "Wilcoxon W (p)"],
        rows=[
            ["USC-SIPI-5 (Sel n=10)", "H1a−V0", "+0,0281", "7 / 2 / 1", "0,1797", "2,406 (0,0395)", "4,0 (0,0273)"],
            ["USC-SIPI-5 (Sel n=10)", "H1b−V0", "+0,0203", "7 / 2 / 1", "0,1797", "2,552 (0,0311)", "5,0 (0,0391)"],
            ["USC-SIPI-5 (Citra n=5)", "H1a / H1b", "+0,0281 / +0,0203", "4 / 1 / 0", "0,3750", "2,543 / 2,600 (0,064 / 0,060)", "1,0 (0,1250)"],
            ["Kodak-24 (Sel n=48)", "H1a−V0", "+0,0173", "28 / 11 / 9", "9,48×10⁻³", "3,595 (7,76×10⁻⁴)", "126,0 (1,12×10⁻⁴)"],
            ["Kodak-24 (Citra n=24)", "H1a−V0", "+0,0173", "20 / 2 / 2", "1,21×10⁻⁴", "4,015 (5,42×10⁻⁴)", "13,0 (4,20×10⁻⁵)"],
            ["Gabungan-32 (Sel n=64)", "H1a−V0", "+0,0185", "40 / 13 / 11", "2,69×10⁻⁴", "4,560 (2,42×10⁻⁵)", "200,0 (5,03×10⁻⁶)"],
            ["Gabungan-32 (Citra n=32)", "H1a−V0", "+0,0185", "27 / 3 / 2", "8,43×10⁻⁶", "5,049 (1,86×10⁻⁵)", "23,0 (1,19×10⁻⁶)"],
            ["Gabungan-32 (Citra n=32)", "H1b−V0", "+0,0145", "26 / 3 / 3", "1,52×10⁻⁵", "5,461 (5,72×10⁻⁶)", "19,0 (1,14×10⁻⁶)"],
            ["Gabungan-32 (Citra n=32)", "H1b−H1a", "−0,0041", "4 / 18 / 10", "4,34×10⁻³", "−2,463 (0,0195)", "42,0 (4,68×10⁻³)"],
        ],
        col_widths=[2.55, 1.35, 1.55, 1.25, 1.25, 2.28, 2.00],
        header_bg=NAVY,
        font_size=9.5,
        header_size=9.8,
        highlight_rows={6: BLUE_BG, 7: TEAL_BG},
    )

    add_card(
        b4, 0.55, 5.62, 12.23, 1.18,
        bg=AMBER_BG, border_color=AMBER, border_w=1.4,
        title="Catatan Pseudo-Replication & Koreksi Bonferroni", title_color=AMBER, title_size=12.5,
        body="• Sel citra-payload (n=64) berbagi citra fisik yang sama (10k & 20k), sehingga diuji pula unit independen per-citra (n=32).\n• Karena V0 dibandingkan dengan dua varian (H1a & H1b), dipakai ambang α_adj = 0,05 / 2 = 0,025. Pada n=32 kedua varian lolos konsisten.",
        body_size=11.5, valign=MSO_ANCHOR.MIDDLE,
    )

    set_notes(
        b4,
        """1. NASKAH UCAP
Tabel ini menjawab isu ketergantungan statistik atau pseudo-replication. Selain melaporkan uji pada 64 sel citra-payload, kami menggabungkan kedua muatan per gambar menjadi 32 unit citra independen dan menerapkan ambang Bonferroni α_adj = 0,025. Terlihat bahwa pada 5 citra standar saja, nilai p bersifat borderline atau di atas 0,025. Sebaliknya, pada Kodak 24 citra dan Gabungan 32 citra independen, uji Sign, Paired t, maupun Wilcoxon sama-sama melewati ambang Bonferroni dengan konsisten.

2. PENJELASAN UNTUK SAYA
Apa itu pseudo-replication?
- Misalnya kita punya 32 gambar, tapi masing-masing dites di 5 seed dan 2 muatan = 320 pengujian. Kalau 320 angka itu langsung dimasukkan ke uji statistik seolah-olah ada 320 sampel bebas, nilai p-nya jadi sangat kecil secara semu (curang statistik).
- Pertama kita rata-ratakan 5 seed jadi 64 sel (32 gambar x 2 muatan). Namun dua muatan pada gambar yang sama tetap berasal dari gambar fisik yang sama.
- Jadi level paling ketat adalah menguji rata-rata per gambar fisik: n = 32 unit independen! Ditambah lagi karena kita membandingkan 2 metode (H1a dan H1b) melawan kontrol V0, syarat p < 0,05 dibagi 2 menjadi α_adj = 0,025 (koreksi Bonferroni). Pada n = 32, p-nya ~10^-6, jauh lebih kecil dari 0,025!

3. ISTILAH PENTING
- Pseudo-Replication: Menganggap pengamatan berulang pada objek yang sama (seed/muatan pada citra sama) sebagai sampel independen.
- Koreksi Bonferroni: Membagi tingkat signifikansi α dengan jumlah perbandingan hipotesis untuk menekan peluang temuan positif palsu.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Kalau p = 10^-6, kenapa Anda tetap menulis "tren moderat" dan tidak mengklaim "peningkatan besar"?
  J: Karena dalam statistik, p-value hanya mengukur konsistensi arah (bukan besar efek). Pada n = 32, selisihnya sangat konsisten positif (27/32 citra), tetapi ukuran efek rata-ratanya kecil (+0,0185 dB). Menggabungkan p-value dan besar efek itulah pelaporan ilmiah yang jujur.

5. SUMBER DI PAPER
- Bagian IV.C, Tabel VI (main.tex baris 353–383).""",
    )

    # =========================================================================
    # BACKUP B5: STUDI ABLASI RINGKAS
    # =========================================================================
    b5 = prs.slides.add_slide(blank)
    add_header(
        b5,
        "Studi Ablasi Komponen MAF-PPVO (Seed 0)",
        badge="BACKUP B5",
        subtitle="Mengukur peran tiap modul MAF, pemetaan 236 kandidat, dan pencarian (n*, t*) pada 5 citra standar.",
        is_backup=True,
        footer_label="BACKUP B5",
    )

    add_styled_table(
        b5, 0.55, 1.32, 12.23, 4.45,
        headers=["Varian", "Komponen Dimodifikasi / Dilepas", "Valid (10k/20k)", "Δ 10k", "Δ 20k", "Δ Gabungan"],
        rows=[
            ["V0", "Baseline lengkap (AWP+TMP, MAF, ACC, 236 map)", "5 / 5", "0,000 (60,738)", "0,000 (56,510)", "0,000 (58,624)"],
            ["B1", "Tanpa MAF (pengurutan global saja)", "5 / 4", "−0,121", "−0,126", "−0,123"],
            ["B2", "MAF: fitur F_d saja (1; 0; 0)", "5 / 4", "+0,028", "+0,067", "+0,046"],
            ["B3", "MAF: selisih prediksi DAA saja (0; 1; 0)", "5 / 5", "−0,116", "−0,126", "−0,121"],
            ["B4", "MAF: selisih CPAA saja (0; 0; 1)", "5 / 4", "−0,080", "−0,139", "−0,106"],
            ["D1", "Pemetaan klasik tetap ID 129 (1,14× lebih cepat)", "5 / 5", "+0,004", "−0,033", "−0,015"],
            ["E1-24-6", "Pasangan tetap n=24, t=6 tanpa cari (1,25× lebih cepat)", "5 / 4", "−0,131", "−0,024", "−0,083"],
            ["F1", "Batas pencarian diperluas ke t_max = 12", "5 / 5", "0,000", "0,000", "0,000"],
        ],
        col_widths=[1.25, 4.88, 1.55, 1.5, 1.4, 1.65],
        header_bg=NAVY,
        font_size=10.5,
        header_size=10.5,
        highlight_rows={1: RED_BG, 2: BLUE_BG, 6: AMBER_BG},
    )

    add_card(
        b5, 0.55, 5.95, 12.23, 0.85,
        bg=SLATE_BG, border_color=BORDER, border_w=1.2,
        body="Inti temuan: melepas MAF (B1) atau pencarian (n*, t*) (E1-24-6) gagal kapasitas di Baboon 20k; fusi tiga atribut menyeimbangkan kualitas dan ketahanan kapasitas.",
        body_color=NAVY, body_size=12, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
    )

    set_notes(
        b5,
        """1. NASKAH UCAP
Studi ablasi pada lima citra standar Seed 0 memperlihatkan kontribusi setiap komponen MAF-PPVO terhadap baseline V0. Melepas pemeringkatan MAF pada varian B1 menurunkan PSNR sebesar minus 0,123 dB dan menggagalkan kapasitas Baboon 20k. Pemisahan atribut menunjukkan trade-off: fitur F_d saja (B2) meningkatkan kualitas di sel yang lolos tetapi gagal di Baboon 20k, sementara DAA saja (B3) lolos kapasitas penuh namun dengan penalti minus 0,121 dB. Selain itu, menghapus pencarian n dan t (E1-24-6) ikut gagal kapasitas di Baboon 20k, dan memperluas t sampai 12 tidak mengubah apa pun.

2. PENJELASAN UNTUK SAYA
Studi ablasi itu seperti mencopot satu per satu onderdil motor untuk tahu mana yang paling vital:
- B1 (copot MAF): performa anjlok -0,123 dB DAN gagal muat di Baboon 20k (5/4 artinya dari 5 gambar di 20k, cuma 4 yang muat!).
- B2, B3, B4 (pakai satu atribut sendirian): B2 & B4 gagal di Baboon 20k; B3 muat semua tapi PSNR-nya jelek sekali (-0,121 dB). Berarti ketiganya memang saling menopang.
- D1 (pakai 1 peta tetap ID 129, bukan memilih dari 236 peta): lebih cepat 1,14x, tapi rugi -0,015 dB.
- E1-24-6 (asal pakai n=24, t=6 tanpa mencari): lebih cepat 1,25x tapi tidak sanggup menampung Baboon 20k.
- F1 (perluas batas t dari 10 ke 12): hasilnya 0,000 persis sama karena kriteria ACC tidak pernah memilih t=12.

3. ISTILAH PENTING
- Matched Delta: Membandingkan selisih rata-rata hanya pada irisan kasus yang sama-sama lolos kapasitas agar perbandingannya adil.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Kenapa B2 (hanya fitur F_d) nilainya positif +0,046 dB?
  J: Pertama, angka +0,046 itu hanya dihitung pada 9 sel yang lolos (Baboon 20k gagal muat), sedangkan DAA (B3) membantu kestabilan kapasitas di citra sangat kasar.

5. SUMBER DI PAPER
- Bagian IV.D dan Tabel VII (main.tex baris 398–431); varian tambahan A0–A3 dan C3-L ada di bahan_suplemen.md Bagian B.3.""",
    )

    # =========================================================================
    # BACKUP B6: PERBANDINGAN DENGAN [5] & CATATAN "TIDAK APPLES-TO-APPLES"
    # =========================================================================
    b6 = prs.slides.add_slide(blank)
    add_header(
        b6,
        "Perbandingan dengan Acuan [5] (Tidak Apples-to-Apples)",
        badge="BACKUP B6",
        subtitle="V0 identik implementasi acuan sudah +0,1434 dB di atas angka cetak [5] karena perbedaan detail kode dan protokol.",
        is_backup=True,
        footer_label="BACKUP B6",
    )

    add_styled_table(
        b6, 0.55, 1.32, 7.65, 5.25,
        headers=["Citra (Pay.)", "Mao [5]", "V0 (5 Seed)", "H1a (5 Seed)", "Aturan C (S1–2)"],
        rows=[
            ["Airplane (10k)", "64,38", "64,3621", "64,3589", "64,3645"],
            ["Baboon (10k)", "56,68", "56,7525", "56,8648", "56,8217"],
            ["Barbara (10k)", "61,78", "61,9484", "61,9719", "61,9755"],
            ["Boat (10k)", "59,69", "60,0590", "60,1016", "60,2238"],
            ["Peppers (10k)", "60,56", "60,5680", "60,6170", "60,5679"],
            ["Airplane (20k)", "60,81", "60,8222", "60,8097", "—"],
            ["Baboon (20k)", "Tdk Dilapor", "50,7912", "50,7912", "—"],
            ["Barbara (20k)", "57,94", "58,1638", "58,1807", "—"],
            ["Boat (20k)", "55,56", "55,9118", "55,9596", "—"],
            ["Peppers (20k)", "56,71", "56,8126", "56,8169", "—"],
        ],
        col_widths=[1.85, 1.35, 1.45, 1.50, 1.50],
        header_bg=NAVY,
        font_size=10.5,
        header_size=10.5,
        highlight_rows={3: BLUE_BG},
    )

    add_card(
        b6, 8.42, 1.32, 4.36, 5.25,
        bg=AMBER_BG, border_color=AMBER, border_w=1.5,
        title="Mengapa Tidak Apples-to-Apples?", title_color=AMBER, title_size=14.5,
        body=(
            "1. Perbedaan kode vs teks [5]:\n"
            "   rumus α, pencarian biner T, batas t ≤ 10, galat {0, 1}, dan 236 peta valid (bukan 239).\n\n"
            "2. Kapasitas riil lintas 4 layer:\n"
            "   9.996 / 19.996 bit (bukan persis 10k / 20k).\n\n"
            "3. Pengukuran eksperimen:\n"
            "   side info di luar piksel stego dan ketiadaan rincian seed pada [5].\n\n"
            "4. Selisih internal di dalam [5]:\n"
            "   misalnya Airplane 10k (64,12 vs 64,38 dB)."
        ),
        body_size=12, valign=MSO_ANCHOR.TOP,
    )

    set_notes(
        b6,
        """1. NASKAH UCAP
Tabel di kiri membandingkan hasil kami dengan angka terpublikasi Mao dkk. pada referensi [5]. Namun perbandingan absolut tersebut kami tegaskan tidak apples-to-apples, karena baseline V0 yang identik dengan implementasi acuan sudah lebih tinggi rata-rata +0,1434 dB pada 9 pasangan bersama. Hal ini dipicu oleh perbedaan kode terhadap teks publikasi [5]—seperti rumus alpha, pencarian biner ambang T, jumlah pemetaan 236 alih-alih 239—di samping kapasitas riil 9.996 dan 19.996 bit serta posisi metadata sisi. Oleh karena itu, klaim peningkatan kontribusi kami selalu diukur relatif terhadap baseline V0 yang identik implementasi.

2. PENJELASAN UNTUK SAYA
Ini jebakan klasik yang sering ditanyakan dosen: "Lihat tabel ini, metode Anda Boat 10k dapat 60,2238 dB, sedangkan paper [5] dapat 59,69 dB—berarti Anda menang +0,53 dB dong?"
Jawabannya: TIDAK BOLEH mengklaim kemenangan itu langsung! Karena kode asli paper [5] sendiri (saat dijalankan jadi V0 kita) ternyata sudah dapat 60,0590 dB (sudah lebih tinggi dari angka cetak 59,69 di paper mereka sendiri!). Jadi cara uji ilmiah yang adil adalah membandingkan H1 dan Aturan B/C melawan V0 dan Baseline A yang berjalan di atas kode, pesan, dan mesin yang 100% sama.

3. ISTILAH PENTING
- Apples-to-Apples: Perbandingan setara di bawah kondisi, isi pesan, kapasitas riil, dan asumsi metadata yang identik.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Jadi selisih murni kontribusi Anda itu diukur melawan siapa?
  J: Selalu diukur berpasangan terhadap V0 (untuk H1a/H1b) dan Baseline A (untuk Aturan B/C) dengan seed pesan dan konfigurasi sistem yang 100% identik.

5. SUMBER DI PAPER
- Bagian IV.E dan Tabel VIII (main.tex baris 433–461).""",
    )

    # =========================================================================
    # BACKUP B7: RINCIAN POLA 24 CITRA KODAK (RINGKAS)
    # =========================================================================
    b7 = prs.slides.add_slide(blank)
    add_header(
        b7,
        "Rincian Pola 24 Citra Kodak",
        badge="BACKUP B7",
        subtitle="Heterogenitas 24 citra Kodak menjelaskan keunggulan Aturan C, puncak selektif H1, dan anomali saturasi kodim20.",
        is_backup=True,
        footer_label="BACKUP B7",
    )

    add_styled_table(
        b7, 0.55, 1.32, 12.23, 5.45,
        headers=["Aspek / Kategori Kodak-24", "Temuan & Angka Utama", "Contoh Citra Menonjol"],
        rows=[
            ["Agregat K1 (10k, Seed 1–2)",
             "B: +0,0145 dB (13/4/7; med +0,0029; p_W = 0,0984)\nC: +0,0544 dB (net +0,0504; 17/2/5; p_W = 1,91×10⁻⁵)",
             "Peringkat rata-rata Baseline A: 7,42 / 10\n(C − B = +0,0399 dB; p_W = 6,58×10⁻³)"],
            ["Puncak Aturan C (Bobot Ekstrem)",
             "Aturan C menangkap citra yang menuntut satu atribut dominan (1,00)",
             "kodim24: +0,4561 dB (0;0;1) • kodim18: +0,0972 (0;1;0)\nkodim19: +0,0724 (1;0;0) • kodim23: +0,0617 (1;0;0)"],
            ["Kelemahan Aturan B & Citra Imbang",
             "B turun pada 4 citra; 5 citra halus imbang penuh ke baseline",
             "Turun B: kodim04 −0,0580; kodim22 −0,0561; kodim18 −0,0395; kodim06 −0,0044\nImbang 10 bobot (0,0000 dB): kodim07, kodim21"],
            ["Agregat & Puncak H1 (5 Seed)",
             "10k H1a +0,0132 / H1b +0,0123 dB\n20k H1a +0,0214 / H1b +0,0150 dB (Gab. +0,0173 / +0,0136)",
             "kodim15 20k: +0,1813 dB • kodim19 10k: +0,0807 dB\nkodim16 20k: +0,0634 dB • kodim24 20k: +0,0613 dB"],
            ["Anomali Saturasi kodim20",
             "61.484 piksel bernilai 255 (≈15,6% area) + 768 piksel 0\nLM menggeser 255→254 → lantai PSNR ~56,4 dB",
             "20k (56,4962 dB) sedikit > 10k (56,3640 dB) karena\nsebagian piksel 254 bergeser +1 kembali ke 255"],
        ],
        col_widths=[2.65, 4.95, 4.63],
        header_bg=NAVY,
        font_size=10.5,
        header_size=11,
        highlight_rows={1: BLUE_BG, 4: AMBER_BG},
    )

    set_notes(
        b7,
        """1. NASKAH UCAP
Slide backup terakhir ini merangkum rincian 24 citra Kodak. Pada sisi K1, Kodak memperlihatkan keragaman nyata foto alami: Aturan B turun di empat citra seperti kodim04 dan kodim22, sedangkan Aturan C mampu memetik kenaikan hingga +0,4561 dB pada kodim24. Di sisi H1, gain rata-ratanya sebesar +0,0173 dB dengan lonjakan selektif terbesar pada kodim15 muatan 20k (+0,1813 dB). Khusus kodim20, terdapat anomali saturasi karena hampir 15,6 persen pikselnya bernilai 255 sehingga membatasi lantai PSNR akibat Location Map.

2. PENJELASAN UNTUK SAYA
Mengapa 24 citra Kodak penting sekali di riset ini?
- Kodak memberi ujian sesungguhnya (realitas foto natural dengan langit terang, tekstur kain, wajah, gedung) yang mengoreksi bias optimis dari 8 citra USC-SIPI.
- Pada kodim07 dan kodim21, gambarnya sangat halus sampai-sampai kesepuluh kombinasi bobot lambda menghasilkan angka yang 100% sama (0,0000 dB selisih), karena di daerah sangat halus kandidat terbaik selalu mudah ditemukan tanpa sensitif terhadap bobot.
- Pada kodim20, langitnya terang benderang (nilai 255). Location Map menggeser puluhan ribu piksel 255 menjadi 254 dulu. Saat muatan 20k menyisipkan bit, sebagian piksel 254 itu didorong +1 balik jadi 255 lagi, sehingga PSNR 20k (56,4962 dB) justru terlihat sedikit lebih tinggi daripada 10k (56,3640 dB).

3. ISTILAH PENTING
- Saturasi Piksel (0 / 255): Banyaknya piksel yang sudah mentok di batas minimal atau maksimal rentang 8-bit sebelum penyisipan dimulai.

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Apakah anomali kodim20 merusak reversibilitas atau berarti metode Anda gagal?
  J: Tidak merusak reversibilitas sama sekali (tetap EER = 0); ini efek matematis wajar akibat pra-geser Location Map ketika porsi piksel putih mentok 255 sangat besar.

5. SUMBER DI PAPER
- Bagian IV.B–C, IV.F (baris 467), serta rincian lengkap 24 baris pada bahan_suplemen.md Bagian B.4 dan B.5.""",
    )

    # =========================================================================
    # BACKUP B8: MATRIKS TERPADU 3x3 (ALUR GAMBAR 1, SEED 1-4)
    # =========================================================================
    b8 = prs.slides.add_slide(blank)
    add_header(
        b8,
        "Matriks Terpadu 3×3 (Alur Gambar 1, Seed 1–4)",
        badge="BACKUP B8",
        subtitle="Evaluasi out-of-message lengkap pada 32 citra × 2 muatan; B gagal muat Baboon 20k (0/5), C lolos 100%.",
        is_backup=True,
        footer_label="BACKUP B8",
    )

    add_styled_table(
        b8, 0.55, 1.25, 12.23, 4.35,
        headers=["Metode", "Pay.", "Lolos", "ΔBit", "ΔPSNR Kotor", "Penalti", "Net Gain", "Citra n=32 (+/−/0)", "p_W (Citra)"],
        rows=[
            ["A+H1a", "Gab.", "256/256", "+18", "+0,0185 dB", "−0,0144", "+0,0041 dB", "27 / 3 / 2", "8,33×10⁻⁷"],
            ["A+H1b", "Gab.", "256/256", "+18", "+0,0145 dB", "−0,0144", "+0,0002 dB", "27 / 2 / 3", "5,10×10⁻⁷"],
            ["B+V0", "Gab.", "252/256", "+0", "+0,0337 dB", "0,0000", "+0,0337 dB", "22 / 7 / 3", "1,82×10⁻³"],
            ["B+H1a", "Gab.", "252/256", "+18", "+0,0523 dB", "−0,0144", "+0,0379 dB", "25 / 6 / 1", "2,57×10⁻⁶"],
            ["B+H1b", "Gab.", "252/256", "+18", "+0,0510 dB", "−0,0144", "+0,0366 dB", "26 / 5 / 1", "1,62×10⁻⁶"],
            ["C+V0 (Terbaik Net)", "Gab.", "256/256", "+4", "+0,0699 dB", "−0,0021", "+0,0679 dB", "30 / 0 / 2", "1,86×10⁻⁹"],
            ["C+H1a (Tertinggi Kotor)", "Gab.", "256/256", "+22", "+0,0792 dB", "−0,0162", "+0,0630 dB", "30 / 1 / 1", "2,79×10⁻⁹"],
            ["C+H1b", "Gab.", "256/256", "+22", "+0,0764 dB", "−0,0162", "+0,0601 dB", "30 / 1 / 1", "2,79×10⁻⁹"],
            ["C+V0 (10k / 20k)", "10k/20k", "128/128", "+4", "+0,0721 / +0,0678", "−0,0040 / −0,0001", "+0,0681 / +0,0677", "26/1/5 | 27/2/3", "1,04e-7 | 3,73e-8"],
        ],
        col_widths=[2.15, 0.90, 0.95, 0.68, 1.65, 1.35, 1.65, 1.55, 1.35],
        header_bg=NAVY,
        font_size=9.2,
        header_size=9.5,
        highlight_rows={5: BLUE_BG, 6: TEAL_BG},
    )

    add_card(
        b8, 0.55, 5.75, 12.23, 1.15,
        bg=AMBER_BG, border_color=AMBER, border_w=1.4,
        title="Dekomposisi Nilai Tambah Gabungan (Seed 1–4, ALL_32)", title_color=AMBER, title_size=12,
        body="• Tambah H1 di atas C: C+H1a vs C+V0 = +0,0093 dB (p_W = 2,19×10⁻³); C+H1b vs C+V0 = +0,0064 dB (p_W = 8,14×10⁻³).\n• Tambah C di atas H1b: C+H1b vs A+H1b = +0,0618 dB (29/1/2, p_W = 5,59×10⁻⁹) • Kecocokan λ* Seed 0 antara 10k & 20k: 9/32 citra.",
        body_size=10.8, valign=MSO_ANCHOR.MIDDLE,
    )

    set_notes(
        b8,
        """1. NASKAH UCAP
Slide backup ini menyajikan tabel lengkap matriks faktorial 3×3 yang menguji alur penuh Gambar 1 lintas 32 citra dan 2 muatan pada pesan Seed 1–4 yang bebas dari kalibrasi Seed 0. Terlihat C+V0 memberikan net gain tertinggi (+0,0679 dB, 30 menang, 0 kalah, 2 imbang) sekaligus tetap konsisten di 10k (+0,0681 dB net) dan 20k (+0,0677 dB net). Kombinasi penuh C+H1a dan C+H1b mencatat skor kotor tertinggi (+0,0792 dan +0,0764 dB), tetapi beban +22 bit membuat skor bersihnya sedikit di bawah C+V0. Di sisi lain, ketiga varian Aturan B gagal memuat Baboon 20k (0/5 seed).

2. PENJELASAN UNTUK SAYA
Jika dosen menanyakan "Sudahkah Gambar 1 diuji end-to-end dengan kedua inovasi aktif bersamaan?", langsung buka Slide Backup B8 ini!
- Total uji matriks 3×3 ini 2.880 evaluasi (9 metode × 32 citra × 2 muatan × 5 seed).
- Untuk Aturan C, penentuan λ* selalu memakai Seed 0 (dipisah untuk 10k dan 20k), sehingga Seed 1–4 benar-benar pesan baru.
- Terbukti sangat adil: C+H1a menang kotor (+0,0792 dB), tetapi C+V0 paling efisien (+0,0679 dB net) karena H1 menambah +18 bit biaya namun hanya menyumbang +0,0093 dB di atas Aturan C.

3. ISTILAH PENTING
- Dekomposisi Nilai Tambah: Mengisolasi sumbangan murni H1 saat Aturan C sudah aktif (C+H1a − C+V0 = +0,0093 dB), dan sebaliknya sumbangan Aturan C saat H1b sudah aktif (C+H1b − A+H1b = +0,0618 dB).

4. PERTANYAAN DOSEN YANG MUNGKIN MUNCUL
- T: Kenapa pilihan λ* 10k dan 20k cuma cocok di 9 dari 32 citra?
  J: Karena pada muatan 20.000 bit dua kali lebih banyak piksel harus disisipi, sehingga sensitivitas galat vs kapasitas berubah; itu alasan Aturan C membekukan pilihan Seed 0 per muatan atau ke depan diganti model prediksi berbasis fitur cover dan beban target.

5. SUMBER DI PAPER
- Bagian IV.D dan Tabel IX (final-paper/main.tex baris 395–435).""",
    )

    prs.save(str(OUT_PPTX))
    print(f"Saved {OUT_PPTX} with {len(prs.slides)} slides.")


if __name__ == "__main__":
    build_deck()
