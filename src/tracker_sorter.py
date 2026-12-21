#!/usr/bin/env python3
"""
UUM Circular & Project Document Intelligence System (Phase 1)
Automated Metadata Extractor, Classifier & Excel Tracker Generator

Authors: Ahmad Abbas & Team
Usage:
    python3 scripts/sort.py [--clean] [--output circular_Forms_tracker.xlsx] [--force-ocr]
"""

import os
import re
import json
import zipfile
import hashlib
import tempfile
import subprocess
import argparse
import logging
import xml.etree.ElementTree as ET
import xml.sax.saxutils
from src.ai_provider import find_root_dir

logger = logging.getLogger("TrackerSorter")

BASE_DIR = find_root_dir()
CIRCULAR_FORMS_DIR = os.path.join(BASE_DIR, "circular_forms")
DEFAULT_EXCEL_OUT = os.path.join(BASE_DIR, "data", "trackers", "circular_Forms_tracker.xlsx")
DATA_DIR = os.path.join(BASE_DIR, "data")
CACHE_FILE = os.path.join(DATA_DIR, ".metadata_cache.json")
if not os.path.exists(CACHE_FILE) and os.path.exists(os.path.join(BASE_DIR, ".metadata_cache.json")):
    CACHE_FILE = os.path.join(BASE_DIR, ".metadata_cache.json")

DEPT_MAPPING = {
    "rmc": "Research Management Centre (RMC)",
    "bedahari": "Jabatan Bendahari",
    "bendahari": "Jabatan Bendahari",
    "icc": "Innovation and Commercialization Center (ICC)",
    "juu": "Jabatan Undang-Undang (JUU)",
    "global ace": "Global ACE Cybersecurity Certification (CoPED / SOC)",
    "coped form": "CoPED — School of Computing (UUM CAS)",
    "coped": "CoPED — School of Computing (UUM CAS)",
    "form office admin": "Pejabat Pentadbiran (Borang Pejabat)",
}

CATEGORIES = [
    ("Cybersecurity Certification (Global ACE)", [r"global\s*ace", r"cisam", r"cybersecurity", r"keselamatan\s*siber", r"invigilation"]),
    ("Professional Certification & Training (CoPED)", [r"coped", r"capm", r"kptip", r"kpt-ip", r"strata", r"tauliah\s*industri", r"pelepasan\s*pelajar"]),
    ("Procurement & Quotation", [r"perolehan", r"sebutharga", r"tender", r"pembekal", r"pesanan", r"pk\s*7", r"sebut harga"]),
    ("Travel & Mileage Claims", [r"perjalanan", r"perbatuan", r"elaun perjalanan", r"kursus dan perpindahan"]),
    ("Honorarium & Speaker Rates", [r"saguhati", r"pensyarah", r"penceramah", r"fasilitator", r"wp1\.8"]),
    ("Salary, Wages & Allowances", [r"gaji", r"upah", r"elaun", r"pembantu penyelidik", r"gra", r"pekerja sambilan", r"lebih masa"]),
    ("Asset Management & Disposal", [r"aset", r"inventori", r"lupus", r"kehilangan", r"kew\.pa", r"stok"]),
    ("Cashless & Banking Services", [r"cashless", r"tanpa tunai", r"duit now", r"duitnow", r"epay", r"kad kredit", r"kkk", r"fott", r"bank"]),
    ("Year-End Financial Procedures", [r"akhir tahun", r"penutupan akaun"]),
    ("Research Grants & Guidelines", [r"geran", r"penyelidikan", r"frgs", r"trgs", r"prgs", r"lrgs", r"satreps", r"pprn", r"dokumen 3p", r"senat"]),
    ("Consultancy & Commercialization", [r"perundingan", r"komersil", r"harta intelek", r"paten"]),
    ("Financial Governance & Policy", [r"kewangan", r"penjimatan", r"belanjawan", r"penurunan kuasa", r"akaun amanah", r"jamuan"]),
]

