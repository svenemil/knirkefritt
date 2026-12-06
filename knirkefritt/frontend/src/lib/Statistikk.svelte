<script>
  import Ikon from './Ikon.svelte';
</script>

<h1>Statistikk</h1>
<section class="kort">
  <Ikon navn="stat" str={28} />
  <p><strong>Kommer i v0.6</strong></p>
  <p>Knirkefritt begynner da å lagre hver avgang. Etter et par uker ser du for eksempel:</p>
  <div class="eksempel" aria-hidden="true">
    <div><span>08:08</span><i style="--p: 55%"></i><b>55 %</b></div>
    <div><span>08:38</span><i style="--p: 90%"></i><b>90 %</b></div>
  </div>
  <p class="dempet">Andel avganger i rute, siste 20 hverdager</p>
</section>

<style>
  h1 {
    margin: 8px 0 16px;
    font-size: 20px;
  }
  .kort {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 28px 20px;
    border-radius: 16px;
    background: var(--flate);
    box-shadow: var(--skygge);
    color: var(--dempet);
    text-align: center;
  }
  .kort p {
    margin: 8px 0 0;
  }
  strong {
    color: var(--fg);
  }
  .eksempel {
    width: 100%;
    margin-top: 20px;
    opacity: 0.6;
  }
  .eksempel div {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 8px 0;
  }
  .eksempel i {
    flex: 1;
    height: 8px;
    border-radius: 99px;
    background: linear-gradient(to right, var(--ok) var(--p), var(--flate-2) var(--p));
  }
  .dempet {
    font-size: 13px;
  }
</style>
