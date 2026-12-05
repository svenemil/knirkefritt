// Relative stier (uten innledende /) så appen virker bak HA-ingress.

async function kall(sti, valg = {}) {
  const svar = await fetch(sti, {
    ...valg,
    headers: { 'Content-Type': 'application/json', ...(valg.headers || {}) },
  });
  if (!svar.ok) {
    let melding = `Feil ${svar.status}`;
    try {
      const data = await svar.json();
      melding = Array.isArray(data.detail)
        ? data.detail.map((d) => d.msg.replace(/^Value error, /, '')).join('. ')
        : data.detail;
    } catch {}
    throw new Error(melding);
  }
  return svar.json();
}

const CACHE = 'knirkefritt:naa';

/** Henter status. Ved feil brukes siste lagrede svar, merket med `fraCache`. */
export async function hentNaa() {
  try {
    const data = await kall('api/naa');
    localStorage.setItem(CACHE, JSON.stringify(data));
    return { data, fraCache: false, feil: null };
  } catch (e) {
    return { data: lagretNaa(), fraCache: true, feil: e.message };
  }
}

export function lagretNaa() {
  try {
    return JSON.parse(localStorage.getItem(CACHE));
  } catch {
    return null;
  }
}

export const hentInnstillinger = () => kall('api/innstillinger');

export const lagreInnstillinger = (innst) =>
  kall('api/innstillinger', { method: 'PUT', body: JSON.stringify(innst) });

/** `null` betyr «Auto». */
export const velgStrekning = (id) =>
  kall('api/aktiv-strekning', { method: 'POST', body: JSON.stringify({ strekning: id }) });

export const klokke = (iso) =>
  new Date(iso).toLocaleTimeString('nb-NO', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Oslo' });

/** Hele minutter til `iso`, regnet som på en klokke (sekundene i «nå» teller ikke). */
export function minutterTil(iso, naa = new Date()) {
  const hel = new Date(naa);
  hel.setSeconds(0, 0);
  return Math.floor((new Date(iso) - hel) / 60000);
}

/**
 * Når må du gå til avgang `a`?
 *  - rolig:  du rekker det i vanlig tempo
 *  - skynd:  du rekker det bare hvis du skynder deg
 *  - naa:    gå med en gang
 */
export function gaaStatus(a, naa = new Date()) {
  const vanlig = minutterTil(a.gaa_senest, naa);
  const rask = minutterTil(a.gaa_senest_rask, naa);
  if (vanlig > 0) return { type: 'rolig', tid: klokke(a.gaa_senest), om: vanlig };
  if (rask > 0) return { type: 'skynd', tid: klokke(a.gaa_senest_rask), om: rask };
  return { type: 'naa', tid: klokke(a.gaa_senest_rask), om: 0 };
}

export function gaaTekst(g) {
  if (g.type === 'naa') return 'Gå nå!';
  const om = g.om <= 60 ? ` · om ${g.om} min` : '';
  return g.type === 'skynd' ? `Skynd deg · gå ${g.tid}${om}` : `Gå ${g.tid}${om}`;
}
