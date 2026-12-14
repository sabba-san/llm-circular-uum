/**
 * UUM Guide & Forms — interface language (English / Bahasa Melayu).
 *
 * - The choice is stored in the `uum_lang` cookie (so the server can render
 *   <html lang>) and mirrored to localStorage.
 * - Static markup opts in with data-i18n="key" (textContent),
 *   data-i18n-attr="attr:key;attr2:key2" (attributes) and
 *   data-i18n-html is never used: translations are plain text only.
 * - Scripts call UUMi18n.t("key", { n: 3 }).
 */
(function () {
  "use strict";

  const SUPPORTED = ["en", "ms"];
  const COOKIE = "uum_lang";

  const DICT = {
    en: {
      "toast.undo": "Undo",
      "toast.dismiss": "Dismiss notification",
      "toast.undone": "Undone",
      "copy.answer": "Answer copied with citations",
      "copy.question": "Question copied",
      "copy.undone": "Copy undone · clipboard restored",
      "copy.failed": "Couldn't copy. Select the text and press Ctrl+C.",
      "copy.label": "Copy",
      "copy.answerLabel": "Copy answer with citations",
      "copy.questionLabel": "Copy question",
      "cite.page": "p.",
      "cite.sources": "Sources",
      "lang.switch": "Bahasa Melayu",
      "lang.switchLabel": "Tukar ke Bahasa Melayu",
      "lang.group": "Language",
      "theme.group": "Theme",
      "theme.light": "Light",
      "theme.dark": "Dark",
      "rail.newQuestion": "New Question",
      "rail.navLabel": "Workspace views",
      "rail.collapse": "Collapse sidebar",
      "rail.openMenu": "Open navigation",
      "rail.closeMenu": "Close navigation menu",
      "rail.recents": "Recents",
      "rail.clear": "Clear",
      "rail.clearLabel": "Clear unpinned recent chats",
      "rail.noRecents": "No recent chats yet",
      "rail.indexed": "{n} docs indexed",
      "rail.synced": "{n} docs · synced",
      "rail.local": "{n} docs · local",
      "rail.demo": "Demo Questions",
      "inspector.sources": "Sources",
      "inspector.viewer": "Viewer",
      "inspector.checklist": "Form help",
      "inspector.back": "Back to Answer",
      "inspector.close": "Close panel",
      "inspector.tabs": "Inspector views",
      "viewer.page": "Page {page}",
      "viewer.pageOf": "Page {page} of {total}",
      "viewer.cited": "Cited excerpt · {page}",
      "rail.demoAsk": "Ask: {q}",
      "rail.loadingIndex": "Loading index…",
      "nav.ask": "Ask UUM",
      "nav.docs": "Documents & Forms",
      "nav.saved": "Saved",
      "account.guest": "Guest",
      "account.guestHint": "Sign in to save chats and drafts",
      "account.signIn": "Sign in",
      "account.register": "Create account",
      "account.signOut": "Sign out",
      "account.account": "Account",
      "account.staffNo": "Staff No.",
      "account.matricNo": "Matric No.",
      "welcome.tag": "Universiti Utara Malaysia",
      "welcome.heading": "Find UUM procedures, circulars, and official forms",
      "welcome.subPre": "Ask in English or Bahasa Melayu for cited answers and fillable .docx forms across",
      "welcome.subPost": "official documents.",
      "welcome.starters": "Starter questions",
      "guest.region": "Guest mode",
      "guest.banner": "Browsing as guest. Chats, drafts and bookmarks stay on this device only. Sign in to sync them.",
      "guest.dismiss": "Dismiss guest notice",
      "suggest.head": "Suggested procedures & forms",
      "suggest.count": "{n} matches",
      "suggest.countOne": "1 match",
      "suggest.label": "Suggested questions",
      "thinking.search": "Searching {n} official documents…",
      "thinking.read": "Reading the most relevant sources…",
      "thinking.write": "Writing the answer…",
      "checking.cancel": "Cancel",
      "checking.cancelLabel": "Cancel this question",
      "checking.cancelled": "Stopped. Your question was not answered.",
      "checking.retry": "Ask again",
      "scope.all": "All UUM",
      "header.activeDocs": "Active documents",
      "answer.actions": "Answer actions",
      "answer.good": "Good answer",
      "answer.bad": "Bad answer",
      "answer.regenerate": "Ask this question again",
      "answer.share": "Copy a link to this question",
      "answer.shared": "Link copied. Anyone at UUM can open it to ask the same question.",
      "forms.linked": "Linked official forms",
      "forms.preview": "Preview",
      "forms.fill": "Fill & Checklist",
      "forms.download": "Download",
      "followups.label": "Follow-up questions",
      "outcome.notCoveredTitle": "Not covered by official UUM documents",
      "outcome.searchAll": "Search all UUM",
      "outcome.includeHistorical": "Include historical documents",
      "outcome.browse": "Browse {n} documents",
      "outcome.clarifyTitle": "Clarification needed",
      "outcome.clarifyHint": "Reply in the box below, or pick a follow-up question.",
      "outcome.limitedTitle": "Limited mode · excerpts only",
      "outcome.limitedBody": "The AI service is unavailable right now, so this shows matching excerpts from official documents. Check the source before you act on it.",
      "outcome.tryAgain": "Try again",
      "outcome.retry": "Retry",
      "outcome.edit": "Edit question",
      "outcome.interruptedTitle": "Answer interrupted",
      "outcome.interruptedBody": "This question was interrupted before the answer finished loading.",
      "outcome.cancelledTitle": "Question stopped",
      "sources.alsoChecked": "Also checked, not cited ({n})",
      "drafts.deleted": "Deleted saved draft for {doc}",
      "drafts.restored": "Draft restored",
      "drafts.cleared": "Cleared all saved form drafts",
      "drafts.allRestored": "Form drafts restored",
      "chats.cleared": "Cleared {n} unpinned chats",
      "chats.clearedKept": "Cleared {n} unpinned chats ({kept} pinned kept)",
      "chats.noneToClear": "No unpinned chats to clear",
      "chats.restored": "Recent chats restored",
      "autofill.tag": "AI-filled · check",
      "autofill.filled": "Filled {n} fields. Check the ones marked AI-filled.",
      "autofill.filledKept": "Filled {n} fields · kept {kept} you typed",
      "autofill.onlyKept": "Nothing new to fill · kept {kept} fields you typed",
      "autofill.nothing": "No fields found in the notes. Type into the fields below.",
      "autofill.reading": "Reading {file}…",
      "autofill.working": "Filling fields…",
      "form.optionalOnly": "{filled}/{total} · Optional",
      "checklist.attach": "Attach file",
      "checklist.replaceFile": "Replace",
      "checklist.attachedHere": "Attached in this browser",
      "checklist.removeFile": "Remove attached file",
      "draft.savedLocal": "Saved in this browser · {time}",
      "download.fitNotice": "Shortened or set 1pt smaller to fit the official form: {fields}. Check them in the downloaded file.",
      "draft.privateGuestNotice": "Private fields aren't kept after you close this tab — sign in to save them.",
      "draft.savedAccount": "Saved to your account · {time}",
      "draft.saveFailed": "Couldn't save. Check your connection and try again.",
      "draft.savedLocalToast": "Draft saved in this browser for 7 days. Sign in to keep it longer.",
      "draft.savedAccountToast": "Draft saved to your account. Open it from Saved to continue later.",
      "autofill.undone": "Auto-Fill undone",
      "package.title": "Grant application steps",
      "package.done": "Done",
      "package.percent": "{n}% filled",
      "package.notStarted": "Not started",
      "package.when.now": "Submit now",
      "package.when.approved": "After the grant is approved, with the offer letter",
      "package.when.hiring": "After approval, when you hire an RA/GRA",
      "package.when.withRmc008": "With RMC 008: the RA/GRA's bank details",
      "package.next": "Next form: {code} →",
      "budget.autoSum": "Auto-sum: RM {amount} (leave blank to use this)",
      "package.carried": "Copied {n} details from {codes}",
      "package.carryUndone": "Copied details removed",
      "done.title": "Downloaded. What to do next",
      "done.body": "Open the file in Word and check it. Then:",
      "formAsk.open": "Ask about this section",
      "formAsk.title": "Ask UUM about {code}",
      "formAsk.scope": "Answers use official UUM documents and know you are in: {section}",
      "formAsk.placeholder": "e.g. Is there a limit for equipment?",
      "formAsk.send": "Ask",
      "formAsk.cancel": "Cancel",
      "formAsk.checking": "Checking UUM documents…",
      "formAsk.failed": "Couldn't get an answer. Check your connection and ask again.",
      "formAsk.timeout": "This took too long. Ask again, or shorten the question.",
      "form.placeholderWarn": "Placeholder detected (\"{text}\"). Replace it before submitting.",
      "budget.voteNoCalc": "Show the calculation, e.g. \"1 GRA x RM 1,500 x 10 months = RM 15,000.00\" or \"Fieldwork travel = RM 1,500.00\".",
      "budget.voteWrongCalc": "The calculation gives RM {product}, but the line says RM {stated}. Check the numbers.",
      "budget.mismatch": "Total RM {total} doesn't match the vote breakdown (RM {votes}). Fill in the votes, or leave the total blank to auto-sum.",
      "budget.belowMin": "Budget total RM {total} is below the RM {min} minimum ({source} {section}, PDF p. {page}).",
      "budget.votCapExceeded": "Vot {vot} is {pct}% of the total; {source} {section}, PDF p. {page} caps it at {cap}%.",
      "form.optionalLeft": "{n} optional left",
      "form.afterDownloadTag": "After download — signature & stamp",
      "form.missingNoticeTitle": "Before downloading, check these incomplete items",
      "form.missingNoticeSub": "{n} item(s) still need attention. Click any item to jump to its field.",
      "form.downloadAnyway": "Download anyway",
      "form.keepFilling": "Keep filling",
      "draftAi.button": "Draft empty fields with AI",
      "draftAi.label": "Draft the empty fields of {section} with AI",
      "draftAi.working": "Drafting…",
      "draftAi.needNotes": "Add notes in Quick Auto-Fill or fill a few fields first, so the AI has something to work from.",
      "draftAi.nothing": "The AI couldn't draft these fields from your notes. Add more detail and try again.",
      "draftAi.allFilled": "Nothing to draft: every field in this section is filled.",
      "draftAi.done": "Drafted {n} field(s). Check them before you download.",
      "draftAi.undone": "Draft removed",
    },
    ms: {
      "toast.undo": "Buat asal",
      "toast.dismiss": "Tutup pemberitahuan",
      "toast.undone": "Dibuat asal",
      "copy.answer": "Jawapan disalin bersama petikan",
      "copy.question": "Soalan disalin",
      "copy.undone": "Salinan dibatalkan · papan keratan dipulihkan",
      "copy.failed": "Tidak dapat menyalin. Pilih teks dan tekan Ctrl+C.",
      "copy.label": "Salin",
      "copy.answerLabel": "Salin jawapan bersama petikan",
      "copy.questionLabel": "Salin soalan",
      "cite.page": "M/S",
      "cite.sources": "Sumber",
      "lang.switch": "English",
      "lang.switchLabel": "Switch to English",
      "lang.group": "Bahasa",
      "theme.group": "Tema",
      "theme.light": "Cerah",
      "theme.dark": "Gelap",
      "rail.newQuestion": "Soalan Baharu",
      "rail.navLabel": "Paparan ruang kerja",
      "rail.collapse": "Kuncupkan bar sisi",
      "rail.openMenu": "Buka navigasi",
      "rail.closeMenu": "Tutup menu navigasi",
      "rail.recents": "Terkini",
      "rail.clear": "Kosongkan",
      "rail.clearLabel": "Kosongkan sembang terkini yang tidak dipin",
      "rail.noRecents": "Belum ada sembang terkini",
      "rail.indexed": "{n} dokumen diindeks",
      "rail.synced": "{n} dokumen · disegerak",
      "rail.local": "{n} dokumen · setempat",
      "rail.demo": "Soalan Contoh",
      "inspector.sources": "Sumber",
      "inspector.viewer": "Paparan",
      "inspector.checklist": "Bantuan borang",
      "inspector.back": "Kembali ke Jawapan",
      "inspector.close": "Tutup panel",
      "inspector.tabs": "Paparan pemeriksa",
      "viewer.page": "Halaman {page}",
      "viewer.pageOf": "Halaman {page} daripada {total}",
      "viewer.cited": "Petikan dirujuk · {page}",
      "rail.demoAsk": "Tanya: {q}",
      "rail.loadingIndex": "Memuatkan indeks…",
      "nav.ask": "Tanya UUM",
      "nav.docs": "Dokumen & Borang",
      "nav.saved": "Disimpan",
      "account.guest": "Tetamu",
      "account.guestHint": "Log masuk untuk menyimpan sembang dan draf",
      "account.signIn": "Log masuk",
      "account.register": "Cipta akaun",
      "account.signOut": "Log keluar",
      "account.account": "Akaun",
      "account.staffNo": "No. Staf",
      "account.matricNo": "No. Matrik",
      "welcome.tag": "Universiti Utara Malaysia",
      "welcome.heading": "Cari prosedur, pekeliling dan borang rasmi UUM",
      "welcome.subPre": "Tanya dalam bahasa Inggeris atau Bahasa Melayu untuk jawapan berpetikan dan borang .docx yang boleh diisi daripada",
      "welcome.subPost": "dokumen rasmi.",
      "welcome.starters": "Soalan permulaan",
      "guest.region": "Mod tetamu",
      "guest.banner": "Anda melayari sebagai tetamu. Sembang, draf dan penanda hanya disimpan pada peranti ini. Log masuk untuk menyegerakkannya.",
      "guest.dismiss": "Tutup notis tetamu",
      "suggest.head": "Cadangan prosedur & borang",
      "suggest.count": "{n} padanan",
      "suggest.countOne": "1 padanan",
      "suggest.label": "Cadangan soalan",
      "thinking.search": "Mencari dalam {n} dokumen rasmi…",
      "thinking.read": "Membaca sumber yang paling berkaitan…",
      "thinking.write": "Menulis jawapan…",
      "checking.cancel": "Batal",
      "checking.cancelLabel": "Batalkan soalan ini",
      "checking.cancelled": "Dihentikan. Soalan anda tidak dijawab.",
      "checking.retry": "Tanya semula",
      "scope.all": "Semua UUM",
      "header.activeDocs": "Dokumen aktif",
      "answer.actions": "Tindakan jawapan",
      "answer.good": "Jawapan baik",
      "answer.bad": "Jawapan kurang baik",
      "answer.regenerate": "Tanya soalan ini semula",
      "answer.share": "Salin pautan ke soalan ini",
      "answer.shared": "Pautan disalin. Sesiapa di UUM boleh membukanya untuk bertanya soalan yang sama.",
      "forms.linked": "Borang rasmi berkaitan",
      "forms.preview": "Pratonton",
      "forms.fill": "Isi & Senarai Semak",
      "forms.download": "Muat turun",
      "followups.label": "Soalan susulan",
      "outcome.notCoveredTitle": "Tidak diliputi oleh dokumen rasmi UUM",
      "outcome.searchAll": "Cari di semua UUM",
      "outcome.includeHistorical": "Sertakan dokumen terdahulu",
      "outcome.browse": "Lihat {n} dokumen",
      "outcome.clarifyTitle": "Penjelasan diperlukan",
      "outcome.clarifyHint": "Balas dalam kotak di bawah, atau pilih soalan susulan.",
      "outcome.limitedTitle": "Mod terhad · petikan sahaja",
      "outcome.limitedBody": "Perkhidmatan AI tidak tersedia buat masa ini, jadi ini menunjukkan petikan yang sepadan daripada dokumen rasmi. Semak sumber sebelum bertindak.",
      "outcome.tryAgain": "Cuba lagi",
      "outcome.retry": "Cuba semula",
      "outcome.edit": "Sunting soalan",
      "outcome.interruptedTitle": "Jawapan terganggu",
      "outcome.interruptedBody": "Soalan ini terganggu sebelum jawapan selesai dimuatkan.",
      "outcome.cancelledTitle": "Soalan dihentikan",
      "sources.alsoChecked": "Turut disemak, tidak dipetik ({n})",
      "drafts.deleted": "Draf tersimpan untuk {doc} dipadam",
      "drafts.restored": "Draf dipulihkan",
      "drafts.cleared": "Semua draf borang tersimpan dikosongkan",
      "drafts.allRestored": "Draf borang dipulihkan",
      "chats.cleared": "{n} sembang tidak disemat dikosongkan",
      "chats.clearedKept": "{n} sembang tidak disemat dikosongkan ({kept} disemat dikekalkan)",
      "chats.noneToClear": "Tiada sembang tidak disemat untuk dikosongkan",
      "chats.restored": "Sembang terkini dipulihkan",
      "autofill.tag": "Diisi AI · semak",
      "autofill.filled": "{n} medan diisi. Semak medan bertanda Diisi AI.",
      "autofill.filledKept": "{n} medan diisi · {kept} yang anda taip dikekalkan",
      "autofill.onlyKept": "Tiada yang baharu untuk diisi · {kept} medan yang anda taip dikekalkan",
      "autofill.nothing": "Tiada medan ditemui dalam nota. Taip terus ke dalam medan di bawah.",
      "autofill.reading": "Membaca {file}…",
      "autofill.working": "Mengisi medan…",
      "form.optionalOnly": "{filled}/{total} · Pilihan",
      "checklist.attach": "Lampirkan fail",
      "checklist.replaceFile": "Tukar",
      "checklist.attachedHere": "Dilampirkan dalam pelayar ini",
      "checklist.removeFile": "Buang fail dilampirkan",
      "draft.savedLocal": "Disimpan dalam pelayar ini · {time}",
      "download.fitNotice": "Dipendekkan atau dikecilkan 1pt supaya muat dalam borang rasmi: {fields}. Semak dalam fail yang dimuat turun.",
      "draft.privateGuestNotice": "Medan peribadi tidak disimpan selepas anda menutup tab ini — log masuk untuk menyimpannya.",
      "draft.savedAccount": "Disimpan ke akaun anda · {time}",
      "draft.saveFailed": "Gagal menyimpan. Semak sambungan anda dan cuba lagi.",
      "draft.savedLocalToast": "Draf disimpan dalam pelayar ini selama 7 hari. Log masuk untuk simpan lebih lama.",
      "draft.savedAccountToast": "Draf disimpan ke akaun anda. Buka dari Disimpan untuk sambung kemudian.",
      "autofill.undone": "Isian automatik dibuat asal",
      "package.title": "Langkah permohonan geran",
      "package.done": "Selesai",
      "package.percent": "{n}% diisi",
      "package.notStarted": "Belum mula",
      "package.when.now": "Hantar sekarang",
      "package.when.approved": "Selepas geran diluluskan, bersama surat tawaran",
      "package.when.hiring": "Selepas kelulusan, apabila melantik RA/GRA",
      "package.when.withRmc008": "Bersama RMC 008: butiran bank RA/GRA",
      "package.next": "Borang seterusnya: {code} →",
      "budget.autoSum": "Jumlah automatik: RM {amount} (biarkan kosong untuk guna ini)",
      "package.carried": "{n} butiran disalin daripada {codes}",
      "package.carryUndone": "Butiran yang disalin dibuang",
      "done.title": "Sudah dimuat turun. Langkah seterusnya",
      "done.body": "Buka fail dalam Word dan semak. Kemudian:",
      "formAsk.open": "Tanya tentang bahagian ini",
      "formAsk.title": "Tanya UUM tentang {code}",
      "formAsk.scope": "Jawapan menggunakan dokumen rasmi UUM dan tahu anda berada di: {section}",
      "formAsk.placeholder": "cth. Ada had untuk peralatan?",
      "formAsk.send": "Tanya",
      "formAsk.cancel": "Batal",
      "formAsk.checking": "Menyemak dokumen UUM…",
      "formAsk.failed": "Tiada jawapan diterima. Semak sambungan anda dan tanya semula.",
      "formAsk.timeout": "Ini mengambil masa terlalu lama. Tanya semula, atau ringkaskan soalan.",
      "form.placeholderWarn": "Teks contoh dikesan (\"{text}\"). Gantikan sebelum menghantar.",
      "budget.voteNoCalc": "Tunjukkan pengiraan, cth. \"1 GRA x RM 1,500 x 10 bulan = RM 15,000.00\" atau \"Perjalanan kerja lapangan = RM 1,500.00\".",
      "budget.voteWrongCalc": "Pengiraan memberi RM {product}, tetapi baris menyatakan RM {stated}. Semak semula angka.",
      "budget.mismatch": "Jumlah RM {total} tidak sama dengan pecahan vot (RM {votes}). Isi vot, atau biarkan jumlah kosong untuk dijumlahkan secara automatik.",
      "budget.belowMin": "Jumlah belanjawan RM {total} kurang daripada minimum RM {min} ({source} {section}, PDF p. {page}).",
      "budget.votCapExceeded": "Vot {vot} ialah {pct}% daripada jumlah; {source} {section}, PDF p. {page} menghadkannya kepada {cap}%.",
      "form.optionalLeft": "{n} pilihan belum diisi",
      "form.afterDownloadTag": "Selepas muat turun — tandatangan & cop",
      "form.missingNoticeTitle": "Sebelum memuat turun, semak perkara yang belum lengkap",
      "form.missingNoticeSub": "{n} perkara masih memerlukan perhatian. Klik mana-mana item untuk terus ke medannya.",
      "form.downloadAnyway": "Muat turun juga",
      "form.keepFilling": "Terus mengisi",
      "draftAi.button": "Draf medan kosong dengan AI",
      "draftAi.label": "Draf medan kosong {section} dengan AI",
      "draftAi.working": "Sedang mendraf…",
      "draftAi.needNotes": "Tambah nota dalam Isian Pantas atau isi beberapa medan dahulu supaya AI ada bahan untuk digunakan.",
      "draftAi.nothing": "AI tidak dapat mendraf medan ini daripada nota anda. Tambah butiran dan cuba lagi.",
      "draftAi.allFilled": "Tiada apa untuk didraf: semua medan dalam bahagian ini telah diisi.",
      "draftAi.done": "{n} medan telah didraf. Semak sebelum memuat turun.",
      "draftAi.undone": "Draf dibuang",
    },
  };

  function readCookie(name) {
    const prefix = `${name}=`;
    const hit = document.cookie.split("; ").find((c) => c.startsWith(prefix));
    return hit ? decodeURIComponent(hit.slice(prefix.length)) : "";
  }

  function detectInitial() {
    const fromCookie = readCookie(COOKIE);
    if (SUPPORTED.includes(fromCookie)) return fromCookie;
    try {
      const stored = localStorage.getItem(COOKIE);
      if (SUPPORTED.includes(stored)) return stored;
    } catch (_) {
      // Storage unavailable (private mode); fall back to the page language.
    }
    const htmlLang = (document.documentElement.getAttribute("lang") || "en").slice(0, 2);
    return SUPPORTED.includes(htmlLang) ? htmlLang : "en";
  }

  let current = detectInitial();
  const listeners = new Set();

  function t(key, vars) {
    const table = DICT[current] || DICT.en;
    let text = Object.prototype.hasOwnProperty.call(table, key) ? table[key] : DICT.en[key];
    if (text === undefined) return key;
    if (vars) {
      text = text.replace(/\{(\w+)\}/g, (m, name) => (vars[name] === undefined ? m : String(vars[name])));
    }
    return text;
  }

  function apply(root) {
    const scope = root || document;
    scope.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = t(el.dataset.i18n);
    });
    scope.querySelectorAll("[data-i18n-attr]").forEach((el) => {
      el.dataset.i18nAttr.split(";").forEach((pair) => {
        const [attr, key] = pair.split(":").map((s) => s.trim());
        if (attr && key) el.setAttribute(attr, t(key));
      });
    });
  }

  function setLang(lang) {
    if (!SUPPORTED.includes(lang) || lang === current) return;
    current = lang;
    document.cookie = `${COOKIE}=${lang}; path=/; max-age=31536000; SameSite=Lax`;
    try {
      localStorage.setItem(COOKIE, lang);
    } catch (_) {
      // Storage unavailable; the cookie still carries the choice.
    }
    document.documentElement.setAttribute("lang", lang);
    apply(document);
    listeners.forEach((fn) => fn(lang));
  }

  function extend(lang, entries) {
    if (!DICT[lang]) return;
    Object.assign(DICT[lang], entries);
  }

  document.documentElement.setAttribute("lang", current);

  window.UUMi18n = {
    t,
    apply,
    setLang,
    extend,
    onChange: (fn) => listeners.add(fn),
    get lang() {
      return current;
    },
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => apply(document));
  } else {
    apply(document);
  }
})();
