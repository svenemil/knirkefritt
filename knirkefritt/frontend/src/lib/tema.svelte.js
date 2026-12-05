// Tema: 'auto' følger telefonen, 'lys' og 'mork' overstyrer.

const mq = matchMedia('(prefers-color-scheme: dark)');
let valg = $state(localStorage.getItem('tema') || 'auto');
let systemMork = $state(mq.matches);

function bruk() {
  const rot = document.documentElement;
  rot.dataset.tema = tema.mork ? 'mork' : 'lys';
  // La statuslinjen på telefonen få samme farge som appen
  const farge = getComputedStyle(rot).getPropertyValue('--bg').trim();
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', farge);
}

mq.addEventListener('change', (e) => {
  systemMork = e.matches;
  bruk();
});

export const TEMAER = [
  { id: 'auto', navn: 'Auto', ikon: 'auto' },
  { id: 'lys', navn: 'Lys', ikon: 'sol' },
  { id: 'mork', navn: 'Mørk', ikon: 'mane' },
];

export const tema = {
  get valg() {
    return valg;
  },
  set valg(v) {
    valg = v;
    localStorage.setItem('tema', v);
    bruk();
  },
  get mork() {
    return valg === 'mork' || (valg === 'auto' && systemMork);
  },
  get info() {
    return TEMAER.find((t) => t.id === valg);
  },
  neste() {
    const i = TEMAER.findIndex((t) => t.id === valg);
    this.valg = TEMAER[(i + 1) % TEMAER.length].id;
  },
  bruk,
};
