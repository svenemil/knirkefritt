<script>
  import { onMount } from 'svelte';
  import Ikon from './Ikon.svelte';
  import NyStrekning from './NyStrekning.svelte';
  import Transport from './Transport.svelte';
  import { grupperPar, hentInnstillinger, hentOversikt, lagreInnstillinger, velgStrekning } from './api.js';

  let { aktiv, lukk, valgt } = $props();

  const IKON = { knirkefritt: 'ok', halvknirk: 'knirk', knirk: 'knirk', innstilt: 'innstilt', ukjent: 'sky' };

  let innst = $state(null);
  let oversikt = $state({}); // par → {strekning, status, anbefalt}
  let feil = $state(null);
  let visAndre = $state(false);
  let nyApen = $state(false);
  let ark;

  async function last() {
    try {
      innst = await hentInnstillinger();
    } catch (e) {
      feil = e.message;
      return;
    }
    hentOversikt()
      .then((liste) => (oversikt = Object.fromEntries(liste.map((o) => [o.par, o]))))
      .catch(() => {});
  }

  onMount(() => {
    ark?.focus();
    last();
  });

  const erAuto = $derived(aktiv?.modus !== 'manuell');
  const par = $derived(innst ? grupperPar(innst.strekninger) : []);
  const favoritter = $derived(par.filter((p) => p.favoritt));
  const andre = $derived(par.filter((p) => !p.favoritt));
  // Merkelapp for transportmiddel vises bare når du har strekninger med flere ulike transportmidler
  const flereTyper = $derived(new Set(par.map((p) => p.transport)).size > 1);

  const navn = (s) => `${s.fra_navn} → ${s.til_navn}`;
  const parNavn = (p) => {
    const s = p.strekninger[0];
    return p.strekninger.length > 1 ? `${s.fra_navn} ⇄ ${s.til_navn}` : navn(s);
  };

  /** Retningen du sannsynligvis vil ha: den aktive, ellers den oversikten viser, ellers den første. */
  function retning(p) {
    return (
      p.strekninger.find((s) => s.id === aktiv?.strekning) ??
      p.strekninger.find((s) => s.id === oversikt[p.par]?.strekning) ??
      p.strekninger[0]
    );
  }
  const erValgt = (p) => !erAuto && p.strekninger.some((s) => s.id === aktiv?.strekning);

  async function velg(id) {
    try {
      await velgStrekning(id);
      lukk();
      valgt();
    } catch (e) {
      feil = e.message;
    }
  }

  async function veksleFavoritt(p) {
    const ny = !p.favoritt;
    const ids = new Set(p.strekninger.map((s) => s.id));
    const kopi = $state.snapshot(innst);
    for (const s of kopi.strekninger) if (ids.has(s.id)) s.favoritt = ny;
    try {
      innst = await lagreInnstillinger(kopi);
      if (ny) last();
    } catch (e) {
      feil = e.message;
    }
  }

  function snu() {
    const naa = innst?.strekninger.find((s) => s.id === aktiv?.strekning);
    const motsatt = naa && innst.strekninger.find((s) => s.fra === naa.til && s.til === naa.fra);
    if (motsatt) velg(motsatt.id);
  }
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && (nyApen ? (nyApen = false) : lukk())} />

