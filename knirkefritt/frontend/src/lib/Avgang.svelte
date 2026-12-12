<script>
  import Ikon from './Ikon.svelte';
  import Belegg from './Belegg.svelte';
  import { klokke, gaaStatus, gaaTekst, trangTittel, erKortTogMelding } from './api.js';

  let { a, kompakt = false, ofte = false, transport = 'rail', gangtid = 0, naa = new Date(), merke = null } = $props();

  const MERKE = { knirkefritt: 'Knirkefritt', halvknirk: 'Halvknirk', skynd: 'Skynd deg' };
  const merkeTekst = $derived(merke === 'staaplass' ? trangTittel(a) : MERKE[merke]);
  let visKort = $state(false);
  const kortForklaring = $derived(a.meldinger.find(erKortTogMelding)?.tekst);
  const kort = $derived(a.kort_tog && !a.innstilt ? (a.vogner ? `${a.vogner} vogner` : 'kort tog') : null);

  const IKON = { knirkefritt: 'ok', knirk: 'knirk', innstilt: 'innstilt' };
  const forsinket = $derived(a.forsinkelse_min > 0 && !a.innstilt);
  const tekst = $derived(
    a.grunner.length ? a.grunner.join(' · ') : a.forsinkelse_min > 0 ? `+${a.forsinkelse_min} min` : 'I rute',
  );
  // Tog: «R13». Andre: «4 Vestli via Majorstuen», siden flere linjer deler spor.
  const linje = $derived(transport === 'rail' || !a.retning ? a.linje : `${a.linje ?? ''} ${a.retning}`.trim());
  // Kompakt: tiden sier «13:14 → 13:47», ikonet sier om noe er galt, og en ekte årsak står etter ikonet.
  // Forsinkelsen synes allerede på den gule avgangstiden, så bare ekte årsaker (f.eks. «Signalfeil») får plass.
  const kompaktGrunn = $derived(a.innstilt ? 'Innstilt' : a.grunner.filter((g) => !/^\+\d+ min/.test(g)).join(' · '));
  const gaa = $derived(gangtid && !a.innstilt ? gaaStatus(a, naa) : null);
  const detaljer = $derived(
    [a.spor && `Spor ${a.spor}`, linje, !a.innstilt && `fremme ${klokke(a.forventet_ankomst)}`]
      .filter(Boolean)
      .join(' · '),
  );
</script>

{#if ofte}
  <li class="avgang ofte {a.status} {merke ? `m-${merke}` : ''}">
    <span class="tid planlagt" class:strek={a.innstilt}>{klokke(a.planlagt_avgang)}</span>
    <span class="linje">{linje}{#if kort}<button class="kort-tog etter" onclick={() => (visKort = !visKort)}>· kort tog</button>{/if}</span>
    <span class="status">
      <span class="ikon"><Ikon navn={IKON[a.status]} str={16} /></span>
      {#if a.status !== 'knirkefritt'}<span class="grunn">{a.innstilt ? 'Innstilt' : tekst}</span>{/if}
    </span>
    {#if gaa}
      <span class="gaa-liten {gaa.type}">{gaa.type === 'rolig' ? `gå ${gaa.tid}` : gaa.type === 'paa_vei' ? `om ${gaa.om} min` : 'skynd deg'}</span>
    {/if}
    {#if visKort && kortForklaring}<p class="forklaring">{kortForklaring}</p>{/if}
  </li>
{:else}
<li class="avgang {a.status} {merke ? `m-${merke}` : ''}" class:kompakt>
  <div class="tid">
    {#if kompakt}
      <!-- Kompakt: «13:14 → 13:47», med planlagt tid overstrøket over når den er forsinket -->
      {#if forsinket}<span class="planlagt strek">{klokke(a.planlagt_avgang)}</span>{/if}
      <span class="tidsrad">
        <span class={forsinket ? 'forventet' : 'planlagt'} class:strek={a.innstilt}>{klokke(forsinket ? a.forventet_avgang : a.planlagt_avgang)}</span>
        {#if !a.innstilt}<span class="ankomst" class:sen={forsinket}>{'→\u00a0'}{klokke(a.forventet_ankomst)}</span>{/if}
      </span>
    {:else}
      <span class="planlagt" class:strek={a.innstilt || forsinket}>{klokke(a.planlagt_avgang)}</span>
      {#if forsinket}<span class="forventet">{klokke(a.forventet_avgang)}</span>{/if}
    {/if}
  </div>
  <div class="info">
    <div class="status">
      <span class="ikon"><Ikon navn={IKON[a.status]} str={kompakt ? 16 : 18} /></span>
      {#if kompakt}
        {#if kompaktGrunn}<span class="grunn" class:fast={a.innstilt}>{kompaktGrunn}</span>{/if}
      {:else}
        <span>{tekst}</span>
      {/if}
      {#if merkeTekst}<span class="merke">{merkeTekst}</span>{/if}
      {#if kompakt && kort}<button class="kort-tog" onclick={() => (visKort = !visKort)} aria-expanded={visKort}>kort tog</button>{/if}
      {#if kompakt && a.belegg}<span class="belegg-liten"><Belegg belegg={a.belegg} /></span>{/if}
      {#if kompakt && gaa}
        <span class="gaa-liten {gaa.type}">{gaa.type === 'rolig' ? `gå ${gaa.tid}` : gaa.type === 'paa_vei' ? `går om ${gaa.om} min` : 'skynd deg'}</span>
      {/if}
    </div>
    {#if !kompakt && gaa}
      <div class="gaa {gaa.type}" class:snart={(gaa.type === 'rolig' && gaa.om <= 5) || gaa.type === 'paa_vei'}>
        {merke === 'skynd' && gaa.type === 'skynd' ? `Gå ${gaa.tid} · om ${gaa.om} min` : gaaTekst(gaa)}
      </div>
    {/if}
    {#if !kompakt}
      <div class="detaljer">
        {a.innstilt && a.meldinger[0] ? `${detaljer} · ${a.meldinger[0].tittel}` : detaljer}
        {#if kort}· <button class="kort-tog" onclick={() => (visKort = !visKort)} aria-expanded={visKort}>{kort}</button>{/if}
        {#if a.belegg && !a.innstilt}· <Belegg belegg={a.belegg} />{/if}
      </div>
    {/if}
    {#if visKort && kortForklaring && !ofte}<p class="forklaring">{kortForklaring}</p>{/if}
  </div>
</li>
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
    padding: 10px 0;
    align-items: center;
  }
  .kompakt:has(.forklaring) {
    align-items: flex-start;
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
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 0;
  }
  .ofte .tid {
    min-width: 48px;
    font-size: 17px;
    font-weight: 600;
  }
  /* Linje og «kort tog» får plassen først; en lang avviksgrunn kuttes */
  .ofte .linje {
    flex: none;
    max-width: 50%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .ofte .status {
    flex: 1;
    min-width: 0;
    font-size: 14px;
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
    .kompakt {
      gap: 10px;
    }
    .kompakt .status {
      gap: 4px;
    }
    .kompakt .grunn:not(.fast) {
      display: none;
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
  .ofte.m-knirkefritt {
    padding-top: 10px;
    padding-bottom: 10px;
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
  .ofte {
    flex-wrap: wrap;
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
  .avgang.innstilt:not(.kompakt) {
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
  .avgang.innstilt:not(.kompakt) {
    opacity: 0.6;
  }
</style>
