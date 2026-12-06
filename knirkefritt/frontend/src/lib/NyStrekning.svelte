<script>
  import { onMount } from 'svelte';
  import Ikon from './Ikon.svelte';
  import Gangtid from './Gangtid.svelte';
  import StasjonSok from './StasjonSok.svelte';
  import { forhandsvis, hentInnstillinger, leggTilStrekning } from './api.js';

  let { avbryt, lagret } = $props();

  let fra = $state(null);
  let til = $state(null);
  let forh = $state(null);
  let sjekker = $state(false);
  let begge = $state(true);
  let favoritt = $state(true);
  let feil = $state(null);
  let lagrer = $state(false);
  let kjente = []; // eksisterende strekninger, for å foreslå gangtid du allerede har satt

  let gangFra = $state({ vanlig: 0, rask: null });
  let gangTil = $state({ vanlig: 0, rask: null });

  const kort = (s) => s?.navn.replace(/\s+stasjon$/i, '') ?? '';

  onMount(async () => {
    try {
      kjente = (await hentInnstillinger()).strekninger;
    } catch {}
  });

  function kjentGangtid(stasjon) {
    const s = kjente.find((k) => k.fra === stasjon?.id);
    return s ? { vanlig: s.gangtid_min, rask: s.gangtid_rask_min } : { vanlig: 0, rask: null };
  }

  $effect(() => {
    gangFra = kjentGangtid(fra);
  });
  $effect(() => {
    gangTil = kjentGangtid(til);
  });

  // Sjekk om det finnes direkte tog så snart begge stasjonene er valgt
  $effect(() => {
    const a = fra?.id;
    const b = til?.id;
    forh = null;
    if (!a || !b) return;
    if (a === b) {
      forh = { direkte: false, samme: true };
      return;
    }
    sjekker = true;
    forhandsvis(a, b)
      .then((svar) => {
        if (fra?.id === a && til?.id === b) forh = svar;
      })
      .catch((e) => (feil = e.message))
      .finally(() => (sjekker = false));
  });

  const kanLagre = $derived(Boolean(fra && til && forh?.direkte && !lagrer));

  async function lagre() {
    feil = null;
    lagrer = true;
    try {
      const svar = await leggTilStrekning({
        fra: { ...fra, gangtid_min: gangFra.vanlig, gangtid_rask_min: gangFra.rask },
        til: { ...til, gangtid_min: gangTil.vanlig, gangtid_rask_min: gangTil.rask },
        begge_retninger: begge,
        favoritt,
      });
      lagret(svar.strekning);
    } catch (e) {
      feil = e.message;
    } finally {
      lagrer = false;
    }
  }
</script>

<div class="topp">
  <button class="tilbake" onclick={avbryt}>Avbryt</button>
  <h2>Ny strekning</h2>
  <span></span>
</div>

<div class="skjema">
  <StasjonSok etikett="Fra" bind:valgt={fra} />
  <StasjonSok etikett="Til" bind:valgt={til} />

  {#if sjekker}
    <p class="forh">Sjekker direkte tog …</p>
  {:else if forh?.samme}
    <p class="forh nei">Fra og til må være to forskjellige stasjoner.</p>
  {:else if forh && !forh.direkte}
    <p class="forh nei">
      <Ikon navn="innstilt" str={18} />
      <span>Fant ingen direkte tog mellom {kort(fra)} og {kort(til)}. Reiser med bytte støttes ikke ennå.</span>
    </p>
  {:else if forh?.direkte}
    <div class="forh ja">
      <Ikon navn="ok" str={18} />
      <div>
        <strong>Direkte tog: {forh.linjer.join(', ')}</strong>
        <span>
          {forh.intervall_min ? `Hvert ${forh.intervall_min}. min · ` : ''}ca. {forh.reisetid_min} min
          {#if forh.neste.length}· neste {forh.neste.join(', ')}{/if}
        </span>
      </div>
    </div>
  {/if}

  {#if forh?.direkte}
    <Gangtid stasjon={kort(fra)} bind:vanlig={gangFra.vanlig} bind:rask={gangFra.rask} />
    {#if begge}
      <Gangtid stasjon={kort(til)} bind:vanlig={gangTil.vanlig} bind:rask={gangTil.rask} />
    {/if}

    <label class="bryter">
      <input type="checkbox" bind:checked={begge} />
      <span>Legg også til {kort(til)} → {kort(fra)}</span>
    </label>
    <label class="bryter">
      <input type="checkbox" bind:checked={favoritt} />
      <span>Favoritt <small>vises øverst i listen</small></span>
    </label>
  {/if}

  {#if feil}<p class="forh nei">{feil}</p>{/if}

  <button class="lagre" disabled={!kanLagre} onclick={lagre}>{lagrer ? 'Lagrer …' : 'Lagre'}</button>
</div>

<style>
  .topp {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
  }
  h2 {
    margin: 0;
    font-size: 18px;
  }
  .tilbake {
    justify-self: start;
    min-height: 44px;
    padding: 0 4px;
    border: 0;
    background: none;
    color: var(--aksent);
  }
  .skjema {
    display: flex;
    flex-direction: column;
    gap: 14px;
    margin-top: 12px;
  }
  .forh {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    margin: 0;
    padding: 12px;
    border-radius: 12px;
    background: var(--flate-2);
    color: var(--dempet);
    font-size: 14px;
  }
  .forh.ja {
    background: var(--ok-bg);
    color: var(--ok);
  }
  .forh.ja div {
    display: flex;
    flex-direction: column;
  }
  .forh.ja span {
    color: var(--fg);
  }
  .forh.nei {
    background: var(--warn-bg);
    color: var(--warn);
  }
  .bryter {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 44px;
  }
  .bryter input {
    width: 22px;
    height: 22px;
    accent-color: var(--aksent);
  }
  .bryter small {
    color: var(--dempet);
  }
  .lagre {
    min-height: 50px;
    border: 0;
    border-radius: 14px;
    background: var(--fg);
    color: var(--bg);
    font-weight: 650;
  }
  .lagre:disabled {
    opacity: 0.35;
  }
</style>
