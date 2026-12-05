<script>
  import Ikon from './Ikon.svelte';
  import { klokke, minutterTil } from './api.js';

  let { a, kompakt = false, gangtid = 0, naa = new Date() } = $props();

  const IKON = { knirkefritt: 'ok', knirk: 'knirk', innstilt: 'innstilt' };
  const forsinket = $derived(a.forsinkelse_min > 0 && !a.innstilt);
  const tekst = $derived(
    a.grunner.length ? a.grunner.join(' · ') : a.forsinkelse_min > 0 ? `+${a.forsinkelse_min} min` : 'I rute',
  );
  const omMin = $derived(minutterTil(a.gaa_senest, naa));
  const gaaTekst = $derived.by(() => {
    if (!gangtid || a.innstilt) return null;
    if (omMin <= 0) return 'Gå nå';
    return omMin <= 60 ? `Gå ${klokke(a.gaa_senest)} · om ${omMin} min` : `Gå ${klokke(a.gaa_senest)}`;
  });
  const detaljer = $derived(
    [a.spor && `Spor ${a.spor}`, a.linje, `fremme ${klokke(a.forventet_ankomst)}`].filter(Boolean).join(' · '),
  );
</script>

<li class="avgang {a.status}" class:kompakt>
  <div class="tid">
    <span class="planlagt" class:strek={a.innstilt || forsinket}>{klokke(a.planlagt_avgang)}</span>
    {#if forsinket}<span class="forventet">{klokke(a.forventet_avgang)}</span>{/if}
  </div>
  <div class="info">
    <div class="status">
      <span class="ikon"><Ikon navn={IKON[a.status]} str={kompakt ? 16 : 18} /></span>
      <span>{tekst}</span>
      {#if a.min_avgang && !kompakt}<span class="din">Din</span>{/if}
      {#if kompakt && gaaTekst}<span class="gaa-liten">gå {klokke(a.gaa_senest)}</span>{/if}
    </div>
    {#if !kompakt && gaaTekst}<div class="gaa" class:snart={omMin <= 5}>{gaaTekst}</div>{/if}
    {#if !kompakt}<div class="detaljer">{detaljer}</div>{/if}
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
  .gaa-liten {
    margin-left: auto;
    color: var(--dempet);
    font-size: 14px;
    font-weight: 400;
  }
  .din {
    margin-left: auto;
    padding: 1px 8px;
    border-radius: 99px;
    background: var(--flate-2);
    color: var(--dempet);
    font-size: 12px;
    font-weight: 600;
  }
</style>
