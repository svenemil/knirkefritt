<script>
  import Ikon from './Ikon.svelte';
  import Belegg from './Belegg.svelte';
  import { klokke, gaaStatus, gaaTekst, trangTittel, erKortTogMelding, minutterTil } from './api.js';

  let { a, kompakt = false, ofte = false, transport = 'rail', gangtid = 0, naa = new Date(), merke = null } = $props();

  const MERKE = { knirkefritt: 'Knirkefritt', halvknirk: 'Halvknirk', skynd: 'Skynd deg' };
  const merkeTekst = $derived(merke === 'staaplass' ? trangTittel(a) : MERKE[merke]);
  let visKort = $state(false);
  let apen = $state(false); // kompakt rad som er trykket opp
  const kortForklaring = $derived(a.meldinger.find(erKortTogMelding)?.tekst);
  const kort = $derived(a.kort_tog && !a.innstilt ? (a.vogner ? `${a.vogner} vogner` : 'kort tog') : null);

  const IKON = { knirkefritt: 'ok', knirk: 'knirk', innstilt: 'innstilt' };
  const ikon = $derived(a.buss_for_tog && !a.innstilt ? 'buss' : IKON[a.status]);
  // Buss for tog: de to første delene av reisen, og hvor mange bytter som kommer etter
  const viste = $derived(a.deler?.slice(0, 2) ?? []);
  const resten = $derived((a.deler?.length ?? 0) - 2);
  const forsinket = $derived(a.forsinkelse_min > 0 && !a.innstilt);
  const tekst = $derived(
    a.grunner.length ? a.grunner.join(' · ') : a.forsinkelse_min > 0 ? `+${a.forsinkelse_min} min` : 'I rute',
  );
  // Tog: «R13». Andre: «4 Vestli via Majorstuen», siden flere linjer deler spor.
  const linje = $derived(transport === 'rail' || !a.retning ? a.linje : `${a.linje ?? ''} ${a.retning}`.trim());
  // Kompakt: tiden sier «13:14 → 13:47», ikonet sier om noe er galt, og en ekte årsak står etter ikonet.
  // Forsinkelsen synes allerede på den gule avgangstiden, så bare ekte årsaker (f.eks. «Signalfeil») får plass.
  const kompaktGrunn = $derived(
    a.innstilt ? 'Innstilt' : a.grunner.filter((g) => !/^\+\d+ min/.test(g) && g !== 'Buss for tog').join(' · '),
  );
  const gaa = $derived(gangtid && !a.innstilt ? gaaStatus(a, naa) : null);
  // «Spor 2 · R13». Ankomsttiden står ved avgangstiden.
  const detaljer = $derived([a.spor && `Spor ${a.spor}`, linje].filter(Boolean).join(' · '));
  // Stort kort: hva som er galt, under gå-teksten. Ingenting når toget går som det skal.
  const storGrunn = $derived(
    a.innstilt
      ? ['Innstilt', a.meldinger[0]?.tittel].filter(Boolean).join(' · ')
      : a.grunner.filter((g) => !/^\+\d+ min$/.test(g) && g !== 'Buss for tog').join(' · '), // «+6 min» står ved tiden, «Buss for tog» i merket
  );
  // «+6 min» synes allerede på den overstrøkne tiden
  const merAvvik = $derived(a.grunner.filter((g) => !/^\+\d+ min$/.test(g) && g !== 'Buss for tog').join(' · '));
  const BELEGG = { mye_plass: 'mye plass', faa_seter: 'få seter', staaplass: 'ståplass', fullt: 'fullt' };
  const beleggNavn = $derived(!a.innstilt && BELEGG[a.belegg]);
  const andreMeldinger = $derived(a.meldinger.filter((m) => !erKortTogMelding(m) && !a.grunner.includes(m.tittel)));
  /** «om 36 min», «om 1 t 12 min», «nå». Ingenting mer enn 12 timer frem (fanen Fremover). */
  function omTekst(iso) {
    const m = Math.max(0, minutterTil(iso, naa));
    if (m > 720) return null;
    if (m === 0) return 'nå';
    return m < 60 ? `om ${m} min` : `om ${Math.floor(m / 60)} t${m % 60 ? ` ${m % 60} min` : ''}`;
  }
