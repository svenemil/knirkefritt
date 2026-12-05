import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

// base: './' gjør at alle stier er relative, slik at appen virker både
// på egen port og bak Home Assistant-ingress (/api/hassio_ingress/<token>/).
export default defineConfig({
  base: './',
  plugins: [svelte()],
  server: {
    proxy: { '/api': 'http://localhost:8099' },
  },
});
