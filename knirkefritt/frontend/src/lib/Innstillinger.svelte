<script>
  import { onMount, onDestroy, tick } from 'svelte';
  import Ikon from './Ikon.svelte';
  import Gangtid from './Gangtid.svelte';
  import Transport from './Transport.svelte';
  import { grupperPar, hentInnstillinger, lagreInnstillinger, parNavn, slettStrekning } from './api.js';
  import { tema, TEMAER } from './tema.svelte.js';

  /** hopp: 'pendlerprofil' når du kom fra «Endre pendlerprofil» i Fremover */
  let { hopp = null } = $props();
  let blink = $state(false);

  const DAGER = ['Man', 'Tir', 'Ons', 'Tor', 'Fre', 'Lør', 'Søn'];

  let innst = $state(null);
  let mineTekst = $state([]); // «08:08, 08:38» per vindu
  let feil = $state(null);
  // Lagres av seg selv 1 sekund etter siste endring (og med én gang når du forlater fanen).
  // lapp: { type: 'lagrer' | 'lagret' | 'feil', tekst }
  let lapp = $state(null);
  let ventende = null; // timer for lagring som venter
  let lagrer = false;
  let skitten = false; // endret mens vi lagret: lagre en gang til
  let skjulLapp = null;

  onMount(async () => {
    try {
      const data = await hentInnstillinger();
      for (const v of data.pendling.vinduer) {
        v.fra = v.fra.slice(0, 5);
        v.til = v.til.slice(0, 5);
      }
      mineTekst = data.pendling.vinduer.map((v) => v.mine_avganger.join(', '));
      innst = data;
    } catch (e) {
      feil = e.message;
    }
    if (hopp === 'pendlerprofil' && innst) {
      await tick();
      document.getElementById('pendlerprofil')?.scrollIntoView({ block: 'start' });
      blink = true;
      setTimeout(() => (blink = false), 1200);
    }
  });

  const navn = (s) => `${s.fra_navn} → ${s.til_navn}`;
  const TYPE = { metro: 'bane', tram: 'trikk', bus: 'buss', water: 'båt' };
  const valgNavn = (s) => (TYPE[s.transport] ? `${navn(s)} (${TYPE[s.transport]})` : navn(s));
  const stor = (t) => t.charAt(0).toUpperCase() + t.slice(1);

  function veksleDag(i) {
    const d = innst.pendling.dager;
    innst.pendling.dager = d.includes(i) ? d.filter((x) => x !== i) : [...d, i].sort();
    endret();
  }

  function endret() {
    clearTimeout(ventende);
    ventende = setTimeout(lagre, 1000);
  }

  onDestroy(() => {
    if (ventende) {
      clearTimeout(ventende);
      lagre();
    }
  });

  let sletter = $state(false);
  let slettFeil = $state({});

  function veksleFavoritt(p) {
    const ny = !p.favoritt;
    const ids = new Set(p.strekninger.map((s) => s.id));
    for (const s of innst.strekninger) if (ids.has(s.id)) s.favoritt = ny;
    endret();
  }

  async function slett(p) {
    const tittel = p.strekninger.length > 1 ? parNavn(p.strekninger[0]) : navn(p.strekninger[0]);
    if (!confirm(`Slette ${tittel}?`)) return;
    sletter = true;
    slettFeil = {};
    try {
      // Begge retninger slettes. Andre ulagrede endringer beholdes.
      const svar = await slettStrekning(p.strekninger[0].id);
      innst.strekninger = innst.strekninger.filter((s) => svar.strekninger.some((x) => x.id === s.id));
    } catch (e) {
      slettFeil = { [p.par]: e.message };
    } finally {
      sletter = false;
    }
  }

  async function lagre() {
    ventende = null;
    if (!innst) return;
    if (lagrer) {
      skitten = true;
      return;
    }
    lagrer = true;
    clearTimeout(skjulLapp);
    lapp = { type: 'lagrer', tekst: 'Lagrer …' };
    try {
      innst.pendling.vinduer.forEach((v, i) => {
        v.mine_avganger = mineTekst[i]
          .split(/[\s,;]+/)
          .filter(Boolean)
          .map((t) => t.replace('.', ':').padStart(5, '0'));
      });
      await lagreInnstillinger(innst);
      lapp = { type: 'lagret', tekst: 'Lagret' };
      skjulLapp = setTimeout(() => (lapp = null), 2000);
    } catch (e) {
      // Blir stående til neste endring; det du har skrevet beholdes
      lapp = { type: 'feil', tekst: `Ikke lagret: ${e.message}` };
    } finally {
      lagrer = false;
      if (skitten) {
        skitten = false;
        lagre();
      }
    }
  }
