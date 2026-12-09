const resultUrl = new URL('result', document.currentScript.src);
/* Executed only on the disposable loopback fixture; no production UI assets use this. */
const button = document.querySelector('button');
const status = document.querySelector('[role="status"]');
const audio = document.querySelector('audio');
const matrix = [];
let tracks;

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
async function waitFor(condition, message, timeout = 5000) {
  const deadline = performance.now() + timeout;
  while (!condition()) {
    if (audio.error) throw new Error('HTMLMediaElement error ' + audio.error.code);
    if (performance.now() >= deadline) throw new Error(message);
    await sleep(15);
  }
}
async function json(path, options) {
  const response = await fetch(path, {cache: 'no-store', ...options});
  if (!response.ok) throw new Error(path + ' returned ' + response.status);
  return response.json();
}
async function oneRun(track) {
  const start = performance.now();
  audio.src = '/api/music/tracks/' + track.track_id + '/audio';
  audio.load();
  let onPlaying;
  let timer;
  const playing = new Promise((resolve, reject) => {
    onPlaying = () => resolve(performance.now() - start);
    audio.addEventListener('playing', onPlaying, {once: true});
    timer = setTimeout(() => reject(new Error('no playing event')), 6000);
  });
  try {
    const [, latency] = await Promise.all([audio.play(), playing]);
    await waitFor(() => !audio.paused && audio.currentTime > 0.12, 'media clock did not advance');
    const duration = audio.duration;
    if (!Number.isFinite(duration) || Math.abs(duration - 4) > 0.3) throw new Error('incorrect browser duration');
    audio.currentTime = 2;
    await waitFor(() => !audio.seeking && audio.currentTime > 2.12, 'media clock did not advance after seek');
    return {start_ms: Math.round(latency * 10) / 10, duration_s: duration, after_seek_s: audio.currentTime};
  } finally {
    clearTimeout(timer);
    audio.removeEventListener('playing', onPlaying);
    audio.pause();
    audio.removeAttribute('src');
    audio.load();
  }
}
async function prepare() {
  const session = await json('/api/session');
  await json('/api/music/scan', {method: 'POST', headers: {'X-CSRF-Token': session.csrf_token}});
  let scan;
  for (let i = 0; i < 300; i++) {
    scan = await json('/api/music/scan');
    if (scan.state !== 'running') break;
    await sleep(100);
  }
  if (scan.state !== 'completed') throw new Error('scan failed');
  tracks = (await json('/api/music/tracks?limit=48')).items;
  if (tracks.length !== 7) throw new Error('expected seven fixture formats');
  button.disabled = false;
  status.textContent = 'Ready to check seven test recordings.';
}
button.addEventListener('click', async () => {
  button.disabled = true;
  // The initial play() runs inside a real user gesture, including in Safari.
  for (const track of tracks) {
    status.textContent = 'Checking ' + track.title;
    const entry = {format: track.title, codec: track.codec, mime: track.mime,
      api_playable: track.playable, can_play_type: audio.canPlayType(track.mime), runs: []};
    try {
      if (!track.playable) throw new Error('catalog did not recognize the generated audio');
      for (let run = 0; run < 3; run++) entry.runs.push(await oneRun(track));
    } catch (error) {
      entry.error = String(error).slice(0, 200);
    }
    matrix.push(entry);
  }
  await json(resultUrl.href, {method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({user_agent:navigator.userAgent, formats:matrix})});
  status.textContent = 'Completed';
});
prepare().catch(error => {status.textContent = String(error);});
