<script>
  import Ikon from './lib/Ikon.svelte';
  import Naa from './lib/Naa.svelte';
  import Statistikk from './lib/Statistikk.svelte';
  import Fremover from './lib/Fremover.svelte';
  import { hentFremover } from './lib/api.js';
  import Innstillinger from './lib/Innstillinger.svelte';
  import { tema } from './lib/tema.svelte.js';

  const FANER = [
    { id: 'naa', navn: 'Nå', ikon: 'naa' },
    { id: 'fremover', navn: 'Fremover', ikon: 'fremover' },
    { id: 'stat', navn: 'Statistikk', ikon: 'stat' },
    { id: 'innst', navn: 'Innstillinger', ikon: 'innst' },
  ];

  let fane = $state('naa');

  $effect(() => tema.bruk());

  // Fremover hentes også i bakgrunnen, så fanen kan få en prikk når det finnes varsler
  let fremover = $state(null);
  let fremoverFeil = $state(null);
  let fremoverFraCache = $state(false);
  async function oppdaterFremover() {
    const svar = await hentFremover();
    if (svar.data) fremover = svar.data;
    fremoverFeil = svar.feil;
    fremoverFraCache = svar.fraCache;
  }

  // «Endre pendlerprofil» i Fremover: bytt fane og rull til pendlerprofilen
  let hopp = $state(null);
  function tilPendlerprofil() {
    hopp = 'pendlerprofil';
    fane = 'innst';
  }
  function velgFane(id) {
    hopp = null;
    fane = id;
  }
  $effect(() => {
    oppdaterFremover();
    const id = setInterval(oppdaterFremover, 10 * 60 * 1000);
    return () => clearInterval(id);
  });
  $effect(() => {
    if (fane === 'fremover') oppdaterFremover();
  });
</script>

<main>
  {#if fane === 'naa'}
    <Naa />
  {:else if fane === 'fremover'}
    <Fremover data={fremover} feil={fremoverFeil} fraCache={fremoverFraCache} oppdater={oppdaterFremover} {tilPendlerprofil} />
  {:else if fane === 'stat'}
    <Statistikk />
  {:else}
    <Innstillinger {hopp} />
  {/if}
</main>

<nav aria-label="Hovedmeny">
  {#each FANER as f}
    <button class:aktiv={fane === f.id} aria-current={fane === f.id ? 'page' : undefined} onclick={() => velgFane(f.id)}>
      <span class="ikon">
        <Ikon navn={f.ikon} str={22} />
        {#if f.id === 'fremover' && fremover?.varsel}<i class="prikk" aria-label="varsler"></i>{/if}
      </span>
      <span>{f.navn}</span>
    </button>
  {/each}
</nav>

<style>
  main {
    max-width: 520px;
    margin: 0 auto;
    padding: calc(env(safe-area-inset-top) + 12px) 16px calc(env(safe-area-inset-bottom) + 96px);
  }

  nav {
    position: fixed;
    inset: auto 0 0 0;
    display: flex;
    justify-content: center;
    gap: 8px;
    padding: 6px 12px calc(env(safe-area-inset-bottom) + 6px);
    background: color-mix(in srgb, var(--bg) 88%, transparent);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border-top: 1px solid var(--linje);
  }

  nav button {
    flex: 0 1 140px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    min-height: 52px;
    padding: 6px 0;
    border: 0;
    border-radius: 12px;
    background: none;
    color: var(--dempet);
    font-size: 12px;
    font-weight: 500;
  }

  .ikon {
    position: relative;
    display: flex;
  }
  .prikk {
    position: absolute;
    top: -1px;
    right: -4px;
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--warn);
    box-shadow: 0 0 0 2px var(--bg);
  }

  nav button.aktiv {
    color: var(--fg);
  }
</style>
