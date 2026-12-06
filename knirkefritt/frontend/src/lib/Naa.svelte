<script>
  import { onMount } from 'svelte';
  import Ikon from './Ikon.svelte';
  import Avgang from './Avgang.svelte';
  import StrekningsArk from './StrekningsArk.svelte';
  import { hentNaa, lagretNaa, klokke, minutterTil, gaaStatus, gaaTekst, hentInnstillinger, velgStrekning } from './api.js';
  import { tema } from './tema.svelte.js';

  const OPPDATER_HVERT_MS = 30_000;
  const IKON = { knirkefritt: 'ok', knirk: 'knirk', innstilt: 'innstilt' };

  let data = $state(lagretNaa());
  let fraCache = $state(true);
  let feil = $state(null);
  let laster = $state(false);
  let arkApent = $state(false);
  let drag = $state(0);
  let naaTid = $state(new Date());

  const gangtid = $derived(data?.strekning.gangtid_min ?? 0);
  const anbefalt = $derived(
    data && [...data.avganger, ...data.senere].find((a) => klokke(a.planlagt_avgang) === data.dom.anbefalt),
  );
  const gaa = $derived(gangtid && anbefalt ? gaaStatus(anbefalt, naaTid) : null);

  // Har du ikke lenger tid til å gå i vanlig tempo? Da vises første tog du rekker rolig ved siden av,
  // så du kan velge selv. Gjelder helt til det første toget forsvinner, også det siste minuttet («Gå nå!»).
  const rolig = $derived.by(() => {
    if (!gaa || gaa.type === 'rolig') return null;
    return [...data.avganger, ...data.senere].find(
      (a) => a.planlagt_avgang > anbefalt.planlagt_avgang && !a.innstilt && minutterTil(a.gaa_senest, naaTid) > 0,
    );
  });
  // For sent å gå hjemmefra, men toget har ikke gått: vises så du kan følge med mens du går.
  const paaVei = $derived(
    gangtid && data
      ? data.avganger.find(
          (a) =>
            (!anbefalt || a.planlagt_avgang < anbefalt.planlagt_avgang) && gaaStatus(a, naaTid).type === 'paa_vei',
        )
      : null,
  );
  const paaVeiOm = $derived(paaVei ? Math.max(0, minutterTil(paaVei.forventet_avgang, naaTid)) : 0);
  const flereValg = $derived(Boolean(rolig || paaVei));
  const senereFremme = $derived(
    rolig ? Math.round((new Date(rolig.forventet_ankomst) - new Date(anbefalt.forventet_ankomst)) / 60000) : 0,
  );

  async function oppdater() {
    if (laster) return;
    laster = true;
    const svar = await hentNaa();
    if (svar.data) data = svar.data;
    fraCache = svar.fraCache;
    feil = svar.feil;
    laster = false;
  }

  onMount(() => {
    oppdater();
    const id = setInterval(() => document.visibilityState === 'visible' && oppdater(), OPPDATER_HVERT_MS);
    const tikk = setInterval(() => (naaTid = new Date()), 15_000);
    const synlig = () => document.visibilityState === 'visible' && oppdater();
    document.addEventListener('visibilitychange', synlig);
    return () => {
      clearInterval(id);
      clearInterval(tikk);
      document.removeEventListener('visibilitychange', synlig);
    };
  });

  function modusTekst(s) {
    if (!s) return '';
    if (s.modus === 'auto') return `Auto · ${s.vindu}`;
    if (s.modus === 'manuell') {
      if (!s.manuell_til) return 'Valgt manuelt';
      const til = new Date(s.manuell_til);
      const iDag = til.toDateString() === new Date().toDateString();
      const dag = iDag ? 'kl.' : til.toLocaleDateString('nb-NO', { weekday: 'short' });
      return `Manuelt · auto igjen ${dag} ${klokke(s.manuell_til)}`;
    }
    return 'Sist valgte strekning';
  }

  // ---- sveip på overskriften for å snu retning ----
  let sveipStart = null;
  async function snuRetning() {
    const innst = await hentInnstillinger();
    const naa = innst.strekninger.find((s) => s.id === data?.strekning.strekning);
    const motsatt = naa && innst.strekninger.find((s) => s.fra === naa.til && s.til === naa.fra);
    if (motsatt) {
      await velgStrekning(motsatt.id);
      await oppdater();
    }
  }

  // ---- trekk ned for å oppdatere ----
  let trekkStart = null;
  function trekkBegynn(e) {
    trekkStart = window.scrollY <= 0 && !arkApent ? e.touches[0].clientY : null;
  }
  function trekkFlytt(e) {
    if (trekkStart === null) return;
    drag = Math.max(0, Math.min(90, (e.touches[0].clientY - trekkStart) * 0.5));
  }
  function trekkSlutt() {
    if (drag > 60) oppdater();
    drag = 0;
    trekkStart = null;
  }
