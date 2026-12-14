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
      <p class="periode">{data.navn} · {data.dager === 1 ? 'i dag' : `siste ${data.dager} dager`}{#if data.dager < data.periode}<span> (av {data.periode})</span>{/if}</p>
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
        <li>
          <span class="tid">{a.tid}{#if a.min_avgang}<span class="stjerne" aria-label="mine avganger">⭐</span>{/if}</span>
          <span class="stolpe" style="--p: {a.i_rute_prosent}%" data-farge={farge(a.i_rute_prosent)}><i></i></span>
          <span class="prosent">{a.i_rute_prosent} %</span>
          <span class="detalj">{detalj(a)}</span>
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
  .liste li {
    display: grid;
    grid-template-columns: 4.6em 1fr 3.4em;
    grid-template-areas: 'tid stolpe prosent' '. detalj detalj';
    align-items: center;
    column-gap: 10px;
    padding: 10px 0;
  }
  .liste li + li {
    border-top: 1px solid var(--linje);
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
  .forklaring {
    margin: 10px 0 0;
    color: var(--dempet);
    font-size: 13px;
  }
</style>
