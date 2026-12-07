<!-- Ask UUM — Active Citation & Inspector -->
<!DOCTYPE html><html lang="en"><head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Ask UUM — Active Citation &amp; Inspector</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <script id="tailwind-config">/** @type {import('tailwindcss').Config} */
globalThis.tailwind = globalThis.tailwind || {};
globalThis.tailwind.config = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        'light-primary': '#1B3B6F',
        'light-on-primary': '#FFFFFF',
        'light-primary-container': '#EFF4FB',
        'light-on-primary-container': '#1B3B6F',
        'light-surface': '#F8FAFC',
        'light-surface-container-low': '#F1F5F9',
        'light-surface-container': '#FFFFFF',
        'light-on-surface': '#18181B',
        'light-on-surface-variant': '#52525B',
        'light-outline': '#71717A',
        'light-outline-variant': '#E2E8F0',
        'light-outline-strong': '#CBD5E1',
        'light-success': '#15803D',
        'light-on-success': '#FFFFFF',
        'light-success-container': '#DCFCE7',
        'light-on-success-container': '#15803D',
        'light-warning': '#B45309',
        'light-on-warning': '#FFFFFF',
        'light-warning-container': '#FEF3C7',
        'light-on-warning-container': '#B45309',
        'dark-primary': '#5B85B8',
        'dark-on-primary': '#121316',
        'dark-primary-container': '#1E293B',
        'dark-on-primary-container': '#E2E8F0',
        'dark-surface': '#181A1F',
        'dark-surface-container-low': '#121316',
        'dark-surface-container': '#20232A',
        'dark-on-surface': '#F4F4F5',
        'dark-on-surface-variant': '#A1A1AA',
        'dark-outline': '#71717A',
        'dark-outline-variant': '#2C303A',
        'dark-outline-strong': '#3F4451',
        'dark-success': '#4ADE80',
        'dark-on-success': '#121316',
        'dark-success-container': '#14532D',
        'dark-on-success-container': '#DCFCE7',
        'dark-warning': '#FBBF24',
        'dark-on-warning': '#121316',
        'dark-warning-container': '#451A03',
        'dark-on-warning-container': '#FEF3C7',
      },
      borderRadius: {
        'sm': '4px',
        'md': '6px',
        'DEFAULT': '8px',
        'lg': '12px',
        'full': '9999px',
      },
      spacing: {
        'xs': '4px',
        'sm': '8px',
        'md': '12px',
        'lg': '16px',
        'xl': '24px',
        '2xl': '32px',
        '3xl': '48px',
      },
      fontFamily: {
        'headline': ['"Geist"', 'sans-serif'],
        'title': ['"Geist"', 'sans-serif'],
        'body': ['"Geist"', 'sans-serif'],
        'label': ['"Geist"', 'sans-serif'],
        'mono': ['"Geist Mono"', 'monospace'],
      },
      fontSize: {
        'headline-lg': ['32px', { lineHeight: '38px', letterSpacing: '-0.64px', fontWeight: '600' }],
        'headline-lg-mobile': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-md': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-sm': ['17px', { lineHeight: '24px', letterSpacing: '-0.3px', fontWeight: '600' }],
        'title-md': ['15px', { lineHeight: '22px', letterSpacing: '-0.15px', fontWeight: '600' }],
        'body-md': ['15px', { lineHeight: '24px', letterSpacing: '0px', fontWeight: '400' }],
        'body-sm': ['13px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '400' }],
        'label-lg': ['14px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '500' }],
        'label-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'label-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
      },
      transitionDuration: {
        'state-change': '120ms',
        'pane-transition': '220ms',
      },
      transitionDelay: {
        'state-change': '0ms',
        'pane-transition': '0ms',
      },
      transitionTimingFunction: {
        'state-change': 'ease-out',
        'pane-transition': 'cubic-bezier(0.2, 0, 0, 1)',
      },
    },
  },
};
if (typeof module !== 'undefined') module.exports = globalThis.tailwind.config;
</script>
  <link href="https://fonts.googleapis.com/css2?family=Geist+Mono:wght@400;500;600&amp;family=Geist:wght@400;500;600;700&amp;display=swap" rel="stylesheet">
</head>
<body class="bg-light-surface text-light-on-surface font-body antialiased">
  <div class="min-h-[1024px] grid grid-cols-1 lg:grid-cols-[248px_1fr_440px]" data-stitch-vh="min-h-[1024px]===min-h-screen">

    <!-- LEFT NAVIGATION RAIL (248px, minimalist) -->
    <aside class="bg-light-surface-container-low/60 border-r border-light-outline-variant flex flex-col justify-between min-h-[1024px]" data-stitch-vh="min-h-[1024px]===min-h-screen">
      <div class="flex flex-col gap-xl p-lg">
        <!-- Brand Block -->
        <div class="flex items-center justify-between gap-sm">
          <div class="flex flex-col">
            <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface">UUM Guide &amp; Forms</span>
            <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant">Universiti Utara Malaysia</span>
          </div>
          <button data-component-id="button-icon" data-component-type="button" data-component-variant="icon" type="button" aria-label="Collapse sidebar" class="inline-flex items-center justify-center w-8 h-8 rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface transition-colors duration-state-change">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <rect width="18" height="18" x="3" y="3" rx="2"></rect><path d="M9 3v18"></path>
            </svg>
          </button>
        </div>

        <!-- Primary Action: New Question -->
        <button data-component-id="button-with-icon" data-component-type="button" data-component-variant="with-icon" type="button" class="w-full inline-flex items-center justify-center gap-sm min-h-9 px-md py-sm rounded-lg bg-light-primary text-light-on-primary font-label text-label-md hover:opacity-95 transition-opacity duration-state-change">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 5v14M5 12h14"></path>
          </svg>
          <span data-design-text-token="label-md">New Question</span>
        </button>

        <!-- Workspace Navigation -->
        <nav aria-label="Workspace views" class="flex flex-col gap-xs">
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md bg-light-primary-container text-light-on-primary-container">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Ask UUM</span>
            </span>
          </a>
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface transition-colors duration-state-change">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"></path><polyline points="14 2 14 8 20 8"></polyline>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Documents &amp; Forms</span>
            </span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">142</span>
          </a>
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface transition-colors duration-state-change">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"></path>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Saved</span>
            </span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">4</span>
          </a>
        </nav>

        <!-- Recents Thread List -->
        <div class="flex flex-col gap-sm pt-md border-t border-light-outline-variant">
          <div class="flex items-center justify-between px-xs">
            <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant">Recents</span>
            <button type="button" class="font-label text-label-sm text-light-on-surface-variant hover:text-light-on-surface">
              <span data-design-text-token="label-sm">Clear</span>
            </button>
          </div>
          <div class="flex flex-col gap-xs">
            <a href="#" class="px-sm py-xs rounded-md bg-light-surface-container text-light-on-surface truncate">
              <span data-design-text-token="body-sm" class="font-body text-body-sm">UUM internal research grant</span>
            </a>
            <a href="#" class="px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface truncate">
              <span data-design-text-token="body-sm" class="font-body text-body-sm">Syarat cuti belajar staf akademik</span>
            </a>
            <a href="#" class="px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface truncate">
              <span data-design-text-token="body-sm" class="font-body text-body-sm">COB minor declaration deadline</span>
            </a>
          </div>
        </div>
      </div>

      <!-- Sticky Bottom Footer -->
      <div class="p-lg border-t border-light-outline-variant flex flex-col gap-sm">
        <div class="flex items-center gap-xs">
          <span class="w-1.5 h-1.5 rounded-full bg-light-success" aria-hidden="true"></span>
          <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">142 docs indexed</span>
        </div>
        <div class="grid grid-cols-2 p-xs rounded-md bg-light-surface-container gap-xs">
          <button type="button" class="px-sm py-xs rounded bg-light-primary-container text-light-on-primary-container font-label text-label-sm text-center">
            <span data-design-text-token="label-sm">Light</span>
          </button>
          <button type="button" class="px-sm py-xs rounded text-light-on-surface-variant hover:text-light-on-surface font-label text-label-sm text-center">
            <span data-design-text-token="label-sm">Dark</span>
          </button>
        </div>
      </div>
    </aside>

    <!-- CENTER WORKSPACE (1fr) -->
    <main class="bg-light-surface flex flex-col justify-between min-h-[1024px] border-r border-light-outline-variant" data-stitch-vh="min-h-[1024px]===min-h-screen">
      <!-- Sticky 48px Header Bar -->
      <header class="h-12 px-xl bg-light-surface border-b border-light-outline-variant flex items-center justify-between gap-md sticky top-0 z-10">
        <div class="flex items-center gap-sm min-w-0">
          <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface truncate">UUM internal research grant</span>
          <span data-design-text-token="mono-sm" class="font-mono text-mono-sm px-sm py-0.5 rounded bg-light-primary-container text-light-on-primary-container shrink-0">RMC</span>
        </div>
        <div class="flex items-center gap-sm shrink-0">
          <button type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface font-label text-label-sm">
            <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"></path>
            </svg>
            <span data-design-text-token="label-sm">Bookmark</span>
          </button>
          <button type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md bg-light-primary text-light-on-primary font-label text-label-sm">
            <span data-design-text-token="label-sm">Sources</span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums">4</span>
          </button>
          <button type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface font-label text-label-sm">
            <span data-design-text-token="label-sm">Copy</span>
          </button>
        </div>
      </header>

      <!-- Conversation Thread -->
      <div class="flex-1 px-xl py-2xl max-w-prose w-full mx-auto flex flex-col gap-2xl">
        <!-- User Query Turn (borderless tonal bubble) -->
        <div class="flex justify-end">
          <div class="px-lg py-md rounded-lg bg-light-surface-container-low max-w-md">
            <p data-design-text-token="body-md" class="font-body text-body-md text-light-on-surface">
              How do I apply for the UUM internal research grant (Geran Penyelidikan Dalaman) and which official forms are required?
            </p>
          </div>
        </div>

        <!-- Assistant Answer Turn -->
        <article class="flex flex-col gap-xl">
          <!-- Quiet Verification Trace Line -->
          <div class="flex items-center gap-sm text-light-on-surface-variant">
            <span class="w-1.5 h-1.5 rounded-full bg-light-success shrink-0" aria-hidden="true"></span>
            <span data-design-text-token="body-sm" class="font-body text-body-sm">
              4 official documents checked · Scope: RMC · Active Docs Only
            </span>
          </div>

          <!-- Numbered Procedural Steps -->
          <div class="flex flex-col gap-lg">
            <p data-design-text-token="body-md" class="font-body text-body-md text-light-on-surface text-pretty">
              To apply for the UUM Internal Research Grant under the Research Management Centre (RMC), full-time academic staff must follow these verified steps:
            </p>

            <ol class="flex flex-col gap-lg list-decimal pl-lg">
              <li class="font-body text-body-md text-light-on-surface">
                <span data-design-text-token="body-md" class="font-semibold">Verify Principal Investigator eligibility:</span>
                <span data-design-text-token="body-md"> Confirm active academic appointment at UUM (minimum 2 years remaining service) and ensure no overdue final reports from previous RMC grants.</span>
                <button type="button" class="inline-flex items-center px-sm py-0.5 ml-xs rounded bg-light-primary-container text-light-on-primary-container font-mono text-mono-sm tabular-nums hover:underline">
                  <span data-design-text-token="mono-sm">CIRC-RMC-008 · p. 4</span>
                </button>
              </li>
              <li class="font-body text-body-md text-light-on-surface">
                <span data-design-text-token="body-md" class="font-semibold">Prepare the official application package:</span>
                <span data-design-text-token="body-md"> Complete the main grant application form alongside the research concept note and itemized vote budget (ceiling RM 35,000.00).</span>
                <button type="button" class="inline-flex items-center px-sm py-0.5 ml-xs rounded bg-light-primary-container text-light-on-primary-container font-mono text-mono-sm tabular-nums hover:underline">
                  <span data-design-text-token="mono-sm">FORM-RMC-073 · p. 2</span>
                </button>
              </li>
              <li class="font-body text-body-md text-light-on-surface">
                <span data-design-text-token="body-md" class="font-semibold">Obtain Dean &amp; School endorsement:</span>
                <span data-design-text-token="body-md"> Route Section F through your School Dean (e.g., School of Computing, UUM CAS) at least 14 working days before the cycle closing date.</span>
                <button type="button" class="inline-flex items-center px-sm py-0.5 ml-xs rounded bg-light-primary-container text-light-on-primary-container font-mono text-mono-sm tabular-nums hover:underline">
                  <span data-design-text-token="mono-sm">CIRC-RMC-008 · p. 6</span>
                </button>
              </li>
            </ol>
          </div>

          <!-- Linked Official Form Row (clean hairline) -->
          <div class="flex items-center justify-between gap-md py-md border-y border-light-outline-variant">
            <div class="flex items-center gap-md min-w-0">
              <span data-design-text-token="mono-sm" class="font-mono text-mono-sm px-sm py-0.5 rounded bg-light-primary-container text-light-on-primary-container shrink-0">FORM-RMC-073</span>
              <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface truncate">Research Grant Application Form (.docx)</span>
            </div>
            <div class="flex items-center gap-sm shrink-0">
              <button type="button" class="px-md py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface font-label text-label-md">
                <span data-design-text-token="label-md">Preview</span>
              </button>
              <button type="button" class="px-md py-xs rounded-md bg-light-primary text-light-on-primary font-label text-label-md hover:opacity-95">
                <span data-design-text-token="label-md">Fill &amp; Checklist</span>
              </button>
            </div>
          </div>

          <!-- Follow-up Query Pills -->
          <div class="flex flex-wrap items-center gap-sm">
            <button type="button" class="px-md py-xs rounded-full bg-light-surface-container-low text-light-on-surface-variant hover:text-light-on-surface font-body text-body-sm">
              <span data-design-text-token="body-sm">What budget votes are eligible under V11000?</span>
            </button>
            <button type="button" class="px-md py-xs rounded-full bg-light-surface-container-low text-light-on-surface-variant hover:text-light-on-surface font-body text-body-sm">
              <span data-design-text-token="body-sm">Can a co-researcher be from UUM COB?</span>
            </button>
          </div>
        </article>
      </div>

      <!-- Bottom Floating Composer Dock -->
      <div class="px-xl pb-xl pt-sm w-full max-w-prose mx-auto">
        <div class="rounded-lg bg-light-surface-container border border-light-outline-variant p-md flex flex-col gap-sm">
          <textarea rows="1" placeholder="Ask a follow-up in English or Bahasa Melayu..." class="w-full resize-none border-0 bg-transparent p-xs text-light-on-surface placeholder:text-light-outline font-body text-body-md focus:ring-0 focus:outline-none"></textarea>
          <div class="flex items-center justify-between gap-sm pt-xs">
            <div class="flex items-center gap-sm">
              <button type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md bg-light-primary-container text-light-on-primary-container font-label text-label-sm">
                <span data-design-text-token="label-sm">RMC</span>
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="m6 9 6 6 6-6"></path>
                </svg>
              </button>
              <button type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low font-label text-label-sm">
                <span class="w-1.5 h-1.5 rounded-full bg-light-success" aria-hidden="true"></span>
                <span data-design-text-token="label-sm">Active Docs</span>
              </button>
            </div>
            <button type="button" aria-label="Ask UUM" class="inline-flex items-center justify-center w-8 h-8 rounded-md bg-light-primary text-light-on-primary hover:opacity-95">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M5 12h14M12 5l7 7-7 7"></path>
              </svg>
            </button>
          </div>
        </div>
      </div>
    </main>

    <!-- RIGHT INSPECTOR PANE (440px, clean) -->
    <aside class="bg-light-surface-container flex flex-col min-h-[1024px]" data-stitch-vh="min-h-[1024px]===min-h-screen">
      <!-- Top 48px Tab Bar -->
      <div class="h-12 px-md border-b border-light-outline-variant flex items-center justify-between gap-sm">
        <div role="tablist" aria-label="Inspector views" class="inline-flex items-center gap-xs">
          <button role="tab" aria-selected="false" type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md text-light-on-surface-variant hover:text-light-on-surface font-label text-label-sm">
            <span data-design-text-token="label-sm">Sources</span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums">4</span>
          </button>
          <button role="tab" aria-selected="true" type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md bg-light-primary-container text-light-on-primary-container font-label text-label-sm">
            <span data-design-text-token="label-sm">Viewer</span>
          </button>
          <button role="tab" aria-selected="false" type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md text-light-on-surface-variant hover:text-light-on-surface font-label text-label-sm">
            <span data-design-text-token="label-sm">Checklist</span>
          </button>
        </div>
        <button type="button" aria-label="Close inspector" class="inline-flex items-center justify-center w-8 h-8 rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M18 6 6 18M6 6l12 12"></path>
          </svg>
        </button>
      </div>

      <!-- Compact Document Toolbar -->
      <div class="px-lg py-sm border-b border-light-outline-variant flex items-center justify-between gap-sm">
        <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface truncate">CIRC-RMC-008 · p. 4 of 12</span>
        <button type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md text-light-primary hover:bg-light-primary-container font-label text-label-sm shrink-0">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="7 10 12 15 17 10"></polyline><line x1="12" x2="12" y1="15" y2="3"></line>
          </svg>
          <span data-design-text-token="label-sm">Download PDF</span>
        </button>
      </div>

      <!-- PDF Document Canvas -->
      <div class="flex-1 bg-light-surface-container-low/60 p-lg overflow-y-auto">
        <div class="bg-light-surface-container rounded-lg p-xl flex flex-col gap-lg">
          <div class="flex items-center justify-between border-b border-light-outline-variant pb-sm">
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant">PEKELILING PENYELIDIKAN UUM BIL. 08/2025</span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-primary">Page 4</span>
          </div>
          <h3 data-design-text-token="headline-sm" class="font-headline text-headline-sm text-light-on-surface">
            3.2 Syarat Kelayakan Ketua Penyelidik (Principal Investigator)
          </h3>
          <p data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant">
            Permohonan Geran Penyelidikan Dalaman Universiti Utara Malaysia adalah terbuka kepada semua staf akademik tetap yang berkhidmat secara aktif di Pusat Pengajian (CAS, COB, COLGIS).
          </p>
          <div class="p-md rounded-md bg-light-primary-container">
            <p data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-primary-container">
              Pemohon hendaklah mempunyai baki tempoh perkhidmatan sekurang-kurangnya dua (2) tahun dari tarikh mula projek dan tiada laporan akhir geran RMC terdahulu yang tertunggak.
            </p>
          </div>
          <p data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant">
            Siling peruntukan maksimum bagi kategori Sains Sosial dan Pengkomputeran ialah RM 35,000.00 bagi tempoh pelaksanaan sehingga 24 bulan menggunakan borang rasmi FORM-RMC-073.
          </p>
        </div>
      </div>
    </aside>

  </div>


