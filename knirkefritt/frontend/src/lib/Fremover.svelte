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

{#snippet merke(m, antall)}
  <!-- Den dårligste statusen i seksjonen, og hvor mange avganger som har den -->
  <span class="merke {m}">
    {#if m === 'ok'}<Ikon navn="ok" str={16} /><span class="skjult">alt i orden</span>
    {:else if m === 'halvknirk'}<span class="prikk"></span>{antall} halvknirk
    {:else if m === 'knirk'}<Ikon navn="knirk" str={15} />{antall ? `${antall} knirk` : 'varsel'}
    {:else}<Ikon navn="innstilt" str={15} />{antall} innstilt{/if}
  </span>
{/snippet}

{#if data}
  {#each data.dager as d (d.dato)}
    <details class="kort dag">
      <summary>
        <span class="pil"><Ikon navn="ned" str={18} /></span>
        <span class="navn">{d.navn}{#if !d.pendlerdag}<span class="fri"> · ingen pendling</span>{/if}</span>
        {@render merke(d.merke, d.antall)}
      </summary>
      {#each d.turer as t (t.strekning)}
        <details class="tur">
          <summary>
            <span class="pil"><Ikon navn="ned" str={16} /></span>
            <span class="navn">{t.navn}</span>
            {@render merke(t.merke, t.antall)}
          </summary>
          {#each t.meldinger as m (m.id)}{@render melding(m)}{/each}
          {#if t.avganger.length}
            <ul class="liste">
              {#each t.avganger as a (a.id)}
                <Avgang {a} kompakt transport={t.transport} gangtid={0} {naa} />
              {/each}
            </ul>
          {:else}
            <p class="tom">Ingen flere avganger.</p>
          {/if}
        </details>
      {/each}
    </details>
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
  .dag {
    padding: 0;
  }
  .dag > summary,
  .tur > summary {
    display: flex;
    align-items: center;
    gap: 8px;
    list-style: none;
    cursor: pointer;
  }
  .dag > summary::-webkit-details-marker,
  .tur > summary::-webkit-details-marker {
    display: none;
  }
  .dag > summary {
    min-height: 56px;
    padding: 12px 16px;
    font-size: 17px;
    font-weight: 650;
  }
  .tur {
    border-top: 1px solid var(--linje);
  }
  .tur > summary {
    min-height: 48px;
    padding: 10px 16px;
    font-weight: 550;
  }
  .pil {
    display: flex;
    flex: none;
    color: var(--dempet);
    transform: rotate(-90deg);
    transition: transform 0.15s;
  }
  details[open] > summary > .pil {
    transform: none;
  }
  .navn {
    flex: 1;
    min-width: 0;
  }
  .fri {
    color: var(--dempet);
    font-size: 15px;
    font-weight: 400;
  }
  .merke {
    display: inline-flex;
    flex: none;
    align-items: center;
    gap: 4px;
    padding: 2px 8px;
    border-radius: 99px;
    font-size: 13px;
    font-weight: 650;
    white-space: nowrap;
  }
  .merke.ok {
    padding: 0;
    color: var(--ok);
  }
  .merke.halvknirk {
    background: var(--warn-bg);
    color: var(--warn);
  }
  .merke.halvknirk .prikk {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: currentColor;
  }
  .merke.knirk {
    background: var(--warn);
    color: var(--bg);
  }
  .merke.innstilt {
    background: var(--bad);
    color: var(--bg);
  }
  .skjult {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
  }
  .tur .liste {
    padding: 0 16px;
  }
  .tur .tom {
    padding: 0 16px 12px;
  }
  .tur .melding {
    margin: 0 16px 10px;
    background: var(--flate-2);
    box-shadow: none;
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