</script>

<h1>Innstillinger</h1>

<h2>Tema</h2>
<div class="kort segment" role="radiogroup" aria-label="Tema">
  {#each TEMAER as t}
    <button role="radio" aria-checked={tema.valg === t.id} class:valgt={tema.valg === t.id} onclick={() => (tema.valg = t.id)}>
      <Ikon navn={t.ikon} str={18} />
      {t.navn}
    </button>
  {/each}
</div>

{#if innst}
  <h2 id="pendlerprofil">Pendlerprofil</h2>
  <p class="hjelp">Appen viser riktig strekning ut fra tid på døgnet. Utenfor tidsvinduene vises neste vindu, og i helgen strekningen du valgte sist.</p>

  {#each innst.pendling.vinduer as v, i}
    <section class="kort skjema" class:blink>
      <h3>{stor(v.navn)}</h3>
      <label>
        <span>Strekning</span>
        <select bind:value={v.strekning} onchange={endret}>
          {#each innst.strekninger as s}
            <option value={s.id}>{valgNavn(s)}</option>
          {/each}
        </select>
      </label>
      <div class="rad">
        <label><span>Fra</span><input type="time" bind:value={v.fra} oninput={endret} /></label>
        <label><span>Til</span><input type="time" bind:value={v.til} oninput={endret} /></label>
      </div>
      <label>
        <span>Mine avganger</span>
        <input type="text" inputmode="numeric" placeholder="f.eks. 08:08, 08:38" bind:value={mineTekst[i]} oninput={endret} />
      </label>
    </section>
  {/each}

  <h2>Strekninger</h2>
  <p class="hjelp">Gangtid er fra du går til du står på perrongen. Appen sier når du må gå, og når du må skynde deg. Nye strekninger legger du til fra strekningsvelgeren på Nå-siden.</p>
  {#each grupperPar(innst.strekninger) as p (p.par)}
    <section class="kort skjema">
      <div class="par-topp">
        <h3><Transport transport={p.transport} /> {p.strekninger.length > 1 ? parNavn(p.strekninger[0]) : navn(p.strekninger[0])}</h3>
        <button class="stjerne" class:paa={p.favoritt} aria-pressed={p.favoritt} aria-label="Favoritt" onclick={() => veksleFavoritt(p)}>
          <Ikon navn={p.favoritt ? 'stjerne_fylt' : 'stjerne'} str={22} />
        </button>
      </div>
      {#each p.strekninger as s (s.id)}
        <Gangtid stasjon={s.fra_navn} bind:vanlig={s.gangtid_min} bind:rask={s.gangtid_rask_min} {endret} />
      {/each}
      <button class="slett" onclick={() => slett(p)} disabled={sletter}>Slett strekning</button>
      {#if slettFeil[p.par]}<p class="feil liten">{slettFeil[p.par]}</p>{/if}
    </section>
  {/each}

  <h2>Mer</h2>
  <section class="kort skjema">
    <h3>Pendlerdager</h3>
    <div class="dager">
      {#each DAGER as d, i}
        <button class:valgt={innst.pendling.dager.includes(i)} aria-pressed={innst.pendling.dager.includes(i)} onclick={() => veksleDag(i)}>{d}</button>
      {/each}
    </div>
  </section>

  <section class="kort skjema">
    <h3>Går ofte</h3>
    <p class="hjelp liten">Går det en avgang minst så ofte, viser appen en enklere liste. Du kan da bare gå. 0 slår det av.</p>
    <div class="teller">
      <button aria-label="Færre minutter" onclick={() => { innst.ofte_min = Math.max(0, innst.ofte_min - 1); endret(); }}>−</button>
      <span><b>{innst.ofte_min}</b> min</span>
      <button aria-label="Flere minutter" onclick={() => { innst.ofte_min = Math.min(60, innst.ofte_min + 1); endret(); }}>+</button>
    </div>
  </section>

  <section class="kort skjema">
    <h3>Forsinkelse regnes som knirk fra</h3>
    <div class="teller">
      <button aria-label="Færre minutter" onclick={() => { innst.terskel_forsinkelse_min = Math.max(1, innst.terskel_forsinkelse_min - 1); endret(); }}>−</button>
      <span><b>{innst.terskel_forsinkelse_min}</b> min</span>
      <button aria-label="Flere minutter" onclick={() => { innst.terskel_forsinkelse_min += 1; endret(); }}>+</button>
    </div>
  </section>

{/if}

{#if lapp}
  <p class="lapp {lapp.type}" role="status" aria-live="polite">
    {#if lapp.type === 'lagret'}<Ikon navn="hake" str={16} />{:else if lapp.type === 'feil'}<Ikon navn="knirk" str={16} />{/if}
    <span>{lapp.tekst}</span>
  </p>
{/if}

{#if feil}<p class="feil">{feil}</p>{/if}

<p class="om">Knirkefritt v0.7 · Data fra Entur</p>

<style>
  h1 {
    margin: 8px 0 8px;
    font-size: 20px;
  }
  h2 {
    margin: 24px 0 8px;
    color: var(--dempet);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }
  h3 {
    margin: 0 0 4px;
    font-size: 16px;
  }
  .hjelp.liten {
    margin: -8px 0 0;
  }
  .hjelp {
    margin: -2px 0 8px;
    color: var(--dempet);
    font-size: 14px;
  }
  #pendlerprofil {
    scroll-margin-top: calc(env(safe-area-inset-top) + 12px);
  }
  .blink {
    animation: blink 1.2s ease-out;
  }
  @keyframes blink {
    0%, 40% { outline: 2px solid var(--aksent); }
    100% { outline: 2px solid transparent; }
  }
  .kort {
    margin-top: 10px;
    border-radius: 16px;
    background: var(--flate);
    box-shadow: var(--skygge);
  }

  .segment {
    display: flex;
    padding: 4px;
    gap: 4px;
  }
  .segment button {
    flex: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    min-height: 44px;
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

  .skjema {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 16px;
  }
  label {
    display: flex;
    flex-direction: column;
    gap: 4px;
    flex: 1;
    min-width: 0; /* lar feltene krympe, ellers bestemmer iOS bredden */
  }
  label span {
    color: var(--dempet);
    font-size: 13px;
  }
  .rad {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }
  input,
  select {
    width: 100%;
    min-height: 44px;
    padding: 0 12px;
    border: 1px solid var(--linje);
    border-radius: 10px;
    background: var(--bg);
    font-size: 16px; /* hindrer zoom i iOS */
  }
  /* iOS Safari gir tidsfelt egen bredde og sentrert tekst; gjør dem som de andre feltene */
  input[type='time'] {
    display: block;
    min-width: 0;
    max-width: 100%;
    -webkit-appearance: none;
    appearance: none;
    text-align: left;
    line-height: 44px;
  }
  input[type='time']::-webkit-date-and-time-value {
    margin: 0;
    text-align: left;
  }

  .dager {
    display: flex;
    gap: 6px;
  }
  .dager button {
    flex: 1;
    min-height: 44px;
    border: 1px solid var(--linje);
    border-radius: 10px;
    background: none;
    color: var(--dempet);
    font-size: 14px;
    font-weight: 550;
  }
  .dager .valgt {
    border-color: var(--fg);
    background: var(--fg);
    color: var(--bg);
  }

  .par-topp {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .par-topp h3 {
    margin: 0;
  }
  .stjerne {
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    flex: none;
    margin: -10px -10px -10px 0;
    border: 0;
    background: none;
    color: var(--dempet);
  }
  .stjerne.paa {
    color: #e0a100;
  }
  .slett {
    align-self: flex-start;
    min-height: 44px;
    padding: 0;
    border: 0;
    background: none;
    color: var(--bad);
    font-size: 15px;
  }
  .feil.liten {
    margin: -8px 0 0;
    font-size: 14px;
  }
  .teller {
    display: flex;
    align-items: center;
    gap: 16px;
  }
  .teller button {
    width: 44px;
    height: 44px;
    border: 1px solid var(--linje);
    border-radius: 50%;
    background: none;
    font-size: 20px;
  }
  .teller span {
    min-width: 52px;
    white-space: nowrap;
    text-align: center;
  }
  .teller b {
    font-size: 20px;
  }

  /* Lappen over menyen nederst: «Lagrer …», «✓ Lagret» eller feilen */
  .lapp {
    position: fixed;
    left: 16px;
    right: 16px;
    bottom: calc(env(safe-area-inset-bottom) + 76px);
    width: fit-content;
    margin: 0 auto !important;
    z-index: 5;
    display: flex;
    align-items: center;
    gap: 6px;
    max-width: 480px;
    padding: 8px 14px;
    border-radius: 99px;
    background: var(--fg);
    color: var(--bg);
    box-shadow: 0 4px 16px rgb(0 0 0 / 0.2);
    font-size: 14px;
    font-weight: 550;
  }
  .lapp.feil {
    border-radius: 14px;
    background: var(--bad);
    color: var(--bg);
  }
  .lapp :global(svg) {
    flex: none;
  }
  .feil {
    color: var(--bad);
  }
  .om {
    margin-top: 28px;
    color: var(--dempet);
    font-size: 13px;
    text-align: center;
  }
</style>
