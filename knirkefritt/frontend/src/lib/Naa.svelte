<script>
  import { onMount } from 'svelte';
  import Ikon from './Ikon.svelte';
  import Avgang from './Avgang.svelte';
  import Historikk from './Historikk.svelte';
  import Transport from './Transport.svelte';
  import StrekningsArk from './StrekningsArk.svelte';
  import { hentNaa, lagretNaa, klokke, minutterTil, merkAvganger, hentInnstillinger, velgStrekning, erHalvknirk, trangTittel, erKortTogMelding } from './api.js';
  import { tema } from './tema.svelte.js';

  const OPPDATER_HVERT_MS = 30_000;

  let data = $state(lagretNaa());
  let fraCache = $state(true);
  let feil = $state(null);
  let laster = $state(false);
  let arkApent = $state(false);
  let drag = $state(0);
  let naaTid = $state(new Date());

  const gangtid = $derived(data?.strekning.gangtid_min ?? 0);

  // Én liste sortert etter forventet avgangstid, som på en avgangstavle (og som i backend). Fram til og med den knirkefrie vises detaljer, senere avganger kompakt.
  // Merkingen regnes ut på nytt hvert 15. sekund, så den følger klokka mellom hver oppdatering.
  const liste = $derived(
    data ? [...data.avganger, ...data.senere].sort(
          (x, y) =>
            new Date(x.forventet_avgang) - new Date(y.forventet_avgang) ||
            new Date(x.forventet_ankomst) - new Date(y.forventet_ankomst),
        ) : [],
  );
  const merking = $derived(merkAvganger(liste, gangtid, naaTid));
  const synlige = $derived(liste.filter((a) => minutterTil(a.forventet_avgang, naaTid) >= 0));
  const skille = $derived(merking.knirkefri ? synlige.indexOf(merking.knirkefri) + 1 : synlige.length);
  const raskt = $derived(synlige.find((a) => merking.merke(a) === 'skynd'));

  const erFelles = (m) => m.hendelse && !m.avganger?.length;
  const felles = $derived(data ? data.meldinger.filter(erFelles) : []);
  const andre = $derived(data ? data.meldinger.filter((m) => !erFelles(m) && !erKortTogMelding(m)) : []);

  /** Statuslinjen øverst: går morgenen uten knirk? */
  const status = $derived.by(() => {
    const gaaTil = (a) => (gangtid ? `, gå ${klokke(a.gaa_senest)}` : '');
    const k = merking.knirkefri;
    if (k && erHalvknirk(k)) {
      const vogner = k.vogner ? ` (${k.vogner} vogner)` : '';
      return { type: 'halvknirk', tittel: 'Halvknirk', tekst: `ta ${klokke(k.planlagt_avgang)}${gaaTil(k)} · kort tog${vogner}, mye plass` };
    }
    if (k) {
      const seter = k.belegg === 'faa_seter' ? ' · få seter' : '';
      if (data.ofte) {
        // Går ofte: ikke vits å velge avgang, bare gå
        const n = data.intervall_min;
        return { type: 'knirkefritt', tittel: 'Knirkefritt', tekst: `${n <= 1 ? 'går hvert minutt' : `hvert ${n}. min`}${gangtid ? ' · gå når du vil' : ''}${seter}` };
      }
      return { type: 'knirkefritt', tittel: 'Knirkefritt', tekst: `ta ${klokke(k.planlagt_avgang)}${gaaTil(k)}${seter}` };
    }
    const t = merking.trangt;
    if (t) {
      // «Stengt: Ål–Geilo · ta 15:04», ellers «Ståplass · ta 08:08, gå 07:50»
      return { type: 'knirk', tittel: t.avvik ?? trangTittel(t), tekst: `ta ${klokke(t.planlagt_avgang)}${gaaTil(t)}` };
    }
    if (raskt) {
      return { type: 'knirk', tittel: 'Skynd deg', tekst: `ta ${klokke(raskt.planlagt_avgang)}, gå senest ${klokke(raskt.gaa_senest_rask)}` };
    }
    if (!synlige.length && data.dom?.tittel === 'Buss for tog') {
      return { type: 'knirk', tittel: data.dom.tittel, tekst: data.dom.undertekst };
    }
    return { type: 'innstilt', tittel: synlige.length ? 'Ingen tog du rekker' : 'Ingen avganger', tekst: '' };
  });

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
    hentStrekninger();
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

  // ---- snu retning: knapp ved siden av navnet, eller sveip på navnet ----
  let strekninger = $state([]);
  let snur = $state(false);
  const hentStrekninger = () =>
    hentInnstillinger()
      .then((i) => (strekninger = i.strekninger))
      .catch(() => {});
  const aktivS = $derived(strekninger.find((s) => s.id === data?.strekning.strekning));
  const motsatt = $derived(aktivS && strekninger.find((s) => s.fra === aktivS.til && s.til === aktivS.fra));

  let sveipStart = null;
  async function snuRetning() {
    if (!motsatt || snur) return;
    snur = true;
    try {
      await velgStrekning(motsatt.id);
      await oppdater();
    } finally {
      snur = false;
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
  <div
    class="tittel"
    class:lang={aktivS && (aktivS.fra_navn + aktivS.til_navn).length > 18}
    ontouchstart={(e) => (sveipStart = e.touches[0].clientX)}
    ontouchend={(e) => {
      if (sveipStart !== null && Math.abs(e.changedTouches[0].clientX - sveipStart) > 70) {
        e.preventDefault();
        snuRetning();
      }
      sveipStart = null;
    }}
  >
    {#if aktivS && motsatt}
      <button class="del" onclick={() => (arkApent = true)} aria-haspopup="dialog">
        <span class="navn">{aktivS.fra_navn}</span>
      </button>
      <button class="pil" class:snur onclick={snuRetning} aria-label="Snu retning til {motsatt.fra_navn} → {motsatt.til_navn}">
        <Ikon navn="bytt" str={20} />
      </button>
      <button class="del" onclick={() => (arkApent = true)} aria-haspopup="dialog" aria-label="{aktivS.til_navn}. Velg strekning">
        <span class="navn">{aktivS.til_navn}</span>
        <Ikon navn="ned" str={20} />
      </button>
    {:else}
      <button class="del" onclick={() => (arkApent = true)} aria-haspopup="dialog">
        <span class="navn">{data?.strekning.navn ?? 'Knirkefritt'}</span>
        <Ikon navn="ned" str={20} />
      </button>
    {/if}
  </div>
  <span class="fyll"></span>
  <button class="tema" onclick={() => tema.neste()} aria-label="Tema: {tema.info.navn}. Trykk for å bytte.">
    <Ikon navn={tema.info.ikon} str={20} />
  </button>
</header>
<p class="modus">
  {#if data?.strekning.transport && data.strekning.transport !== 'rail'}<Transport transport={data.strekning.transport} />{/if}
  {modusTekst(data?.strekning)}
</p>

{#snippet melding(m)}
    <details class="kort melding" class:hendelse={m.hendelse}>
      <summary><Ikon navn="info" str={18} /><span>{m.tittel}{#if m.avganger?.length}<span class="hvilke">· {m.avganger.join(', ')}</span>{/if}</span></summary>
      {#if m.tekst}<p>{m.tekst}</p>{/if}
    </details>
{/snippet}

{#if data}
  <!-- MIDLERTIDIG: fjernes når buss for tog er testet på ekte data -->
  {#if data.testvarsel}<p class="testvarsel">🧪 <strong>Test:</strong> {data.testvarsel}</p>{/if}
  <p class="status {status.type}" aria-live="polite">
    <span class="prikk"></span><b>{status.tittel}</b>{#if status.tekst}<span>· {status.tekst}</span>{/if}
  </p>

  <!-- Hendelser som gjelder alle avgangene står øverst, én gang, og ikke på hver rad -->
  {#each felles as m (m.id)}{@render melding(m)}{/each}

  {#if data.ofte}
    {#each andre as m (m.id)}{@render melding(m)}{/each}
    <ul class="kort liste">
      {#each synlige.slice(0, 6) as a (a.id)}
        <Avgang {a} ofte transport={data.strekning.transport} {gangtid} naa={naaTid} merke={merking.merke(a)} />
      {/each}
    </ul>
  {:else}
  <ul class="kort liste">
    {#each synlige.slice(0, skille) as a (a.id)}
      <Avgang {a} transport={data.strekning.transport} {gangtid} naa={naaTid} merke={merking.merke(a)} />
    {/each}
  </ul>

  {#each andre as m (m.id)}{@render melding(m)}{/each}

  {#if synlige.length > skille}
    <h2>Senere</h2>
    <ul class="kort liste">
      {#each synlige.slice(skille) as a (a.id)}
        <Avgang {a} kompakt transport={data.strekning.transport} {gangtid} naa={naaTid} />
      {/each}
    </ul>
  {/if}

  {/if}

  <Historikk hendelser={data.historikk ?? []} naa={naaTid} />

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
  <p class="status laster" aria-busy="true">&nbsp;</p>
  <ul class="kort liste laster"><li class="plass"></li><li class="plass"></li></ul>
{/if}

{#if arkApent}
  <StrekningsArk aktiv={data?.strekning} lukk={() => (arkApent = false)} valgt={() => (oppdater(), hentStrekninger())} />
{/if}

<style>
  /* MIDLERTIDIG: testvarsel for buss for tog */
  .testvarsel {
    margin: 0 0 12px;
    padding: 10px 12px;
    border-radius: 10px;
    background: color-mix(in srgb, var(--aksent) 15%, transparent);
    border: 1px solid var(--aksent);
    font-size: 0.9rem;
  }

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
    gap: 4px;
  }
  .fyll {
    flex: 1;
  }
  .tittel {
    display: flex;
    align-items: center;
    min-width: 0;
    margin-left: -8px;
  }
  .del {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    min-height: 44px;
    padding: 4px 8px;
    border: 0;
    border-radius: 12px;
    background: none;
    font-size: 20px;
    font-weight: 650;
    letter-spacing: -0.01em;
    text-align: left;
  }
  .lang .del {
    font-size: 17px;
  }
  .del :global(svg) {
    flex: none;
  }
  .pil {
    display: grid;
    place-items: center;
    width: 36px;
    height: 36px;
    flex: none;
    border: 1px solid var(--linje);
    border-radius: 10px;
    background: none;
    color: var(--fg);
  }
  .del:active,
  .pil:active {
    background: var(--flate-2);
  }
  .pil.snur :global(svg) {
    animation: snu 0.4s ease;
  }
  @keyframes snu {
    to {
      transform: rotate(180deg);
    }
  }
  .navn {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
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
    display: flex;
    align-items: center;
    gap: 6px;
    margin: 0 0 16px;
    color: var(--dempet);
    font-size: 14px;
  }

  .status {
    /* Vanlig tekstflyt: lang tekst brytes som en setning, med prikken hengende foran */
    margin: 0;
    padding: 12px 14px 12px 32px;
    text-indent: -18px;
    border-radius: 14px;
    background: var(--flate);
    box-shadow: var(--skygge);
    font-size: 16px;
  }
  .status b {
    color: var(--ok);
    white-space: nowrap;
  }
  .status span:last-child {
    margin-left: 6px;
  }
  .prikk {
    display: inline-block;
    width: 10px;
    height: 10px;
    margin-right: 8px;
    vertical-align: 1px;
    border-radius: 50%;
    background: var(--ok);
  }
  .status.knirk b,
  .status.halvknirk b {
    color: var(--warn);
  }
  .status.knirk .prikk,
  .status.halvknirk .prikk {
    background: var(--warn);
  }
  .melding .hvilke {
    margin-left: 0.3em;
    color: var(--dempet);
    font-weight: 400;
  }
  .status.innstilt b {
    color: var(--bad);
  }
  .status.innstilt .prikk {
    background: var(--bad);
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
    overflow: hidden;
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

  .status.laster {
    background: var(--flate-2);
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
