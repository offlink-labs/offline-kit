import {execFileSync} from 'node:child_process';
import {defineConfig} from 'vite';

export default defineConfig(({mode})=>({
  plugins: ['review', 'screen-review', 'brand-review'].includes(mode) ? [] : [{
    name: 'offline-reader',
    apply: 'build',
    buildStart() {
      execFileSync(process.execPath, ['reader/build.mjs'], {stdio: 'inherit'});
    },
  }],
  resolve:{dedupe:['react','react-dom']},
  // Review fixtures never enter the shipped desktop app.
  build:mode==='screen-review'?{outDir:'screen-review-dist',rollupOptions:{input:'screen-review.html',output:{inlineDynamicImports:true}}}:mode==='brand-review'?{outDir:'brand-review-dist',rollupOptions:{input:'brand-review.html'}}:mode==='review'?{outDir:'review-dist',rollupOptions:{input:'review.html'}}:undefined,
}));
