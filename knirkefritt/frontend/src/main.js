import { mount } from 'svelte';
import './app.css';
import App from './App.svelte';

const app = mount(App, { target: document.getElementById('app') });

// Service worker gir hurtigstart og offline-skall. Ikke bak HA-ingress,
// der adressen hører til Home Assistant.
if ('serviceWorker' in navigator && !location.pathname.includes('/hassio_ingress/')) {
  navigator.serviceWorker.register('./sw.js').catch(() => {});
}

export default app;