</body></html>

<!-- Official Form Workspace — FORM-RMC-073 -->
<!DOCTYPE html><html lang="en"><head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Official Form Workspace — FORM-RMC-073</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <script id="tailwind-config">/** @type {import('tailwindcss').Config} */
globalThis.tailwind = globalThis.tailwind || {};
globalThis.tailwind.config = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        'light-primary': '#1B3B6F',
        'light-on-primary': '#FFFFFF',
        'light-primary-container': '#EFF4FB',
        'light-on-primary-container': '#1B3B6F',
        'light-surface': '#F8FAFC',
        'light-surface-container-low': '#F1F5F9',
        'light-surface-container': '#FFFFFF',
        'light-on-surface': '#18181B',
        'light-on-surface-variant': '#52525B',
        'light-outline': '#71717A',
        'light-outline-variant': '#E2E8F0',
        'light-outline-strong': '#CBD5E1',
        'light-success': '#15803D',
        'light-on-success': '#FFFFFF',
        'light-success-container': '#DCFCE7',
        'light-on-success-container': '#15803D',
        'light-warning': '#B45309',
        'light-on-warning': '#FFFFFF',
        'light-warning-container': '#FEF3C7',
        'light-on-warning-container': '#B45309',
        'dark-primary': '#5B85B8',
        'dark-on-primary': '#121316',
        'dark-primary-container': '#1E293B',
        'dark-on-primary-container': '#E2E8F0',
        'dark-surface': '#181A1F',
        'dark-surface-container-low': '#121316',
        'dark-surface-container': '#20232A',
        'dark-on-surface': '#F4F4F5',
        'dark-on-surface-variant': '#A1A1AA',
        'dark-outline': '#71717A',
        'dark-outline-variant': '#2C303A',
        'dark-outline-strong': '#3F4451',
        'dark-success': '#4ADE80',
        'dark-on-success': '#121316',
        'dark-success-container': '#14532D',
        'dark-on-success-container': '#DCFCE7',
        'dark-warning': '#FBBF24',
        'dark-on-warning': '#121316',
        'dark-warning-container': '#451A03',
        'dark-on-warning-container': '#FEF3C7',
      },
      borderRadius: {
        'sm': '4px',
        'md': '6px',
        'DEFAULT': '8px',
        'lg': '12px',
        'full': '9999px',
      },
      spacing: {
        'xs': '4px',
        'sm': '8px',
        'md': '12px',
        'lg': '16px',
        'xl': '24px',
        '2xl': '32px',
        '3xl': '48px',
      },
      fontFamily: {
        'headline': ['"Geist"', 'sans-serif'],
        'title': ['"Geist"', 'sans-serif'],
        'body': ['"Geist"', 'sans-serif'],
        'label': ['"Geist"', 'sans-serif'],
        'mono': ['"Geist Mono"', 'monospace'],
      },
      fontSize: {
        'headline-lg': ['32px', { lineHeight: '38px', letterSpacing: '-0.64px', fontWeight: '600' }],
        'headline-lg-mobile': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-md': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-sm': ['17px', { lineHeight: '24px', letterSpacing: '-0.3px', fontWeight: '600' }],
        'title-md': ['15px', { lineHeight: '22px', letterSpacing: '-0.15px', fontWeight: '600' }],
        'body-md': ['15px', { lineHeight: '24px', letterSpacing: '0px', fontWeight: '400' }],
        'body-sm': ['13px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '400' }],
        'label-lg': ['14px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '500' }],
        'label-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'label-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
      },
      transitionDuration: {
        'state-change': '120ms',
        'pane-transition': '220ms',
      },
      transitionDelay: {
        'state-change': '0ms',
        'pane-transition': '0ms',
      },
      transitionTimingFunction: {
        'state-change': 'ease-out',
        'pane-transition': 'cubic-bezier(0.2, 0, 0, 1)',
      },
    },
  },
};
if (typeof module !== 'undefined') module.exports = globalThis.tailwind.config;
</script>
  <link href="https://fonts.googleapis.com/css2?family=Geist+Mono:wght@400;500;600&amp;family=Geist:wght@400;500;600;700&amp;display=swap" rel="stylesheet">
