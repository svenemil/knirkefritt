<script>
  import { onMount } from 'svelte';
  import Ikon from './Ikon.svelte';
  import { hentInnstillinger, lagreInnstillinger } from './api.js';
  import { tema, TEMAER } from './tema.svelte.js';

  const DAGER = ['Man', 'Tir', 'Ons', 'Tor', 'Fre', 'Lør', 'Søn'];

  let innst = $state(null);
  let mineTekst = $state([]); // «08:08, 08:38» per vindu
  let feil = $state(null);
  let lagret = $state(false);
  let lagrer = $state(false);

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
  });

  const navn = (s) => `${s.fra_navn} → ${s.til_navn}`;
  const stor = (t) => t.charAt(0).toUpperCase() + t.slice(1);

  function veksleDag(i) {
    const d = innst.pendling.dager;
    innst.pendling.dager = d.includes(i) ? d.filter((x) => x !== i) : [...d, i].sort();
    endret();
  }

  function endret() {
    lagret = false;
  }

  async function lagre() {
    feil = null;
    lagrer = true;
    try {
      innst.pendling.vinduer.forEach((v, i) => {
        v.mine_avganger = mineTekst[i]
          .split(/[\s,;]+/)
          .filter(Boolean)
          .map((t) => t.replace('.', ':').padStart(5, '0'));
      });
      await lagreInnstillinger(innst);
      lagret = true;
    } catch (e) {
      feil = e.message;
    } finally {
      lagrer = false;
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
  <h2>Pendlerprofil</h2>
  <p class="hjelp">Appen viser riktig strekning ut fra tid på døgnet. Utenfor tidsvinduene vises neste vindu, og i helgen strekningen du valgte sist.</p>

  {#each innst.pendling.vinduer as v, i}
    <section class="kort skjema">
      <h3>{stor(v.navn)}</h3>
      <label>
        <span>Strekning</span>
        <select bind:value={v.strekning} onchange={endret}>
          {#each innst.strekninger as s}
            <option value={s.id}>{navn(s)}</option>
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

  <h2>Gangtid til perrongen</h2>
  <p class="hjelp">Fra du går til du står på perrongen. Appen sier når du må gå, og når du må skynde deg. Tog du ikke rekker selv om du skynder deg, skjules.</p>
  <section class="kort skjema">
    {#each innst.strekninger as s}
      <div class="gangtid">
        <span>Til {s.fra_navn}<small>{navn(s)}</small></span>
        <div class="tempo">
          <span>Vanlig</span>
          <div class="teller">
            <button aria-label="Kortere vanlig gangtid til {s.fra_navn}" onclick={() => { s.gangtid_min = Math.max(0, s.gangtid_min - 1); s.gangtid_rask_min = Math.min(s.gangtid_rask_min ?? s.gangtid_min, s.gangtid_min); endret(); }}>−</button>
            <span><b>{s.gangtid_min}</b> min</span>
            <button aria-label="Lengre vanlig gangtid til {s.fra_navn}" onclick={() => { s.gangtid_min = Math.min(120, s.gangtid_min + 1); endret(); }}>+</button>
          </div>
        </div>
        <div class="tempo">
          <span>Skynder meg</span>
          <div class="teller">
            <button aria-label="Kortere gangtid til {s.fra_navn} når du skynder deg" onclick={() => { s.gangtid_rask_min = Math.max(0, (s.gangtid_rask_min ?? s.gangtid_min) - 1); endret(); }}>−</button>
            <span><b>{s.gangtid_rask_min ?? s.gangtid_min}</b> min</span>
            <button aria-label="Lengre gangtid til {s.fra_navn} når du skynder deg" onclick={() => { s.gangtid_rask_min = Math.min(s.gangtid_min, (s.gangtid_rask_min ?? s.gangtid_min) + 1); endret(); }}>+</button>
          </div>
        </div>
      </div>
    {/each}
  </section>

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
    <h3>Forsinkelse regnes som knirk fra</h3>
    <div class="teller">
      <button aria-label="Færre minutter" onclick={() => { innst.terskel_forsinkelse_min = Math.max(1, innst.terskel_forsinkelse_min - 1); endret(); }}>−</button>
      <span><b>{innst.terskel_forsinkelse_min}</b> min</span>
      <button aria-label="Flere minutter" onclick={() => { innst.terskel_forsinkelse_min += 1; endret(); }}>+</button>
    </div>
  </section>

  <button class="lagre" onclick={lagre} disabled={lagrer}>
    {#if lagret}<Ikon navn="hake" str={18} /> Lagret{:else}Lagre{/if}
  </button>
{/if}

{#if feil}<p class="feil">{feil}</p>{/if}

<p class="om">Knirkefritt v0.1 · Data fra Entur</p>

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
  .hjelp {
    margin: -2px 0 8px;
    color: var(--dempet);
    font-size: 14px;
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
  }
  label span {
    color: var(--dempet);
    font-size: 13px;
  }
  .rad {
    display: flex;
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

  .gangtid {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .tempo {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    color: var(--dempet);
    font-size: 15px;
  }
  .tempo .teller span {
    color: var(--fg);
  }
  .gangtid + .gangtid {
    padding-top: 12px;
    border-top: 1px solid var(--linje);
  }
  .gangtid > span {
    display: flex;
    flex-direction: column;
    font-weight: 550;
  }
  .gangtid small {
    color: var(--dempet);
    font-size: 13px;
    font-weight: 400;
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

  .lagre {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    width: 100%;
    min-height: 50px;
    margin-top: 20px;
    border: 0;
    border-radius: 14px;
    background: var(--fg);
    color: var(--bg);
    font-weight: 650;
  }
  .lagre:disabled {
    opacity: 0.6;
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
