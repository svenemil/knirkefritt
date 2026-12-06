<script>
  /** Belegg som tre små personer, som på perrongskiltene: én fylt = mye plass, tre = fullt. */
  let { belegg, tekst = false } = $props();

  const INFO = {
    mye_plass: { fylt: 1, navn: 'Mye plass' },
    faa_seter: { fylt: 2, navn: 'Få seter' },
    staaplass: { fylt: 3, navn: 'Ståplass' },
    fullt: { fylt: 3, navn: 'Fullt' },
  };
  const info = $derived(INFO[belegg]);
</script>

{#if info}
  <span class="belegg {belegg}" title={info.navn} aria-label="Belegg: {info.navn}">
    <span class="pers" aria-hidden="true">
      {#each [1, 2, 3] as i}<i class:fylt={i <= info.fylt}></i>{/each}
    </span>
    {#if tekst && belegg !== 'mye_plass'}<span>{info.navn.toLowerCase()}</span>{/if}
  </span>
{/if}

<style>
  .belegg {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    color: var(--dempet);
    white-space: nowrap;
  }
  .pers {
    display: inline-flex;
    align-items: flex-end;
    gap: 1.5px;
  }
  .pers i {
    display: block;
    width: 5px;
    height: 9px;
    border: 1.2px solid currentColor;
    border-radius: 3px 3px 1px 1px;
  }
  .pers i.fylt {
    background: currentColor;
  }
  .faa_seter {
    color: var(--warn);
  }
  .staaplass,
  .fullt {
    color: var(--bad);
  }
</style>