</head>
<body class="bg-light-surface text-light-on-surface font-body antialiased">
  <div class="min-h-[1024px] flex flex-col" data-stitch-vh="min-h-[1024px]===min-h-screen">

    <!-- Top Workspace Bar -->
    <header class="bg-light-surface-container border-b border-light-outline-variant px-xl py-sm flex flex-wrap items-center justify-between gap-md sticky top-0 z-20">
      <div class="flex items-center gap-md">
        <button type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface font-label text-label-md">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="m15 18-6-6 6-6"></path>
          </svg>
          <span data-design-text-token="label-md">Back</span>
        </button>
        <div class="flex items-center gap-sm">
          <h1 data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface">Research Grant Application</h1>
          <span data-design-text-token="mono-sm" class="font-mono text-mono-sm px-sm py-0.5 rounded bg-light-primary-container text-light-on-primary-container">FORM-RMC-073</span>
        </div>
      </div>

      <div class="flex items-center gap-sm">
        <button type="button" class="px-md py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface font-label text-label-sm">
          <span data-design-text-token="label-sm">View Original</span>
        </button>
        <button type="button" class="px-md py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface font-label text-label-sm">
          <span data-design-text-token="label-sm">Blank Template</span>
        </button>
      </div>
    </header>

    <!-- Related Forms Quick-Switcher Strip -->
    <div class="bg-light-surface border-b border-light-outline-variant px-xl py-sm flex items-center gap-md overflow-x-auto">
      <button type="button" class="px-sm py-xs rounded-md bg-light-primary-container text-light-on-primary-container font-mono text-mono-sm shrink-0">
        <span data-design-text-token="mono-sm">RMC-073 · Main Form</span>
      </button>
      <button type="button" class="px-sm py-xs rounded-md text-light-on-surface-variant hover:text-light-on-surface font-mono text-mono-sm shrink-0">
        <span data-design-text-token="mono-sm">RMC-001 · Concept</span>
      </button>
      <button type="button" class="px-sm py-xs rounded-md text-light-on-surface-variant hover:text-light-on-surface font-mono text-mono-sm shrink-0">
        <span data-design-text-token="mono-sm">RMC-008 · Circular</span>
      </button>
      <button type="button" class="px-sm py-xs rounded-md text-light-on-surface-variant hover:text-light-on-surface font-mono text-mono-sm shrink-0">
        <span data-design-text-token="mono-sm">BEN-036 · Vot</span>
      </button>
    </div>

    <!-- 2-Column Workspace Body -->
    <div class="flex-1 grid grid-cols-1 lg:grid-cols-[280px_1fr] max-w-7xl w-full mx-auto">

      <!-- Sticky Left Column: Steps & Checklist (borderless on surface) -->
      <aside class="border-r border-light-outline-variant p-xl flex flex-col gap-2xl bg-light-surface">
        <!-- Steps to Submit -->
        <details open class="flex flex-col gap-md">
          <summary class="cursor-pointer flex items-center justify-between font-title text-title-md text-light-on-surface">
            <span data-design-text-token="title-md">Steps to Submit</span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant">5</span>
          </summary>
          <ol class="mt-md flex flex-col gap-sm list-decimal pl-lg font-body text-body-sm text-light-on-surface-variant">
            <li><span data-design-text-token="body-sm">Lookup Principal Investigator (No.Per.)</span></li>
            <li><span data-design-text-token="body-sm">Add Co-Researchers &amp; Next Leader</span></li>
            <li><span data-design-text-token="body-sm">Plot Q1–Q4 milestones</span></li>
            <li><span data-design-text-token="body-sm">Verify RM 35,000.00 ceiling</span></li>
            <li><span data-design-text-token="body-sm">Download filled .docx</span></li>
          </ol>
        </details>

        <!-- Supporting Documents Checklist -->
        <details open class="pt-lg border-t border-light-outline-variant">
          <summary class="cursor-pointer flex items-center justify-between gap-sm">
            <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface truncate">Checklist</span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums px-sm py-0.5 rounded bg-light-success-container text-light-on-success-container">4/6</span>
          </summary>
          <div class="mt-md flex flex-col gap-sm">
            <label class="flex items-start gap-sm cursor-pointer">
              <input type="checkbox" checked class="mt-0.5 rounded border-light-outline-strong text-light-primary focus:ring-light-primary">
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface">Completed FORM-RMC-073</span>
            </label>
            <label class="flex items-start gap-sm cursor-pointer">
              <input type="checkbox" checked class="mt-0.5 rounded border-light-outline-strong text-light-primary focus:ring-light-primary">
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface">UUM Experts Record</span>
            </label>
            <label class="flex items-start gap-sm cursor-pointer">
              <input type="checkbox" checked class="mt-0.5 rounded border-light-outline-strong text-light-primary focus:ring-light-primary">
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface">Vot Breakdown (BEN-036)</span>
            </label>
            <label class="flex items-start gap-sm cursor-pointer">
              <input type="checkbox" checked class="mt-0.5 rounded border-light-outline-strong text-light-primary focus:ring-light-primary">
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface">Co-Researcher Letters</span>
            </label>
            <label class="flex items-start gap-sm cursor-pointer">
              <input type="checkbox" class="mt-0.5 rounded border-light-outline-strong text-light-primary focus:ring-light-primary">
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant">Dean Endorsement</span>
            </label>
            <label class="flex items-start gap-sm cursor-pointer">
              <input type="checkbox" class="mt-0.5 rounded border-light-outline-strong text-light-primary focus:ring-light-primary">
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant">Ethics Clearance</span>
            </label>
          </div>
        </details>
      </aside>

      <!-- Scrollable Right Editor Column (clean pure sheet) -->
      <main class="flex flex-col justify-between bg-light-surface-container">
        <div class="p-2xl flex flex-col gap-2xl max-w-4xl w-full">

          <!-- Collapsed Quick Auto-Fill Strip -->
          <details class="rounded-lg bg-light-surface-container-low/60 px-lg py-md">
            <summary class="cursor-pointer flex items-center justify-between gap-md">
              <div class="flex items-center gap-sm">
                <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface">Quick Auto-Fill</span>
                <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-primary">Official .docx</span>
              </div>
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant">Upload PDF/CV or Paste Notes</span>
            </summary>
          </details>

          <!-- Section A: Researcher Particulars -->
          <section class="pb-xl border-b border-light-outline-variant flex flex-col gap-lg">
            <div class="flex items-center justify-between">
              <h2 data-design-text-token="headline-sm" class="font-headline text-headline-sm text-light-on-surface">Section A: Researcher Particulars</h2>
              <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums px-sm py-0.5 rounded bg-light-success-container text-light-on-success-container">6/6 filled</span>
            </div>

            <!-- UUM Experts Lookup Row -->
            <div class="p-md rounded-lg bg-light-surface-container-low/70 flex flex-wrap items-end gap-md">
              <label class="flex flex-col gap-xs w-44">
                <span data-design-text-token="label-md" class="font-label text-label-md text-light-on-surface">Staff ID (No.Per.)</span>
                <input type="text" value="4821" class="px-md py-sm rounded-md bg-light-surface-container border border-light-outline-strong font-mono text-mono-md tabular-nums text-light-on-surface">
              </label>
              <button type="button" class="px-md py-sm rounded-md bg-light-primary text-light-on-primary font-label text-label-md">
                <span data-design-text-token="label-md">Lookup Experts</span>
              </button>
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant">Synced · 14 Scopus/WoS publications, 2 active grants</span>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-lg">
              <label class="flex flex-col gap-xs">
                <span data-design-text-token="label-md" class="font-label text-label-md text-light-on-surface">Full Name &amp; Title</span>
                <input type="text" value="Assoc. Prof. Dr. Ahmad Faiz bin Hassan" class="px-md py-sm rounded-md bg-light-surface-container border border-light-outline-strong font-body text-body-sm text-light-on-surface">
              </label>
              <label class="flex flex-col gap-xs">
                <span data-design-text-token="label-md" class="font-label text-label-md text-light-on-surface">School / College</span>
                <input type="text" value="School of Computing (SOC), UUM CAS" class="px-md py-sm rounded-md bg-light-surface-container border border-light-outline-strong font-body text-body-sm text-light-on-surface">
              </label>
            </div>
          </section>

          <!-- Co-Researcher Roster Table -->
          <section class="pb-xl border-b border-light-outline-variant flex flex-col gap-md">
            <div class="flex items-center justify-between">
              <h2 data-design-text-token="headline-sm" class="font-headline text-headline-sm text-light-on-surface">Section B: Co-Researcher Roster</h2>
              <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">2 members</span>
            </div>
            <div class="overflow-x-auto border border-light-outline-variant rounded-lg">
              <table class="w-full border-collapse text-left">
                <thead class="bg-light-surface-container-low border-b border-light-outline-variant">
                  <tr>
                    <th class="px-md py-sm font-label text-label-md text-light-on-surface"><span data-design-text-token="label-md">No.Per.</span></th>
                    <th class="px-md py-sm font-label text-label-md text-light-on-surface"><span data-design-text-token="label-md">Name</span></th>
                    <th class="px-md py-sm font-label text-label-md text-light-on-surface"><span data-design-text-token="label-md">School</span></th>
                    <th class="px-md py-sm font-label text-label-md text-light-on-surface text-center"><span data-design-text-token="label-md">Next Leader</span></th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-light-outline-variant">
                  <tr>
                    <td class="px-md py-sm font-mono text-mono-sm tabular-nums"><span data-design-text-token="mono-sm">5104</span></td>
                    <td class="px-md py-sm font-body text-body-sm"><span data-design-text-token="body-sm">Dr. Nurul Huda binti Ismail</span></td>
                    <td class="px-md py-sm font-body text-body-sm text-light-on-surface-variant"><span data-design-text-token="body-sm">School of Business Management (UUM COB)</span></td>
                    <td class="px-md py-sm text-center"><input type="radio" name="next_leader" checked class="text-light-primary focus:ring-light-primary"></td>
                  </tr>
                  <tr>
                    <td class="px-md py-sm font-mono text-mono-sm tabular-nums"><span data-design-text-token="mono-sm">6218</span></td>
                    <td class="px-md py-sm font-body text-body-sm"><span data-design-text-token="body-sm">Ts. Mohd Hafiz bin Razak</span></td>
                    <td class="px-md py-sm font-body text-body-sm text-light-on-surface-variant"><span data-design-text-token="body-sm">School of Computing (UUM CAS)</span></td>
                    <td class="px-md py-sm text-center"><input type="radio" name="next_leader" class="text-light-primary focus:ring-light-primary"></td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          <!-- Q1-Q4 Milestone Gantt Matrix & Budget Vote Breakdown -->
          <div class="grid grid-cols-1 xl:grid-cols-2 gap-xl">
            <!-- Gantt Matrix -->
            <section class="flex flex-col gap-md">
              <h2 data-design-text-token="headline-sm" class="font-headline text-headline-sm text-light-on-surface">Milestone Gantt (Q1–Q4)</h2>
              <div class="border border-light-outline-variant rounded-lg overflow-hidden">
                <table class="w-full border-collapse text-left">
                  <thead class="bg-light-surface-container-low border-b border-light-outline-variant">
                    <tr>
                      <th class="px-md py-sm font-label text-label-sm text-light-on-surface"><span data-design-text-token="label-sm">Activity</span></th>
                      <th class="px-sm py-sm font-mono text-mono-sm text-center"><span data-design-text-token="mono-sm">Q1</span></th>
                      <th class="px-sm py-sm font-mono text-mono-sm text-center"><span data-design-text-token="mono-sm">Q2</span></th>
                      <th class="px-sm py-sm font-mono text-mono-sm text-center"><span data-design-text-token="mono-sm">Q3</span></th>
                      <th class="px-sm py-sm font-mono text-mono-sm text-center"><span data-design-text-token="mono-sm">Q4</span></th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-light-outline-variant">
                    <tr>
                      <td class="px-md py-sm font-body text-body-sm"><span data-design-text-token="body-sm">Literature &amp; Instrument</span></td>
                      <td class="bg-light-primary-container text-center font-mono text-mono-sm text-light-on-primary-container">X</td>
                      <td></td>
                      <td></td>
                      <td></td>
                    </tr>
                    <tr>
                      <td class="px-md py-sm font-body text-body-sm"><span data-design-text-token="body-sm">Field Data Collection</span></td>
                      <td></td>
                      <td class="bg-light-primary-container text-center font-mono text-mono-sm text-light-on-primary-container">X</td>
                      <td class="bg-light-primary-container text-center font-mono text-mono-sm text-light-on-primary-container">X</td>
                      <td></td>
                    </tr>
                    <tr>
                      <td class="px-md py-sm font-body text-body-sm"><span data-design-text-token="body-sm">Final Report &amp; Manuscript</span></td>
                      <td></td>
                      <td></td>
                      <td></td>
                      <td class="bg-light-primary-container text-center font-mono text-mono-sm text-light-on-primary-container">X</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>

            <!-- Budget Vote Breakdown -->
            <section class="flex flex-col gap-md">
              <div class="flex items-center justify-between">
                <h2 data-design-text-token="headline-sm" class="font-headline text-headline-sm text-light-on-surface">Budget Vote Breakdown</h2>
                <span data-design-text-token="mono-md" class="font-mono text-mono-md tabular-nums text-light-primary">RM 35,000.00</span>
              </div>
              <div class="border border-light-outline-variant rounded-lg overflow-hidden">
                <table class="w-full border-collapse text-left">
                  <thead class="bg-light-surface-container-low border-b border-light-outline-variant">
                    <tr>
                      <th class="px-md py-sm font-label text-label-sm text-light-on-surface"><span data-design-text-token="label-sm">Vote</span></th>
                      <th class="px-md py-sm font-label text-label-sm text-light-on-surface"><span data-design-text-token="label-sm">Description</span></th>
                      <th class="px-md py-sm font-label text-label-sm text-light-on-surface text-right"><span data-design-text-token="label-sm">RM</span></th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-light-outline-variant">
                    <tr>
                      <td class="px-md py-sm font-mono text-mono-sm tabular-nums"><span data-design-text-token="mono-sm">V11000</span></td>
                      <td class="px-md py-sm font-body text-body-sm"><span data-design-text-token="body-sm">GRA Allowance</span></td>
                      <td class="px-md py-sm font-mono text-mono-sm tabular-nums text-right"><span data-design-text-token="mono-sm">18,000.00</span></td>
                    </tr>
                    <tr>
                      <td class="px-md py-sm font-mono text-mono-sm tabular-nums"><span data-design-text-token="mono-sm">V27000</span></td>
                      <td class="px-md py-sm font-body text-body-sm"><span data-design-text-token="body-sm">Research Materials</span></td>
                      <td class="px-md py-sm font-mono text-mono-sm tabular-nums text-right"><span data-design-text-token="mono-sm">9,500.00</span></td>
                    </tr>
                    <tr>
                      <td class="px-md py-sm font-mono text-mono-sm tabular-nums"><span data-design-text-token="mono-sm">V29000</span></td>
                      <td class="px-md py-sm font-body text-body-sm"><span data-design-text-token="body-sm">Professional Services</span></td>
                      <td class="px-md py-sm font-mono text-mono-sm tabular-nums text-right"><span data-design-text-token="mono-sm">7,500.00</span></td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        </div>

        <!-- Bottom Action Bar -->
        <footer class="bg-light-surface border-t border-light-outline-variant px-2xl py-md flex items-center justify-between gap-md">
          <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant">Official OpenXML tables preserved · Auto-saved</span>
          <div class="flex items-center gap-md">
            <button type="button" class="px-lg py-sm rounded-lg text-light-on-surface hover:bg-light-surface-container-low font-label text-label-lg">
              <span data-design-text-token="label-lg">Preview Proposal</span>
            </button>
            <button type="button" class="px-lg py-sm rounded-lg bg-light-primary text-light-on-primary font-label text-label-lg hover:opacity-95">
              <span data-design-text-token="label-lg">Download Filled .docx</span>
            </button>
          </div>
        </footer>
      </main>
    </div>

  </div>


