<script>
  import Ikon from './Ikon.svelte';
  import Avgang from './Avgang.svelte';
  import { klokke } from './api.js';

  /** data: svaret fra /api/fremover. feil: feilmelding. oppdater: hent på nytt. */
  let { data, feil = null, fraCache = false, oppdater, tilPendlerprofil } = $props();

  // Ingen gå-tider dagen før (gangtid 0)
  const naa = new Date();
</script>

{#snippet melding(m)}
  <details class="kort melding" class:hendelse={m.hendelse}>
    <summary>
      <Ikon navn="info" str={18} />
      <span>{m.tittel}{#if m.avganger?.length}<span class="hvilke">· {m.avganger.join(', ')}</span>{/if}</span>
    </summary>
    {#if m.tekst}<p>{m.tekst}</p>{/if}
  </details>
{/snippet}

<h1>Fremover</h1>
<p class="forbehold"><strong>Bare pendlerstrekningene dine</strong> · <button class="lenke" onclick={tilPendlerprofil}>Endre pendlerprofil ›</button><br />
  Rutetider og prognoser. Kort tog og avvik kommer ofte først samme morgen.</p>

{#if data}
  {#each data.dager as d (d.dato)}
    <h2 class:varsel={d.varsel}>
      {d.navn}{#if d.varsel}<span class="prikk" aria-label="har varsler"></span>{/if}{#if d.i_dag}<span class="fri">&nbsp;· resten av dagen</span>{:else if !d.pendlerdag}<span class="fri">&nbsp;· ingen pendling</span>{/if}
    </h2>

    {#each d.turer as t (t.vindu)}
      {#if d.pendlerdag}
        <h3>{t.navn} <span>· {t.fra}–{t.til}</span></h3>
        {#each t.meldinger as m (m.id)}{@render melding(m)}{/each}
        {#if t.avganger.length}
          <ul class="kort liste">
            {#each t.avganger as a (a.id)}
              <Avgang {a} kompakt transport={t.transport} gangtid={0} {naa} />
            {/each}
          </ul>
        {:else}
          <p class="tom">Ingen avganger i vinduet.</p>
        {/if}
      {:else if t.meldinger.length}
        <h3>{t.navn}</h3>
        {#each t.meldinger as m (m.id)}{@render melding(m)}{/each}
      {/if}
    {/each}

    {#if !d.pendlerdag && !d.turer.some((t) => t.meldinger.length)}
      <p class="tom"><Ikon navn="ok" str={16} /> Ingen kjente varsler</p>
    {/if}
  {/each}

  <p class="oppdatert">
    {#if fraCache && feil}
      <Ikon navn="sky" str={14} /> Viser lagret fra {klokke(data.oppdatert)} · {feil}
    {:else}
      Oppdatert {klokke(data.oppdatert)}
    {/if}
  </p>
{:else if feil}
  <section class="kort feil">
    <Ikon navn="sky" str={28} />
    <p>Fikk ikke hentet avganger fremover.<br /><small>{feil}</small></p>
    <button class="knapp" onclick={oppdater}>Prøv igjen</button>
  </section>
{:else}
  <ul class="kort liste laster"><li class="plass"></li><li class="plass"></li></ul>
{/if}

<style>
  h1 {
    margin: 8px 0 4px;
    font-size: 20px;
  }
  .forbehold {
    margin: 0 0 8px;
    color: var(--dempet);
    font-size: 14px;
  }
  .lenke {
    padding: 0;
    border: 0;
    background: none;
    color: var(--aksent);
    font: inherit;
    font-weight: 550;
    cursor: pointer;
  }
  .forbehold strong {
    color: var(--fg);
    font-weight: 550;
  }
  h2 {
    margin: 24px 0 0;
    font-size: 17px;
  }
  h2 .fri {
    color: var(--dempet);
    font-size: 15px;
    font-weight: 400;
    white-space: nowrap;
  }
  .prikk {
    display: inline-block;
    margin: 0 2px 0 8px;
    vertical-align: 2px;
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--warn);
  }
  h3 {
    margin: 16px 0 0;
    color: var(--dempet);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }
  h3 span {
    font-weight: 400;
    letter-spacing: 0;
    text-transform: none;
  }
  .kort {
    margin: 10px 0 0;
    padding: 0 16px;
    border-radius: 16px;
    background: var(--flate);
    box-shadow: var(--skygge);
  }
  .liste {
    list-style: none;
    overflow: hidden;
  }
  .tom {
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 10px 0 0;
    color: var(--dempet);
    font-size: 15px;
  }
  .melding {
    padding: 0;
  }
  .melding summary {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 48px;
    padding: 12px 16px;
    font-weight: 550;
    list-style: none;
    cursor: pointer;
  }
  .melding summary::-webkit-details-marker {
    display: none;
  }
  .melding.hendelse summary,
  .melding summary {
    color: var(--warn);
  }
  .melding .hvilke {
    margin-left: 0.3em;
    color: var(--dempet);
    font-weight: 400;
  }
  .melding p {
    margin: 0;
    padding: 0 16px 14px 42px;
    color: var(--dempet);
    font-size: 15px;
  }
  .feil {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 24px 16px;
    color: var(--dempet);
    text-align: center;
  }
  .oppdatert {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    margin: 20px 0 0;
    color: var(--dempet);
    font-size: 14px;
    text-align: center;
  }
  .plass {
    height: 52px;
  }
</style>
