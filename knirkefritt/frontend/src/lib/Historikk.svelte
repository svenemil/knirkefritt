<script>
  import Ikon from './Ikon.svelte';
  import { klokke } from './api.js';

  /** Avviksvarsler på linjene de siste 24 timene, som en tidslinje som er lukket når alt er i orden. */
  let { hendelser = [], naa = new Date() } = $props();

  const iDag = (iso) => new Date(iso).toDateString() === naa.toDateString();
  const tid = (iso) => (iDag(iso) ? klokke(iso) : `i går ${klokke(iso)}`);
  const periode = (h) => `${tid(h.fra)}–${h.til ? tid(h.til) : 'nå'}`;
  /** ["R13 10:38", "R13 11:08", "RE11 10:47", …] → «R13 10:38, 11:08 · RE11 10:47 +2» */
  function avganger(liste, maks = 3) {
    const vist = liste.slice(0, maks);
    const deler = [];
    for (const a of vist) {
      const [linje, tid] = a.includes(' ') ? a.split(' ') : ['', a];
      const forrige = deler.at(-1);
      if (forrige && forrige.linje === linje) forrige.tider.push(tid);
      else deler.push({ linje, tider: [tid] });
    }
    const tekst = deler.map((d) => `${d.linje} ${d.tider.join(', ')}`.trim()).join(' · ');
    return liste.length > maks ? `${tekst} +${liste.length - maks}` : tekst;
  }
  const tillegg = (h) =>
    h.antall > 1 ? `${h.antall} varsler` : h.versjoner.length > 1 ? `${h.versjoner.length} versjoner` : '';
</script>

{#if hendelser.length}
  <details class="historikk">
    <summary>
      <Ikon navn="historikk" str={18} />
      <span>Siste 24 timer <span class="antall">({hendelser.length})</span></span>
      <span class="pil"><Ikon navn="ned" str={18} /></span>
    </summary>
    <ul>
      {#each hendelser as h (h.tittel)}
        <li>
          <details class="hendelse" class:pagar={!h.til}>
            <summary>
              <span class="periode">{periode(h)}</span>
              <span class="tittel">
                {h.tittel}{#if tillegg(h)}<span class="tillegg">· {tillegg(h)}</span>{/if}
                {#if h.avganger?.length}<span class="avganger">{avganger(h.avganger)}</span>{/if}
              </span>
            </summary>
            <ol>
              {#each h.versjoner as v, i (i)}
                <li>
                  <span class="periode">{tid(v.tid)}</span>
                  <span>
                    {#if v.tittel !== h.tittel || h.antall > 1}<b>{v.tittel}</b>{/if}
                    {#if v.tekst || v.avganger?.length}
                      <span class="tekst">{#if v.avganger?.length}<span class="hvilke">{avganger(v.avganger, 2)}:</span>{/if}{v.tekst ?? ''}</span>
                    {/if}
                  </span>
                </li>
              {/each}
            </ol>
          </details>
        </li>
      {/each}
    </ul>
  </details>
{/if}

<style>
  .historikk {
    margin: 12px 0 0;
    border-radius: 16px;
    background: var(--flate);
    box-shadow: var(--skygge);
  }
  summary {
    list-style: none;
    cursor: pointer;
  }
  summary::-webkit-details-marker {
    display: none;
  }
  .historikk > summary {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 48px;
    padding: 12px 16px;
    color: var(--dempet);
    font-weight: 550;
  }
  .antall {
    font-weight: 400;
  }
  .pil {
    display: grid;
    margin-left: auto;
    transition: transform 0.2s;
  }
  .historikk[open] > summary .pil {
    transform: rotate(180deg);
  }
  ul,
  ol {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  ul {
    padding: 0 16px 8px;
  }
  ul > li + li {
    border-top: 1px solid var(--linje);
  }
  .hendelse > summary {
    display: flex;
    gap: 12px;
    padding: 10px 0;
    font-size: 15px;
  }
  .periode {
    flex: none;
    min-width: 92px;
    color: var(--dempet);
    font-size: 14px;
    font-variant-numeric: tabular-nums;
  }
  .pagar .tittel {
    color: var(--warn);
    font-weight: 550;
  }
  .tillegg {
    margin-left: 0.3em;
    color: var(--dempet);
    font-weight: 400;
  }
  ol {
    padding: 0 0 10px;
  }
  ol li {
    display: flex;
    gap: 12px;
    padding: 4px 0;
    font-size: 14px;
    line-height: 1.4;
  }
  ol b {
    display: block;
    font-weight: 550;
  }
  .tekst {
    color: var(--dempet);
  }
  .avganger {
    display: block;
    margin-top: 2px;
    color: var(--dempet);
    font-size: 14px;
    font-weight: 400;
    font-variant-numeric: tabular-nums;
  }
  .hvilke {
    margin-right: 0.3em;
    color: var(--fg);
    font-weight: 550;
    font-variant-numeric: tabular-nums;
  }
</style>
