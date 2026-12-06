<script>
  import { onMount } from 'svelte';
  import Ikon from './Ikon.svelte';
  import Gangtid from './Gangtid.svelte';
  import StasjonSok from './StasjonSok.svelte';
  import Transport from './Transport.svelte';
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
  let transport = $state(null); // valgt transportmiddel når flere går direkte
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
    // Samme holdeplass og transportmiddel først (perrongen kan ligge et annet sted for buss enn tog)
    const s =
      kjente.find((k) => k.fra === stasjon?.id && (k.transport ?? 'rail') === transport) ??
      kjente.find((k) => k.fra === stasjon?.id);
    return s ? { vanlig: s.gangtid_min, rask: s.gangtid_rask_min } : { vanlig: 0, rask: null };
  }

  $effect(() => {
    gangFra = kjentGangtid(fra);
  });
  $effect(() => {
    gangTil = kjentGangtid(til);
  });

  // Sjekk hvilke transportmidler som går direkte, så snart begge holdeplassene er valgt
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
        if (fra?.id === a && til?.id === b) {
          forh = svar;
          transport = svar.transporter[0]?.transport ?? null;
        }
      })
      .catch((e) => (feil = e.message))
      .finally(() => (sjekker = false));
  });

  const info = $derived(forh?.transporter?.find((t) => t.transport === transport));
  const kanLagre = $derived(Boolean(fra && til && info && !lagrer));

  async function lagre() {
    feil = null;
    lagrer = true;
    try {
      const svar = await leggTilStrekning({
        fra: { ...fra, gangtid_min: gangFra.vanlig, gangtid_rask_min: gangFra.rask },
        til: { ...til, gangtid_min: gangTil.vanlig, gangtid_rask_min: gangTil.rask },
        begge_retninger: begge,
        transport,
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
    <p class="forh">Sjekker direkte avganger …</p>
  {:else if forh?.samme}
    <p class="forh nei">Fra og til må være to forskjellige holdeplasser.</p>
  {:else if forh && !forh.direkte}
    <p class="forh nei">
      <Ikon navn="innstilt" str={18} />
      <span>Fant ingen direkte avganger mellom {kort(fra)} og {kort(til)}. Skal du bytte underveis, legger du inn hver del som en egen strekning.</span>
    </p>
  {:else if forh?.direkte}
    {#if forh.transporter.length > 1}
      <div class="valg" role="radiogroup" aria-label="Transportmiddel">
        {#each forh.transporter as t (t.transport)}
          <button role="radio" aria-checked={transport === t.transport} class:valgt={transport === t.transport}
            onclick={() => (transport = t.transport)}>
            <Transport transport={t.transport} />
            <small>{t.intervall_min ? `hvert ${t.intervall_min}. min` : t.neste[0] ?? ''}</small>
          </button>
        {/each}
      </div>
    {/if}
    {#if info}
      <div class="forh ja">
        <Ikon navn="ok" str={18} />
        <div>
          <strong><Transport transport={info.transport} /> {info.linjer.join(', ')}</strong>
          <span>
            {info.intervall_min ? `Hvert ${info.intervall_min}. min · ` : ''}ca. {info.reisetid_min} min
            {#if info.neste.length}· {info.dag ? info.dag : 'neste'} {info.neste.join(', ')}{/if}
          </span>
        </div>
      </div>
    {/if}
    {#if forh.buss_for_tog}
      <p class="forh nei">
        <Ikon navn="knirk" str={18} />
        <span>
          Akkurat nå går det buss for tog{forh.buss_for_tog.length ? ` (${forh.buss_for_tog.join(', ')})` : ''}.
          Du kan legge til strekningen likevel.
        </span>
      </p>
    {/if}
  {/if}

  {#if info}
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
  .valg {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .valg button {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    min-width: 76px;
    min-height: 56px;
    padding: 8px 10px;
    border: 1px solid var(--linje);
    border-radius: 12px;
    background: none;
  }
  .valg button.valgt {
    border-color: var(--fg);
    background: var(--flate-2);
  }
  .valg small {
    color: var(--dempet);
    font-size: 12px;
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
