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
        'first-run', 'restore', 'cli-setup', 'commands',
      ] },
    ],
  })],
});