</script>

{#snippet reisedeler()}
  <!-- 🚌 22:54 Sande (buss) → Drammen 23:25 / 🚆 R13 23:35 Drammen spor 3 → Oslo S 23:58 -->
  {#each viste as d, i (i)}
    <p class="del">
      <span class="del-ikon"><Ikon navn={d.buss ? 'buss' : 'tog'} str={15} /></span>
      <span>{d.linje ? `${d.linje} ` : ''}{klokke(d.avgang)} {d.fra}{d.spor ? ` spor ${d.spor}` : ''} → {d.til} {klokke(d.ankomst)}</span>
    </p>
  {/each}
  {#if resten > 0}
    <p class="del">… {resten} bytte{resten > 1 ? 'r' : ''} til · fremme {a.deler.at(-1).til} {klokke(a.forventet_ankomst)}</p>
  {/if}
{/snippet}
{#snippet mer(forste, reise = false)}
  <!-- Utvidet rad: («13:00 → 13:05»), «Gå 12:41 · om 3 min», «Spor 2 · … · avgang om 9 min · mye plass», avvik -->
  <div class="mer">
    {#if reise && !a.innstilt}
      <p class="reise">{klokke(a.forventet_avgang)}{'\u00a0→\u00a0'}{klokke(a.forventet_ankomst)}</p>
    {/if}
    {#if gaa && gaa.type !== 'paa_vei'}<p class="gaa {gaa.type}">{gaaTekst(gaa)}</p>{/if}
    {#if a.buss_for_tog}{@render reisedeler()}{/if}
    <p>{[a.buss_for_tog ? '' : forste, !a.innstilt && omTekst(a.forventet_avgang) && `avgang ${omTekst(a.forventet_avgang)}`, beleggNavn].filter(Boolean).join(' · ')}</p>
    {#if merAvvik}<p class="avvik">{merAvvik}</p>{/if}
    {#each andreMeldinger as m (m.tittel)}<p class="avvik">{m.tittel}{#if m.tekst}<span class="tekst">{m.tekst}</span>{/if}</p>{/each}
    {#if kort}<p class="avvik">Kort tog{#if a.vogner}<span class="vogner">{` · ${a.vogner} vogner`}</span>{/if}{#if kortForklaring}<span class="tekst">{kortForklaring}</span>{/if}</p>{/if}
  </div>
{/snippet}
{#if ofte}
  <li class="avgang ofte {a.status} {merke ? `m-${merke}` : ''}" class:apen>
    <button class="rad ofte-rad" onclick={() => (apen = !apen)} aria-expanded={apen}>
      <span class="tid">
        {#if forsinket}<span class="strek">{klokke(a.planlagt_avgang)}</span>{/if}
        <span class:strek={a.innstilt} class:sen={forsinket}>{klokke(forsinket ? a.forventet_avgang : a.planlagt_avgang)}</span>
      </span>
      <span class="linje">{linje}{#if kort}<span class="kort-tog etter">· kort tog</span>{/if}</span>
      <span class="status">
        <span class="ikon"><Ikon navn={ikon} str={16} /></span>
        {#if kompaktGrunn}<span class="grunn">{kompaktGrunn}</span>{/if}
      </span>
      {#if gaa}
        <span class="gaa-liten {gaa.type}">{gaa.type === 'rolig' ? `gå ${gaa.tid}` : gaa.type === 'paa_vei' ? (gaa.om > 0 ? `om ${gaa.om} min` : 'nå') : 'skynd deg'}</span>
      {/if}
    </button>
    {#if apen}
      {@render mer(a.spor ? `Spor ${a.spor}` : '', true)}
    {/if}
  </li>
{:else}
{#snippet tider()}
  <div class="tid">
    <!-- «13:14 → 13:47», med planlagt tid overstrøket over når toget er forsinket -->
    {#if forsinket}
      <span class="forsinkelse"><span class="planlagt strek">{klokke(a.planlagt_avgang)}</span>{#if !kompakt}<span class="pluss">+{a.forsinkelse_min} min</span>{/if}</span>
    {/if}
    <span class="tidsrad">
      <span class={forsinket ? 'forventet' : 'planlagt'} class:strek={a.innstilt}>{klokke(forsinket ? a.forventet_avgang : a.planlagt_avgang)}</span>
      {#if !a.innstilt}<span class="ankomst" class:sen={forsinket}>{'→\u00a0'}{klokke(a.forventet_ankomst)}</span>{/if}
    </span>
  </div>
{/snippet}
{#if kompakt}
  <li class="avgang kompakt {a.status}" class:apen>
    <button class="rad" onclick={() => (apen = !apen)} aria-expanded={apen}>
      {@render tider()}
      <span class="status">
        <span class="ikon"><Ikon navn={ikon} str={16} /></span>
        {#if kompaktGrunn}<span class="grunn" class:fast={a.innstilt}>{kompaktGrunn}</span>{/if}
        {#if kort}<span class="kort-tog">kort tog</span>{/if}
        {#if a.buss_for_tog && !a.innstilt}<span class="kort-tog">{'buss'}<span class="bytter">{a.bytter ? ` · ${a.bytter} bytte${a.bytter > 1 ? 'r' : ''}` : a.deler?.[0]?.linje ? ` ${a.deler[0].linje}` : ''}</span></span>{/if}
        {#if a.belegg}<span class="belegg-liten"><Belegg belegg={a.belegg} /></span>{/if}
        {#if gaa}
          <span class="gaa-liten {gaa.type}">{gaa.type === 'rolig' ? `gå ${gaa.tid}` : gaa.type === 'paa_vei' ? (gaa.om > 0 ? `går om ${gaa.om} min` : 'går nå') : 'skynd deg'}</span>
        {/if}
      </span>
    </button>
    {#if apen}
      {@render mer(detaljer)}
    {/if}
  </li>
{:else}
  <li class="avgang stor {a.status} {merke ? `m-${merke}` : ''}">
    <div class="topp">
      {@render tider()}
      <span class="ikon"><Ikon navn={ikon} str={18} /></span>
      {#if merkeTekst}<span class="merke">{merkeTekst}</span>{/if}
    </div>
    {#if gaa}
      <div class="gaa {gaa.type}" class:snart={(gaa.type === 'rolig' && gaa.om <= 5) || gaa.type === 'paa_vei'}>
        {merke === 'skynd' && gaa.type === 'skynd' ? `Gå ${gaa.tid} · om ${gaa.om} min` : gaaTekst(gaa)}
      </div>
    {/if}
    {#if storGrunn}<div class="avvik">{storGrunn}</div>{/if}
    {#if a.buss_for_tog}
      <!-- Delene av reisen sier hvor du bytter, så reisenavnet trengs ikke -->
      <div class="deler">{@render reisedeler()}</div>
    {:else}
      <div class="detaljer">
        {detaljer}
        {#if kort}· <button class="kort-tog" onclick={() => (visKort = !visKort)} aria-expanded={visKort}>{kort}</button>{/if}
        {#if a.belegg && !a.innstilt}· <Belegg belegg={a.belegg} />{/if}
      </div>
    {/if}
    {#if visKort && kortForklaring}<p class="forklaring">{kortForklaring}</p>{/if}
  </li>
{/if}
{/if}

<style>
  .avgang {
    display: flex;
    align-items: flex-start;
    gap: 16px;
    padding: 14px 0;
    border-bottom: 1px solid var(--linje);
  }
  .avgang:last-child {
    border-bottom: 0;
  }
  .kompakt {
    display: block;
    padding: 0;
  }
  .rad {
    display: flex;
    align-items: center;
    gap: 16px;
    width: 100%;
    padding: 10px 0;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
  }
  .rad .status {
    flex: 1;
  }
  .mer {
    padding: 0 0 10px; /* venstrejustert under tiden, som i de store kortene */
    color: var(--dempet);
    font-size: 14px;
    line-height: 1.4;
  }
  .mer p {
    margin: 0 0 2px;
  }
  .del {
    display: flex;
    align-items: flex-start;
    gap: 6px;
    margin: 0 0 2px;
    color: var(--dempet);
    font-size: 14px;
    line-height: 1.4;
    font-variant-numeric: tabular-nums;
  }
  .del-ikon {
    display: inline-flex;
    flex: none;
    padding-top: 2px;
  }
  .deler {
    margin-top: 4px;
  }
  .mer .reise {
    font-size: 15px;
    font-weight: 550;
    font-variant-numeric: tabular-nums;
  }
  .mer .gaa {
    margin: 0 0 2px;
    font-size: 15px;
  }
  .avvik {
    color: var(--warn);
  }
  .mer .tekst {
    display: block;
    color: var(--dempet);
  }
  .stor {
    display: block;
  }
  .topp {
    display: flex;
    align-items: flex-end;
    gap: 10px;
  }
  .forsinkelse {
    display: flex;
    align-items: baseline;
    gap: 8px;
  }
  .pluss {
    color: var(--warn);
    font-size: 15px;
    font-weight: 550;
  }
  .stor .tid {
    flex: none;
    min-width: 0;
  }
  .tidsrad {
    flex-wrap: nowrap;
  }
  .stor .ankomst {
    font-size: 17px;
  }
  .stor .ikon {
    padding-bottom: 4px;
  }
  .stor .merke {
    flex: none;
    align-self: center;
  }
  @media (max-width: 359px) {
    /* Smal skjerm: merket sier det samme som ikonet */
    .stor .ikon:has(+ .merke) {
      display: none;
    }
    .stor .ankomst {
      font-size: 15px;
    }
  }
  .stor .avvik {
    margin-top: 2px;
    font-size: 15px;
    font-weight: 550;
  }

  .tid {
    display: flex;
    flex-direction: column;
    min-width: 64px;
  }
  .planlagt {
    font-size: 22px;
    font-weight: 650;
    letter-spacing: -0.01em;
  }
  .kompakt .tid {
    min-width: 116px; /* «13:14 → 13:47», så ikonene står på linje også for innstilte */
  }
  .kompakt .planlagt {
    font-size: 17px;
    font-weight: 550;
  }
  .strek {
    text-decoration: line-through;
    text-decoration-thickness: 1.5px;
    color: var(--dempet);
    font-size: 17px;
  }
  .kompakt .strek {
    font-size: 15px;
  }
  .forventet {
    font-size: 22px;
    font-weight: 650;
    color: var(--warn);
  }
  .kompakt .forventet {
    font-size: 17px;
  }

  .info {
    flex: 1;
    min-width: 0;
    padding-top: 3px;
  }
  .kompakt .info {
    padding-top: 0;
  }
  .status {
    display: flex;
    align-items: center;
    gap: 6px;
    font-weight: 550;
  }
  .ikon {
    display: inline-flex;
    flex-shrink: 0;
  }
  .knirkefritt .ikon {
    color: var(--ok);
  }
  .knirk .ikon,
  .knirk .status {
    color: var(--warn);
  }
  .innstilt .ikon,
  .innstilt .status {
    color: var(--bad);
  }
  .detaljer {
    margin-top: 2px;
    color: var(--dempet);
    font-size: 14px;
  }
  .gaa {
    margin-top: 2px;
    font-size: 15px;
    font-weight: 550;
  }
  .gaa.snart {
    color: var(--aksent);
  }
  .gaa.skynd,
  .gaa.naa,
  .gaa-liten.skynd {
    color: var(--warn);
  }
  .ofte {
    display: block;
    padding: 0;
  }
  .ofte-rad {
    gap: 12px;
  }
  .ofte .tid {
    flex: none;
    min-width: 48px;
    font-size: 17px;
    font-weight: 600;
  }
  .ofte .tid .strek {
    font-size: 14px;
  }
  .ofte .tid .sen {
    color: var(--warn);
  }
  /* Linje og «kort tog» får plassen først; en lang avviksgrunn kuttes */
  .ofte .linje {
    flex: 0 1 auto;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .ofte .status {
    flex: 1 1 auto;
    min-width: 16px; /* ikonet står alltid */
    overflow: hidden;
    font-size: 14px;
  }
  @media (max-width: 359px) {
    .ofte-rad {
      gap: 8px;
    }
    .ofte .grunn {
      display: none; /* ⚠ og gul tid sier at noe er galt; årsaken står når du åpner raden */
    }
  }
  .ofte .grunn {
    min-width: 0;
  }
  .grunn {
    min-width: 2.5em;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .kompakt .status {
    min-width: 0;
  }
  .tidsrad {
    display: flex;
    align-items: baseline;
    gap: 6px;
    white-space: nowrap;
  }
  .ankomst {
    font-size: 15px;
    color: var(--dempet);
  }
  .ankomst.sen {
    color: var(--warn);
  }
  @media (max-width: 359px) {
    /* Smal skjerm: ⚠ og gul tid sier at noe er galt, årsaken får ikke plass (men «Innstilt» gjør) */
    .rad {
      gap: 10px;
    }
    .kompakt .status {
      gap: 4px;
    }
    .kompakt .grunn:not(.fast),
    .bytter {
      display: none; /* antall bytter står når du åpner raden */
    }
  }
  .kompakt .kort-tog,
  .gaa-liten {
    flex: none;
    white-space: nowrap;
  }
  .ofte .gaa-liten {
    margin-left: 0;
    min-width: 64px;
    text-align: right;
  }
  .ofte.m-knirkefritt .gaa-liten {
    color: var(--ok);
    font-weight: 600;
  }
  .ofte.m-halvknirk .gaa-liten {
    color: var(--warn);
    font-weight: 600;
  }
  .belegg-liten {
    display: inline-flex;
    margin-left: auto;
  }
  .belegg-liten + .gaa-liten {
    margin-left: 10px;
  }
  @media (max-width: 359px) {
    .belegg-liten + .gaa-liten {
      margin-left: 6px;
    }
  }
  .gaa-liten {
    margin-left: auto;
    color: var(--dempet);
    font-size: 14px;
    font-weight: 400;
  }
  /* Går straks og du er på vei: blå, som kanten til venstre */
  .gaa-liten.paa_vei {
    color: var(--aksent);
    font-weight: 550;
  }
  .merke {
    margin-left: auto;
    padding: 2px 8px;
    border-radius: 99px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    white-space: nowrap;
  }

  /* Merkede rader fyller hele bredden i kortet, med farget kant til venstre */
  .kort-tog {
    color: var(--warn);
    font-weight: 550;
  }
  button.kort-tog {
    padding: 0;
    border: 0;
    background: none;
    font: inherit;
    font-weight: 550;
    color: var(--warn);
    text-decoration: underline dotted;
    text-underline-offset: 3px;
    cursor: pointer;
  }
  .forklaring {
    flex-basis: 100%;
    margin: 6px 0 0;
    color: var(--dempet);
    font-size: 14px;
    line-height: 1.4;
  }
  .kort-tog.etter {
    margin-left: 0.3em;
  }
  .status .kort-tog {
    font-size: 14px;
  }
  .m-knirkefritt,
  .m-halvknirk,
  .m-skynd,
  .m-staaplass,
  .m-paa_vei,
  .avgang.stor.innstilt {
    margin: 0 -16px;
    padding-right: 16px;
    padding-left: 12px;
    border-left: 4px solid transparent;
  }
  .m-knirkefritt {
    border-left-color: var(--ok);
    background: var(--ok-bg);
  }
  .m-knirkefritt .merke {
    background: var(--ok);
    color: var(--bg);
  }
  .m-knirkefritt .gaa,
  .m-knirkefritt .gaa.snart {
    color: var(--ok);
  }
  /* Halvknirk: anbefalt, men kort tog. Samme farge som knirk, mykere merke. */
  .m-halvknirk {
    border-left-color: var(--warn);
    background: var(--warn-bg);
  }
  .m-halvknirk .merke {
    border: 1.5px solid var(--warn);
    color: var(--warn);
  }
  .m-halvknirk .gaa,
  .m-halvknirk .gaa.snart {
    color: var(--warn);
  }
  .m-skynd {
    border-left-color: var(--warn);
    background: var(--warn-bg);
  }
  .m-staaplass {
    border-left-color: var(--warn);
    background: var(--warn-bg);
  }
  .m-staaplass .merke,
  .m-skynd .merke {
    background: var(--warn);
    color: var(--bg);
  }
  .m-paa_vei {
    border-left-color: var(--aksent);
  }
  .avgang.stor.innstilt {
    opacity: 0.6;
  }
</style>
