# Website handbook

The Starlight site builds from the release checkout’s Markdown guides and is mounted at `/docs/`. Run these commands from this directory with the kit’s pinned Node version and qualified npm.

```sh
npm ci --ignore-scripts
npm run build
npm run preview -- --host 127.0.0.1
```

To host the website, place the contents of `dist/` under the web server’s `/docs/` path. Set Astro’s `site` option when the production origin is known to generate a sitemap. Pagefind runs entirely in the browser and indexes the static build.

Edit the original guides listed in `prepare.py`. The website includes reader-facing guides and renders links to internal project records as plain text. The volume build uses the same Starlight pages, preserves the reviewed kit references, rewrites navigation for file URLs, and packages its search index as a classic script. See [the volume build and release gate](../manual/README.md).