# Exact Form Metadata Registry
EXACT_FORM_REGISTRY = {
    # Bendahari Forms
    "1-borang-permohonan-pengesahan-kelayakan-pengecualian-cukai-s446-acp-1967-1.docx": {
        "code": "BEN-CUKAI-44",
        "title": "Borang Permohonan Pengesahan Kelayakan Pengecualian Cukai Pendapatan (S44(6) ACP 1967)",
        "dept": "Jabatan Bendahari",
        "circular": "Subseksyen 44(6) Akta Cukai Pendapatan 1967",
        "activity": "Tax Exemption Verification",
        "mandatory": "Conditional",
    },
    "Arahan_bayaran_melalui_FOTT_or_bankers_cheque_or_bank_draft.doc": {
        "code": "BEN-FOTT",
        "title": "Arahan Bayaran Melalui FOTT / Banker's Cheque / Bank Draft",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Kaedah Bayaran Luar Negara & Institusi Jabatan Bendahari",
        "activity": "Foreign / Banker's Draft Payment",
        "mandatory": "Conditional",
    },
    "BAYARAN_BULANAN_PINJAMAN_UUM_2019.pdf": {
        "code": "BEN-PINJ-JAD",
        "title": "Jadual Pengiraan Bayaran Bulanan Pinjaman UUM 2019",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Skim Pembiayaan Pinjaman Staf UUM",
        "activity": "Staff Loan Repayment Schedule",
        "mandatory": "Optional",
    },
    "BORANG PERMOHONAN PEROLEHAN TANPA PO.pdf": {
        "code": "BEN-PEROL-NOPO",
        "title": "Borang Permohonan Perolehan Tanpa Pesanan Kerajaan (PO)",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Perbendaharaan PK Series / Peraturan Perolehan UUM",
        "activity": "Procurement Without PO",
        "mandatory": "Conditional",
    },
    "BORANG_PENURUNAN_KUASA_KEWANGAN-20-9-2023.xlsx": {
        "code": "BEN-KUASA",
        "title": "Borang Penurunan Kuasa Kewangan Meluluskan Kertas Kerja & Perbelanjaan",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Penurunan Kuasa Kewangan Pegawai Universiti",
        "activity": "Financial Authority Delegation",
        "mandatory": "Mandatory",
    },
    "BORANG_PERMOHONAN_KOD_QR_DAN_PAUTAN_EPAY_UNIVERSITI_UTARA_MALAYSIA.docx": {
        "code": "BEN-EPAY-QR",
        "title": "Borang Permohonan Kod QR dan Pautan ePay UUM Bagi Kutipan PTJ",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Bendahari Bil. 8/2023 & Bil. 6/2024 (Polisi Tanpa Tunai)",
        "activity": "Cashless & ePay Collection Setup",
        "mandatory": "Conditional",
    },
    "BORANG_PERMOHONAN_LUPUS_BARANG_TIADA_KOD_PENGENALAN_ID_1.xlsx": {
        "code": "BEN-LUPUS-NOID",
        "title": "Permohonan Pelupusan Aset Alih Yang Tiada Kod Pengenalan (ID)",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Pelupusan Aset & Pengurusan Stor UUM",
        "activity": "Asset Disposal (Without ID)",
        "mandatory": "Conditional",
    },
    "BUKU_TUNAI.xls": {
        "code": "BEN-BUKU-TUNAI",
        "title": "Buku Tunai Terimaan & Bayaran (Format Rasmi)",
        "dept": "Jabatan Bendahari",
        "circular": "Arahan Perbendaharaan / Tatacara Pengurusan Wang Awam UUM",
        "activity": "Cash Book Accounting",
        "mandatory": "Mandatory",
    },
    "BorangSerahanAntaraPegawai.doc": {
        "code": "BEN-SERAH-WANG",
        "title": "Borang Serahan Wang Tunai Antara Pegawai di Jabatan",
        "dept": "Jabatan Bendahari",
        "circular": "Arahan Perbendaharaan Pengendalian Wang Tunai",
        "activity": "Cash Handover Internal",
        "mandatory": "Mandatory",
    },
    "Borang_Laporan_Kutipan_Melalui_Duit_Now.docx": {
        "code": "BEN-DUITNOW-REP",
        "title": "Borang Laporan Penyesuaian / Settlement Kutipan Melalui DuitNow",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Bendahari Bil. 6/2024 (Polisi Tanpa Tunai)",
        "activity": "DuitNow Settlement Report",
        "mandatory": "Mandatory",
    },
    "Format Baru Borang Arahan Bayaran Kad Kredit Korporat.docx": {
        "code": "BEN-KKK-PAY",
        "title": "Borang Arahan Bayaran Kad Kredit Korporat (Format Baru)",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Bendahari Bil. 5/2026 (Panduan Kad Kredit Korporat)",
        "activity": "Corporate Credit Card Payment",
        "mandatory": "Mandatory",
    },
    "Kadar Elaun.pdf": {
        "code": "BEN-KADAR-ELN",
        "title": "Jadual Kadar Elaun Perjalanan Kenderaan, Makan dan Lojing",
        "dept": "Jabatan Bendahari",
        "circular": "Superseded by Pekeliling Bendahari Bil. 10/2026 (WP1.4 Mei 2026)",
        "activity": "Travel Allowance Rate Schedule",
        "mandatory": "Optional",
        "notes": "Superseded by Pekeliling Bendahari Bil. 10/2026 (WP1.4 Mei 2026); historical reference only",
    },
    "New-_Borang_Persetujuan_potongan_gaji_pembelian_telefon_melalui_pakej_celcom.doc": {
        "code": "BEN-CELCOM-POT",
        "title": "Borang Persetujuan Potongan Gaji Pembelian Telefon Pintar Melalui Pakej Celcom",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Bendahari Bil. 2/2022 (Pakej Celcom Rasmi)",
        "activity": "Salary Deduction (Celcom)",
        "mandatory": "Conditional",
    },
    "PANDUAN-TUNTUTAN-PERJALANAN_terkini.pdf": {
        "code": "BEN-TRV-GUIDE",
        "title": "Panduan Tuntutan Perjalanan Rasmi, Berkursus, Bertukar & Berpindah (Terkini)",
        "dept": "Jabatan Bendahari",
        "circular": "Superseded by Pekeliling Bendahari Bil. 10/2026 (WP1.4 Mei 2026)",
        "activity": "Travel Claim Instructions",
        "mandatory": "Mandatory",
        "notes": "Superseded by Pekeliling Bendahari Bil. 10/2026 (WP1.4 Mei 2026); historical reference only",
    },
    "PANDUAN_PINJAMAN_KENDERAAN_2019.pdf": {
        "code": "BEN-PINJ-KDRN",
        "title": "Panduan & Borang Permohonan Pembiayaan Membeli Kenderaan Staf UUM",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Skim Pembiayaan Pinjaman Kenderaan Staf UUM",
        "activity": "Vehicle Financing Application",
        "mandatory": "Conditional",
    },
    "PANDUAN_PINJAMAN_KOMPUTER_DAN_TELEFON_PINTAR_2019.pdf": {
        "code": "BEN-PINJ-IT",
        "title": "Panduan & Borang Permohonan Pembiayaan Komputer dan Telefon Pintar",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Skim Pembiayaan Komputer & Telefon Pintar",
        "activity": "IT Device Financing Application",
        "mandatory": "Conditional",
    },
    "PEMBUKAAN_AKAUN_-_Borang__Lampiran_PA1_1.docx": {
        "code": "BEN-PA1",
        "title": "Borang Permohonan Membuka Akaun Amanah / Projek (Lampiran PA1)",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Akaun Amanah & Dokumen 3P UUM",
        "activity": "Trust / Project Account Setup",
        "mandatory": "Mandatory",
    },
    "PERMOHONAN PEROLEHAN- INTERNET.doc": {
        "code": "BEN-PEROL-NET",
        "title": "Borang Permohonan Perolehan Barangan / Perkhidmatan Melalui Internet",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Perolehan Melalui Internet UUM",
        "activity": "Internet Procurement Approval",
        "mandatory": "Conditional",
    },
    "ZAKATA.pdf": {
        "code": "BEN-ZAKAT",
        "title": "Borang Kebenaran Potongan Gaji Zakat Pendapatan UUM",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Urusan Gaji & Potongan Zakat Kakitangan",
        "activity": "Zakat Salary Deduction",
        "mandatory": "Conditional",
    },
    "borang elaun lebih masa.pdf": {
        "code": "BEN-ELN-OT",
        "title": "Borang Tuntutan Bayaran Elaun Kerja Lebih Masa (OT)",
        "dept": "Jabatan Bendahari",
        "circular": "Perintah Am Bab B & Pekeliling Gaji Kakitangan",
        "activity": "Overtime Allowance Claim",
        "mandatory": "Conditional",
    },
    "borang-penilaian-prestasi-pembekal-protected-version-2-9-2024.xlsx": {
        "code": "BEN-PRESTASI-SUP",
        "title": "Borang Penilaian Prestasi Pembekal / Kontraktor UUM (Pindaan 2024)",
        "dept": "Jabatan Bendahari",
        "circular": "1Pekeliling Perbendaharaan PK Series (Perolehan Kerajaan)",
        "activity": "Supplier Performance Evaluation",
        "mandatory": "Mandatory",
    },
    "borang-permohonan-capaian-sistem-kewangan-8-5-2025-7.xlsx": {
        "code": "BEN-SYS-ACC",
        "title": "Borang Permohonan Capaian Sistem Maklumat Kewangan UUM (FIS)",
        "dept": "Jabatan Bendahari",
        "circular": "Dasar Keselamatan ICT & Pekeliling Capaian Sistem Kewangan",
        "activity": "Financial System User Access",
        "mandatory": "Conditional",
    },
    "borang-serahan-harian-kutipan-kad-kredit-2.docx": {
        "code": "BEN-SERAH-KK",
        "title": "Borang Serahan Harian / Settlement Kutipan Kad Kredit & Debit PTJ",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Bendahari Bil. 6/2024 (Polisi Tanpa Tunai)",
        "activity": "Card Collection Daily Settlement",
        "mandatory": "Mandatory",
    },
    "borang-tuntutan-gaji-pekerja-sambilan-4-1.pdf": {
        "code": "BEN-GAJI-SAMBIL",
        "title": "Borang Tuntutan Gaji Pekerja Sambilan Harian (PSH)",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Perkhidmatan & Kadar Upah Pekerja Sambilan UUM",
        "activity": "Part-time Worker Wage Claim",
        "mandatory": "Mandatory",
    },
    "borang_arahan_pengeluaran_invois-updated-181124.xls": {
        "code": "BEN-INV-REQ",
        "title": "Borang Arahan Pengeluaran Invois Kepada Pihak Luar (Kemaskini Nov 2024)",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Bendahari Bil. 8/2026 (Pengkelasan Hasil UUM)",
        "activity": "External Invoice Issuance",
        "mandatory": "Mandatory",
    },
    "borang_permintaan pesanan.doc": {
        "code": "BEN-REQ-ORDER",
        "title": "Borang Permintaan Pesanan Tempatan / Belian Barangan",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Perolehan Jabatan Bendahari",
        "activity": "Local Purchase Requisition",
        "mandatory": "Mandatory",
    },
    "borang_tuntutan_pembiayaan_alat_komunikasi.pdf": {
        "code": "BEN-KOM-CLAIM",
        "title": "Borang Tuntutan Bantuan Pembelian Alat Komunikasi Mudah Alih (Lampiran A)",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Bendahari Bil. 2/2022 (Pindaan Elaun Telefon Bimbit)",
        "activity": "Mobile Phone Subsidy Claim",
        "mandatory": "Conditional",
    },
    "borangfotostat.doc": {
        "code": "BEN-SEWA-FOTO",
        "title": "Borang Permohonan Untuk Menyewa Mesin Fotostat PTJ",
        "dept": "Jabatan Bendahari",
        "circular": "Garis Panduan Penjimatan Perbelanjaan Awam",
        "activity": "Photostat Machine Lease Approval",
        "mandatory": "Conditional",
    },
    "brg arahan bayaran.doc": {
        "code": "BEN-ARAH-BAYAR",
        "title": "Borang Penghantaran Bil / Arahan Bayaran (Invois / Tuntutan)",
        "dept": "Jabatan Bendahari",
        "circular": "Arahan Perbendaharaan Prosedur Bayaran Bil",
        "activity": "Bill Payment Voucher Submission",
        "mandatory": "Mandatory",
    },
    "brgmaklumatakaun.doc": {
        "code": "BEN-EFT-VEND",
        "title": "Borang Maklumat Akaun Bank Penerima Bayaran EFT (Syarikat / Individu)",
        "dept": "Jabatan Bendahari",
        "circular": "Tatacara Bayaran Secara Electronic Fund Transfer (EFT)",
        "activity": "Vendor / Payee Bank EFT Setup",
        "mandatory": "Mandatory",
    },
    "kewpa-34---format-surat-lantikan-jawatankuasa-penyiasat-kehilangan-aset-alih.pdf": {
        "code": "KEW.PA-34",
        "title": "KEW.PA-34: Format Surat Pelantikan Jawatankuasa Penyiasat Kehilangan Aset",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Perbendaharaan Tatacara Pengurusan Aset Alih (AM 2.8)",
        "activity": "Asset Loss Investigation Committee",
        "mandatory": "Mandatory",
    },
    "lampiran-l---laporan-awal-kehilangan-new-format-kewpa33.docx": {
        "code": "KEW.PA-33",
        "title": "KEW.PA-33: Laporan Awal Kehilangan Aset Alih Kerajaan (Lampiran L)",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Perbendaharaan Tatacara Pengurusan Aset Alih (AM 2.8)",
        "activity": "Asset Loss Initial Incident Report",
        "mandatory": "Mandatory",
    },
    "lampiran-m---laporan-akhir-kehilangan-new.docx": {
        "code": "KEW.PA-35",
        "title": "KEW.PA-35: Laporan Akhir Kehilangan Aset Alih Kerajaan (Lampiran M)",
        "dept": "Jabatan Bendahari",
        "circular": "Pekeliling Perbendaharaan Tatacara Pengurusan Aset Alih (AM 2.8)",
        "activity": "Asset Loss Final Investigation Report",
        "mandatory": "Mandatory",
    },
    "latestclaimform1.xls": {
        "code": "BEN-TUNTUT-GEN",
        "title": "Borang Tuntutan Pelbagai Perbelanjaan Rasmi (General Claim Form)",
        "dept": "Jabatan Bendahari",
        "circular": "Garis Panduan Tuntutan Perbelanjaan Rasmi Kakitangan",
        "activity": "General Official Expense Claim",
        "mandatory": "Mandatory",
    },
    "permohonan bayar balik.doc": {
        "code": "BEN-REFUND",
        "title": "Borang Permohonan Bayaran Balik Yuran / Lebihan Bayaran",
        "dept": "Jabatan Bendahari",
        "circular": "Tatacara Bayaran Balik Hasil Universiti",
        "activity": "Fee Refund Request",
        "mandatory": "Conditional",
    },
    "stor--borang-permohonan-pembelian-stok-2.docx": {
        "code": "BEN-STOR-STOK",
        "title": "Borang Permohonan Pembelian Stok / Bekalan Stor PTJ",
        "dept": "Jabatan Bendahari",
        "circular": "Tatacara Pengurusan Stor Kerajaan (TPS)",
        "activity": "Store Stock Requisition",
        "mandatory": "Mandatory",
    },
    "template-cvp.xlsx": {
        "code": "BEN-TEMPL-CVP",
        "title": "Templat Analisis Kos-Volum-Untung (Cost-Volume-Profit Analysis Template)",
        "dept": "Jabatan Bendahari",
        "circular": "Garis Panduan Perundingan & Penetapan Yuran Kursus/Seminar",
        "activity": "Financial CVP Modeling",
        "mandatory": "Optional",
    },
    "template-procost.zip": {
        "code": "BEN-TEMPL-PROCOST",
        "title": "Pakej Templat Pengiraan Kos Projek (Project Costing Templates)",
        "dept": "Jabatan Bendahari",
        "circular": "Garis Panduan Pengurusan Projek & Perundingan UUM",
        "activity": "Project Costing Modeling",
        "mandatory": "Optional",
    },

    # RMC Forms
    "BORANG PENERIMAAN ASET_PINDAAN 15 MEI 2025.docx": {
        "code": "RMC-ASET-TERIMA",
        "title": "Borang Penerimaan Aset & Inventori Penyelidikan (Pindaan Mei 2025)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) / Tatacara Pengurusan Aset RMC",
        "activity": "Research Asset Acceptance",
        "mandatory": "Mandatory",
    },
    "Borang_Pendaftaran_Projek_Penyelidikan_dalam_RaIIS__2_2_2026.docx": {
        "code": "RMC 001",
        "title": "Borang Permohonan Pendaftaran Projek Penyelidikan Dalam Sistem RaIIS (RMC 001)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) - Garis Panduan Pengurusan Penyelidikan",
        "activity": "Research Project Registration",
        "mandatory": "Mandatory",
    },
    "Borang_Pendaftaran_Projek_Perundingan_dalam_RaIIS__13_JAN_2026.docx": {
        "code": "RMC-CONS-01",
        "title": "Borang Permohonan Pendaftaran Projek Perundingan Dalam Sistem RaIIS",
        "dept": "Research Management Centre (RMC)",
        "circular": "Garis Panduan Perundingan Universiti Utara Malaysia 2024",
        "activity": "Consultancy Project Registration",
        "mandatory": "Mandatory",
    },
    "Borang_Perakuan_Tamat_Penyelidikan_Updated_2Mei2025.docx": {
        "code": "RMC-TAMAT",
        "title": "Senarai Semak & Borang Perakuan Tamat Penyelidikan (Pindaan Mei 2025)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) - Prosedur Penutupan Projek",
        "activity": "Research Project Closeout",
        "mandatory": "Mandatory",
    },
    "Borang_Permohonan_Belian_Perolehan_Penyelidikan_Perundingan.docx": {
        "code": "RMC 023",
        "title": "Borang Permohonan Perolehan Aset & Inventori Penyelidikan / Perundingan (RMC 023)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Panduan Kod Perbelanjaan & Dokumen 3P UUM",
        "activity": "Research Equipment Procurement",
        "mandatory": "Mandatory",
    },
    "Borang_RMC012-Borang_Permohonan_Pindaan_Vot_Pindaan_29.12.2021.docx": {
        "code": "RMC 012",
        "title": "Borang Permohonan Pindaan Vot Geran Penyelidikan (RMC 012)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) & Panduan Kod Perbelanjaan Penyelidikan",
        "activity": "Grant Vote Amendment (Virement)",
        "mandatory": "Mandatory",
    },
    "Borang_RMC021_Borang_Permohonan_Pertukaran_Ketua_Penambahan_dan_Pengguguran_Tarik_Diri_Ahli_Penyelidik_Pindaan_29.12.2021.docx": {
        "code": "RMC 021",
        "title": "Borang Permohonan Pertukaran Ketua / Ahli Penyelidik (RMC 021)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) - Perubahan Keahlian Projek",
        "activity": "Research Team Member Change",
        "mandatory": "Conditional",
    },
    "Borang_RMC_013_Perakuan_Penerimaan_Bayaran.docx": {
        "code": "RMC 013",
        "title": "Borang Perakuan Penerimaan Bayaran Saguhati / Upah Responden (RMC 013)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) & Panduan Kod Perbelanjaan Penyelidikan",
        "activity": "Respondent / Fieldwork Honorarium",
        "mandatory": "Mandatory",
    },
    "Borang_Tuntutan_Perbelanjaan_Penyelidkan_RIMC_Pindaan_Mac_2023(1).xlsx - BORANG.pdf": {
        "code": "RMC-TUNTUT-VOT",
        "title": "Panduan Potongan Vot & Borang Tuntutan Perbelanjaan Penyelidikan RMC",
        "dept": "Research Management Centre (RMC)",
        "circular": "Panduan Kod Perbelanjaan bagi Geran Penyelidikan",
        "activity": "Research Expense Claim by Vote",
        "mandatory": "Mandatory",
    },
    "Borang_Tuntutan_Perjalanan_2024(1).xlsx - Sheet1.pdf": {
        "code": "BEN-TRV-RMC",
        "title": "Borang Tuntutan Perjalanan, Kursus dan Perpindahan (Kegunaan Penyelidikan)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Superseded by Pekeliling Bendahari Bil. 10/2026 (WP1.4 Mei 2026) & Dokumen 3P UUM",
        "activity": "Research Fieldwork Travel Claim",
        "mandatory": "Mandatory",
        "notes": "Superseded by Pekeliling Bendahari Bil. 10/2026 (WP1.4 Mei 2026); use Lampiran D/E WP1.4",
    },
    "Borang_tuntutan_gaji_pembantu_new_form_2023(1).docx": {
        "code": "RIMC 016",
        "title": "Borang Tuntutan Elaun Pembantu Penyelidik / RA (RIMC 016)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) - Prosedur Pelantikan RA/GRA",
        "activity": "RA Allowance Monthly Claim",
        "mandatory": "Mandatory",
    },
    "FORMAT_LAPORAN_AKHIR.pdf": {
        "code": "RMC-REP-FINAL",
        "title": "Format & Panduan Penyediaan Laporan Akhir Projek Penyelidikan",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) - Laporan Akhir Projek",
        "activity": "Final Research Reporting",
        "mandatory": "Mandatory",
    },
    "RMC006_Borang_Permohonan_Lanjut_Masa_Pindaan_1_Ogos_2023.docx": {
        "code": "RMC 006",
        "title": "Senarai Semak & Borang Permohonan Lanjutan Tempoh Penyelidikan (RMC 006)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) - Lanjutan Tempoh Projek",
        "activity": "Research Extension Request",
        "mandatory": "Conditional",
    },
    "RMC019-Borang_Permohonan_Menjalankan_Aktiviti_Penyelidikan_atau_Perundingan_Menggunakan_Peruntukan_Penyelidikan_atau_Perundingan_pindaan_16_Mac_2023.docx": {
        "code": "RMC 019",
        "title": "Borang Permohonan Menjalankan Aktiviti Penyelidikan / Perundingan (RMC 019)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) & Garis Panduan Perundingan UUM 2024",
        "activity": "Workshop / Fieldwork Approval",
        "mandatory": "Mandatory",
    },
    "RMC_008_Borang_Permohonan_RA_GRA_01122022.docx": {
        "code": "RMC 008",
        "title": "Senarai Semak & Borang Permohonan Lantikan Baru RA / GRA (RMC 008)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) - Pelantikan Pembantu Penyelidik",
        "activity": "RA / GRA Appointment Checklist",
        "mandatory": "Mandatory",
    },
    "Templat_Laporan_Teknikal_atau_Buku_Profil_Penyelidikan_Kemaskini_29.12.21.doc": {
        "code": "RMC-REP-TECH",
        "title": "Templat Laporan Teknikal / Buku Profil Penyelidikan (Pindaan 2021)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Dokumen 3P (Senat 326) - Penerbitan & Profil Penyelidikan",
        "activity": "Technical Report / Profile Book",
        "mandatory": "Optional",
    },
    "Website RMC_Perhatian Penyelidik.pdf": {
        "code": "RMC-NOTICE-CLAIM",
        "title": "Panduan & Perhatian Penyelidik Bagi Urusan Tuntutan Perbelanjaan RMC",
        "dept": "Research Management Centre (RMC)",
        "circular": "Garis Panduan Pengurusan Kewangan Penyelidikan RMC",
        "activity": "Research Claim Compliance Notice",
        "mandatory": "Optional",
    },
    "brgmaklumatakaun individu.docx": {
        "code": "BEN-EFT-IND-RMC",
        "title": "Borang Maklumat Akaun Bank Penerima Bayaran EFT (Individu)",
        "dept": "Jabatan Bendahari",
        "circular": "Tatacara Bayaran Secara Electronic Fund Transfer (EFT)",
        "activity": "Individual Bank EFT Setup",
        "mandatory": "Mandatory",
    },
    "brgmaklumatakaun_syarikat - HOTEL.doc": {
        "code": "BEN-EFT-HOTEL",
        "title": "Borang Maklumat Akaun Bank Penerima Bayaran EFT (Syarikat / Hotel)",
        "dept": "Jabatan Bendahari",
        "circular": "Tatacara Bayaran Secara Electronic Fund Transfer (EFT)",
        "activity": "Vendor / Hotel Bank EFT Setup",
        "mandatory": "Mandatory",
    },
    "Borang Permohonan Geran Universiti.docx": {
        "code": "RMC-APP-GU",
        "title": "Borang Permohonan Geran Penyelidikan Universiti (University Grant Application)",
        "dept": "Research Management Centre (RMC)",
        "circular": "Garis Panduan Geran Universiti UUM",
        "activity": "University Grant Application",
        "mandatory": "Mandatory",
    },

    # Global ACE Cybersecurity Certification Forms (CoPED / SOC)
    "Complaint form.pdf": {
        "code": "ACE-FRM-06",
        "title": "Global ACE Certification Complaint Form (CSPD-3-FRM-6-GAS)",
        "dept": "Global ACE Cybersecurity Certification (CoPED / SOC)",
        "circular": "Global ACE Scheme Professional Certification Program Rules",
        "activity": "Cybersecurity Certification Complaint",
        "mandatory": "Conditional",
    },
    "Declaration form global ace cert.pdf": {
        "code": "ACE-DECL-1P",
        "title": "Global ACE Certification Conflict of Interest Declaration Form (1-Page)",
        "dept": "Global ACE Cybersecurity Certification (CoPED / SOC)",
        "circular": "Global ACE Scheme Professional Certification Program Rules",
        "activity": "Cybersecurity Certification Declaration",
        "mandatory": "Mandatory",
    },
    "Declaration form.pdf": {
        "code": "ACE-DECL-FULL",
        "title": "Global ACE Certification Declaration Form (Full Scope & COI)",
        "dept": "Global ACE Cybersecurity Certification (CoPED / SOC)",
        "circular": "Global ACE Scheme Professional Certification Program Rules",
        "activity": "Cybersecurity Certification Declaration",
        "mandatory": "Mandatory",
    },
    "Global ace cert exam att slip.pdf": {
        "code": "ACE-EXAM-SLIP",
        "title": "Global ACE Certification Examination Attendance Slip (CISAM)",
        "dept": "Global ACE Cybersecurity Certification (CoPED / SOC)",
        "circular": "Global ACE Certification Examination Announcement & Hall Rules",
        "activity": "Cybersecurity Exam Attendance",
        "mandatory": "Mandatory",
    },
    "Invigilation report head.pdf": {
        "code": "ACE-INVIG-RPT",
        "title": "Global ACE Certification Invigilation Report (Head Invigilator)",
        "dept": "Global ACE Cybersecurity Certification (CoPED / SOC)",
        "circular": "Global ACE Certification Examination Announcement & Hall Rules",
        "activity": "Cybersecurity Exam Invigilation",
        "mandatory": "Mandatory",
    },

    # CoPED / SOC Forms
    "Form intern abbas.pdf": {
        "code": "SOC-INTERN-P73A",
        "title": "SOC CoPED Industrial Training / Internship Form (UUM/CAS/SOC/P-73)",
        "dept": "CoPED — School of Computing (UUM CAS)",
        "circular": "UUM/CAS/SOC/P-73 Industrial Training Administration",
        "activity": "SOC CoPED Internship Administration",
        "mandatory": "Conditional",
    },
    "Form lia.pdf": {
        "code": "SOC-INTERN-P73B",
        "title": "SOC CoPED Industrial Training / Internship Form — Record B (UUM/CAS/SOC/P-73)",
        "dept": "CoPED — School of Computing (UUM CAS)",
        "circular": "UUM/CAS/SOC/P-73 Industrial Training Administration",
        "activity": "SOC CoPED Internship Administration",
        "mandatory": "Conditional",
    },
}

