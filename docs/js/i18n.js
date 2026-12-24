// Interface language: English by default, Polish on request. The choice is stored in the browser.
const KEY = 'lang';

function stored() {
  try { return localStorage.getItem(KEY); } catch { return null; } // storage may be blocked
}

const requested = new URLSearchParams(location.search).get('lang') ?? stored();
export const lang = requested === 'pl' ? 'pl' : 'en';
export const locale = lang === 'pl' ? 'pl-PL' : 'en-GB';

/** Picks the text for the current language. */
export const tr = (en, pl) => (lang === 'pl' ? pl : en);

/** Texts are resolved once, at load time, so switching reloads the page (the hash keeps the view). */
export function setLang(next) {
  try { localStorage.setItem(KEY, next); } catch { /* the URL parameter still works */ }
  const url = new URL(location.href);
  if (next === 'en') url.searchParams.delete('lang');
  else url.searchParams.set('lang', next);
  history.replaceState(null, '', url);
  location.reload();
}

/** Static HTML is in English; elements with data-pl (text) or data-pl-label (aria-label) carry the translation. */
export function translateDocument() {
  document.documentElement.lang = lang;
  if (lang !== 'pl') return;
  for (const el of document.querySelectorAll('[data-pl]')) el.textContent = el.dataset.pl;
  for (const el of document.querySelectorAll('[data-pl-label]')) el.setAttribute('aria-label', el.dataset.plLabel);
}