</body></html>

<!-- Documents & Forms Library (Dark Mode) -->
<!DOCTYPE html><html lang="en" class="dark"><head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Documents &amp; Forms Library — Dark Research Mode</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <script id="tailwind-config">/** @type {import('tailwindcss').Config} */
globalThis.tailwind = globalThis.tailwind || {};
globalThis.tailwind.config = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        'light-primary': '#1B3B6F',
        'light-on-primary': '#FFFFFF',
        'light-primary-container': '#EFF4FB',
        'light-on-primary-container': '#1B3B6F',
        'light-surface': '#F8FAFC',
        'light-surface-container-low': '#F1F5F9',
        'light-surface-container': '#FFFFFF',
        'light-on-surface': '#18181B',
        'light-on-surface-variant': '#52525B',
        'light-outline': '#71717A',
        'light-outline-variant': '#E2E8F0',
        'light-outline-strong': '#CBD5E1',
        'light-success': '#15803D',
        'light-on-success': '#FFFFFF',
        'light-success-container': '#DCFCE7',
        'light-on-success-container': '#15803D',
        'light-warning': '#B45309',
        'light-on-warning': '#FFFFFF',
        'light-warning-container': '#FEF3C7',
        'light-on-warning-container': '#B45309',
        'dark-primary': '#5B85B8',
        'dark-on-primary': '#121316',
        'dark-primary-container': '#1E293B',
        'dark-on-primary-container': '#E2E8F0',
        'dark-surface': '#181A1F',
        'dark-surface-container-low': '#121316',
        'dark-surface-container': '#20232A',
        'dark-on-surface': '#F4F4F5',
        'dark-on-surface-variant': '#A1A1AA',
        'dark-outline': '#71717A',
        'dark-outline-variant': '#2C303A',
        'dark-outline-strong': '#3F4451',
        'dark-success': '#4ADE80',
        'dark-on-success': '#121316',
        'dark-success-container': '#14532D',
        'dark-on-success-container': '#DCFCE7',
        'dark-warning': '#FBBF24',
        'dark-on-warning': '#121316',
        'dark-warning-container': '#451A03',
        'dark-on-warning-container': '#FEF3C7',
      },
      borderRadius: {
        'sm': '4px',
        'md': '6px',
        'DEFAULT': '8px',
        'lg': '12px',
        'full': '9999px',
      },
      spacing: {
        'xs': '4px',
        'sm': '8px',
        'md': '12px',
        'lg': '16px',
        'xl': '24px',
        '2xl': '32px',
        '3xl': '48px',
      },
      fontFamily: {
        'headline': ['"Geist"', 'sans-serif'],
        'title': ['"Geist"', 'sans-serif'],
        'body': ['"Geist"', 'sans-serif'],
        'label': ['"Geist"', 'sans-serif'],
        'mono': ['"Geist Mono"', 'monospace'],
      },
      fontSize: {
        'headline-lg': ['32px', { lineHeight: '38px', letterSpacing: '-0.64px', fontWeight: '600' }],
        'headline-lg-mobile': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-md': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-sm': ['17px', { lineHeight: '24px', letterSpacing: '-0.3px', fontWeight: '600' }],
        'title-md': ['15px', { lineHeight: '22px', letterSpacing: '-0.15px', fontWeight: '600' }],
        'body-md': ['15px', { lineHeight: '24px', letterSpacing: '0px', fontWeight: '400' }],
        'body-sm': ['13px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '400' }],
        'label-lg': ['14px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '500' }],
        'label-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'label-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
      },
      transitionDuration: {
        'state-change': '120ms',
        'pane-transition': '220ms',
      },
      transitionDelay: {
        'state-change': '0ms',
        'pane-transition': '0ms',
      },
      transitionTimingFunction: {
        'state-change': 'ease-out',
        'pane-transition': 'cubic-bezier(0.2, 0, 0, 1)',
      },
    },
  },
};
if (typeof module !== 'undefined') module.exports = globalThis.tailwind.config;
</script>
  <link href="https://fonts.googleapis.com/css2?family=Geist+Mono:wght@400;500;600&amp;family=Geist:wght@400;500;600;700&amp;display=swap" rel="stylesheet">
</head>
<body class="bg-light-surface dark:bg-dark-surface text-light-on-surface dark:text-dark-on-surface font-body antialiased">
  <div class="min-h-[1024px] grid grid-cols-1 lg:grid-cols-[248px_1fr_440px]" data-stitch-vh="min-h-[1024px]===min-h-screen">

    <!-- LEFT NAVIGATION RAIL (248px, Dark Mode, minimalist) -->
    <aside class="bg-light-surface-container-low dark:bg-dark-surface-container-low border-r border-light-outline-variant dark:border-dark-outline-variant flex flex-col justify-between min-h-[1024px]" data-stitch-vh="min-h-[1024px]===min-h-screen">
      <div class="flex flex-col gap-xl p-lg">
        <!-- Brand Block -->
        <div class="flex items-center justify-between gap-sm">
          <div class="flex flex-col">
            <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface dark:text-dark-on-surface">UUM Guide &amp; Forms</span>
            <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Universiti Utara Malaysia</span>
          </div>
          <button type="button" aria-label="Collapse sidebar" class="inline-flex items-center justify-center w-8 h-8 rounded-md text-light-on-surface-variant dark:text-dark-on-surface-variant hover:bg-light-surface-container dark:hover:bg-dark-surface-container">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <rect width="18" height="18" x="3" y="3" rx="2"></rect><path d="M9 3v18"></path>
            </svg>
          </button>
        </div>

        <!-- New Question -->
        <button type="button" class="w-full inline-flex items-center justify-center gap-sm min-h-9 px-md py-sm rounded-lg bg-light-primary dark:bg-dark-primary text-light-on-primary dark:text-dark-on-primary font-label text-label-md">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 5v14M5 12h14"></path>
          </svg>
          <span data-design-text-token="label-md">New Question</span>
        </button>

        <!-- Workspace Navigation (Documents & Forms active) -->
        <nav aria-label="Workspace views" class="flex flex-col gap-xs">
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Ask UUM</span>
            </span>
          </a>
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md bg-light-primary-container dark:bg-dark-primary-container text-light-on-primary-container dark:text-dark-on-primary-container">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"></path><polyline points="14 2 14 8 20 8"></polyline>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Documents &amp; Forms</span>
            </span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-primary-container dark:text-dark-on-primary-container">142</span>
          </a>
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"></path>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Saved</span>
            </span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">4</span>
          </a>
        </nav>
      </div>

      <!-- Sticky Bottom Footer -->
      <div class="p-lg border-t border-light-outline-variant dark:border-dark-outline-variant flex flex-col gap-sm">
        <div class="flex items-center gap-xs">
          <span class="w-1.5 h-1.5 rounded-full bg-light-success dark:bg-dark-success" aria-hidden="true"></span>
          <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">142 docs indexed</span>
        </div>
        <div class="grid grid-cols-2 p-xs rounded-md bg-light-surface-container dark:bg-dark-surface-container gap-xs">
          <button type="button" class="px-sm py-xs rounded text-light-on-surface-variant dark:text-dark-on-surface-variant font-label text-label-sm text-center">
            <span data-design-text-token="label-sm">Light</span>
          </button>
          <button type="button" class="px-sm py-xs rounded bg-light-primary-container dark:bg-dark-primary-container text-light-on-primary-container dark:text-dark-on-primary-container font-label text-label-sm text-center">
            <span data-design-text-token="label-sm">Dark</span>
          </button>
        </div>
      </div>
    </aside>

    <!-- CENTER WORKSPACE: DOCUMENTS & FORMS CATALOG -->
    <main class="bg-light-surface dark:bg-dark-surface flex flex-col min-h-[1024px] border-r border-light-outline-variant dark:border-dark-outline-variant" data-stitch-vh="min-h-[1024px]===min-h-screen">
      <!-- 48px Top Header -->
      <header class="h-12 px-xl bg-light-surface dark:bg-dark-surface border-b border-light-outline-variant dark:border-dark-outline-variant flex items-center justify-between">
        <h1 data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface dark:text-dark-on-surface">Documents &amp; Forms</h1>
        <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant dark:text-dark-on-surface-variant">8 of 142</span>
      </header>

      <!-- Filter Toolbar -->
      <div class="px-xl py-md border-b border-light-outline-variant dark:border-dark-outline-variant grid grid-cols-1 md:grid-cols-[1fr_160px_200px] gap-md">
        <div class="relative flex items-center">
          <span aria-hidden="true" class="absolute left-md text-light-on-surface-variant dark:text-dark-on-surface-variant pointer-events-none">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="11" cy="11" r="8"></circle><path d="m21 21-4.3-4.3"></path>
            </svg>
          </span>
          <input type="search" value="RMC" aria-label="Search documents" class="w-full min-h-9 pl-2xl pr-md py-xs rounded-md bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant text-light-on-surface dark:text-dark-on-surface font-body text-body-sm">
        </div>
        <select aria-label="Document Type" class="min-h-9 px-md py-xs rounded-md bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant text-light-on-surface dark:text-dark-on-surface font-body text-body-sm">
          <option selected>PTJ &amp; Staff Forms</option>
          <option>All Types</option>
        </select>
        <select aria-label="College or PTJ" class="min-h-9 px-md py-xs rounded-md bg-light-surface-container dark:bg-dark-surface-container border border-light-outline-variant dark:border-dark-outline-variant text-light-on-surface dark:text-dark-on-surface font-body text-body-sm">
          <option selected>RMC</option>
          <option>All PTJs</option>
        </select>
      </div>

      <!-- Clean Hairline-Divided Document Ledger -->
      <div class="flex-1 divide-y divide-light-outline-variant dark:divide-dark-outline-variant">
        <div class="px-xl py-lg flex items-center justify-between gap-md hover:bg-light-surface-container dark:hover:bg-dark-surface-container">
          <div class="flex items-center gap-md min-w-0">
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant shrink-0">FORM-RMC-073</span>
            <div class="flex flex-col min-w-0">
              <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface dark:text-dark-on-surface truncate">Research Grant Application Form</span>
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">RMC · DOCX · Active</span>
            </div>
          </div>
          <div class="flex items-center gap-sm shrink-0">
            <button type="button" class="px-sm py-xs rounded-md text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface font-label text-label-sm"><span data-design-text-token="label-sm">Preview</span></button>
            <button type="button" class="px-sm py-xs rounded-md bg-light-primary dark:bg-dark-primary text-light-on-primary dark:text-dark-on-primary font-label text-label-sm"><span data-design-text-token="label-sm">Fill</span></button>
          </div>
        </div>

        <!-- Selected Row -->
        <div class="px-xl py-lg flex items-center justify-between gap-md bg-light-surface-container dark:bg-dark-surface-container">
          <div class="flex items-center gap-md min-w-0">
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm px-sm py-0.5 rounded bg-light-primary-container dark:bg-dark-primary-container text-light-on-primary-container dark:text-dark-on-primary-container shrink-0">FORM-RMC-060</span>
            <div class="flex flex-col min-w-0">
              <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface dark:text-dark-on-surface truncate">Research Progress &amp; Milestone Extension</span>
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">RMC · DOCX · Active</span>
            </div>
          </div>
          <div class="flex items-center gap-sm shrink-0">
            <button type="button" class="px-sm py-xs rounded-md text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface font-label text-label-sm"><span data-design-text-token="label-sm">Preview</span></button>
            <button type="button" class="px-sm py-xs rounded-md bg-light-primary dark:bg-dark-primary text-light-on-primary dark:text-dark-on-primary font-label text-label-sm"><span data-design-text-token="label-sm">Fill</span></button>
          </div>
        </div>

        <div class="px-xl py-lg flex items-center justify-between gap-md hover:bg-light-surface-container dark:hover:bg-dark-surface-container">
          <div class="flex items-center gap-md min-w-0">
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant shrink-0">CIRC-RMC-008</span>
            <div class="flex flex-col min-w-0">
              <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface dark:text-dark-on-surface truncate">Internal Research Grant Guidelines 2025</span>
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">RMC · PDF · Active</span>
            </div>
          </div>
          <button type="button" class="px-sm py-xs rounded-md text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface font-label text-label-sm shrink-0"><span data-design-text-token="label-sm">Preview</span></button>
        </div>

        <div class="px-xl py-lg flex items-center justify-between gap-md hover:bg-light-surface-container dark:hover:bg-dark-surface-container">
          <div class="flex items-center gap-md min-w-0">
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant dark:text-dark-on-surface-variant shrink-0">FORM-BEN-036</span>
            <div class="flex flex-col min-w-0">
              <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface dark:text-dark-on-surface truncate">Research Grant Vot Allocation &amp; Transfer</span>
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Jabatan Bendahari · DOCX · Active</span>
            </div>
          </div>
          <div class="flex items-center gap-sm shrink-0">
            <button type="button" class="px-sm py-xs rounded-md text-light-on-surface-variant dark:text-dark-on-surface-variant hover:text-light-on-surface dark:hover:text-dark-on-surface font-label text-label-sm"><span data-design-text-token="label-sm">Preview</span></button>
            <button type="button" class="px-sm py-xs rounded-md bg-light-primary dark:bg-dark-primary text-light-on-primary dark:text-dark-on-primary font-label text-label-sm"><span data-design-text-token="label-sm">Fill</span></button>
          </div>
        </div>
      </div>
    </main>

    <!-- RIGHT INSPECTOR PANE (440px, Checklist Tab Active) -->
    <aside class="bg-light-surface-container dark:bg-dark-surface-container flex flex-col min-h-[1024px]" data-stitch-vh="min-h-[1024px]===min-h-screen">
      <div class="h-12 px-md border-b border-light-outline-variant dark:border-dark-outline-variant flex items-center justify-between gap-sm">
        <div role="tablist" aria-label="Inspector views" class="inline-flex items-center gap-xs">
          <button role="tab" aria-selected="false" type="button" class="px-sm py-xs rounded-md text-light-on-surface-variant dark:text-dark-on-surface-variant font-label text-label-sm"><span data-design-text-token="label-sm">Sources</span></button>
          <button role="tab" aria-selected="false" type="button" class="px-sm py-xs rounded-md text-light-on-surface-variant dark:text-dark-on-surface-variant font-label text-label-sm"><span data-design-text-token="label-sm">Viewer</span></button>
          <button role="tab" aria-selected="true" type="button" class="px-sm py-xs rounded-md bg-light-primary-container dark:bg-dark-primary-container text-light-on-primary-container dark:text-dark-on-primary-container font-label text-label-sm"><span data-design-text-token="label-sm">Checklist</span></button>
        </div>
        <button type="button" aria-label="Close inspector" class="inline-flex items-center justify-center w-8 h-8 rounded-md text-light-on-surface-variant dark:text-dark-on-surface-variant">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M18 6 6 18M6 6l12 12"></path>
          </svg>
        </button>
      </div>

      <div class="p-xl flex flex-col gap-xl">
        <div class="flex flex-col gap-sm pb-lg border-b border-light-outline-variant dark:border-dark-outline-variant">
          <span data-design-text-token="mono-sm" class="self-start font-mono text-mono-sm px-sm py-0.5 rounded bg-light-primary-container dark:bg-dark-primary-container text-light-on-primary-container dark:text-dark-on-primary-container">FORM-RMC-060</span>
          <h2 data-design-text-token="headline-sm" class="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">Submission Checklist: Progress &amp; Milestone Extension</h2>
        </div>

        <div class="flex flex-col gap-md">
          <label class="flex items-start gap-sm">
            <input type="checkbox" checked class="mt-0.5 rounded border-light-outline-strong dark:border-dark-outline-strong text-light-primary dark:text-dark-primary">
            <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface dark:text-dark-on-surface">Signed FORM-RMC-060 with revised Q1–Q4 timeline</span>
          </label>
          <label class="flex items-start gap-sm">
            <input type="checkbox" checked class="mt-0.5 rounded border-light-outline-strong dark:border-dark-outline-strong text-light-primary dark:text-dark-primary">
            <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface dark:text-dark-on-surface">Latest Jabatan Bendahari vot expenditure statement</span>
          </label>
          <label class="flex items-start gap-sm">
            <input type="checkbox" class="mt-0.5 rounded border-light-outline-strong dark:border-dark-outline-strong text-light-primary dark:text-dark-primary">
            <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">Justification letter endorsed by School Dean</span>
          </label>
        </div>

        <button type="button" class="w-full py-sm px-md rounded-lg bg-light-primary dark:bg-dark-primary text-light-on-primary dark:text-dark-on-primary font-label text-label-md">
          <span data-design-text-token="label-md">Open in Form Studio</span>
        </button>
      </div>
    </aside>

  </div>


