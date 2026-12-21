/**
 * UUM Guide & Forms (LLM UUM) Frontend Engine
 * Handles 3-Pane Responsive Navigation, RAG Querying, Markdown/Table/Citation Rendering,
 * Multi-Turn Thread Persistence, Source Cards, and Live PDF/Document Inspector.
 */

(function () {
  "use strict";

  // ==================== Configuration & Constants ====================
  // label is the i18n key for the composer's scope menu.
  const SCOPES = [
    { id: "All", label: "scope.all" },
    { id: "CAS", label: "scope.CAS" },
    { id: "COB", label: "scope.COB" },
    { id: "COLGIS", label: "scope.COLGIS" },
    { id: "HEA", label: "scope.HEA" },
    { id: "RMC", label: "scope.RMC" },
    { id: "Bendahari", label: "scope.Bendahari" },
    { id: "ICC", label: "scope.ICC" },
    { id: "JUU", label: "scope.JUU" },
    { id: "CoPED", label: "scope.CoPED" },
  ];

  const GUEST_BANNER_KEY = "uum_guest_banner_dismissed";
  // The first starters fill the welcome screen; all of them feed the question suggestions.
  const WELCOME_STARTER_COUNT = 4;

  const STARTERS = [
    {
      role: "Lecturer / Researcher",
      title: "How do I apply for a research grant?",
      summary: "FORM-RMC-073 eligibility, budget and Dean endorsement steps.",
      scope: "RMC",
      query: "How do I apply for a UUM research grant and which official form is required?",
    },
    {
      role: "Student",
      title: "Bagaimana menukar kursus Minor?",
      summary: "Prosedur dan borang rasmi pertukaran kursus Minor di HEA.",
      scope: "HEA",
      query: "Bagaimana menukar kursus Minor?",
    },
    {
      role: "Postgrad",
      title: "Which form do I submit before my thesis proposal?",
      summary: "Required CAS postgraduate form for Notice of Intention to Submit Research Proposal.",
      scope: "CAS",
      query: "Which form should a postgraduate student submit for Notice of Intention to Submit Research Proposal in SAPSP?",
    },
    {
      role: "Lecturer / GRA",
      title: "How much can I pay a graduate research assistant?",
      summary: "Qualification rules, monthly allowance limits, and RMC 008 appointment package.",
      scope: "RMC",
      query: "What are the requirements and allowance ceilings to appoint a Graduate Research Assistant (GRA)?",
    },
    {
      role: "Lecturer / Staff",
      title: "Berapakah kadar saguhati penceramah luar?",
      summary: "Kadar bayaran saguhati penceramah luar sektor swasta mengikut Pekeliling Bendahari.",
      scope: "Bendahari",
      query: "Berapakah kadar bayaran saguhati penceramah luar daripada sektor swasta mengikut Pekeliling Bendahari?",
    },
    {
      role: "Staff / PTJ",
      title: "Bagaimana melupuskan aset universiti yang rosak?",
      summary: "Langkah dan borang rasmi Jabatan Bendahari bagi pelupusan aset universiti rosak.",
      scope: "Bendahari",
      query: "Apakah proses dan borang yang diperlukan untuk pelupusan aset universiti yang rosak?",
    },
  ];

  // i18n keys for the document-type tags.
  const DOC_TYPE_LABELS = {
    circular: "cat.tag.circular",
    admin_form: "cat.tag.admin_form",
    college_doc: "cat.tag.college_doc",
    college_form: "cat.tag.college_form",
  };

  const MAX_SAVED_THREADS = 25;
  const CATALOG_PAGE_SIZE = 100;
  const CATALOG_TITLE_COLLATOR = new Intl.Collator(undefined, { sensitivity: "base", numeric: true });
  const MOBILE_BREAKPOINT = 900;
  const DEFAULT_RIGHT_PANE_W = 440;
  const MIN_RIGHT_PANE_W = 340;
  const LAST_SESSION_KEY = "uum_last_session";
  const FORM_DRAFTS_KEY = "uum_form_drafts";
  const FORM_DRAFT_MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;
  // Guest drafts keep private fields in sessionStorage only, so they are gone when the tab closes.
  const FORM_DRAFTS_PRIVATE_KEY = "uum_form_drafts_private";

  // SVG Icon Templates
  const ICONS = {
    doc: '<svg class="icon-svg-sm" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>',
    download: '<svg class="icon-svg-xs" viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>',
    expandWidth: '<svg class="icon-svg-sm" viewBox="0 0 24 24"><polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/></svg>',
    shrinkWidth: '<svg class="icon-svg-sm" viewBox="0 0 24 24"><polyline points="4 14 10 14 10 20"/><polyline points="20 10 14 10 14 4"/><line x1="14" y1="10" x2="21" y2="3"/><line x1="3" y1="21" x2="10" y2="14"/></svg>',
    starFilled: '<svg class="icon-svg-sm" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
    starOutline: '<svg class="icon-svg-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
    bookmark: '<svg class="icon-svg-sm" viewBox="0 0 24 24" aria-hidden="true"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>',
    pencil: '<svg class="icon-svg-sm" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4z"/></svg>',
    message: '<svg class="icon-svg-sm" viewBox="0 0 24 24"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
    close: '<svg class="icon-svg-sm" viewBox="0 0 24 24"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',
    academic: '<svg class="icon-svg-sm" viewBox="0 0 24 24"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>',
    warning: '<svg class="icon-svg-sm" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>',
    editDoc: '<svg class="icon-svg-xs" viewBox="0 0 24 24"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>',
    checklist: '<svg class="icon-svg-xs" viewBox="0 0 24 24"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>',
    sparkle: '<svg class="icon-svg-xs" viewBox="0 0 24 24"><polygon points="12 2 14.8 9.2 22 12 14.8 14.8 12 22 9.2 14.8 2 12 9.2 9.2 12 2"/></svg>',
    search: '<svg class="icon-svg-xs" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',
    users: '<svg class="icon-svg-xs" viewBox="0 0 24 24"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
  };

  // ==================== Storage Helpers & Legacy Migration ====================
  function isPlainRecord(val) {
    return Boolean(val && val instanceof Object && !Array.isArray(val));
  }

  function compactList(items, mapper) {
    if (!Array.isArray(items)) return [];
    const out = [];
    for (const item of items) {
      const mapped = mapper(item);
      if (mapped) out.push(mapped);
    }
    return out;
  }

  function safeReadStorage(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      if (!raw) return fallback;
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function safeReadObjectStorage(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      if (!raw) return fallback;
      const parsed = JSON.parse(raw);
      return isPlainRecord(parsed) ? parsed : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function compactSource(s) {
    if (!isPlainRecord(s)) return null;
    return {
      chunk_id: s.chunk_id || s.doc_id || "",
      doc_id: s.doc_id || s.circular_id || "",
      title: s.title || s.circular_ref_no || "UUM Document",
      circular_ref_no: s.circular_ref_no || "",
      department: s.department || s.college || "UUM",
      college: s.college || "",
      page_number: s.page_number || 1,
      section_heading: s.section_heading || "",
      chunk_text: String(s.chunk_text || "").slice(0, 500),
      file_format: s.file_format || "PDF",
      doc_type: s.doc_type || "circular",
      required_forms: s.required_forms || "",
    };
  }

  function compactForm(f) {
    if (!isPlainRecord(f)) return null;
    return {
      doc_id: f.doc_id || "",
      code: f.code || "",
      title: f.title || f.code || "Official Form",
      department: f.department || f.college || "UUM",
      file_format: f.file_format || "PDF",
      doc_type: f.doc_type || "admin_form",
    };
  }

  const ANSWER_STATUSES = ["answered", "abstained", "clarify", "offline", "system"];

  function compactCitation(c) {
    if (!isPlainRecord(c) || !Number.isInteger(c.n) || !Number.isInteger(c.source_index)) return null;
    return { n: c.n, source_index: c.source_index, page: Number.isInteger(c.page) ? c.page : null };
  }

  // The structured answer fields from /api/ask; {} for turns saved before they existed.
  function compactAnswerContract(resp) {
    if (!isPlainRecord(resp) || !ANSWER_STATUSES.includes(resp.status)) return {};
    const citations = [];
    for (const c of Array.isArray(resp.citations) ? resp.citations : []) {
      const clean = compactCitation(c);
      if (clean) citations.push(clean);
    }
    return {
      status: resp.status,
      citations,
      cited_count: Number.isInteger(resp.cited_count) ? resp.cited_count : 0,
      checked_count: Number.isInteger(resp.checked_count) ? resp.checked_count : 0,
      degraded: Boolean(resp.degraded),
    };
  }

  // What the UI needs to know about an answer: which sources it actually cites.
  function summarizeAnswer(data) {
    const sources = Array.isArray(data.sources) ? data.sources : [];
    if (data.status === "system" || data.is_system_info || data.provider === "System Guide") {
      return { status: "system", citedIndexes: [], citedCount: 0, checkedCount: 0, degraded: false };
    }
    if (!ANSWER_STATUSES.includes(data.status)) {
      // Turns saved before the answer contract: every returned source was presented as cited.
      const all = sources.map((_src, idx) => idx);
      return {
        status: sources.length > 0 ? "answered" : "abstained",
        citedIndexes: all,
        citedCount: all.length,
        checkedCount: sources.length,
        degraded: false,
      };
    }
    const citedIndexes = [];
    for (const c of Array.isArray(data.citations) ? data.citations : []) {
      if (c && sources[c.source_index] && !citedIndexes.includes(c.source_index)) citedIndexes.push(c.source_index);
    }
    return {
      status: data.status,
      citedIndexes,
      citedCount: citedIndexes.length,
      checkedCount: Number.isInteger(data.checked_count) ? data.checked_count : sources.length,
      degraded: Boolean(data.degraded),
    };
  }

  function answerSourcesLabel(summary, isMs) {
    const checked = summary.checkedCount;
    if (summary.status === "abstained") {
      return isMs ? `${checked} disemak · tiada yang berkaitan` : `${checked} checked · none cover this`;
    }
    if (summary.status === "clarify" || summary.citedCount === 0) {
      return isMs ? `${checked} dokumen rasmi disemak` : `${checked} official documents checked`;
    }
    return isMs
      ? `${summary.citedCount} dipetik · ${checked} disemak`
      : `${summary.citedCount} cited · ${checked} checked`;
  }

  function describeTurnError(result, isMs) {
    if (result.status === "timeout") {
      return {
        title: isMs ? "Jawapan Mengambil Masa Terlalu Lama" : "Answer Timed Out",
        message: isMs
          ? "Jawapan mengambil masa terlalu lama. Sila cuba lagi sebentar."
          : "The answer is taking too long. Please try again in a moment.",
      };
    }
    if (result.status === "http_error") {
      const detail = result.error || (isMs ? `Ralat pelayan (${result.httpStatus}).` : `Server error (${result.httpStatus}).`);
      return {
        title: isMs ? "Ralat Perkhidmatan Dokumen" : "Document Service Error",
        message: isMs ? `${detail} Sila cuba lagi.` : `${detail} Please try again.`,
      };
    }
    return {
      title: isMs ? "Ralat Sambungan" : "Connection Error",
      message: isMs
        ? "Tidak dapat menghubungi perkhidmatan dokumen UUM sekarang. Sila cuba lagi sebentar."
        : "Unable to reach the UUM document service right now. Please try again in a moment.",
    };
  }

  function normalizeStoredThreads(rawList) {
    const normalized = [];
    for (const entry of rawList) {
      if (!isPlainRecord(entry)) continue;
      if (Array.isArray(entry.turns) && entry.turns.length > 0) {
        const cleanTurns = compactList(entry.turns, (t) => {
          if (!isPlainRecord(t) || !t.query) return null;
          const isInterrupted = Boolean(t.interrupted);
          if (!isInterrupted && !isPlainRecord(t.response)) return null;
          const resp = isPlainRecord(t.response) ? t.response : {};
          return {
            query: String(t.query),
            scope: String(t.scope || entry.scope || "All"),
            interrupted: isInterrupted,
            response: {
              answer: String(resp.answer || ""),
              provider: String(resp.provider || ""),
              language: resp.language || "",
              sources: compactList(resp.sources, compactSource),
              linked_forms: compactList(resp.linked_forms, compactForm),
              follow_up_questions: Array.isArray(resp.follow_up_questions)
                ? resp.follow_up_questions.slice(0, 3)
                : [],
              scope: String(resp.scope || t.scope || "All"),
              ...compactAnswerContract(resp),
            },
          };
        });
        if (cleanTurns.length > 0) {
          normalized.push({
            id: String(entry.id || `th_${Date.now()}_${normalized.length}`),
            title: String(entry.title || cleanTurns[0].query.slice(0, 45)),
            scope: String(entry.scope || cleanTurns[cleanTurns.length - 1].scope || "All"),
            updatedAt: String(entry.updatedAt || entry.timestamp || ""),
            pinned: Boolean(entry.pinned),
            turns: cleanTurns.slice(-12),
          });
        }
      } else if (entry.query && isPlainRecord(entry.cachedResponse)) {
        // Migrate legacy single-turn thread entry
        normalized.push({
          id: String(entry.id || `th_legacy_${normalized.length}`),
          title: String(entry.title || entry.query.slice(0, 45)),
          scope: String(entry.scope || "All"),
          updatedAt: String(entry.timestamp || ""),
          pinned: Boolean(entry.pinned),
          turns: [
            {
              query: String(entry.query),
              scope: String(entry.scope || "All"),
              interrupted: false,
              response: {
                answer: String(entry.cachedResponse.answer || ""),
                provider: String(entry.cachedResponse.provider || ""),
                language: entry.cachedResponse.language || "",
                sources: compactList(entry.cachedResponse.sources, compactSource),
                linked_forms: compactList(entry.cachedResponse.linked_forms, compactForm),
                follow_up_questions: Array.isArray(entry.cachedResponse.follow_up_questions)
                  ? entry.cachedResponse.follow_up_questions.slice(0, 3)
                  : [],
                scope: String(entry.cachedResponse.scope || entry.scope || "All"),
              },
            },
          ],
        });
      }
      if (normalized.length >= MAX_SAVED_THREADS) break;
    }
    return normalized;
  }

  function loadStoredFormDrafts() {
    const out = {};
    let mutated = false;
    try {
      const parsed = JSON.parse(localStorage.getItem(FORM_DRAFTS_KEY) || "null");
      const stored = isPlainRecord(parsed) && parsed.v === 1 && isPlainRecord(parsed.drafts) ? parsed.drafts : {};
      const now = Date.now();
      for (const docId of Object.keys(stored)) {
        const entry = stored[docId];
        if (!isPlainRecord(entry) || !isPlainRecord(entry.data)) {
          mutated = true;
          continue;
        }
        const ts = Number(entry.updatedAt);
        if (!Number.isFinite(ts) || now - ts > FORM_DRAFT_MAX_AGE_MS) {
          mutated = true;
          continue;
        }
        const legacyValues = isPlainRecord(entry.data.values) ? entry.data.values : {};
        if (
          Object.keys(legacyValues).some((k) => isGuestPrivateKey(k)) ||
          entry.data.contextNote ||
          entry.data.expertLeaderStaffId ||
          entry.data.expertTrackStats
        ) {
          // Saved before private fields moved to sessionStorage: rewrite below to take them out of localStorage.
          mutated = true;
        }
        out[docId] = {
          values: isPlainRecord(entry.data.values) ? { ...entry.data.values } : {},
          contextNote: String(entry.data.contextNote || ""),
          uploadedFileName: String(entry.data.uploadedFileName || ""),
          includeOlderExpertRecords: Boolean(entry.data.includeOlderExpertRecords),
          expertLeaderStaffId: String(entry.data.expertLeaderStaffId || ""),
          expertLeaderName: String(entry.data.expertLeaderName || ""),
          expertTrackStats: isPlainRecord(entry.data.expertTrackStats) ? { ...entry.data.expertTrackStats } : null,
          aiFilled: isPlainRecord(entry.data.aiFilled) ? { ...entry.data.aiFilled } : {},
          completion: Number(entry.data.completion) || 0,
          carryDeclined: Boolean(entry.data.carryDeclined),
          updatedAt: ts,
        };
      }
    } catch (_) {
      return {};
    }
    let privateMap = {};
    try {
      privateMap = JSON.parse(sessionStorage.getItem(FORM_DRAFTS_PRIVATE_KEY) || "{}");
    } catch (_) {
      privateMap = {};
    }
    if (isPlainRecord(privateMap)) {
      // Another tab may have dropped a draft that holds only private data: this tab's sessionStorage still owns it.
      for (const docId of Object.keys(privateMap)) {
        const p = privateMap[docId];
        if (!isPlainRecord(p)) continue;
        if (!out[docId]) {
          out[docId] = {
            values: {}, contextNote: "", uploadedFileName: "", includeOlderExpertRecords: false,
            expertLeaderStaffId: "", expertLeaderName: "", expertTrackStats: null, aiFilled: {},
            completion: 0, carryDeclined: false, updatedAt: Date.now(),
          };
        }
        if (isPlainRecord(p.values)) Object.assign(out[docId].values, p.values);
        if (p.contextNote) out[docId].contextNote = String(p.contextNote);
        if (p.expertLeaderStaffId) out[docId].expertLeaderStaffId = String(p.expertLeaderStaffId);
        if (isPlainRecord(p.expertTrackStats)) out[docId].expertTrackStats = { ...p.expertTrackStats };
      }
    }
    if (mutated) writeGuestDraftStores(out);
    return out;
  }

  function loadLastSession() {
    try {
      const raw = localStorage.getItem(LAST_SESSION_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!isPlainRecord(parsed) || parsed.v !== 1) return null;
      return parsed;
    } catch (_) {
      return null;
    }
  }

  // ==================== Application State ====================
  const state = {
    activeScope: "All",
    inspectorOpener: null,
    filterActive: true,
    activeTheme:
      localStorage.getItem("uum_theme") ||
      (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"),
    activeView: "search", // 'search', 'catalog', 'saved'
    threads: normalizeStoredThreads(safeReadStorage("uum_threads", [])),
    activeThreadId: null,
    activeThreadTitle: "UUM Guide & Forms",
    savedItems: safeReadStorage("uum_saved_items", []),
    catalogItems: [],
    catalogStats: {},
    catalogVisibleLimit: CATALOG_PAGE_SIZE,
    currentSources: [],
    currentCitedIndexes: null,
    currentDocInViewer: null,
    currentFormDoc: null,
    currentFormSchema: null,
    formDraftByDoc: loadStoredFormDrafts(),
    formChecklists: safeReadObjectStorage("uum_form_checklists", {}),
    activeCardIndex: null,
    isSubmitting: false,
    pendingTurn: null,
    lastQuery: "",
    lastAnswer: "",
    autoPredictItems: [],
    autoPredictIdx: -1,
    authUser: null,
    csrfToken: "",
    syncTimerId: null,
    rightPaneWidth: (() => {
      const saved = parseInt(localStorage.getItem("uum_right_pane_w") || "", 10);
      return Number.isFinite(saved) && saved >= MIN_RIGHT_PANE_W ? saved : null;
    })(),
  };

  // ==================== DOM Selectors ====================
  const dom = {
    html: document.documentElement,
    themeLightBtn: document.getElementById("btnThemeLight"),
    themeDarkBtn: document.getElementById("btnThemeDark"),
    sidebar: document.getElementById("leftSidebar"),
    sidebarBackdrop: document.getElementById("sidebarBackdrop"),
    centerPane: document.getElementById("centerPane"),
    btnMobileMenu: document.getElementById("btnMobileMenu"),
    btnFormStudioMenu: document.getElementById("btnFormStudioMenu"),
    btnFormStudioSources: document.getElementById("btnFormStudioSources"),
    formStudioRefsCount: document.getElementById("formStudioRefsCount"),
    btnCollapseSidebar: document.getElementById("btnCollapseSidebar"),
    btnCloseMobileSidebar: document.getElementById("btnCloseMobileSidebar"),
    btnNewThread: document.getElementById("btnNewThread"),
    btnClearThreads: document.getElementById("btnClearThreads"),
    threadsList: document.getElementById("threadsList"),
    kbStatsFooter: document.getElementById("kbStatsFooter"),
    badgeTotalDocs: document.getElementById("badgeTotalDocs"),
    badgeSavedCount: document.getElementById("badgeSavedCount"),
    heroDocCount: document.getElementById("heroDocCount"),
    guestBanner: document.getElementById("guestBanner"),
    btnGuestBannerDismiss: document.getElementById("btnGuestBannerDismiss"),
    accountBlock: document.getElementById("accountBlock"),
    langButtons: Array.from(document.querySelectorAll("[data-lang-val]")),
    guestSavedNotice: document.getElementById("guestSavedNotice"),
    guestFormNotice: document.getElementById("guestFormNotice"),
    savedHeaderDesc: document.getElementById("savedHeaderDesc"),
    navSearch: document.getElementById("navSearch"),
    navCatalog: document.getElementById("navCatalog"),
    navSaved: document.getElementById("navSaved"),
    viewSearch: document.getElementById("viewSearch"),
    viewCatalog: document.getElementById("viewCatalog"),
    viewSaved: document.getElementById("viewSaved"),
    viewFormStudio: document.getElementById("viewFormStudio"),
    btnFormStudioBack: document.getElementById("btnFormStudioBack"),
    formStudioTitle: document.getElementById("formStudioTitle"),
    formStudioSub: document.getElementById("formStudioSub"),
    btnFormStudioOriginal: document.getElementById("btnFormStudioOriginal"),
    btnFormStudioNewTab: document.getElementById("btnFormStudioNewTab"),
    btnFormStudioDownload: document.getElementById("btnFormStudioDownload"),
    btnFormStudioDownloadFilled: document.getElementById("btnFormStudioDownloadFilled"),
    btnFormStudioSave: document.getElementById("btnFormStudioSave"),
    formStudioSaveStatus: document.getElementById("formStudioSaveStatus"),
    btnFormStudioDownloadFilledLabel: document.getElementById("btnFormStudioDownloadFilledLabel"),
    formStudioBody: document.getElementById("formStudioBody"),
    currentThreadTitle: document.getElementById("currentThreadTitle"),
    activeScopeBadge: document.getElementById("activeScopeBadge"),
    activeDocsBadge: document.getElementById("activeDocsBadge"),
    btnSaveThread: document.getElementById("btnSaveThread"),
    btnToggleRightPane: document.getElementById("btnToggleRightPane"),
    headerRefsCount: document.getElementById("headerRefsCount"),
    welcomeHero: document.getElementById("welcomeHero"),
    heroStartersGrid: document.getElementById("heroStartersGrid"),
    turnsContainer: document.getElementById("turnsContainer"),
    threadScrollArea: document.getElementById("threadScrollArea"),
    searchForm: document.getElementById("searchForm"),
    autoPredictMenu: document.getElementById("autoPredictMenu"),
    queryInput: document.getElementById("queryInput"),
    btnSubmitQuery: document.getElementById("btnSubmitQuery"),
    btnScopeMenu: document.getElementById("btnScopeMenu"),
    scopeBtnLabel: document.getElementById("scopeBtnLabel"),
    scopePopover: document.getElementById("scopePopover"),
    scopePopoverList: document.getElementById("scopePopoverList"),
    btnClearScope: document.getElementById("btnClearScope"),
    clearScopeLabel: document.getElementById("clearScopeLabel"),
    btnActiveToggle: document.getElementById("btnActiveToggle"),
    activeToggleLabel: document.getElementById("activeToggleLabel"),
    rightPane: document.getElementById("rightPane"),
    rightPaneResizer: document.getElementById("rightPaneResizer"),
    btnCloseRightPane: document.getElementById("btnCloseRightPane"),
    btnMobileBackAnswer: document.getElementById("btnMobileBackAnswer"),
    mobileInspectorCode: document.getElementById("mobileInspectorCode"),
    tabBtnRefs: document.getElementById("tabBtnRefs"),
    tabBtnViewer: document.getElementById("tabBtnViewer"),
    tabBtnBuilder: document.getElementById("tabBtnBuilder"),
    panelRefs: document.getElementById("panelRefs"),
    panelViewer: document.getElementById("panelViewer"),
    panelBuilder: document.getElementById("panelBuilder"),
    builderDocTitle: document.getElementById("builderDocTitle"),
    builderDocSub: document.getElementById("builderDocSub"),
    builderHeaderActions: document.getElementById("builderHeaderActions"),
    builderBody: document.getElementById("builderBody"),
    refsCountPill: document.getElementById("refsCountPill"),
    refsEmptyState: document.getElementById("refsEmptyState"),
    refsCardsList: document.getElementById("refsCardsList"),
    rightMetaLabel: document.getElementById("rightMetaLabel"),
    btnBackToRefs: document.getElementById("btnBackToRefs"),
    viewerDocTitle: document.getElementById("viewerDocTitle"),
    viewerDocSub: document.getElementById("viewerDocSub"),
    viewerActions: document.getElementById("viewerActions"),
    viewerBody: document.getElementById("viewerBody"),
    catSearchInput: document.getElementById("catSearchInput"),
    catTypeSelect: document.getElementById("catTypeSelect"),
    catCollegeSelect: document.getElementById("catCollegeSelect"),
    optTypeAll: document.getElementById("optTypeAll"),
    optTypeCollegeDoc: document.getElementById("optTypeCollegeDoc"),
    optTypeCollegeForm: document.getElementById("optTypeCollegeForm"),
    optTypeCircular: document.getElementById("optTypeCircular"),
    optTypeAdminForm: document.getElementById("optTypeAdminForm"),
    catalogCountBar: document.getElementById("catalogCountBar"),
    catalogList: document.getElementById("catalogList"),
    catalogPagination: document.getElementById("catalogPagination"),
    btnCatalogLoadMore: document.getElementById("btnCatalogLoadMore"),
    btnClearAllDrafts: document.getElementById("btnClearAllDrafts"),
    savedChatsList: document.getElementById("savedChatsList"),
    savedDraftsSection: document.getElementById("savedDraftsSection"),
    savedDraftsList: document.getElementById("savedDraftsList"),
    savedList: document.getElementById("savedList"),
    toastContainer: document.getElementById("toastContainer"),
  };

  // ==================== Utilities ====================
  function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function isDesktopViewport() {
    return window.innerWidth > MOBILE_BREAKPOINT;
  }

  function clampRightPaneWidth(rawWidth) {
    const maxW = Math.max(
      MIN_RIGHT_PANE_W,
      Math.min(Math.floor(window.innerWidth * 0.72), window.innerWidth - 360)
    );
    return Math.max(MIN_RIGHT_PANE_W, Math.min(maxW, Math.round(rawWidth)));
  }

  function applyRightPaneWidth(widthPx, persist = false) {
    if (!dom.rightPane) return;
    if (!isDesktopViewport() || !widthPx) {
      dom.rightPane.style.width = "";
      dom.rightPane.style.minWidth = "";
      return;
    }
    const clamped = clampRightPaneWidth(widthPx);
    state.rightPaneWidth = clamped;
    dom.rightPane.style.width = `${clamped}px`;
    dom.rightPane.style.minWidth = `${clamped}px`;
    if (persist) {
      try {
        localStorage.setItem("uum_right_pane_w", String(clamped));
      } catch (_) {}
    }
  }

  function resetRightPaneWidth(notify = false) {
    state.rightPaneWidth = null;
    try {
      localStorage.removeItem("uum_right_pane_w");
    } catch (_) {}
    if (dom.rightPane) {
      dom.rightPane.style.width = "";
      dom.rightPane.style.minWidth = "";
    }
    if (notify) showToast(tr("pane.widthReset"));
  }

  function isRightPaneWidened() {
    if (!dom.rightPane || !isDesktopViewport()) return false;
    const current = state.rightPaneWidth || dom.rightPane.getBoundingClientRect().width || DEFAULT_RIGHT_PANE_W;
    return current >= DEFAULT_RIGHT_PANE_W + 80;
  }

  function initRightPaneResizer() {
    if (!dom.rightPaneResizer || !dom.rightPane) return;

    let dragging = false;

    const endDrag = () => {
      if (!dragging) return;
      dragging = false;
      dom.rightPaneResizer.classList.remove("dragging");
      document.body.classList.remove("is-resizing-pane");
      if (state.rightPaneWidth) {
        applyRightPaneWidth(state.rightPaneWidth, true);
      }
      if (state.currentDocInViewer) {
        updateWideToggleButton();
      }
    };

    dom.rightPaneResizer.addEventListener("pointerdown", (e) => {
      if (!isDesktopViewport() || dom.rightPane.classList.contains("collapsed")) return;
      e.preventDefault();
      dragging = true;
      dom.rightPaneResizer.classList.add("dragging");
      document.body.classList.add("is-resizing-pane");
      if (dom.rightPaneResizer.setPointerCapture) {
        try {
          dom.rightPaneResizer.setPointerCapture(e.pointerId);
        } catch (_) {}
      }
    });

    window.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      const desired = window.innerWidth - e.clientX;
      applyRightPaneWidth(desired, false);
    });

    window.addEventListener("pointerup", endDrag);
    window.addEventListener("pointercancel", endDrag);

    dom.rightPaneResizer.addEventListener("dblclick", () => {
      if (!isDesktopViewport()) return;
      resetRightPaneWidth(true);
      updateWideToggleButton();
    });

    window.addEventListener("resize", () => {
      if (!isDesktopViewport()) {
        if (dom.rightPane) {
          dom.rightPane.style.width = "";
          dom.rightPane.style.minWidth = "";
        }
      } else if (state.rightPaneWidth) {
        applyRightPaneWidth(state.rightPaneWidth, false);
      }
    });
  }

  function updateWideToggleButton() {
    const btn = document.getElementById("btnToggleWideViewer");
    if (!btn) return;
    const wide = isRightPaneWidened();
    btn.title = wide ? "Restore Default Panel Width" : "Widen Document Viewer";
    btn.setAttribute("aria-label", btn.title);
    btn.innerHTML = wide ? ICONS.shrinkWidth : ICONS.expandWidth;
  }

  function isMalayText(text, explicitLang) {
    if (explicitLang === "ms") return true;
    if (explicitLang === "en") return false;
    return /\b(apakah|bagaimana|berapakah|bilakah|syarat|borang|pekeliling|kursus|geran|pelupusan)\b/i.test(text || "");
  }

  function showToast(message) {
    if (!message || !window.UUMToast) return;
    window.UUMToast.info(message);
  }

  // Undoable action (brief §2.3): one shared toast, no confirm dialogs.
  function showUndoToast(message, onUndo, undoneMessage) {
    if (!window.UUMToast) return;
    window.UUMToast.show({ message, onUndo, undoneMessage });
  }

  // Drafts and the filled Word form keep dates as DD/MM/YYYY; <input type="date"> works in YYYY-MM-DD.
  function dmyToIso(text) {
    const raw = String(text || "").trim();
    if (/^\d{4}-\d{2}-\d{2}$/.test(raw)) return raw;
    const m = raw.match(/^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2}|\d{4})$/);
    if (!m) return "";
    const day = Number(m[1]);
    const month = Number(m[2]);
    const year = m[3].length === 2 ? 2000 + Number(m[3]) : Number(m[3]);
    const d = new Date(Date.UTC(year, month - 1, day));
    if (d.getUTCFullYear() !== year || d.getUTCMonth() !== month - 1 || d.getUTCDate() !== day) return "";
    return `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
  }

  function isoToDmy(iso) {
    const m = String(iso || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
    return m ? `${m[3]}/${m[2]}/${m[1]}` : "";
  }

  // A date control shows nothing for text it can't read; the draft keeps that text until the user picks a date.
  // Returns the value the draft should store: ISO dates (from AI fill) become DD/MM/YYYY for the Word form.
  function setFieldControlValue(control, value) {
    const isDate = control.type === "date";
    control.value = isDate ? dmyToIso(value) : value;
    return isDate && /^\d{4}-\d{2}-\d{2}$/.test(String(value).trim()) ? isoToDmy(String(value).trim()) : value;
  }

  function tr(key, vars) {
    return window.UUMi18n ? window.UUMi18n.t(key, vars) : key;
  }

  const COPY_ICON_HTML =
    '<svg class="icon-idle" viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>' +
    '<svg class="icon-done" viewBox="0 0 24 24" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>';

  const ICON_THUMB_UP =
    '<svg class="icon-idle" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 11v9H4v-9h3zm0 0l4-8a2 2 0 0 1 2 2v4h5.5a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.3 20H7"/></svg>';
  const ICON_THUMB_DOWN =
    '<svg class="icon-idle" viewBox="0 0 24 24" aria-hidden="true"><path d="M17 13V4h3v9h-3zm0 0l-4 8a2 2 0 0 1-2-2v-4H5.5a2 2 0 0 1-2-2.3l1.2-7A2 2 0 0 1 6.7 4H17"/></svg>';
  const ICON_REGENERATE =
    '<svg class="icon-idle" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7"/></svg>';
  const ICON_SHARE =
    '<svg class="icon-idle" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12M7 8l5-5 5 5M5 14v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5"/></svg>' +
    '<svg class="icon-done" viewBox="0 0 24 24" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>';

  function buildIconButton(labelKey, iconHtml) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "icon-btn";
    btn.setAttribute("aria-label", tr(labelKey));
    btn.title = tr(labelKey);
    btn.insertAdjacentHTML("beforeend", iconHtml);
    return btn;
  }

  // A public link that re-asks the question, never a private thread id.
  function buildShareLink(queryText, scope) {
    const params = new URLSearchParams({ q: queryText });
    if (scope && scope !== "All") params.set("scope", scope);
    return `${window.location.origin}/?${params.toString()}`;
  }

  function buildCopyButton(labelKey) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "icon-btn btn-turn-copy";
    btn.setAttribute("aria-label", tr(labelKey));
    btn.title = tr(labelKey);
    btn.insertAdjacentHTML("beforeend", COPY_ICON_HTML);
    return btn;
  }

  // Replace citation pills with plain "(PB 10/2026 · p. 18)" text and read the rendered text.
  function proseNodeToPlainText(node, isMs) {
    const pageWord = isMs ? "M/S" : "p.";
    const clone = node.cloneNode(true);
    clone.querySelectorAll(".cite-pill").forEach((pill) => {
      const label = pill.dataset.label || pill.textContent.trim();
      const page = pill.dataset.page;
      const text = page ? ` (${label} · ${pageWord} ${page})` : ` (${label})`;
      pill.replaceWith(document.createTextNode(text));
    });
    clone.querySelectorAll("button, svg").forEach((el) => el.remove());
    const host = document.createElement("div");
    host.className = "clipboard-shim";
    host.appendChild(clone);
    document.body.appendChild(host);
    const text = host.innerText;
    host.remove();
    return text.replace(/[ \t]+\(/g, " (").replace(/\n{3,}/g, "\n\n").trim();
  }

  function buildAnswerCopyText(assistantTurn, sources, isMs) {
    const prose = assistantTurn.querySelector(".llm-prose");
    if (!prose) return "";
    const body = proseNodeToPlainText(prose, isMs);
    const cited = new Map();
    prose.querySelectorAll(".cite-pill").forEach((pill) => {
      const idx = parseInt(pill.dataset.srcIdx, 10);
      if (!Number.isNaN(idx) && sources[idx] && !cited.has(idx)) cited.set(idx, sources[idx]);
    });
    if (cited.size === 0) return body;
    const pageWord = isMs ? "M/S" : "p.";
    const lines = [];
    cited.forEach((src, idx) => {
      const ref = src.circular_ref_no || src.doc_id || "";
      const title = src.title || ref;
      const page = src.page_number ? `, ${pageWord} ${src.page_number}` : "";
      lines.push(`[${idx + 1}] ${title}${ref && ref !== title ? ` — ${ref}` : ""}${page}`);
    });
    return `${body}\n\n${isMs ? "Sumber" : "Sources"}:\n${lines.join("\n")}`;
  }

  if (window.UUMToast) {
    window.UUMToast.registerManualCopy(".turn-assistant .llm-prose", (selection) => {
      const range = selection.getRangeAt(0);
      const holder = document.createElement("div");
      holder.appendChild(range.cloneContents());
      const turn = range.commonAncestorContainer.parentElement
        ? range.commonAncestorContainer.parentElement.closest(".turn-assistant")
        : null;
      return proseNodeToPlainText(holder, Boolean(turn && turn.dataset.lang === "ms"));
    });
  }

  function fillUserTurn(userTurn, queryText) {
    userTurn.replaceChildren();
    const bubble = document.createElement("div");
    bubble.className = "turn-user-bubble";
    bubble.textContent = queryText;
    const actions = document.createElement("div");
    actions.className = "turn-actions";
    const copyBtn = buildCopyButton("copy.questionLabel");
    copyBtn.addEventListener("click", () => {
      window.UUMToast.copyWithUndo({ text: queryText, message: tr("copy.question"), button: copyBtn });
    });
    actions.appendChild(copyBtn);
    userTurn.append(bubble, actions);
  }

  function createIconNode(svgMarkup) {
    let raw = String(svgMarkup || "").trim();
    if (raw.startsWith("<svg") && !raw.includes("xmlns=")) {
      raw = raw.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"');
    }
    const parser = new DOMParser();
    const doc = parser.parseFromString(raw, "image/svg+xml");
    const svg = doc.documentElement;
    if (svg && svg.tagName && svg.tagName.toLowerCase() === "svg") {
      svg.setAttribute("aria-hidden", "true");
      return document.importNode(svg, true);
    }
    return document.createElement("span");
  }

  function clearLocalUserStorage() {
    for (const key of ["uum_threads", "uum_saved_items", FORM_DRAFTS_KEY, LAST_SESSION_KEY]) {
      try {
        localStorage.removeItem(key);
      } catch (_) {}
    }
    try {
      sessionStorage.removeItem(FORM_DRAFTS_PRIVATE_KEY);
    } catch (_) {}
  }

  function readCookieValue(name) {
    const parts = (document.cookie || "").split(";");
    for (const part of parts) {
      const idx = part.indexOf("=");
      if (idx === -1) continue;
      if (part.slice(0, idx).trim() === name) {
        return decodeURIComponent(part.slice(idx + 1).trim());
      }
    }
    return "";
  }

  function getActiveCsrfToken() {
    return readCookieValue("uum_csrf") || state.csrfToken || "";
  }

  function buildFormDraftSyncMap() {
    const out = {};
    const now = Date.now();
    for (const docId of Object.keys(state.formDraftByDoc || {})) {
      const d = state.formDraftByDoc[docId];
      if (!isPlainRecord(d)) continue;
      const hasValues = isPlainRecord(d.values) && Object.keys(d.values).some((k) => String(d.values[k] || "").trim() !== "");
      const hasNote = Boolean(String(d.contextNote || "").trim());
      if (!hasValues && !hasNote) continue;
      out[docId] = {
        updatedAt: Number.isFinite(Number(d.updatedAt)) ? Number(d.updatedAt) : now,
        values: isPlainRecord(d.values) ? d.values : {},
        contextNote: String(d.contextNote || ""),
        uploadedFileName: String(d.uploadedFileName || ""),
        includeOlderExpertRecords: Boolean(d.includeOlderExpertRecords),
        expertLeaderStaffId: String(d.expertLeaderStaffId || ""),
        expertLeaderName: String(d.expertLeaderName || ""),
        expertTrackStats: d.expertTrackStats || null,
        aiFilled: isPlainRecord(d.aiFilled) ? d.aiFilled : {},
        completion: Number(d.completion) || 0,
        carryDeclined: Boolean(d.carryDeclined),
      };
    }
    return out;
  }

  function pushUserStateToServer() {
    if (!state.authUser) return Promise.resolve();
    return fetch("/api/user/sync", {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": getActiveCsrfToken(),
      },
      body: JSON.stringify({
        threads: state.threads,
        saved_items: state.savedItems,
        form_drafts: buildFormDraftSyncMap(),
      }),
    })
      .then((res) => {
        setDraftSaveStatus(res.ok ? "draft.savedAccount" : "draft.saveFailed");
        return res.ok;
      })
      .catch(() => {
        setDraftSaveStatus("draft.saveFailed");
        return false;
      });
  }

  function setDraftSaveStatus(key) {
    if (!dom.formStudioSaveStatus) return;
    const time = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    dom.formStudioSaveStatus.dataset.statusKey = key;
    dom.formStudioSaveStatus.dataset.statusTime = time;
    dom.formStudioSaveStatus.textContent = tr(key, { time });
    dom.formStudioSaveStatus.classList.toggle("is-error", key === "draft.saveFailed");
  }

  // Drafts already autosave; this flushes now and tells the user where the draft is kept.
  function saveFormDraftNow() {
    if (state.authUser) {
      if (state.syncTimerId) clearTimeout(state.syncTimerId);
      state.syncTimerId = null;
      renderSavedDraftsList();
      pushUserStateToServer().then((ok) => showToast(tr(ok ? "draft.savedAccountToast" : "draft.saveFailed")));
      return;
    }
    if (persistFormDrafts()) showToast(tr("draft.savedLocalToast"));
  }

  function scheduleServerUserSync() {
    if (!state.authUser) return;
    if (state.syncTimerId) clearTimeout(state.syncTimerId);
    state.syncTimerId = setTimeout(() => {
      state.syncTimerId = null;
      pushUserStateToServer();
    }, 400);
  }

  function computeUserInitials(fullName) {
    const words = String(fullName || "UU").trim().split(/\s+/);
    const letters = [];
    for (const w of words) {
      if (w && !/^(dr\.?|prof\.?|assoc\.?|ir\.?|ts\.?|bin|binti)$/i.test(w)) {
        letters.push(w[0].toUpperCase());
      }
      if (letters.length === 2) break;
    }
    return letters.length > 0 ? letters.join("") : "UU";
  }

  function isGuestBannerDismissed() {
    try {
      return localStorage.getItem(GUEST_BANNER_KEY) === "1";
    } catch (_) {
      return false;
    }
  }

  function updateGuestNoticesVisibility() {
    const isSignedIn = Boolean(state.authUser);
    for (const el of [dom.guestSavedNotice, dom.guestFormNotice]) {
      if (el) el.classList.toggle("hidden", isSignedIn);
    }
    // The banner only matters once a guest has something stored on this device.
    const hasLocalData =
      state.threads.length > 0 || state.savedItems.length > 0 || Object.keys(state.formDraftByDoc || {}).length > 0;
    if (dom.guestBanner) dom.guestBanner.classList.toggle("hidden", isSignedIn || isGuestBannerDismissed() || !hasLocalData);
    if (dom.savedHeaderDesc) {
      dom.savedHeaderDesc.textContent = tr(isSignedIn ? "saved.descAccount" : "saved.descGuest");
    }
  }

  // Rail account block (brief §3.8 / critique C13): unambiguous signed-in vs guest state.
  function renderHeaderAuthUI() {
    updateGuestNoticesVisibility();
    renderKbStatus();
    if (!dom.accountBlock) return;
    dom.accountBlock.replaceChildren();
    const user = state.authUser;

    const identity = document.createElement("div");
    identity.className = "account-identity";
    const avatar = document.createElement("span");
    avatar.className = "account-avatar";
    avatar.setAttribute("aria-hidden", "true");
    const textCol = document.createElement("div");
    textCol.className = "account-text";
    const nameEl = document.createElement("span");
    nameEl.className = "account-name";
    const metaEl = document.createElement("span");
    metaEl.className = "account-meta";
    textCol.append(nameEl, metaEl);
    identity.append(avatar, textCol);

    const actions = document.createElement("div");
    actions.className = "account-actions";

    if (!user) {
      dom.accountBlock.classList.add("is-guest");
      avatar.textContent = "G";
      nameEl.textContent = tr("account.guest");
      metaEl.textContent = tr("account.guestHint");
      const signIn = document.createElement("a");
      signIn.href = "/login";
      signIn.className = "account-btn account-btn-primary";
      signIn.id = "linkSignIn";
      signIn.textContent = tr("account.signIn");
      const register = document.createElement("a");
      register.href = "/register";
      register.className = "account-btn";
      register.textContent = tr("account.register");
      actions.append(signIn, register);
    } else {
      dom.accountBlock.classList.remove("is-guest");
      avatar.textContent = computeUserInitials(user.full_name);
      nameEl.textContent = user.full_name || tr("account.account");
      const idLabel = user.role === "student" ? tr("account.matricNo") : tr("account.staffNo");
      if (user.staff_matric_no) {
        metaEl.textContent = `${idLabel} `;
        const idEl = document.createElement("span");
        idEl.className = "mono staff-id";
        idEl.textContent = user.staff_matric_no;
        metaEl.appendChild(idEl);
      } else {
        metaEl.textContent = user.email_masked || "";
      }
      identity.title = `${user.full_name} (${user.email_masked || ""})`;
      const signOutBtn = document.createElement("button");
      signOutBtn.type = "button";
      signOutBtn.className = "account-btn";
      signOutBtn.id = "btnHeaderSignOut";
      signOutBtn.textContent = tr("account.signOut");
      signOutBtn.addEventListener("click", handleSignOut);
      actions.appendChild(signOutBtn);
    }
    dom.accountBlock.append(identity, actions);
  }

  function renderKbStatus() {
    if (!dom.kbStatsFooter) return;
    const total = state.catalogStats.total_documents || state.catalogItems.length;
    // "synced" only when an account actually holds the data; guests keep it in this browser.
    const key = state.authUser ? "rail.synced" : "rail.local";
    dom.kbStatsFooter.textContent = total ? tr(key, { n: total }) : tr("rail.loadingIndex");
  }

  function applyLanguageButtons() {
    const lang = window.UUMi18n ? window.UUMi18n.lang : "en";
    for (const btn of dom.langButtons) {
      const on = btn.dataset.langVal === lang;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    }
  }

  function handleSignOut() {
    if (state.syncTimerId) {
      clearTimeout(state.syncTimerId);
      state.syncTimerId = null;
    }
    fetch("/api/auth/logout", {
      method: "POST",
      headers: {
        "X-CSRF-Token": getActiveCsrfToken(),
      },
    })
      .catch(() => {})
      .finally(() => {
        clearLocalUserStorage();
        state.authUser = null;
        state.threads = [];
        state.savedItems = [];
        state.formDraftByDoc = {};
        window.location.href = "/";
      });
  }

  function mergeAuthenticatedState(serverData) {
    const srvThreads = Array.isArray(serverData && serverData.threads) ? normalizeStoredThreads(serverData.threads) : [];
    const srvSaved = Array.isArray(serverData && serverData.saved_items) ? serverData.saved_items : [];
    const srvDrafts = isPlainRecord(serverData && serverData.form_drafts) ? serverData.form_drafts : {};

    const guestThreads = normalizeStoredThreads(safeReadStorage("uum_threads", []));
    const guestSaved = safeReadStorage("uum_saved_items", []);
    const guestDrafts = loadStoredFormDrafts();

    let hadGuestData = false;

    const threadById = new Map();
    for (const t of srvThreads) {
      threadById.set(t.id, t);
    }
    for (const gt of guestThreads) {
      hadGuestData = true;
      const existing = threadById.get(gt.id);
      if (!existing || Number(gt.updatedAt || 0) > Number(existing.updatedAt || 0)) {
        threadById.set(gt.id, gt);
      }
    }
    const mergedThreads = Array.from(threadById.values()).sort((a, b) => {
      if (Boolean(a.pinned) !== Boolean(b.pinned)) return a.pinned ? -1 : 1;
      return Number(b.updatedAt || 0) - Number(a.updatedAt || 0);
    });
    state.threads = mergedThreads.slice(0, MAX_SAVED_THREADS);

    const savedByKey = new Map();
    for (const s of srvSaved) {
      const k = s && (s.chunk_id || s.doc_id);
      if (k) savedByKey.set(k, s);
    }
    for (const gs of Array.isArray(guestSaved) ? guestSaved : []) {
      const k = gs && (gs.chunk_id || gs.doc_id);
      if (!k) continue;
      hadGuestData = true;
      if (!savedByKey.has(k)) savedByKey.set(k, gs);
    }
    state.savedItems = Array.from(savedByKey.values());

    const mergedDrafts = {};
    for (const did of Object.keys(srvDrafts)) {
      if (isPlainRecord(srvDrafts[did])) mergedDrafts[did] = srvDrafts[did];
    }
    for (const did of Object.keys(guestDrafts)) {
      const gd = guestDrafts[did];
      if (!isPlainRecord(gd)) continue;
      hadGuestData = true;
      const ex = mergedDrafts[did];
      if (!ex || Number(gd.updatedAt || 0) > Number(ex.updatedAt || 0)) {
        mergedDrafts[did] = gd;
      }
    }
    state.formDraftByDoc = mergedDrafts;

    // Shared-PC privacy: clear localStorage user data immediately once loaded into authenticated session
    clearLocalUserStorage();

    renderThreadHistory();
    renderSavedChatsList();
    renderSavedList();
    updateSavedBadge();
    if (state.activeView === "catalog") renderCatalogItems(false);
    if (state.currentFormDoc && state.currentFormSchema) {
      renderFormBuilderSchema(state.currentFormSchema, state.currentFormDoc);
    }

    if (hadGuestData) {
      pushUserStateToServer().then(() => {
        showToast(tr("account.merged"));
      });
    }
  }

  function initAuthSession() {
    renderHeaderAuthUI();
    fetch("/api/auth/me")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!data) return;
        if (data.csrf_token) state.csrfToken = String(data.csrf_token);
        if (data.authenticated && data.user) {
          state.authUser = data.user;
          renderHeaderAuthUI();
          return fetch("/api/user/state")
            .then((r) => (r.ok ? r.json() : null))
            .then((srvData) => {
              if (srvData) mergeAuthenticatedState(srvData);
            });
        }
        return null;
      })
      .catch(() => {
        // Offline / guest fallback
      });
  }

  function closeMobileSidebar(restoreFocus) {
    if (dom.sidebar) dom.sidebar.classList.remove("mobile-open");
    if (dom.sidebarBackdrop) dom.sidebarBackdrop.classList.add("hidden");
    if (dom.centerPane) dom.centerPane.inert = false;
    if (dom.rightPane) dom.rightPane.inert = false;
    // The page header and the Form Studio title row each have a menu button; focus the one on screen.
    const menuButtons = [dom.btnMobileMenu, dom.btnFormStudioMenu].filter(Boolean);
    for (const btn of menuButtons) btn.setAttribute("aria-expanded", "false");
    if (restoreFocus) {
      const visibleBtn = menuButtons.find((btn) => btn.offsetParent !== null);
      if (visibleBtn) visibleBtn.focus();
    }
  }

  function toggleMobileSidebar() {
    if (!dom.sidebar) return;
    const willOpen = !dom.sidebar.classList.contains("mobile-open");
    dom.sidebar.classList.toggle("mobile-open", willOpen);
    if (dom.sidebarBackdrop) dom.sidebarBackdrop.classList.toggle("hidden", !willOpen);
    if (dom.centerPane) dom.centerPane.inert = willOpen;
    if (dom.rightPane) dom.rightPane.inert = willOpen;
    for (const btn of [dom.btnMobileMenu, dom.btnFormStudioMenu]) {
      if (btn) btn.setAttribute("aria-expanded", willOpen ? "true" : "false");
    }
    if (willOpen && dom.btnCloseMobileSidebar) {
      dom.btnCloseMobileSidebar.focus();
    }
  }

  // ==================== Theme Controller ====================
  function applyTheme(theme) {
    state.activeTheme = theme;
    dom.html.classList.add("no-transitions");
    dom.html.setAttribute("data-theme", theme);
    void dom.html.offsetHeight; // flush styles with transitions off, then restore next frame
    requestAnimationFrame(() => dom.html.classList.remove("no-transitions"));
    localStorage.setItem("uum_theme", theme);
    if (dom.themeDarkBtn && dom.themeLightBtn) {
      dom.themeDarkBtn.classList.toggle("active", theme === "dark");
      dom.themeLightBtn.classList.toggle("active", theme !== "dark");
      dom.themeDarkBtn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
      dom.themeLightBtn.setAttribute("aria-pressed", theme !== "dark" ? "true" : "false");
    }
  }

  // ==================== Header Context Controller ====================
  function syncHeaderUI() {
    const hasTurns = Boolean(dom.turnsContainer && dom.turnsContainer.children.length > 0);
    const hasSources = state.currentSources.length > 0;
    const onSearch = state.activeView === "search";
    if (dom.threadScrollArea) {
      dom.threadScrollArea.classList.toggle("is-welcome", onSearch && !hasTurns);
    }

    if (dom.currentThreadTitle) {
      if (state.activeView === "catalog") {
        dom.currentThreadTitle.textContent = tr("nav.docs");
      } else if (state.activeView === "saved") {
        dom.currentThreadTitle.textContent = tr("nav.saved");
      } else if (state.activeView === "form") {
        dom.currentThreadTitle.textContent =
          (state.currentFormDoc && (state.currentFormDoc.title || state.currentFormDoc.code)) || "Form Workspace";
      } else {
        dom.currentThreadTitle.textContent = hasTurns ? state.activeThreadTitle : "UUM Guide & Forms";
      }
      // The form workspace has its own title bar, so the page header is hidden there.
      const header = dom.currentThreadTitle.closest(".center-header");
      if (header) header.classList.toggle("hidden", state.activeView === "form");
    }

    if (dom.activeScopeBadge) {
      const showScope = onSearch && (hasTurns || state.activeScope !== "All");
      dom.activeScopeBadge.classList.toggle("hidden", !showScope);
      dom.activeScopeBadge.textContent = state.activeScope === "All" ? tr("scope.all") : state.activeScope;
    }

    // "Active documents" only when every source the answer cites is current (none superseded or historical).
    if (dom.activeDocsBadge) {
      const citedIdx = state.currentCitedIndexes || state.currentSources.map((_, i) => i);
      let citedCount = 0;
      let allActive = true;
      for (const i of citedIdx) {
        const src = state.currentSources[i];
        if (!src) continue;
        citedCount += 1;
        if (src.status === "Superseded" || src.status === "Historical") allActive = false;
      }
      allActive = allActive && citedCount > 0;
      dom.activeDocsBadge.classList.toggle("hidden", !(onSearch && hasTurns && allActive));
    }

    if (dom.btnSaveThread) dom.btnSaveThread.classList.toggle("hidden", !(onSearch && hasSources));
    if (dom.btnToggleRightPane) {
      const showSourcesBtn = (onSearch && hasSources) || Boolean(state.currentDocInViewer);
      dom.btnToggleRightPane.classList.toggle("hidden", !showSourcesBtn);
      if (dom.btnFormStudioSources) dom.btnFormStudioSources.classList.toggle("hidden", !showSourcesBtn);
    }
  }

  function syncScopeControls() {
    const scopeObj = SCOPES.find((s) => s.id === state.activeScope) || SCOPES[0];
    if (dom.scopeBtnLabel) dom.scopeBtnLabel.textContent = scopeObj.id === "All" ? tr("scope.all") : scopeObj.id;
    if (dom.btnScopeMenu) dom.btnScopeMenu.classList.toggle("active", state.activeScope !== "All");
    if (dom.btnClearScope) {
      const isScoped = state.activeScope !== "All";
      dom.btnClearScope.classList.toggle("hidden", !isScoped);
      if (dom.clearScopeLabel) dom.clearScopeLabel.textContent = tr("scope.filtering", { scope: scopeObj.id });
    }
    renderScopePopovers();
    syncHeaderUI();
  }

  // ==================== Markdown, Tables & Multi-Citation Formatter ====================
  function formatFriendlySourceLabel(src, srcIdx) {
    if (!src) return `Ref ${srcIdx + 1}`;
    const rawCode = String(src.form_code || src.circular_ref_no || "").trim();
    const rawTitle = String(src.title || "").trim();
    const isInternalId = /^(?:CIRC|FORM|CDOC|CFORM)-[A-Z]+-\d+$/i.test(rawCode);
    let label = !isInternalId && rawCode ? rawCode : rawTitle || `Ref ${srcIdx + 1}`;
    label = label.replace(/\s+/g, " ").trim();
    const pbMatch = label.match(/pekeliling[-\s]*bend(?:ahari)?[-\s]*bil\.?[-\s._]*(\d+\s*[/_-]\s*\d{2,4})/i);
    if (pbMatch) {
      const normNum = pbMatch[1].replace(/\s+/g, "").replace(/[_-]/g, "/");
      const parts = normNum.split("/");
      const yr = parts[1] && parts[1].length === 2 ? `20${parts[1]}` : parts[1];
      label = `PB ${parts[0]}/${yr}`;
    } else {
      const pbGeneric = label.match(/^pekeliling[-\s]*bil\.?[-\s._]*(\d+\s*[/_-]\s*\d{2,4})$/i);
      if (pbGeneric) {
        const normNum = pbGeneric[1].replace(/\s+/g, "").replace(/[_-]/g, "/");
        const parts = normNum.split("/");
        const yr = parts[1] && parts[1].length === 2 ? `20${parts[1]}` : parts[1];
        label = `PB ${parts[0]}/${yr}`;
      } else if (/^1?pekeliling\s+perbendaharaan\s+/i.test(label)) {
        label = label.replace(/^1?pekeliling\s+perbendaharaan\s+/i, "PP ");
      } else if (/^kelulusan\s+senat\s+/i.test(label)) {
        label = label.replace(/^kelulusan\s+/i, "");
      }
    }
    if (label.length > 22) {
      const fallbackId = String(src.doc_id || "").trim();
      label = fallbackId && fallbackId.length <= 22 ? fallbackId : `${label.slice(0, 20).trimEnd()}…`;
    }
    return label || `Ref ${srcIdx + 1}`;
  }

  function buildCitePillHtml(srcNum, pageNum, sources) {
    const srcIdx = parseInt(srcNum, 10) - 1;
    if (Number.isNaN(srcIdx) || srcIdx < 0) return "";
    const src = sources && sources[srcIdx] ? sources[srcIdx] : null;
    if (!src) return "";
    const page = pageNum || src.page_number || 1;
    const docName = src.title || src.circular_ref_no || `Document ${srcIdx + 1}`;
    const shortLabel = formatFriendlySourceLabel(src, srcIdx);
    const pillText = page ? `${shortLabel} · p.${page}` : shortLabel;
    const titleTooltip = escapeHtml(`${docName} (Page ${page}) — Click to inspect`);
    return `<button type="button" class="cite-pill${src.status === "Superseded" ? " is-superseded" : ""}" data-src-idx="${srcIdx}" data-page="${escapeHtml(String(page))}" data-label="${escapeHtml(shortLabel)}" title="${titleTooltip}">${ICONS.doc}<span>${escapeHtml(pillText)}</span></button>`;
  }

  function replaceCitationsInHtml(html, sources) {
    // 1. Standard square [...] AND OpenAI/Groq lenticular 【...】 brackets containing Source/Page tags
    let out = html.replace(/[\[【]([^\]】]*\bsources?\s*\d+[^\]】]*)[\]】]/gi, (fullMatch, inner) => {
      const pills = [];
      const seenKeys = new Set();
      const tokenRe =
        /sources?\s*(\d+)(?:\s*(?:[†+:\-·,]\s*|\s+)(?:(?:page|p\.?|muka\s*surat)\s*(\d+)|(\d+)\s*pages?|L\d+(?:[-–]L?\d+)?))?/gi;
      let m;
      while ((m = tokenRe.exec(inner)) !== null) {
        const sNum = m[1];
        const pNum = m[2] || m[3] || null;
        const dedupeKey = `${sNum}:${pNum || ""}`;
        if (seenKeys.has(dedupeKey)) continue;
        seenKeys.add(dedupeKey);
        const pillHtml = buildCitePillHtml(sNum, pNum, sources);
        if (pillHtml) pills.push(pillHtml);
      }
      return pills.length > 0 ? pills.join(" ") : fullMatch;
    });

    // 1b. OpenAI numeric dagger citations like 【2:1†source】 or [1†source]
    out = out.replace(/[\[【]\s*(\d+)(?::\d+)?\s*[†+]\s*sources?\s*[\]】]/gi, (fullMatch, sNum) => {
      const pillHtml = buildCitePillHtml(sNum, null, sources);
      return pillHtml || fullMatch;
    });

    // 2. Bare numeric citations like [1] or [1, 2]
    out = out.replace(/\[(\d+(?:\s*,\s*\d+)*)\]/g, (fullMatch, nums) => {
      const parts = compactList(nums.split(","), (n) => n.trim());
      if (parts.length === 0) return fullMatch;
      const valid = parts.every((n) => {
        const idx = parseInt(n, 10) - 1;
        return sources && sources[idx];
      });
      if (!valid) return fullMatch;
      return parts.map((n) => buildCitePillHtml(n, null, sources)).join(" ");
    });

    return out;
  }

  function formatInlineMarkdown(escapedLine) {
    let s = escapedLine;
    s = s.replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>');
    s = s.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/(^|[^*])\*([^*]+)\*(?!\*)/g, "$1<em>$2</em>");
    return s;
  }

  function isTableSeparatorLine(line) {
    return /^\s*\|?(\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$/.test(line);
  }

  function splitTableCells(line) {
    const trimmed = line.trim().replace(/^\|/, "").replace(/\|$/, "");
    return trimmed.split("|").map((c) => c.trim());
  }

  function renderLLMUUMMarkdown(rawText, sources, language) {
    if (!rawText) return "";

    // Step 1: Escape ALL HTML first so table/list/citation rendering is XSS-safe
    let escaped = escapeHtml(rawText).replace(/\r\n/g, "\n");

    // Step 2: Normalize single-line compressed lists like "1. Item 2. Item 3. Item"
    escaped = escaped.replace(/(\d+\.\s+[^\n]+?)(?=\s+\d+\.\s+)/g, "$1\n");

    const isMs = language === "ms";
    const takeawayLabel = isMs ? "Rumusan Utama" : "Key Takeaway";

    const lines = escaped.split("\n");
    const htmlParts = [];
    let i = 0;

    while (i < lines.length) {
      const line = lines[i];
      const trimmed = line.trim();

      if (!trimmed) {
        i += 1;
        continue;
      }

      // Key Takeaway / Rumusan Utama callout
      const takeawayMatch = trimmed.match(/^(?:\*\*Key Takeaway:\*\*|\*\*Rumusan Utama:\*\*)\s*(.*)$/i);
      if (takeawayMatch) {
        const bodyLines = [];
        if (takeawayMatch[1]) bodyLines.push(takeawayMatch[1]);
        i += 1;
        while (i < lines.length && lines[i].trim() && !/^(#{1,5}\s|[-*]\s|\d+\.\s|\|)/.test(lines[i].trim())) {
          bodyLines.push(lines[i].trim());
          i += 1;
        }
        const bodyHtml = formatInlineMarkdown(bodyLines.join(" "));
        htmlParts.push(`<div class="key-takeaway-box"><strong>${takeawayLabel}</strong>${bodyHtml}</div>`);
        continue;
      }

      // Horizontal rule
      if (/^(?:---|___|\*\*\*)$/.test(trimmed)) {
        htmlParts.push("<hr />");
        i += 1;
        continue;
      }

      // Blockquote (e.g. Extractive Index Mode note)
      if (trimmed.startsWith("&gt;")) {
        const quoteLines = [];
        while (i < lines.length && lines[i].trim().startsWith("&gt;")) {
          quoteLines.push(lines[i].trim().replace(/^&gt;\s?/, ""));
          i += 1;
        }
        htmlParts.push(`<div class="key-takeaway-box">${formatInlineMarkdown(quoteLines.join("<br />"))}</div>`);
        continue;
      }

      // Headings (handles both '### Title' and bold-wrapped '**### Title**' / '#### **Title**')
      const headingMatch = trimmed.match(/^(?:\*{1,2})?\s*(#{1,6})\s+(.*?)(?:\s*\*{1,2})?$/);
      if (headingMatch) {
        const level = headingMatch[1].length;
        const tag = level <= 2 ? "h2" : level === 3 ? "h3" : "h4";
        const cleanTitle = headingMatch[2].replace(/^#+\s+/, "").replace(/^\*\*|\*\*$/g, "").trim();
        htmlParts.push(`<${tag}>${formatInlineMarkdown(cleanTitle)}</${tag}>`);
        i += 1;
        continue;
      }

      // GFM Markdown Table
      if (trimmed.includes("|") && i + 1 < lines.length && isTableSeparatorLine(lines[i + 1])) {
        const headers = splitTableCells(trimmed);
        i += 2; // Skip header + separator
        const rows = [];
        while (i < lines.length && lines[i].trim().includes("|") && !/^(#{1,5}\s)/.test(lines[i].trim())) {
          rows.push(splitTableCells(lines[i]));
          i += 1;
        }
        const thHtml = headers.map((h) => `<th>${formatInlineMarkdown(h)}</th>`).join("");
        const bodyRowsHtml = rows
          .map((r) => {
            const cells = headers.map((_, idx) => `<td>${formatInlineMarkdown(r[idx] || "")}</td>`).join("");
            return `<tr>${cells}</tr>`;
          })
          .join("");
        htmlParts.push(
          `<div class="table-scroll"><table class="llm-table"><thead><tr>${thHtml}</tr></thead><tbody>${bodyRowsHtml}</tbody></table></div>`
        );
        continue;
      }

      // Ordered list (<ol>) — preserves continuous numbering across nested bullet sub-lists and blank lines
      if (/^\d+\.\s+/.test(trimmed)) {
        const firstNumMatch = trimmed.match(/^(\d+)\.\s+/);
        const startNum = firstNumMatch ? parseInt(firstNumMatch[1], 10) : 1;
        const items = [];
        while (i < lines.length) {
          const curLine = lines[i];
          if (/^\s*\d+\.\s+/.test(curLine)) {
            const itemHead = formatInlineMarkdown(curLine.replace(/^\s*\d+\.\s+/, ""));
            const subBullets = [];
            const extraLines = [];
            i += 1;
            while (i < lines.length) {
              const nextRaw = lines[i];
              const nextTrim = nextRaw.trim();
              if (!nextTrim) {
                let look = i + 1;
                while (look < lines.length && !lines[look].trim()) look += 1;
                if (look >= lines.length) break;
                if (/^\s*\d+\.\s+/.test(lines[look])) {
                  i = look;
                  break;
                }
                if (/^\s{2,}[-*]\s+/.test(lines[look])) {
                  i = look;
                  continue;
                }
                if (/^\s*[-*]\s+/.test(lines[look])) {
                  let probe = look;
                  while (probe < lines.length && (!lines[probe].trim() || /^\s*[-*]\s+/.test(lines[probe]))) {
                    probe += 1;
                  }
                  if (probe < lines.length && /^\s*\d+\.\s+/.test(lines[probe])) {
                    i = look;
                    continue;
                  }
                }
                break;
              }
              if (/^\s*\d+\.\s+/.test(nextRaw)) {
                break;
              }
              if (/^\s*[-*]\s+/.test(nextRaw)) {
                subBullets.push(`<li>${formatInlineMarkdown(nextRaw.replace(/^\s*[-*]\s+/, ""))}</li>`);
                i += 1;
                continue;
              }
              if (/^(?:(?:\*{1,2})?\s*#{1,6}\s|&gt;|---|___|\*\*\*|\|)/.test(nextTrim)) {
                break;
              }
              if (/^\s{2,}\S/.test(nextRaw)) {
                extraLines.push(formatInlineMarkdown(nextTrim));
                i += 1;
                continue;
              }
              break;
            }
            let liInner = itemHead;
            if (extraLines.length > 0) {
              liInner += `<br />${extraLines.join("<br />")}`;
            }
            if (subBullets.length > 0) {
              liInner += `<ul>${subBullets.join("")}</ul>`;
            }
            items.push(`<li>${liInner}</li>`);
          } else if (!curLine.trim()) {
            let look = i + 1;
            while (look < lines.length && !lines[look].trim()) look += 1;
            if (look < lines.length && /^\s*\d+\.\s+/.test(lines[look])) {
              i = look;
            } else {
              break;
            }
          } else {
            break;
          }
        }
        const startAttr = startNum > 1 ? ` start="${startNum}"` : "";
        htmlParts.push(`<ol${startAttr}>${items.join("")}</ol>`);
        continue;
      }

      // Unordered list (<ul>)
      if (/^[-*]\s+/.test(trimmed)) {
        const items = [];
        while (i < lines.length) {
          if (/^\s*[-*]\s+/.test(lines[i])) {
            const itemText = lines[i].replace(/^\s*[-*]\s+/, "");
            items.push(`<li>${formatInlineMarkdown(itemText)}</li>`);
            i += 1;
          } else if (!lines[i].trim() && i + 1 < lines.length && /^\s*[-*]\s+/.test(lines[i + 1])) {
            i += 1;
          } else {
            break;
          }
        }
        htmlParts.push(`<ul>${items.join("")}</ul>`);
        continue;
      }

      // Regular paragraph
      const paraLines = [];
      while (
        i < lines.length &&
        lines[i].trim() &&
        !/^(?:(?:\*{1,2})?\s*#{1,6}\s|[-*]\s|\d+\.\s|&gt;|---|___|\*\*\*|\*\*Key Takeaway:\*\*|\*\*Rumusan Utama:\*\*)/i.test(lines[i].trim()) &&
        !(lines[i].trim().includes("|") && i + 1 < lines.length && isTableSeparatorLine(lines[i + 1]))
      ) {
        paraLines.push(lines[i].trim());
        i += 1;
      }
      if (paraLines.length > 0) {
        htmlParts.push(`<p>${formatInlineMarkdown(paraLines.join("<br />"))}</p>`);
      }
    }

    // Final step: Run multi-source & single-source citation pill replacement LAST (works safely inside tables & callouts!)
    const finalHtml = replaceCitationsInHtml(htmlParts.join("\n"), sources);
    return `<div class="llm-prose">${finalHtml}</div>`;
  }

  // ==================== Scope Popover & Welcome Starters ====================
  function renderScopePopovers() {
    if (!dom.scopePopoverList) return;
    dom.scopePopoverList.replaceChildren();

    SCOPES.forEach((sc) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `popover-item ${sc.id === state.activeScope ? "active" : ""}`;
      btn.innerHTML = `<span class="popover-item-title">${escapeHtml(tr(sc.label))}</span>`;
      btn.addEventListener("click", () => {
        state.activeScope = sc.id;
        dom.scopePopover.classList.add("hidden");
        syncScopeControls();
      });
      dom.scopePopoverList.appendChild(btn);
    });
  }

  function renderWelcomeStarters() {
    if (!dom.heroStartersGrid) return;
    dom.heroStartersGrid.replaceChildren();

    for (const bm of STARTERS.slice(0, WELCOME_STARTER_COUNT)) {
      const pill = document.createElement("button");
      pill.type = "button";
      pill.className = "stacked-scenario-pill";
      pill.setAttribute("role", "listitem");
      pill.title = bm.query;

      const titleSpan = document.createElement("span");
      titleSpan.className = "scenario-title-text";
      titleSpan.textContent = bm.title;

      pill.appendChild(titleSpan);

      // Starter uses its domain scope for this query without locking future typed queries
      pill.addEventListener("click", () => triggerSearch(bm.query, bm.scope, { persistScope: false }));
      dom.heroStartersGrid.appendChild(pill);
    }
  }

  // ==================== Sources Panel Controller ====================
  // citedIndexes: indexes of sources the answer actually cites; null shows every source as cited.
  function renderReferenceCards(sources, citedIndexes = null) {
    state.currentSources = sources || [];
    state.currentCitedIndexes = citedIndexes;
    const checkedCount = state.currentSources.length;
    const citedCount = citedIndexes ? citedIndexes.length : checkedCount;
    if (dom.refsCountPill) dom.refsCountPill.textContent = citedCount;
    if (dom.headerRefsCount) dom.headerRefsCount.textContent = citedCount;
    if (dom.formStudioRefsCount) dom.formStudioRefsCount.textContent = citedCount;
    if (dom.rightMetaLabel) {
      dom.rightMetaLabel.textContent = citedIndexes
        ? tr("pane.metaCited", { cited: citedCount, checked: checkedCount })
        : tr("pane.metaSources", { n: checkedCount });
    }
    syncHeaderUI();

    if (!dom.refsCardsList) return;
    dom.refsCardsList.replaceChildren();

    if (!sources || sources.length === 0) {
      if (dom.refsEmptyState) dom.refsEmptyState.classList.remove("hidden");
      return;
    }
    if (dom.refsEmptyState) dom.refsEmptyState.classList.add("hidden");

    const alsoChecked = [];
    sources.forEach((src, idx) => {
      const card = buildReferenceCard(src, idx);
      if (citedIndexes && !citedIndexes.includes(idx)) {
        alsoChecked.push(card);
      } else {
        dom.refsCardsList.appendChild(card);
      }
    });

    if (alsoChecked.length > 0) {
      const details = document.createElement("details");
      details.className = "refs-also-checked";
      const summary = document.createElement("summary");
      summary.textContent = tr("sources.alsoChecked", { n: alsoChecked.length });
      details.appendChild(summary);
      for (const card of alsoChecked) details.appendChild(card);
      dom.refsCardsList.appendChild(details);
    }
  }

  function buildReferenceCard(src, idx) {
    const card = document.createElement("article");
    card.className = "ref-card";
    card.id = `refCard_${idx}`;

    const itemKey = src.chunk_id || src.doc_id;
    const isSaved = state.savedItems.some((s) => (s.chunk_id || s.doc_id) === itemKey);
    const fmtClass = (src.file_format || "PDF").toLowerCase();

    card.innerHTML = `
      <div class="ref-card-header">
        <div class="ref-badge-num">${idx + 1}</div>
        <div class="ref-title-box">
          <h4 class="ref-title">${escapeHtml(src.title || src.circular_ref_no)}</h4>
          <div class="ref-dept">${escapeHtml(src.department || src.college)} &bull; ${escapeHtml(src.section_heading || tr("pane.clause"))}</div>
        </div>
        <button type="button" class="ref-save-btn ${isSaved ? "saved" : ""}" data-idx="${idx}" title="${escapeHtml(tr(isSaved ? "bookmark.remove" : "bookmark.add"))}">
          ${isSaved ? ICONS.starFilled : ICONS.starOutline}
        </button>
      </div>

      <div class="ref-quote-box">
        "${escapeHtml(src.chunk_text ? src.chunk_text.slice(0, 240) : "")}..."
      </div>

      <div class="ref-card-footer">
        <div class="ref-footer-left">
          <span class="fmt-badge ${escapeHtml(fmtClass)}">${escapeHtml(src.file_format || "PDF")}</span>
          <span class="ref-pill-tag">${escapeHtml(viewerPageLabel(src.page_number || 1, src.page_count))}</span>
          ${src.required_forms && src.required_forms !== "-" ? `<span class="ref-pill-tag" title="${escapeHtml(src.required_forms)}">${escapeHtml(tr("pane.formAttached"))}</span>` : ""}
        </div>
        <button type="button" class="btn-inspect-doc" data-idx="${idx}">
          <span>${escapeHtml(tr("pane.inspect"))} &rarr;</span>
        </button>
      </div>
    `;

    card.querySelector(".ref-save-btn").addEventListener("click", (e) => {
      e.stopPropagation();
      toggleSaveItem(src);
      renderReferenceCards(state.currentSources, state.currentCitedIndexes);
    });

    card.querySelector(".btn-inspect-doc").addEventListener("click", () => {
      openDocumentInInspector(src, idx, true);
    });
    return card;
  }

  function highlightReferenceCard(srcIdx) {
    document.querySelectorAll(".ref-card").forEach((c) => c.classList.remove("active-target"));
    const targetCard = document.getElementById(`refCard_${srcIdx}`);
    if (targetCard) {
      const collapsedGroup = targetCard.closest("details");
      if (collapsedGroup) collapsedGroup.open = true;
      targetCard.classList.add("active-target");
      targetCard.scrollIntoView({ behavior: scrollBehavior(), block: "nearest" });
    }
  }

  // ==================== Document Inspector Viewer Controller ====================
  // Gold marks the one citation whose source is open in the Viewer; defaults to the latest answer.
  function markActiveCitation(srcIdx, turnEl) {
    if (!dom.turnsContainer) return;
    dom.turnsContainer.querySelectorAll(".cite-pill.is-active").forEach((pill) => {
      pill.classList.remove("is-active");
      pill.removeAttribute("aria-current");
    });
    const turns = dom.turnsContainer.querySelectorAll(".turn-assistant");
    const target = turnEl || turns[turns.length - 1];
    if (srcIdx === null || srcIdx === undefined || !target) return;
    target.querySelectorAll(`.cite-pill[data-src-idx="${Number(srcIdx)}"]`).forEach((pill) => {
      pill.classList.add("is-active");
      pill.setAttribute("aria-current", "true");
    });
  }

  function openDocumentInInspector(docMeta, cardIdx = null, switchTab = true, forceOpenPane = true) {
    if (!docMeta) return;
    state.currentDocInViewer = docMeta;
    state.activeCardIndex = cardIdx;
    // Gold only when the Viewer is actually shown (phones load the first source without opening the sheet).
    markActiveCitation(forceOpenPane ? cardIdx : null);

    if (cardIdx !== null) {
      highlightReferenceCard(cardIdx);
    }

    if (forceOpenPane && dom.rightPane) {
      if (dom.rightPane.classList.contains("collapsed")) state.inspectorOpener = document.activeElement;
      dom.rightPane.classList.remove("collapsed");
    }

    renderViewerHeader(docMeta);
    syncHeaderUI();

    if (switchTab) {
      switchRightTab("viewer");
    }
  }

  function closeInspectorPane() {
    if (!dom.rightPane) return;
    dom.rightPane.classList.add("collapsed");
    const opener = state.inspectorOpener;
    state.inspectorOpener = null;
    if (opener && opener.isConnected) opener.focus();
  }

  function viewerPageLabel(page, total) {
    return total ? tr("viewer.pageOf", { page, total }) : tr("viewer.page", { page });
  }

  function renderViewerHeader(docMeta) {
    const docId = docMeta.doc_id || docMeta.circular_id;
    const title = docMeta.title || docMeta.circular_ref_no || tr("viewer.untitled");
    const fmt = (docMeta.file_format || "PDF").toUpperCase();
    const page = docMeta.page_number || 1;

    if (dom.viewerDocTitle) {
      dom.viewerDocTitle.textContent = title;
      dom.viewerDocTitle.title = title;
    }
    if (dom.viewerDocSub) {
      dom.viewerDocSub.textContent = `${docMeta.department || docMeta.college || "UUM"} • ${fmt} • ${viewerPageLabel(page, docMeta.page_count)}`;
      dom.viewerDocSub.title = dom.viewerDocSub.textContent;
    }
    if (dom.mobileInspectorCode) {
      const codeRef = docMeta.code || docMeta.circular_ref_no || docId || tr("viewer.untitled");
      dom.mobileInspectorCode.textContent = `${codeRef} · p.${page}`;
    }
  }

  function renderViewerContent() {
    const docMeta = state.currentDocInViewer;
    if (!docMeta) return;

    const docId = docMeta.doc_id || docMeta.circular_id;
    const title = docMeta.title || docMeta.circular_ref_no || tr("viewer.untitled");
    const fmt = (docMeta.file_format || "PDF").toUpperCase();
    const page = docMeta.page_number || 1;
    const isInlineViewable = fmt === "PDF" || fmt === "PNG" || fmt === "JPG" || fmt === "JPEG";

    renderViewerHeader(docMeta);
    if (dom.viewerActions) dom.viewerActions.replaceChildren();

    // 0. 1-Click Widen / Restore Document Panel button (desktop only)
    if (isDesktopViewport()) {
      const btnWide = document.createElement("button");
      btnWide.type = "button";
      btnWide.id = "btnToggleWideViewer";
      btnWide.className = "btn-action-icon";
      const wide = isRightPaneWidened();
      btnWide.title = tr(wide ? "viewer.restoreWidth" : "viewer.widen");
      btnWide.setAttribute("aria-label", btnWide.title);
      btnWide.innerHTML = wide ? ICONS.shrinkWidth : ICONS.expandWidth;
      btnWide.addEventListener("click", () => {
        if (isRightPaneWidened()) {
          resetRightPaneWidth(false);
        } else {
          applyRightPaneWidth(Math.round(window.innerWidth * 0.58), true);
        }
        updateWideToggleButton();
      });
      if (dom.viewerActions) dom.viewerActions.appendChild(btnWide);
    }

    // 1. Open in new tab button (ONLY for inline-viewable PDFs & images — avoid duplicate download on DOCX/XLSX)
    if (isInlineViewable) {
      const btnExternal = document.createElement("a");
      btnExternal.className = "btn-action-icon";
      btnExternal.href = `/api/document/${encodeURIComponent(docId)}/preview#page=${page}`;
      btnExternal.target = "_blank";
      btnExternal.rel = "noopener noreferrer";
      btnExternal.title = tr("viewer.openNewTab");
      btnExternal.innerHTML = '<svg class="icon-svg-sm" viewBox="0 0 24 24"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>';
      if (dom.viewerActions) dom.viewerActions.appendChild(btnExternal);
    }

    // 1.5. Fill-form action button in Viewer toolbar
    const btnFillForm = document.createElement("button");
    btnFillForm.type = "button";
    btnFillForm.className = "btn-action-icon btn-viewer-fill";
    btnFillForm.title = tr("action.fillFormHint");
    btnFillForm.innerHTML = `${ICONS.checklist}<span>${escapeHtml(tr("action.fillForm"))}</span>`;
    btnFillForm.addEventListener("click", () => {
      openFormBuilder(docMeta);
    });
    if (dom.viewerActions) dom.viewerActions.appendChild(btnFillForm);

    // 2. Download button
    const btnDownload = document.createElement("a");
    btnDownload.className = "btn-action-icon";
    btnDownload.href = `/api/document/${encodeURIComponent(docId)}/download`;
    btnDownload.download = "";
    btnDownload.title = tr("viewer.download");
    btnDownload.innerHTML = '<svg class="icon-svg-sm" viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>';
    if (dom.viewerActions) dom.viewerActions.appendChild(btnDownload);

    // 3. Save / Bookmark button
    const itemKey = docMeta.chunk_id || docId;
    const isSaved = state.savedItems.some((s) => (s.chunk_id || s.doc_id) === itemKey);
    const btnSave = document.createElement("button");
    btnSave.type = "button";
    btnSave.className = `btn-action-icon ${isSaved ? "saved" : ""}`;
    btnSave.title = tr(isSaved ? "bookmark.remove" : "bookmark.add");
    btnSave.innerHTML = isSaved ? ICONS.starFilled : ICONS.starOutline;
    btnSave.addEventListener("click", () => {
      toggleSaveItem(docMeta);
      renderViewerContent();
    });
    if (dom.viewerActions) dom.viewerActions.appendChild(btnSave);

    if (!dom.viewerBody) return;
    dom.viewerBody.replaceChildren();

    const rawExcerpt = String(docMeta.chunk_text || docMeta.excerpt || "").trim();
    if (rawExcerpt) {
      const excerptCard = document.createElement("div");
      excerptCard.className = "cited-excerpt-banner";
      const exHead = document.createElement("div");
      exHead.className = "cited-excerpt-header";
      const exLabel = document.createElement("span");
      exLabel.className = "cited-excerpt-label";
      exLabel.textContent = tr("viewer.cited", { page: viewerPageLabel(page, docMeta.page_count) });
      exHead.appendChild(exLabel);
      const exText = document.createElement("p");
      exText.className = "cited-excerpt-text";
      exText.textContent = rawExcerpt.length > 360 ? `${rawExcerpt.slice(0, 357)}...` : rawExcerpt;
      excerptCard.appendChild(exHead);
      excerptCard.appendChild(exText);
      dom.viewerBody.appendChild(excerptCard);
    }

    if (fmt === "PDF") {
      const iframe = document.createElement("iframe");
      iframe.className = "pdf-iframe";
      iframe.src = `/api/document/${encodeURIComponent(docId)}/preview#page=${page}`;
      iframe.title = tr("viewer.pdfTitle", { title });
      dom.viewerBody.appendChild(iframe);
    } else if (fmt === "PNG" || fmt === "JPG" || fmt === "JPEG") {
      const container = document.createElement("div");
      container.className = "image-viewer-container";
      container.innerHTML = `
        <div class="image-preview-box">
          <img src="/api/document/${encodeURIComponent(docId)}/preview" alt="${escapeHtml(title)}" />
        </div>
      `;
      dom.viewerBody.appendChild(container);
    } else {
      const container = document.createElement("div");
      container.className = "doc-text-preview-container";
      container.innerHTML = `
        <div class="doc-download-card">
          <div class="doc-download-info">
            <h4>${escapeHtml(title)}</h4>
            <p>${escapeHtml(tr("viewer.docMeta", { fmt, dept: docMeta.department || docMeta.college || "UUM" }))}</p>
          </div>
          <div class="doc-download-actions">
            <button type="button" class="btn-fill-docx-primary" id="btnViewerCardFillDocx">
              ${ICONS.checklist}
              <span>${escapeHtml(tr("action.fillForm"))}</span>
            </button>
            <a href="/api/document/${encodeURIComponent(docId)}/download" class="btn-download-primary" download>
              ${ICONS.download}
              <span>${escapeHtml(tr("viewer.downloadFmt", { fmt }))}</span>
            </a>
          </div>
        </div>
        <div class="doc-sections-list">
          <div class="doc-section-card">
            <div class="doc-section-heading">${escapeHtml(tr("viewer.excerpt"))}</div>
            <div class="doc-section-body">${escapeHtml(docMeta.chunk_text || tr("viewer.loadingPreview"))}</div>
          </div>
        </div>
      `;
      dom.viewerBody.appendChild(container);
      const btnCardFill = container.querySelector("#btnViewerCardFillDocx");
      if (btnCardFill) {
        btnCardFill.addEventListener("click", () => openFormBuilder(docMeta));
      }

      if (!docMeta.chunk_text && docId) {
        fetch(`/api/doc/${encodeURIComponent(docId)}`)
          .then((res) => (res.ok ? res.json() : null))
          .then((data) => {
            if (!data || !data.sections || data.sections.length === 0) {
              const bodyElem = container.querySelector(".doc-section-body");
              if (bodyElem && !docMeta.chunk_text) bodyElem.textContent = tr("viewer.useDownload");
              return;
            }
            const sectionsList = container.querySelector(".doc-sections-list");
            if (sectionsList) {
              sectionsList.replaceChildren();
              data.sections.slice(0, 15).forEach((sec) => {
                const card = document.createElement("div");
                card.className = "doc-section-card";
                card.innerHTML = `
                  <div class="doc-section-heading">${escapeHtml(sec.heading || tr("viewer.page", { page: sec.page }))}</div>
                  <div class="doc-section-body">${escapeHtml(sec.text || "")}</div>
                `;
                sectionsList.appendChild(card);
              });
            }
          })
          .catch(() => {});
      }
    }
  }

  function resetViewerPlaceholder() {
    state.currentDocInViewer = null;
    state.activeCardIndex = null;
    paintViewerPlaceholder();
  }

  function paintViewerPlaceholder() {
    if (dom.viewerDocTitle) dom.viewerDocTitle.textContent = tr("viewer.noneTitle");
    if (dom.viewerDocSub) dom.viewerDocSub.textContent = tr("viewer.noneSub");
    if (dom.mobileInspectorCode) dom.mobileInspectorCode.textContent = tr("pane.sourcesInspector");
    if (dom.viewerActions) dom.viewerActions.replaceChildren();
    if (dom.viewerBody) {
      dom.viewerBody.innerHTML = `
        <div class="refs-empty-state">
          <div class="empty-icon-wrap">
            <svg class="icon-empty-svg" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
          </div>
          <h2>${escapeHtml(tr("viewer.emptyTitle"))}</h2>
          <p>${escapeHtml(tr("viewer.emptyBody"))}</p>
        </div>
      `;
    }
  }

  function switchRightTab(tabKey) {
    const tabs = [
      { key: "refs", btn: dom.tabBtnRefs, panel: dom.panelRefs },
      { key: "viewer", btn: dom.tabBtnViewer, panel: dom.panelViewer },
      { key: "builder", btn: dom.tabBtnBuilder, panel: dom.panelBuilder },
    ];
    for (const entry of tabs) {
      const isActive = entry.key === tabKey;
      if (entry.btn) {
        entry.btn.classList.toggle("active", isActive);
        entry.btn.setAttribute("aria-selected", isActive ? "true" : "false");
      }
      if (entry.panel) {
        entry.panel.classList.toggle("hidden", !isActive);
      }
    }
    if (tabKey === "viewer" && state.currentDocInViewer) {
      renderViewerContent();
    }
  }

  // ==================== Submission Checklist & Optional Official .docx Filler ====================
  function persistFormChecklists() {
    try {
      localStorage.setItem("uum_form_checklists", JSON.stringify(state.formChecklists));
    } catch (_) {}
  }

  // Private fields, pasted notes (they often hold the same IC/bank numbers) and the looked-up
  // Staff ID stay in this tab only; everything else may go to localStorage.
  // Keys of converted forms come from printed labels (f02_phone_no, f05_kad_pengenalan_passport_no), so match words, not exact names.
  function isGuestPrivateKey(key) {
    return /(^|_)(ic|nric|mykad|kp|kad_pengenalan|passport|pasport|phone|telefon|tel|hp|handphone|mobile|email|emel|e_mel|address|alamat|staff_id|matric|matrik|account|akaun)(_|$)/i.test(String(key || ""));
  }

  function splitGuestPrivateDraft(d) {
    const shared = {};
    const privateValues = {};
    const values = isPlainRecord(d && d.values) ? d.values : {};
    for (const k of Object.keys(values)) {
      if (isGuestPrivateKey(k)) privateValues[k] = values[k];
      else shared[k] = values[k];
    }
    return {
      shared,
      private: {
        values: privateValues,
        contextNote: String((d && d.contextNote) || ""),
        expertLeaderStaffId: String((d && d.expertLeaderStaffId) || ""),
        expertTrackStats: (d && d.expertTrackStats) || null,
      },
    };
  }

  function writeGuestDraftStores(drafts) {
    const wrapped = {};
    const privateMap = {};
    const now = Date.now();
    for (const docId of Object.keys(drafts || {})) {
      const d = drafts[docId];
      if (!isPlainRecord(d)) continue;
      const hasValues = isPlainRecord(d.values) && Object.keys(d.values).some((k) => String(d.values[k] || "").trim() !== "");
      const hasNote = Boolean(String(d.contextNote || "").trim());
      if (!hasValues && !hasNote) continue;
      const ts = Number.isFinite(Number(d.updatedAt)) ? Number(d.updatedAt) : now;
      d.updatedAt = ts;
      const split = splitGuestPrivateDraft(d);
      wrapped[docId] = {
        updatedAt: ts,
        data: {
          values: split.shared,
          contextNote: "",
          uploadedFileName: String(d.uploadedFileName || ""),
          includeOlderExpertRecords: Boolean(d.includeOlderExpertRecords),
          expertLeaderStaffId: "",
          expertLeaderName: String(d.expertLeaderName || ""),
          expertTrackStats: null,
          aiFilled: isPlainRecord(d.aiFilled) ? d.aiFilled : {},
          completion: Number(d.completion) || 0,
          carryDeclined: Boolean(d.carryDeclined),
        },
      };
      const p = split.private;
      if (Object.keys(p.values).length > 0 || p.contextNote || p.expertLeaderStaffId || p.expertTrackStats) {
        privateMap[docId] = p;
      }
    }
    try {
      localStorage.setItem(FORM_DRAFTS_KEY, JSON.stringify({ v: 1, drafts: wrapped }));
      sessionStorage.setItem(FORM_DRAFTS_PRIVATE_KEY, JSON.stringify(privateMap));
      return true;
    } catch (_) {
      return false;
    }
  }

  function persistFormDrafts() {
    if (state.authUser) {
      scheduleServerUserSync();
      renderSavedDraftsList();
      return;
    }
    const saved = writeGuestDraftStores(state.formDraftByDoc);
    setDraftSaveStatus(saved ? "draft.savedLocal" : "draft.saveFailed");
    renderSavedDraftsList();
    return saved;
  }

  function clearAllFormDrafts() {
    const draftsBefore = { ...(state.formDraftByDoc || {}) };
    if (Object.keys(draftsBefore).length === 0) {
      showToast(tr("drafts.noneToClear"));
      return;
    }
    state.formDraftByDoc = {};
    if (state.authUser) {
      scheduleServerUserSync();
    } else {
      try {
        localStorage.removeItem(FORM_DRAFTS_KEY);
        sessionStorage.removeItem(FORM_DRAFTS_PRIVATE_KEY);
      } catch (_) {}
    }
    renderSavedDraftsList();
    if (state.currentFormDoc && state.currentFormSchema) {
      renderFormBuilderSchema(state.currentFormSchema, state.currentFormDoc);
    }
    showUndoToast(tr("drafts.cleared"), () => {
      state.formDraftByDoc = draftsBefore;
      persistFormDrafts();
      renderSavedDraftsList();
      if (state.currentFormDoc && state.currentFormSchema) {
        renderFormBuilderSchema(state.currentFormSchema, state.currentFormDoc);
      }
    }, tr("drafts.allRestored"));
  }

  function persistLastSession() {
    if (state.authUser) return;
    const activeFormDoc = state.currentFormDoc
      ? {
          doc_id: state.currentFormDoc.doc_id || state.currentFormDoc.circular_id || state.currentFormDoc.id || "",
          title: state.currentFormDoc.title || state.currentFormDoc.code || "UUM Form",
          code: state.currentFormDoc.code || "",
          file_format: state.currentFormDoc.file_format || "PDF",
        }
      : null;
    const payload = {
      v: 1,
      activeView: state.activeView || "search",
      activeThreadId: state.activeThreadId || null,
      activeScope: state.activeScope || "All",
      filterActive: Boolean(state.filterActive),
      activeFormDoc: activeFormDoc && activeFormDoc.doc_id ? activeFormDoc : null,
    };
    try {
      localStorage.setItem(LAST_SESSION_KEY, JSON.stringify(payload));
    } catch (_) {}
  }

  // Grant package: each step is done, partly filled or not started, read from the saved drafts.
  function packageStepStatus(packageForms, drafts) {
    return (packageForms || []).map((form) => {
      const d = drafts && drafts[form.doc_id];
      const hasValues = Boolean(d && d.values && Object.values(d.values).some((v) => String(v || "").trim()));
      const percent = hasValues ? Math.max(0, Math.min(100, Number(d.completion) || 0)) : 0;
      const stepState = !hasValues ? "none" : percent >= 100 ? "done" : "partial";
      return { ...form, state: stepState, percent };
    });
  }

  // Copies mapped fields from earlier package forms into empty fields of this one. carry = { sourceDocId: { targetKey: sourceKey } }.
  function carryPackageValues(currentValues, carry, drafts) {
    const values = {};
    const sources = [];
    for (const sourceId of Object.keys(carry || {})) {
      const src = drafts && drafts[sourceId] && drafts[sourceId].values;
      if (!src) continue;
      for (const [targetKey, sourceKey] of Object.entries(carry[sourceId])) {
        const v = String(src[sourceKey] || "").trim();
        if (!v || String((currentValues && currentValues[targetKey]) || "").trim() || values[targetKey]) continue;
        values[targetKey] = v;
        if (!sources.includes(sourceId)) sources.push(sourceId);
      }
    }
    return { values, sources };
  }

  function nextPackageStep(packageForms) {
    const current = (packageForms || []).find((f) => f.current);
    if (!current) return null;
    return (packageForms || []).find((f) => f.step === current.step + 1) || null;
  }

  // Auto-Fill fills empty fields, or fields it filled itself that the user has not edited since.
  function mergeAutofillValues(currentValues, suggested, aiFilledKeys) {
    const applied = [];
    const kept = [];
    for (const key of Object.keys(suggested || {})) {
      const next = String(suggested[key] == null ? "" : suggested[key]).trim();
      if (!next) continue;
      const current = String((currentValues && currentValues[key]) || "").trim();
      if (current === next) continue;
      if (current && !(aiFilledKeys && aiFilledKeys[key])) {
        kept.push(key);
        continue;
      }
      applied.push(key);
    }
    return { applied, kept };
  }

  function getOrInitFormDraft(docId) {
    if (!state.formDraftByDoc[docId]) {
      state.formDraftByDoc[docId] = { values: {}, contextNote: "", updatedAt: Date.now() };
    }
    return state.formDraftByDoc[docId];
  }

  function getOrInitChecklistMap(docId) {
    if (!isPlainRecord(state.formChecklists[docId])) {
      state.formChecklists[docId] = {};
    }
    return state.formChecklists[docId];
  }

  function buildRecentChatContext() {
    const parts = [];
    if (state.lastQuery) {
      parts.push(state.lastQuery);
    }
    if (state.activeThreadId) {
      const activeThread = state.threads.find((t) => t.id === state.activeThreadId);
      if (activeThread && Array.isArray(activeThread.turns)) {
        const recent = activeThread.turns.slice(-3);
        for (const t of recent) {
          if (t && t.query && t.query !== state.lastQuery) {
            parts.push(t.query);
          }
        }
      }
    }
    return parts.join("\n").trim();
  }

  function parseDispositionFilename(headerVal, fallbackName) {
    if (!headerVal) return fallbackName;
    const utfMatch = headerVal.match(/filename\*=UTF-8''([^;]+)/i);
    if (utfMatch && utfMatch[1]) {
      try {
        return decodeURIComponent(utfMatch[1].trim());
      } catch (_) {}
    }
    const asciiMatch = headerVal.match(/filename="([^"]+)"/i);
    if (asciiMatch && asciiMatch[1]) {
      return asciiMatch[1].trim();
    }
    return fallbackName;
  }

  // "Ask about this section": a Q&A thread in the inspector's form tab, scoped to the open form and section.
  function openFormAskPanel(formInfo, section) {
    if (!dom.builderBody || !dom.rightPane) return;
    if (!state.formAsk || state.formAsk.docId !== formInfo.doc_id) {
      if (state.formAsk && state.formAsk.pending) state.formAsk.pending.cancel();
      state.formAsk = { docId: formInfo.doc_id, turns: [], pending: null };
    }
    state.formAsk.formInfo = formInfo;
    state.formAsk.section = section;
    if (dom.rightPane.classList.contains("collapsed")) state.inspectorOpener = document.activeElement;
    dom.rightPane.classList.remove("collapsed");
    switchRightTab("builder");
    renderFormAskPanel();
    const input = dom.builderBody.querySelector(".form-ask-input");
    if (input) input.focus();
  }

  function renderFormAskPanel() {
    const ask = state.formAsk;
    if (!ask || !dom.builderBody) return;
    const panel = document.createElement("div");
    panel.className = "form-ask-panel";

    const heading = document.createElement("h3");
    heading.textContent = tr("formAsk.title", { code: ask.formInfo.form_code || ask.docId });
    const scopeLine = document.createElement("p");
    scopeLine.className = "form-ask-scope";
    scopeLine.textContent = tr("formAsk.scope", { section: ask.section.title });
    panel.append(heading, scopeLine);

    const thread = document.createElement("div");
    thread.className = "form-ask-thread";
    thread.setAttribute("aria-live", "polite");
    for (const turn of ask.turns) {
      const q = document.createElement("p");
      q.className = "form-ask-question";
      q.textContent = turn.question;
      thread.appendChild(q);
      const a = document.createElement("div");
      a.className = "form-ask-answer prose";
      if (turn.data) {
        const sources = Array.isArray(turn.data.sources) ? turn.data.sources : [];
        a.innerHTML = renderLLMUUMMarkdown(turn.data.answer || "", sources, turn.data.language);
        a.querySelectorAll(".cite-pill").forEach((pill) => {
          pill.addEventListener("click", () => {
            const idx = parseInt(pill.dataset.srcIdx, 10);
            if (sources[idx]) openDocumentInInspector({ ...sources[idx], page_number: parseInt(pill.dataset.page, 10) || 1 }, null, true, true);
          });
        });
      } else {
        a.textContent = turn.error;
        a.classList.add("is-error");
      }
      thread.appendChild(a);
    }
    if (ask.pending) {
      const waiting = document.createElement("p");
      waiting.className = "form-ask-waiting";
      waiting.innerHTML = `<span class="spinner-inline"></span> ${escapeHtml(tr("formAsk.checking"))}`;
      thread.appendChild(waiting);
    }
    panel.appendChild(thread);

    const form = document.createElement("form");
    form.className = "form-ask-composer";
    const input = document.createElement("textarea");
    input.className = "form-ask-input";
    input.rows = 2;
    input.placeholder = tr("formAsk.placeholder");
    input.setAttribute("aria-label", tr("formAsk.placeholder"));
    input.disabled = Boolean(ask.pending);
    const submitBtn = document.createElement("button");
    submitBtn.type = ask.pending ? "button" : "submit";
    submitBtn.className = "btn-export-docx";
    submitBtn.textContent = ask.pending ? tr("formAsk.cancel") : tr("formAsk.send");
    if (ask.pending) submitBtn.addEventListener("click", () => ask.pending && ask.pending.cancel());
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        form.requestSubmit();
      }
    });
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      sendFormAskQuestion(input.value);
    });
    form.append(input, submitBtn);
    panel.appendChild(form);

    dom.builderBody.replaceChildren(panel);
    thread.scrollTop = thread.scrollHeight;
  }

  function sendFormAskQuestion(rawQuestion) {
    const ask = state.formAsk;
    const question = String(rawQuestion || "").trim();
    if (!ask || ask.pending || !question || !window.UUMTurnRequest) return;
    const last = ask.turns.filter((t) => t.data).slice(-1)[0];
    const turn = window.UUMTurnRequest.startTurn(
      {
        query: question,
        scope: "All",
        filterActive: true,
        previousQuery: last ? last.question : "",
        previousAnswer: last ? String(last.data.answer || "").slice(0, 600) : "",
        threadId: `form:${ask.docId}`,
        formContext: {
          doc_id: ask.docId,
          form_code: ask.formInfo.form_code,
          form_title: ask.formInfo.title,
          section_title: ask.section.title,
          field_labels: ask.section.labels.slice(0, 20),
        },
      },
      { fetchImpl: window.fetch.bind(window) },
    );
    ask.pending = turn;
    renderFormAskPanel();
    turn.promise.then((result) => {
      if (state.formAsk !== ask) return;
      ask.pending = null;
      if (result.status === "ok") {
        ask.turns.push({ question, data: result.data });
      } else if (result.status !== "cancelled") {
        ask.turns.push({ question, error: tr(result.status === "timeout" ? "formAsk.timeout" : "formAsk.failed") });
      }
      if (state.activeView === "form") {
        renderFormAskPanel();
        const input = dom.builderBody && dom.builderBody.querySelector(".form-ask-input");
        if (input) input.focus();
      }
    });
  }

  function renderBuilderSideShortcut(docMeta) {
    if (!dom.builderBody) return;
    dom.builderBody.replaceChildren();
    const card = document.createElement("div");
    card.className = "builder-panel-shortcut";

    const title = document.createElement("h3");
    title.textContent =
      (docMeta && (docMeta.title || docMeta.code || docMeta.circular_ref_no)) || tr("builder.title");
    card.appendChild(title);

    const desc = document.createElement("p");
    desc.textContent =
      tr("builder.desc");
    card.appendChild(desc);

    if (docMeta && (docMeta.doc_id || docMeta.circular_id || docMeta.id)) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-export-docx";
      btn.textContent = tr("action.fillForm");
      btn.addEventListener("click", () => openFormBuilder(docMeta));
      card.appendChild(btn);
    }
    dom.builderBody.appendChild(card);
  }

  function prefersReducedMotion() {
    return Boolean(window.matchMedia) && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  // JS "smooth" overrides CSS scroll-behavior, so honour reduced motion here.
  function scrollBehavior() {
    return prefersReducedMotion() ? "auto" : "smooth";
  }

  function runDirectionalViewTransition(direction, updateDOM, targetEl) {
    const prefersReduced = prefersReducedMotion();
    if (prefersReduced) {
      updateDOM();
      return;
    }

    if (document.startViewTransition) {
      try {
        document.startViewTransition({
          update: updateDOM,
          types: [direction],
        });
        return;
      } catch (_) {
        // Older View Transitions implementations without object/types support fall back below
      }
    }

    updateDOM();
    if (!targetEl) return;
    const animClass = direction === "backward" ? "view-slide-in-left" : "view-slide-in-right";
    targetEl.classList.remove("view-slide-in-right", "view-slide-in-left");
    void targetEl.offsetWidth;
    targetEl.classList.add(animClass);
    const cleanup = () => {
      targetEl.classList.remove("view-slide-in-right", "view-slide-in-left");
    };
    targetEl.addEventListener("animationend", cleanup, { once: true });
  }

  function closeFormWorkspace(opts = {}) {
    const fromPopstate = Boolean(opts && opts.fromPopstate);
    if (!fromPopstate && new URLSearchParams(window.location.search).has("form")) {
      if (window.history.state && window.history.state.view === "form") {
        window.history.back();
        return;
      }
      try {
        window.history.replaceState(null, "", "/");
      } catch (_) {}
    }

    const doSwitch = () => {
      switchView("search");
      if (state.activeThreadId && dom.turnsContainer && dom.turnsContainer.children.length === 0) {
        const found = state.threads.find((t) => t.id === state.activeThreadId);
        if (found) restoreSavedThread(found);
      }
    };

    if (state.activeView === "form" && opts.animate !== false) {
      runDirectionalViewTransition("backward", doSwitch, dom.viewSearch);
    } else {
      doSwitch();
    }

    if (dom.queryInput) {
      dom.queryInput.focus();
    }
  }

  // Rebuilds the Form Studio chrome in the new language. Typed values live in the draft, so they survive;
  // scroll position and which sections are open are put back.
  function relocalizeFormStudio() {
    const doc = state.currentFormDoc;
    const schema = state.currentFormSchema;
    if (state.activeView !== "form" || !doc || !schema || schema.doc_id !== doc.doc_id) return;
    const scroller = dom.formStudioBody && dom.formStudioBody.closest(".form-studio-container");
    const scrollTop = scroller ? scroller.scrollTop : 0;
    const openStates = Array.from(dom.formStudioBody.querySelectorAll("details")).map((d) => d.open);
    renderFormBuilderSchema(state.currentFormSchema, state.currentFormDoc);
    dom.formStudioBody.querySelectorAll("details").forEach((d, i) => {
      if (i < openStates.length) d.open = openStates[i];
    });
    if (scroller) scroller.scrollTop = scrollTop;
    if (dom.formStudioSaveStatus && dom.formStudioSaveStatus.dataset.statusKey) {
      dom.formStudioSaveStatus.textContent = tr(dom.formStudioSaveStatus.dataset.statusKey, { time: dom.formStudioSaveStatus.dataset.statusTime });
    }
  }

  function openFormByDocId(rawDocId, opts = {}) {
    const cleanId = String(rawDocId || "").trim();
    if (!cleanId || cleanId.length > 120) {
      switchView("search");
      try {
        window.history.replaceState(null, "", "/");
      } catch (_) {}
      showToast(tr("studio.notFound"));
      return Promise.resolve(false);
    }
    return fetch(`/api/doc/${encodeURIComponent(cleanId)}`)
      .then((res) => (res.ok ? res.json() : null))
      .then((preview) => {
        if (preview && preview.meta && preview.meta.doc_id) {
          openFormBuilder(preview.meta, opts);
          return true;
        }
        switchView("search");
        try {
          window.history.replaceState(null, "", "/");
        } catch (_) {}
        showToast(tr("studio.notFoundOpen"));
        return false;
      })
      .catch(() => {
        switchView("search");
        showToast(tr("studio.loadFailedToast"));
        return false;
      });
  }

  function openFormBuilder(docMeta, opts = {}) {
    if (!docMeta) return;
    const docId = docMeta.doc_id || docMeta.circular_id || docMeta.id;
    if (!docId) return;

    const wasAlreadyForm = state.activeView === "form";
    state.currentFormDoc = docMeta;

    if (!opts.fromPopstate && !opts.skipPushState) {
      const currentParam = new URLSearchParams(window.location.search).get("form");
      if (currentParam !== docId) {
        try {
          window.history.pushState({ view: "form", docId }, "", `/?form=${encodeURIComponent(docId)}`);
        } catch (_) {}
      }
    }

    const fallbackTitle = docMeta.title || docMeta.code || docMeta.circular_ref_no || tr("studio.formFallback");
    const enterFormDOM = () => {
      if (dom.rightPane) {
        dom.rightPane.classList.add("collapsed");
      }
      switchView("form");
      renderBuilderSideShortcut(docMeta);
      if (dom.formStudioTitle) dom.formStudioTitle.textContent = fallbackTitle;
      if (dom.formStudioSub) dom.formStudioSub.textContent = tr("studio.loadingSub");
      if (dom.builderDocTitle) dom.builderDocTitle.textContent = fallbackTitle;
      if (dom.builderDocSub) dom.builderDocSub.textContent = tr("builder.sub");
      if (dom.btnFormStudioNewTab) {
        dom.btnFormStudioNewTab.href = `/?form=${encodeURIComponent(docId)}`;
      }
      if (dom.btnFormStudioDownload) {
        dom.btnFormStudioDownload.href = `/api/document/${encodeURIComponent(docId)}/download`;
      }
      if (dom.btnFormStudioDownloadFilled) {
        dom.btnFormStudioDownloadFilled.classList.add("hidden");
        dom.btnFormStudioDownloadFilled.onclick = null;
      }
      if (dom.btnFormStudioSave) dom.btnFormStudioSave.classList.add("hidden");
      if (dom.formStudioSaveStatus) {
        dom.formStudioSaveStatus.textContent = "";
        delete dom.formStudioSaveStatus.dataset.statusKey;
      }
      if (dom.btnFormStudioOriginal) {
        dom.btnFormStudioOriginal.onclick = () => {
          openDocumentInInspector(docMeta, null, true, true);
        };
      }
      if (dom.formStudioBody) {
        dom.formStudioBody.innerHTML = `
          <div class="refs-empty-state">
            <span class="spinner-inline"></span>
            <p style="margin-top:10px;">${escapeHtml(tr("studio.loading", { title: fallbackTitle }))}</p>
          </div>
        `;
      }
    };

    if (!wasAlreadyForm && opts.animate !== false) {
      runDirectionalViewTransition("forward", enterFormDOM, dom.viewFormStudio);
    } else {
      enterFormDOM();
    }

    if (dom.formStudioTitle) {
      dom.formStudioTitle.focus();
    }

    fetch(`/api/form-template/${encodeURIComponent(docId)}`)
      .then((res) => {
        if (!res.ok) throw new Error("Failed to load form checklist");
        return res.json();
      })
      .then((schema) => {
        state.currentFormSchema = schema;
        renderFormBuilderSchema(schema, docMeta);
      })
      .catch(() => {
        if (dom.formStudioBody) {
          dom.formStudioBody.innerHTML = `
            <div class="refs-empty-state">
              <h3>${escapeHtml(tr("studio.loadFailedTitle"))}</h3>
              <p>${escapeHtml(tr("studio.loadFailedBody"))}</p>
            </div>
          `;
        }
      });
  }

  const PLACEHOLDER_VALUE_RE = /(?:\b(?:xxx+|tbd|todo|fixme|lorem\s+ipsum)\b|\[\s*(?:insert|fill|tbd|todo|xxx+|enter|replace)[^\]]*\]|(?:^|[^A-Za-z0-9_])(?:\.{5,}|_{4,})(?:$|[^A-Za-z0-9_]))/i;
  const GRANT_VOTE_KEYS = ["vote_11000", "vote_21000", "vote_23000", "vote_24000", "vote_27000", "vote_28000", "vote_29000", "vote_35000", "vote_42000"];

  function extractVoteSubtotalJs(rawText) {
    const raw = String(rawText || "").trim();
    if (!raw) return null;
    const cleaned = raw.replace(/\b(?:vote|vot)\s*\d{5}\b/gi, "").trim();
    if (!cleaned) return null;
    const rmRe = /(?:RM|MYR)\s*([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)/gi;
    const numRe = /\b([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)\b/g;
    const parseTok = (tok) => {
      const val = Number(String(tok || "").replace(/,/g, "").trim());
      return Number.isFinite(val) && val >= 0 ? val : null;
    };
    const lastMatch = (str, re) => {
      let m = null;
      let last = "";
      re.lastIndex = 0;
      while ((m = re.exec(str)) !== null) {
        last = m[1];
      }
      return last ? parseTok(last) : null;
    };
    const eqIdx = cleaned.lastIndexOf("=");
    if (eqIdx !== -1) {
      const rhs = cleaned.slice(eqIdx + 1).trim();
      const rmVal = lastMatch(rhs, rmRe);
      if (rmVal !== null) return rmVal;
      const plainRhs = lastMatch(rhs, numRe);
      if (plainRhs !== null) return plainRhs;
    }
    const rmVal = lastMatch(cleaned, rmRe);
    if (rmVal !== null) return rmVal;
    return lastMatch(cleaned, numRe);
  }

  // Why a vote entry is not a usable breakdown: "" when fine, else a message key + vars.
  // Each "=" line needs a description on the left; "(a + b) x c / d - e = RM n" must work out to n.
  function voteBreakdownIssue(rawText) {
    const lines = String(rawText || "").split(/\r?\n/).filter((ln) => ln.includes("="));
    if (lines.length === 0) return { key: "budget.voteNoCalc" };
    for (const line of lines) {
      const eq = line.lastIndexOf("=");
      const lhs = line
        .slice(0, eq)
        .replace(/\b(?:vote|vot)\s*\d{5}\b/gi, "")
        .replace(/\([^()0-9]*\)/g, " "); // "(Dell)" is a note, not maths
      const stated = extractVoteSubtotalJs(line.slice(eq + 1));
      if (!/[A-Za-z0-9]/.test(lhs) || stated === null) return { key: "budget.voteNoCalc" };
      const result = evaluateVoteExpression(lhs);
      if (result === undefined) continue; // plain description, nothing to check
      if (result === null) return { key: "budget.voteNoCalc" };
      if (Math.abs(result - stated) >= 0.005) return { key: "budget.voteWrongCalc", product: result, stated };
    }
    return "";
  }

  // Works out the left side of a vote line. undefined: no maths in it; null: maths that can't be read.
  // "-" and "/" count only when spaced before and followed by an amount or "(", so "KL - Penang",
  // "RM 1,500/month" and "12/2025" stay text. Each operand uses the first number in its words.
  function evaluateVoteExpression(text) {
    const OP_RE = /(\(|\)|\+|\s[-−]\s*(?=RM\b|\d|\()|\s[x×*]\s|\s?[×*÷]\s?|\s\/\s*(?=RM\b|\d|\())/gi;
    const raw = text.split(OP_RE).filter((piece) => piece !== undefined && piece.trim() !== "");
    const tokens = [];
    for (let i = 0; i < raw.length; i += 1) {
      const piece = raw[i].trim();
      if (piece === "(" || piece === ")") {
        tokens.push({ kind: piece });
      } else if (/^[+\-−x×*÷/]$/i.test(piece)) {
        tokens.push({ kind: "op", op: piece });
      } else {
        const m = /([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?)/.exec(piece);
        const prev = tokens[tokens.length - 1];
        const next = (raw[i + 1] || "").trim();
        // Words with no amount right before "(" or after ")" just label the bracket.
        if (!m && (next === "(" || (prev && prev.kind === ")"))) continue;
        tokens.push(m ? { kind: "num", value: Number(m[1].replace(/,/g, "")) } : { kind: "text" });
      }
    }
    if (!tokens.some((t) => t.kind === "op")) return undefined;
    let pos = 0;
    const isOp = (re) => Boolean(tokens[pos]) && tokens[pos].kind === "op" && re.test(tokens[pos].op);
    const factor = () => {
      const tok = tokens[pos];
      pos += 1;
      if (tok && tok.kind === "(") {
        const v = expr();
        if (!tokens[pos] || tokens[pos].kind !== ")") return null;
        pos += 1;
        return v;
      }
      return tok && tok.kind === "num" ? tok.value : null;
    };
    const term = () => {
      let v = factor();
      while (v !== null && isOp(/^[x×*÷/]$/i)) {
        const divide = /[÷/]/.test(tokens[pos].op);
        pos += 1;
        const rhs = factor();
        v = rhs === null || (divide && rhs === 0) ? null : divide ? v / rhs : v * rhs;
      }
      return v;
    };
    const expr = () => {
      let v = term();
      while (v !== null && isOp(/^[+\-−]$/)) {
        const minus = tokens[pos].op !== "+";
        pos += 1;
        const rhs = term();
        v = rhs === null ? null : minus ? v - rhs : v + rhs;
      }
      return v;
    };
    const value = expr();
    return pos === tokens.length ? value : null;
  }

  function findPlaceholderMatch(rawVal) {
    const cleaned = String(rawVal || "").trim();
    if (!cleaned) return "";
    const match = PLACEHOLDER_VALUE_RE.exec(cleaned);
    return match ? match[0].trim() : "";
  }

  function isFormFieldRequired(field, values) {
    if (field && field.required) return true;
    const cond = field && field.required_if;
    if (!isPlainRecord(cond) || !cond.key) return false;
    const depVal = String((values && values[cond.key]) || "").trim();
    if (Array.isArray(cond.in)) {
      return cond.in.map((x) => String(x).trim()).includes(depVal);
    }
    if (Array.isArray(cond.not_in)) {
      return !cond.not_in.map((x) => String(x).trim()).includes(depVal);
    }
    return false;
  }

  function isConditionalFieldVisible(field, values) {
    if (!isPlainRecord(field && field.required_if)) return true;
    return isFormFieldRequired(field, values);
  }

  function computeProgress(formState, schema, docId = "") {
    const vals = isPlainRecord(formState) ? formState : {};
    const sections = Array.isArray(schema && schema.sections) ? schema.sections : [];
    const resolvedDocId = String(docId || (schema && schema.doc_id) || "").trim().toUpperCase();
    const isGrant = resolvedDocId === "FORM-RMC-073";
    const budgetCfg = isPlainRecord(schema && schema.budget_ceiling) ? schema.budget_ceiling : null;
    const fmtRm = (n) => n.toLocaleString("en-MY", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

    const voteSubtotals = {};
    let voteSum = 0;
    let filledVoteCount = 0;
    if (isGrant) {
      for (const vk of GRANT_VOTE_KEYS) {
        const rawV = String(vals[vk] || "").trim();
        if (!rawV) continue;
        const sub = extractVoteSubtotalJs(rawV);
        if (sub !== null && sub > 0) {
          voteSubtotals[vk] = sub;
          voteSum += sub;
          filledVoteCount += 1;
        }
      }
    }

    let requiredTotal = 0;
    let requiredFilled = 0;
    let optionalTotal = 0;
    let optionalFilled = 0;
    let totalFields = 0;
    let totalFilled = 0;
    const missingRequired = [];
    const placeholderWarnings = [];
    const warningByKey = {};
    const requiredByKey = {};
    const visibleByKey = {};
    const sectionsSummary = [];

    sections.forEach((sec, secIdx) => {
      const secTitle = String(sec.title || `${tr("studio.sectionFallback")} ${secIdx + 1}`);
      const fields = Array.isArray(sec.fields) ? sec.fields : [];
      let secReqTotal = 0;
      let secReqFilled = 0;
      let secOptTotal = 0;
      let secOptFilled = 0;
      let secFilled = 0;
      let secTotal = 0;
      let secWarnings = 0;
      let firstIssueKey = "";
      const secFieldKeys = [];

      const condGroupsSeen = {};
      const condGroupMatched = {};
      for (const fld of fields) {
        const key = String((fld && fld.key) || "");
        if (!key) continue;
        secFieldKeys.push(key);
        const grp = fld && fld.conditional_group;
        if (isPlainRecord(grp) && grp.id) {
          const gid = String(grp.id);
          if (!condGroupsSeen[gid]) condGroupsSeen[gid] = grp;
          if (isConditionalFieldVisible(fld, vals)) {
            condGroupMatched[gid] = true;
          }
        }
      }

      for (const fld of fields) {
        const key = String((fld && fld.key) || "");
        if (!key) continue;
        const isVisible = isConditionalFieldVisible(fld, vals);
        visibleByKey[key] = isVisible;
        // Signatures are uploaded images kept outside draft.values, so they never count as typed fields.
        if (!isVisible || fld.signature) {
          requiredByKey[key] = false;
          continue;
        }

        const label = String(fld.label || key);
        let val = String(vals[key] || "").trim();
        // Section F single source of truth: requested_budget is strictly derived from vot lines.
        if (isGrant && key === "requested_budget") {
          val = filledVoteCount > 0 && voteSum > 0 ? `RM ${fmtRm(voteSum)}` : "";
        }

        const isReq = isFormFieldRequired(fld, vals);
        const matched = val ? findPlaceholderMatch(val) : "";
        let message = matched ? tr("form.placeholderWarn", { text: matched }) : "";

        if (!message && isGrant && GRANT_VOTE_KEYS.includes(key) && val) {
          const issue = voteBreakdownIssue(val);
          if (issue) {
            message = tr(issue.key, { product: fmtRm(issue.product || 0), stated: fmtRm(issue.stated || 0) });
          } else if (budgetCfg && isPlainRecord(budgetCfg.vot_caps) && voteSum > 0) {
            const votCode = key.replace(/^vote_/, "");
            const capInfo = budgetCfg.vot_caps[votCode];
            const sub = voteSubtotals[key] || 0;
            if (isPlainRecord(capInfo) && sub > 0) {
              const maxRatio = Number(capInfo.ratio || 0);
              if (maxRatio > 0 && sub / voteSum > maxRatio + 1e-9) {
                message = tr("budget.votCapExceeded", {
                  vot: votCode,
                  pct: Math.round((sub / voteSum) * 100),
                  cap: Math.round(maxRatio * 100),
                  source: String(capInfo.source_code || "CIRC-RMC-165"),
                  section: String(capInfo.section || ""),
                  page: String(capInfo.page || 3),
                });
              }
            }
          }
        }

        if (!message && isGrant && key === "requested_budget" && budgetCfg && voteSum > 0) {
          const minRm = budgetCfg.min_rm;
          if (minRm != null && voteSum < Number(minRm)) {
            const mref = isPlainRecord(budgetCfg.min_ref) ? budgetCfg.min_ref : {};
            message = tr("budget.belowMin", {
              total: fmtRm(voteSum),
              min: fmtRm(Number(minRm)),
              source: String(mref.source_code || "CIRC-RMC-165"),
              section: String(mref.section || "§5.1"),
              page: String(mref.page || 3),
            });
          }
        }

        requiredByKey[key] = isReq;
        totalFields += 1;
        secTotal += 1;
        if (val) {
          totalFilled += 1;
          secFilled += 1;
        }
        if (message) {
          secWarnings += 1;
          warningByKey[key] = message;
          placeholderWarnings.push({
            key,
            label,
            sectionIndex: secIdx,
            sectionTitle: secTitle,
            message,
          });
          if (!firstIssueKey) firstIssueKey = key;
        }
        if (isReq) {
          requiredTotal += 1;
          secReqTotal += 1;
          const secFHasVotWarning = isGrant && key === "requested_budget" && secWarnings > 0;
          if (val && !message && !secFHasVotWarning) {
            requiredFilled += 1;
            secReqFilled += 1;
          } else if (!val) {
            missingRequired.push({
              key: isGrant && key === "requested_budget" ? "vote_11000" : key,
              label: isGrant && key === "requested_budget" ? tr("studio.budgetMissing") : label,
              sectionIndex: secIdx,
              sectionTitle: secTitle,
            });
            if (!firstIssueKey) firstIssueKey = isGrant && key === "requested_budget" ? "vote_11000" : key;
          }
        } else {
          optionalTotal += 1;
          secOptTotal += 1;
          if (val) {
            optionalFilled += 1;
            secOptFilled += 1;
          }
        }
      }

      // Unmatched conditional_group still reserves 1 required slot so denominator never shifts.
      for (const gid of Object.keys(condGroupsSeen)) {
        if (!condGroupMatched[gid]) {
          const grp = condGroupsSeen[gid];
          const jumpKey = String(grp.jump_key || "");
          requiredTotal += 1;
          secReqTotal += 1;
          missingRequired.push({
            key: jumpKey,
            label: String(grp.label || gid),
            sectionIndex: secIdx,
            sectionTitle: secTitle,
          });
          if (!firstIssueKey && jumpKey) firstIssueKey = jumpKey;
        }
      }

      const optionalLeft = Math.max(0, secOptTotal - secOptFilled);
      const isComplete =
        secReqTotal > 0
          ? secReqFilled === secReqTotal && secWarnings === 0
          : secOptFilled > 0 && secWarnings === 0;
      const status = isComplete ? "complete" : secFilled > 0 || secWarnings > 0 ? "in_progress" : "empty";

      sectionsSummary.push({
        index: secIdx,
        title: secTitle,
        status,
        isComplete,
        requiredFilled: secReqFilled,
        requiredTotal: secReqTotal,
        reqFilled: secReqFilled,
        reqTotal: secReqTotal,
        optionalFilled: secOptFilled,
        optionalTotal: secOptTotal,
        optionalLeft,
        filled: secFilled,
        total: secTotal,
        warningCount: secWarnings,
        firstIssueKey,
        fieldKeys: secFieldKeys,
      });
    });

    let sumReqFilled = 0;
    let sumReqTotal = 0;
    for (const s of sectionsSummary) {
      sumReqFilled += s.requiredFilled;
      sumReqTotal += s.requiredTotal;
    }
    if (sumReqFilled !== requiredFilled || sumReqTotal !== requiredTotal) {
      const msg = `computeProgress invariant failed: overall ${requiredFilled}/${requiredTotal} != rows ${sumReqFilled}/${sumReqTotal}`;
      if (typeof console !== "undefined" && console.assert) console.assert(false, msg);
      const isDevHost =
        typeof window === "undefined" ||
        (window.location && (window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1"));
      if (isDevHost) throw new Error(msg);
    }

    const completionPct =
      requiredTotal > 0
        ? Math.round((requiredFilled / requiredTotal) * 100)
        : totalFields > 0
          ? Math.round((totalFilled / totalFields) * 100)
          : 100;

    const ready = missingRequired.length === 0 && placeholderWarnings.length === 0;
    return {
      ready,
      // A form with no required fields is downloadable at once, but only complete when every field is filled.
      complete: ready && (requiredTotal > 0 || totalFilled === totalFields),
      completionPct,
      requiredFilled,
      requiredTotal,
      optionalFilled,
      optionalTotal,
      totalFilled,
      totalFields,
      voteSum,
      filledVoteCount,
      missingRequired,
      placeholderWarnings,
      warningByKey,
      requiredByKey,
      visibleByKey,
      sections: sectionsSummary,
    };
  }

  function computeSupportingChecklist(progress, schema, checkedMap) {
    const checklist = Array.isArray(schema && schema.checklist) ? schema.checklist : [];
    const metaList = Array.isArray(schema && schema.checklist_meta) ? schema.checklist_meta : [];
    const checkedStore = isPlainRecord(checkedMap) ? checkedMap : {};
    const sections = Array.isArray(progress && progress.sections) ? progress.sections : [];

    const findSectionByKey = (fieldKey) =>
      sections.find((s) => Array.isArray(s.fieldKeys) && s.fieldKeys.includes(fieldKey)) || null;

    const secD = findSectionByKey("grant_track_rows");
    const secE = findSectionByKey("proposal_flowchart");
    const secF = findSectionByKey("requested_budget");

    const items = [];
    for (let idx = 0; idx < checklist.length; idx += 1) {
      const text = String(checklist[idx] || "");
      const meta = metaList.find((m) => isPlainRecord(m) && m.index === idx) || null;
      const mode = meta && meta.mode === "computed" ? "computed" : "manual";
      const rule = meta && meta.rule ? String(meta.rule) : "";
      const afterDownload = Boolean(meta && meta.after_download);
      const tag = afterDownload ? tr("form.afterDownloadTag") : meta && meta.tag ? String(meta.tag) : "";

      let checked = false;
      let jumpSectionIndex = 0;
      let jumpKey = "";

      if (mode === "computed") {
        if (rule === "sections_a_to_g") {
          checked =
            Boolean(progress) &&
            progress.requiredTotal > 0 &&
            progress.requiredFilled === progress.requiredTotal &&
            progress.placeholderWarnings.length === 0;
          const firstIssue =
            (progress && (progress.placeholderWarnings[0] || progress.missingRequired[0])) || null;
          if (firstIssue) {
            jumpSectionIndex = firstIssue.sectionIndex;
            jumpKey = firstIssue.key || "";
          }
        } else if (rule === "appendix_a") {
          checked = Boolean(secE && secE.isComplete);
          jumpSectionIndex = secE ? secE.index : 0;
          jumpKey = (secE && secE.firstIssueKey) || "proposal_flowchart";
        } else if (rule === "budget_rules") {
          checked = Boolean(secF && secF.isComplete);
          jumpSectionIndex = secF ? secF.index : 0;
          jumpKey = (secF && secF.firstIssueKey) || "vote_11000";
        } else if (rule === "section_d") {
          checked = Boolean(secD && secD.isComplete);
          jumpSectionIndex = secD ? secD.index : 0;
          jumpKey = (secD && secD.firstIssueKey) || "grant_track_rows";
        } else if (rule === "section") {
          const sec = sections.find((s) => s.title === String(meta.section_title || "")) || null;
          checked = Boolean(sec && sec.total > 0 && sec.filled === sec.total && sec.warningCount === 0);
          jumpSectionIndex = sec ? sec.index : 0;
          jumpKey = (sec && sec.firstIssueKey) || "";
        }
      } else {
        checked = Boolean(checkedStore[text]);
      }
      // Attachments only count for paper documents; computed items always follow the form state.
      const stored = checkedStore[text];
      const attachment = mode === "manual" && !afterDownload && isPlainRecord(stored) ? stored : null;

      items.push({
        index: idx,
        text,
        checked,
        mode,
        rule,
        afterDownload,
        tag,
        blocking: mode === "computed" && !afterDownload,
        attachment,
        jumpSectionIndex,
        jumpKey,
      });
    }

    let readyCount = 0;
    for (const it of items) {
      if (it.checked) readyCount += 1;
    }
    return {
      items,
      readyCount,
      totalCount: items.length,
    };
  }

  // '/' focuses the composer; Escape closes the mobile drawer, the inspector sheet or the Form Workspace.
  function handleGlobalKeydown(e) {
    // An open modal dialog owns Escape; closing the page behind it would lose the dialog's context.
    if (e.key === "Escape" && document.querySelector('[aria-modal="true"]')) return;
    if (e.key === "Escape" && dom.sidebar && dom.sidebar.classList.contains("mobile-open")) {
      e.preventDefault();
      closeMobileSidebar(true);
      return;
    }
    if (e.key === "Escape" && !isDesktopViewport() && dom.rightPane && !dom.rightPane.classList.contains("collapsed")) {
      e.preventDefault();
      closeInspectorPane();
      return;
    }
    if (e.key === "Escape" && state.activeView === "form") {
      const tag = (e.target && e.target.tagName) || "";
      if (tag !== "INPUT" && tag !== "TEXTAREA" && tag !== "SELECT") {
        e.preventDefault();
        closeFormWorkspace();
        return;
      }
    }
    if (e.key === "s" && (e.ctrlKey || e.metaKey) && state.activeView === "form" && dom.btnFormStudioSave && !dom.btnFormStudioSave.classList.contains("hidden")) {
      e.preventDefault();
      saveFormDraftNow();
      return;
    }
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
    const tag = (e.target && e.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    if (state.activeView !== "search") switchView("search");
    if (dom.queryInput) {
      e.preventDefault();
      dom.queryInput.focus();
    }
  }

  function buildInlineMissingNotice(report, checklistState, opts) {
    const notice = document.createElement("section");
    notice.id = "builderMissingNotice";
    notice.className = "builder-missing-notice";
    notice.setAttribute("role", "region");
    notice.setAttribute("aria-label", tr("form.missingNoticeTitle"));
    notice.tabIndex = -1;

    const issues = [];
    for (const w of report.placeholderWarnings || []) {
      issues.push({
        key: w.key,
        sectionIndex: w.sectionIndex,
        label: w.label,
        meta: `${w.sectionTitle} · ${w.message}`,
        isWarning: true,
      });
    }
    for (const m of report.missingRequired || []) {
      issues.push({
        key: m.key,
        sectionIndex: m.sectionIndex,
        label: m.label,
        meta: tr("studio.requiredMeta", { section: m.sectionTitle }),
        isWarning: false,
      });
    }
    const checkItems = (checklistState && checklistState.items) || [];
    for (const ci of checkItems) {
      if (ci.blocking && !ci.checked && ci.rule !== "sections_a_to_g") {
        const alreadyListed = issues.some((it) => it.sectionIndex === ci.jumpSectionIndex);
        if (!alreadyListed) {
          issues.push({
            key: ci.jumpKey,
            sectionIndex: ci.jumpSectionIndex,
            label: ci.text,
            meta: tr("studio.supportingDocs"),
            isWarning: false,
          });
        }
      }
    }

    const head = document.createElement("div");
    head.className = "missing-notice-head";
    const titleWrap = document.createElement("div");
    const h3 = document.createElement("h3");
    h3.className = "missing-notice-title";
    h3.textContent = tr("form.missingNoticeTitle");
    const sub = document.createElement("p");
    sub.className = "missing-notice-sub";
    sub.textContent = tr("form.missingNoticeSub", { n: issues.length });
    titleWrap.append(h3, sub);

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "missing-notice-close";
    closeBtn.setAttribute("aria-label", tr("studio.dismissNotice"));
    closeBtn.textContent = "×";
    closeBtn.addEventListener("click", () => {
      if (opts && opts.onDismiss) opts.onDismiss();
    });
    head.append(titleWrap, closeBtn);
    notice.appendChild(head);

    const list = document.createElement("div");
    list.className = "missing-notice-list";
    for (const item of issues) {
      const rowBtn = document.createElement("button");
      rowBtn.type = "button";
      rowBtn.className = `missing-notice-row${item.isWarning ? " is-warning" : ""}`;
      const info = document.createElement("div");
      info.className = "missing-notice-info";
      const lbl = document.createElement("div");
      lbl.className = "missing-notice-label";
      lbl.textContent = item.label;
      const meta = document.createElement("div");
      meta.className = "missing-notice-meta";
      meta.textContent = item.meta;
      info.append(lbl, meta);
      const jump = document.createElement("span");
      jump.className = "missing-notice-jump";
      jump.textContent = tr("studio.jump");
      rowBtn.append(info, jump);
      rowBtn.addEventListener("click", () => {
        if (opts && opts.onJump) opts.onJump(item.key, item.sectionIndex);
      });
      list.appendChild(rowBtn);
    }
    notice.appendChild(list);

    const actions = document.createElement("div");
    actions.className = "missing-notice-actions";
    const firstIssue = issues[0] || null;
    const btnKeep = document.createElement("button");
    btnKeep.type = "button";
    btnKeep.className = "missing-notice-btn-primary";
    btnKeep.textContent = tr("form.keepFilling");
    btnKeep.addEventListener("click", () => {
      if (opts && opts.onDismiss) opts.onDismiss();
      if (firstIssue && opts && opts.onJump) opts.onJump(firstIssue.key, firstIssue.sectionIndex);
    });

    const btnAnyway = document.createElement("button");
    btnAnyway.type = "button";
    btnAnyway.className = "missing-notice-btn-secondary";
    btnAnyway.id = "btnMissingNoticeDownloadAnyway";
    btnAnyway.textContent = tr("form.downloadAnyway");
    btnAnyway.addEventListener("click", () => {
      if (opts && opts.onDismiss) opts.onDismiss();
      if (opts && opts.onDownloadAnyway) opts.onDownloadAnyway();
    });

    actions.append(btnAnyway, btnKeep);
    notice.appendChild(actions);
    return notice;
  }

  // Uploaded e-signatures stay in this page's memory only: never saved to drafts, localStorage or the server disk.
  const formSignatures = {};
  const SIGNATURE_MAX_BYTES = 1024 * 1024;
  const SIGNATURE_MAX_PX = 2000; // same limit as src/form_overlay.py, checked here so the user learns at upload, not download

  function buildSignatureControl(docId, field, labelEl) {
    const store = (formSignatures[docId] = formSignatures[docId] || {});
    const wrap = document.createElement("div");
    wrap.className = "builder-signature";
    const group = document.createElement("div");
    group.className = "builder-signature-options";
    group.setAttribute("role", "radiogroup");
    group.setAttribute("aria-labelledby", labelEl.id);
    const name = `sig_${docId}_${field.key}`.replace(/[^A-Za-z0-9_-]/g, "_");
    const makeOption = (value, text) => {
      const opt = document.createElement("label");
      opt.className = "builder-signature-option";
      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = name;
      radio.value = value;
      opt.append(radio, document.createTextNode(` ${text}`));
      group.appendChild(opt);
      return radio;
    };
    const paperRadio = makeOption("paper", tr("studio.sigPaper"));
    const uploadRadio = makeOption("upload", tr("studio.sigUpload"));

    const uploadRow = document.createElement("div");
    uploadRow.className = "builder-signature-upload";
    const fileInput = document.createElement("input");
    fileInput.type = "file";
    fileInput.accept = "image/png,image/jpeg";
    fileInput.setAttribute("aria-label", tr("studio.sigFileLabel", { label: field.label }));
    const thumb = document.createElement("img");
    thumb.className = "builder-signature-thumb";
    thumb.alt = tr("studio.sigAlt", { label: field.label });
    const removeBtn = document.createElement("button");
    removeBtn.type = "button";
    removeBtn.className = "btn-proposal-tool";
    removeBtn.textContent = tr("studio.sigRemove");
    uploadRow.append(fileInput, thumb, removeBtn);

    const refresh = () => {
      const url = store[field.key];
      if (url) thumb.src = url;
      else thumb.removeAttribute("src");
      thumb.classList.toggle("hidden", !url);
      removeBtn.classList.toggle("hidden", !url);
      uploadRow.classList.toggle("hidden", !uploadRadio.checked);
    };
    paperRadio.addEventListener("change", () => {
      delete store[field.key];
      fileInput.value = "";
      refresh();
    });
    uploadRadio.addEventListener("change", () => {
      refresh();
      fileInput.focus();
    });
    fileInput.addEventListener("change", () => {
      const file = fileInput.files && fileInput.files[0];
      if (!file) return;
      if (!["image/png", "image/jpeg"].includes(file.type)) {
        showToast(tr("studio.sigType"));
        fileInput.value = "";
        return;
      }
      if (file.size > SIGNATURE_MAX_BYTES) {
        showToast(tr("studio.sigSize"));
        fileInput.value = "";
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        const url = String(reader.result || "");
        const probe = new Image();
        probe.onload = () => {
          if (Math.max(probe.naturalWidth, probe.naturalHeight) > SIGNATURE_MAX_PX) {
            showToast(tr("studio.sigPixels", { px: SIGNATURE_MAX_PX }));
            fileInput.value = "";
            return;
          }
          store[field.key] = url;
          refresh();
        };
        probe.onerror = () => {
          showToast(tr("studio.sigUnreadable"));
          fileInput.value = "";
        };
        probe.src = url;
      };
      reader.readAsDataURL(file);
    });
    removeBtn.addEventListener("click", () => {
      delete store[field.key];
      fileInput.value = "";
      refresh();
      fileInput.focus();
    });

    (store[field.key] ? uploadRadio : paperRadio).checked = true;
    refresh();
    wrap.append(group, uploadRow);
    return wrap;
  }

  function renderFormBuilderSchema(schema, docMeta) {
    if (!dom.formStudioBody || !schema) return;
    const docId = schema.doc_id || docMeta.doc_id;
    const draft = getOrInitFormDraft(docId);
    const checkedMap = getOrInitChecklistMap(docId);
    const packageForms = Array.isArray(schema.related_forms) ? schema.related_forms : [];
    const packageCurrent = packageForms.find((f) => f.current);
    if (packageCurrent && packageCurrent.carry && !draft.carryDeclined) {
      const carried = carryPackageValues(draft.values, packageCurrent.carry, state.formDraftByDoc);
      const carriedCount = Object.keys(carried.values).length;
      if (carriedCount > 0) {
        const valuesBefore = { ...draft.values };
        Object.assign(draft.values, carried.values);
        draft.updatedAt = Date.now();
        persistFormDrafts();
        const codes = carried.sources.map((id) => (packageForms.find((f) => f.doc_id === id) || {}).code || id).join(", ");
        showUndoToast(tr("package.carried", { n: carriedCount, codes }), () => {
          draft.values = valuesBefore;
          draft.carryDeclined = true;
          draft.updatedAt = Date.now();
          persistFormDrafts();
          renderFormBuilderSchema(schema, docMeta);
        }, tr("package.carryUndone"));
      }
    }
    const fmt = (schema.file_format || docMeta.file_format || "PDF").toUpperCase();

    const baseTitle = schema.title || tr("studio.formFallback");
    const titleCode = schema.form_code || docId;
    // Many official titles already end with their code, e.g. "... (RMC 008)".
    const fullTitle = baseTitle.includes(titleCode) ? baseTitle : `${baseTitle} (${titleCode})`;
    const fullSub = schema.subtitle || tr("studio.officialChecklist", { dept: schema.department || "UUM" });
    if (dom.formStudioTitle) dom.formStudioTitle.textContent = fullTitle;
    if (dom.formStudioSub) dom.formStudioSub.textContent = fullSub;
    if (dom.builderDocTitle) dom.builderDocTitle.textContent = fullTitle;
    if (dom.builderDocSub) dom.builderDocSub.textContent = fullSub;

    dom.formStudioBody.replaceChildren();

    // Related forms in the same process (e.g., RMC grant: RMC-073 / RMC 001 / RMC 008), collapsed so it doesn't read as part of this form
    if (packageForms.length > 1) {
      const currentStep = packageForms.find((f) => f.current);
      const relDetails = document.createElement("details");
      relDetails.className = "builder-related-details";
      relDetails.id = "builderRelatedFormsBar";
      const relLbl = document.createElement("summary");
      relLbl.className = "builder-related-label";
      relLbl.textContent = tr("package.title", { n: currentStep ? currentStep.step : 1, total: packageForms.length });
      const relBar = document.createElement("nav");
      relBar.className = "builder-related-bar";
      relBar.setAttribute("aria-label", tr("package.navLabel"));
      const relChevron = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      relChevron.setAttribute("class", "disclosure-chevron");
      relChevron.setAttribute("viewBox", "0 0 24 24");
      relChevron.setAttribute("aria-hidden", "true");
      relChevron.innerHTML = '<polyline points="9 18 15 12 9 6"/>';
      relLbl.appendChild(relChevron);
      relDetails.append(relLbl, relBar);
      for (const rf of packageStepStatus(packageForms, state.formDraftByDoc)) {
        const pill = document.createElement("button");
        pill.type = "button";
        pill.className = `builder-related-pill pkg-${rf.state}${rf.current ? " active" : ""}`;
        const pillNum = document.createElement("span");
        pillNum.className = "pkg-step-num";
        pillNum.setAttribute("aria-hidden", "true");
        pillNum.textContent = rf.state === "done" ? "✓" : String(rf.step);
        const pillCode = document.createElement("span");
        pillCode.className = "pkg-step-code";
        pillCode.textContent = rf.code;
        const pillTitle = document.createElement("span");
        pillTitle.className = "pkg-step-title";
        pillTitle.textContent = rf.label;
        const pillStatus = document.createElement("span");
        pillStatus.className = "pkg-step-status";
        pillStatus.textContent =
          rf.state === "done" ? tr("package.done") : rf.state === "partial" ? tr("package.percent", { n: rf.percent }) : tr("package.notStarted");
        const pillMeta = document.createElement("span");
        pillMeta.className = "pkg-step-meta";
        pillMeta.textContent = rf.current ? tr(`package.when.${rf.stage}`) : `${tr(`package.when.${rf.stage}`)} · ${tr("package.opensSeparate")}`;
        const pillHead = document.createElement("span");
        pillHead.className = "pkg-step-head";
        pillHead.append(pillNum, pillCode, pillStatus);
        pill.setAttribute("aria-label", `${rf.step}. ${rf.code} · ${rf.label} · ${pillStatus.textContent}`);
        pill.append(pillHead, pillTitle, pillMeta);
        if (rf.current) {
          pill.disabled = true;
          pill.setAttribute("aria-current", "page");
        } else {
          pill.addEventListener("click", () => {
            openFormByDocId(rf.doc_id);
          });
        }
        relBar.appendChild(pill);
      }
      dom.formStudioBody.appendChild(relDetails);
    }

    const gridWrap = document.createElement("div");
    gridWrap.className = "form-studio-grid";

    const leftCol = document.createElement("div");
    leftCol.className = "form-studio-left";

    const rightCol = document.createElement("div");
    rightCol.className = "form-studio-right";

    const sections = Array.isArray(schema.sections) ? schema.sections : [];
    const isFillableForm = Boolean(schema.fillable && sections.length > 0);

    // 1. Steps to Submit (collapsible <details> so left sidebar stays compact)
    const steps = Array.isArray(schema.steps) ? schema.steps : [];
    if (steps.length > 0) {
      const stepsCard = document.createElement("details");
      stepsCard.className = "builder-section-card builder-collapsible-card";
      if (!isFillableForm) stepsCard.open = true;

      const stepsSummary = document.createElement("summary");
      stepsSummary.className = "builder-collapsible-summary";
      const stepsTitle = document.createElement("span");
      stepsTitle.className = "builder-section-title";
      stepsTitle.textContent = tr("studio.stepsTitle");
      const stepsMetaWrap = document.createElement("span");
      stepsMetaWrap.className = "builder-collapsible-meta";
      const stepsBadge = document.createElement("span");
      stepsBadge.className = "builder-progress-pill";
      stepsBadge.textContent = tr("studio.stepsCount", { n: steps.length });
      const stepsChev = document.createElement("span");
      stepsChev.className = "builder-collapsible-chev";
      stepsChev.textContent = "▾";
      stepsMetaWrap.appendChild(stepsBadge);
      stepsMetaWrap.appendChild(stepsChev);
      stepsSummary.appendChild(stepsTitle);
      stepsSummary.appendChild(stepsMetaWrap);
      stepsCard.appendChild(stepsSummary);

      const ol = document.createElement("ol");
      ol.className = "builder-steps-list";
      steps.forEach((stepText, idx) => {
        const li = document.createElement("li");
        li.className = "builder-step-item";
        const numSpan = document.createElement("span");
        numSpan.className = "builder-step-num";
        numSpan.textContent = String(idx + 1);
        const txtSpan = document.createElement("span");
        txtSpan.textContent = stepText;
        li.appendChild(numSpan);
        li.appendChild(txtSpan);
        ol.appendChild(li);
      });
      stepsCard.appendChild(ol);
      leftCol.appendChild(stepsCard);
    }

    // 2. Supporting Documents Checklist (collapsible <details>, derived live from form state for computed items)
    const checklist = Array.isArray(schema.checklist) ? schema.checklist : [];
    let syncChecklistUI = () => {};
    let jumpToFormField = () => {};
    if (checklist.length > 0) {
      const checkCard = document.createElement("details");
      checkCard.className = "builder-section-card builder-collapsible-card";
      if (!isFillableForm) checkCard.open = true;

      const headerRow = document.createElement("summary");
      headerRow.className = "builder-collapsible-summary";
      const checkTitle = document.createElement("span");
      checkTitle.className = "builder-section-title";
      checkTitle.textContent = tr("studio.supportingDocs");
      const checkMetaWrap = document.createElement("span");
      checkMetaWrap.className = "builder-collapsible-meta";
      const progressPill = document.createElement("span");
      progressPill.className = "builder-progress-pill";
      progressPill.id = "builderChecklistProgress";
      const checkChev = document.createElement("span");
      checkChev.className = "builder-collapsible-chev";
      checkChev.textContent = "▾";
      checkMetaWrap.appendChild(progressPill);
      checkMetaWrap.appendChild(checkChev);
      headerRow.appendChild(checkTitle);
      headerRow.appendChild(checkMetaWrap);
      checkCard.appendChild(headerRow);

      const track = document.createElement("div");
      track.className = "builder-progress-track";
      const fillBar = document.createElement("div");
      fillBar.className = "builder-progress-fill";
      track.appendChild(fillBar);
      checkCard.appendChild(track);

      const listWrap = document.createElement("div");
      listWrap.className = "builder-checklist-list";
      const checkRowEntries = [];

      const renderChecklistRows = (progressReport) => {
        const clState = computeSupportingChecklist(progressReport, schema, checkedMap);
        if (checkRowEntries.length === 0) {
          for (const itemState of clState.items) {
            const row = document.createElement("label");
            row.className = `builder-check-row${itemState.mode === "computed" ? " is-computed" : ""}`;
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.checked = itemState.checked;
            if (itemState.mode === "computed") {
              cb.disabled = true;
              cb.setAttribute("aria-disabled", "true");
              row.addEventListener("click", (ev) => {
                ev.preventDefault();
                const latest = entry.latest;
                if (latest && !latest.checked) {
                  jumpToFormField(latest.jumpKey, latest.jumpSectionIndex);
                }
              });
            } else {
              cb.addEventListener("change", () => {
                checkedMap[itemState.text] = cb.checked;
                persistFormChecklists();
                renderChecklistRows(lastProgressReport);
              });
            }
            const textWrap = document.createElement("span");
            textWrap.className = "builder-check-text-wrap";
            const span = document.createElement("span");
            span.textContent = itemState.text;
            textWrap.appendChild(span);
            if (itemState.tag) {
              const tagEl = document.createElement("span");
              tagEl.className = "builder-check-tag";
              tagEl.textContent = itemState.tag;
              textWrap.appendChild(tagEl);
            }
            // Manual items: attach a file to mark it ready. Only name and size are kept; the file never leaves the browser.
            let fileLine = null;
            if (itemState.mode !== "computed" && !itemState.afterDownload) {
              fileLine = document.createElement("span");
              fileLine.className = "builder-check-file";
              const fileIn = document.createElement("input");
              fileIn.type = "file";
              fileIn.className = "hidden";
              fileIn.accept = ".pdf,.jpg,.jpeg,.png,.docx,.doc";
              fileIn.addEventListener("change", () => {
                const picked = fileIn.files && fileIn.files[0];
                fileIn.value = "";
                if (!picked) return;
                checkedMap[itemState.text] = { name: picked.name, size: picked.size, at: Date.now() };
                persistFormChecklists();
                renderChecklistRows(lastProgressReport);
              });
              const attachBtn = document.createElement("button");
              attachBtn.type = "button";
              attachBtn.className = "builder-check-attach";
              attachBtn.addEventListener("click", (ev) => {
                ev.preventDefault();
                fileIn.click();
              });
              const fileName = document.createElement("span");
              fileName.className = "builder-check-file-name";
              const removeBtn = document.createElement("button");
              removeBtn.type = "button";
              removeBtn.className = "builder-check-file-remove";
              removeBtn.textContent = "×";
              removeBtn.setAttribute("aria-label", tr("checklist.removeFile"));
              removeBtn.addEventListener("click", (ev) => {
                ev.preventDefault();
                checkedMap[itemState.text] = false;
                persistFormChecklists();
                renderChecklistRows(lastProgressReport);
              });
              fileLine.append(fileIn, attachBtn, fileName, removeBtn);
              textWrap.appendChild(fileLine);
            }
            row.appendChild(cb);
            row.appendChild(textWrap);
            listWrap.appendChild(row);
            const entry = { itemText: itemState.text, cb, row, fileLine, latest: itemState };
            checkRowEntries.push(entry);
          }
        }
        for (let i = 0; i < checkRowEntries.length; i += 1) {
          const entry = checkRowEntries[i];
          const itemState = clState.items[i];
          if (!itemState) continue;
          entry.latest = itemState;
          entry.cb.checked = itemState.checked;
          entry.row.classList.toggle("checked", itemState.checked);
          if (entry.fileLine) {
            const att = itemState.attachment;
            const [, attachBtn, fileName, removeBtn] = entry.fileLine.children;
            attachBtn.textContent = att ? tr("checklist.replaceFile") : tr("checklist.attach");
            fileName.textContent = att
              ? `📎 ${att.name} · ${Math.max(1, Math.round(Number(att.size) / 1024))} KB · ${tr("checklist.attachedHere")}`
              : "";
            removeBtn.classList.toggle("hidden", !att);
          }
        }
        const total = clState.totalCount;
        const done = clState.readyCount;
        const pct = total > 0 ? Math.round((done / total) * 100) : 0;
        const isDone = total > 0 && done === total;
        progressPill.textContent = tr("studio.checklistReady", { done, total });
        progressPill.classList.toggle("complete", isDone);
        fillBar.style.width = `${pct}%`;
        fillBar.classList.toggle("complete", isDone);
      };

      let lastProgressReport = isFillableForm ? computeProgress(draft.values, schema, docId) : null;
      syncChecklistUI = (progressReport) => {
        lastProgressReport = progressReport;
        renderChecklistRows(progressReport);
      };
      renderChecklistRows(lastProgressReport);
      checkCard.appendChild(listWrap);
      leftCol.appendChild(checkCard);
    }

    // 3. Download Official Form button in left column only for download-only (non-fillable) forms;
    // fillable .docx forms already have Blank Template in the topbar and Download Filled in the editor.
    if (!isFillableForm) {
      const dlWrap = document.createElement("div");
      dlWrap.className = "builder-official-dl-wrap";
      dlWrap.innerHTML = `
        <a href="/api/document/${encodeURIComponent(docId)}/download" class="btn-official-download" id="btnDownloadOfficialForm" download>
          ${ICONS.download}
          <span>${escapeHtml(tr("studio.downloadOfficial", { fmt }))}</span>
        </a>
        <div class="builder-official-note">${escapeHtml(tr("studio.officialNote"))}</div>
      `;
      leftCol.appendChild(dlWrap);
    }

    // 4. Right Column: Clean Editor Workspace (no redundant outer box wrapper)
    if (isFillableForm) {
      const details = document.createElement("div");
      details.className = "builder-editor-col";
      details.id = "builderOptionalFillDetails";

      const optBody = document.createElement("div");
      optBody.className = "builder-optional-body";

      // Collapsible Quick Auto-Fill bar (auto-collapses once form already has filled values)
      const hasExistingValues = Object.keys(draft.values || {}).some(
        (k) => String(draft.values[k] || "").trim() !== ""
      );
      const autoDetails = document.createElement("details");
      autoDetails.className = "builder-autofill-details";
      autoDetails.id = "builderAutoFillDetails";
      if (!hasExistingValues) autoDetails.open = true;

      const autoSummary = document.createElement("summary");
      autoSummary.className = "builder-autofill-summary";
      const autoSumLeft = document.createElement("span");
      autoSumLeft.className = "builder-autofill-summary-left";
      autoSumLeft.textContent = tr("studio.autofillSummary");
      autoSumLeft.prepend(createIconNode(ICONS.sparkle));
      const autoSumRight = document.createElement("span");
      autoSumRight.className = "builder-collapsible-meta";
      const mcpBadge = document.createElement("span");
      mcpBadge.className = "builder-optional-badge builder-mcp-badge";
      mcpBadge.textContent = schema.converted_kind === "excel_cellmap"
        ? tr("studio.kindExcel")
        : schema.converted_kind === "overlay"
        ? tr("studio.kindOverlay")
        : schema.converted_kind === "fillsheet"
        ? tr("studio.kindFillsheet", { src: schema.converted_from })
        : schema.converted_from
        ? tr("studio.kindWordCopy", { src: schema.converted_from })
        : schema.fill_mode === "dynamic_mcp" ? tr("studio.kindDynamic") : tr("studio.kindOfficial");
      const autoChev = document.createElement("span");
      autoChev.className = "builder-collapsible-chev";
      autoChev.textContent = "▾";
      autoSumRight.appendChild(mcpBadge);
      autoSumRight.appendChild(autoChev);
      autoSummary.appendChild(autoSumLeft);
      autoSummary.appendChild(autoSumRight);
      autoDetails.appendChild(autoSummary);

      const autoCard = document.createElement("div");
      autoCard.className = "builder-autofill-card";
      const recentChat = buildRecentChatContext();
      const looksLikeBareQuestion =
        recentChat.length < 180 &&
        /^(?:what|how|where|when|which|can i|apakah|bagaimana|di mana|bilakah|siapakah)\b/i.test(recentChat) &&
        recentChat.endsWith("?");
      const defaultCtx = draft.contextNote || (looksLikeBareQuestion ? "" : recentChat);
      const uploadedName = draft.uploadedFileName || "";
      autoCard.innerHTML = `
        <div class="builder-autofill-top">
          <div class="builder-autofill-title">${ICONS.sparkle}<span>${escapeHtml(tr("studio.autofillTitle"))}</span></div>
          <div class="builder-autofill-actions">
            <button type="button" class="btn-autofill-upload" id="btnBuilderUploadCv" title="${escapeHtml(tr("studio.uploadTitle"))}">
              ${ICONS.doc}
              <span>${escapeHtml(tr("studio.uploadBtn"))}</span>
            </button>
            <button type="button" class="btn-autofill-spark" id="btnBuilderAutoFill">
              ${ICONS.sparkle}
              <span>${escapeHtml(tr("studio.autoFillBtn"))}</span>
            </button>
            <button type="button" class="btn-builder-clear" id="btnBuilderClear" title="${escapeHtml(tr("studio.clearFormTitle"))}">${escapeHtml(tr("studio.clearForm"))}</button>
          </div>
        </div>
        <div class="builder-autofill-status hidden" id="builderAutoFillStatus" role="status" aria-live="polite">
          <span class="spinner-inline"></span><span id="builderAutoFillStatusText"></span>
        </div>
        <input type="file" id="builderCvFileInput" class="hidden" accept=".pdf,.docx,.txt,.md" />
        <div class="builder-uploaded-chip ${uploadedName ? "" : "hidden"}" id="builderUploadedFileChip">
          <span class="builder-uploaded-chip-name" id="builderUploadedFileName">${escapeHtml(uploadedName)}</span>
          <button type="button" class="builder-uploaded-chip-remove" id="btnRemoveUploadedCv" title="${escapeHtml(tr("checklist.removeFile"))}">&times;</button>
        </div>
        <textarea
          class="builder-context-note"
          id="builderContextInput"
          rows="3"
          placeholder="${escapeHtml(tr("studio.notesPlaceholder"))}"
        >${escapeHtml(defaultCtx)}</textarea>
        <div class="builder-privacy-hint">${escapeHtml(tr("studio.privacyHint"))}</div>
      `;
      autoDetails.appendChild(autoCard);
      optBody.appendChild(autoDetails);

      const ctxTextarea = autoCard.querySelector("#builderContextInput");
      const cvFileInput = autoCard.querySelector("#builderCvFileInput");
      const btnUploadCv = autoCard.querySelector("#btnBuilderUploadCv");
      const uploadedChip = autoCard.querySelector("#builderUploadedFileChip");
      const uploadedChipName = autoCard.querySelector("#builderUploadedFileName");
      const btnRemoveUploadedCv = autoCard.querySelector("#btnRemoveUploadedCv");
      if (ctxTextarea) {
        ctxTextarea.addEventListener("input", () => {
          draft.contextNote = ctxTextarea.value;
          draft.updatedAt = Date.now();
          persistFormDrafts();
        });
      }

      const inputMap = {};
      const fieldWrapMap = {};
      // Draft every empty free-text field of one section in a single request; one Undo restores them all.
      const draftFieldsWithAi = (fieldsToDraft, btn) => {
        const targets = fieldsToDraft.filter((fld) => !String(draft.values[fld.key] || "").trim());
        if (targets.length === 0) {
          showToast(tr("draftAi.allFilled"));
          return;
        }
        const targetKeys = targets.map((fld) => fld.key);
        const filledLines = [];
        for (const k of Object.keys(draft.values)) {
          const v = String(draft.values[k] || "").trim();
          if (v) filledLines.push(`${k}: ${v.slice(0, 300)}`);
        }
        const contextText = [String(draft.contextNote || ""), filledLines.join("\n")].filter(Boolean).join("\n\n").slice(0, 12000);
        if (!contextText.trim()) {
          showToast(tr("draftAi.needNotes"));
          return;
        }
        btn.disabled = true;
        btn.textContent = tr("draftAi.working");
        fetch("/api/form-autofill", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ doc_id: docId, context_text: contextText, only_keys: targetKeys }),
        })
          .then((res) => (res.ok ? res.json() : { values: {} }))
          .then((resp) => {
            const got = (resp && resp.values) || {};
            const drafted = targetKeys.filter((k) => String(got[k] || "").trim() && inputMap[k]);
            if (drafted.length === 0) {
              showToast(tr("draftAi.nothing"));
              return;
            }
            draft.aiFilled = isPlainRecord(draft.aiFilled) ? draft.aiFilled : {};
            for (const k of drafted) {
              draft.values[k] = setFieldControlValue(inputMap[k], String(got[k]).trim());
              draft.aiFilled[k] = true;
              markAiFilled(k, true);
            }
            draft.updatedAt = Date.now();
            persistFormDrafts();
            refreshAllSectionCounters();
            showUndoToast(tr("draftAi.done", { n: drafted.length }), () => {
              // Targets were empty before drafting, so undo empties them again.
              for (const k of drafted) {
                draft.values[k] = "";
                if (inputMap[k]) setFieldControlValue(inputMap[k], "");
                delete draft.aiFilled[k];
                markAiFilled(k, false);
              }
              draft.updatedAt = Date.now();
              persistFormDrafts();
              refreshAllSectionCounters();
            }, tr("draftAi.undone"));
          })
          .catch(() => showToast(tr("draftAi.nothing")))
          .finally(() => {
            btn.disabled = false;
            btn.textContent = tr("draftAi.button");
          });
      };

      const markAiFilled = (key, on) => {
        const row = fieldWrapMap[key] && fieldWrapMap[key].querySelector(".builder-label-row");
        if (!row) return;
        const tag = row.querySelector(".builder-ai-tag");
        if (on && !tag) {
          const chip = document.createElement("span");
          chip.className = "builder-ai-tag";
          chip.textContent = tr("autofill.tag");
          row.appendChild(chip);
        } else if (!on && tag) {
          tag.remove();
        }
      };
      const fieldWarnMap = {};
      const fieldReqTagMap = {};
      const sectionDetailsEls = [];
      const sectionCountPills = [];
      const sectionCounterUpdaters = [];
      const widgetSyncUpdaters = [];
      let updateTrackRecordBanner = null;

      // Sticky Left-Column Live Form Completion & Section Navigator Card
      const progressCard = document.createElement("div");
      progressCard.className = "builder-section-card builder-progress-card";
      progressCard.id = "builderProgressCard";

      const progHeader = document.createElement("div");
      progHeader.className = "builder-checklist-header";
      const progTitle = document.createElement("div");
      progTitle.className = "builder-section-title";
      progTitle.textContent = tr("studio.progressTitle");
      const progPctPill = document.createElement("span");
      progPctPill.className = "builder-progress-pill";
      progPctPill.id = "builderFormProgressPct";
      progHeader.appendChild(progTitle);
      progHeader.appendChild(progPctPill);
      progressCard.appendChild(progHeader);

      const progTrack = document.createElement("div");
      progTrack.className = "builder-progress-track";
      const progFillBar = document.createElement("div");
      progFillBar.className = "builder-progress-fill";
      progTrack.appendChild(progFillBar);
      progressCard.appendChild(progTrack);

      const progMeta = document.createElement("div");
      progMeta.className = "builder-progress-meta";
      progMeta.id = "builderFormProgressMeta";
      progressCard.appendChild(progMeta);

      const btnNextIncomplete = document.createElement("button");
      btnNextIncomplete.type = "button";
      btnNextIncomplete.className = "btn-jump-next-incomplete hidden";
      btnNextIncomplete.id = "btnJumpNextIncomplete";
      progressCard.appendChild(btnNextIncomplete);

      const packageNext = nextPackageStep(packageForms);
      const btnNextForm = document.createElement("button");
      btnNextForm.type = "button";
      btnNextForm.className = "btn-jump-next-incomplete hidden";
      if (packageNext) {
        btnNextForm.textContent = tr("package.next", { code: packageNext.code });
        btnNextForm.addEventListener("click", () => openFormByDocId(packageNext.doc_id));
      }
      progressCard.appendChild(btnNextForm);

      const progSectionList = document.createElement("div");
      progSectionList.className = "builder-progress-sections";
      progSectionList.id = "builderProgressSections";
      progressCard.appendChild(progSectionList);

      leftCol.prepend(progressCard);

      jumpToFormField = (fieldKey, secIdx) => {
        const targetSec = Number.isInteger(secIdx) ? sectionDetailsEls[secIdx] : null;
        if (targetSec && !targetSec.open) {
          targetSec.open = true;
        }
        const targetEl = (fieldKey && inputMap[fieldKey]) || targetSec;
        if (!targetEl) return;
        targetEl.scrollIntoView({ behavior: scrollBehavior(), block: "center" });
        if (targetEl instanceof HTMLElement && fieldKey && inputMap[fieldKey]) {
          setTimeout(() => {
            targetEl.focus({ preventScroll: true });
          }, 220);
        }
        const highlightTarget = (fieldKey && fieldWrapMap[fieldKey]) || targetSec;
        if (highlightTarget) {
          highlightTarget.classList.remove("field-jump-highlight");
          void highlightTarget.offsetWidth;
          highlightTarget.classList.add("field-jump-highlight");
          setTimeout(() => {
            highlightTarget.classList.remove("field-jump-highlight");
          }, 1800);
        }
      };

      const isGrantForm = String(docId || "").toUpperCase() === "FORM-RMC-073";

      const refreshFormProgress = () => {
        const report = computeProgress(draft.values, schema, docId);
        if (isGrantForm && inputMap.requested_budget) {
          const sumFormatted =
            report.filledVoteCount > 0 && report.voteSum > 0
              ? `RM ${report.voteSum.toLocaleString("en-MY", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
              : "";
          if (inputMap.requested_budget.value !== sumFormatted) {
            inputMap.requested_budget.value = sumFormatted;
          }
          if ((draft.values.requested_budget || "") !== sumFormatted) {
            draft.values.requested_budget = sumFormatted;
          }
        }

        const isReady = report.complete;
        draft.completion = isReady ? 100 : Math.min(report.completionPct, 99);
        btnNextForm.classList.toggle("hidden", !(isReady && packageNext));
        progPctPill.textContent = isReady ? tr("studio.ready100") : `${report.completionPct}%`;
        progPctPill.classList.toggle("complete", isReady);
        progFillBar.style.width = `${report.completionPct}%`;
        progFillBar.classList.toggle("complete", isReady);

        const metaParts = [];
        if (report.requiredTotal > 0) {
          metaParts.push(tr("studio.reqCount", { filled: report.requiredFilled, total: report.requiredTotal }));
          if (report.optionalTotal > 0) {
            metaParts.push(tr("studio.optCount", { filled: report.optionalFilled, total: report.optionalTotal }));
          }
        } else {
          metaParts.push(tr("studio.fieldsFilled", { filled: report.totalFilled, total: report.totalFields }));
        }
        if (report.placeholderWarnings.length > 0) {
          metaParts.push(tr("studio.warnings", { n: report.placeholderWarnings.length }));
        }
        progMeta.textContent = metaParts.join(" · ");
        progMeta.classList.toggle("has-warnings", report.placeholderWarnings.length > 0);

        const nextIssue = report.placeholderWarnings[0] || report.missingRequired[0];
        if (nextIssue) {
          btnNextIncomplete.classList.remove("hidden");
          const shortLabel = `${nextIssue.label.slice(0, 34)}${nextIssue.label.length > 34 ? "..." : ""}`;
          btnNextIncomplete.textContent = tr(nextIssue.message ? "studio.fixItem" : "studio.nextIncomplete", { label: shortLabel });
          btnNextIncomplete.onclick = () => jumpToFormField(nextIssue.key, nextIssue.sectionIndex);
        } else {
          btnNextIncomplete.classList.add("hidden");
          btnNextIncomplete.onclick = null;
        }

        progSectionList.replaceChildren();
        for (const secInfo of report.sections) {
          const itemBtn = document.createElement("button");
          itemBtn.type = "button";
          itemBtn.className = `builder-prog-sec-btn status-${secInfo.status}`;
          const dot = document.createElement("span");
          dot.className = "builder-prog-sec-dot";
          const optionalOnly = secInfo.requiredTotal === 0 && secInfo.optionalTotal > 0;
          const showCheck = optionalOnly
            ? secInfo.optionalLeft === 0 && secInfo.warningCount === 0
            : secInfo.requiredTotal > 0 && secInfo.requiredFilled === secInfo.requiredTotal && secInfo.warningCount === 0;
          const countText = optionalOnly
            ? tr("form.optionalOnly", { filled: secInfo.optionalFilled, total: secInfo.optionalTotal })
            : `${secInfo.requiredFilled}/${secInfo.requiredTotal}`;
          dot.textContent = showCheck ? "✓" : secInfo.warningCount > 0 ? "!" : "";
          const nameSpan = document.createElement("span");
          nameSpan.className = "builder-prog-sec-name";
          nameSpan.textContent = secInfo.title;
          const badge = document.createElement("span");
          badge.className = "builder-prog-sec-stat";
          badge.textContent = countText;
          itemBtn.appendChild(dot);
          itemBtn.appendChild(nameSpan);
          itemBtn.appendChild(badge);
          itemBtn.addEventListener("click", () => {
            jumpToFormField(secInfo.firstIssueKey || "", secInfo.index);
          });
          progSectionList.appendChild(itemBtn);

          const pill = sectionCountPills[secInfo.index];
          if (pill) {
            pill.classList.remove("has-values", "sec-complete", "sec-warning");
            pill.replaceChildren();
            const mainText = `${showCheck ? "✓ " : ""}${countText}`;
            pill.appendChild(document.createTextNode(mainText));
            if (secInfo.optionalLeft > 0 && !optionalOnly) {
              const optSpan = document.createElement("span");
              optSpan.className = "sec-count-opt";
              optSpan.textContent = ` · ${tr("form.optionalLeft", { n: secInfo.optionalLeft })}`;
              pill.appendChild(optSpan);
            }
            if (secInfo.warningCount > 0) {
              pill.classList.add("sec-warning");
            } else if (showCheck) {
              pill.classList.add("sec-complete");
            } else if (secInfo.requiredFilled > 0 || (optionalOnly && secInfo.optionalFilled > 0)) {
              pill.classList.add("has-values");
            }
          }
        }

        for (const k of Object.keys(fieldWrapMap)) {
          const warning = report.warningByKey[k] || "";
          const wrap = fieldWrapMap[k];
          const warnEl = fieldWarnMap[k];
          const reqEl = fieldReqTagMap[k];
          const isVisible = report.visibleByKey[k] !== false;
          if (wrap) {
            wrap.classList.toggle("hidden", !isVisible);
            wrap.classList.toggle("field-has-placeholder", isVisible && Boolean(warning));
          }
          if (warnEl) {
            if (isVisible && warning) {
              warnEl.textContent = warning;
              warnEl.classList.remove("hidden");
            } else {
              warnEl.textContent = "";
              warnEl.classList.add("hidden");
            }
          }
          if (reqEl) {
            reqEl.classList.toggle("hidden", !report.requiredByKey[k]);
          }
        }

        syncChecklistUI(report);

        const openNotice = document.getElementById("builderMissingNotice");
        if (openNotice && isReady) {
          openNotice.remove();
        }
      };

      const refreshAllSectionCounters = () => {
        for (const syncFn of widgetSyncUpdaters) {
          syncFn();
        }
        for (const fn of sectionCounterUpdaters) {
          fn();
        }
        refreshFormProgress();
      };

      const setBuilderFieldValue = (key, value) => {
        const strVal = String(value == null ? "" : value);
        draft.values[key] = inputMap[key] ? setFieldControlValue(inputMap[key], strVal) : strVal;
        draft.updatedAt = Date.now();
        persistFormDrafts();
      };

      const fetchAndApplyExpertProfile = (staffId, lookupMode, yearsOverride, triggerBtn) => {
        const sid = String(staffId || "").trim();
        if (!/^\d{1,10}$/.test(sid)) {
          showToast(tr("studio.expertNeedId"));
          return Promise.resolve(null);
        }
        const yearsParam = yearsOverride != null ? yearsOverride : draft.includeOlderExpertRecords ? 0 : 3;
        if (triggerBtn) triggerBtn.disabled = true;
        return fetch(`/api/uum-experts/profile/${encodeURIComponent(sid)}?years=${encodeURIComponent(String(yearsParam))}`)
          .then((res) =>
            res.json().then((payload) => {
              if (!res.ok) {
                throw new Error((payload && payload.error) || tr("studio.expertProfileFail"));
              }
              return payload;
            })
          )
          .then((prof) => {
            const fv = (prof && prof.form_values) || {};
            draft.expertLeaderStaffId = prof.staff_id || sid;
            draft.expertLeaderName = prof.name || "";

            if (lookupMode === "grant_leader") {
              if (fv.leader_name) setBuilderFieldValue("leader_name", fv.leader_name);
              if (fv.staff_id) setBuilderFieldValue("staff_id", fv.staff_id);
              if (fv.school) setBuilderFieldValue("school", fv.school);
              if (fv.position) setBuilderFieldValue("position", fv.position);
              if (fv.office_phone) setBuilderFieldValue("office_phone", fv.office_phone);
              if (fv.email) setBuilderFieldValue("email", fv.email);
              setBuilderFieldValue("grant_track_rows", fv.grant_track_rows || "");
              setBuilderFieldValue("publication_rows", fv.publication_rows || "");
            } else if (lookupMode === "track_only") {
              setBuilderFieldValue("grant_track_rows", fv.grant_track_rows || "");
              setBuilderFieldValue("publication_rows", fv.publication_rows || "");
            } else if (lookupMode === "rmc008_pi") {
              if (fv.pi_name) setBuilderFieldValue("pi_name", fv.pi_name);
              if (fv.staff_id) setBuilderFieldValue("staff_id", fv.staff_id);
              if (fv.pi_email) setBuilderFieldValue("pi_email", fv.pi_email);
              if (fv.school && !String(draft.values.school || "").trim()) {
                setBuilderFieldValue("school", fv.school);
              }
            } else if (lookupMode === "rmc001_pi") {
              if (fv.pi_name) setBuilderFieldValue("pi_name", fv.pi_name);
              if (fv.staff_id) setBuilderFieldValue("staff_id", fv.staff_id);
              if (fv.email) setBuilderFieldValue("email", fv.email);
            } else if (lookupMode === "dynamic_staff") {
              for (const secObj of sections) {
                for (const fldObj of Array.isArray(secObj.fields) ? secObj.fields : []) {
                  const lblLow = String(fldObj.label || "").toLowerCase();
                  if (fldObj.staff_id_lookup && fv.staff_id) {
                    setBuilderFieldValue(fldObj.key, fv.staff_id);
                  } else if (/(?:nama|name)/.test(lblLow) && !/(?:bank|projek|project|jurnal|journal|kursus)/.test(lblLow) && fv.leader_name) {
                    setBuilderFieldValue(fldObj.key, fv.leader_name);
                  } else if (/(?:pusat\s*pengajian|school|jabatan|ptj|fakulti)/.test(lblLow) && fv.school) {
                    setBuilderFieldValue(fldObj.key, fv.school);
                  } else if (/(?:e-?mel|email)/.test(lblLow) && fv.email) {
                    setBuilderFieldValue(fldObj.key, fv.email);
                  } else if (/(?:tel\.?\s*pej|office|telefon|phone)/.test(lblLow) && fv.office_phone) {
                    setBuilderFieldValue(fldObj.key, fv.office_phone);
                  }
                }
              }
            }

            const projCount = Array.isArray(prof.research_projects) ? prof.research_projects.length : 0;
            const pubCount = Array.isArray(prof.publications) ? prof.publications.length : 0;
            draft.expertTrackStats = {
              staffId: prof.staff_id || sid,
              name: prof.name || "",
              projCount,
              pubCount,
              totalProjects: prof.total_projects_all_years || projCount,
              totalPubs: prof.total_publications_all_years || pubCount,
              yearsWindow: prof.years_window,
            };
            if (updateTrackRecordBanner) {
              updateTrackRecordBanner();
            }
            refreshAllSectionCounters();

            if (lookupMode === "grant_leader" || lookupMode === "track_only") {
              const scopeNote = tr(yearsParam === 0 ? "studio.expertScopeAll" : "studio.expertScopeRecent");
              showToast(
                tr("studio.expertToast", { name: prof.name, id: prof.staff_id, proj: projCount, pub: pubCount, scope: scopeNote })
              );
            } else {
              showToast(tr("studio.expertRetrieved", { name: prof.name, id: prof.staff_id }));
            }
            return prof;
          })
          .catch((err) => {
            showToast((err && err.message) || tr("studio.expertUnavailable"));
            return null;
          })
          .finally(() => {
            if (triggerBtn) triggerBtn.disabled = false;
          });
      };

      const extractStaffIdInput = (raw) => {
        const cleaned = String(raw || "").trim();
        const m = /^(?:(?:staff\s*id|id\s*staf|no\.?\s*per(?:kerja|\.?)|no\.?\s*staf|nopkj|id|#)\s*[:=#-]?\s*)?(\d{1,10})$/i.exec(cleaned);
        return m ? m[1] : "";
      };

      // Shared UUM Experts search: shows matches in `resultsContainer`; picking one hides the list and calls onPick(item).
      const searchExpertsInto = (q, resultsContainer, searchBtn, onPick) => {
        const extractedSid = extractStaffIdInput(q);
        const isNumericId = Boolean(extractedSid);
        searchBtn.disabled = true;
        resultsContainer.classList.remove("hidden");
        resultsContainer.replaceChildren();
        const statusEl = document.createElement("div");
        statusEl.className = "expert-results-status";
        statusEl.textContent = isNumericId
          ? tr("studio.expertLookingUp", { id: extractedSid })
          : tr("studio.expertSearching");
        resultsContainer.appendChild(statusEl);

        fetch(`/api/uum-experts/search?q=${encodeURIComponent(q)}`)
          .then((res) =>
            res.json().then((payload) => {
              if (!res.ok) {
                throw new Error((payload && payload.error) || tr("studio.expertSearchFailed"));
              }
              return payload;
            })
          )
          .then((data) => {
            const items = Array.isArray(data && data.results) ? data.results : [];
            resultsContainer.replaceChildren();
            if (items.length === 0) {
              const emptyEl = document.createElement("div");
              emptyEl.className = "expert-results-status";
              emptyEl.textContent = tr("studio.expertNoMatch", { q });
              resultsContainer.appendChild(emptyEl);
              return;
            }
            for (const item of items) {
              const itemBtn = document.createElement("button");
              itemBtn.type = "button";
              itemBtn.className = "expert-result-item";
              const topRow = document.createElement("div");
              topRow.className = "expert-result-top";
              const nameSpan = document.createElement("span");
              nameSpan.className = "expert-result-name";
              nameSpan.textContent = item.name || "";
              const idSpan = document.createElement("span");
              idSpan.className = "expert-result-id";
              idSpan.textContent = tr("studio.staffIdLabel", { id: item.staff_id || "" });
              topRow.appendChild(nameSpan);
              topRow.appendChild(idSpan);

              const metaParts = [];
              if (item.school) metaParts.push(item.school);
              if (item.email) metaParts.push(item.email);
              const metaDiv = document.createElement("div");
              metaDiv.className = "expert-result-meta";
              metaDiv.textContent = metaParts.join(" • ") || tr("studio.academicStaff");

              itemBtn.appendChild(topRow);
              itemBtn.appendChild(metaDiv);
              itemBtn.addEventListener("click", () => {
                resultsContainer.classList.add("hidden");
                resultsContainer.replaceChildren();
                onPick(item);
              });
              resultsContainer.appendChild(itemBtn);
            }
          })
          .catch((err) => {
            resultsContainer.replaceChildren();
            const errEl = document.createElement("div");
            errEl.className = "expert-results-status";
            errEl.textContent = (err && err.message) || tr("studio.expertUnreachable");
            resultsContainer.appendChild(errEl);
          })
          .finally(() => {
            searchBtn.disabled = false;
          });
      };

      const buildExpertSearchWidget = (placeholderText, onSelectResult, onDirectStaffId = null) => {
        const box = document.createElement("div");
        box.className = "builder-expert-lookup";

        const head = document.createElement("div");
        head.className = "builder-expert-head";
        const headSpan = document.createElement("span");
        headSpan.textContent = onDirectStaffId
          ? tr("studio.findLecturer")
          : tr("studio.addCoResearcher");
        head.innerHTML = ICONS.users;
        head.appendChild(headSpan);
        box.appendChild(head);

        const row = document.createElement("div");
        row.className = "builder-expert-bar";

        const searchInput = document.createElement("input");
        searchInput.type = "text";
        searchInput.className = "builder-input builder-expert-input";
        searchInput.placeholder = placeholderText;

        const searchBtn = document.createElement("button");
        searchBtn.type = "button";
        searchBtn.className = "btn-expert-search";
        const btnSpan = document.createElement("span");
        btnSpan.textContent = tr(onDirectStaffId ? "studio.findAutofill" : "studio.search");
        searchBtn.innerHTML = ICONS.search;
        searchBtn.appendChild(btnSpan);

        row.appendChild(searchInput);
        row.appendChild(searchBtn);
        box.appendChild(row);

        const resultsContainer = document.createElement("div");
        resultsContainer.className = "expert-results-list hidden";
        box.appendChild(resultsContainer);

        const runExpertSearch = () => {
          const q = searchInput.value.trim();
          const extractedSid = extractStaffIdInput(q);
          const isNumericId = Boolean(extractedSid);
          if (!isNumericId && q.length < 2) {
            showToast(tr("studio.expertNeedQuery"));
            return;
          }
          if (isNumericId && onDirectStaffId) {
            resultsContainer.classList.add("hidden");
            resultsContainer.replaceChildren();
            searchInput.value = "";
            onDirectStaffId(extractedSid, searchBtn);
            return;
          }
          searchExpertsInto(q, resultsContainer, searchBtn, (item) => {
            searchInput.value = "";
            onSelectResult(item, searchBtn);
          });
        };

        searchBtn.addEventListener("click", runExpertSearch);
        searchInput.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter") {
            ev.preventDefault();
            runExpertSearch();
          }
        });

        return box;
      };

      const parseCoResearcherRows = (rawText, maxRows) => {
        const lines = String(rawText || "").split(/\r?\n/);
        const parsed = [];
        let hasTickedLeader = false;
        for (const rawLine of lines) {
          const trimmed = rawLine.trim();
          if (!trimmed) continue;
          const parts = trimmed.split("|");
          const name = (parts[0] || "").trim();
          const staffId = (parts[1] || "").trim();
          const tickRaw = (parts[2] || "").trim().toLowerCase();
          const wantsTick =
            tickRaw === "yes" ||
            tickRaw === "ya" ||
            tickRaw === "1" ||
            tickRaw === "true" ||
            tickRaw === "✓" ||
            tickRaw === "√" ||
            tickRaw === "✔";
          const isNextLeader = wantsTick && !hasTickedLeader;
          if (isNextLeader) hasTickedLeader = true;
          if (name || staffId) {
            parsed.push({ name, staff_id: staffId, next_leader: isNextLeader });
          }
          if (parsed.length >= maxRows) break;
        }
        return parsed;
      };

      const serializeCoResearcherRows = (rows) => {
        const lines = [];
        for (const r of rows) {
          const nm = String(r.name || "").replace(/\|/g, "/").trim();
          const sid = String(r.staff_id || "").replace(/\|/g, "/").trim();
          if (!nm && !sid) continue;
          lines.push(`${nm} | ${sid} | ${r.next_leader ? "Yes" : "No"}`);
        }
        return lines.join("\n");
      };

      const parseGanttRowsForWidget = (rawVal) => {
        const lines = String(rawVal || "").split(/\r?\n/);
        const parsed = [];
        for (const rawLine of lines) {
          const line = rawLine.trim();
          if (!line) continue;
          const parts = line.split("|");
          const activity = (parts[0] || "").trim();
          const deliverable = (parts[1] || "").trim();
          const timeline = (parts[2] || "").trim();
          const tlLow = timeline.toLowerCase();
          const quarters = [false, false, false, false];

          for (let q = 1; q <= 4; q += 1) {
            if (new RegExp(`\\bq\\s*${q}\\b`, "i").test(tlLow)) {
              quarters[q - 1] = true;
            }
          }
          const qrRe = /\bq\s*([1-4])\s*[-–to]+\s*q?\s*([1-4])\b/gi;
          let qrMatch;
          while ((qrMatch = qrRe.exec(tlLow)) !== null) {
            const qStart = Number(qrMatch[1]);
            const qEnd = Number(qrMatch[2]);
            for (let qi = Math.min(qStart, qEnd); qi <= Math.max(qStart, qEnd); qi += 1) {
              quarters[qi - 1] = true;
            }
          }
          const mrRe = /(?:m|month|bulan)\s*(\d{1,2})\s*[-–to]+\s*(?:m|month|bulan)?\s*(\d{1,2})/gi;
          let mrMatch;
          while ((mrMatch = mrRe.exec(tlLow)) !== null) {
            const mStart = Math.max(1, Math.min(Number(mrMatch[1]), Number(mrMatch[2])));
            const mEnd = Math.min(12, Math.max(Number(mrMatch[1]), Number(mrMatch[2])));
            for (let mn = mStart; mn <= mEnd; mn += 1) {
              quarters[Math.floor((mn - 1) / 3)] = true;
            }
          }
          if (!quarters.some(Boolean)) {
            const singleMRe = /\b(?:m|month|bulan)\s*(\d{1,2})\b/gi;
            let smMatch;
            while ((smMatch = singleMRe.exec(tlLow)) !== null) {
              const mn = Number(smMatch[1]);
              if (mn >= 1 && mn <= 12) {
                quarters[Math.floor((mn - 1) / 3)] = true;
              }
            }
          }
          parsed.push({
            activity,
            deliverable,
            quarters,
            customTimeline: quarters.some(Boolean) ? "" : timeline,
          });
        }
        return parsed;
      };

      const serializeGanttRows = (rows) => {
        const out = [];
        for (const row of rows) {
          const act = String(row.activity || "").replace(/\|/g, "/").trim();
          const deliv = String(row.deliverable || "").replace(/\|/g, "/").trim();
          const activeQs = [];
          for (let qi = 0; qi < 4; qi += 1) {
            if (row.quarters && row.quarters[qi]) activeQs.push(`Q${qi + 1}`);
          }
          const timeline = activeQs.length > 0 ? activeQs.join(", ") : String(row.customTimeline || "").replace(/\|/g, "/").trim();
          if (!act && !deliv && !timeline) continue;
          out.push(`${act} | ${deliv} | ${timeline}`);
        }
        return out.join("\n");
      };

      sections.forEach((sec, secIdx) => {
        const fields = Array.isArray(sec.fields) ? sec.fields : [];
        const hasVoteFields = fields.some((fld) => Boolean(fld && GRANT_VOTE_KEYS.includes(fld.key)));
        const secDetails = document.createElement("details");
        secDetails.className = "builder-subsec";
        if (secIdx === 0 || sections.length === 1) {
          secDetails.open = true;
        }

        const secSummary = document.createElement("summary");
        secSummary.className = "builder-subsec-summary";
        const secTitleSpan = document.createElement("span");
        secTitleSpan.className = "builder-subsec-title";
        secTitleSpan.textContent = sec.title || tr("studio.officialFields");
        const secRightMeta = document.createElement("span");
        secRightMeta.className = "builder-collapsible-meta";
        let budgetSubtotalPill = null;
        if (hasVoteFields) {
          budgetSubtotalPill = document.createElement("span");
          budgetSubtotalPill.className = "budget-subtotal-pill";
          budgetSubtotalPill.textContent = "RM 0.00";
          secRightMeta.appendChild(budgetSubtotalPill);
        }
        const secCountPill = document.createElement("span");
        secCountPill.className = "builder-subsec-count";
        secRightMeta.appendChild(secCountPill);
        secSummary.appendChild(secTitleSpan);
        secSummary.appendChild(secRightMeta);
        secDetails.appendChild(secSummary);
        sectionDetailsEls.push(secDetails);
        sectionCountPills.push(secCountPill);

        const secInner = document.createElement("div");
        secInner.className = "builder-subsec-body";

        const askBtn = document.createElement("button");
        askBtn.type = "button";
        askBtn.className = "btn-form-ask";
        askBtn.textContent = tr("formAsk.open");
        askBtn.addEventListener("click", () => {
          openFormAskPanel(
            { doc_id: docId, form_code: schema.form_code || "", title: schema.title || "" },
            { title: sec.title || "", labels: fields.map((fld) => fld.label) }
          );
        });
        const draftable = fields.filter(
          (fld) => fld.type === "textarea" && !fld.widget && !fld.sensitive && !String(fld.key).endsWith("_rows")
        );
        if (draftable.length > 0) {
          const toolRow = document.createElement("div");
          toolRow.className = "builder-section-tools";
          const draftBtn = document.createElement("button");
          draftBtn.type = "button";
          draftBtn.className = "btn-draft-ai";
          draftBtn.textContent = tr("draftAi.button");
          draftBtn.setAttribute("aria-label", tr("draftAi.label", { section: sec.title || "" }));
          draftBtn.addEventListener("click", () => draftFieldsWithAi(draftable, draftBtn));
          toolRow.append(askBtn, draftBtn);
          secInner.appendChild(toolRow);
        } else {
          secInner.appendChild(askBtn);
        }

        if (sec.hint) {
          const hintBox = document.createElement("div");
          hintBox.className = "builder-section-hint";
          hintBox.textContent = sec.hint;
          secInner.appendChild(hintBox);
        }

        if (sec.expert_track_record) {
          const trackToolbar = document.createElement("div");
          trackToolbar.className = "builder-track-toolbar";

          const statusSpan = document.createElement("div");
          statusSpan.className = "builder-track-status";

          const controlsRow = document.createElement("div");
          controlsRow.className = "builder-track-controls";

          const toggleLabel = document.createElement("label");
          toggleLabel.className = "builder-track-toggle";
          const olderCb = document.createElement("input");
          olderCb.type = "checkbox";
          olderCb.checked = Boolean(draft.includeOlderExpertRecords);
          const toggleTxt = document.createElement("span");
          toggleTxt.textContent = tr("studio.olderRecords");
          toggleLabel.appendChild(olderCb);
          toggleLabel.appendChild(toggleTxt);

          const syncBtn = document.createElement("button");
          syncBtn.type = "button";
          syncBtn.className = "btn-expert-sync-track";
          syncBtn.innerHTML = `${ICONS.search}<span>${escapeHtml(tr("studio.syncStaffId"))}</span>`;

          controlsRow.appendChild(toggleLabel);
          controlsRow.appendChild(syncBtn);
          trackToolbar.appendChild(statusSpan);
          trackToolbar.appendChild(controlsRow);
          secInner.appendChild(trackToolbar);

          updateTrackRecordBanner = () => {
            const st = draft.expertTrackStats;
            if (!st) {
              statusSpan.textContent = draft.includeOlderExpertRecords
                ? tr("studio.filterAll")
                : tr("studio.filterStrict");
              return;
            }
            const modeLabel = tr(st.yearsWindow === 0 ? "studio.expertScopeAll" : "studio.expertScopeRecent");
            const olderHint =
              st.yearsWindow > 0 && (st.totalProjects > st.projCount || st.totalPubs > st.pubCount)
                ? tr("studio.olderHint", { grants: st.totalProjects, pubs: st.totalPubs })
                : "";
            statusSpan.textContent = tr("studio.synced", { name: st.name, id: st.staffId, proj: st.projCount, pub: st.pubCount, scope: modeLabel, older: olderHint });
          };
          updateTrackRecordBanner();

          olderCb.addEventListener("change", () => {
            draft.includeOlderExpertRecords = olderCb.checked;
            const activeSid = String(draft.expertLeaderStaffId || draft.values.staff_id || "").trim();
            if (/^\d{1,10}$/.test(activeSid)) {
              fetchAndApplyExpertProfile(activeSid, "track_only", olderCb.checked ? 0 : 3, syncBtn);
            } else if (updateTrackRecordBanner) {
              updateTrackRecordBanner();
            }
          });

          syncBtn.addEventListener("click", () => {
            const activeSid = String(draft.values.staff_id || draft.expertLeaderStaffId || "").trim();
            fetchAndApplyExpertProfile(activeSid, "track_only", olderCb.checked ? 0 : 3, syncBtn);
          });
        }

        const stack = document.createElement("div");
        stack.className = "builder-fields-stack";

        const updateSecCount = () => {
          if (!hasVoteFields || !budgetSubtotalPill) return;
          let budgetTotal = 0;
          for (const fld of fields) {
            const v = String(draft.values[fld.key] || "").trim();
            if (GRANT_VOTE_KEYS.includes(fld.key) && v) {
              const sub = extractVoteSubtotalJs(v);
              if (sub !== null && sub > 0) budgetTotal += sub;
            }
          }
          budgetSubtotalPill.textContent = `RM ${budgetTotal.toLocaleString("en-MY", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
          })}`;
        };
        sectionCounterUpdaters.push(updateSecCount);

        const sectionExpertField = fields.find((fld) => Boolean(fld && fld.expert_lookup));
        const sectionExpertLookupMode = sectionExpertField ? sectionExpertField.expert_lookup : "";

        for (const f of fields) {
          const fieldWrap = document.createElement("div");
          fieldWrap.className = "builder-field";

          const labelRow = document.createElement("div");
          labelRow.className = "builder-label-row";
          const lbl = document.createElement("label");
          lbl.className = "builder-label";
          const inputId = `bf_${docId}_${f.key}`.replace(/[^A-Za-z0-9_-]/g, "_");
          lbl.setAttribute("for", inputId);
          lbl.textContent = f.label;
          labelRow.appendChild(lbl);

          const reqTag = document.createElement("span");
          reqTag.className = "builder-required-tag";
          reqTag.textContent = tr("studio.requiredTag");
          if (!f.required && !f.required_if) {
            reqTag.classList.add("hidden");
          }
          labelRow.appendChild(reqTag);
          fieldReqTagMap[f.key] = reqTag;

          if (f.sensitive) {
            const badge = document.createElement("span");
            badge.className = "builder-sensitive-tag";
            badge.textContent = tr(f.required || f.required_if ? "studio.privateNoAi" : "studio.optionalPrivate");
            labelRow.appendChild(badge);
          } else if (f.optional_tag && !f.required && !f.required_if) {
            const optBadge = document.createElement("span");
            optBadge.className = "builder-sensitive-tag";
            optBadge.textContent = tr("studio.optionalTag");
            labelRow.appendChild(optBadge);
          }
          fieldWrap.appendChild(labelRow);
          fieldWrapMap[f.key] = fieldWrap;

          if (f.expert_lookup) {
            const lookupMode = f.expert_lookup;
            const lookupHint =
              lookupMode === "grant_leader"
                ? tr("studio.hintLeader")
                : tr("studio.hintStaff");
            const lookupBox = buildExpertSearchWidget(
              lookupHint,
              (picked, btnEl) => {
                if (picked && picked.name) {
                  setBuilderFieldValue(f.key, picked.name);
                }
                if (picked && picked.staff_id) {
                  setBuilderFieldValue("staff_id", picked.staff_id);
                  fetchAndApplyExpertProfile(picked.staff_id, lookupMode, null, btnEl);
                }
              },
              (sid, btnEl) => {
                setBuilderFieldValue("staff_id", sid);
                fetchAndApplyExpertProfile(sid, lookupMode, null, btnEl);
              }
            );
            fieldWrap.appendChild(lookupBox);
          }

          let control;
          const savedVal = draft.values[f.key] || "";
          if (f.type === "textarea") {
            control = document.createElement("textarea");
            control.className = "builder-textarea";
            control.rows = 3;
            control.placeholder = f.placeholder || "";
            control.value = savedVal;
          } else if (f.type === "select" && Array.isArray(f.options)) {
            control = document.createElement("select");
            control.className = "builder-select";
            for (const optVal of f.options) {
              const opt = document.createElement("option");
              opt.value = optVal;
              opt.textContent = optVal || tr("studio.selectOption");
              if (optVal === savedVal) opt.selected = true;
              control.appendChild(opt);
            }
          } else if (f.type === "date") {
            control = document.createElement("input");
            control.type = "date";
            control.className = "builder-input";
            control.value = dmyToIso(savedVal);
          } else {
            control = document.createElement("input");
            control.type = "text";
            control.className = "builder-input";
            control.placeholder = f.placeholder || "";
            control.value = savedVal;
          }
          control.id = inputId;
          if (f.readonly) {
            control.readOnly = true;
            control.setAttribute("aria-readonly", "true");
          }
          control.dataset.fieldKey = f.key;
          const syncVal = () => {
            if (draft.aiFilled && draft.aiFilled[f.key]) {
              delete draft.aiFilled[f.key];
              markAiFilled(f.key, false);
            }
            draft.values[f.key] = control.type === "date" ? isoToDmy(control.value) : control.value;
            draft.updatedAt = Date.now();
            persistFormDrafts();
            updateSecCount();
            refreshFormProgress();
          };
          control.addEventListener("input", syncVal);
          control.addEventListener("change", syncVal);

          inputMap[f.key] = control;
          if (draft.aiFilled && draft.aiFilled[f.key]) markAiFilled(f.key, true);

          if (f.widget === "co_researchers_picker") {
            const maxCoRows = f.max_rows || 5;
            let coRows = parseCoResearcherRows(savedVal, maxCoRows);
            let lastSyncedRaw = savedVal;

            const pickerWrap = document.createElement("div");
            pickerWrap.className = "co-researchers-widget";

            const coLookup = buildExpertSearchWidget(
              tr("studio.coSearchHint"),
              (picked) => {
                if (coRows.length >= maxCoRows) {
                  showToast(tr("studio.coMax", { n: maxCoRows }));
                  return;
                }
                const pickedId = String((picked && picked.staff_id) || "").trim();
                if (pickedId && coRows.some((r) => r.staff_id === pickedId)) {
                  showToast(tr("studio.coDuplicate", { id: pickedId }));
                  return;
                }
                coRows.push({
                  name: String((picked && picked.name) || "").trim(),
                  staff_id: pickedId,
                  next_leader: coRows.length === 0,
                });
                commitCoRows();
                renderCoTable();
                showToast(tr("studio.coAdded", { name: picked.name, id: pickedId }));
              }
            );
            pickerWrap.appendChild(coLookup);

            const tableWrap = document.createElement("div");
            tableWrap.className = "co-researchers-table-wrap";
            pickerWrap.appendChild(tableWrap);

            const footerRow = document.createElement("div");
            footerRow.className = "co-researchers-footer";
            const countBadge = document.createElement("span");
            countBadge.className = "co-researchers-count";
            const addManualBtn = document.createElement("button");
            addManualBtn.type = "button";
            addManualBtn.className = "btn-co-add-manual";
            addManualBtn.textContent = tr("studio.addManualRow");
            footerRow.appendChild(countBadge);
            footerRow.appendChild(addManualBtn);
            pickerWrap.appendChild(footerRow);

            const commitCoRows = () => {
              const serialized = serializeCoResearcherRows(coRows);
              lastSyncedRaw = serialized;
              control.value = serialized;
              draft.values[f.key] = serialized;
              draft.updatedAt = Date.now();
              persistFormDrafts();
              updateSecCount();
              refreshFormProgress();
            };

            const renderCoTable = () => {
              tableWrap.replaceChildren();
              countBadge.textContent = tr("studio.coCount", { n: coRows.length, max: maxCoRows });
              addManualBtn.disabled = coRows.length >= maxCoRows;

              if (coRows.length === 0) {
                const emptyNote = document.createElement("div");
                emptyNote.className = "co-researchers-empty";
                emptyNote.textContent = tr("studio.coEmpty");
                tableWrap.appendChild(emptyNote);
                return;
              }

              const headEl = document.createElement("div");
              headEl.className = "co-researcher-row co-researcher-head";
              headEl.innerHTML = `
                <span>No.</span>
                <span>Name / Nama</span>
                <span>${escapeHtml(tr("studio.colStaffId"))}</span>
                <span title="Please tick (√) one only / Sila tanda (√) 1 sahaja">${escapeHtml(tr("studio.colNextLeader"))}</span>
                <span></span>
              `;
              tableWrap.appendChild(headEl);

              coRows.forEach((rowObj, rIdx) => {
                const rEl = document.createElement("div");
                rEl.className = "co-researcher-row";

                const numSpan = document.createElement("span");
                numSpan.className = "co-col-num";
                numSpan.textContent = `${rIdx + 1}.`;

                const nameInp = document.createElement("input");
                nameInp.type = "text";
                nameInp.className = "builder-input co-col-input";
                nameInp.placeholder = tr("studio.fullName");
                nameInp.value = rowObj.name;
                nameInp.addEventListener("input", () => {
                  rowObj.name = nameInp.value;
                  commitCoRows();
                });

                const idWrap = document.createElement("div");
                idWrap.className = "co-id-cell-wrap";

                const idInp = document.createElement("input");
                idInp.type = "text";
                idInp.className = "builder-input co-col-input co-col-id";
                idInp.placeholder = tr("studio.idOrName");
                idInp.value = rowObj.staff_id;
                idInp.addEventListener("input", () => {
                  rowObj.staff_id = idInp.value;
                  commitCoRows();
                });

                const idFindBtn = document.createElement("button");
                idFindBtn.type = "button";
                idFindBtn.className = "btn-co-id-lookup";
                idFindBtn.title = tr("studio.coLookupTitle");
                idFindBtn.textContent = "ID→";

                const coResults = document.createElement("div");
                coResults.className = "expert-results-list co-id-results hidden";
                const fillCoRow = (item) => {
                  rowObj.name = item.name;
                  rowObj.staff_id = item.staff_id;
                  nameInp.value = rowObj.name;
                  idInp.value = rowObj.staff_id;
                  commitCoRows();
                  showToast(tr("studio.coFilled", { name: rowObj.name, id: rowObj.staff_id }));
                };
                const lookupCoById = () => {
                  const raw = idInp.value.trim() || nameInp.value.trim();
                  const sid = extractStaffIdInput(raw);
                  if (!sid) {
                    if (raw.length < 2) {
                      showToast(tr("studio.coNeedQuery"));
                      return;
                    }
                    searchExpertsInto(raw, coResults, idFindBtn, fillCoRow);
                    return;
                  }
                  idFindBtn.disabled = true;
                  fetch(`/api/uum-experts/search?q=${encodeURIComponent(sid)}`)
                    .then((res) => res.json().then((p) => ({ ok: res.ok, p })))
                    .then(({ ok, p }) => {
                      const first = ok && p && Array.isArray(p.results) && p.results[0] ? p.results[0] : null;
                      if (!first || !first.name) {
                        showToast(tr("studio.coNotFound", { id: sid }));
                        return;
                      }
                      fillCoRow({ name: first.name, staff_id: first.staff_id || sid });
                    })
                    .catch(() => {
                      showToast(tr("studio.coLookupDown"));
                    })
                    .finally(() => {
                      idFindBtn.disabled = false;
                    });
                };

                idFindBtn.addEventListener("click", lookupCoById);
                idInp.addEventListener("keydown", (ev) => {
                  if (ev.key === "Enter") {
                    ev.preventDefault();
                    lookupCoById();
                  }
                });
                idWrap.appendChild(idInp);
                idWrap.appendChild(idFindBtn);
                idWrap.appendChild(coResults);

                const tickWrap = document.createElement("label");
                tickWrap.className = "co-col-tick";
                tickWrap.title = tr("studio.coTickTitle");
                const tickCb = document.createElement("input");
                tickCb.type = "checkbox";
                tickCb.checked = Boolean(rowObj.next_leader);
                tickCb.addEventListener("change", () => {
                  const checkedNow = tickCb.checked;
                  for (let i = 0; i < coRows.length; i++) {
                    coRows[i].next_leader = i === rIdx ? checkedNow : false;
                  }
                  commitCoRows();
                  renderCoTable();
                });
                const tickMark = document.createElement("span");
                tickMark.textContent = "√";
                tickWrap.appendChild(tickCb);
                tickWrap.appendChild(tickMark);

                const delBtn = document.createElement("button");
                delBtn.type = "button";
                delBtn.className = "btn-co-remove";
                delBtn.title = tr("studio.coRemove");
                delBtn.textContent = "×";
                delBtn.addEventListener("click", () => {
                  coRows.splice(rIdx, 1);
                  commitCoRows();
                  renderCoTable();
                });

                rEl.appendChild(numSpan);
                rEl.appendChild(nameInp);
                rEl.appendChild(idWrap);
                rEl.appendChild(tickWrap);
                rEl.appendChild(delBtn);
                tableWrap.appendChild(rEl);
              });
            };

            addManualBtn.addEventListener("click", () => {
              if (coRows.length >= maxCoRows) return;
              coRows.push({ name: "", staff_id: "", next_leader: coRows.length === 0 });
              commitCoRows();
              renderCoTable();
            });

            widgetSyncUpdaters.push(() => {
              if (control.value !== lastSyncedRaw) {
                lastSyncedRaw = control.value;
                coRows = parseCoResearcherRows(control.value, maxCoRows);
                renderCoTable();
              }
            });

            control.classList.add("hidden");
            renderCoTable();
            fieldWrap.appendChild(pickerWrap);
          }

          if (f.key === "gantt_milestones_rows") {
            const ganttWrap = document.createElement("div");
            ganttWrap.className = "gantt-matrix-widget";

            const gHead = document.createElement("div");
            gHead.className = "gantt-matrix-head";
            const gCaption = document.createElement("span");
            gCaption.className = "gantt-matrix-caption";
            gCaption.textContent = tr("studio.ganttCaption");
            gHead.appendChild(gCaption);
            ganttWrap.appendChild(gHead);

            const tableWrap = document.createElement("div");
            tableWrap.className = "gantt-matrix-table-wrap";
            const table = document.createElement("table");
            table.className = "gantt-matrix-table";

            const thead = document.createElement("thead");
            const hRow = document.createElement("tr");
            const headers = [
              { label: tr("studio.ganttActivity"), cls: "" },
              { label: tr("studio.ganttDeliverable"), cls: "" },
              { label: "Q1", cls: "gantt-q-col" },
              { label: "Q2", cls: "gantt-q-col" },
              { label: "Q3", cls: "gantt-q-col" },
              { label: "Q4", cls: "gantt-q-col" },
              { label: "", cls: "gantt-q-col" },
            ];
            for (const hd of headers) {
              const th = document.createElement("th");
              th.scope = "col";
              if (hd.cls) th.className = hd.cls;
              th.textContent = hd.label;
              hRow.appendChild(th);
            }
            thead.appendChild(hRow);
            table.appendChild(thead);

            const tbody = document.createElement("tbody");
            table.appendChild(tbody);
            tableWrap.appendChild(table);
            ganttWrap.appendChild(tableWrap);

            let ganttRows = parseGanttRowsForWidget(draft.values[f.key] || "");
            if (ganttRows.length === 0) {
              ganttRows = [{ activity: "", deliverable: "", quarters: [false, false, false, false], customTimeline: "" }];
            }

            const syncGanttToControl = () => {
              const serialized = serializeGanttRows(ganttRows);
              control.value = serialized;
              draft.values[f.key] = serialized;
              draft.updatedAt = Date.now();
              persistFormDrafts();
              updateSecCount();
              refreshFormProgress();
            };

            const renderGanttMatrix = () => {
              tbody.replaceChildren();
              ganttRows.forEach((rowObj, rowIdx) => {
                const rowEl = document.createElement("tr");

                const tdAct = document.createElement("td");
                const actInp = document.createElement("input");
                actInp.type = "text";
                actInp.className = "gantt-matrix-input";
                actInp.value = rowObj.activity;
                actInp.placeholder = tr("studio.ganttActPh");
                actInp.setAttribute("aria-label", tr("studio.ganttActLabel", { n: rowIdx + 1 }));
                actInp.addEventListener("input", () => {
                  rowObj.activity = actInp.value;
                  syncGanttToControl();
                });
                tdAct.appendChild(actInp);
                rowEl.appendChild(tdAct);

                const tdDeliv = document.createElement("td");
                const delivInp = document.createElement("input");
                delivInp.type = "text";
                delivInp.className = "gantt-matrix-input";
                delivInp.value = rowObj.deliverable;
                delivInp.placeholder = tr("studio.ganttDelivPh");
                delivInp.setAttribute("aria-label", tr("studio.ganttDelivLabel", { n: rowIdx + 1 }));
                delivInp.addEventListener("input", () => {
                  rowObj.deliverable = delivInp.value;
                  syncGanttToControl();
                });
                tdDeliv.appendChild(delivInp);
                rowEl.appendChild(tdDeliv);

                for (let qi = 0; qi < 4; qi += 1) {
                  const tdQ = document.createElement("td");
                  tdQ.style.textAlign = "center";
                  const qBtn = document.createElement("button");
                  qBtn.type = "button";
                  qBtn.className = "gantt-q-btn";
                  const isOn = Boolean(rowObj.quarters[qi]);
                  qBtn.setAttribute("aria-pressed", isOn ? "true" : "false");
                  qBtn.setAttribute("aria-label", tr("studio.ganttQuarterLabel", { n: rowIdx + 1, q: qi + 1 }));
                  qBtn.textContent = `Q${qi + 1}`;
                  qBtn.addEventListener("click", () => {
                    rowObj.quarters[qi] = !rowObj.quarters[qi];
                    rowObj.customTimeline = "";
                    qBtn.setAttribute("aria-pressed", rowObj.quarters[qi] ? "true" : "false");
                    syncGanttToControl();
                  });
                  tdQ.appendChild(qBtn);
                  rowEl.appendChild(tdQ);
                }

                const tdRm = document.createElement("td");
                tdRm.style.textAlign = "center";
                const rmBtn = document.createElement("button");
                rmBtn.type = "button";
                rmBtn.className = "gantt-row-remove";
                rmBtn.title = tr("studio.ganttRemoveTitle");
                rmBtn.setAttribute("aria-label", tr("studio.ganttRemoveLabel", { n: rowIdx + 1 }));
                rmBtn.appendChild(createIconNode(ICONS.close));
                rmBtn.addEventListener("click", () => {
                  ganttRows.splice(rowIdx, 1);
                  if (ganttRows.length === 0) {
                    ganttRows.push({ activity: "", deliverable: "", quarters: [false, false, false, false], customTimeline: "" });
                  }
                  renderGanttMatrix();
                  syncGanttToControl();
                });
                tdRm.appendChild(rmBtn);
                rowEl.appendChild(tdRm);

                tbody.appendChild(rowEl);
              });
            };

            const gFooter = document.createElement("div");
            gFooter.className = "gantt-matrix-footer";
            const addRowBtn = document.createElement("button");
            addRowBtn.type = "button";
            addRowBtn.className = "btn-gantt-add";
            addRowBtn.textContent = tr("studio.addMilestone");
            addRowBtn.addEventListener("click", () => {
              ganttRows.push({ activity: "", deliverable: "", quarters: [false, false, false, false], customTimeline: "" });
              renderGanttMatrix();
            });
            gFooter.appendChild(addRowBtn);
            ganttWrap.appendChild(gFooter);

            const rawDetails = document.createElement("details");
            rawDetails.className = "gantt-raw-details";
            const rawSummary = document.createElement("summary");
            rawSummary.className = "gantt-raw-summary";
            rawSummary.textContent = tr("studio.ganttRaw");
            rawDetails.appendChild(rawSummary);
            rawDetails.appendChild(control);
            ganttWrap.appendChild(rawDetails);

            control.addEventListener("input", () => {
              const reparsed = parseGanttRowsForWidget(control.value);
              ganttRows = reparsed.length > 0 ? reparsed : [{ activity: "", deliverable: "", quarters: [false, false, false, false], customTimeline: "" }];
              renderGanttMatrix();
            });

            widgetSyncUpdaters.push(() => {
              const reparsed = parseGanttRowsForWidget(draft.values[f.key] || "");
              ganttRows = reparsed.length > 0 ? reparsed : [{ activity: "", deliverable: "", quarters: [false, false, false, false], customTimeline: "" }];
              renderGanttMatrix();
            });

            renderGanttMatrix();
            fieldWrap.appendChild(ganttWrap);
          } else if (f.staff_id_lookup) {
            const staffRow = document.createElement("div");
            staffRow.className = "staff-id-input-row";
            const lookupBtn = document.createElement("button");
            lookupBtn.type = "button";
            lookupBtn.className = "btn-staff-id-lookup";
            lookupBtn.textContent = tr("studio.retrieveAutofill");
            lookupBtn.title = tr("studio.retrieveTitle");
            const staffResults = document.createElement("div");
            staffResults.className = "expert-results-list hidden";
            const triggerStaffIdAutofill = () => {
              const raw = control.value.trim();
              const sid = extractStaffIdInput(raw);
              if (sid) {
                fetchAndApplyExpertProfile(sid, f.staff_id_lookup, null, lookupBtn);
                return;
              }
              if (raw.length < 2) {
                showToast(tr("studio.retrieveNeed"));
                return;
              }
              searchExpertsInto(raw, staffResults, lookupBtn, (item) => {
                fetchAndApplyExpertProfile(item.staff_id, f.staff_id_lookup, null, lookupBtn);
              });
            };
            lookupBtn.addEventListener("click", triggerStaffIdAutofill);
            control.addEventListener("keydown", (ev) => {
              if (ev.key === "Enter") {
                ev.preventDefault();
                triggerStaffIdAutofill();
              }
            });
            staffRow.appendChild(control);
            staffRow.appendChild(lookupBtn);
            fieldWrap.appendChild(staffRow);
            fieldWrap.appendChild(staffResults);
          } else if (f.signature) {
            lbl.id = `${inputId}_label`;
            lbl.removeAttribute("for");
            fieldWrap.appendChild(buildSignatureControl(docId, f, lbl));
          } else {
            if (f.key === "staff_id" && sectionExpertLookupMode) {
              control.addEventListener("keydown", (ev) => {
                if (ev.key === "Enter") {
                  const sid = extractStaffIdInput(control.value);
                  if (sid) {
                    ev.preventDefault();
                    fetchAndApplyExpertProfile(sid, sectionExpertLookupMode, null, null);
                  }
                }
              });
            }
            fieldWrap.appendChild(control);
          }
          const warnSpan = document.createElement("div");
          warnSpan.className = "builder-field-warning hidden";
          fieldWrap.appendChild(warnSpan);
          fieldWarnMap[f.key] = warnSpan;
          stack.appendChild(fieldWrap);
        }

        updateSecCount();
        secInner.appendChild(stack);
        secDetails.appendChild(secInner);
        optBody.appendChild(secDetails);
      });

      refreshFormProgress();

      // Action Buttons Row: Preview Complete Proposal + Download Single Complete .docx
      const isGrantProposal = String(docId || "").toUpperCase() === "FORM-RMC-073";
      const exportRow = document.createElement("div");
      exportRow.className = "builder-export-actions";

      const btnPreviewMcp = document.createElement("button");
      btnPreviewMcp.type = "button";
      btnPreviewMcp.className = "btn-preview-mcp";
      btnPreviewMcp.id = "btnPreviewFilledDocx";
      btnPreviewMcp.innerHTML = `${ICONS.doc}<span>${
        escapeHtml(tr(isGrantProposal ? "studio.previewProposal" : "studio.previewFilled"))
      }</span>`;
      exportRow.appendChild(btnPreviewMcp);

      const btnExportOfficial = document.createElement("button");
      btnExportOfficial.type = "button";
      btnExportOfficial.className = "btn-export-docx";
      btnExportOfficial.id = "btnDownloadFilledDocx";
      btnExportOfficial.innerHTML = `${ICONS.download}<span>${
        escapeHtml(tr(isGrantProposal ? "studio.downloadProposalDocx" : "studio.downloadFilledDocx"))
      }</span>`;
      exportRow.appendChild(btnExportOfficial);

      optBody.appendChild(exportRow);

      // Live Unified Proposal / Form Preview Container (hidden until user clicks Preview)
      const mcpPreviewBox = document.createElement("div");
      mcpPreviewBox.className = "builder-mcp-preview-box hidden";
      mcpPreviewBox.id = "builderMcpPreviewBox";
      optBody.appendChild(mcpPreviewBox);

      details.appendChild(optBody);
      rightCol.appendChild(details);

      // Wire Auto-Fill (reusable by manual button click and CV/PDF upload)
      const btnAuto = autoCard.querySelector("#btnBuilderAutoFill");
      const autoStatus = autoCard.querySelector("#builderAutoFillStatus");
      const autoStatusText = autoCard.querySelector("#builderAutoFillStatusText");
      let autoStatusTimer = null;
      // Shows the current step with elapsed seconds; text=null hides it and re-enables the buttons.
      const setAutoFillStatus = (text) => {
        if (autoStatusTimer) clearInterval(autoStatusTimer);
        autoStatusTimer = null;
        const busy = text !== null;
        autoStatus.classList.toggle("hidden", !busy);
        autoCard.setAttribute("aria-busy", String(busy));
        if (btnAuto) btnAuto.disabled = busy;
        if (btnUploadCv) btnUploadCv.disabled = busy;
        if (!busy) return;
        const started = Date.now();
        const tick = () => {
          autoStatusText.textContent = `${text} ${Math.floor((Date.now() - started) / 1000)}s`;
        };
        tick();
        autoStatusTimer = setInterval(tick, 1000);
      };
      const runAutoFill = (overrideText) => {
        const ctxText = String(overrideText || (ctxTextarea ? ctxTextarea.value : "") || "").trim();
        if (!ctxText) {
          setAutoFillStatus(null);
          showToast(tr("studio.autofillNeed"));
          return;
        }
        setAutoFillStatus(tr("autofill.working"));
        fetch("/api/form-autofill", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ doc_id: docId, context_text: ctxText }),
        })
          .then((res) => (res.ok ? res.json() : { values: {} }))
          .then((resp) => {
            const suggested = {};
            const fromServer = (resp && resp.values) || {};
            for (const k of Object.keys(fromServer)) {
              if (inputMap[k]) suggested[k] = fromServer[k];
            }
            draft.aiFilled = isPlainRecord(draft.aiFilled) ? draft.aiFilled : {};
            const before = { values: { ...draft.values }, aiFilled: { ...draft.aiFilled } };
            const { applied, kept } = mergeAutofillValues(draft.values, suggested, draft.aiFilled);
            for (const k of applied) {
              draft.values[k] = setFieldControlValue(inputMap[k], String(suggested[k]).trim());
              draft.aiFilled[k] = true;
              markAiFilled(k, true);
            }
            if (applied.length > 0) {
              draft.updatedAt = Date.now();
              persistFormDrafts();
              if (autoDetails) autoDetails.open = false;
            }
            refreshAllSectionCounters();
            if (applied.length === 0) {
              showToast(tr(kept.length > 0 ? "autofill.onlyKept" : "autofill.nothing", { kept: kept.length }));
              return;
            }
            const message = kept.length > 0
              ? tr("autofill.filledKept", { n: applied.length, kept: kept.length })
              : tr("autofill.filled", { n: applied.length });
            showUndoToast(message, () => {
              for (const k of applied) {
                const prev = before.values[k] || "";
                draft.values[k] = prev;
                if (inputMap[k]) setFieldControlValue(inputMap[k], prev);
                markAiFilled(k, Boolean(before.aiFilled[k]));
              }
              draft.aiFilled = before.aiFilled;
              draft.updatedAt = Date.now();
              persistFormDrafts();
              refreshAllSectionCounters();
            }, tr("autofill.undone"));
          })
          .catch(() => {
            showToast(tr("studio.autofillOffline"));
          })
          .finally(() => {
            setAutoFillStatus(null);
          });
      };

      if (btnAuto) {
        btnAuto.addEventListener("click", () => runAutoFill(""));
      }

      // Wire Upload PDF / CV / Proposal
      if (btnUploadCv && cvFileInput) {
        btnUploadCv.addEventListener("click", () => {
          cvFileInput.click();
        });
        cvFileInput.addEventListener("change", () => {
          const picked = cvFileInput.files && cvFileInput.files[0];
          if (!picked) return;
          setAutoFillStatus(tr("autofill.reading", { file: picked.name }));
          fetch("/api/form-extract-file", {
            method: "POST",
            headers: {
              "Content-Type": "application/octet-stream",
              "X-File-Name": encodeURIComponent(picked.name || "uploaded_file"),
            },
            body: picked,
          })
            .then((res) =>
              res.text().then((rawText) => {
                let payload = null;
                try {
                  payload = rawText ? JSON.parse(rawText) : null;
                } catch (_) {
                  payload = null;
                }
                if (!res.ok) {
                  const errMsg =
                    (payload && payload.error) ||
                    (res.status === 404
                      ? tr("studio.upload404")
                      : tr("studio.extractFailed", { status: res.status }));
                  throw new Error(errMsg);
                }
                if (!payload) {
                  throw new Error(tr("studio.badResponse"));
                }
                return payload;
              })
            )
            .then((data) => {
              const extractedText = String((data && data.text) || "").trim();
              const fname = String((data && data.filename) || picked.name);
              const existingNote = (ctxTextarea ? ctxTextarea.value : "").trim();
              const combined = existingNote && !existingNote.includes(extractedText.slice(0, 60))
                ? `${existingNote}\n\n${tr("studio.extractedFrom", { file: fname })}\n${extractedText}`.slice(0, 12000)
                : extractedText;
              if (ctxTextarea) ctxTextarea.value = combined;
              draft.contextNote = combined;
              draft.uploadedFileName = tr("studio.chars", { name: fname, n: extractedText.length });
              if (uploadedChipName) uploadedChipName.textContent = tr("studio.attached", { name: draft.uploadedFileName });
              if (uploadedChip) uploadedChip.classList.remove("hidden");
              runAutoFill(combined);
            })
            .catch((err) => {
              setAutoFillStatus(null);
              showToast((err && err.message) || tr("studio.readFailed"));
            })
            .finally(() => {
              cvFileInput.value = "";
            });
        });
      }

      if (btnRemoveUploadedCv) {
        btnRemoveUploadedCv.addEventListener("click", () => {
          draft.uploadedFileName = "";
          if (uploadedChip) uploadedChip.classList.add("hidden");
          if (uploadedChipName) uploadedChipName.textContent = "";
        });
      }

      // Clear form: drop this form's saved draft and signatures, then re-render so typing starts a fresh draft.
      const btnClear = autoCard.querySelector("#btnBuilderClear");
      if (btnClear) {
        btnClear.addEventListener("click", () => {
          const removedDraft = state.formDraftByDoc[docId];
          const removedSignatures = formSignatures[docId];
          delete state.formDraftByDoc[docId];
          delete formSignatures[docId];
          persistFormDrafts();
          renderFormBuilderSchema(schema, docMeta);
          showUndoToast(tr("studio.formCleared"), () => {
            if (removedDraft) state.formDraftByDoc[docId] = removedDraft;
            if (removedSignatures) formSignatures[docId] = removedSignatures;
            persistFormDrafts();
            renderFormBuilderSchema(schema, docMeta);
          }, tr("drafts.restored"));
        });
      }

      const buildSafeTable = (headers, rowsData, extraClass = "") => {
        const wrap = document.createElement("div");
        wrap.className = `proposal-table-wrap ${extraClass}`.trim();
        const tbl = document.createElement("table");
        tbl.className = "proposal-doc-table";
        const thead = document.createElement("thead");
        const htr = document.createElement("tr");
        for (const h of headers) {
          const th = document.createElement("th");
          th.textContent = h;
          htr.appendChild(th);
        }
        thead.appendChild(htr);
        tbl.appendChild(thead);

        const tbody = document.createElement("tbody");
        for (const row of rowsData) {
          const tr = document.createElement("tr");
          if (row && row._isTotal) tr.className = "proposal-table-total-row";
          const cells = Array.isArray(row) ? row : row.cells || [];
          for (const cell of cells) {
            const td = document.createElement("td");
            if (isPlainRecord(cell)) {
              td.textContent = String(cell.text || "");
              if (cell.className) td.className = cell.className;
            } else {
              td.textContent = String(cell == null ? "" : cell);
            }
            tr.appendChild(td);
          }
          tbody.appendChild(tr);
        }
        tbl.appendChild(tbody);
        wrap.appendChild(tbl);
        return wrap;
      };

      const renderUnifiedProposalPreview = (data) => {
        const rep = (data && data.report) || {};
        const filledList = Array.isArray(rep.filled) ? rep.filled : [];
        const autoList = Array.isArray(rep.auto_propagated) ? rep.auto_propagated : [];
        const previews = Array.isArray(data && data.sections_preview) ? data.sections_preview : [];
        const pdoc = data && data.proposal_document ? data.proposal_document : null;

        mcpPreviewBox.replaceChildren();

        // Top toolbar
        const metaBar = document.createElement("div");
        metaBar.className = "builder-mcp-preview-meta proposal-preview-toolbar";

        const metaLeft = document.createElement("div");
        metaLeft.className = "proposal-preview-meta-left";
        const titleEl = document.createElement("strong");
        titleEl.textContent =
          pdoc && pdoc.is_grant_proposal
            ? tr("studio.previewTitleGrant")
            : tr("studio.previewTitleForm");
        const statsEl = document.createElement("span");
        const extraTag = rep.appendix_appended ? tr("studio.previewAppendix") : "";
        statsEl.textContent = tr("studio.previewStats", { cells: filledList.length, auto: autoList.length, extra: extraTag });
        metaLeft.appendChild(titleEl);
        metaLeft.appendChild(statsEl);

        const metaActions = document.createElement("div");
        metaActions.className = "proposal-preview-actions";

        const btnPrint = document.createElement("button");
        btnPrint.type = "button";
        btnPrint.className = "btn-proposal-tool";
        btnPrint.textContent = tr("studio.printPdf");
        btnPrint.addEventListener("click", () => {
          window.print();
        });

        const modeTabs = document.createElement("div");
        modeTabs.className = "preview-mode-tabs";
        modeTabs.setAttribute("role", "tablist");
        modeTabs.setAttribute("aria-label", tr("studio.previewFormat"));

        const btnModeSheet = document.createElement("button");
        btnModeSheet.type = "button";
        btnModeSheet.className = "preview-mode-tab";
        btnModeSheet.setAttribute("role", "tab");
        btnModeSheet.setAttribute("aria-selected", "true");
        btnModeSheet.textContent = tr("studio.proposalSheet");

        const btnModeXml = document.createElement("button");
        btnModeXml.type = "button";
        btnModeXml.className = "preview-mode-tab";
        btnModeXml.setAttribute("role", "tab");
        btnModeXml.setAttribute("aria-selected", "false");
        btnModeXml.textContent = tr("studio.wordXml");

        modeTabs.appendChild(btnModeSheet);
        modeTabs.appendChild(btnModeXml);

        metaActions.appendChild(modeTabs);
        metaActions.appendChild(btnPrint);
        metaBar.appendChild(metaLeft);
        metaBar.appendChild(metaActions);
        mcpPreviewBox.appendChild(metaBar);

        let sheetElRef = null;

        // Unified Single-Document Sheet
        if (pdoc) {
          const sheet = document.createElement("article");
          sheetElRef = sheet;
          sheet.className = "proposal-doc-sheet";
          sheet.id = "proposalDocSheet";

          const banner = document.createElement("header");
          banner.className = "proposal-doc-banner";
          const uni = document.createElement("div");
          uni.className = "proposal-doc-uni";
          uni.textContent = "UNIVERSITI UTARA MALAYSIA";
          const h3 = document.createElement("h3");
          h3.className = "proposal-doc-title";
          h3.textContent = pdoc.title || tr("studio.officialProposal");
          const sub = document.createElement("div");
          sub.className = "proposal-doc-sub";
          sub.textContent = `${pdoc.form_code || docId} • ${pdoc.department || "UUM"} • ${tr("studio.fieldsCompleted", { filled: pdoc.filled_count, total: pdoc.total_fields })}`;
          banner.appendChild(uni);
          banner.appendChild(h3);
          banner.appendChild(sub);
          sheet.appendChild(banner);

          const structuredTableKeys = new Set([
            "co_researchers_rows",
            "grant_track_rows",
            "publication_rows",
            "gantt_milestones_rows",
            "vote_11000",
            "vote_21000",
            "vote_24000",
            "vote_27000",
            "vote_28000",
            "vote_29000",
            "vote_35000",
            "requested_budget",
          ]);

          const tables = pdoc.tables || {};

          for (const sec of Array.isArray(pdoc.sections) ? pdoc.sections : []) {
            const secEl = document.createElement("section");
            secEl.className = "proposal-doc-section";

            const secHead = document.createElement("div");
            secHead.className = "proposal-doc-section-head";
            const secH = document.createElement("h4");
            secH.textContent = sec.title || tr("studio.sectionFallback");
            const secCnt = document.createElement("span");
            secCnt.textContent = tr("studio.sectionFilled", { filled: sec.filled_count || 0, total: sec.total_count || 0 });
            secHead.appendChild(secH);
            secHead.appendChild(secCnt);
            secEl.appendChild(secHead);

            const kvGrid = document.createElement("div");
            kvGrid.className = "proposal-kv-grid";
            let hasKv = false;
            const narrativeFields = [];

            for (const fld of Array.isArray(sec.fields) ? sec.fields : []) {
              if (pdoc.is_grant_proposal && structuredTableKeys.has(fld.key)) {
                continue;
              }
              if (fld.type === "textarea") {
                narrativeFields.push(fld);
                continue;
              }
              hasKv = true;
              const row = document.createElement("div");
              row.className = "proposal-kv-item";
              const kEl = document.createElement("div");
              kEl.className = "proposal-kv-label";
              kEl.textContent = fld.label || fld.key;
              if (fld.auto_propagated) {
                const tag = document.createElement("span");
                tag.className = "proposal-auto-badge";
                tag.textContent = tr("studio.autoBadge");
                kEl.appendChild(tag);
              }
              const vEl = document.createElement("div");
              vEl.className = `proposal-kv-val${fld.value ? "" : " is-empty"}`;
              vEl.textContent = fld.value || "—";
              row.appendChild(kEl);
              row.appendChild(vEl);
              kvGrid.appendChild(row);
            }
            if (hasKv) secEl.appendChild(kvGrid);

            for (const nf of narrativeFields) {
              const blk = document.createElement("div");
              blk.className = "proposal-narrative-block";
              const lbl = document.createElement("div");
              lbl.className = "proposal-kv-label";
              lbl.textContent = nf.label || nf.key;
              const body = document.createElement("div");
              body.className = `proposal-narrative-body${nf.value ? "" : " is-empty"}`;
              body.textContent = nf.value || tr("studio.notFilled");
              blk.appendChild(lbl);
              blk.appendChild(body);
              secEl.appendChild(blk);
            }

            // Structured Tables inside corresponding FORM-RMC-073 sections
            if (pdoc.is_grant_proposal) {
              const secTitleLow = String(sec.title || "").toLowerCase();
              if (secTitleLow.includes("section c")) {
                const coList = Array.isArray(tables.co_researchers) ? tables.co_researchers : [];
                const subLbl = document.createElement("div");
                subLbl.className = "proposal-table-caption";
                subLbl.textContent = "C(vi) Other Researchers / Co-Researchers";
                secEl.appendChild(subLbl);
                if (coList.length > 0) {
                  secEl.appendChild(
                    buildSafeTable(
                      [tr("studio.tblNo"), tr("studio.tblName"), `${tr("studio.colStaffId")} (No.Per.)`, tr("studio.colNextLeader")],
                      coList.map((r) => [r.no, r.name, r.staff_id, r.next_leader])
                    )
                  );
                } else {
                  const empty = document.createElement("div");
                  empty.className = "proposal-kv-val is-empty";
                  empty.textContent = tr("studio.noCo");
                  secEl.appendChild(empty);
                }
              }

              if (secTitleLow.includes("section d")) {
                const gList = Array.isArray(tables.grant_track) ? tables.grant_track : [];
                const cap1 = document.createElement("div");
                cap1.className = "proposal-table-caption";
                cap1.textContent = "D(i) 3-Year Research Grants Track Record";
                secEl.appendChild(cap1);
                if (gList.length > 0) {
                  secEl.appendChild(
                    buildSafeTable(
                      [tr("studio.tblNo"), tr("studio.tblResearchTitle"), tr("studio.tblGrant"), tr("studio.tblRole"), tr("studio.tblStart"), tr("studio.tblEnd"), tr("studio.tblStatus")],
                      gList.map((r) => [r.no, r.title, r.grant, r.role, r.start, r.end, r.status])
                    )
                  );
                } else {
                  const e1 = document.createElement("div");
                  e1.className = "proposal-kv-val is-empty";
                  e1.textContent = tr("studio.noGrants");
                  secEl.appendChild(e1);
                }

                const pList = Array.isArray(tables.publications) ? tables.publications : [];
                const cap2 = document.createElement("div");
                cap2.className = "proposal-table-caption";
                cap2.textContent = "D(ii) 3-Year Academic Publications";
                secEl.appendChild(cap2);
                if (pList.length > 0) {
                  secEl.appendChild(
                    buildSafeTable(
                      [tr("studio.tblNo"), tr("studio.tblPubTitle"), tr("studio.tblJournal"), tr("studio.tblYear")],
                      pList.map((r) => [r.no, r.title, r.venue, r.year])
                    )
                  );
                } else {
                  const e2 = document.createElement("div");
                  e2.className = "proposal-kv-val is-empty";
                  e2.textContent = tr("studio.noPubs");
                  secEl.appendChild(e2);
                }
              }

              if (secTitleLow.includes("section e")) {
                const gantt = Array.isArray(tables.gantt_milestones) ? tables.gantt_milestones : [];
                const capG = document.createElement("div");
                capG.className = "proposal-table-caption";
                capG.textContent = "Appendix A — Milestone & Gantt Chart (Q1–Q4)";
                secEl.appendChild(capG);
                if (gantt.length > 0) {
                  secEl.appendChild(
                    buildSafeTable(
                      [tr("studio.tblNo"), tr("studio.ganttActivity"), tr("studio.ganttDeliverable"), "Q1", "Q2", "Q3", "Q4"],
                      gantt.map((item) => {
                        const qs = Array.isArray(item.quarters) ? item.quarters : [false, false, false, false];
                        return [
                          item.no,
                          item.activity,
                          item.deliverable || item.timeline || "",
                          { text: qs[0] ? "■" : "", className: qs[0] ? "gantt-cell-active" : "gantt-cell" },
                          { text: qs[1] ? "■" : "", className: qs[1] ? "gantt-cell-active" : "gantt-cell" },
                          { text: qs[2] ? "■" : "", className: qs[2] ? "gantt-cell-active" : "gantt-cell" },
                          { text: qs[3] ? "■" : "", className: qs[3] ? "gantt-cell-active" : "gantt-cell" },
                        ];
                      }),
                      "proposal-gantt-wrap"
                    )
                  );
                } else {
                  const eg = document.createElement("div");
                  eg.className = "proposal-kv-val is-empty";
                  eg.textContent = tr("studio.noGantt");
                  secEl.appendChild(eg);
                }
              }

              if (secTitleLow.includes("section f")) {
                const vList = Array.isArray(tables.budget_votes) ? tables.budget_votes : [];
                const rows = vList.map((v) => [v.vote, v.details, v.subtotal]);
                if (pdoc.requested_budget) {
                  rows.push({
                    _isTotal: true,
                    cells: ["TOTAL AMOUNT / JUMLAH BESAR", tr("studio.autoSummed"), pdoc.requested_budget],
                  });
                }
                if (rows.length > 0) {
                  secEl.appendChild(buildSafeTable(["Vote / Vot", tr("studio.tblBreakdown"), tr("studio.tblSubtotal")], rows));
                } else {
                  const eb = document.createElement("div");
                  eb.className = "proposal-kv-val is-empty";
                  eb.textContent = tr("studio.noVotes");
                  secEl.appendChild(eb);
                }
              }
            }

            sheet.appendChild(secEl);
          }

          if (pdoc.appendix_included) {
            const foot = document.createElement("div");
            foot.className = "proposal-doc-footer-note";
            foot.textContent = tr("studio.exportReady");
            sheet.appendChild(foot);
          }

          mcpPreviewBox.appendChild(sheet);
        }

        // Optional Raw Word XML Tables Diagnostics (collapsed by default)
        const listEl = document.createElement("div");
        listEl.className = "builder-mcp-preview-list hidden";
        previews.slice(0, 20).forEach((tbl) => {
          const card = document.createElement("div");
          card.className = "builder-mcp-preview-item";
          const head = document.createElement("div");
          head.className = "builder-mcp-preview-heading";
          head.textContent = tr("studio.tableN", { n: tbl.index, heading: tbl.heading || tr("studio.sectionFallback") });
          card.appendChild(head);
          const lines = Array.isArray(tbl.lines) ? tbl.lines : [];
          const pre = document.createElement("div");
          pre.className = "builder-mcp-preview-lines";
          pre.textContent = lines.slice(0, 8).join("\n");
          card.appendChild(pre);
          listEl.appendChild(card);
        });
        mcpPreviewBox.appendChild(listEl);

        const setPreviewMode = (showXml) => {
          btnModeSheet.setAttribute("aria-selected", showXml ? "false" : "true");
          btnModeXml.setAttribute("aria-selected", showXml ? "true" : "false");
          if (sheetElRef) sheetElRef.classList.toggle("hidden", showXml);
          listEl.classList.toggle("hidden", !showXml);
        };
        btnModeSheet.addEventListener("click", () => setPreviewMode(false));
        btnModeXml.addEventListener("click", () => setPreviewMode(true));
      };

      // Wire Preview Complete Proposal (MS Word MCP)
      btnPreviewMcp.addEventListener("click", () => {
        btnPreviewMcp.disabled = true;
        mcpPreviewBox.classList.remove("hidden");
        mcpPreviewBox.replaceChildren();
        const loading = document.createElement("div");
        loading.className = "builder-mcp-preview-loading";
        const sp = document.createElement("span");
        sp.className = "spinner-inline";
        const ltxt = document.createElement("span");
        ltxt.textContent = tr("studio.compiling");
        loading.appendChild(sp);
        loading.appendChild(ltxt);
        mcpPreviewBox.appendChild(loading);

        fetch("/api/form-preview-filled", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ doc_id: docId, values: draft.values, signatures: formSignatures[docId] || {} }),
        })
          .then((res) => {
            if (!res.ok) throw new Error(tr("studio.previewFailed"));
            return res.json();
          })
          .then((data) => {
            renderUnifiedProposalPreview(data);
          })
          .catch(() => {
            mcpPreviewBox.replaceChildren();
            const errBox = document.createElement("div");
            errBox.className = "builder-mcp-preview-loading";
            errBox.textContent = tr("studio.previewFailed");
            mcpPreviewBox.appendChild(errBox);
          })
          .finally(() => {
            btnPreviewMcp.disabled = false;
          });
      });

      const showNextStepsCard = () => {
        persistFormDrafts();
        let card = document.getElementById("builderNextStepsCard");
        if (card) card.remove();
        card = document.createElement("section");
        card.id = "builderNextStepsCard";
        card.className = "builder-next-steps";
        card.setAttribute("role", "status");
        const heading = document.createElement("h3");
        heading.textContent = tr("done.title");
        const intro = document.createElement("p");
        intro.textContent = tr("done.body");
        card.append(heading, intro);
        if (steps.length > 0) {
          const list = document.createElement("ol");
          // The last curated step is the sign-and-submit one, which people most often miss.
          steps.forEach((stepText, i) => {
            const li = document.createElement("li");
            li.textContent = String(stepText);
            if (i === steps.length - 1) li.className = "is-submit";
            list.appendChild(li);
          });
          card.appendChild(list);
        }
        if (packageNext) {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "btn-jump-next-incomplete";
          btn.textContent = tr("package.next", { code: packageNext.code });
          btn.addEventListener("click", () => openFormByDocId(packageNext.doc_id));
          card.appendChild(btn);
        }
        progressCard.after(card);
        card.scrollIntoView({ behavior: scrollBehavior(), block: "nearest" });
      };

      // Wire Download Filled Official Form (.docx) for both topbar and bottom buttons with inline notice
      const setDownloadButtonsDisabled = (disabled) => {
        btnExportOfficial.disabled = disabled;
        if (dom.btnFormStudioDownloadFilled) dom.btnFormStudioDownloadFilled.disabled = disabled;
      };

      const executeOfficialDocxDownload = () => {
        setDownloadButtonsDisabled(true);
        const defaultExt = schema.converted_kind === "excel_cellmap" ? "_filled.xlsx" : "_filled.docx";
        let downloadFilename = `${(schema.form_code || "UUM_Form").replace(/[^A-Za-z0-9._-]+/g, "_")}${defaultExt}`;
        fetch("/api/form-fill-official", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            doc_id: docId,
            values: draft.values,
            signatures: formSignatures[docId] || {},
          }),
        })
          .then(async (res) => {
            if (!res.ok) {
              const err = await res.json().catch(() => ({}));
              throw new Error(err.error || "");
            }
            const disp = res.headers.get("Content-Disposition") || "";
            downloadFilename = parseDispositionFilename(disp, downloadFilename);
            const fitKeys = (res.headers.get("X-Fit-Notices") || "").split(",").filter(Boolean);
            if (fitKeys.length > 0) {
              const schemaFields = (schema.sections || []).flatMap((sec) => sec.fields || []);
              const labels = fitKeys.map((k) => (schemaFields.find((f) => f.key === k) || { label: k }).label);
              showToast(tr("download.fitNotice", { fields: labels.join(", ") }));
            }
            return res.blob();
          })
          .then((blob) => {
            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = downloadFilename;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            setTimeout(() => URL.revokeObjectURL(url), 1500);
            showNextStepsCard();
          })
          .catch((err) => {
            // fetch rejects with TypeError when offline; only server-sent reasons are worth showing as-is.
            showToast((!(err instanceof TypeError) && err.message) || tr("studio.fillFailed"));
          })
          .finally(() => {
            setDownloadButtonsDisabled(false);
          });
      };

      const handleOfficialDownloadClick = (placement) => {
        const existingNotice = document.getElementById("builderMissingNotice");
        if (existingNotice) existingNotice.remove();

        const report = computeProgress(draft.values, schema, docId);
        const clState = computeSupportingChecklist(report, schema, checkedMap);
        const hasBlockingChecklistIncomplete = clState.items.some((ci) => ci.blocking && !ci.checked);
        if (report.ready && !hasBlockingChecklistIncomplete) {
          executeOfficialDocxDownload();
          return;
        }

        const noticeEl = buildInlineMissingNotice(report, clState, {
          onDismiss: () => {
            noticeEl.remove();
          },
          onJump: (fieldKey, secIdx) => jumpToFormField(fieldKey, secIdx),
          onDownloadAnyway: () => executeOfficialDocxDownload(),
        });
        if (placement === "top") {
          optBody.prepend(noticeEl);
        } else {
          exportRow.before(noticeEl);
        }
        noticeEl.scrollIntoView({ behavior: scrollBehavior(), block: "nearest" });
        noticeEl.focus({ preventScroll: true });
      };

      btnExportOfficial.addEventListener("click", () => handleOfficialDownloadClick("bottom"));
      if (dom.btnFormStudioDownloadFilled) {
        dom.btnFormStudioDownloadFilled.classList.remove("hidden");
        if (dom.btnFormStudioDownloadFilledLabel) {
          dom.btnFormStudioDownloadFilledLabel.textContent = tr(isGrantProposal ? "studio.downloadProposal" : "studio.downloadFilled");
        }
        dom.btnFormStudioDownloadFilled.onclick = () => handleOfficialDownloadClick("top");
      }
      if (dom.btnFormStudioSave) dom.btnFormStudioSave.classList.remove("hidden");
    } else {
      if (dom.btnFormStudioDownloadFilled) {
        dom.btnFormStudioDownloadFilled.classList.add("hidden");
        dom.btnFormStudioDownloadFilled.onclick = null;
      }
      const infoCard = document.createElement("div");
      infoCard.className = "builder-section-card";
      infoCard.innerHTML = `
        <div class="builder-section-title">${escapeHtml(tr("studio.officialDocTitle", { fmt }))}</div>
        <p class="builder-official-note" style="margin:0;">${escapeHtml(tr("studio.officialDocBody", { fmt }))}</p>
      `;
      rightCol.appendChild(infoCard);
    }

    gridWrap.appendChild(leftCol);
    gridWrap.appendChild(rightCol);
    dom.formStudioBody.appendChild(gridWrap);
  }

  // ==================== Saved Items / Bookmarks Controller ====================
  function persistSavedItems() {
    if (state.authUser) {
      scheduleServerUserSync();
    } else {
      try {
        localStorage.setItem("uum_saved_items", JSON.stringify(state.savedItems));
      } catch (_) {}
    }
    updateSavedBadge();
    renderSavedList();
  }

  function saveItemIfNew(item) {
    const key = item.chunk_id || item.doc_id;
    const exists = state.savedItems.some((s) => (s.chunk_id || s.doc_id) === key);
    if (exists) return false;
    state.savedItems.push({
      ...compactSource(item),
      saved_at: new Date().toISOString(),
    });
    return true;
  }

  function toggleSaveItem(item) {
    const key = item.chunk_id || item.doc_id;
    const existingIdx = state.savedItems.findIndex((s) => (s.chunk_id || s.doc_id) === key);
    if (existingIdx >= 0) {
      state.savedItems.splice(existingIdx, 1);
    } else {
      state.savedItems.push({
        ...compactSource(item),
        saved_at: new Date().toISOString(),
      });
    }
    persistSavedItems();
  }

  function updateSavedBadge() {
    let pinnedCount = 0;
    for (const th of state.threads) {
      if (th && th.pinned) pinnedCount += 1;
    }
    if (dom.badgeSavedCount) dom.badgeSavedCount.textContent = state.savedItems.length + pinnedCount;
    updateGuestNoticesVisibility();
  }

  function renderSavedChatsList() {
    if (!dom.savedChatsList) return;
    dom.savedChatsList.replaceChildren();

    const pinnedThreads = [];
    for (const th of state.threads) {
      if (th && th.pinned) pinnedThreads.push(th);
    }

    if (pinnedThreads.length === 0) {
      dom.savedChatsList.innerHTML = `
        <div class="refs-empty-state">
          <h3>${escapeHtml(tr("saved.noChatsTitle"))}</h3>
          <p>${escapeHtml(tr("saved.noChatsBody"))}</p>
        </div>
      `;
      return;
    }

    pinnedThreads.forEach((th) => {
      const card = document.createElement("div");
      card.className = "catalog-item-card";
      const turnCount = Array.isArray(th.turns) ? th.turns.length : 0;
      card.innerHTML = `
        <div class="cat-item-left">
          <div class="cat-item-title">${escapeHtml(th.title)}</div>
          <div class="cat-item-meta">
            <span>${escapeHtml(th.scope || tr("scope.all"))}</span>
            <span>${escapeHtml(tr(turnCount === 1 ? "saved.questionOne" : "saved.questions", { n: turnCount }))}</span>
            ${th.updatedAt ? `<span>${escapeHtml(th.updatedAt)}</span>` : ""}
          </div>
        </div>
        <div class="cat-item-right">
          <button type="button" class="btn-action-icon btn-unpin-saved-chat" title="${escapeHtml(tr("saved.unpin"))}">${ICONS.bookmark}</button>
        </div>
      `;
      card.querySelector(".btn-unpin-saved-chat").addEventListener("click", (e) => {
        e.stopPropagation();
        togglePinThread(th.id);
      });
      card.addEventListener("click", () => restoreSavedThread(th));
      dom.savedChatsList.appendChild(card);
    });
  }

  function deleteSingleFormDraft(docId) {
    if (!docId || !state.formDraftByDoc || !state.formDraftByDoc[docId]) return;
    const removed = state.formDraftByDoc[docId];
    delete state.formDraftByDoc[docId];
    persistFormDrafts();
    renderSavedDraftsList();
    showUndoToast(tr("drafts.deleted", { doc: docId }), () => {
      state.formDraftByDoc[docId] = removed;
      persistFormDrafts();
      renderSavedDraftsList();
    }, tr("drafts.restored"));
  }

  function renderSavedDraftsList() {
    if (!dom.savedDraftsList || !dom.savedDraftsSection) return;
    dom.savedDraftsList.replaceChildren();
    const docIds = [];
    for (const did of Object.keys(state.formDraftByDoc || {})) {
      const d = state.formDraftByDoc[did];
      if (!isPlainRecord(d)) continue;
      const hasVals = isPlainRecord(d.values) && Object.keys(d.values).some((k) => String(d.values[k] || "").trim() !== "");
      if (hasVals || Boolean(String(d.contextNote || "").trim())) {
        docIds.push(did);
      }
    }
    if (docIds.length === 0) {
      dom.savedDraftsSection.classList.add("hidden");
      return;
    }
    dom.savedDraftsSection.classList.remove("hidden");
    const byId = new Map();
    for (const it of state.catalogItems || []) {
      byId.set(it.doc_id, it);
    }
    const now = Date.now();
    const dayMs = 24 * 60 * 60 * 1000;

    for (const did of docIds) {
      const d = state.formDraftByDoc[did];
      const meta = byId.get(did);
      let filledCnt = 0;
      if (isPlainRecord(d.values)) {
        for (const k of Object.keys(d.values)) {
          if (String(d.values[k] || "").trim() !== "") filledCnt += 1;
        }
      }
      const updatedAt = Number(d.updatedAt);
      const remainingMs = Number.isFinite(updatedAt) ? FORM_DRAFT_MAX_AGE_MS - (now - updatedAt) : FORM_DRAFT_MAX_AGE_MS;
      const daysLeft = Math.max(1, Math.ceil(remainingMs / dayMs));

      const card = document.createElement("div");
      card.className = "catalog-item-card";

      const codeBadge = document.createElement("span");
      codeBadge.className = "cat-doc-code";
      codeBadge.textContent = (meta && meta.code) || did;

      const left = document.createElement("div");
      left.className = "cat-item-left";
      const titleEl = document.createElement("div");
      titleEl.className = "cat-item-title";
      titleEl.textContent = (meta && meta.title) || did;
      const metaEl = document.createElement("div");
      metaEl.className = "cat-item-meta";
      const countSpan = document.createElement("span");
      countSpan.textContent = tr(filledCnt === 1 ? "saved.fieldOne" : "saved.fields", { n: filledCnt });
      const expirySpan = document.createElement("span");
      expirySpan.className = `draft-expiry-badge${daysLeft <= 2 ? " expiring-soon" : ""}`;
      expirySpan.textContent = tr(daysLeft === 1 ? "saved.expiresOne" : "saved.expires", { n: daysLeft });
      metaEl.appendChild(countSpan);
      metaEl.appendChild(expirySpan);
      left.appendChild(titleEl);
      left.appendChild(metaEl);

      const right = document.createElement("div");
      right.className = "cat-item-right";
      const resumeBtn = document.createElement("button");
      resumeBtn.type = "button";
      resumeBtn.className = "btn-cat-action";
      resumeBtn.textContent = tr("saved.resume");
      resumeBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        openFormByDocId(did);
      });
      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn-draft-delete";
      delBtn.title = tr("saved.deleteOneTitle");
      delBtn.setAttribute("aria-label", tr("saved.deleteDraft", { title: (meta && meta.title) || did }));
      delBtn.appendChild(createIconNode(ICONS.close));
      delBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        deleteSingleFormDraft(did);
      });
      right.appendChild(resumeBtn);
      right.appendChild(delBtn);

      card.appendChild(codeBadge);
      card.appendChild(left);
      card.appendChild(right);
      card.addEventListener("click", () => openFormByDocId(did));
      dom.savedDraftsList.appendChild(card);
    }
  }

  function renderSavedList() {
    renderSavedDraftsList();
    if (!dom.savedList) return;
    dom.savedList.replaceChildren();

    if (state.savedItems.length === 0) {
      dom.savedList.innerHTML = `
        <div class="refs-empty-state">
          <div class="empty-icon-wrap">
            <svg class="icon-empty-svg" viewBox="0 0 24 24"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>
          </div>
          <h3>${escapeHtml(tr("saved.noDocsTitle"))}</h3>
          <p>${escapeHtml(tr("saved.noDocsBody"))}</p>
          <div class="empty-state-actions">
            <button type="button" class="btn-empty-primary" data-empty-go="search">${escapeHtml(tr("nav.ask"))}</button>
            <button type="button" class="btn-empty-secondary" data-empty-go="catalog">${escapeHtml(tr("nav.docs"))}</button>
          </div>
        </div>
      `;
      for (const btn of dom.savedList.querySelectorAll("[data-empty-go]")) {
        btn.addEventListener("click", () => {
          switchView(btn.dataset.emptyGo);
          if (btn.dataset.emptyGo === "search" && dom.queryInput) dom.queryInput.focus();
        });
      }
      return;
    }

    state.savedItems.forEach((item) => {
      const card = document.createElement("div");
      card.className = "catalog-item-card";
      card.innerHTML = `
        <div class="cat-item-left">
          <div class="cat-item-title">${escapeHtml(item.title || item.circular_ref_no)}</div>
          <div class="cat-item-meta">
            <span>${escapeHtml(item.department || item.college || "UUM")}</span>
            <span>${escapeHtml(tr("viewer.page", { page: item.page_number || 1 }))}</span>
          </div>
        </div>
        <div class="cat-item-right">
          <span class="fmt-badge ${escapeHtml((item.file_format || "PDF").toLowerCase())}">${escapeHtml(item.file_format || "PDF")}</span>
          <button type="button" class="btn-action-icon btn-remove-saved" title="${escapeHtml(tr("bookmark.remove"))}">
            ${ICONS.close}
          </button>
        </div>
      `;

      card.querySelector(".btn-remove-saved").addEventListener("click", (e) => {
        e.stopPropagation();
        toggleSaveItem(item);
      });

      card.addEventListener("click", () => {
        openDocumentInInspector(item, null, true, true);
      });

      dom.savedList.appendChild(card);
    });
  }

  // ==================== Documents & Forms Catalog Controller ====================
  function updateCatalogTypeCounts() {
    const st = state.catalogStats || {};
    const total = st.total_documents || state.catalogItems.length;
    const withCount = (key, n) => (n ? `${tr(key)} (${n})` : tr(key));
    if (dom.optTypeAll) dom.optTypeAll.textContent = withCount("cat.type.all", total);
    if (dom.optTypeCollegeDoc) dom.optTypeCollegeDoc.textContent = withCount("cat.type.college_doc", st.total_college_docs || 0);
    if (dom.optTypeCollegeForm) dom.optTypeCollegeForm.textContent = withCount("cat.type.college_form", st.total_college_forms || 0);
    if (dom.optTypeCircular) dom.optTypeCircular.textContent = withCount("cat.type.circular", st.total_circulars || 0);
    if (dom.optTypeAdminForm) dom.optTypeAdminForm.textContent = withCount("cat.type.admin_form", st.total_admin_forms || 0);
  }

  function loadCatalog() {
    fetch("/api/catalog")
      .then((res) => res.json())
      .then((data) => {
        state.catalogItems = data.items || [];
        state.catalogStats = data.stats || {};
        const total = state.catalogStats.total_documents || state.catalogItems.length;
        if (dom.badgeTotalDocs) dom.badgeTotalDocs.textContent = total;
        if (dom.heroDocCount) dom.heroDocCount.textContent = String(total);
        renderKbStatus();
        updateCatalogTypeCounts();
        renderCatalogItems();
      })
      .catch((err) => {
        console.error("Failed to load catalog:", err);
      });
  }

  function renderCatalogItems(resetLimit = false) {
    if (!dom.catalogList) return;
    if (resetLimit) {
      state.catalogVisibleLimit = CATALOG_PAGE_SIZE;
    }

    const query = (dom.catSearchInput ? dom.catSearchInput.value : "").trim().toLowerCase();
    // "icc24", "ICC-24" and "icc 24" must all match: compare letters and digits only.
    const queryTokens = query.split(/[^a-z0-9]+/).filter(Boolean);
    const typeFilter = dom.catTypeSelect ? dom.catTypeSelect.value : "all";
    const collegeFilter = dom.catCollegeSelect ? dom.catCollegeSelect.value : "all";

    const filtered = state.catalogItems.filter((item) => {
      if (typeFilter !== "all" && item.doc_type !== typeFilter) return false;
      if (collegeFilter !== "all") {
        const itemCol = (item.college || item.department || "").toUpperCase();
        if (!itemCol.includes(collegeFilter.toUpperCase())) return false;
      }
      if (queryTokens.length > 0) {
        const hay = `${item.doc_id || ""} ${item.title} ${item.circular_ref_no || ""} ${item.code || ""} ${item.department || ""} ${item.scope_keywords || ""}`
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, "");
        if (!queryTokens.every((tok) => hay.includes(tok))) return false;
      }
      return true;
    });
    filtered.sort((a, b) => CATALOG_TITLE_COLLATOR.compare(a.title || a.doc_id || "", b.title || b.doc_id || ""));

    const visibleSlice = filtered.slice(0, state.catalogVisibleLimit);
    if (dom.catalogCountBar) {
      dom.catalogCountBar.textContent =
        visibleSlice.length < filtered.length
          ? tr("cat.countFiltered", { shown: visibleSlice.length, total: filtered.length })
          : tr("cat.countAll", { shown: filtered.length, total: state.catalogItems.length });
    }

    dom.catalogList.replaceChildren();

    if (visibleSlice.length === 0) {
      const emptyBox = document.createElement("div");
      emptyBox.className = "refs-empty-state";

      const emptyHeading = document.createElement("h3");
      emptyHeading.textContent = tr("cat.emptyTitle");

      const emptyDesc = document.createElement("p");
      emptyDesc.textContent = tr("cat.emptyBody");

      const actionsRow = document.createElement("div");
      actionsRow.className = "empty-state-actions";

      const clearBtn = document.createElement("button");
      clearBtn.type = "button";
      clearBtn.className = "btn-empty-secondary";
      clearBtn.textContent = tr("cat.clearFilters");
      clearBtn.addEventListener("click", () => {
        if (dom.catSearchInput) dom.catSearchInput.value = "";
        if (dom.catTypeSelect) dom.catTypeSelect.value = "all";
        if (dom.catCollegeSelect) dom.catCollegeSelect.value = "all";
        renderCatalogItems(true);
      });
      actionsRow.appendChild(clearBtn);

      if (query) {
        const askBtn = document.createElement("button");
        askBtn.type = "button";
        askBtn.className = "btn-empty-primary";
        askBtn.textContent = tr("cat.askInstead");
        askBtn.addEventListener("click", () => {
          const rawQ = dom.catSearchInput ? dom.catSearchInput.value.trim() : query;
          switchView("search");
          if (dom.queryInput) dom.queryInput.value = rawQ;
          triggerSearch(rawQ, collegeFilter !== "all" ? collegeFilter : null, { persistScope: false });
        });
        actionsRow.appendChild(askBtn);
      }

      emptyBox.appendChild(emptyHeading);
      emptyBox.appendChild(emptyDesc);
      emptyBox.appendChild(actionsRow);
      dom.catalogList.appendChild(emptyBox);
    } else {
      const savedKeys = new Set();
      for (const s of state.savedItems || []) {
        savedKeys.add(s.chunk_id || s.doc_id);
      }

      for (const item of visibleSlice) {
        const row = document.createElement("div");
        row.className = "catalog-item-card";
        const typeLabel = DOC_TYPE_LABELS[item.doc_type] ? tr(DOC_TYPE_LABELS[item.doc_type]) : item.doc_type || tr("cat.tag.document");
        const isFormItem = item.doc_type === "admin_form" || item.doc_type === "college_form";
        const itemKey = item.chunk_id || item.doc_id;
        const isSaved = savedKeys.has(itemKey);

        const codeBadge = document.createElement("span");
        codeBadge.className = "cat-doc-code";
        codeBadge.textContent = item.code || item.circular_ref_no || item.doc_id || "UUM";
        codeBadge.title = codeBadge.textContent;

        const left = document.createElement("div");
        left.className = "cat-item-left";
        const titleEl = document.createElement("div");
        titleEl.className = "cat-item-title";
        titleEl.textContent = item.title || item.circular_ref_no || item.doc_id;

        const metaEl = document.createElement("div");
        metaEl.className = "cat-item-meta";
        const deptSpan = document.createElement("span");
        deptSpan.textContent = item.department || item.college || "UUM";
        const typeSpan = document.createElement("span");
        typeSpan.textContent = typeLabel;
        metaEl.appendChild(deptSpan);
        metaEl.appendChild(typeSpan);

        if (item.page_count) {
          const pgSpan = document.createElement("span");
          pgSpan.textContent = tr("cat.pages", { n: item.page_count });
          metaEl.appendChild(pgSpan);
        }
        if (item.doc_type === "circular") {
          const isHist = String(item.status || "").toLowerCase().includes("supersed") || String(item.status || "").toLowerCase().includes("histor");
          const statusPill = document.createElement("span");
          statusPill.className = `cat-status-pill${isHist ? " historical" : ""}`;
          statusPill.textContent = tr(isHist ? "cat.status.historical" : "cat.status.active");
          metaEl.appendChild(statusPill);
        }

        left.appendChild(titleEl);
        left.appendChild(metaEl);

        const right = document.createElement("div");
        right.className = "cat-item-right";

        const bmBtn = document.createElement("button");
        bmBtn.type = "button";
        bmBtn.className = `btn-cat-bookmark${isSaved ? " saved" : ""}`;
        bmBtn.title = tr(isSaved ? "bookmark.remove" : "bookmark.add");
        bmBtn.setAttribute("aria-label", tr(isSaved ? "bookmark.removeFor" : "bookmark.addFor", { title: item.title || item.doc_id }));
        bmBtn.setAttribute("aria-pressed", isSaved ? "true" : "false");
        bmBtn.appendChild(createIconNode(isSaved ? ICONS.starFilled : ICONS.starOutline));
        bmBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          toggleSaveItem(item);
          renderCatalogItems(false);
        });
        right.appendChild(bmBtn);

        if (isFormItem) {
          const fillBtn = document.createElement("button");
          fillBtn.type = "button";
          fillBtn.className = "btn-cat-fill";
          fillBtn.title = tr("action.fillFormHint");
          fillBtn.appendChild(createIconNode(ICONS.checklist));
          const fillTxt = document.createElement("span");
          fillTxt.textContent = tr("action.fillForm");
          fillBtn.appendChild(fillTxt);
          fillBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            openFormBuilder(item);
          });
          right.appendChild(fillBtn);
        }

        const fmtText = String(item.file_format || "PDF");
        const fmtBadge = document.createElement("span");
        fmtBadge.className = `fmt-badge ${fmtText.toLowerCase()}`;
        fmtBadge.textContent = fmtText;
        right.appendChild(fmtBadge);

        row.appendChild(codeBadge);
        row.appendChild(left);
        row.appendChild(right);
        row.addEventListener("click", () => {
          openDocumentInInspector(item, null, true, true);
        });
        dom.catalogList.appendChild(row);
      }
    }

    if (dom.catalogPagination && dom.btnCatalogLoadMore) {
      const remaining = filtered.length - visibleSlice.length;
      dom.catalogPagination.classList.toggle("hidden", remaining <= 0);
      if (remaining > 0) {
        const nextBatch = Math.min(remaining, CATALOG_PAGE_SIZE);
        dom.btnCatalogLoadMore.textContent = tr("cat.loadMore", { n: nextBatch, remaining });
      }
    }
  }

  // ==================== Search & RAG Flow ====================
  function triggerSearch(queryText, scopeOverride = null, options = {}) {
    if (!queryText || state.isSubmitting) return;
    hideAutoPredict();
    closeMobileSidebar();

    const persistScope = options.persistScope !== false;
    const targetScope = scopeOverride || state.activeScope;
    if (persistScope && scopeOverride) {
      state.activeScope = scopeOverride;
      syncScopeControls();
    }

    switchView("search");

    // Clear composer input immediately after submitting
    if (dom.queryInput) dom.queryInput.value = "";
    if (dom.welcomeHero) dom.welcomeHero.classList.add("hidden");

    if (!state.activeThreadId) {
      state.activeThreadId = `th_${Date.now()}`;
      state.activeThreadTitle = queryText.slice(0, 50) + (queryText.length > 50 ? "..." : "");
    }
    syncHeaderUI();

    const userTurn = document.createElement("div");
    userTurn.className = "turn-user turn-enter";
    fillUserTurn(userTurn, queryText);
    dom.turnsContainer.appendChild(userTurn);

    const totalDocs = state.catalogStats.total_documents || state.catalogItems.length || "official";
    const assistantTurn = document.createElement("div");
    assistantTurn.className = "turn-assistant turn-enter";

    const metaRow = document.createElement("div");
    metaRow.className = "turn-assistant-meta";
    const idSpan = document.createElement("span");
    idSpan.className = "assistant-identity";
    idSpan.appendChild(createIconNode(ICONS.academic));
    const idTxt = document.createElement("span");
    idTxt.textContent = "UUM Guide";
    idSpan.appendChild(idTxt);

    const engBadge = document.createElement("span");
    engBadge.className = "assistant-engine-badge";
    const dotSpan = document.createElement("span");
    dotSpan.className = "spinner-inline";
    engBadge.appendChild(dotSpan);
    const thinkingText = document.createElement("span");
    thinkingText.setAttribute("aria-live", "polite");
    thinkingText.textContent = ` ${tr("thinking.search", { n: totalDocs })}`;
    engBadge.appendChild(thinkingText);
    const thinkingPhases = ["thinking.read", "thinking.write"];
    const thinkingTimer = setInterval(() => {
      const next = thinkingPhases.shift();
      if (next) thinkingText.textContent = ` ${tr(next)}`;
      else clearInterval(thinkingTimer);
    }, 800);
    const cancelBtn = document.createElement("button");
    cancelBtn.type = "button";
    cancelBtn.className = "btn-cancel-turn";
    cancelBtn.textContent = tr("checking.cancel");
    cancelBtn.setAttribute("aria-label", tr("checking.cancelLabel"));
    metaRow.appendChild(idSpan);
    metaRow.appendChild(engBadge);
    metaRow.appendChild(cancelBtn);

    const skelWrap = document.createElement("div");
    skelWrap.className = "answer-skeleton-wrap";
    skelWrap.setAttribute("aria-hidden", "true");
    for (const widthCls of ["w-95", "w-80", "w-60"]) {
      const bar = document.createElement("div");
      bar.className = `answer-skeleton-line ${widthCls}`;
      skelWrap.appendChild(bar);
    }

    assistantTurn.appendChild(metaRow);
    assistantTurn.appendChild(skelWrap);
    dom.turnsContainer.appendChild(assistantTurn);
    dom.threadScrollArea.scrollTop = dom.threadScrollArea.scrollHeight;

    state.isSubmitting = true;
    dom.btnSubmitQuery.disabled = true;
    recordPendingTurnInThread(queryText, targetScope);

    const turnRequest = window.UUMTurnRequest;
    const startedAt = Date.now();
    const turn = turnRequest.startTurn(
      {
        query: queryText,
        scope: targetScope,
        filterActive: state.filterActive,
        previousQuery: state.lastQuery || "",
        previousAnswer: state.lastAnswer || "",
        threadId: state.activeThreadId,
      },
      { fetchImpl: window.fetch.bind(window) },
    );
    state.pendingTurn = turn;

    cancelBtn.addEventListener("click", () => {
      if (state.pendingTurn !== turn) return;
      cancelPendingTurn();
      showCancelledTurn(userTurn, assistantTurn, queryText, targetScope, persistScope);
    });

    // Fast answers still get a short visible "thinking" phase so the reply does not feel canned.
    const MIN_THINKING_MS = 2400;
    turn.promise
      .then((result) => new Promise((resolve) => setTimeout(() => resolve(result), Math.max(0, MIN_THINKING_MS - (Date.now() - startedAt)))))
      .then((result) => {
        clearInterval(thinkingTimer);
        // A turn the user cancelled (New Question, another thread) must never touch state.
        if (state.pendingTurn !== turn) return;
        state.pendingTurn = null;

        if (turnRequest.isCommittable(turn, result, state.activeThreadId)) {
          const data = result.data;
          state.lastQuery = queryText;
          state.lastAnswer = data.answer || "";
          saveTurnToThreadHistory(queryText, targetScope, data);
          state.isSubmitting = false;
          dom.btnSubmitQuery.disabled = false;
          if (!assistantTurn.isConnected) return;
          renderAssistantTurn(assistantTurn, queryText, targetScope, data, {
            autoOpenDesktop: false,
            animateEntry: true,
          });
          revealProseGradually(assistantTurn);
          // Scroll once so the question and the start of its answer are in view.
          dom.threadScrollArea.scrollTop +=
            userTurn.getBoundingClientRect().top - dom.threadScrollArea.getBoundingClientRect().top - 16;
          return;
        }

        state.isSubmitting = false;
        dom.btnSubmitQuery.disabled = false;
        if (result.status === "ok" || result.status === "cancelled") return;
        const isMs = isMalayText(queryText);
        const failure = describeTurnError(result, isMs);
        assistantTurn.innerHTML = outcomeCardHtml(
          "danger",
          failure.title,
          `<p>${escapeHtml(failure.message)}</p>`,
          `<button type="button" class="btn-recovery is-primary btn-retry-query">${escapeHtml(tr("outcome.retry"))}</button>` +
            `<button type="button" class="btn-recovery btn-edit-query">${escapeHtml(tr("outcome.edit"))}</button>`
        );
        assistantTurn.querySelector(".btn-retry-query").addEventListener("click", () => {
          userTurn.remove();
          assistantTurn.remove();
          triggerSearch(queryText, targetScope, { persistScope });
        });
        assistantTurn.querySelector(".btn-edit-query").addEventListener("click", () => editQuestionInComposer(queryText));
      });
  }

  // The user stopped a pending question: keep it visible with a way to ask again.
  function showCancelledTurn(userTurn, assistantTurn, queryText, targetScope, persistScope) {
    assistantTurn.classList.add("is-cancelled");
    assistantTurn.innerHTML = outcomeCardHtml(
      "neutral",
      tr("outcome.cancelledTitle"),
      `<p>${escapeHtml(tr("checking.cancelled"))}</p>`,
      `<button type="button" class="btn-recovery is-primary btn-retry-query">${escapeHtml(tr("checking.retry"))}</button>` +
        `<button type="button" class="btn-recovery btn-edit-query">${escapeHtml(tr("outcome.edit"))}</button>`
    );
    assistantTurn.querySelector(".btn-retry-query").addEventListener("click", () => {
      userTurn.remove();
      assistantTurn.remove();
      triggerSearch(queryText, targetScope, { persistScope });
    });
    assistantTurn.querySelector(".btn-edit-query").addEventListener("click", () => editQuestionInComposer(queryText));
    if (dom.queryInput) dom.queryInput.focus();
  }

  // Put a question back in the composer so the user can change it and ask again.
  function editQuestionInComposer(queryText) {
    if (!dom.queryInput) return;
    dom.queryInput.value = queryText;
    dom.queryInput.focus();
    dom.queryInput.setSelectionRange(queryText.length, queryText.length);
  }

  function cancelPendingTurn() {
    if (!state.pendingTurn) return;
    state.pendingTurn.cancel();
    state.pendingTurn = null;
    state.isSubmitting = false;
    dom.btnSubmitQuery.disabled = false;
  }

  function startNewConversation() {
    cancelPendingTurn();
    state.activeThreadId = null;
    state.activeThreadTitle = "UUM Guide & Forms";
    state.lastQuery = "";
    state.lastAnswer = "";
    state.activeScope = "All";
    dom.turnsContainer.replaceChildren();
    if (dom.welcomeHero) dom.welcomeHero.classList.remove("hidden");
    if (dom.queryInput) dom.queryInput.value = "";
    resetViewerPlaceholder();
    renderReferenceCards([]);
    switchRightTab("refs");
    if (dom.rightPane) dom.rightPane.classList.add("collapsed");
    syncScopeControls();
    renderThreadHistory();
    switchView("search");
  }

  function renderLinkedFormsChips(forms) {
    if (!forms || forms.length === 0) return "";
    const chips = forms
      .map((f) => {
        const code = f.code || f.circular_ref_no || f.doc_id;
        const displayTitle = f.title || code || "Official Form";
        const fmt = (f.file_format || "PDF").toUpperCase();
        const dlUrl = `/api/document/${encodeURIComponent(f.doc_id)}/download`;
        return `
          <div class="form-chip-card">
            <div class="form-chip-text">
              <span class="form-chip-code mono">${escapeHtml(code)}</span>
              <span class="form-chip-title">${escapeHtml(displayTitle)} (.${escapeHtml(fmt.toLowerCase())})</span>
            </div>
            <div class="form-chip-actions">
              <a href="${dlUrl}" class="form-chip-download icon-btn" download aria-label="${escapeHtml(tr("forms.download"))}: ${escapeHtml(displayTitle)}" title="${escapeHtml(tr("forms.download"))}">${ICONS.download}</a>
              <button type="button" class="form-chip-preview" data-form-id="${escapeHtml(f.doc_id)}">${escapeHtml(tr("forms.preview"))}</button>
              <button type="button" class="form-chip-fill" data-form-id="${escapeHtml(f.doc_id)}">${escapeHtml(tr("action.fillForm"))}</button>
            </div>
          </div>
        `;
      })
      .join("");

    return `
      <div class="action-forms-bar">
        <div class="action-forms-header">${escapeHtml(tr("forms.linked"))}</div>
        <div class="forms-chips-grid">${chips}</div>
      </div>
    `;
  }

  // One card shape for every answer that is not a plain cited answer (J2 outcomes).
  function outcomeCardHtml(tone, title, bodyHtml, actionsHtml) {
    return `
      <section class="outcome-card is-${tone}"${tone === "danger" ? ' role="alert"' : ""}>
        <h3 class="outcome-title">${escapeHtml(title)}</h3>
        ${bodyHtml ? `<div class="outcome-body">${bodyHtml}</div>` : ""}
        ${actionsHtml ? `<div class="recovery-actions">${actionsHtml}</div>` : ""}
      </section>
    `;
  }

  function recoveryButtonHtml(mode, label, primary) {
    return `<button type="button" class="btn-recovery${primary ? " is-primary" : ""}" data-recover="${mode}">${escapeHtml(label)}</button>`;
  }

  // Always offers a way forward: widen the scope, include old documents, or browse the catalog.
  function renderNotCoveredCard(answerHtml, targetScope) {
    const buttons = [];
    if (targetScope && targetScope !== "All") buttons.push(recoveryButtonHtml("all", tr("outcome.searchAll"), true));
    if (state.filterActive) buttons.push(recoveryButtonHtml("historical", tr("outcome.includeHistorical"), buttons.length === 0));
    const total = state.catalogStats.total_documents || state.catalogItems.length;
    buttons.push(recoveryButtonHtml("browse", total ? tr("outcome.browse", { n: total }) : tr("nav.docs"), buttons.length === 0));
    return outcomeCardHtml("neutral", tr("outcome.notCoveredTitle"), answerHtml, buttons.join(""));
  }

  function renderFollowUpQuestions(followUps) {
    if (!followUps || followUps.length === 0) return "";
    const items = followUps
      .map(
        (q) => `
        <button type="button" class="followup-btn" data-query="${escapeHtml(q)}">
          <span>${escapeHtml(q)}</span>
        </button>
      `
      )
      .join("");

    return `
      <div class="followup-section">
        <div class="followup-label">${escapeHtml(tr("followups.label"))}</div>
        <div class="followup-list">${items}</div>
      </div>
    `;
  }

  // ==================== Local Catalog Auto-Predict ====================
  function hideAutoPredict() {
    state.autoPredictItems = [];
    state.autoPredictIdx = -1;
    if (dom.autoPredictMenu) {
      dom.autoPredictMenu.classList.add("hidden");
    }
    if (dom.queryInput) {
      dom.queryInput.setAttribute("aria-expanded", "false");
      dom.queryInput.removeAttribute("aria-activedescendant");
    }
  }

  // Bold the part of a suggestion the user already typed, when it starts with it.
  function appendTypedPrefix(container, text, typed) {
    const t = (typed || "").trim();
    if (t && text.toLowerCase().startsWith(t.toLowerCase())) {
      const strong = document.createElement("strong");
      strong.textContent = text.slice(0, t.length);
      container.append(strong, document.createTextNode(text.slice(t.length)));
    } else {
      container.textContent = text;
    }
  }

  function inferScopeBadge(item) {
    const col = (item.college || item.department || "").toUpperCase();
    if (col.includes("CAS")) return "CAS";
    if (col.includes("COB")) return "COB";
    if (col.includes("COLGIS")) return "COLGIS";
    if (col.includes("SHARED") || col.includes("HEA")) return "HEA";
    if (col.includes("RMC") || col.includes("RESEARCH")) return "RMC";
    if (col.includes("BENDAHARI")) return "Bendahari";
    if (col.includes("ICC") || col.includes("INNOVATION")) return "ICC";
    return "All";
  }

  function buildAutoPredictSuggestions(rawInput) {
    const q = (rawInput || "").trim();
    if (q.length < 3 || q.length > 90) return [];
    const qLower = q.toLowerCase();
    const tokens = qLower.split(/\s+/).filter((t) => t.length >= 2);
    if (tokens.length === 0) return [];

    const isMs = isMalayText(qLower);
    const results = [];
    const seenQueries = new Set();

    const addSuggestion = (queryText, scope, tag) => {
      const key = queryText.toLowerCase();
      if (key === qLower || seenQueries.has(key)) return;
      seenQueries.add(key);
      results.push({ query: queryText, scope: scope || state.activeScope, tag });
    };

    STARTERS.forEach((bm) => {
      const hay = `${bm.title} ${bm.query} ${bm.scope}`.toLowerCase();
      if (tokens.every((t) => hay.includes(t))) {
        addSuggestion(bm.query, bm.scope, bm.scope);
      }
    });

    if (state.catalogItems && state.catalogItems.length > 0) {
      const scored = [];
      for (let i = 0; i < state.catalogItems.length; i++) {
        const item = state.catalogItems[i];
        const title = (item.title || "").trim();
        const code = (item.code || "").trim();
        if (!title && !code) continue;
        const hay = `${title} ${code} ${item.department || ""} ${item.school || ""}`.toLowerCase();
        if (!tokens.every((t) => hay.includes(t))) continue;

        let rank = 0;
        if (code && code.toLowerCase().includes(qLower)) rank += 4;
        if (title.toLowerCase().startsWith(qLower)) rank += 3;
        if (item.doc_type === "college_form" || item.doc_type === "admin_form") rank += 1;
        scored.push({ rank, item });
      }
      scored.sort((a, b) => b.rank - a.rank);

      for (let i = 0; i < scored.length && results.length < 5; i++) {
        const it = scored[i].item;
        const label = it.title || it.code;
        const isForm = it.doc_type === "college_form" || it.doc_type === "admin_form";
        const predictedQuery = isForm
          ? (isMs ? `Apakah prosedur dan syarat bagi borang ${label}?` : `What are the requirements and submission steps for ${label}?`)
          : (isMs ? `Apakah maklumat dan syarat utama dalam ${label}?` : `What are the key rules and requirements in ${label}?`);
        addSuggestion(predictedQuery, inferScopeBadge(it), it.code || inferScopeBadge(it));
      }
    }

    return results.slice(0, 5);
  }

  function renderAutoPredict() {
    if (!dom.autoPredictMenu) return;
    dom.autoPredictMenu.replaceChildren();
    if (!state.autoPredictItems || state.autoPredictItems.length === 0) {
      hideAutoPredict();
      return;
    }

    const head = document.createElement("div");
    head.className = "autopredict-head";
    head.setAttribute("aria-hidden", "true");
    const headLabel = document.createElement("span");
    headLabel.textContent = tr("suggest.head");
    const headCount = document.createElement("span");
    const matchCount = state.autoPredictItems.length;
    headCount.textContent = matchCount === 1 ? tr("suggest.countOne") : tr("suggest.count", { n: matchCount });
    head.append(headLabel, headCount);
    dom.autoPredictMenu.appendChild(head);

    const typed = dom.queryInput ? dom.queryInput.value : "";
    state.autoPredictItems.forEach((item, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.tabIndex = -1;
      btn.id = `autopredict-opt-${idx}`;
      btn.className = "autopredict-item";
      btn.setAttribute("role", "option");
      const queryEl = document.createElement("span");
      queryEl.className = "autopredict-query";
      appendTypedPrefix(queryEl, item.query, typed);
      const scopeEl = document.createElement("span");
      scopeEl.className = "autopredict-scope";
      scopeEl.textContent = item.tag || item.scope;
      btn.append(queryEl, scopeEl);
      btn.addEventListener("mousedown", (e) => {
        e.preventDefault();
        hideAutoPredict();
        triggerSearch(item.query, item.scope !== "All" ? item.scope : state.activeScope, { persistScope: false });
      });
      dom.autoPredictMenu.appendChild(btn);
    });

    dom.autoPredictMenu.classList.remove("hidden");
    if (dom.queryInput) dom.queryInput.setAttribute("aria-expanded", "true");
    highlightAutoPredict();
  }

  // Arrow keys move the highlight in place, so the list isn't rebuilt and hover transitions still run.
  function highlightAutoPredict() {
    dom.autoPredictMenu.querySelectorAll(".autopredict-item").forEach((btn, idx) => {
      const isActive = idx === state.autoPredictIdx;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", isActive ? "true" : "false");
    });
    if (!dom.queryInput) return;
    if (state.autoPredictIdx >= 0) {
      dom.queryInput.setAttribute("aria-activedescendant", `autopredict-opt-${state.autoPredictIdx}`);
    } else {
      dom.queryInput.removeAttribute("aria-activedescendant");
    }
  }

  function updateAutoPredict() {
    if (!dom.queryInput) return;
    state.autoPredictItems = buildAutoPredictSuggestions(dom.queryInput.value);
    state.autoPredictIdx = -1;
    renderAutoPredict();
  }

  // Entry for newly arrived content. Web Animations, not a CSS class, so it never replays
  // when a hidden view or panel is shown again. 180ms decelerate per DESIGN.md.
  // Type the rendered answer out; actions and follow-ups appear once the text is complete.
  function revealProseGradually(assistantTurn) {
    const prose = assistantTurn.querySelector(".llm-prose");
    if (!prose || prefersReducedMotion()) return;
    const walker = document.createTreeWalker(prose, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) nodes.push({ node: walker.currentNode, text: walker.currentNode.nodeValue });
    const total = nodes.reduce((n, entry) => n + entry.text.length, 0);
    if (total === 0) return;
    const duration = Math.min(1800, Math.max(600, total * 6));
    for (const entry of nodes) entry.node.nodeValue = "";
    assistantTurn.classList.add("is-revealing");
    const start = performance.now();
    const step = (now) => {
      let budget = Math.ceil((total * Math.min(1, (now - start) / duration)));
      for (const entry of nodes) {
        const shown = Math.min(entry.text.length, budget);
        entry.node.nodeValue = entry.text.slice(0, shown);
        budget -= shown;
      }
      if (now - start < duration && assistantTurn.isConnected) {
        requestAnimationFrame(step);
      } else {
        for (const entry of nodes) entry.node.nodeValue = entry.text;
        assistantTurn.classList.remove("is-revealing");
      }
    };
    requestAnimationFrame(step);
  }

  function animateEntry(el, delayMs = 0) {
    if (prefersReducedMotion()) return;
    el.animate(
      [{ opacity: 0, transform: "translateY(4px)" }, { opacity: 1, transform: "none" }],
      { duration: 180, delay: delayMs, easing: "cubic-bezier(0, 0, 0, 1)", fill: "backwards" },
    );
  }

  function renderAssistantTurn(assistantTurn, queryText, targetScope, data, opts = {}) {
    const sources = data.sources || [];
    const linkedForms = data.linked_forms || [];
    const isMs = isMalayText(queryText, data.language);
    const lang = isMs ? "ms" : "en";
    const answerHtml = renderLLMUUMMarkdown(data.answer, sources, lang);
    const formsHtml = renderLinkedFormsChips(linkedForms);
    const summary = summarizeAnswer(data);
    const followUpsHtml = renderFollowUpQuestions(data.follow_up_questions);

    let bodyHtml = answerHtml;
    if (summary.status === "abstained") {
      bodyHtml = renderNotCoveredCard(answerHtml, targetScope);
    } else if (summary.status === "clarify") {
      bodyHtml = outcomeCardHtml(
        "info",
        tr("outcome.clarifyTitle"),
        `${answerHtml}<p class="outcome-hint">${escapeHtml(tr("outcome.clarifyHint"))}</p>`,
        ""
      );
    }

    const checkedLabel = answerSourcesLabel(summary, isMs);
    const limitedHtml = summary.degraded
      ? outcomeCardHtml(
          "warning",
          tr("outcome.limitedTitle"),
          `<p>${escapeHtml(tr("outcome.limitedBody"))}</p>`,
          recoveryButtonHtml("again", tr("outcome.tryAgain"), false)
        )
      : "";
    const scopeLabel = targetScope === "All" ? tr("scope.all") : targetScope;
    const docsFilterLabel = tr(state.filterActive ? "filter.activeOnly" : "filter.all");

    // Collapsed by default — no noisy developer plumbing above the answer
    const traceHtml =
      sources.length > 0
        ? `
      <details class="rag-steps-details">
        <summary class="rag-steps-summary">
          <div class="rag-summary-left">
            <span class="rag-step-badge">
              ${ICONS.academic}
              <span>${escapeHtml(checkedLabel)}</span>
            </span>
            <span>${escapeHtml(tr("scope.label"))}: <strong>${escapeHtml(scopeLabel)}</strong></span>
          </div>
          <svg class="rag-steps-chevron" viewBox="0 0 24 24"><polyline points="9 18 15 12 9 6"/></svg>
        </summary>
        <div class="rag-steps-list">
          <div class="rag-step-item">
            <div class="rag-step-query">
              <svg class="icon-svg-sm" viewBox="0 0 24 24"><polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/></svg>
              <span>${escapeHtml(scopeLabel)} &bull; ${escapeHtml(docsFilterLabel)}</span>
            </div>
            <span class="rag-step-count">${summary.checkedCount} ${isMs ? "disemak" : "checked"}</span>
          </div>
        </div>
      </details>
    `
        : "";

    assistantTurn.innerHTML = `
      <div class="turn-assistant-meta">
        <span class="assistant-identity">${ICONS.academic}<span>UUM Guide</span></span>
      </div>
      ${limitedHtml}
      ${traceHtml}
      ${bodyHtml}
      ${formsHtml}
      ${followUpsHtml}
    `;
    assistantTurn.dataset.lang = lang;

    if (assistantTurn.querySelector(".llm-prose")) {
      const actionBar = document.createElement("div");
      actionBar.className = "turn-actions turn-assistant-actions";
      actionBar.setAttribute("role", "toolbar");
      actionBar.setAttribute("aria-label", tr("answer.actions"));
      const copyBtn = buildCopyButton("copy.answerLabel");
      copyBtn.addEventListener("click", () => {
        window.UUMToast.copyWithUndo({
          text: buildAnswerCopyText(assistantTurn, sources, isMs),
          message: tr("copy.answer"),
          button: copyBtn,
        });
      });

      // shortcut: ratings are visual only, upgrade when POST /api/feedback exists (Batch 2, Step 18).
      const upBtn = buildIconButton("answer.good", ICON_THUMB_UP);
      const downBtn = buildIconButton("answer.bad", ICON_THUMB_DOWN);
      for (const [btn, other] of [[upBtn, downBtn], [downBtn, upBtn]]) {
        btn.setAttribute("aria-pressed", "false");
        btn.addEventListener("click", () => {
          const on = btn.getAttribute("aria-pressed") !== "true";
          btn.setAttribute("aria-pressed", on ? "true" : "false");
          if (on) other.setAttribute("aria-pressed", "false");
        });
      }

      const regenBtn = buildIconButton("answer.regenerate", ICON_REGENERATE);
      regenBtn.addEventListener("click", () => triggerSearch(queryText, targetScope, { persistScope: false }));

      const shareBtn = buildIconButton("answer.share", ICON_SHARE);
      shareBtn.addEventListener("click", () => {
        window.UUMToast.copyWithUndo({ text: buildShareLink(queryText, targetScope), message: tr("answer.shared"), button: shareBtn });
      });

      actionBar.append(copyBtn, upBtn, downBtn, regenBtn, shareBtn);
      assistantTurn.appendChild(actionBar);
    }

    // Bind inline citation pills strictly to THIS turn's sources (multi-turn safe!)
    assistantTurn.querySelectorAll(".cite-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        const idx = parseInt(pill.dataset.srcIdx, 10);
        const page = parseInt(pill.dataset.page, 10) || 1;
        if (sources[idx]) {
          renderReferenceCards(sources, summary.citedIndexes);
          openDocumentInInspector({ ...sources[idx], page_number: page }, idx, true, true);
          markActiveCitation(idx, assistantTurn);
        }
      });
    });

    assistantTurn.querySelectorAll(".form-chip-preview").forEach((chip) => {
      chip.addEventListener("click", () => {
        const fid = chip.dataset.formId;
        const targetForm = linkedForms.find((f) => f.doc_id === fid);
        if (targetForm) {
          openDocumentInInspector(targetForm, null, true, true);
        }
      });
    });

    assistantTurn.querySelectorAll(".form-chip-fill").forEach((chip) => {
      chip.addEventListener("click", () => {
        const fid = chip.dataset.formId;
        const targetForm = linkedForms.find((f) => f.doc_id === fid);
        if (targetForm) {
          openFormBuilder(targetForm);
        }
      });
    });

    assistantTurn.querySelectorAll(".followup-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const nextQuery = btn.dataset.query;
        if (nextQuery) {
          triggerSearch(nextQuery, targetScope, { persistScope: false });
        }
      });
    });

    assistantTurn.querySelectorAll("[data-recover]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.dataset.recover;
        if (mode === "all") {
          state.activeScope = "All";
          syncScopeControls();
          triggerSearch(queryText, "All", { persistScope: true });
        } else if (mode === "browse") {
          switchView("catalog");
        } else if (mode === "again") {
          triggerSearch(queryText, targetScope, { persistScope: false });
        } else if (mode === "historical") {
          state.filterActive = false;
          if (dom.btnActiveToggle) dom.btnActiveToggle.classList.remove("active");
          syncActiveToggleLabel();
          triggerSearch(queryText, targetScope, { persistScope: false });
        }
      });
    });

    if (opts.updateSourcesPanel !== false) {
      renderReferenceCards(sources, summary.citedIndexes);
      // Only preview a document the answer actually relies on; never for "not covered" or clarifying turns.
      if (summary.citedIndexes.length > 0) {
        const firstCited = summary.citedIndexes[0];
        const shouldAutoOpen = Boolean(opts.autoOpenDesktop) && isDesktopViewport();
        openDocumentInInspector(sources[firstCited], firstCited, false, shouldAutoOpen);
        switchRightTab("refs");
      } else if (sources.length > 0) {
        resetViewerPlaceholder();
        switchRightTab("refs");
      }
    }

    if (opts.animateEntry) {
      animateEntry(assistantTurn);
      dom.refsCardsList.querySelectorAll(":scope > .ref-card").forEach((card, i) => {
        animateEntry(card, Math.min(i, 7) * 25);
      });
    }
  }

  // ==================== Multi-Turn Thread Persistence ====================
  function persistThreads() {
    if (state.threads.length > MAX_SAVED_THREADS) {
      const kept = [];
      for (const t of state.threads) {
        if (t.pinned) kept.push(t);
      }
      for (const t of state.threads) {
        if (!t.pinned && kept.length < MAX_SAVED_THREADS) kept.push(t);
      }
      state.threads = kept;
    }
    if (state.authUser) {
      scheduleServerUserSync();
    } else {
      try {
        localStorage.setItem("uum_threads", JSON.stringify(state.threads));
      } catch (_) {
        state.threads.length = Math.min(state.threads.length, 8);
        try {
          localStorage.setItem("uum_threads", JSON.stringify(state.threads));
        } catch (__) {}
      }
    }
    renderThreadHistory();
    renderSavedChatsList();
    updateSavedBadge();
  }

  function recordPendingTurnInThread(query, scope) {
    const pendingTurn = {
      query,
      scope: scope || "All",
      interrupted: true,
      response: {
        answer: "",
        provider: "",
        language: "",
        sources: [],
        linked_forms: [],
        follow_up_questions: [],
        scope: scope || "All",
      },
    };
    const nowLabel = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    const existingIdx = state.threads.findIndex((t) => t.id === state.activeThreadId);
    if (existingIdx >= 0) {
      const existing = state.threads[existingIdx];
      existing.turns.push(pendingTurn);
      if (existing.turns.length > 12) existing.turns = existing.turns.slice(-12);
      existing.updatedAt = nowLabel;
      existing.scope = scope || existing.scope || "All";
      state.threads.splice(existingIdx, 1);
      state.threads.unshift(existing);
    } else {
      const thread = {
        id: state.activeThreadId || `th_${Date.now()}`,
        title: query.slice(0, 45) + (query.length > 45 ? "..." : ""),
        scope: scope || "All",
        updatedAt: nowLabel,
        pinned: false,
        turns: [pendingTurn],
      };
      state.activeThreadId = thread.id;
      state.threads.unshift(thread);
    }
    persistThreads();
    persistLastSession();
  }

  function saveTurnToThreadHistory(query, scope, resData) {
    const turnRecord = {
      query,
      scope: resData.scope || scope || "All",
      interrupted: false,
      response: {
        answer: resData.answer || "",
        provider: resData.provider || "",
        language: resData.language || "",
        sources: compactList(resData.sources, compactSource),
        linked_forms: compactList(resData.linked_forms, compactForm),
        follow_up_questions: Array.isArray(resData.follow_up_questions) ? resData.follow_up_questions.slice(0, 3) : [],
        scope: resData.scope || scope || "All",
        ...compactAnswerContract(resData),
      },
    };

    const nowLabel = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    const existingIdx = state.threads.findIndex((t) => t.id === state.activeThreadId);

    if (existingIdx >= 0) {
      const existing = state.threads[existingIdx];
      const lastTurn = existing.turns[existing.turns.length - 1];
      if (lastTurn && lastTurn.interrupted && lastTurn.query === query) {
        existing.turns[existing.turns.length - 1] = turnRecord;
      } else {
        existing.turns.push(turnRecord);
      }
      if (existing.turns.length > 12) existing.turns = existing.turns.slice(-12);
      existing.updatedAt = nowLabel;
      existing.scope = turnRecord.scope;
      state.threads.splice(existingIdx, 1);
      state.threads.unshift(existing);
    } else {
      const thread = {
        id: state.activeThreadId || `th_${Date.now()}`,
        title: query.slice(0, 45) + (query.length > 45 ? "..." : ""),
        scope: turnRecord.scope,
        updatedAt: nowLabel,
        pinned: false,
        turns: [turnRecord],
      };
      state.activeThreadId = thread.id;
      state.threads.unshift(thread);
    }

    persistThreads();
    persistLastSession();
  }

  function togglePinThread(threadId) {
    const target = state.threads.find((t) => t.id === threadId);
    if (!target) return;
    target.pinned = !target.pinned;
    persistThreads();
    showToast(tr(target.pinned ? "chats.pinned" : "chats.unpinned"));
  }

  function renameThread(threadId, title) {
    const target = state.threads.find((t) => t.id === threadId);
    if (!target) return;
    target.title = title.slice(0, 120);
    persistThreads();
    showToast(tr("chats.renamed"));
  }

  function restoreSavedThread(th) {
    if (!th || !Array.isArray(th.turns) || th.turns.length === 0) return;
    hideAutoPredict();
    closeMobileSidebar();
    cancelPendingTurn();

    state.activeThreadId = th.id;
    state.activeThreadTitle = th.title || th.turns[0].query.slice(0, 50);
    state.lastQuery = th.turns[th.turns.length - 1].query;
    state.lastAnswer = th.turns[th.turns.length - 1].answer || "";
    switchView("search");

    if (dom.welcomeHero) dom.welcomeHero.classList.add("hidden");
    dom.turnsContainer.replaceChildren();
    if (dom.queryInput) dom.queryInput.value = "";

    th.turns.forEach((turn, idx) => {
      const isLast = idx === th.turns.length - 1;
      const userTurn = document.createElement("div");
      userTurn.className = "turn-user";
      fillUserTurn(userTurn, turn.query);
      dom.turnsContainer.appendChild(userTurn);

      const assistantTurn = document.createElement("div");
      assistantTurn.className = "turn-assistant";
      dom.turnsContainer.appendChild(assistantTurn);

      if (turn.interrupted) {
        assistantTurn.innerHTML = outcomeCardHtml(
          "warning",
          tr("outcome.interruptedTitle"),
          `<p>${escapeHtml(tr("outcome.interruptedBody"))}</p>`,
          `<button type="button" class="btn-recovery is-primary btn-retry-interrupted">${escapeHtml(tr("outcome.retry"))}</button>`
        );
        const retryBtn = assistantTurn.querySelector(".btn-retry-interrupted");
        if (retryBtn) {
          retryBtn.addEventListener("click", () => {
            userTurn.remove();
            assistantTurn.remove();
            th.turns.splice(idx, 1);
            persistThreads();
            triggerSearch(turn.query, turn.scope || "All", { persistScope: false });
          });
        }
        return;
      }

      renderAssistantTurn(assistantTurn, turn.query, turn.scope || "All", turn.response, {
        updateSourcesPanel: isLast,
        autoOpenDesktop: isLast,
      });
    });

    syncHeaderUI();
    renderThreadHistory();
    persistLastSession();
    dom.threadScrollArea.scrollTop = 0;
  }

  function deleteSavedThread(threadId) {
    const idx = state.threads.findIndex((t) => t.id === threadId);
    if (idx < 0) return;
    state.threads.splice(idx, 1);
    if (state.activeThreadId === threadId) {
      cancelPendingTurn();
      state.activeThreadId = null;
      state.activeThreadTitle = "UUM Guide & Forms";
      state.lastQuery = "";
      state.lastAnswer = "";
      dom.turnsContainer.replaceChildren();
      if (dom.welcomeHero) dom.welcomeHero.classList.remove("hidden");
      resetViewerPlaceholder();
      renderReferenceCards([]);
      if (dom.rightPane) dom.rightPane.classList.add("collapsed");
      syncHeaderUI();
    }
    persistThreads();
    persistLastSession();
  }

  function renderThreadHistory() {
    if (!dom.threadsList) return;
    dom.threadsList.replaceChildren();
    if (!state.threads || state.threads.length === 0) {
      const empty = document.createElement("div");
      empty.className = "threads-empty";
      empty.textContent = tr("rail.noRecents");
      dom.threadsList.appendChild(empty);
      return;
    }

    const ordered = state.threads.slice().sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)));
    ordered.forEach((th) => {
      const isActive = th.id === state.activeThreadId;
      const isPinned = Boolean(th.pinned);
      const row = document.createElement("div");
      row.className = `thread-item-row${isActive ? " active" : ""}${isPinned ? " pinned" : ""}`;

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "thread-item-btn";
      btn.innerHTML = `${ICONS.message}<span class="thread-item-label">${escapeHtml(th.title)}</span>`;
      btn.title = th.turns && th.turns[0] ? th.turns[0].query : th.title;
      btn.addEventListener("click", () => restoreSavedThread(th));

      const renameBtn = document.createElement("button");
      renameBtn.type = "button";
      renameBtn.className = "btn-thread-rename";
      renameBtn.appendChild(createIconNode(ICONS.pencil));
      renameBtn.title = tr("chats.rename");
      renameBtn.setAttribute("aria-label", `${tr("chats.rename")}: ${th.title}`);
      renameBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        const input = document.createElement("input");
        input.type = "text";
        input.className = "thread-rename-input";
        input.maxLength = 120;
        input.value = th.title;
        input.setAttribute("aria-label", tr("chats.rename"));
        let done = false;
        const finish = (save) => {
          if (done) return;
          done = true;
          const next = input.value.trim();
          if (save && next && next !== th.title) renameThread(th.id, next);
          else renderThreadHistory();
        };
        input.addEventListener("click", (ev) => ev.stopPropagation());
        input.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter") finish(true);
          else if (ev.key === "Escape") finish(false);
        });
        input.addEventListener("blur", () => finish(true));
        btn.replaceWith(input);
        input.focus();
        input.select();
      });

      const pinBtn = document.createElement("button");
      pinBtn.type = "button";
      pinBtn.className = `btn-thread-pin${isPinned ? " pinned" : ""}`;
      pinBtn.appendChild(createIconNode(ICONS.bookmark));
      pinBtn.title = isPinned ? "Unpin saved chat" : "Pin / Save chat";
      pinBtn.setAttribute("aria-label", `${isPinned ? "Unpin" : "Pin"} chat ${th.title}`);
      pinBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        togglePinThread(th.id);
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn-thread-delete";
      delBtn.textContent = "×";
      delBtn.title = "Delete chat";
      delBtn.setAttribute("aria-label", `Delete chat ${th.title}`);
      delBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        deleteSavedThread(th.id);
      });

      row.appendChild(btn);
      row.appendChild(renameBtn);
      row.appendChild(pinBtn);
      row.appendChild(delBtn);
      dom.threadsList.appendChild(row);
    });
  }

  // ==================== View Switcher (Ask UUM / Documents & Forms / Saved / Form Workspace) ====================
  function switchView(viewKey) {
    state.activeView = viewKey;
    closeMobileSidebar(false);
    for (const b of [dom.navSearch, dom.navCatalog, dom.navSaved]) {
      if (!b) continue;
      b.classList.remove("active");
      b.removeAttribute("aria-current");
    }
    for (const v of [dom.viewSearch, dom.viewCatalog, dom.viewSaved, dom.viewFormStudio]) {
      if (v) v.classList.add("hidden");
    }

    if (viewKey === "catalog") {
      if (dom.navCatalog) {
        dom.navCatalog.classList.add("active");
        dom.navCatalog.setAttribute("aria-current", "page");
      }
      if (dom.viewCatalog) dom.viewCatalog.classList.remove("hidden");
      renderCatalogItems(false);
    } else if (viewKey === "saved") {
      if (dom.navSaved) {
        dom.navSaved.classList.add("active");
        dom.navSaved.setAttribute("aria-current", "page");
      }
      if (dom.viewSaved) dom.viewSaved.classList.remove("hidden");
      renderSavedChatsList();
      renderSavedList();
    } else if (viewKey === "form") {
      if (dom.viewFormStudio) dom.viewFormStudio.classList.remove("hidden");
    } else {
      if (dom.navSearch) {
        dom.navSearch.classList.add("active");
        dom.navSearch.setAttribute("aria-current", "page");
      }
      if (dom.viewSearch) dom.viewSearch.classList.remove("hidden");
    }

    syncHeaderUI();
    persistLastSession();
  }

  function syncActiveToggleLabel() {
    if (dom.activeToggleLabel) dom.activeToggleLabel.textContent = tr(state.filterActive ? "filter.activeOnly" : "filter.all");
  }

  // Text that JS renders (not data-i18n markup) is repainted here when the language changes.
  function renderLanguageDependentViews() {
    syncHeaderUI();
    syncScopeControls();
    syncActiveToggleLabel();
    updateCatalogTypeCounts();
    renderCatalogItems(false);
    renderSavedChatsList();
    renderSavedList();
    updateGuestNoticesVisibility();
    renderReferenceCards(state.currentSources, state.currentCitedIndexes);
    if (state.currentDocInViewer) {
      renderViewerContent();
    } else {
      paintViewerPlaceholder();
    }
    if (dom.sidebar && dom.btnCollapseSidebar && dom.sidebar.classList.contains("collapsed")) {
      dom.btnCollapseSidebar.title = tr("rail.expand");
      dom.btnCollapseSidebar.setAttribute("aria-label", dom.btnCollapseSidebar.title);
    }
  }

  // ==================== Event Listeners ====================
  function bindEvents() {
    if (dom.themeLightBtn) dom.themeLightBtn.addEventListener("click", () => applyTheme("light"));
    if (dom.themeDarkBtn) dom.themeDarkBtn.addEventListener("click", () => applyTheme("dark"));
    for (const btn of dom.langButtons) {
      btn.addEventListener("click", () => {
        if (window.UUMi18n) window.UUMi18n.setLang(btn.dataset.langVal);
      });
    }
    if (window.UUMi18n) {
      window.UUMi18n.onChange(() => {
        applyLanguageButtons();
        renderHeaderAuthUI();
        renderKbStatus();
        renderThreadHistory();
        renderLanguageDependentViews();
        relocalizeFormStudio();
      });
    }

    if (dom.navSearch) dom.navSearch.addEventListener("click", () => switchView("search"));
    if (dom.navCatalog) dom.navCatalog.addEventListener("click", () => switchView("catalog"));
    if (dom.navSaved) dom.navSaved.addEventListener("click", () => switchView("saved"));
    if (dom.btnGuestBannerDismiss) {
      dom.btnGuestBannerDismiss.addEventListener("click", () => {
        try {
          localStorage.setItem(GUEST_BANNER_KEY, "1");
        } catch (_) {
          // Storage unavailable: the banner just hides for this page view.
        }
        dom.guestBanner.classList.add("hidden");
        if (dom.queryInput) dom.queryInput.focus();
      });
    }

    if (dom.btnMobileMenu) dom.btnMobileMenu.addEventListener("click", toggleMobileSidebar);
    if (dom.btnFormStudioMenu) dom.btnFormStudioMenu.addEventListener("click", toggleMobileSidebar);
    if (dom.btnCloseMobileSidebar) dom.btnCloseMobileSidebar.addEventListener("click", () => closeMobileSidebar(true));
    if (dom.sidebarBackdrop) dom.sidebarBackdrop.addEventListener("click", () => closeMobileSidebar(true));

    if (dom.btnCollapseSidebar) {
      dom.btnCollapseSidebar.addEventListener("click", () => {
        const isCollapsed = dom.sidebar.classList.toggle("collapsed");
        dom.btnCollapseSidebar.setAttribute("aria-expanded", isCollapsed ? "false" : "true");
        dom.btnCollapseSidebar.title = tr(isCollapsed ? "rail.expand" : "rail.collapse");
        dom.btnCollapseSidebar.setAttribute("aria-label", dom.btnCollapseSidebar.title);
      });
    }

    for (const btn of [dom.btnToggleRightPane, dom.btnFormStudioSources]) {
      if (btn) btn.addEventListener("click", () => dom.rightPane.classList.toggle("collapsed"));
    }

    if (dom.btnCloseRightPane) dom.btnCloseRightPane.addEventListener("click", closeInspectorPane);
    if (dom.btnMobileBackAnswer) dom.btnMobileBackAnswer.addEventListener("click", closeInspectorPane);

    if (dom.tabBtnRefs) dom.tabBtnRefs.addEventListener("click", () => switchRightTab("refs"));
    if (dom.tabBtnViewer) dom.tabBtnViewer.addEventListener("click", () => switchRightTab("viewer"));
    if (dom.tabBtnBuilder) dom.tabBtnBuilder.addEventListener("click", () => switchRightTab("builder"));
    if (dom.btnBackToRefs) dom.btnBackToRefs.addEventListener("click", () => switchRightTab("refs"));

    if (dom.btnScopeMenu && dom.scopePopover) {
      dom.btnScopeMenu.addEventListener("click", (e) => {
        e.stopPropagation();
        dom.scopePopover.classList.toggle("hidden");
      });
    }

    if (dom.btnClearScope) {
      dom.btnClearScope.addEventListener("click", () => {
        state.activeScope = "All";
        syncScopeControls();
      });
    }

    document.addEventListener("click", (e) => {
      if (dom.scopePopover && !dom.scopePopover.contains(e.target) && dom.btnScopeMenu && !dom.btnScopeMenu.contains(e.target)) {
        dom.scopePopover.classList.add("hidden");
      }
      if (dom.autoPredictMenu && !dom.autoPredictMenu.contains(e.target) && dom.queryInput && e.target !== dom.queryInput) {
        hideAutoPredict();
      }
    });

    if (dom.btnFormStudioSave) dom.btnFormStudioSave.addEventListener("click", saveFormDraftNow);
    if (dom.btnFormStudioBack) {
      dom.btnFormStudioBack.addEventListener("click", () => {
        closeFormWorkspace();
      });
    }

    window.addEventListener("popstate", () => {
      const formParam = new URLSearchParams(window.location.search).get("form");
      if (formParam) {
        openFormByDocId(formParam, { fromPopstate: true });
      } else if (state.activeView === "form") {
        closeFormWorkspace({ fromPopstate: true });
      }
    });

    document.addEventListener("keydown", handleGlobalKeydown);

    if (dom.btnActiveToggle) {
      dom.btnActiveToggle.addEventListener("click", () => {
        state.filterActive = !state.filterActive;
        dom.btnActiveToggle.classList.toggle("active", state.filterActive);
        dom.btnActiveToggle.setAttribute("aria-pressed", state.filterActive ? "true" : "false");
        syncActiveToggleLabel();
      });
    }

    if (dom.btnNewThread) {
      dom.btnNewThread.addEventListener("click", startNewConversation);
    }

    if (dom.btnClearThreads) {
      dom.btnClearThreads.addEventListener("click", () => {
        const pinnedOnly = [];
        for (const t of state.threads) {
          if (t && t.pinned) pinnedOnly.push(t);
        }
        const removedCount = state.threads.length - pinnedOnly.length;
        const threadsBefore = state.threads.slice();
        const activeBefore = state.threads.find((t) => t.id === state.activeThreadId) || null;
        state.threads = pinnedOnly;
        if (state.activeThreadId && !state.threads.some((t) => t.id === state.activeThreadId)) {
          cancelPendingTurn();
          state.activeThreadId = null;
          state.activeThreadTitle = "UUM Guide & Forms";
          state.lastQuery = "";
          state.lastAnswer = "";
          dom.turnsContainer.replaceChildren();
          if (dom.welcomeHero) dom.welcomeHero.classList.remove("hidden");
          resetViewerPlaceholder();
          renderReferenceCards([]);
          if (dom.rightPane) dom.rightPane.classList.add("collapsed");
          syncHeaderUI();
        }
        persistThreads();
        persistLastSession();
        if (removedCount > 0) {
          const clearedMsg = pinnedOnly.length > 0
            ? tr("chats.clearedKept", { n: removedCount, kept: pinnedOnly.length })
            : tr("chats.cleared", { n: removedCount });
          showUndoToast(clearedMsg, () => {
            state.threads = threadsBefore;
            persistThreads();
            if (activeBefore && !state.activeThreadId) restoreSavedThread(activeBefore);
            persistLastSession();
          }, tr("chats.restored"));
        } else {
          showToast(tr("chats.noneToClear"));
        }
      });
    }

    if (dom.btnClearAllDrafts) {
      dom.btnClearAllDrafts.addEventListener("click", () => {
        clearAllFormDrafts();
      });
    }

    window.addEventListener("storage", (ev) => {
      if (state.authUser) return;
      if (ev.key === FORM_DRAFTS_KEY) {
        state.formDraftByDoc = loadStoredFormDrafts();
        if (state.currentFormDoc && state.currentFormSchema) {
          renderFormBuilderSchema(state.currentFormSchema, state.currentFormDoc);
          showToast(tr("studio.updatedElsewhere"));
        }
      } else if (ev.key === "uum_threads") {
        state.threads = normalizeStoredThreads(safeReadStorage("uum_threads", []));
        renderThreadHistory();
        renderSavedChatsList();
        updateSavedBadge();
      } else if (ev.key === "uum_saved_items") {
        const loaded = safeReadStorage("uum_saved_items", []);
        state.savedItems = Array.isArray(loaded) ? loaded : [];
        updateSavedBadge();
        renderSavedList();
        if (state.activeView === "catalog") renderCatalogItems(false);
      }
    });

    // Add-only bookmark save for current turn's cited sources (never deletes existing bookmarks)
    if (dom.btnSaveThread) {
      dom.btnSaveThread.addEventListener("click", () => {
        if (!state.currentSources || state.currentSources.length === 0) return;
        let addedCount = 0;
        state.currentSources.forEach((s) => {
          if (saveItemIfNew(s)) addedCount += 1;
        });
        if (addedCount > 0) {
          persistSavedItems();
          renderReferenceCards(state.currentSources);
          showToast(tr(addedCount > 1 ? "saved.addedMany" : "saved.addedOne", { n: addedCount }));
        } else {
          showToast(tr("saved.alreadySaved"));
        }
        dom.btnSaveThread.style.color = "var(--primary)";
        setTimeout(() => (dom.btnSaveThread.style.color = ""), 1500);
      });
    }

    function handleSearchSubmit() {
      const q = dom.queryInput ? dom.queryInput.value.trim() : "";
      if (q) {
        triggerSearch(q, state.activeScope, { persistScope: true });
      } else if (dom.queryInput) {
        dom.queryInput.focus();
        if (dom.searchForm) {
          dom.searchForm.classList.remove("shake");
          void dom.searchForm.offsetWidth;
          dom.searchForm.classList.add("shake");
        }
      }
    }

    if (dom.btnSubmitQuery) {
      dom.btnSubmitQuery.addEventListener("click", (e) => {
        e.preventDefault();
        handleSearchSubmit();
      });
    }

    if (dom.searchForm) {
      dom.searchForm.addEventListener("submit", (e) => {
        e.preventDefault();
        handleSearchSubmit();
      });
    }

    if (dom.queryInput) {
      dom.queryInput.addEventListener("input", updateAutoPredict);
      dom.queryInput.addEventListener("keydown", (e) => {
        const hasSuggestions = state.autoPredictItems && state.autoPredictItems.length > 0;
        if (hasSuggestions && e.key === "ArrowDown") {
          e.preventDefault();
          state.autoPredictIdx = (state.autoPredictIdx + 1) % state.autoPredictItems.length;
          highlightAutoPredict();
          return;
        }
        if (hasSuggestions && e.key === "ArrowUp") {
          e.preventDefault();
          state.autoPredictIdx = (state.autoPredictIdx - 1 + state.autoPredictItems.length) % state.autoPredictItems.length;
          highlightAutoPredict();
          return;
        }
        if (hasSuggestions && e.key === "Escape") {
          hideAutoPredict();
          return;
        }
        if (e.key === "Enter" && !e.shiftKey) {
          if (e.isComposing || e.keyCode === 229) return;
          e.preventDefault();
          if (hasSuggestions && state.autoPredictIdx >= 0) {
            const picked = state.autoPredictItems[state.autoPredictIdx];
            hideAutoPredict();
            triggerSearch(picked.query, picked.scope !== "All" ? picked.scope : state.activeScope, { persistScope: false });
            return;
          }
          hideAutoPredict();
          handleSearchSubmit();
        }
      });
    }

    if (dom.catSearchInput) dom.catSearchInput.addEventListener("input", () => renderCatalogItems(true));
    if (dom.catTypeSelect) dom.catTypeSelect.addEventListener("change", () => renderCatalogItems(true));
    if (dom.catCollegeSelect) dom.catCollegeSelect.addEventListener("change", () => renderCatalogItems(true));
    if (dom.btnCatalogLoadMore) {
      dom.btnCatalogLoadMore.addEventListener("click", () => {
        state.catalogVisibleLimit += CATALOG_PAGE_SIZE;
        renderCatalogItems(false);
      });
    }
  }

  function restoreLastSession() {
    const session = loadLastSession();
    if (!session) return;

    if (session.filterActive === true || session.filterActive === false) {
      state.filterActive = session.filterActive;
      if (dom.btnActiveToggle) dom.btnActiveToggle.classList.toggle("active", state.filterActive);
      syncActiveToggleLabel();
    }
    if (session.activeScope && SCOPES.some((s) => s.id === session.activeScope)) {
      state.activeScope = session.activeScope;
      syncScopeControls();
    }

    // A bare "/" always opens Ask; other views are reached by their own URLs (?view=, ?form=) or Recents.
  }

  // ==================== Initialization ====================
  function init() {
    applyTheme(state.activeTheme);
    if (isDesktopViewport() && state.rightPaneWidth) {
      applyRightPaneWidth(state.rightPaneWidth, false);
    }
    initRightPaneResizer();
    renderWelcomeStarters();
    applyLanguageButtons();
    renderKbStatus();
    renderThreadHistory();
    renderSavedChatsList();
    renderSavedList();
    updateSavedBadge();
    syncScopeControls();
    bindEvents();
    syncActiveToggleLabel();
    updateCatalogTypeCounts();
    paintViewerPlaceholder();
    const urlParams = new URLSearchParams(window.location.search);
    const initialFormParam = urlParams.get("form");
    const initialViewParam = urlParams.get("view");
    const initialQueryParam = urlParams.get("q");
    if (initialFormParam) {
      openFormByDocId(initialFormParam, { skipPushState: true, animate: false });
    } else if (initialViewParam === "catalog" || initialViewParam === "saved") {
      switchView(initialViewParam);
    } else if (initialQueryParam && initialQueryParam.trim()) {
      switchView("search");
      const scopeParam = urlParams.get("scope");
      const sharedScope = SCOPES.some((s) => s.id === scopeParam) ? scopeParam : "All";
      triggerSearch(initialQueryParam.trim(), sharedScope, { persistScope: false });
    } else {
      restoreLastSession();
    }
    loadCatalog();
    initAuthSession();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
