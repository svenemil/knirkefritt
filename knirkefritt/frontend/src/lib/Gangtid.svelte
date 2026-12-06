<script>
  /** Gangtid til en stasjon: vanlig tempo og når du skynder deg. */
  let { stasjon, vanlig = $bindable(0), rask = $bindable(null), endret = () => {} } = $props();

  const raskVerdi = $derived(rask ?? vanlig);

  function settVanlig(v) {
    vanlig = Math.max(0, Math.min(120, v));
    if (raskVerdi > vanlig) rask = vanlig;
    endret();
  }
  function settRask(v) {
    rask = Math.max(0, Math.min(vanlig, v));
    endret();
  }
</script>

<div class="gangtid">
  <span class="tittel">Til {stasjon}</span>
  <div class="tempo">
    <span>Vanlig</span>
    <div class="teller">
      <button aria-label="Kortere vanlig gangtid til {stasjon}" onclick={() => settVanlig(vanlig - 1)}>−</button>
      <span><b>{vanlig}</b> min</span>
      <button aria-label="Lengre vanlig gangtid til {stasjon}" onclick={() => settVanlig(vanlig + 1)}>+</button>
    </div>
  </div>
  <div class="tempo">
    <span>Skynder meg</span>
    <div class="teller">
      <button aria-label="Kortere gangtid til {stasjon} når du skynder deg" onclick={() => settRask(raskVerdi - 1)}>−</button>
      <span><b>{raskVerdi}</b> min</span>
      <button aria-label="Lengre gangtid til {stasjon} når du skynder deg" onclick={() => settRask(raskVerdi + 1)}>+</button>
    </div>
  </div>
</div>

<style>
  .gangtid {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .tittel {
    font-weight: 550;
  }
  .tempo {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    color: var(--dempet);
    font-size: 15px;
  }
  .teller {
    display: flex;
    align-items: center;
    gap: 12px;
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
    color: var(--fg);
    text-align: center;
    white-space: nowrap;
  }
  .teller b {
    font-size: 20px;
  }
</style>