</body></html>

<!-- Saved — Chats, Drafts & Bookmarks -->
<!DOCTYPE html><html lang="en"><head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Saved — Chats, Drafts &amp; Bookmarks</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <script id="tailwind-config">/** @type {import('tailwindcss').Config} */
globalThis.tailwind = globalThis.tailwind || {};
globalThis.tailwind.config = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        'light-primary': '#1B3B6F',
        'light-on-primary': '#FFFFFF',
        'light-primary-container': '#EFF4FB',
        'light-on-primary-container': '#1B3B6F',
        'light-surface': '#F8FAFC',
        'light-surface-container-low': '#F1F5F9',
        'light-surface-container': '#FFFFFF',
        'light-on-surface': '#18181B',
        'light-on-surface-variant': '#52525B',
        'light-outline': '#71717A',
        'light-outline-variant': '#E2E8F0',
        'light-outline-strong': '#CBD5E1',
        'light-success': '#15803D',
        'light-on-success': '#FFFFFF',
        'light-success-container': '#DCFCE7',
        'light-on-success-container': '#15803D',
        'light-warning': '#B45309',
        'light-on-warning': '#FFFFFF',
        'light-warning-container': '#FEF3C7',
        'light-on-warning-container': '#B45309',
        'dark-primary': '#5B85B8',
        'dark-on-primary': '#121316',
        'dark-primary-container': '#1E293B',
        'dark-on-primary-container': '#E2E8F0',
        'dark-surface': '#181A1F',
        'dark-surface-container-low': '#121316',
        'dark-surface-container': '#20232A',
        'dark-on-surface': '#F4F4F5',
        'dark-on-surface-variant': '#A1A1AA',
        'dark-outline': '#71717A',
        'dark-outline-variant': '#2C303A',
        'dark-outline-strong': '#3F4451',
        'dark-success': '#4ADE80',
        'dark-on-success': '#121316',
        'dark-success-container': '#14532D',
        'dark-on-success-container': '#DCFCE7',
        'dark-warning': '#FBBF24',
        'dark-on-warning': '#121316',
        'dark-warning-container': '#451A03',
        'dark-on-warning-container': '#FEF3C7',
      },
      borderRadius: {
        'sm': '4px',
        'md': '6px',
        'DEFAULT': '8px',
        'lg': '12px',
        'full': '9999px',
      },
      spacing: {
        'xs': '4px',
        'sm': '8px',
        'md': '12px',
        'lg': '16px',
        'xl': '24px',
        '2xl': '32px',
        '3xl': '48px',
      },
      fontFamily: {
        'headline': ['"Geist"', 'sans-serif'],
        'title': ['"Geist"', 'sans-serif'],
        'body': ['"Geist"', 'sans-serif'],
        'label': ['"Geist"', 'sans-serif'],
        'mono': ['"Geist Mono"', 'monospace'],
      },
      fontSize: {
        'headline-lg': ['32px', { lineHeight: '38px', letterSpacing: '-0.64px', fontWeight: '600' }],
        'headline-lg-mobile': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-md': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-sm': ['17px', { lineHeight: '24px', letterSpacing: '-0.3px', fontWeight: '600' }],
        'title-md': ['15px', { lineHeight: '22px', letterSpacing: '-0.15px', fontWeight: '600' }],
        'body-md': ['15px', { lineHeight: '24px', letterSpacing: '0px', fontWeight: '400' }],
        'body-sm': ['13px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '400' }],
        'label-lg': ['14px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '500' }],
        'label-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'label-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
      },
      transitionDuration: {
        'state-change': '120ms',
        'pane-transition': '220ms',
      },
      transitionDelay: {
        'state-change': '0ms',
        'pane-transition': '0ms',
      },
      transitionTimingFunction: {
        'state-change': 'ease-out',
        'pane-transition': 'cubic-bezier(0.2, 0, 0, 1)',
      },
    },
  },
};
if (typeof module !== 'undefined') module.exports = globalThis.tailwind.config;
</script>
  <link href="https://fonts.googleapis.com/css2?family=Geist+Mono:wght@400;500;600&amp;family=Geist:wght@400;500;600;700&amp;display=swap" rel="stylesheet">
