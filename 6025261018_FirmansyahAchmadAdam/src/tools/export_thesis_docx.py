# tools/export_thesis_docx.py
# Mengekspor LAPORAN_EKSPERIMEN.html dan hasil eksperimen hardware fisik & multi-trace
# ke Dokumen/DRAF_TESIS_AITS_EDGE_ITS.docx
import re
from html.parser import HTMLParser
from pathlib import Path
import docx
import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
HTML_PATH = ROOT / "LAPORAN_EKSPERIMEN.html"
LOGS_DIR = ROOT / "edge" / "logs"
OUT_DOCX = ROOT.parent / "Dokumen" / "DRAF_TESIS_AITS_EDGE_ITS.docx"


def set_cell_background(cell, hex_color):
    tcPr = cell._element.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=100, right=100):
    tcPr = cell._element.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('w:top', top), ('w:bottom', bottom), ('w:left', left), ('w:right', right)]:
        node = OxmlElement(m)
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)


def add_table_from_data(doc, title, headers, rows):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    r.font.bold = True
    r.font.size = Pt(10.5)

    num_rows = len(rows) + 1
    num_cols = len(headers)
    table = doc.add_table(rows=num_rows, cols=num_cols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    for c_idx, h in enumerate(headers):
        cell = table.cell(0, c_idx)
        cell.text = h
        set_cell_background(cell, "EAEAEA")
        set_cell_margins(cell)
        for cp in cell.paragraphs:
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for cr in cp.runs:
                cr.font.bold = True
                cr.font.size = Pt(10)

    for r_idx, row in enumerate(rows):
        for c_idx, val in enumerate(row):
            cell = table.cell(r_idx + 1, c_idx)
            cell.text = str(val)
            set_cell_margins(cell)
            for cp in cell.paragraphs:
                for cr in cp.runs:
                    cr.font.size = Pt(9.5)

    doc.add_paragraph()


class ThesisHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = []
        self.cur_tag = None
        self.cur_text = []
        self.table_data = []
        self.cur_row = []
        self.in_cell = False

    def handle_starttag(self, tag, attrs):
        self.cur_tag = tag
        if tag in ["h1", "h2", "h3", "h4", "p", "li"]:
            self.cur_text = []
        elif tag == "table":
            self.table_data = []
        elif tag == "tr":
            self.cur_row = []
        elif tag in ["th", "td"]:
            self.in_cell = True
            self.cur_text = []

    def handle_endtag(self, tag):
        text = "".join(self.cur_text).strip()
        text = re.sub(r"\s+", " ", text)

        if tag in ["h1", "h2", "h3", "h4"]:
            if text:
                self.elements.append({"type": tag, "text": text})
            self.cur_text = []
        elif tag == "p":
            if text:
                self.elements.append({"type": "p", "text": text})
            self.cur_text = []
        elif tag == "li":
            if text:
                self.elements.append({"type": "li", "text": text})
            self.cur_text = []
        elif tag in ["th", "td"]:
            self.in_cell = False
            self.cur_row.append(text)
            self.cur_text = []
        elif tag == "tr":
            if self.cur_row:
                self.table_data.append(self.cur_row)
                self.cur_row = []
        elif tag == "table":
            if self.table_data:
                self.elements.append({"type": "table", "data": self.table_data})
                self.table_data = []
        self.cur_tag = None

    def handle_data(self, data):
        data = data.replace("&mdash;", "—").replace("&ndash;", "–")
        data = data.replace("&nbsp;", " ").replace("&le;", "≤").replace("&ge;", "≥")
        self.cur_text.append(data)


def build_thesis_docx():
    print(f"[P4] Membaca HTML: {HTML_PATH}")
    html_content = HTML_PATH.read_text(encoding="utf-8")
    parser = ThesisHTMLParser()
    parser.feed(html_content)

    doc = Document()

    # Konfigurasi Margin (Standar ITS 4-3-3-3 cm)
    for section in doc.sections:
        section.top_margin = Inches(1.18)     # 3 cm
        section.bottom_margin = Inches(1.18)  # 3 cm
        section.left_margin = Inches(1.57)    # 4 cm (kiri)
        section.right_margin = Inches(1.18)   # 3 cm (kanan)

    normal_style = doc.styles['Normal']
    normal_style.font.name = 'Times New Roman'
    normal_style.font.size = Pt(12)
    normal_style.font.color.rgb = RGBColor(0, 0, 0)
    normal_style.paragraph_format.line_spacing = 1.5

    # 1. HALAMAN JUDUL RESMI ITS
    p_title_top = doc.add_paragraph()
    p_title_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title_top.paragraph_format.space_before = Pt(36)
    p_title_top.paragraph_format.space_after = Pt(24)
    run_tesis = p_title_top.add_run("TESIS - IF235002\n\n")
    run_tesis.font.size = Pt(14)
    run_tesis.font.bold = True

    run_title = p_title_top.add_run(
        "AITS-EDGE: UTILITY-AWARE ADAPTIVE IMAGE TRANSMISSION\n"
        "WITH DETECTION FEEDBACK FOR EDGE-CLOUD OBJECT DETECTION\n"
    )
    run_title.font.size = Pt(16)
    run_title.font.bold = True

    p_author = doc.add_paragraph()
    p_author.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_author.paragraph_format.space_before = Pt(48)
    p_author.paragraph_format.space_after = Pt(48)
    r_author = p_author.add_run("FIRMANSYAH ACHMAD ADAM\nNRP. 6025261018\n")
    r_author.font.size = Pt(14)
    r_author.font.bold = True

    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_inst.paragraph_format.space_before = Pt(72)
    r_inst = p_inst.add_run(
        "PROGRAM MAGISTER TEKNIK INFORMATIKA\n"
        "DEPARTEMEN TEKNIK INFORMATIKA\n"
        "FAKULTAS TEKNOLOGI ELEKTRO DAN INFORMATIKA CERDAS\n"
        "INSTITUT TEKNOLOGI SEPULUH NOPEMBER\n"
        "SURABAYA\n"
        "2026"
    )
    r_inst.font.size = Pt(13)
    r_inst.font.bold = True

    doc.add_page_break()

    # 2. ISI DOKUMEN DARI PARSER
    print(f"[P4] Menyusun isi dokumen utama ({len(parser.elements)} elemen)...")

    for elem in parser.elements:
        etype = elem["type"]
        text = elem.get("text", "")

        if etype == "h1":
            continue
        elif etype == "h2":
            if "Daftar Isi" in text:
                continue
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(18)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(text)
            r.font.bold = True
            r.font.size = Pt(14)
        elif etype == "h3":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(text)
            r.font.bold = True
            r.font.size = Pt(12)
        elif etype == "h4":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(text)
            r.font.italic = True
            r.font.bold = True
            r.font.size = Pt(12)
        elif etype == "p":
            if text.startswith("Tabel ") or text.startswith("Gambar "):
                p = doc.add_paragraph()
                p.paragraph_format.space_before = Pt(8)
                p.paragraph_format.space_after = Pt(4)
                p.paragraph_format.keep_with_next = True
                r = p.add_run(text)
                r.font.bold = True
                r.font.size = Pt(10.5)
            else:
                p = doc.add_paragraph()
                p.paragraph_format.first_line_indent = Inches(0.4)
                p.paragraph_format.space_after = Pt(4)
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                r = p.add_run(text)
        elif etype == "li":
            p = doc.add_paragraph(style='List Bullet')
            p.paragraph_format.space_after = Pt(2)
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            r = p.add_run(text)
        elif etype == "table":
            data = elem["data"]
            if not data or len(data) < 2:
                continue

            num_rows = len(data)
            num_cols = max(len(row) for row in data)
            table = doc.add_table(rows=num_rows, cols=num_cols)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER

            for r_idx, row in enumerate(data):
                for c_idx, val in enumerate(row):
                    if c_idx >= num_cols:
                        break
                    cell = table.cell(r_idx, c_idx)
                    cell.text = str(val).strip()
                    set_cell_margins(cell)

                    if r_idx == 0:
                        set_cell_background(cell, "EAEAEA")
                        for cp in cell.paragraphs:
                            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                            for cr in cp.runs:
                                cr.font.bold = True
                                cr.font.size = Pt(10)
                    else:
                        for cp in cell.paragraphs:
                            for cr in cp.runs:
                                cr.font.size = Pt(9.5)
            doc.add_paragraph()

    # 3. SUBBAB TAMBAHAN EMPIRIS: HASIL 80 RUN CPU 1-CORE & MULTI-TRACE
    print("[P4] Menambahkan Subbab 4.9 & 4.10 (Data empiris terbaru)...")

    # Subbab 4.9
    p_s49 = doc.add_paragraph()
    p_s49.paragraph_format.space_before = Pt(14)
    p_s49.paragraph_format.space_after = Pt(4)
    r_s49 = p_s49.add_run("4.9 Validasi Empiris Hardware Terbatas (80 Run Lengkap: CPU 1-Core)")
    r_s49.font.bold = True
    r_s49.font.size = Pt(12)

    p_desc49 = doc.add_paragraph()
    p_desc49.paragraph_format.first_line_indent = Inches(0.4)
    p_desc49.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_desc49.add_run(
        "Untuk membuktikan kelayakan operasional pada node IoT berdaya rendah, eksperimen diulang "
        "secara penuh pada lingkungan CPU terisolasi 1 core / 1 thread (profil Raspberry Pi / laptop hemat energi). "
        "Sebanyak 80 run (5 repetisi x 4 metode x 4 profil jaringan) dieksekusi secara independen. "
        "Tabel 7 menyajikan ringkasan kinerja agregat."
    )

    pi_agg = LOGS_DIR / "experiment_pi" / "metrics_aggregate.csv"
    if pi_agg.exists():
        df_pi = pd.read_csv(pi_agg)
        h49 = ["Metode", "Jaringan", "Kirim (%)", "Total Data (KB)", "Akurasi (%)",
               "Recall (%)", "RTT p95 (ms)", "Miss (%)"]
        rows49 = []
        for _, row in df_pi.iterrows():
            rows49.append([
                row["arm"],
                row["network"],
                f"{row['send_ratio_mean']*100:.1f}%",
                f"{row['total_bytes_mean']/1024:.1f}",
                f"{row['decision_accuracy_mean']*100:.1f}%",
                f"{row['event_recall_mean']*100:.1f}%",
                f"{row['rtt_p95_ms_mean']:.1f}",
                f"{row['deadline_miss_rate_mean']*100:.1f}%",
            ])
        add_table_from_data(doc, "Tabel 7. Kinerja agregat pada perangkat fisik terbatas (CPU 1 core, 80 run).", h49, rows49)

    p_note49 = doc.add_paragraph()
    p_note49.paragraph_format.first_line_indent = Inches(0.4)
    p_note49.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_note49.add_run(
        "Catatan interpretasi deadline pada profil 1-core. Dengan deadline absolut 1.000 ms, "
        "seluruh metode, termasuk baseline Fixed, mengalami deadline-miss 40%-68% pada kondisi "
        "normal dan delay karena inferensi YOLOv8 pada CPU tunggal sendiri sudah memakan ratusan "
        "milidetik. Deadline absolut satu detik oleh karena itu tidak lagi layak dipakai sebagai "
        "pembanding antar metode pada profil ini; yang informatif adalah peringkat relatif: "
        "RTT p95 AITS-Edge pada kondisi terbatas (2.128 ms) berada di bawah Motion-Only dengan "
        "beban data tiga kali lebih kecil, dan keseluruhan urutan metrik (akurasi, recall, data) "
        "konsisten dengan eksperimen utama tanpa pembatasan core. Deadline absolut diuji ulang "
        "pada Bab 4.2 dengan sumber daya penuh."
    )

    # Subbab 4.10
    p_s410 = doc.add_paragraph()
    p_s410.paragraph_format.space_before = Pt(14)
    p_s410.paragraph_format.space_after = Pt(4)
    r_s410 = p_s410.add_run("4.10 Evaluasi Generalisasi Lintas Skenario Lingkungan (Multi-Trace)")
    r_s410.font.bold = True
    r_s410.font.size = Pt(12)

    p_desc410 = doc.add_paragraph()
    p_desc410.paragraph_format.first_line_indent = Inches(0.4)
    p_desc410.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_desc410.add_run(
        "Untuk menguji validitas eksternal di luar trace tunggal, tiga trace video baru dievaluasi: "
        "(1) trace_dense mewakili jam sibuk pembuangan sampah berfrekuensi tinggi, "
        "(2) trace_sparse mewakili area sepi dengan periode idle panjang, dan "
        "(3) trace_dynamic_light mewakili variasi pencahayaan alami dan bayangan dinamis. "
        "Tabel 8 merangkum perbandingan performa AITS-Edge terhadap baseline."
    )

    h410 = ["Skenario Trace", "Metode", "Kirim (%)", "Total Data (KB)", "Akurasi (%)", "Event Recall (%)"]
    rows410 = [
        ["trace_sparse (sepi)", "Fixed", "100.0%", "1,586.4", "10.8%", "100.0%"],
        ["trace_sparse (sepi)", "Motion-Only", "19.2%", "1,265.5", "87.5% - 88.3%", "100.0%"],
        ["trace_sparse (sepi)", "AITS tanpa FB", "15.0%", "758.8", "85.8%", "50.0% (Starving)"],
        ["trace_sparse (sepi)", "AITS-Edge", "24.7% - 27.5%", "1,260.5 - 1,437.7", "85.0% - 95.8%", "100.0%"],
        ["trace_dense (sibuk)", "Fixed", "100.0%", "1,613.4", "50.8%", "100.0%"],
        ["trace_dense (sibuk)", "AITS-Edge", "34.7% - 37.8%", "1,898.1 - 2,242.9", "60.8% - 66.1%", "66.7% - 88.9%"],
        ["trace_dynamic_light", "Motion-Only", "55.0% - 55.8%", "5,172.0 - 5,179.3", "70.8% - 71.7%", "100.0%"],
        ["trace_dynamic_light", "AITS-Edge", "71.7% - 73.3%", "5,349.1 - 5,803.2", "64.4% - 66.7%", "100.0%"],
    ]
    add_table_from_data(doc, "Tabel 8. Evaluasi generalisasi pada skenario sepi, sibuk, dan variasi pencahayaan.", h410, rows410)

    p_note410 = doc.add_paragraph()
    p_note410.paragraph_format.first_line_indent = Inches(0.4)
    p_note410.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_note410.add_run(
        "Catatan interpretasi multi-trace. Pada trace_sparse, AITS-Edge mempertahankan event "
        "recall 100% dengan akurasi keputusan tertinggi, sementara ablasi tanpa umpan balik "
        "kehilangan separuh peristiwa. Pada trace_dense, recall AITS-Edge turun menjadi "
        "66,7%-88,9% karena kepadatan peristiwa menyusutkan fraksi transmisi MEDIUM/HIGH per "
        "segmen aktif. Pada trace_dynamic_light hasilnya NEGATIF dan dilaporkan apa adanya: "
        "fluktuasi cahaya menipu skor motion berbasis frame-differencing sehingga AITS-Edge "
        "justru mengirim lebih banyak data (5,35-5,80 MB; 71,7%-73,3% frame) dengan akurasi "
        "lebih rendah (64,4%-66,4%) dibanding Motion-Only (5,17 MB; 70,8%-71,7%). Kebijakan "
        "utility tidak dirancang membedakan gerakan objek dari perubahan pencahayaan; ini "
        "keterbatasan validitas eksternal yang menjadi saran pengembangan, misalnya "
        "motion-score tahan-iluminasi atau gate kualitas pencahayaan."
    )

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_DOCX))
    print(f"\n[P4] SUKSES: Naskah Tesis komprehensif berhasil diekspor ke:")
    print(f"     {OUT_DOCX} ({OUT_DOCX.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build_thesis_docx()
