# Form Studio Auto-Fill Test Pack (3 Variations, 4 Forms Each)

Each `.md` file contains human-readable reference notes at the top and a single **Auto-Fill Form** JSON block at the bottom (`## Auto-Fill Form (Copy & Paste Once into Quick Auto-Fill)`).

- **1-click paste**: Copy the fenced JSON block at the bottom of any `.md` file, paste it once into **Quick Auto-Fill -> Paste Notes**, and click **Auto-Fill** to populate every field of that form in one shot (no 1-by-1 field pasting needed).
- **1-click upload**: Or click **Upload PDF/CV** inside **Quick Auto-Fill** and select the `.md` file directly.

- **Project Leader & Co-Researcher Staff IDs (`No.Per.`)** are real Universiti Utara Malaysia researcher IDs from `https://experts.uum.edu.my`.
- **IC numbers, mobile numbers, S/O codes, and bank account numbers** are synthetic test values formatted to pass Form Studio's verbatim sensitive-ID check without using real personal data.
- **Section F budgets** obey `CIRC-RMC-165` (`>= RM 5,000.00` minimum, `Vot 21000 <= 40%`, `Vot 35000 <= 40%`, exact line arithmetic).

## Summary of the 3 variations

| Folder | UUM College & School | Real PI & Staff ID (`experts.uum.edu.my`) | Status Branch | Budget Total | Form 3 & 4 Candidate |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `variation_1_cas_computing/` | UUM CAS (School of Computing) | Dr. Muhammad Syafiq bin Mohd Pozi (`5698`), Co-PI: Assoc. Prof. Dr. Muhamad Dzahir Bin Kasa (`2822`) | `Permanent / Tetap` | `RM 28,500.00` | Nurul Izzati binti Kamarulzaman (GRA - New) |
| `variation_2_cob_logistics/` | UUM COB (STML & OYAGSB) | Assoc. Prof. Dr. Noor Hidayah Binti Abu (`2241`), Co-PI: Assoc. Prof. Dr. Nurakmal binti Ahmad Mustaffa (`3264`) | `Permanent / Tetap` | `RM 22,500.00` | Muhammad Hafizuddin bin Zainol (RA - New) |
| `variation_3_colgis_law/` | UUM COLGIS (School of Law & School of Government) | Mumtaj Hassan (`1032`), Co-PIs: Azlin Namili bt. Mohd. Ali @ Ramli (`1128`), Zalinah Bt Ahmad (`860`) | `Contract / Kontrak` | `RM 18,000.00` | Tan Wei Ling (GRA - Extension) |

## Form order in each variation folder

1. `01_RMC-APP-GU.md` -> Open `/?form=FORM-RMC-073` (**RMC-APP-GU: University Grant Application**)
2. `02_RMC-001.md` -> Open `/?form=FORM-RMC-069` (**RMC 001: RaIIS Project Registration**)
3. `03_RMC-008.md` -> Open `/?form=FORM-RMC-060` (**RMC 008: RA / GRA Appointment**)
4. `04_BEN-EFT-IND.md` -> Open `/?form=FORM-BEN-036` (**BEN-EFT-IND: Individual Bank Account**)

---

## Office Admin Scanned PDF Test Pack (`test/office_admin/`, 3 Variations, 4 Forms Each)

Covers 4 representative Pejabat Pentadbiran scanned PDF forms uploaded under `circular_forms/Form office admin/`, reusing the same 3 UUM personas (`variation_1_cas_computing/`, `variation_2_cob_logistics/`, `variation_3_colgis_law/`) plus a synthetic transparent-ready signature PNG (`test/office_admin/sample_signature.png`).

1. `01_FORM-ADM-083_Borang_Ganti_Kelas.md` -> Open `/?form=FORM-ADM-083` (**Borang Ganti Kelas**, 1 page, attach `sample_signature.png` to `Tandatangan dan Cop`)
2. `02_FORM-ADM-091_Borang_Cuti_Gantian.md` -> Open `/?form=FORM-ADM-091` (**Borang Permohonan Cuti Gantian**, 2 pages, attach `sample_signature.png` to `Tandatangan Pemohon`)
3. `03_FORM-ADM-095_Borang_Tempah_Kenderaan.md` -> Open `/?form=FORM-ADM-095` (**Borang Tempah Kenderaan**, 1 page, attach `sample_signature.png` to `Tandatangan Pemohon`)
4. `04_FORM-ADM-084_Borang_Hadir_Persidangan.md` -> Open `/?form=FORM-ADM-084` (**Borang Hadir Persidangan Seminar**, 3 pages)

Paste the fenced JSON block into **Quick Auto-Fill -> Paste Notes** (or upload the `.md` file via **Upload PDF/CV**), optionally upload `test/office_admin/sample_signature.png` on the applicant signature slot, then click **Preview** and **Download Filled Word (.docx)**.