</head>
<body class="bg-light-surface text-light-on-surface font-body antialiased">
  <div class="min-h-[1024px] grid grid-cols-1 lg:grid-cols-[248px_1fr]" data-stitch-vh="min-h-[1024px]===min-h-screen">

    <!-- LEFT NAVIGATION RAIL (248px, Saved active, minimalist) -->
    <aside class="bg-light-surface-container-low/60 border-r border-light-outline-variant flex flex-col justify-between min-h-[1024px]" data-stitch-vh="min-h-[1024px]===min-h-screen">
      <div class="flex flex-col gap-xl p-lg">
        <!-- Brand Block -->
        <div class="flex items-center justify-between gap-sm">
          <div class="flex flex-col">
            <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface">UUM Guide &amp; Forms</span>
            <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant">Universiti Utara Malaysia</span>
          </div>
          <button type="button" aria-label="Collapse sidebar" class="inline-flex items-center justify-center w-8 h-8 rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <rect width="18" height="18" x="3" y="3" rx="2"></rect><path d="M9 3v18"></path>
            </svg>
          </button>
        </div>

        <!-- Primary Action: New Question -->
        <button type="button" class="w-full inline-flex items-center justify-center gap-sm min-h-9 px-md py-sm rounded-lg bg-light-primary text-light-on-primary font-label text-label-md hover:opacity-95">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 5v14M5 12h14"></path>
          </svg>
          <span data-design-text-token="label-md">New Question</span>
        </button>

        <!-- Workspace Navigation (Saved Active) -->
        <nav aria-label="Workspace views" class="flex flex-col gap-xs">
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Ask UUM</span>
            </span>
          </a>
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"></path><polyline points="14 2 14 8 20 8"></polyline>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Documents &amp; Forms</span>
            </span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">142</span>
          </a>
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md bg-light-primary-container text-light-on-primary-container">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"></path>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Saved</span>
            </span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-primary-container">4</span>
          </a>
        </nav>

        <!-- Recents Thread List -->
        <div class="flex flex-col gap-sm pt-md border-t border-light-outline-variant">
          <div class="flex items-center justify-between px-xs">
            <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant">Recents</span>
            <button type="button" class="font-label text-label-sm text-light-on-surface-variant hover:text-light-on-surface">
              <span data-design-text-token="label-sm">Clear</span>
            </button>
          </div>
          <div class="flex flex-col gap-xs">
            <a href="#" class="px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface truncate">
              <span data-design-text-token="body-sm" class="font-body text-body-sm">UUM internal research grant</span>
            </a>
            <a href="#" class="px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface truncate">
              <span data-design-text-token="body-sm" class="font-body text-body-sm">Syarat cuti belajar staf akademik</span>
            </a>
          </div>
        </div>
      </div>

      <!-- Sticky Bottom Footer -->
      <div class="p-lg border-t border-light-outline-variant flex flex-col gap-sm">
        <div class="flex items-center gap-xs">
          <span class="w-1.5 h-1.5 rounded-full bg-light-success" aria-hidden="true"></span>
          <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">142 docs indexed</span>
        </div>
        <div class="grid grid-cols-2 p-xs rounded-md bg-light-surface-container gap-xs">
          <button type="button" class="px-sm py-xs rounded bg-light-primary-container text-light-on-primary-container font-label text-label-sm text-center">
            <span data-design-text-token="label-sm">Light</span>
          </button>
          <button type="button" class="px-sm py-xs rounded text-light-on-surface-variant hover:text-light-on-surface font-label text-label-sm text-center">
            <span data-design-text-token="label-sm">Dark</span>
          </button>
        </div>
      </div>
    </aside>

    <!-- CENTER WORKSPACE: SAVED VIEW (#viewSaved) -->
    <main class="bg-light-surface flex flex-col min-h-[1024px]" data-stitch-vh="min-h-[1024px]===min-h-screen">
      <!-- 48px Header Bar -->
      <header class="h-12 px-xl bg-light-surface border-b border-light-outline-variant flex items-center justify-between gap-md sticky top-0 z-10">
        <div class="flex items-center gap-sm">
          <h1 data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface">Saved</h1>
          <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">4</span>
        </div>
        <button type="button" class="px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface font-label text-label-sm">
          <span data-design-text-token="label-sm">Clear drafts</span>
        </button>
      </header>

      <!-- 3 Open Hairline-Divided Subsections -->
      <div class="p-2xl max-w-3xl w-full mx-auto flex flex-col gap-2xl">

        <!-- Subsection 1: In-Progress Form Drafts -->
        <section class="flex flex-col gap-sm">
          <div class="flex items-center justify-between pb-sm border-b border-light-outline-variant">
            <h2 data-design-text-token="headline-sm" class="font-headline text-headline-sm text-light-on-surface">In-Progress Form Drafts</h2>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant">7-day local storage</span>
          </div>

          <div class="divide-y divide-light-outline-variant">
            <div class="py-lg flex items-center justify-between gap-md">
              <div class="flex items-center gap-md min-w-0">
                <span data-design-text-token="mono-sm" class="font-mono text-mono-sm px-sm py-0.5 rounded bg-light-primary-container text-light-on-primary-container shrink-0">FORM-RMC-073</span>
                <div class="flex flex-col min-w-0">
                  <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface truncate">Research Grant Application — Assoc. Prof. Dr. Ahmad Faiz</span>
                  <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant">68% filled · Expires in 6 days</span>
                </div>
              </div>
              <button type="button" class="px-md py-xs rounded-md bg-light-primary text-light-on-primary font-label text-label-sm shrink-0">
                <span data-design-text-token="label-sm">Resume</span>
              </button>
            </div>

            <div class="py-lg flex items-center justify-between gap-md">
              <div class="flex items-center gap-md min-w-0">
                <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant shrink-0">FORM-BEN-036</span>
                <div class="flex flex-col min-w-0">
                  <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface truncate">Research Grant Vot Allocation &amp; Transfer</span>
                  <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant">35% filled · Expires in 4 days</span>
                </div>
              </div>
              <button type="button" class="px-md py-xs rounded-md bg-light-primary text-light-on-primary font-label text-label-sm shrink-0">
                <span data-design-text-token="label-sm">Resume</span>
              </button>
            </div>
          </div>
        </section>

        <!-- Subsection 2: Saved Chats -->
        <section class="flex flex-col gap-sm">
          <div class="flex items-center justify-between pb-sm border-b border-light-outline-variant">
            <h2 data-design-text-token="headline-sm" class="font-headline text-headline-sm text-light-on-surface">Saved Chats</h2>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">2</span>
          </div>

          <div class="divide-y divide-light-outline-variant">
            <div class="py-lg flex items-center justify-between gap-md">
              <div class="flex flex-col gap-xs min-w-0">
                <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface truncate">How do I apply for the UUM internal research grant?</span>
                <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant">RMC · 4 sources cited</span>
              </div>
              <button type="button" class="px-md py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface font-label text-label-sm shrink-0">
                <span data-design-text-token="label-sm">Open</span>
              </button>
            </div>

            <div class="py-lg flex items-center justify-between gap-md">
              <div class="flex flex-col gap-xs min-w-0">
                <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface truncate">Tuntutan elaun perjalanan rasmi luar negara &amp; dokumen sokongan</span>
                <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant">Bendahari · 3 sources cited</span>
              </div>
              <button type="button" class="px-md py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface font-label text-label-sm shrink-0">
                <span data-design-text-token="label-sm">Open</span>
              </button>
            </div>
          </div>
        </section>

        <!-- Subsection 3: Saved Documents & Forms -->
        <section class="flex flex-col gap-sm">
          <div class="flex items-center justify-between pb-sm border-b border-light-outline-variant">
            <h2 data-design-text-token="headline-sm" class="font-headline text-headline-sm text-light-on-surface">Saved Documents &amp; Forms</h2>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">2</span>
          </div>

          <div class="divide-y divide-light-outline-variant">
            <div class="py-lg flex items-center justify-between gap-md">
              <div class="flex items-center gap-md min-w-0">
                <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant shrink-0">CIRC-RMC-008</span>
                <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface truncate">Internal Research Grant Guidelines 2025</span>
              </div>
              <button type="button" class="px-md py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface font-label text-label-sm shrink-0">
                <span data-design-text-token="label-sm">Preview</span>
              </button>
            </div>

            <div class="py-lg flex items-center justify-between gap-md">
              <div class="flex items-center gap-md min-w-0">
                <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant shrink-0">CIRC-BEN-004</span>
                <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface truncate">Pekeliling Bendahari: Tuntutan Perjalanan Rasmi</span>
              </div>
              <button type="button" class="px-md py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low hover:text-light-on-surface font-label text-label-sm shrink-0">
                <span data-design-text-token="label-sm">Preview</span>
              </button>
            </div>
          </div>
        </section>

      </div>
    </main>

  </div>


</body></html>

<!-- Ask UUM — Desktop Welcome -->
<!DOCTYPE html><html lang="en"><head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Ask UUM — Desktop Welcome</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <script id="tailwind-config">/** @type {import('tailwindcss').Config} */
globalThis.tailwind = globalThis.tailwind || {};
globalThis.tailwind.config = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        'light-primary': '#1B3B6F',
        'light-on-primary': '#FFFFFF',
        'light-primary-container': '#EFF4FB',
        'light-on-primary-container': '#1B3B6F',
        'light-surface': '#F8FAFC',
        'light-surface-container-low': '#F1F5F9',
        'light-surface-container': '#FFFFFF',
        'light-on-surface': '#18181B',
        'light-on-surface-variant': '#52525B',
        'light-outline': '#71717A',
        'light-outline-variant': '#E2E8F0',
        'light-outline-strong': '#CBD5E1',
        'light-success': '#15803D',
        'light-on-success': '#FFFFFF',
        'light-success-container': '#DCFCE7',
        'light-on-success-container': '#15803D',
        'light-warning': '#B45309',
        'light-on-warning': '#FFFFFF',
        'light-warning-container': '#FEF3C7',
        'light-on-warning-container': '#B45309',
        'dark-primary': '#5B85B8',
        'dark-on-primary': '#121316',
        'dark-primary-container': '#1E293B',
        'dark-on-primary-container': '#E2E8F0',
        'dark-surface': '#181A1F',
        'dark-surface-container-low': '#121316',
        'dark-surface-container': '#20232A',
        'dark-on-surface': '#F4F4F5',
        'dark-on-surface-variant': '#A1A1AA',
        'dark-outline': '#71717A',
        'dark-outline-variant': '#2C303A',
        'dark-outline-strong': '#3F4451',
        'dark-success': '#4ADE80',
        'dark-on-success': '#121316',
        'dark-success-container': '#14532D',
        'dark-on-success-container': '#DCFCE7',
        'dark-warning': '#FBBF24',
        'dark-on-warning': '#121316',
        'dark-warning-container': '#451A03',
        'dark-on-warning-container': '#FEF3C7',
      },
      borderRadius: {
        'sm': '4px',
        'md': '6px',
        'DEFAULT': '8px',
        'lg': '12px',
        'full': '9999px',
      },
      spacing: {
        'xs': '4px',
        'sm': '8px',
        'md': '12px',
        'lg': '16px',
        'xl': '24px',
        '2xl': '32px',
        '3xl': '48px',
      },
      fontFamily: {
        'headline': ['"Geist"', 'sans-serif'],
        'title': ['"Geist"', 'sans-serif'],
        'body': ['"Geist"', 'sans-serif'],
        'label': ['"Geist"', 'sans-serif'],
        'mono': ['"Geist Mono"', 'monospace'],
      },
      fontSize: {
        'headline-lg': ['32px', { lineHeight: '38px', letterSpacing: '-0.64px', fontWeight: '600' }],
        'headline-lg-mobile': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-md': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-sm': ['17px', { lineHeight: '24px', letterSpacing: '-0.3px', fontWeight: '600' }],
        'title-md': ['15px', { lineHeight: '22px', letterSpacing: '-0.15px', fontWeight: '600' }],
        'body-md': ['15px', { lineHeight: '24px', letterSpacing: '0px', fontWeight: '400' }],
        'body-sm': ['13px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '400' }],
        'label-lg': ['14px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '500' }],
        'label-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'label-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
      },
      transitionDuration: {
        'state-change': '120ms',
        'pane-transition': '220ms',
      },
      transitionDelay: {
        'state-change': '0ms',
        'pane-transition': '0ms',
      },
      transitionTimingFunction: {
        'state-change': 'ease-out',
        'pane-transition': 'cubic-bezier(0.2, 0, 0, 1)',
      },
    },
  },
};
if (typeof module !== 'undefined') module.exports = globalThis.tailwind.config;
</script>
  <link href="https://fonts.googleapis.com/css2?family=Geist+Mono:wght@400;500;600&amp;family=Geist:wght@400;500;600;700&amp;display=swap" rel="stylesheet">
</head>
<body class="bg-light-surface text-light-on-surface font-body antialiased">
  <div class="min-h-[1024px] grid grid-cols-1 lg:grid-cols-[248px_1fr]" data-stitch-vh="min-h-[1024px]===min-h-screen">

    <!-- LEFT NAVIGATION RAIL (248px, Ask UUM active, minimalist) -->
    <aside class="bg-light-surface-container-low/60 border-r border-light-outline-variant flex flex-col justify-between min-h-[1024px]" data-stitch-vh="min-h-[1024px]===min-h-screen">
      <div class="flex flex-col gap-xl p-lg">
        <!-- Brand Block -->
        <div class="flex items-center justify-between gap-sm">
          <div class="flex flex-col">
            <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface">UUM Guide &amp; Forms</span>
            <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant">Universiti Utara Malaysia</span>
          </div>
          <button type="button" aria-label="Collapse sidebar" class="inline-flex items-center justify-center w-8 h-8 rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface">
            <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <rect width="18" height="18" x="3" y="3" rx="2"></rect><path d="M9 3v18"></path>
            </svg>
          </button>
        </div>

        <!-- Primary Action: New Question -->
        <button type="button" class="w-full inline-flex items-center justify-center gap-sm min-h-9 px-md py-sm rounded-lg bg-light-primary text-light-on-primary font-label text-label-md hover:opacity-95">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 5v14M5 12h14"></path>
          </svg>
          <span data-design-text-token="label-md">New Question</span>
        </button>

        <!-- Workspace Navigation -->
        <nav aria-label="Workspace views" class="flex flex-col gap-xs">
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md bg-light-primary-container text-light-on-primary-container">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Ask UUM</span>
            </span>
          </a>
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"></path><polyline points="14 2 14 8 20 8"></polyline>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Documents &amp; Forms</span>
            </span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">142</span>
          </a>
          <a href="#" class="flex items-center justify-between px-md py-sm rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface">
            <span class="flex items-center gap-sm">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"></path>
              </svg>
              <span data-design-text-token="label-md" class="font-label text-label-md">Saved</span>
            </span>
            <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">4</span>
          </a>
        </nav>

        <!-- Recents Thread List -->
        <div class="flex flex-col gap-sm pt-md border-t border-light-outline-variant">
          <div class="flex items-center justify-between px-xs">
            <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant">Recents</span>
            <button type="button" class="font-label text-label-sm text-light-on-surface-variant hover:text-light-on-surface">
              <span data-design-text-token="label-sm">Clear</span>
            </button>
          </div>
          <div class="flex flex-col gap-xs">
            <a href="#" class="px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface truncate">
              <span data-design-text-token="body-sm" class="font-body text-body-sm">UUM internal research grant</span>
            </a>
            <a href="#" class="px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container hover:text-light-on-surface truncate">
              <span data-design-text-token="body-sm" class="font-body text-body-sm">Syarat cuti belajar staf akademik</span>
            </a>
          </div>
        </div>
      </div>

      <!-- Sticky Bottom Footer -->
      <div class="p-lg border-t border-light-outline-variant flex flex-col gap-sm">
        <div class="flex items-center gap-xs">
          <span class="w-1.5 h-1.5 rounded-full bg-light-success" aria-hidden="true"></span>
          <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">142 docs indexed</span>
        </div>
        <div class="grid grid-cols-2 p-xs rounded-md bg-light-surface-container gap-xs">
          <button type="button" class="px-sm py-xs rounded bg-light-primary-container text-light-on-primary-container font-label text-label-sm text-center">
            <span data-design-text-token="label-sm">Light</span>
          </button>
          <button type="button" class="px-sm py-xs rounded text-light-on-surface-variant hover:text-light-on-surface font-label text-label-sm text-center">
            <span data-design-text-token="label-sm">Dark</span>
          </button>
        </div>
      </div>
    </aside>

    <!-- CENTER WORKSPACE: ASK UUM WELCOME STATE -->
    <main class="bg-light-surface flex flex-col justify-between min-h-[1024px]" data-stitch-vh="min-h-[1024px]===min-h-screen">
      <!-- Sticky 48px Header Bar -->
      <header class="h-12 px-xl bg-light-surface border-b border-light-outline-variant flex items-center justify-between gap-md sticky top-0 z-10">
        <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface">Ask UUM</span>
        <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-on-surface-variant">EN / BM Index</span>
      </header>

      <!-- Asymmetric Left-Aligned Editorial Hero + Clean 2-Column Starter List -->
      <div class="flex-1 px-2xl py-2xl max-w-3xl w-full mx-auto flex flex-col justify-center gap-2xl">
        <div class="flex flex-col gap-md">
          <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-primary">Universiti Utara Malaysia</span>
          <h1 data-design-text-token="headline-lg" class="font-headline text-headline-lg text-light-on-surface text-balance">
            Find UUM procedures, circulars, and official forms
          </h1>
          <p data-design-text-token="body-md" class="font-body text-body-md text-light-on-surface-variant max-w-prose text-pretty">
            Ask in English or Bahasa Melayu for cited answers and fillable .docx forms across 142 official documents.
          </p>
        </div>

        <!-- Asymmetric 2-Column Hairline Starter List -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-x-xl gap-y-sm items-start">
          <div class="flex flex-col divide-y divide-light-outline-variant border-t border-light-outline-variant">
            <button type="button" class="py-md text-left flex items-start justify-between gap-md hover:opacity-80">
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface">How do I apply for the UUM internal research grant?</span>
              <span data-design-text-token="mono-sm" class="font-mono text-mono-sm px-sm py-0.5 rounded bg-light-primary-container text-light-on-primary-container shrink-0">RMC</span>
            </button>
            <button type="button" class="py-md text-left flex items-start justify-between gap-md hover:opacity-80">
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface">Apakah dokumen wajib bagi tuntutan perjalanan luar negara?</span>
              <span data-design-text-token="mono-sm" class="font-mono text-mono-sm px-sm py-0.5 rounded bg-light-primary-container text-light-on-primary-container shrink-0">Bendahari</span>
            </button>
          </div>

          <div class="flex flex-col divide-y divide-light-outline-variant border-t border-light-outline-variant md:mt-lg">
            <button type="button" class="py-md text-left flex items-start justify-between gap-md hover:opacity-80">
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface">What is the COB undergraduate minor declaration deadline?</span>
              <span data-design-text-token="mono-sm" class="font-mono text-mono-sm px-sm py-0.5 rounded bg-light-primary-container text-light-on-primary-container shrink-0">COB</span>
            </button>
            <button type="button" class="py-md text-left flex items-start justify-between gap-md hover:opacity-80">
              <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface">Syarat permohonan pertukaran program pengajian prasiswazah</span>
              <span data-design-text-token="mono-sm" class="font-mono text-mono-sm px-sm py-0.5 rounded bg-light-primary-container text-light-on-primary-container shrink-0">HEA</span>
            </button>
          </div>
        </div>
      </div>

      <!-- Bottom Floating Composer Dock -->
      <div class="px-2xl pb-xl pt-sm w-full max-w-3xl mx-auto">
        <div class="rounded-lg bg-light-surface-container border border-light-outline-variant p-md flex flex-col gap-sm">
          <textarea rows="1" placeholder="Ask a procedural question in English or Bahasa Melayu..." class="w-full resize-none border-0 bg-transparent p-xs text-light-on-surface placeholder:text-light-outline font-body text-body-md focus:ring-0 focus:outline-none"></textarea>
          <div class="flex items-center justify-between gap-sm pt-xs">
            <div class="flex items-center gap-sm">
              <button type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low font-label text-label-sm">
                <span data-design-text-token="label-sm">All UUM</span>
                <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="m6 9 6 6 6-6"></path>
                </svg>
              </button>
              <button type="button" class="inline-flex items-center gap-xs px-sm py-xs rounded-md text-light-on-surface-variant hover:bg-light-surface-container-low font-label text-label-sm">
                <span class="w-1.5 h-1.5 rounded-full bg-light-success" aria-hidden="true"></span>
                <span data-design-text-token="label-sm">Active Docs</span>
              </button>
            </div>
            <button type="button" aria-label="Ask UUM" class="inline-flex items-center justify-center w-8 h-8 rounded-md bg-light-primary text-light-on-primary hover:opacity-95">
              <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M5 12h14M12 5l7 7-7 7"></path>
              </svg>
            </button>
          </div>
        </div>
      </div>
    </main>

  </div>


