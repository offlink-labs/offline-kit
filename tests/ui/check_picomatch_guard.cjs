// Never execute an unbounded adversarial regex: assertions require compile-time rejection.
const assert = require('node:assert/strict');
const path = require('node:path');
const dir = path.resolve(process.argv[2]);
const p = require(dir);
const parse = require(path.join(dir, 'lib/parse'));
for (const pattern of ['+(*a)', '**/+(*a)', '+(*)', '*(a*)', '+(*?)', '*(?*a)', '+(a|aa)', 'a\\(b\\)']) {
  for (const f of [() => p(pattern), () => p.makeRe(pattern), () => p.parse(pattern),
    () => parse(pattern), () => parse.fastpaths(pattern, {})]) {
    assert.throws(f, /OFFLINE_KIT_UNSUPPORTED_GLOB/);
  }
}
assert.throws(() => p(['*.js', '+(*a)']), /OFFLINE_KIT_UNSUPPORTED_GLOB/);
assert.throws(() => p('*.js', {ignore: '+(*a)'}), /OFFLINE_KIT_UNSUPPORTED_GLOB/);
const globs = ['**/.env', '**/.env.*', '**/*.{crt,pem,key,p12,pfx,cer,der}', '**/.npmrc', '**/.yarnrc.yml', '**/.git/**'];
const matches = ['.env', 'src/.env.local', 'src/key.pem', 'src/.npmrc', 'src/.yarnrc.yml', 'src/.git/config'];
for (let i = 0; i < globs.length; i++) assert.equal(p(globs[i], {dot: true})(matches[i]), true);
assert.equal(p(globs, {dot: true})('src/App.tsx'), false);
console.log('Picomatch restriction and compatibility controls passed');
