<script>
  import Ikon from './Ikon.svelte';
  import { klokke, gaaStatus, gaaTekst } from './api.js';

  let { a, kompakt = false, gangtid = 0, naa = new Date(), merke = null } = $props();

  const MERKE = { knirkefritt: 'Knirkefritt', skynd: 'Skynd deg' };

  const IKON = { knirkefritt: 'ok', knirk: 'knirk', innstilt: 'innstilt' };
  const forsinket = $derived(a.forsinkelse_min > 0 && !a.innstilt);
  const tekst = $derived(
    a.grunner.length ? a.grunner.join(' · ') : a.forsinkelse_min > 0 ? `+${a.forsinkelse_min} min` : 'I rute',
  );
  const gaa = $derived(gangtid && !a.innstilt ? gaaStatus(a, naa) : null);
  const detaljer = $derived(
    [a.spor && `Spor ${a.spor}`, a.linje, !a.innstilt && `fremme ${klokke(a.forventet_ankomst)}`, a.min_avgang && 'din avgang']
      .filter(Boolean)
      .join(' · '),
  );
</script>

<li class="avgang {a.status} {merke ? `m-${merke}` : ''}" class:kompakt>
  <div class="tid">
    <span class="planlagt" class:strek={a.innstilt || forsinket}>{klokke(a.planlagt_avgang)}</span>
    {#if forsinket}<span class="forventet">{klokke(a.forventet_avgang)}</span>{/if}
  </div>
  <div class="info">
    <div class="status">
      <span class="ikon"><Ikon navn={IKON[a.status]} str={kompakt ? 16 : 18} /></span>
      <span>{tekst}</span>
      {#if merke && MERKE[merke]}<span class="merke">{MERKE[merke]}</span>{/if}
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
      <div class="detaljer">{a.innstilt && a.meldinger[0] ? `${detaljer} · ${a.meldinger[0].tittel}` : detaljer}</div>
    {/if}
  </div>
</li>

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
  .m-knirkefritt,
  .m-skynd,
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
  .m-skynd {
    border-left-color: var(--warn);
    background: var(--warn-bg);
  }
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