</body></html>

<!-- Sign In — UUM Guide & Forms -->
<!DOCTYPE html><html lang="en"><head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Sign In — UUM Guide &amp; Forms</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <script id="tailwind-config">/** @type {import('tailwindcss').Config} */
globalThis.tailwind = globalThis.tailwind || {};
globalThis.tailwind.config = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        'light-primary': '#1B3B6F',
        'light-on-primary': '#FFFFFF',
        'light-primary-container': '#EFF4FB',
        'light-on-primary-container': '#1B3B6F',
        'light-surface': '#F8FAFC',
        'light-surface-container-low': '#F1F5F9',
        'light-surface-container': '#FFFFFF',
        'light-on-surface': '#18181B',
        'light-on-surface-variant': '#52525B',
        'light-outline': '#71717A',
        'light-outline-variant': '#E2E8F0',
        'light-outline-strong': '#CBD5E1',
        'light-success': '#15803D',
        'light-on-success': '#FFFFFF',
        'light-success-container': '#DCFCE7',
        'light-on-success-container': '#15803D',
        'light-warning': '#B45309',
        'light-on-warning': '#FFFFFF',
        'light-warning-container': '#FEF3C7',
        'light-on-warning-container': '#B45309',
        'dark-primary': '#5B85B8',
        'dark-on-primary': '#121316',
        'dark-primary-container': '#1E293B',
        'dark-on-primary-container': '#E2E8F0',
        'dark-surface': '#181A1F',
        'dark-surface-container-low': '#121316',
        'dark-surface-container': '#20232A',
        'dark-on-surface': '#F4F4F5',
        'dark-on-surface-variant': '#A1A1AA',
        'dark-outline': '#71717A',
        'dark-outline-variant': '#2C303A',
        'dark-outline-strong': '#3F4451',
        'dark-success': '#4ADE80',
        'dark-on-success': '#121316',
        'dark-success-container': '#14532D',
        'dark-on-success-container': '#DCFCE7',
        'dark-warning': '#FBBF24',
        'dark-on-warning': '#121316',
        'dark-warning-container': '#451A03',
        'dark-on-warning-container': '#FEF3C7',
      },
      borderRadius: {
        'sm': '4px',
        'md': '6px',
        'DEFAULT': '8px',
        'lg': '12px',
        'full': '9999px',
      },
      spacing: {
        'xs': '4px',
        'sm': '8px',
        'md': '12px',
        'lg': '16px',
        'xl': '24px',
        '2xl': '32px',
        '3xl': '48px',
      },
      fontFamily: {
        'headline': ['"Geist"', 'sans-serif'],
        'title': ['"Geist"', 'sans-serif'],
        'body': ['"Geist"', 'sans-serif'],
        'label': ['"Geist"', 'sans-serif'],
        'mono': ['"Geist Mono"', 'monospace'],
      },
      fontSize: {
        'headline-lg': ['32px', { lineHeight: '38px', letterSpacing: '-0.64px', fontWeight: '600' }],
        'headline-lg-mobile': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-md': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-sm': ['17px', { lineHeight: '24px', letterSpacing: '-0.3px', fontWeight: '600' }],
        'title-md': ['15px', { lineHeight: '22px', letterSpacing: '-0.15px', fontWeight: '600' }],
        'body-md': ['15px', { lineHeight: '24px', letterSpacing: '0px', fontWeight: '400' }],
        'body-sm': ['13px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '400' }],
        'label-lg': ['14px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '500' }],
        'label-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'label-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
      },
      transitionDuration: {
        'state-change': '120ms',
        'pane-transition': '220ms',
      },
      transitionDelay: {
        'state-change': '0ms',
        'pane-transition': '0ms',
      },
      transitionTimingFunction: {
        'state-change': 'ease-out',
        'pane-transition': 'cubic-bezier(0.2, 0, 0, 1)',
      },
    },
  },
};
if (typeof module !== 'undefined') module.exports = globalThis.tailwind.config;
</script>
  <link href="https://fonts.googleapis.com/css2?family=Geist+Mono:wght@400;500;600&amp;family=Geist:wght@400;500;600;700&amp;display=swap" rel="stylesheet">
</head>
<body class="bg-light-surface text-light-on-surface font-body antialiased">
  <div class="min-h-[1024px] flex flex-col justify-between bg-light-surface" data-stitch-vh="min-h-[1024px]===min-h-screen">

    <!-- Minimal Top Header -->
    <header class="h-12 px-xl border-b border-light-outline-variant bg-light-surface flex items-center justify-between gap-md">
      <div class="flex items-center gap-sm">
        <span class="inline-flex items-center justify-center w-6 h-6 rounded-md bg-light-primary text-light-on-primary">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"></path>
          </svg>
        </span>
        <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface">UUM Guide &amp; Forms</span>
        <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant">Universiti Utara Malaysia</span>
      </div>
      <div class="flex items-center gap-xs p-xs rounded-md bg-light-surface-container-low">
        <button type="button" data-lang-btn="en" class="px-sm py-0.5 rounded bg-light-surface-container text-light-on-surface font-mono text-mono-sm">
          <span data-design-text-token="mono-sm">EN</span>
        </button>
        <button type="button" data-lang-btn="bm" class="px-sm py-0.5 rounded text-light-on-surface-variant hover:text-light-on-surface font-mono text-mono-sm">
          <span data-design-text-token="mono-sm">BM</span>
        </button>
      </div>
    </header>

    <!-- Centered Auth Container -->
    <main class="flex-1 flex items-center justify-center px-xl py-2xl">
      <div class="w-full max-w-[420px] flex flex-col gap-xl">

        <!-- Editorial Header -->
        <div class="flex flex-col gap-sm">
          <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-primary">UUM Portal Access</span>
          <h1 data-design-text-token="headline-md" class="font-headline text-headline-md text-light-on-surface text-balance">
            Sign in to your workspace
          </h1>
          <p data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant text-pretty">
            Access verified university circulars, saved citations, and official .docx form drafts.
          </p>
        </div>

        <!-- Clean Hairline Form Card -->
        <form id="login-form" class="bg-light-surface-container border border-light-outline-variant rounded-lg p-xl flex flex-col gap-lg" novalidate>
          <!-- Email / Staff or Matric ID -->
          <label data-component-id="input-field-text" data-component-type="input-field" data-component-variant="text" class="flex flex-col gap-xs">
            <span data-design-text-token="label-md" class="font-label text-label-md text-light-on-surface">UUM Email or Staff / Matric No.</span>
            <input type="text" name="identifier" autocomplete="username" placeholder="ahmad.faiz@uum.edu.my or No.Per. 4821" class="w-full min-h-[40px] px-md py-sm rounded bg-light-surface-container border border-light-outline-strong text-light-on-surface placeholder:text-light-outline font-body text-body-sm focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none">
          </label>

          <!-- Password with Reveal -->
          <div class="flex flex-col gap-xs">
            <div class="flex items-center justify-between gap-sm">
              <label for="login-password" data-design-text-token="label-md" class="font-label text-label-md text-light-on-surface">Password</label>
              <a href="#" data-design-text-token="label-sm" class="font-label text-label-sm text-light-primary hover:underline">Forgot password?</a>
            </div>
            <div class="relative flex items-center">
              <input id="login-password" type="password" name="password" autocomplete="current-password" placeholder="Enter your password" class="w-full min-h-[40px] pl-md pr-2xl py-sm rounded bg-light-surface-container border border-light-outline-strong text-light-on-surface placeholder:text-light-outline font-body text-body-sm focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none">
              <button type="button" id="toggle-login-password" aria-label="Show password" class="absolute right-sm inline-flex items-center justify-center w-8 h-8 rounded text-light-on-surface-variant hover:text-light-on-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary">
                <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"></path><circle cx="12" cy="12" r="3"></circle>
                </svg>
              </button>
            </div>
          </div>

          <!-- Keep Signed In -->
          <label class="flex items-center gap-sm cursor-pointer">
            <input type="checkbox" class="w-4 h-4 rounded-sm border-light-outline-strong text-light-primary focus:ring-light-primary/20">
            <span data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant">Keep me signed in on this device</span>
          </label>

          <!-- Primary Submit -->
          <button data-component-id="button-primary" data-component-type="button" data-component-variant="primary" type="submit" class="w-full inline-flex items-center justify-center gap-sm min-h-[40px] px-lg py-sm rounded bg-light-primary text-light-on-primary font-label text-label-lg hover:opacity-95 active:-translate-y-px focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary focus-visible:ring-offset-2 transition-transform duration-state-change ease-state-change">
            <span data-design-text-token="label-lg">Sign In</span>
          </button>

          <!-- Hairline Divider -->
          <div class="flex items-center gap-md">
            <div class="flex-1 border-t border-light-outline-variant"></div>
            <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant">or</span>
            <div class="flex-1 border-t border-light-outline-variant"></div>
          </div>

          <!-- Institutional SSO -->
          <button data-component-id="button-secondary" data-component-type="button" data-component-variant="secondary" type="button" class="w-full inline-flex items-center justify-center gap-sm min-h-[40px] px-lg py-sm rounded bg-light-surface-container text-light-on-surface border border-light-outline-strong font-label text-label-md hover:bg-light-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary transition-colors duration-state-change ease-state-change">
            <svg class="w-4 h-4 text-light-primary" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path>
            </svg>
            <span data-design-text-token="label-md">Continue with UUM Single Sign-On</span>
          </button>
        </form>

        <!-- Switch to Register -->
        <p class="text-center font-body text-body-sm text-light-on-surface-variant">
          <span data-design-text-token="body-sm">New to UUM Guide &amp; Forms?</span>
          <a href="../auth-register-desktop/AuthRegisterDesktop.html" data-design-text-token="label-md" class="font-label text-label-md text-light-primary hover:underline ml-xs">Create an account</a>
        </p>

      </div>
    </main>

    <!-- Minimal Footer -->
    <footer class="px-xl py-lg border-t border-light-outline-variant flex items-center justify-between gap-md">
      <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">142 official documents indexed</span>
      <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant">Sintok, Kedah · Universiti Utara Malaysia</span>
    </footer>

  </div>

  <script>
    (function () {
      var toggleBtn = document.getElementById('toggle-login-password');
      var passwordInput = document.getElementById('login-password');
      if (toggleBtn && passwordInput) {
        toggleBtn.addEventListener('click', function () {
          var isPassword = passwordInput.type === 'password';
          passwordInput.type = isPassword ? 'text' : 'password';
          toggleBtn.setAttribute('aria-label', isPassword ? 'Hide password' : 'Show password');
        });
      }
    })();
  </script>


