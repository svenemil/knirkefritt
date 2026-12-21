<script>
  import Ikon from './Ikon.svelte';
  import { hentStatistikk } from './api.js';

  let strekning = $state(null);
  let periode = $state(20);
  let data = $state(null);
  let feil = $state(null);

  async function hent() {
    try {
      data = await hentStatistikk(strekning, periode);
      strekning = data.strekning;
      feil = null;
    } catch (e) {
      feil = e.message;
    }
  }
  $effect(() => {
    periode;
    strekning;
    hent();
  });

  const PERIODER = [
    { verdi: 20, navn: '20 dager' },
    { verdi: 60, navn: '3 mnd' },
  ];
  // Grønn ved 90 % eller mer, gul ved 70 %, ellers rød
  const farge = (p) => (p >= 90 ? 'ok' : p >= 70 ? 'warn' : 'bad');
  const o = $derived(data?.oppsummering);

  /** «median +2 min · 1 innstilt · 1 kort tog», og antall dager når avgangen har færre enn perioden */
  function detalj(a) {
    const deler = [
      a.median_forsinkelse === null ? null : a.median_forsinkelse ? `median +${a.median_forsinkelse} min` : 'median i rute',
      a.innstilt && `${a.innstilt} innstilt`,
      a.kort_tog && `${a.kort_tog} kort tog`,
      a.dager < data.dager && `${a.dager} ${a.dager === 1 ? 'dag' : 'dager'}`,
    ];
    return deler.filter(Boolean).join(' · ');
  }

  // Trykk på en avgang: stolpe per dag. Valgt dag viser detaljene.
  let aapen = $state(null);
  let valgt = $state(null); // dato
  function veksle(a) {
    aapen = aapen === a.tid ? null : a.tid;
    valgt = [...a.historikk].reverse().find((d) => d.status)?.dato ?? null;
  }
  const HOYDE = 96; // px, plass til stolpene
  /** Skalaen: minst dobbel terskel, så en liten forsinkelse ikke fyller hele høyden */
  const topp = (a) => Math.max(a.verst ?? 0, data.terskel * 2, 6);
  const px = (min, a) => Math.max(3, Math.round((min / topp(a)) * HOYDE));

  const STATUS = {
    knirkefri: 'knirkefri',
    knirk: 'kort tog / avvik',
    forsinket: 'forsinket',
    innstilt: 'innstilt',
  };
  const BELEGG = { mye_plass: 'mye plass', faa_seter: 'få seter', staaplass: 'ståplass', fullt: 'fullt' };
  const UKEDAG = ['søn', 'man', 'tir', 'ons', 'tor', 'fre', 'lør'];
  const MND = ['jan', 'feb', 'mar', 'apr', 'mai', 'jun', 'jul', 'aug', 'sep', 'okt', 'nov', 'des'];
  const dato = (iso) => new Date(`${iso}T12:00:00`);
  const kortDato = (iso) => `${dato(iso).getDate()}.`;
  const langDato = (iso) => {
    const d = dato(iso);
    return `${UKEDAG[d.getDay()][0].toUpperCase()}${UKEDAG[d.getDay()].slice(1)} ${d.getDate()}. ${MND[d.getMonth()]}`;
  };
  /** «Ons 16. des · fremme 09:17 · +6 min · kort tog · ståplass» */
  function dagTekst(d) {
    if (!d.status) return `${langDato(d.dato)} · ingen data`;
    if (d.status === 'innstilt') return `${langDato(d.dato)} · innstilt`;
    return [
      langDato(d.dato),
      `fremme ${d.ankomst}`,
      d.forsinkelse ? `+${d.forsinkelse} min` : 'i rute',
      d.kort_tog && 'kort tog',
      BELEGG[d.belegg],
      d.avvik,
    ].filter(Boolean).join(' · ');
  }
  function stolpeNavn(d) {
    return d.status ? `${dagTekst(d)} (${STATUS[d.status]})` : dagTekst(d);
  }