<div class="slor" onclick={lukk} aria-hidden="true"></div>
<div class="ark" role="dialog" aria-modal="true" aria-labelledby="ark-tittel" tabindex="-1" bind:this={ark}>
  <div class="hank" aria-hidden="true"></div>

  {#if nyApen}
    <NyStrekning avbryt={() => (nyApen = false)} lagret={(id) => velg(id)} />
  {:else}
    <div class="topp">
      <h2 id="ark-tittel">Velg strekning</h2>
      <button class="rund" onclick={snu} aria-label="Snu retning"><Ikon navn="bytt" str={20} /></button>
    </div>

    <ul>
      <li class="auto">
        <button class="valg" class:valgt={erAuto} onclick={() => velg(null)}>
          <span class="tekst">
            <strong>Auto</strong>
            <small>Følger pendlerprofilen din</small>
          </span>
          {#if erAuto}<Ikon navn="hake" />{/if}
        </button>
      </li>
    </ul>

    {#if favoritter.length}
      <h3>Favoritter</h3>
      <ul>
        {#each favoritter as p (p.par)}
          {@const o = oversikt[p.par]}
          <li>
            <button class="valg" class:valgt={erValgt(p)} onclick={() => velg(retning(p).id)}>
              <span class="status {o?.status ?? 'laster'}">
                {#if o}<Ikon navn={IKON[o.status]} str={20} />{/if}
              </span>
              <span class="tekst">
                <strong>{erValgt(p) ? navn(retning(p)) : parNavn(p)}</strong>
                {#if flereTyper || o?.anbefalt}
                  <small>
                    {#if flereTyper}<Transport transport={p.transport} />{/if}
                    {#if o?.anbefalt}Neste: {o.anbefalt}{/if}
                  </small>
                {/if}
              </span>
              {#if erValgt(p)}<Ikon navn="hake" />{/if}
            </button>
            <button class="stjerne paa" onclick={() => veksleFavoritt(p)} aria-label="Fjern {parNavn(p)} fra favoritter">
              <Ikon navn="stjerne_fylt" str={20} />
            </button>
          </li>
        {/each}
      </ul>
    {/if}

    {#if andre.length}
      <button class="andre-knapp" onclick={() => (visAndre = !visAndre)} aria-expanded={visAndre}>
        <h3>Andre ({andre.length})</h3>
        <span class:snudd={visAndre}><Ikon navn="ned" str={18} /></span>
      </button>
      {#if visAndre}
        <ul>
          {#each andre as p (p.par)}
            <li>
              <button class="valg" class:valgt={erValgt(p)} onclick={() => velg(retning(p).id)}>
                <span class="tekst">
                  <strong>{erValgt(p) ? navn(retning(p)) : parNavn(p)}</strong>
                  {#if flereTyper}<small><Transport transport={p.transport} /></small>{/if}
                </span>
                {#if erValgt(p)}<Ikon navn="hake" />{/if}
              </button>
              <button class="stjerne" onclick={() => veksleFavoritt(p)} aria-label="Gjør {parNavn(p)} til favoritt">
                <Ikon navn="stjerne" str={20} />
              </button>
            </li>
          {/each}
        </ul>
      {/if}
    {/if}

    <button class="ny" onclick={() => (nyApen = true)}>
      <Ikon navn="pluss" str={18} /> Legg til strekning
    </button>

    {#if feil}<p class="feil">{feil}</p>{/if}
    <p class="hint">Tips: sveip sidelengs på strekningsnavnet for å snu retningen.</p>
  {/if}
</div>

<style>
  .slor {
    position: fixed;
    inset: 0;
    background: var(--slor);
    animation: inn 0.2s ease;
  }
  .ark {
    position: fixed;
    inset: auto 0 0 0;
    max-width: 520px;
    max-height: 90vh;
    max-height: 90dvh;
    margin: 0 auto;
    padding: 8px 16px calc(env(safe-area-inset-bottom) + 20px);
    overflow-y: auto;
    overscroll-behavior: contain;
    border-radius: 24px 24px 0 0;
    background: var(--flate);
    animation: opp 0.25s cubic-bezier(0.2, 0.8, 0.2, 1);
    outline: none;
    z-index: 10;
  }
  .hank {
    width: 40px;
    height: 5px;
    margin: 0 auto 8px;
    border-radius: 99px;
    background: var(--linje);
  }
  .topp {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  h2 {
    margin: 0;
    font-size: 18px;
  }
  h3 {
    margin: 16px 4px 4px;
    color: var(--dempet);
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }
  .rund {
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    border: 0;
    border-radius: 50%;
    background: var(--flate-2);
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    display: flex;
    align-items: center;
  }
  li + li {
    border-top: 1px solid var(--linje);
  }
  .auto {
    margin-top: 8px;
    border-bottom: 1px solid var(--linje);
  }
  .valg {
    flex: 1;
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
    min-height: 56px;
    padding: 8px 4px;
    border: 0;
    background: none;
    text-align: left;
  }
  .tekst {
    flex: 1;
    min-width: 0;
  }
  .tekst strong {
    display: block;
    overflow: hidden;
    font-weight: 550;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .tekst small {
    color: var(--dempet);
  }
  .valgt {
    color: var(--aksent);
  }
  .status {
    display: grid;
    place-items: center;
    width: 32px;
    height: 32px;
    flex: none;
    border-radius: 50%;
    background: var(--flate-2);
  }
  .status.knirkefritt {
    background: var(--ok-bg);
    color: var(--ok);
  }
  .status.knirk,
  .status.halvknirk {
    background: var(--warn-bg);
    color: var(--warn);
  }
  .status.innstilt {
    background: var(--bad-bg);
    color: var(--bad);
  }
  .status.ukjent {
    color: var(--dempet);
  }
  .status.laster {
    animation: puls 1.2s ease-in-out infinite;
  }
  .stjerne {
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    flex: none;
    border: 0;
    background: none;
    color: var(--dempet);
  }
  .stjerne.paa {
    color: #e0a100;
  }
  .andre-knapp {
    display: flex;
    align-items: center;
    justify-content: space-between;
    width: 100%;
    min-height: 44px;
    margin-top: 8px;
    padding: 0 4px 0 0;
    border: 0;
    border-top: 1px solid var(--linje);
    background: none;
    color: var(--dempet);
  }
  .andre-knapp h3 {
    margin: 0 4px;
  }
  .andre-knapp span {
    display: grid;
    transition: transform 0.2s;
  }
  .andre-knapp .snudd {
    transform: rotate(180deg);
  }
  .ny {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    width: 100%;
    min-height: 48px;
    margin-top: 12px;
    border: 1px dashed var(--linje);
    border-radius: 14px;
    background: none;
    color: var(--aksent);
    font-weight: 600;
  }
  .hint,
  .feil {
    margin: 12px 4px 0;
    color: var(--dempet);
    font-size: 13px;
  }
  .feil {
    color: var(--bad);
  }
  @keyframes opp {
    from {
      transform: translateY(100%);
    }
  }
  @keyframes inn {
    from {
      opacity: 0;
    }
  }
  @keyframes puls {
    50% {
      opacity: 0.4;
    }
  }
</style>