</body></html>

<!-- Register — UUM Guide & Forms -->
<!DOCTYPE html><html lang="en"><head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Register — UUM Guide &amp; Forms</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <script id="tailwind-config">/** @type {import('tailwindcss').Config} */
globalThis.tailwind = globalThis.tailwind || {};
globalThis.tailwind.config = {
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        'light-primary': '#1B3B6F',
        'light-on-primary': '#FFFFFF',
        'light-primary-container': '#EFF4FB',
        'light-on-primary-container': '#1B3B6F',
        'light-surface': '#F8FAFC',
        'light-surface-container-low': '#F1F5F9',
        'light-surface-container': '#FFFFFF',
        'light-on-surface': '#18181B',
        'light-on-surface-variant': '#52525B',
        'light-outline': '#71717A',
        'light-outline-variant': '#E2E8F0',
        'light-outline-strong': '#CBD5E1',
        'light-success': '#15803D',
        'light-on-success': '#FFFFFF',
        'light-success-container': '#DCFCE7',
        'light-on-success-container': '#15803D',
        'light-warning': '#B45309',
        'light-on-warning': '#FFFFFF',
        'light-warning-container': '#FEF3C7',
        'light-on-warning-container': '#B45309',
        'dark-primary': '#5B85B8',
        'dark-on-primary': '#121316',
        'dark-primary-container': '#1E293B',
        'dark-on-primary-container': '#E2E8F0',
        'dark-surface': '#181A1F',
        'dark-surface-container-low': '#121316',
        'dark-surface-container': '#20232A',
        'dark-on-surface': '#F4F4F5',
        'dark-on-surface-variant': '#A1A1AA',
        'dark-outline': '#71717A',
        'dark-outline-variant': '#2C303A',
        'dark-outline-strong': '#3F4451',
        'dark-success': '#4ADE80',
        'dark-on-success': '#121316',
        'dark-success-container': '#14532D',
        'dark-on-success-container': '#DCFCE7',
        'dark-warning': '#FBBF24',
        'dark-on-warning': '#121316',
        'dark-warning-container': '#451A03',
        'dark-on-warning-container': '#FEF3C7',
      },
      borderRadius: {
        'sm': '4px',
        'md': '6px',
        'DEFAULT': '8px',
        'lg': '12px',
        'full': '9999px',
      },
      spacing: {
        'xs': '4px',
        'sm': '8px',
        'md': '12px',
        'lg': '16px',
        'xl': '24px',
        '2xl': '32px',
        '3xl': '48px',
      },
      fontFamily: {
        'headline': ['"Geist"', 'sans-serif'],
        'title': ['"Geist"', 'sans-serif'],
        'body': ['"Geist"', 'sans-serif'],
        'label': ['"Geist"', 'sans-serif'],
        'mono': ['"Geist Mono"', 'monospace'],
      },
      fontSize: {
        'headline-lg': ['32px', { lineHeight: '38px', letterSpacing: '-0.64px', fontWeight: '600' }],
        'headline-lg-mobile': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-md': ['24px', { lineHeight: '30px', letterSpacing: '-0.48px', fontWeight: '600' }],
        'headline-sm': ['17px', { lineHeight: '24px', letterSpacing: '-0.3px', fontWeight: '600' }],
        'title-md': ['15px', { lineHeight: '22px', letterSpacing: '-0.15px', fontWeight: '600' }],
        'body-md': ['15px', { lineHeight: '24px', letterSpacing: '0px', fontWeight: '400' }],
        'body-sm': ['13px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '400' }],
        'label-lg': ['14px', { lineHeight: '20px', letterSpacing: '0px', fontWeight: '500' }],
        'label-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'label-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-md': ['13px', { lineHeight: '18px', letterSpacing: '0px', fontWeight: '500' }],
        'mono-sm': ['12px', { lineHeight: '16px', letterSpacing: '0px', fontWeight: '500' }],
      },
      transitionDuration: {
        'state-change': '120ms',
        'pane-transition': '220ms',
      },
      transitionDelay: {
        'state-change': '0ms',
        'pane-transition': '0ms',
      },
      transitionTimingFunction: {
        'state-change': 'ease-out',
        'pane-transition': 'cubic-bezier(0.2, 0, 0, 1)',
      },
    },
  },
};
if (typeof module !== 'undefined') module.exports = globalThis.tailwind.config;
</script>
  <link href="https://fonts.googleapis.com/css2?family=Geist+Mono:wght@400;500;600&amp;family=Geist:wght@400;500;600;700&amp;display=swap" rel="stylesheet">
</head>
<body class="bg-light-surface text-light-on-surface font-body antialiased">
  <div class="min-h-[1024px] flex flex-col justify-between bg-light-surface" data-stitch-vh="min-h-[1024px]===min-h-screen">

    <!-- Minimal Top Header -->
    <header class="h-12 px-xl border-b border-light-outline-variant bg-light-surface flex items-center justify-between gap-md">
      <div class="flex items-center gap-sm">
        <span class="inline-flex items-center justify-center w-6 h-6 rounded-md bg-light-primary text-light-on-primary">
          <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"></path>
          </svg>
        </span>
        <span data-design-text-token="title-md" class="font-title text-title-md text-light-on-surface">UUM Guide &amp; Forms</span>
        <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant">Universiti Utara Malaysia</span>
      </div>
      <div class="flex items-center gap-xs p-xs rounded-md bg-light-surface-container-low">
        <button type="button" class="px-sm py-0.5 rounded bg-light-surface-container text-light-on-surface font-mono text-mono-sm">
          <span data-design-text-token="mono-sm">EN</span>
        </button>
        <button type="button" class="px-sm py-0.5 rounded text-light-on-surface-variant hover:text-light-on-surface font-mono text-mono-sm">
          <span data-design-text-token="mono-sm">BM</span>
        </button>
      </div>
    </header>

    <!-- Centered Registration Container -->
    <main class="flex-1 flex items-center justify-center px-xl py-2xl">
      <div class="w-full max-w-[460px] flex flex-col gap-xl">

        <!-- Editorial Header -->
        <div class="flex flex-col gap-sm">
          <span data-design-text-token="mono-sm" class="font-mono text-mono-sm text-light-primary">New UUM Account</span>
          <h1 data-design-text-token="headline-md" class="font-headline text-headline-md text-light-on-surface text-balance">
            Create your account
          </h1>
          <p data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant text-pretty">
            Register with your Universiti Utara Malaysia email to save citations and pre-fill official .docx forms.
          </p>
        </div>

        <!-- Clean Hairline Registration Card -->
        <form id="register-form" class="bg-light-surface-container border border-light-outline-variant rounded-lg p-xl flex flex-col gap-lg" novalidate>
          <!-- Full Name -->
          <label data-component-id="input-field-text" data-component-type="input-field" data-component-variant="text" class="flex flex-col gap-xs">
            <span data-design-text-token="label-md" class="font-label text-label-md text-light-on-surface">Full Name</span>
            <input type="text" name="fullName" autocomplete="name" placeholder="Assoc. Prof. Dr. Ahmad Faiz bin Hassan" class="w-full min-h-[40px] px-md py-sm rounded bg-light-surface-container border border-light-outline-strong text-light-on-surface placeholder:text-light-outline font-body text-body-sm focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none">
          </label>

          <!-- Institutional Email -->
          <label data-component-id="input-field-text" data-component-type="input-field" data-component-variant="text" class="flex flex-col gap-xs">
            <span data-design-text-token="label-md" class="font-label text-label-md text-light-on-surface">UUM Institutional Email</span>
            <input type="email" name="email" autocomplete="email" placeholder="ahmad.faiz@uum.edu.my" class="w-full min-h-[40px] px-md py-sm rounded bg-light-surface-container border border-light-outline-strong text-light-on-surface placeholder:text-light-outline font-body text-body-sm focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none">
          </label>

          <!-- Role & Staff/Matric No. -->
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-md">
            <label class="flex flex-col gap-xs">
              <span data-design-text-token="label-md" class="font-label text-label-md text-light-on-surface">Role</span>
              <select name="role" class="w-full min-h-[40px] px-md py-sm rounded bg-light-surface-container border border-light-outline-strong text-light-on-surface font-body text-body-sm focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none">
                <option value="lecturer">Academic Staff</option>
                <option value="student">Student</option>
                <option value="admin">Admin / PTJ Staff</option>
              </select>
            </label>

            <label class="flex flex-col gap-xs">
              <span data-design-text-token="label-md" class="font-label text-label-md text-light-on-surface">Staff / Matric No.</span>
              <input type="text" name="staffId" placeholder="No.Per. 4821" class="w-full min-h-[40px] px-md py-sm rounded bg-light-surface-container border border-light-outline-strong text-light-on-surface placeholder:text-light-outline font-mono text-mono-md focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none">
            </label>
          </div>

          <!-- College / PTJ -->
          <label class="flex flex-col gap-xs">
            <span data-design-text-token="label-md" class="font-label text-label-md text-light-on-surface">College or PTJ</span>
            <select name="ptj" class="w-full min-h-[40px] px-md py-sm rounded bg-light-surface-container border border-light-outline-strong text-light-on-surface font-body text-body-sm focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none">
              <option value="cas">UUM CAS — College of Arts &amp; Sciences</option>
              <option value="cob">UUM COB — College of Business</option>
              <option value="colgis">UUM COLGIS — College of Law, Government &amp; International Studies</option>
              <option value="rmc">RMC — Research Management Centre</option>
              <option value="bendahari">Jabatan Bendahari</option>
              <option value="hea">HEA — Academic Affairs Department</option>
            </select>
          </label>

          <!-- Password with Reveal -->
          <div class="flex flex-col gap-xs">
            <label for="register-password" data-design-text-token="label-md" class="font-label text-label-md text-light-on-surface">Password</label>
            <div class="relative flex items-center">
              <input id="register-password" type="password" name="password" autocomplete="new-password" placeholder="Create a password" aria-describedby="register-password-hint" class="w-full min-h-[40px] pl-md pr-2xl py-sm rounded bg-light-surface-container border border-light-outline-strong text-light-on-surface placeholder:text-light-outline font-body text-body-sm focus:border-light-primary focus:ring-2 focus:ring-light-primary/20 focus:outline-none">
              <button type="button" id="toggle-register-password" aria-label="Show password" class="absolute right-sm inline-flex items-center justify-center w-8 h-8 rounded text-light-on-surface-variant hover:text-light-on-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary">
                <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"></path><circle cx="12" cy="12" r="3"></circle>
                </svg>
              </button>
            </div>
            <span id="register-password-hint" data-design-text-token="body-sm" class="font-body text-body-sm text-light-on-surface-variant">Minimum 8 characters with letters and numbers</span>
          </div>

          <!-- Primary Submit -->
          <button data-component-id="button-primary" data-component-type="button" data-component-variant="primary" type="submit" class="w-full inline-flex items-center justify-center gap-sm min-h-[40px] px-lg py-sm rounded bg-light-primary text-light-on-primary font-label text-label-lg hover:opacity-95 active:-translate-y-px focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-light-primary focus-visible:ring-offset-2 transition-transform duration-state-change ease-state-change">
            <span data-design-text-token="label-lg">Create Account</span>
          </button>
        </form>

        <!-- Switch to Sign In -->
        <p class="text-center font-body text-body-sm text-light-on-surface-variant">
          <span data-design-text-token="body-sm">Already have an account?</span>
          <a href="../auth-login-desktop/AuthLoginDesktop.html" data-design-text-token="label-md" class="font-label text-label-md text-light-primary hover:underline ml-xs">Sign in</a>
        </p>

      </div>
    </main>

    <!-- Minimal Footer -->
    <footer class="px-xl py-lg border-t border-light-outline-variant flex items-center justify-between gap-md">
      <span data-design-text-token="mono-sm" class="font-mono text-mono-sm tabular-nums text-light-on-surface-variant">142 official documents indexed</span>
      <span data-design-text-token="label-sm" class="font-label text-label-sm text-light-on-surface-variant">Sintok, Kedah · Universiti Utara Malaysia</span>
    </footer>

  </div>

  <script>
    (function () {
      var toggleBtn = document.getElementById('toggle-register-password');
      var passwordInput = document.getElementById('register-password');
      if (toggleBtn && passwordInput) {
        toggleBtn.addEventListener('click', function () {
          var isPassword = passwordInput.type === 'password';
          passwordInput.type = isPassword ? 'text' : 'password';
          toggleBtn.setAttribute('aria-label', isPassword ? 'Hide password' : 'Show password');
        });
      }
    })();
  </script>


</body></html>