def clean_artifacts(root_dir):
    """Clean Windows metadata stream artifacts and desktop.ini files."""
    cleaned = 0
    for root, _, files in os.walk(root_dir):
        for f in files:
            if ":Zone.Identifier" in f or f.lower() == "desktop.ini":
                try:
                    os.remove(os.path.join(root, f))
                    cleaned += 1
                except OSError:
                    pass
    return cleaned

def compute_md5(filepath):
    """Compute MD5 hash to detect duplicate files."""
    h = hashlib.md5()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def extract_text_from_pdf(filepath, use_ocr=True):
    """Extract text from PDF using pdftotext, running OCR on scanned cover pages (even in hybrid PDFs)."""
    text = ""
    page1_text = ""
    try:
        res1 = subprocess.run(["pdftotext", "-f", "1", "-l", "1", filepath, "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        page1_text = res1.stdout.decode("utf-8", errors="ignore").strip()
        res = subprocess.run(["pdftotext", "-f", "1", "-l", "3", filepath, "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
        text = res.stdout.decode("utf-8", errors="ignore").strip()
    except (subprocess.SubprocessError, OSError) as exc:
        logger.debug(f"pdftotext failed on {filepath}: {exc}")

    if (len(page1_text) < 40 or len(text) < 50) and use_ocr:
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                img_prefix = os.path.join(tmpdir, "page")
                subprocess.run(
                    ["pdftoppm", "-png", "-r", "150", "-f", "1", "-l", "2", filepath, img_prefix],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=25,
                )
                imgs = sorted(os.path.join(tmpdir, f) for f in os.listdir(tmpdir) if f.endswith(".png"))
                ocr_parts = []
                for idx, img_path in enumerate(imgs, 1):
                    ocr_out = os.path.join(tmpdir, f"ocr_{idx}")
                    subprocess.run(
                        ["tesseract", img_path, ocr_out],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        timeout=30,
                    )
                    if os.path.exists(ocr_out + ".txt"):
                        with open(ocr_out + ".txt", "r", encoding="utf-8", errors="ignore") as f:
                            part = f.read().strip()
                            if part:
                                ocr_parts.append(part)
                if ocr_parts:
                    ocr_text = "\n\n".join(ocr_parts)
                    text = f"{ocr_text}\n\n{text}".strip() if text else ocr_text
        except (subprocess.SubprocessError, OSError) as exc:
            logger.debug(f"PDF OCR failed on {filepath}: {exc}")

    return text

def extract_text_from_docx(filepath):
    """Extract text from .docx file via zipfile and ElementTree."""
    try:
        with zipfile.ZipFile(filepath, "r") as z:
            xml_content = z.read("word/document.xml")
        tree = ET.fromstring(xml_content)
        texts = []
        for p in tree.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
            t = "".join(n.text for n in p.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t") if n.text)
            if t.strip():
                texts.append(t.strip())
        return "\n".join(texts)
    except (zipfile.BadZipFile, KeyError, ET.ParseError, OSError) as exc:
        logger.debug(f"DOCX extraction failed on {filepath}: {exc}")
        return ""

def extract_text_from_doc(filepath):
    """Extract readable text strings from legacy .doc or .xls file."""
    try:
        with open(filepath, "rb") as f:
            data = f.read()
        words = re.findall(rb"[\x20-\x7E]{4,}", data)
        return "\n".join(w.decode("latin1", errors="ignore").strip() for w in words if len(w.strip()) > 3)
    except OSError as exc:
        logger.debug(f"Legacy DOC/XLS extraction failed on {filepath}: {exc}")
        return ""

def extract_text_from_xlsx(filepath):
    """Extract strings from .xlsx file."""
    try:
        with zipfile.ZipFile(filepath, "r") as z:
            if "xl/sharedStrings.xml" in z.namelist():
                sst = ET.fromstring(z.read("xl/sharedStrings.xml"))
                texts = []
                for si in sst.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si"):
                    t = "".join(n.text for n in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t") if n.text)
                    if t.strip():
                        texts.append(t.strip())
                return "\n".join(texts)
    except (zipfile.BadZipFile, KeyError, ET.ParseError, OSError) as exc:
        logger.debug(f"XLSX extraction failed on {filepath}: {exc}")
    return ""

def clean_title_text(t):
    """Clean extra spaces, commas, and normalize casing for titles."""
    t = re.sub(r"[\r\n\t]+", " ", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    # Remove leading colons or punctuation
    t = re.sub(r"^[:\-\s]+", "", t)
    # If entirely uppercase, convert to title case
    if t.isupper() and len(t) > 10:
        t = t.title()
    return t

def parse_circular_metadata(filename, filepath, raw_text, dept_key):
    """Extract structured metadata from circular text and filename."""
    dept_name = DEPT_MAPPING.get(dept_key.lower(), dept_key.upper())

    # 1. Parse Reference Number
    ref_no = ""
    m_ref = re.search(r"(PEKELILING\s+(?:BENDAHARI\s+)?BIL\.?\s*[\d\w\/\.\-]+(?:\s*TAHUN\s*\d{4})?)", raw_text, re.IGNORECASE)
    if m_ref:
        ref_no = " ".join(m_ref.group(1).split())
    elif "senat 326" in filename.lower() or "senat 326" in raw_text.lower():
        ref_no = "Kelulusan Senat 326"
    elif "senat" in filename.lower() or "senat" in raw_text.lower():
        m_s = re.search(r"Senat\s*(\d+)", filename + " " + raw_text, re.IGNORECASE)
        ref_no = f"Kelulusan Senat {m_s.group(1)}" if m_s else "Senat UUM"
    elif "pk 7.1" in filename.lower() or "pk 7.1" in raw_text.lower():
        ref_no = "1Pekeliling Perbendaharaan PK 7.1"
    elif "pk 7.5" in filename.lower() or "pk 7.5" in raw_text.lower():
        ref_no = "1Pekeliling Perbendaharaan PK 7.5"
    elif "kjp" in filename.lower():
        ref_no = "Kementerian Ekonomi Bil 1/2024 (KJP)"
    elif "frgs" in filename.lower():
        ref_no = "KPT FRGS 2025"
    elif "trgs" in filename.lower():
        ref_no = "KPT TRGS-SF 2024"
    elif "prgs" in filename.lower():
        ref_no = "KPT PRGS 2025"
    elif "pprn" in filename.lower():
        ref_no = "PPRN 2.0 (Pindaan 2025)"
    elif "satreps" in filename.lower():
        ref_no = "SATREPS FY2026"
    elif "dsrg" in filename.lower():
        ref_no = "MCMC DSRG 2025"
    elif "rules global ace" in filename.lower():
        ref_no = "Global ACE Exam Rules"
    elif "uum/cas/soc/coped" in raw_text.lower():
        m_cop = re.search(r"(UUM/CAS/SOC/CoPED/[A-Za-z0-9\-]+(?:\s*-\s*\d+)?)", raw_text, re.IGNORECASE)
        ref_no = re.sub(r"\s+", "", m_cop.group(1)).strip() if m_cop else "UUM/CAS/SOC/CoPED"
    elif "ptptn.600" in raw_text.lower() or "ptptn" in filename.lower() or "pnjaman" in filename.lower():
        ref_no = "PTPTN.600-2/2/5 JLD 33 (KPT-iP)"
    elif "kpt.600-10/2/27" in raw_text.lower():
        ref_no = "KPT.600-10/2/27 Jld. 2"

    # Fallback to filename patterns
    if not ref_no or len(ref_no) < 4:
        m_fn = re.search(r"(?:pekeliling[-_ ]bend(?:ahari)?[-_ ]bil[-_ ]*|pb[-_ ]*)([\d\.\-\/]+)[-_ ](\d{4})", filename, re.IGNORECASE)
        if m_fn:
            ref_no = f"Pekeliling Bendahari Bil. {m_fn.group(1)}/{m_fn.group(2)}"
        elif re.match(r"^\d{4}-\d+", filename):
            parts = filename.replace(".pdf", "").split("-")
            ref_no = f"Pekeliling Bendahari Bil. {int(parts[1])}/{parts[0]}"
        elif re.match(r"^\d+-\d{4}", filename):
            parts = filename.replace(".pdf", "").split("-")
            ref_no = f"Pekeliling Bendahari Bil. {parts[0]}/{parts[1]}"
        elif "panduan perundingan" in filename.lower():
            ref_no = "UUM/RMC/2024"
        elif "panduan perolehan sebutharga" in filename.lower():
            ref_no = "UUM Sebutharga 2024"
        else:
            ref_no = os.path.splitext(filename)[0].replace("_", " ").title()

    # 2. Extract Date & Year
    effective_date = ""
    year = ""
    m_date = re.search(r"(\d{1,2}\s+(?:Januari|Februari|Mac|April|Mei|Jun|Julai|Ogos|September|Oktober|November|Disember|January|February|March|May|June|July|August|October|December)\s+20\d\d)", raw_text, re.IGNORECASE)
    if m_date:
        effective_date = m_date.group(1).strip()
        m_yr = re.search(r"20\d\d", effective_date)
        if m_yr:
            year = m_yr.group(0)

    if not year:
        m_all_yr = re.findall(r"20\d\d", filename + " " + raw_text)
        if m_all_yr:
            year = m_all_yr[0]
            effective_date = year
        else:
            # Check 2-digit year in filename like _26 or 13-2009
            m_short = re.search(r"[-_](2[0-6])\.pdf", filename)
            if m_short:
                year = "20" + m_short.group(1)
                effective_date = year
            else:
                year = "Unknown"
                effective_date = "Unknown"

    # 3. Extract Title
    title = ""
    lines = [line.strip() for line in raw_text.split("\n") if line.strip()]
    for i, line in enumerate(lines[:35]):
        if re.search(r"(Dato\'|Prof\.|Tuan\/Puan|Dato\/Tuan\/Puan)", line, re.IGNORECASE):
            sub_lines = [sub for sub in lines[i+1:i+5] if not sub.startswith("Dengan ") and not sub.startswith("Merujuk ") and len(sub) > 3]
            if sub_lines:
                title = " ".join(sub_lines[:2])
            break
        elif re.search(r"^(TAJUK|PERKARA|SUBJECT)\s*[:\-]", line, re.IGNORECASE):
            title = re.sub(r"^(TAJUK|PERKARA|SUBJECT)\s*[:\-]\s*", "", line, flags=re.IGNORECASE)
            break

    # If title not found or short, infer from filename
    if not title or len(title) < 8:
        clean_name = os.path.splitext(filename)[0]
        clean_name = re.sub(r"^[0-9\-_]+", "", clean_name)
        clean_name = re.sub(r"pekeliling[-_ ]bendahari[-_ ]bil\.?[-_ ]*[\d\.\-_/]+", "", clean_name, flags=re.IGNORECASE)
        clean_name = clean_name.replace("-", " ").replace("_", " ").strip()
        title = clean_name if len(clean_name) > 6 else os.path.splitext(filename)[0].replace("_", " ")

    title = clean_title_text(title)

    # Clean curated titles for scanned Global ACE, CoPED, and hybrid Bendahari circulars
    curated_titles = {
        "PB10-2026 complete set.pdf": "Menerima Pakai Pekeliling Perbendaharaan WP1.4: Kemudahan Bertugas Rasmi dan Berkursus bagi Pegawai Perkhidmatan Awam Persekutuan (Mei 2026)",
        "pb10-2026-complete-set.pdf": "Menerima Pakai Pekeliling Perbendaharaan WP1.4: Kemudahan Bertugas Rasmi dan Berkursus bagi Pegawai Perkhidmatan Awam Persekutuan (Mei 2026)",
        "Rules global ace.pdf": "Global ACE Certification Examination Announcement & Hall Rules",
        "Pemakliman status prog_.pdf": "Pemakluman Status Program KPT-iP & Persijilan Profesional (KPT)",
        "Penaklumamn capm.pdf": "Pemakluman Program Persijilan CAPM Kementerian Pendidikan Tinggi (KPT)",
        "Status kemudahan pnjaman 1.pdf": "Status Kemudahan Pinjaman PTPTN Bagi Program Tauliah Industri & Profesional (KPT-iP) — Salinan 1",
        "Status ptptn.pdf": "Status Kemudahan Pinjaman PTPTN Bagi Program Tauliah Industri & Profesional (KPT-iP)",
        "Hebahan permohonan pelepasan pelajar_.pdf": "Hebahan & Permohonan Pelepasan Pelajar Mengikuti Kursus Persijilan CoPED",
        "Memohon capm.pdf": "Permohonan Program Persijilan CAPM (CoPED / School of Computing)",
        "Persijilan strata.pdf": "Kunjungan & Perbincangan SKM Negeri Kedah — Demonstrasi Coop Compliant & Persijilan Strata",
        "Change date training.pdf": "Confirmation of Training Date Change — CAPM Cohort 2 (15–18 Sept 2026)",
        "Capm list cohort 2.pdf": "Updated CAPM Cohort 2 Participant List for Training (CoPED)",
        "Cohort 2 capm list.pdf": "CAPM Cohort 2 Participant List for Training (CoPED)",
        "Meeting log 30th sep 26.pdf": "CoPED Training Schedules, Cohort Progress & Exam Preparation Meeting Log (30 Sept 2026)",
    }
    if filename in curated_titles:
        title = curated_titles[filename]

    # 4. Determine Category
    category = "Financial Governance & Policy"
    text_corpus = (filename + " " + title + " " + raw_text[:400]).lower()
    for cat_name, patterns in CATEGORIES:
        if any(re.search(p, text_corpus) for p in patterns):
            category = cat_name
            break

    # 5. Lifecycle Status (Active vs Superseded)
    status = "Active"
    supersedes = ""
    low_fn = filename.lower()
    if "pb10-2026" in low_fn:
        ref_no = "PEKELILING BENDAHARI BIL. 10/2026"
        category = "Travel & Mileage Claims"
        effective_date = "17 Ogos 2026"
        year = "2026"
        status = "Active"
        supersedes = (
            "Pekeliling Bendahari Bil. 3/2023, Pekeliling Bendahari Bil. 8/2024, "
            "Pekeliling Bendahari Bil. 2/2020, Pekeliling Bendahari Bil. 3/2020, "
            "Pekeliling Bendahari Bil. 11/2014, Pekeliling Bendahari Bil. 4/2011 & PP WP1.4 (Januari 2026)"
        )
    elif low_fn in (
        "pb_2-2020.pdf",
        "pekeliling_bendahari_bil_3_2020.pdf",
        "pekeliling_bil_11.pdf",
        "2011-04.pdf",
    ):
        status = "Superseded"
    elif "gaji" in text_corpus:
        if year != "2026" and year != "2025" and year != "Unknown":
            status = "Superseded"
            supersedes = f"Tarikh Pembayaran Gaji {int(year)-1}" if year.isdigit() else ""
    elif "akhir tahun" in text_corpus:
        if year != "2026" and year != "Unknown":
            status = "Superseded"
            supersedes = f"Urusan Akhir Tahun {int(year)-1}" if year.isdigit() else ""
    elif "perbatuan" in text_corpus or "kadar elaun" in text_corpus or low_fn == "pb-8-2024.pdf":
        if year and year.isdigit() and int(year) < 2026:
            status = "Superseded"
    elif "penyelidik muda" in text_corpus:
        if year == "2025":
            status = "Superseded"
            supersedes = "Garis Panduan Penyelidikan Penyelidik Muda 2024"
    elif "pprn" in text_corpus and "bil 1" in low_fn:
        status = "Superseded"

    # 6. Attached / Required Forms
    req_forms = []
    if "pb10-2026" in low_fn:
        req_forms = [
            "Lampiran D (Borang Tuntutan Elaun Perjalanan Dalam Negeri WP1.4)",
            "Lampiran E (Borang Tuntutan Elaun Perjalanan Luar Negeri WP1.4)",
        ]
    else:
        form_matches = re.findall(r"(RMC\s*\d+|KEW\.PA[\-\s]*\d+|BORANG\s+[A-Z0-9\-_]+)", raw_text[:1200], re.IGNORECASE)
        for fm in form_matches:
            fm_clean = " ".join(fm.split()).upper()
            if fm_clean not in req_forms and len(fm_clean) > 4:
                req_forms.append(fm_clean)

    if not req_forms:
        if "perjalanan" in text_corpus or "perbatuan" in text_corpus:
            req_forms.append("Borang Tuntutan Perjalanan (Terkini)")
        elif "saguhati" in text_corpus or "wp1.8" in text_corpus:
            req_forms.append("Borang Tuntutan Bayaran Saguhati Pensyarah/Penceramah")
        elif "dokumen 3p" in text_corpus or "senat 326" in text_corpus:
            req_forms.append("RMC 001, RMC 006, RMC 008, RMC 012, RMC 016, RMC 019, RMC 021, RMC 023, Borang Perakuan Tamat")
        elif "geran" in text_corpus:
            req_forms.append("RMC 001 (Pendaftaran Projek RaIIS), RMC 008 (Lantikan RA/GRA)")
        elif "perundingan" in text_corpus:
            req_forms.append("Borang Pendaftaran Perundingan RaIIS, RMC 019")
        elif "kad kredit" in text_corpus or "kkk" in text_corpus:
            req_forms.append("Borang Arahan Bayaran Kad Kredit Korporat")

    return {
        "ref_no": ref_no,
        "title": title,
        "department": dept_name,
        "category": category,
        "effective_date": effective_date,
        "year": year,
        "status": status,
        "supersedes": supersedes,
        "required_forms": ", ".join(req_forms) if req_forms else "-",
        "filename": filename,
        "filepath": filepath,
    }

# "ICC004_Borang_TRL" -> ICC, 004; plain titles like "Borang_Balik_Awal" do not match.
_FILENAME_FORM_CODE_RE = re.compile(r"^([A-Za-z]{2,6})[-_ ]?(\d{2,4})(?=[-_ ]|$)")


def parse_form_metadata(filename, filepath, raw_text, dept_key):
    """Extract metadata for official forms and templates."""
    dept_name = DEPT_MAPPING.get(dept_key.lower(), dept_key.upper())
    ext = os.path.splitext(filename)[1].lower()

    # Check exact registry first
    if filename in EXACT_FORM_REGISTRY:
        info = EXACT_FORM_REGISTRY[filename]
        return {
            "form_code": info["code"],
            "title": info["title"],
            "department": info["dept"],
            "related_circular": info["circular"],
            "activity_type": info["activity"],
            "is_mandatory": info["mandatory"],
            "filename": filename,
            "filepath": filepath,
            "format": ext.replace(".", "").upper(),
            "notes": info.get("notes") or f"Standard UUM template ({ext.replace('.', '').upper()})",
        }

    # Fallback: a real code at the start of the file name (ICC004_Borang_...), else filled with the form ID later.
    code_match = _FILENAME_FORM_CODE_RE.match(os.path.splitext(filename)[0])
    form_code = f"{code_match.group(1)}{code_match.group(2)}".upper() if code_match else ""
    title = os.path.splitext(filename)[0].replace("_", " ").replace("-", " ").title()

    return {
        "form_code": form_code,
        "title": title,
        "department": dept_name,
        "related_circular": "Dokumen 3P / Pekeliling Bendahari",
        "activity_type": "Administrative / Financial",
        "is_mandatory": "Mandatory",
        "filename": filename,
        "filepath": filepath,
        "format": ext.replace(".", "").upper(),
        "notes": f"Standard UUM template ({ext.replace('.', '').upper()})",
    }

class ExcelWriter:
    """Creates a standards-compliant OpenXML (.xlsx) file without external dependencies."""

    @staticmethod
    def escape_xml(s):
        return xml.sax.saxutils.escape(str(s if s is not None else ""))

    @classmethod
    def write_workbook(cls, out_path, sheet1_name, sheet1_headers, sheet1_rows, sheet2_name, sheet2_headers, sheet2_rows):
        shared_strings = []
        string_map = {}

        def get_str_id(val):
            s = str(val if val is not None else "")
            if s not in string_map:
                string_map[s] = len(shared_strings)
                shared_strings.append(s)
            return string_map[s]

        def build_sheet_xml(headers, rows):
            cols_xml = "<cols>"
            for i in range(1, len(headers) + 1):
                max_len = len(headers[i - 1])
                for r in rows:
                    if i - 1 < len(r):
                        max_len = max(max_len, len(str(r[i - 1])))
                width = min(max(max_len + 3, 14), 55)
                cols_xml += f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>'
            cols_xml += "</cols>"

            sheet_data = "<sheetData>"
            sheet_data += f'<row r="1" spans="1:{len(headers)}">'
            for c_idx, h in enumerate(headers, 1):
                col_letter = chr(64 + c_idx) if c_idx <= 26 else f"A{chr(64 + c_idx - 26)}"
                s_id = get_str_id(h)
                sheet_data += f'<c r="{col_letter}1" t="s" s="1"><v>{s_id}</v></c>'
            sheet_data += "</row>"

            for r_idx, row in enumerate(rows, 2):
                sheet_data += f'<row r="{r_idx}" spans="1:{len(headers)}">'
                for c_idx, val in enumerate(row, 1):
                    col_letter = chr(64 + c_idx) if c_idx <= 26 else f"A{chr(64 + c_idx - 26)}"
                    s_id = get_str_id(val)
                    sheet_data += f'<c r="{col_letter}{r_idx}" t="s"><v>{s_id}</v></c>'
                sheet_data += "</row>"
            sheet_data += "</sheetData>"

            last_col = chr(64 + len(headers)) if len(headers) <= 26 else f"A{chr(64 + len(headers) - 26)}"
            auto_filter = f'<autoFilter ref="A1:{last_col}{max(len(rows) + 1, 1)}"/>'

            return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
{cols_xml}
{sheet_data}
{auto_filter}
</worksheet>"""

        sheet1_xml = build_sheet_xml(sheet1_headers, sheet1_rows)
        sheet2_xml = build_sheet_xml(sheet2_headers, sheet2_rows)

        sst_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="{len(shared_strings)}" uniqueCount="{len(shared_strings)}">"""
        for s in shared_strings:
            sst_xml += f"<si><t>{cls.escape_xml(s)}</t></si>"
        sst_xml += "</sst>"

        content_types = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>"""

        rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

        wb_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>
<Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

        wb_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets>
<sheet name="{sheet1_name}" sheetId="1" r:id="rId1"/>
<sheet name="{sheet2_name}" sheetId="2" r:id="rId2"/>
</sheets>
</workbook>"""

        styles_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<fonts count="2">
<font><sz val="11"/><name val="Calibri"/><color rgb="FF000000"/></font>
<font><b/><sz val="11"/><name val="Calibri"/><color rgb="FFFFFFFF"/></font>
</fonts>
<fills count="3">
<fill><patternFill patternType="none"/></fill>
<fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/></patternFill></fill>
</fills>
<borders count="2">
<border><left/><right/><top/><bottom/><diagonal/></border>
<border><left style="thin"><color rgb="FFD3D3D3"/></left><right style="thin"><color rgb="FFD3D3D3"/></right><top style="thin"><color rgb="FFD3D3D3"/></top><bottom style="thin"><color rgb="FFD3D3D3"/></bottom></border>
</borders>
<cellStyleXfs count="1">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
</cellStyleXfs>
<cellXfs count="2">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1"/>
</cellXfs>
</styleSheet>"""

        if os.path.exists(out_path):
            backup_path = out_path + ".bak"
            try:
                import shutil
                shutil.copy2(out_path, backup_path)
            except OSError as exc:
                logger.warning(f"Failed to write backup {backup_path}: {exc}")

        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", content_types)
            z.writestr("_rels/.rels", rels)
            z.writestr("xl/_rels/workbook.xml.rels", wb_rels)
            z.writestr("xl/workbook.xml", wb_xml)
            z.writestr("xl/styles.xml", styles_xml)
            z.writestr("xl/sharedStrings.xml", sst_xml)
            z.writestr("xl/worksheets/sheet1.xml", sheet1_xml)
            z.writestr("xl/worksheets/sheet2.xml", sheet2_xml)

def _load_existing_tracker_ids(excel_path, cache):
    """Load existing File_Path -> ID and MD5 -> ID maps from circular_Forms_tracker.xlsx to keep IDs stable."""
    circ_by_path = {}
    circ_by_hash = {}
    form_by_path = {}
    form_by_hash = {}
    if not excel_path or not os.path.exists(excel_path):
        return circ_by_path, circ_by_hash, form_by_path, form_by_hash

    rel_hash_map = {}
    for abs_p, meta in (cache or {}).items():
        h = meta.get("hash") if isinstance(meta, dict) else None
        if h:
            rel_p = os.path.relpath(abs_p, BASE_DIR).replace("\\", "/")
            rel_hash_map[rel_p] = h

    try:
        with zipfile.ZipFile(excel_path, "r") as z:
            shared_strings = []
            if "xl/sharedStrings.xml" in z.namelist():
                sst = ET.fromstring(z.read("xl/sharedStrings.xml"))
                for si in sst.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si"):
                    t = "".join(n.text for n in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t") if n.text)
                    shared_strings.append(t)

            def parse_rows(sheet_path):
                if sheet_path not in z.namelist():
                    return []
                sheet = ET.fromstring(z.read(sheet_path))
                rows = []
                for row in sheet.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row"):
                    vals = []
                    for c in row.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"):
                        v = c.find("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v")
                        val = v.text if v is not None else ""
                        if c.attrib.get("t") == "s" and val.isdigit():
                            val = shared_strings[int(val)]
                        vals.append(val)
                    rows.append(vals)
                return rows

            for r in parse_rows("xl/worksheets/sheet1.xml")[1:]:
                if len(r) >= 10 and r[0] and r[9]:
                    rp = r[9].replace("\\", "/")
                    circ_by_path[rp] = r[0]
                    if rp in rel_hash_map:
                        circ_by_hash[rel_hash_map[rp]] = r[0]

            for r in parse_rows("xl/worksheets/sheet2.xml")[1:]:
                if len(r) >= 8 and r[0] and r[7]:
                    rp = r[7].replace("\\", "/")
                    form_by_path[rp] = r[0]
                    if rp in rel_hash_map:
                        form_by_hash[rel_hash_map[rp]] = r[0]
    except (zipfile.BadZipFile, KeyError, ET.ParseError, OSError) as exc:
        logger.warning(f"Failed to read existing tracker IDs from {excel_path}: {exc}")

    return circ_by_path, circ_by_hash, form_by_path, form_by_hash


def _extract_id_seq(doc_id):
    m = re.search(r"-(\d+)$", doc_id or "")
    return int(m.group(1)) if m else 0


def process_all_documents(use_ocr=True, force_ocr=False, existing_excel=DEFAULT_EXCEL_OUT):
    """Scan and process all documents across all departments."""
    cache = {}
    if os.path.exists(CACHE_FILE) and not force_ocr:
        try:
            with open(CACHE_FILE, "r") as f:
                cache = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning(f"Failed to load metadata cache {CACHE_FILE}: {exc}")
            cache = {}

    circ_by_path, circ_by_hash, form_by_path, form_by_hash = _load_existing_tracker_ids(existing_excel, cache)

    circulars = []
    forms = []
    seen_hashes = {}
    duplicates = []

    ptj_folders = [
        ("Bedahari", "02_Circulars", "circular"),
        ("Bedahari", "02_forms", "form"),
        ("RMC", "01_Circulars", "circular"),
        ("RMC", "01_Forms", "form"),
        ("ICC", "03_Circulars", "circular"),
        ("ICC", "03_forms", "form"),
        ("JUU", "04_circulars", "circular"),
        ("JUU", "04_statute", "circular"),
        ("JUU", "04_forms", "form"),
        ("global Ace", "", "mixed"),
        ("coped form", "", "mixed"),
        ("Form office admin", "", "form"),
    ]

    print("[*] Scanning circular_forms directories...")

    for dept, folder, doc_type in ptj_folders:
        dir_path = os.path.join(CIRCULAR_FORMS_DIR, dept, folder) if folder else os.path.join(CIRCULAR_FORMS_DIR, dept)
        if not os.path.exists(dir_path):
            continue

        files = sorted(os.listdir(dir_path))
        for filename in files:
            if filename.startswith(".") or ":Zone.Identifier" in filename or filename.lower() == "desktop.ini":
                continue

            filepath = os.path.join(dir_path, filename)
            if not os.path.isfile(filepath):
                continue

            # Check duplicate hash
            file_hash = compute_md5(filepath)
            if file_hash in seen_hashes:
                duplicates.append((filename, seen_hashes[file_hash]))
                continue
            seen_hashes[file_hash] = filepath

            cached_meta = cache.get(filepath)
            raw_text = ""
            if cached_meta:
                raw_text = cached_meta.get("raw_text", "")
            else:
                ext = os.path.splitext(filename)[1].lower()
                if ext == ".pdf":
                    raw_text = extract_text_from_pdf(filepath, use_ocr=use_ocr)
                elif ext == ".docx":
                    raw_text = extract_text_from_docx(filepath)
                elif ext in [".doc", ".xls"]:
                    raw_text = extract_text_from_doc(filepath)
                elif ext == ".xlsx":
                    raw_text = extract_text_from_xlsx(filepath)

                cache[filepath] = {"raw_text": raw_text[:3000], "hash": file_hash}

            # Check if this is a form
            low_fn = filename.lower()
            is_form = (
                doc_type == "form"
                or ("borang permohonan geran universiti" in low_fn)
                or (
                    doc_type == "mixed"
                    and (
                        filename in EXACT_FORM_REGISTRY
                        or any(tok in low_fn for tok in ("form", "borang", "slip", "invigilation report"))
                    )
                )
            )

            if is_form:
                meta = parse_form_metadata(filename, os.path.relpath(filepath, BASE_DIR), raw_text, dept)
                meta["_hash"] = file_hash
                forms.append(meta)
            else:
                meta = parse_circular_metadata(filename, os.path.relpath(filepath, BASE_DIR), raw_text, dept)
                meta["_hash"] = file_hash
                circulars.append(meta)

    # Save cache
    try:
        with open(CACHE_FILE, "w") as f:
            json.dump(cache, f, indent=2)
    except OSError as exc:
        logger.warning(f"Failed to save metadata cache {CACHE_FILE}: {exc}")

    # Sort Circulars: Original PTJs first, then JUU, then Global ACE / CoPED so existing IDs never shift
    def circ_sort_key(c):
        status_rank = 0 if c["status"] == "Active" else 1
        year_val = int(c["year"]) if c["year"].isdigit() else 0
        dept_s = c["department"]
        dept_rank = 2 if ("Global ACE" in dept_s or "CoPED" in dept_s) else (1 if "JUU" in dept_s else 0)
        return (dept_rank, dept_s, status_rank, c["category"], -year_val, c["ref_no"])

    circulars.sort(key=circ_sort_key)

    used_circ_ids = set()
    max_circ_seq = max((_extract_id_seq(cid) for cid in circ_by_path.values()), default=0)
    for c in circulars:
        rp = c["filepath"].replace("\\", "/")
        existing_id = circ_by_path.get(rp) or circ_by_hash.get(c.get("_hash", ""))
        if existing_id and existing_id not in used_circ_ids:
            c["id"] = existing_id
            used_circ_ids.add(existing_id)
        else:
            c["id"] = ""

    for c in circulars:
        if not c["id"]:
            dept_s = c["department"]
            if "Bendahari" in dept_s:
                c_code = "BEN"
            elif "RMC" in dept_s:
                c_code = "RMC"
            elif "JUU" in dept_s:
                c_code = "JUU"
            elif "Global ACE" in dept_s:
                c_code = "ACE"
            elif "CoPED" in dept_s:
                c_code = "CPD"
            else:
                c_code = "CIRC"
            max_circ_seq += 1
            c["id"] = f"CIRC-{c_code}-{max_circ_seq:03d}"
            used_circ_ids.add(c["id"])
        c.pop("_hash", None)

    # Sort Forms: Original PTJs first, then Global ACE / CoPED so existing FORM-*-001..074 IDs never shift
    def form_sort_key(f):
        dept_s = f["department"]
        dept_rank = 1 if ("Global ACE" in dept_s or "CoPED" in dept_s) else 0
        return (dept_rank, dept_s, f["activity_type"], f["form_code"])

    forms.sort(key=form_sort_key)

    used_form_ids = set()
    max_form_seq = max((_extract_id_seq(fid) for fid in form_by_path.values()), default=0)
    for f in forms:
        rp = f["filepath"].replace("\\", "/")
        existing_id = form_by_path.get(rp) or form_by_hash.get(f.get("_hash", ""))
        if existing_id and existing_id not in used_form_ids:
            f["id"] = existing_id
            used_form_ids.add(existing_id)
        else:
            f["id"] = ""

    for f in forms:
        if not f["id"]:
            dept_s = f["department"]
            if "Bendahari" in dept_s:
                f_code = "BEN"
            elif "RMC" in dept_s:
                f_code = "RMC"
            elif "Global ACE" in dept_s:
                f_code = "ACE"
            elif "CoPED" in dept_s:
                f_code = "CPD"
            elif "Pejabat Pentadbiran" in dept_s:
                f_code = "ADM"
            else:
                f_code = "FORM"
            max_form_seq += 1
            f["id"] = f"FORM-{f_code}-{max_form_seq:03d}"
            used_form_ids.add(f["id"])
        # Forms with no official code show their stable form ID instead of a cut-off file name.
        f["form_code"] = f["form_code"] or f["id"]
        f.pop("_hash", None)

    return circulars, forms, duplicates

def run_sorter(clean=True, no_ocr=False, force_ocr=False, output=DEFAULT_EXCEL_OUT, export_json=None):
    """Run the circular & form auto-sorter programmatically without mutating sys.argv."""
    print("=" * 70)
    print("  UUM CIRCULAR & PROJECT DOCUMENT TRACKER AUTOMATION")
    print("=" * 70)

    if clean:
        cleaned_count = clean_artifacts(BASE_DIR)
        if cleaned_count > 0:
            print(f"[+] Cleaned {cleaned_count} Windows artifact (:Zone.Identifier / desktop.ini) files.")

    circulars, forms, duplicates = process_all_documents(
        use_ocr=not no_ocr,
        force_ocr=force_ocr,
        existing_excel=output,
    )

    print("\n[+] Processing Summary:")
    print(f"    - Unique Circulars: {len(circulars)}")
    print(f"    - Unique Forms:     {len(forms)}")
    print(f"    - Duplicates skipped: {len(duplicates)}")
    for d_name, orig in duplicates:
        print(f"      * Skipped duplicate: {d_name} (Matches {orig})")

    circ_headers = [
        "Circular_ID",
        "Ref_No",
        "Title",
        "Department",
        "Category",
        "Effective_Date",
        "Status",
        "Supersedes_Ref_No",
        "Required_Forms",
        "File_Path",
    ]
    circ_rows = [
        [
            c["id"],
            c["ref_no"],
            c["title"],
            c["department"],
            c["category"],
            c["effective_date"],
            c["status"],
            c["supersedes"],
            c["required_forms"],
            c["filepath"],
        ]
        for c in circulars
    ]

    form_headers = [
        "Form_ID",
        "Form_Code",
        "Form_Title",
        "Department",
        "Related_Circular_Ref",
        "Project_Activity_Type",
        "Is_Mandatory",
        "File_Path",
        "File_Format",
        "Notes",
    ]
    form_rows = [
        [
            f["id"],
            f["form_code"],
            f["title"],
            f["department"],
            f["related_circular"],
            f["activity_type"],
            f["is_mandatory"],
            f["filepath"],
            f["format"],
            f["notes"],
        ]
        for f in forms
    ]

    print("\n[*] Generating Excel workbook with standardized sheets ('circulars' & 'forms')...")
    ExcelWriter.write_workbook(
        output,
        "circulars",
        circ_headers,
        circ_rows,
        "forms",
        form_headers,
        form_rows,
    )
    print(f"[✓] Successfully generated: {output}")

    if export_json:
        export_data = {"circulars": circulars, "forms": forms}
        with open(export_json, "w") as f:
            json.dump(export_data, f, indent=2)
        print(f"[✓] Exported metadata JSON to: {export_json}")

    print("\n" + "=" * 70)
    print("  STATUS OVERVIEW:")
    active_circs = sum(1 for c in circulars if c["status"] == "Active")
    superseded_circs = len(circulars) - active_circs
    print(f"  • Circulars: {len(circulars)} total ({active_circs} Active, {superseded_circs} Superseded)")
    print(f"  • Forms:     {len(forms)} total mapped to project activity types")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="UUM Circular & Form Master Tracker Auto-Sorter")
    parser.add_argument("--clean", action="store_true", default=True, help="Clean Windows artifact files before processing")
    parser.add_argument("--no-ocr", action="store_true", help="Disable OCR fallback for scanned PDFs")
    parser.add_argument("--force-ocr", action="store_true", help="Force re-extraction ignoring cache")
    parser.add_argument("--output", default=DEFAULT_EXCEL_OUT, help="Path for output Excel tracker")
    parser.add_argument("--export-json", help="Optional path to export raw metadata as JSON")
    args = parser.parse_args()
    run_sorter(
        clean=args.clean,
        no_ocr=args.no_ocr,
        force_ocr=args.force_ocr,
        output=args.output,
        export_json=args.export_json,
    )

if __name__ == "__main__":
    main()
