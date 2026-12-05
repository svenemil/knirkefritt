<script>
  import { onMount } from 'svelte';
  import Ikon from './Ikon.svelte';
  import { hentInnstillinger, velgStrekning } from './api.js';

  let { aktiv, lukk, valgt } = $props();

  let strekninger = $state([]);
  let feil = $state(null);
  let ark;

  onMount(async () => {
    ark?.focus();
    try {
      strekninger = (await hentInnstillinger()).strekninger;
    } catch (e) {
      feil = e.message;
    }
  });

  const erAuto = $derived(aktiv?.modus !== 'manuell');
  const navn = (s) => `${s.fra_navn} → ${s.til_navn}`;

  async function velg(id) {
    try {
      await velgStrekning(id);
      lukk();
      valgt();
    } catch (e) {
      feil = e.message;
    }
  }

  function snu() {
    const naa = strekninger.find((s) => s.id === aktiv?.strekning);
    const motsatt = naa && strekninger.find((s) => s.fra === naa.til && s.til === naa.fra);
    if (motsatt) velg(motsatt.id);
  }
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && lukk()} />

<div class="slor" onclick={lukk} aria-hidden="true"></div>
<div class="ark" role="dialog" aria-modal="true" aria-labelledby="ark-tittel" tabindex="-1" bind:this={ark}>
  <div class="hank" aria-hidden="true"></div>
  <div class="topp">
    <h2 id="ark-tittel">Velg strekning</h2>
    <button class="snu" onclick={snu} aria-label="Snu retning"><Ikon navn="snu" str={20} /></button>
  </div>

  <ul>
    <li>
      <button class="valg" class:valgt={erAuto} onclick={() => velg(null)}>
        <span>
          <strong>Auto</strong>
          <small>Følger pendlerprofilen din</small>
        </span>
        {#if erAuto}<Ikon navn="hake" />{/if}
      </button>
    </li>
    {#each strekninger as s (s.id)}
      <li>
        <button class="valg" class:valgt={!erAuto && aktiv?.strekning === s.id} onclick={() => velg(s.id)}>
          <span><strong>{navn(s)}</strong></span>
          {#if !erAuto && aktiv?.strekning === s.id}<Ikon navn="hake" />{/if}
        </button>
      </li>
    {/each}
  </ul>

  {#if feil}<p class="feil">{feil}</p>{/if}
  <p class="hint">Tips: sveip sidelengs på strekningsnavnet for å snu retningen.</p>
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
    margin: 0 auto;
    padding: 8px 16px calc(env(safe-area-inset-bottom) + 20px);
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
  .snu {
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    border: 0;
    border-radius: 50%;
    background: var(--flate-2);
  }
  ul {
    margin: 12px 0 0;
    padding: 0;
    list-style: none;
  }
  li:nth-child(n + 3) {
    border-top: 1px solid var(--linje);
  }
  li:first-child {
    margin-bottom: 8px;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--linje);
  }
  .valg {
    display: flex;
    align-items: center;
    justify-content: space-between;
    width: 100%;
    min-height: 56px;
    padding: 8px 4px;
    border: 0;
    background: none;
    text-align: left;
  }
  .valg strong {
    display: block;
    font-weight: 550;
  }
  .valg small {
    color: var(--dempet);
  }
  .valgt {
    color: var(--aksent);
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
</style>
