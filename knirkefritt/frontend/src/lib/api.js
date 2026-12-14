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
export const hentStatistikk = (strekning, periode) =>
  kall(`api/statistikk?periode=${periode}${strekning ? `&strekning=${q(strekning)}` : ''}`);

const CACHE_FREMOVER = 'knirkefritt:fremover';

/** Som hentNaa: ved feil brukes siste lagrede svar, merket med `fraCache`. */
export async function hentFremover() {
  try {
    const data = await kall('api/fremover');
    localStorage.setItem(CACHE_FREMOVER, JSON.stringify(data));
    return { data, fraCache: false, feil: null };
  } catch (e) {
    let data = null;
    try {
      data = JSON.parse(localStorage.getItem(CACHE_FREMOVER));
    } catch {}
    return { data, fraCache: Boolean(data), feil: e.message };
  }
}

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
 *  - paa_vei: for sent å gå hjemmefra, men toget har ikke gått (om = minutter til avgang)
 */
export function gaaStatus(a, naa = new Date()) {
  const vanlig = minutterTil(a.gaa_senest, naa);
  const rask = minutterTil(a.gaa_senest_rask, naa);
  if (vanlig > 0) return { type: 'rolig', tid: klokke(a.gaa_senest), om: vanlig };
  if (rask > 0) return { type: 'skynd', tid: klokke(a.gaa_senest_rask), om: rask };
  if (rask === 0) return { type: 'naa', tid: klokke(a.gaa_senest_rask), om: 0 };
  return { type: 'paa_vei', tid: klokke(a.forventet_avgang), om: Math.max(0, minutterTil(a.forventet_avgang, naa)) };
}

export function gaaTekst(g) {
  if (g.type === 'naa') return 'Gå nå!';
  if (g.type === 'paa_vei') return g.om > 0 ? `Toget går om ${g.om} min` : 'Toget går nå';
  const om = g.om <= 60 ? ` · om ${g.om} min` : '';
  return g.type === 'skynd' ? `Skynd deg · gå ${g.tid}${om}` : `Gå ${g.tid}${om}`;
}

// ---------- strekninger ----------

const q = encodeURIComponent;

export const sokStasjoner = (tekst) => kall(`api/sok?q=${q(tekst)}`);
export const forhandsvis = (fra, til) => kall(`api/forhandsvis?fra=${q(fra)}&til=${q(til)}`);
export const leggTilStrekning = (ny) => kall('api/strekninger', { method: 'POST', body: JSON.stringify(ny) });
export const slettStrekning = (id) => kall(`api/strekninger/${q(id)}`, { method: 'DELETE' });
export const hentOversikt = () => kall('api/oversikt');

/** Korte navn på transportmidlene, i fast rekkefølge. */
export const TRANSPORT = { rail: 'tog', metro: 'bane', tram: 'trikk', bus: 'buss', water: 'båt' };

/** Samme nøkkel som backend: tog uten suffiks, andre med («A|B|metro»). */
export const parNoekkel = (s) => {
  const grunn = [s.fra, s.til].sort().join('|');
  return !s.transport || s.transport === 'rail' ? grunn : `${grunn}|${s.transport}`;
};

/** Slår sammen en strekning og motsatt retning til ett par, i rekkefølgen de ble lagt til. */
export function grupperPar(strekninger) {
  const par = new Map();
  for (const s of strekninger) {
    const noekkel = parNoekkel(s);
    if (!par.has(noekkel)) par.set(noekkel, { par: noekkel, strekninger: [], favoritt: false, transport: s.transport ?? 'rail' });
    const p = par.get(noekkel);
    p.strekninger.push(s);
    p.favoritt ||= Boolean(s.favoritt);
  }
  return [...par.values()];
}

export const parNavn = (s) => `${s.fra_navn} ⇄ ${s.til_navn}`;

export const TRANGT = new Set(['staaplass', 'fullt']);

/** Knirkete tur: ståplass eller fullt, eller kort tog uten mye plass (samme regel som backend). */
export const erTrangt = (a) => Boolean(a.avvik) || TRANGT.has(a.belegg) || (a.kort_tog && a.belegg !== 'mye_plass');
/** Kort tog med mye plass: kan fortsatt anbefales, men er halvknirk. */
export const erHalvknirk = (a) => a.kort_tog && a.belegg === 'mye_plass';
/** Vy sitt varsel om kort tog. Det vises på avgangen, ikke som eget panel. */
export const erKortTogMelding = (m) => ['færre vogner', 'fewer carriages'].includes(m.tittel.trim().toLowerCase());

/** «Avvik», «Fullt», «Ståplass» eller «Kort tog» (til merket på avgangen; selve avviket står i teksten). */
export const trangTittel = (a) =>
  a.buss_for_tog ? 'Buss for tog' : a.avvik ? 'Avvik' : (({ fullt: 'Fullt', staaplass: 'Ståplass' })[a.belegg] ?? 'Kort tog');

/**
 * Merker listen. Knirkefri er den tidligste avgangen du rekker uten å løpe, som ikke er innstilt,
 * og der du får sitteplass. Tidligere avganger merkes «skynd» (du må skynde deg) eller «staaplass».
 * Gir `{ knirkefri, trangt, merke(a) }` der merke er 'knirkefritt', 'halvknirk', 'staaplass', 'skynd',
 * 'paa_vei' eller null. 'staaplass' dekker også kort tog uten mye plass.
 */
export function merkAvganger(liste, gangtid, naa = new Date()) {
  const rekkesRolig = (a) => !a.innstilt && minutterTil(a.gaa_senest, naa) > 0;
  const knirkefri = liste.find((a) => rekkesRolig(a) && !erTrangt(a)) ?? null;
  const trangt = knirkefri ? null : (liste.find(rekkesRolig) ?? null); // bare ståplass igjen
  const merke = (a) => {
    if (a === knirkefri) return erHalvknirk(a) ? 'halvknirk' : 'knirkefritt';
    if (a.innstilt) return null;
    if (knirkefri && a.forventet_avgang > knirkefri.forventet_avgang) return null;
    const g = gaaStatus(a, naa);
    if (g.type === 'paa_vei') return gangtid ? 'paa_vei' : null;
    if (erTrangt(a)) return 'staaplass';
    if (gangtid && (g.type === 'skynd' || g.type === 'naa')) return 'skynd';
    return null;
  };
  return { knirkefri, trangt, merke };
}