</script>

<svelte:window ontouchstart={trekkBegynn} ontouchmove={trekkFlytt} ontouchend={trekkSlutt} />

<div class="trekk" style:height="{drag}px" class:klar={drag > 60} aria-hidden="true">
  <span class:snurr={laster}>↻</span>
</div>

<header>
  <button
    class="strekning"
    onclick={() => (arkApent = true)}
    ontouchstart={(e) => (sveipStart = e.touches[0].clientX)}
    ontouchend={(e) => {
      if (sveipStart !== null && Math.abs(e.changedTouches[0].clientX - sveipStart) > 70) {
        e.preventDefault();
        snuRetning();
      }
      sveipStart = null;
    }}
    aria-haspopup="dialog"
  >
    <span class="navn">{data?.strekning.navn ?? 'Knirkefritt'}</span>
    <Ikon navn="ned" str={20} />
  </button>
  <button class="tema" onclick={() => tema.neste()} aria-label="Tema: {tema.info.navn}. Trykk for å bytte.">
    <Ikon navn={tema.info.ikon} str={20} />
  </button>
</header>
<p class="modus">{modusTekst(data?.strekning)}</p>

{#if data}
  <section class="dom {data.dom.status}" aria-live="polite">
    <span class="dom-ikon"><Ikon navn={IKON[data.dom.status]} str={30} /></span>
    <div>
      <h1>{data.dom.tittel}</h1>
      {#if rolig}
        <p>Ta {data.dom.anbefalt} eller {klokke(rolig.planlagt_avgang)}</p>
      {:else}
        <p>{data.dom.undertekst}</p>
        {#if gaa && gaa.om <= 60 && !paaVei}
          <span class="nedtelling {gaa.type}">{gaaTekst(gaa)}</span>
        {/if}
      {/if}
    </div>
    {#if flereValg}
      <div class="valg" role="group" aria-label="Avganger">
        {#if paaVei}
          <div class="alt paa-vei" class:innstilt={paaVei.innstilt}>
            <span class="etikett">På vei?</span>
            <b class:strek={paaVei.innstilt || paaVei.forsinkelse_min > 0}>{klokke(paaVei.planlagt_avgang)}</b>
            {#if paaVei.innstilt}
              <span class="advarsel feil">Innstilt</span>
            {:else if paaVei.forsinkelse_min > 0}
              <b class="ny-tid">{klokke(paaVei.forventet_avgang)}</b>
              <span class="advarsel">+{paaVei.forsinkelse_min} min</span>
            {/if}
            <span class="linje">
              {#if paaVei.innstilt}
                {paaVei.grunner.filter((g) => g !== 'Innstilt').join(' · ') || 'Toget går ikke'}
              {:else}
                {paaVeiOm > 0 ? `Går om ${paaVeiOm} min` : 'Går nå'}{paaVei.spor ? ` · spor ${paaVei.spor}` : ''} · fremme {klokke(paaVei.forventet_ankomst)}
              {/if}
            </span>
          </div>
        {/if}
        {#if anbefalt && gaa && (rolig || paaVei)}
          <div class="alt" class:skynd={gaa.type !== 'rolig'}>
            <span class="etikett">{gaa.type === 'rolig' ? 'Gå rolig' : 'Skynd deg'}</span>
            <b>{data.dom.anbefalt}</b>
            {#if anbefalt.status !== 'knirkefritt'}<span class="advarsel">{anbefalt.grunner.join(' · ')}</span>{/if}
            <span class="linje">
              {gaa.type === 'naa' ? 'Gå nå!' : `Gå ${gaa.tid} · om ${gaa.om} min`} · fremme {klokke(anbefalt.forventet_ankomst)}
            </span>
          </div>
        {/if}
        {#if rolig}
        <div class="alt">
          <span class="etikett">Gå rolig</span>
          <b>{klokke(rolig.planlagt_avgang)}</b>
          {#if rolig.status !== 'knirkefritt'}<span class="advarsel">{rolig.grunner.join(' · ')}</span>{/if}
          <em class="senere">+{senereFremme} min</em>
          <span class="linje">
            Gå {klokke(rolig.gaa_senest)} · om {minutterTil(rolig.gaa_senest, naaTid)} min · fremme {klokke(rolig.forventet_ankomst)}
          </span>
        </div>
        {/if}
      </div>
    {/if}
  </section>

  <ul class="kort liste">
    {#each data.avganger as a (a.id)}
      <Avgang {a} {gangtid} naa={naaTid} />
    {/each}
  </ul>

  {#each data.meldinger as m (m.id)}
    <details class="kort melding" class:hendelse={m.hendelse}>
      <summary><Ikon navn="info" str={18} /><span>{m.tittel}</span></summary>
      {#if m.tekst}<p>{m.tekst}</p>{/if}
    </details>
  {/each}

  {#if data.senere.length}
    <h2>Senere</h2>
    <ul class="kort liste">
      {#each data.senere as a (a.id)}
        <Avgang {a} kompakt {gangtid} naa={naaTid} />
      {/each}
    </ul>
  {/if}

  <p class="oppdatert">
    {#if fraCache && feil}
      <Ikon navn="sky" str={14} /> Viser lagret status fra {klokke(data.oppdatert)} · {feil}
    {:else}
      Oppdatert {klokke(data.oppdatert)}
    {/if}
  </p>
{:else if feil}
  <section class="kort tom">
    <Ikon navn="sky" str={28} />
    <p>Fikk ikke hentet status.<br /><small>{feil}</small></p>
    <button class="knapp" onclick={oppdater}>Prøv igjen</button>
  </section>
{:else}
  <section class="dom laster" aria-busy="true"><div class="plass"></div></section>
  <ul class="kort liste laster"><li class="plass"></li><li class="plass"></li></ul>
{/if}

{#if arkApent}
  <StrekningsArk aktiv={data?.strekning} lukk={() => (arkApent = false)} valgt={oppdater} />
{/if}

<style>
  .trekk {
    display: flex;
    align-items: flex-end;
    justify-content: center;
    overflow: hidden;
    color: var(--dempet);
    font-size: 22px;
    transition: height 0.15s ease;
  }
  .trekk.klar {
    color: var(--fg);
  }
  .snurr {
    animation: snurr 0.8s linear infinite;
  }
  @keyframes snurr {
    to {
      transform: rotate(360deg);
    }
  }

  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .strekning {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 44px;
    margin-left: -8px;
    padding: 4px 8px;
    border: 0;
    border-radius: 12px;
    background: none;
    font-size: 20px;
    font-weight: 650;
    letter-spacing: -0.01em;
    text-align: left;
  }
  .strekning:active,
  .tema:active {
    background: var(--flate-2);
  }
  .tema {
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    border: 0;
    border-radius: 50%;
    background: none;
    color: var(--dempet);
  }
  .modus {
    margin: 0 0 16px;
    color: var(--dempet);
    font-size: 14px;
  }

  .dom {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 20px;
    border-radius: 20px;
    background: var(--ok-bg);
    color: var(--ok);
  }
  .dom.knirk {
    background: var(--warn-bg);
    color: var(--warn);
  }
  .dom.innstilt {
    background: var(--bad-bg);
    color: var(--bad);
  }
  .dom {
    flex-wrap: wrap;
  }
  .valg {
    flex-basis: 100%;
    display: flex;
    flex-direction: column;
    border-radius: 14px;
    background: var(--flate);
    color: var(--fg);
    overflow: hidden;
  }
  .alt {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    column-gap: 10px;
    padding: 12px 14px;
  }
  .alt + .alt {
    border-top: 1px solid var(--linje);
  }
  .alt b {
    font-size: 20px;
    font-weight: 650;
  }
  .etikett {
    min-width: 84px;
    color: var(--dempet);
    font-size: 12px;
    font-weight: 650;
    letter-spacing: 0.05em;
    text-transform: uppercase;
  }
  .alt.skynd .etikett {
    color: var(--warn);
  }
  .linje {
    flex-basis: 100%;
    margin-top: 2px;
    color: var(--dempet);
    font-size: 14px;
  }
  .alt.skynd .linje {
    color: var(--warn);
    font-weight: 550;
  }
  .senere {
    margin-left: auto;
    font-size: 14px;
    font-style: normal;
    font-weight: 600;
  }
  .alt.paa-vei .etikett,
  .alt.paa-vei .linje {
    color: var(--aksent);
  }
  .alt.paa-vei .linje {
    font-weight: 550;
  }
  .alt.innstilt .etikett,
  .alt.innstilt .linje,
  .advarsel.feil {
    color: var(--bad);
  }
  .alt b.strek {
    color: var(--dempet);
    font-size: 17px;
    text-decoration: line-through;
  }
  .alt b.ny-tid {
    color: var(--warn);
  }
  .advarsel {
    color: var(--warn);
    font-size: 14px;
    font-weight: 550;
  }
  .dom h1 {
    margin: 0;
    font-size: 26px;
    line-height: 1.15;
    letter-spacing: -0.02em;
  }
  .dom p {
    margin: 2px 0 0;
    color: var(--fg);
    font-size: 17px;
    font-weight: 500;
  }
  .nedtelling {
    display: inline-block;
    margin-top: 8px;
    padding: 3px 10px;
    border-radius: 99px;
    background: var(--flate);
    color: var(--fg);
    font-size: 14px;
    font-weight: 600;
  }
  .nedtelling.skynd,
  .nedtelling.naa {
    background: var(--warn);
    color: var(--bg);
  }
  .dom-ikon {
    display: flex;
  }

  .kort {
    margin: 12px 0 0;
    padding: 0 16px;
    border-radius: 16px;
    background: var(--flate);
    box-shadow: var(--skygge);
  }
  .liste {
    list-style: none;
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
  .melding.hendelse summary {
    color: var(--warn);
  }
  .melding p {
    margin: 0;
    padding: 0 16px 14px 42px;
    color: var(--dempet);
    font-size: 15px;
  }

  h2 {
    margin: 24px 0 0;
    color: var(--dempet);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  .oppdatert {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    margin: 20px 0 0;
    color: var(--dempet);
    font-size: 13px;
    text-align: center;
  }

  .tom {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
    padding: 32px 16px;
    color: var(--dempet);
    text-align: center;
  }
  .knapp {
    min-height: 44px;
    padding: 0 20px;
    border: 0;
    border-radius: 12px;
    background: var(--fg);
    color: var(--bg);
    font-weight: 600;
  }

  .laster.dom {
    background: var(--flate-2);
    height: 96px;
  }
  .laster .plass {
    height: 64px;
    border-bottom: 1px solid var(--linje);
  }
  .laster {
    animation: puls 1.2s ease-in-out infinite;
  }
  @keyframes puls {
    50% {
      opacity: 0.5;
    }
  }
</style>
