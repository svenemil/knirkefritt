<script>
  /** Kort merkelapp for transportmiddel: tog, bane, trikk, buss eller båt. */
  import { TRANSPORT } from './api.js';

  let { transport } = $props();
</script>

{#if TRANSPORT[transport]}<span class="merkelapp {transport}">{TRANSPORT[transport]}</span>{/if}

<style>
  .merkelapp {
    display: inline-block;
    min-width: 3.6em;
    padding: 1px 6px;
    border-radius: 6px;
    color: #fff;
    font-size: 12px;
    font-weight: 650;
    line-height: 1.5;
    text-align: center;
    vertical-align: middle;
    white-space: nowrap;
  }
  .rail {
    background: #2f6fd6;
  }
  .metro {
    background: #d2691e;
  }
  .tram {
    background: #13857a;
  }
  .bus {
    background: #c43b3b;
  }
  .water {
    background: #7a4fc4;
  }
</style>
