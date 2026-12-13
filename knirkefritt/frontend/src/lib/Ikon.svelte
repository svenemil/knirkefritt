<script>
  /** Enkle strek-ikoner, 24×24. */
  let { navn, str = 20 } = $props();

  const stier = {
    ok: '<circle cx="12" cy="12" r="9"/><path d="m8 12.5 2.6 2.5L16 9.5"/>',
    knirk: '<path d="M12 4 21 19.5H3Z"/><path d="M12 10v4"/><path d="M12 17h.01"/>',
    innstilt: '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6M15 9l-6 6"/>',
    ned: '<path d="m7 10 5 5 5-5"/>',
    bytt: '<path d="M4 8h14M14 4l4 4-4 4"/><path d="M20 16H6M10 12l-4 4 4 4"/>',
    snu: '<path d="M8 4v16M4 8l4-4 4 4"/><path d="M16 20V4M20 16l-4 4-4-4"/>',
    sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    mane: '<path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5Z"/>',
    auto: '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 0 18Z" fill="currentColor"/>',
    historikk: '<path d="M3.5 12a8.5 8.5 0 1 0 2.5-6"/><path d="M3 4v4h4"/><path d="M12 8v4.5l3 2"/>',
    naa: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    fremover: '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/><path d="M10 15h5M13 13l2 2-2 2"/>',
    stat: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    innst: '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/>',
    hake: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    stjerne: '<path d="m12 3.5 2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9Z"/>',
    stjerne_fylt: '<path d="m12 3.5 2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9Z" fill="currentColor"/>',
    pluss: '<path d="M12 5v14M5 12h14"/>',
    buss: '<rect x="4" y="4" width="16" height="13" rx="2"/><path d="M4 11h16M7.5 20v-3M16.5 20v-3"/><path d="M8 14h.01M16 14h.01"/>',
    tog: '<rect x="6" y="3" width="12" height="14" rx="3"/><path d="M6 10h12M9 21l1.5-4M15 21l-1.5-4"/><path d="M9.5 13.5h.01M14.5 13.5h.01"/>',
    sky: '<path d="M7 18a5 5 0 1 1 .9-9.9A6 6 0 0 1 19 10a4 4 0 0 1-1 8Z"/><path d="m3 3 18 18"/>',
  };
</script>

<svg
  width={str}
  height={str}
  viewBox="0 0 24 24"
  fill="none"
  stroke="currentColor"
  stroke-width="1.9"
  stroke-linecap="round"
  stroke-linejoin="round"
  aria-hidden="true"
>
  {@html stier[navn]}
</svg>
