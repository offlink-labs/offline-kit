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
        'first-run', 'start-here', 'add-your-first-file', 'onboarding', 'system-requirements', 'storage-compatibility',
        'installation', 'onboarding-troubleshooting', 'onboarding-recovery', 'first-run-checklist',
        'restore', 'cli-setup', 'commands',
      ] },
    ],
  })],
});