</script>

<h1>Statistikk</h1>

{#if data}
  {#if data.strekninger.length > 1}
    <div class="velger" role="radiogroup" aria-label="Strekning">
      {#each data.strekninger as s (s.id)}
        <button role="radio" aria-checked={s.id === data.strekning} class:valgt={s.id === data.strekning}
          onclick={() => (strekning = s.id)}>{s.navn}</button>
      {/each}
    </div>
  {/if}
  <div class="kort segment" role="radiogroup" aria-label="Periode">
    {#each PERIODER as p (p.verdi)}
      <button role="radio" aria-checked={periode === p.verdi} class:valgt={periode === p.verdi}
        onclick={() => (periode = p.verdi)}>{p.navn}</button>
    {/each}
  </div>

  {#if !o.avganger}
    <section class="kort tom">
      <Ikon navn="stat" str={28} />
      <p><strong>Ingen data ennå</strong></p>
      <p>Knirkefritt lagrer hvordan avgangene går mens du pendler, fra du oppdaterte. Tallene kommer etter første pendlervindu.</p>
    </section>
  {:else}
    <!-- 1. Oppsummering -->
    <section class="kort oppsummering">
      <p class="periode">{data.navn} · {data.dager === 1 ? 'i dag' : `siste ${data.dager} dager`}{#if data.dager < data.periode}<span>{` (av ${data.periode})`}</span>{/if}</p>
      <p class="stort"><b class={farge(o.i_rute_prosent)}>{o.i_rute_prosent} %</b> i rute</p>
      <p class="tall">
        {o.innstilt} innstilt · {o.kort_tog} kort tog
      </p>
      <p class="linje">Knirkefrie avganger: <b>{o.knirkefrie_avganger} av {o.avganger}</b></p>
      {#if o.fast_avgang}
        <p class="linje">Knirkefrie dager med ⭐ {o.fast_avgang}:
          <b>{o.dager_med_fast ? `${o.knirkefrie_dager} av ${o.dager_med_fast}` : 'ingen data ennå'}</b></p>
      {/if}
    </section>

    <!-- 2. Per avgang -->
    <h2>Per avgang</h2>
    <ul class="kort liste">
      {#each data.avganger as a (a.tid)}
        <li class:aapen={aapen === a.tid}>
          <button class="rad" onclick={() => veksle(a)} aria-expanded={aapen === a.tid}>
            <span class="tid">{a.tid}{#if a.min_avgang}<span class="stjerne" aria-label="mine avganger">⭐</span>{/if}</span>
            <span class="stolpe" style="--p: {a.i_rute_prosent}%" data-farge={farge(a.i_rute_prosent)}><i></i></span>
            <span class="prosent">{a.i_rute_prosent} %</span>
            <span class="detalj">{detalj(a)}{#if a.verst}{` · verst +${a.verst} min`}{/if}</span>
          </button>
          {#if aapen === a.tid}
            {@render dager(a)}
          {/if}
        </li>
      {/each}
    </ul>
    <p class="forklaring">
      I rute: fremme mindre enn {data.terskel} min forsinket. Knirkefri: i rute, uten avvik, ståplass eller kort tog.
    </p>
  {/if}
{:else if feil}
  <section class="kort tom">
    <Ikon navn="sky" str={28} />
    <p>Fikk ikke hentet statistikk.<br /><small>{feil}</small></p>
    <button class="knapp" onclick={hent}>Prøv igjen</button>
  </section>
{/if}

{#snippet dager(a)}
  {@const terskel = px(data.terskel, a)}
  {@const hver = Math.ceil(a.historikk.length / 6)}
  <div class="graf" style="--h: {HOYDE}px">
    <div class="soyler">
      <span class="terskel" style="bottom: {terskel}px" aria-hidden="true"><em>{data.terskel} min</em></span>
      {#each a.historikk as d (d.dato)}
        <button class="dag" class:valgt={valgt === d.dato} data-status={d.status ?? 'tom'}
          onclick={() => (valgt = d.dato)} aria-label={stolpeNavn(d)} aria-pressed={valgt === d.dato}>
          {#if valgt === d.dato && d.forsinkelse}<span class="verdi">+{d.forsinkelse}</span>{/if}
          {#if d.status === 'innstilt'}<span class="kryss">✕</span>
          {:else if d.status}<i style="height: {px(d.forsinkelse ?? 0, a)}px"></i>
          {:else}<i class="hull"></i>{/if}
        </button>
      {/each}
    </div>
    <div class="akse" aria-hidden="true">
      {#each a.historikk as d, i (d.dato)}
        <span>{(a.historikk.length - 1 - i) % hver === 0 ? kortDato(d.dato) : ''}</span>
      {/each}
    </div>
  </div>
  {@const v = a.historikk.find((d) => d.dato === valgt)}
  {#if v}<p class="valgt-dag">{dagTekst(v)}</p>{/if}
  <p class="tegn">
    {#each Object.entries(STATUS) as [k, navn] (k)}
      <span><i data-status={k}>{k === 'innstilt' ? '✕' : ''}</i>{navn}</span>
    {/each}
  </p>
{/snippet}

<style>
  h1 {
    margin: 8px 0 12px;
    font-size: 20px;
  }
  h2 {
    margin: 24px 0 0;
    color: var(--dempet);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }
  .kort {
    margin: 10px 0 0;
    border-radius: 16px;
    background: var(--flate);
    box-shadow: var(--skygge);
  }
  .velger {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .velger button {
    min-height: 36px;
    padding: 0 14px;
    border: 1px solid var(--linje);
    border-radius: 99px;
    background: none;
    color: var(--dempet);
    font-size: 14px;
    font-weight: 550;
  }
  .velger .valgt {
    border-color: var(--fg);
    color: var(--fg);
  }
  .segment {
    display: flex;
    gap: 4px;
    padding: 4px;
  }
  .segment button {
    flex: 1;
    min-height: 40px;
    border: 0;
    border-radius: 12px;
    background: none;
    color: var(--dempet);
    font-weight: 550;
  }
  .segment .valgt {
    background: var(--flate-2);
    color: var(--fg);
  }
  .tom {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 28px 20px;
    color: var(--dempet);
    text-align: center;
  }
  .tom p {
    margin: 8px 0 0;
  }
  strong {
    color: var(--fg);
  }
  .oppsummering {
    padding: 16px;
  }
  .oppsummering p {
    margin: 0;
  }
  .periode {
    color: var(--dempet);
    font-size: 14px;
  }
  .periode span {
    opacity: 0.8;
  }
  .stort {
    margin-top: 6px !important;
    font-size: 17px;
  }
  .stort b {
    font-size: 32px;
    font-weight: 700;
  }
  .ok {
    color: var(--ok);
  }
  .warn {
    color: var(--warn);
  }
  .bad {
    color: var(--bad);
  }
  .tall {
    color: var(--dempet);
  }
  .linje {
    margin-top: 6px !important;
  }
  .liste {
    padding: 4px 16px;
    list-style: none;
  }
  .liste li + li {
    border-top: 1px solid var(--linje);
  }
  .rad {
    display: grid;
    width: 100%;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
    grid-template-columns: 4.6em 1fr 3.4em;
    grid-template-areas: 'tid stolpe prosent' '. detalj detalj';
    align-items: center;
    column-gap: 10px;
    padding: 10px 0;
  }
  .tid {
    grid-area: tid;
    font-size: 17px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }
  .stjerne {
    margin-left: 2px;
    font-size: 12px;
    vertical-align: 2px;
  }
  .stolpe {
    grid-area: stolpe;
    height: 8px;
    border-radius: 99px;
    background: var(--flate-2);
    overflow: hidden;
  }
  .stolpe i {
    display: block;
    width: var(--p);
    height: 100%;
    border-radius: 99px;
    background: var(--ok);
  }
  .stolpe[data-farge='warn'] i {
    background: var(--warn);
  }
  .stolpe[data-farge='bad'] i {
    background: var(--bad);
  }
  .prosent {
    grid-area: prosent;
    text-align: right;
    font-variant-numeric: tabular-nums;
    font-weight: 550;
  }
  .detalj {
    grid-area: detalj;
    margin-top: 2px;
    color: var(--dempet);
    font-size: 14px;
  }
  /* Stolpe per dag: høyde = forsinkelse ved ankomst, farge = status */
  .graf {
    padding: 4px 0 0;
  }
  .soyler {
    position: relative;
    display: flex;
    align-items: flex-end;
    gap: 2px;
    height: calc(var(--h) + 18px);
    border-bottom: 1px solid var(--linje);
  }
  .terskel {
    position: absolute;
    right: 0;
    left: 0;
    border-top: 1px dashed var(--dempet);
    opacity: 0.6;
    pointer-events: none;
  }
  .terskel em {
    position: absolute;
    right: 0;
    bottom: 1px;
    padding: 0 0 0 4px;
    background: var(--flate);
    color: var(--dempet);
    font-size: 11px;
    font-style: normal;
  }
  .dag {
    position: relative;
    display: flex;
    flex: 1;
    min-width: 0;
    flex-direction: column;
    justify-content: flex-end;
    align-items: center;
    max-width: 22px;
    height: 100%;
    margin: 0 auto;
    padding: 0;
    border: 0;
    background: none;
    cursor: pointer;
  }
  .dag i {
    display: block;
    width: 100%;
    border-radius: 4px 4px 0 0;
    background: var(--ok);
  }
  .dag[data-status='knirk'] i {
    background: var(--warn);
  }
  .dag[data-status='forsinket'] i {
    background: var(--bad);
  }
  .dag .hull {
    width: 4px;
    height: 4px;
    margin-bottom: 2px;
    border-radius: 99px;
    background: var(--linje);
  }
  .dag .kryss {
    color: var(--bad);
    font-size: 13px;
    font-weight: 700;
    line-height: 1;
  }
  .dag:not(.valgt) {
    opacity: 0.75;
  }
  .dag.valgt i {
    box-shadow: 0 0 0 2px var(--flate), 0 0 0 3px var(--fg);
  }
  .verdi {
    margin-bottom: 2px;
    color: var(--fg);
    font-size: 11px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
  .akse {
    display: flex;
    gap: 2px;
    margin-top: 3px;
    color: var(--dempet);
    font-size: 11px;
    font-variant-numeric: tabular-nums;
  }
  .akse span {
    flex: 1;
    min-width: 0;
    max-width: 22px;
    margin: 0 auto;
    text-align: center;
    white-space: nowrap;
  }
  .valgt-dag {
    margin: 8px 0 0;
    font-size: 14px;
  }
  .tegn {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 12px;
    margin: 6px 0 12px;
    color: var(--dempet);
    font-size: 12px;
  }
  .tegn span {
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }
  .tegn i {
    display: inline-block;
    width: 10px;
    height: 10px;
    border-radius: 3px;
    background: var(--ok);
    font-style: normal;
  }
  .tegn i[data-status='knirk'] {
    background: var(--warn);
  }
  .tegn i[data-status='forsinket'] {
    background: var(--bad);
  }
  .tegn i[data-status='innstilt'] {
    width: auto;
    height: auto;
    background: none;
    color: var(--bad);
    font-weight: 700;
    line-height: 1;
  }
  .forklaring {
    margin: 10px 0 0;
    color: var(--dempet);
    font-size: 13px;
  }
</style>
