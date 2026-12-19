import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';

export default defineConfig({
  base: '/docs',
  integrations: [starlight({
    title: 'Offline Kit',
    favicon: '/favicon.png',
    ...(process.env.DOCS_EDITION === 'volume' && {
      pagefind: false,
      components: { Search: './src/VolumeSearch.astro' },
    }),
    sidebar: [
      { label: 'Handbook', items: [
        { label: 'Overview', link: '/' },
        'first-run', 'offline-rebuild', 'troubleshooting',
        'privacy', 'restore', 'search-coverage', 'local-chat', 'custom-maps', 'music', 'app-handoffs', 'commands', 'content-catalog', 'contributing', 'specialist-tests', 'map-operations',
        'release-acceptance', 'release-rollback', 'traffic-reporting',
      ] },
    ],
  })],
});
