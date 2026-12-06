<script>
  import { sokStasjoner } from './api.js';
  import Transport from './Transport.svelte';

  /** Søkefelt for holdeplasser. `valgt` blir { id, navn, sted, transporter } når du har valgt en. */
  let { etikett, valgt = $bindable(null), plassholder = 'Søk etter stasjon eller holdeplass' } = $props();

  let tekst = $state(valgt?.navn ?? '');
  let treff = $state([]);
  let apen = $state(false);
  let feil = $state(null);
  let tidtaker;

  function skriv() {
    valgt = null;
    clearTimeout(tidtaker);
    if (tekst.trim().length < 2) {
      treff = [];
      return;
    }
    tidtaker = setTimeout(async () => {
      try {
        treff = await sokStasjoner(tekst);
        feil = null;
        apen = true;
      } catch (e) {
        feil = e.message;
      }
    }, 250);
  }

  function velg(s) {
    valgt = s;
    tekst = s.navn.replace(/\s+stasjon$/i, '');
    treff = [];
    apen = false;
  }
</script>

<label class="felt">
  <span>{etikett}</span>
  <input
    type="search"
    autocomplete="off"
    placeholder={plassholder}
    bind:value={tekst}
    oninput={skriv}
    onfocus={() => (apen = true)}
    class:ok={valgt}
  />
</label>
{#if apen && treff.length}
  <ul class="treff" role="listbox" aria-label="Stasjoner">
    {#each treff as s (s.id)}
      <li>
        <button role="option" aria-selected="false" onclick={() => velg(s)}>
          <span class="navn">
            {s.navn.replace(/\s+stasjon$/i, '')}
            {#if s.sted}<small>{s.sted}</small>{/if}
          </span>
          <span class="typer">{#each s.transporter as t}<Transport transport={t} />{/each}</span>
        </button>
      </li>
    {/each}
  </ul>
{:else if apen && tekst.trim().length >= 2 && !valgt && !treff.length && !feil}
  <p class="tom">Ingen holdeplasser med det navnet</p>
{/if}
{#if feil}<p class="tom feil">{feil}</p>{/if}

<style>
  .felt {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .felt span {
    color: var(--dempet);
    font-size: 13px;
  }
  input {
    width: 100%;
    min-height: 44px;
    padding: 0 12px;
    border: 1px solid var(--linje);
    border-radius: 10px;
    background: var(--bg);
    font-size: 16px;
  }
  input.ok {
    border-color: var(--ok);
  }
  .treff {
    margin: 4px 0 0;
    padding: 4px;
    border: 1px solid var(--linje);
    border-radius: 12px;
    background: var(--bg);
    list-style: none;
  }
  .treff button {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    width: 100%;
    min-height: 44px;
    padding: 8px 10px;
    border: 0;
    border-radius: 8px;
    background: none;
    text-align: left;
  }
  .navn {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }
  .typer {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 4px;
  }
  .treff button:active {
    background: var(--flate-2);
  }
  .treff small,
  .tom {
    color: var(--dempet);
    font-size: 13px;
  }
  .tom {
    margin: 6px 2px 0;
  }
  .feil {
    color: var(--bad);
  }
</style>
