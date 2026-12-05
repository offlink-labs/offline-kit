"""Measure actual Music rendering of a synthetic 10,000-track catalog in Chromium.

MUSIC_DIST can select an isolated production build; no recordings are required.
"""
from collections import Counter
from contextlib import closing
import json
import math
import platform
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from check_music_views_browser import fixture


def seed(app):
    with closing(app.state.music.connect()) as db, db:
        def rows():
            for i in range(10_000):
                title=f'Song {i:05d}'
                yield (f'synthetic-{i}', 'test-library', f'knowledge/music/fixture/{i}.wav', title,
                       f'Artist {i%32:02d}',f'Album {i%100:03d}',f'album-{i%100:03d}',0,0,
                       'fixture', 'audio/x-fixture-unsupported' if i==0 else 'audio/wav',1,'',i,12000)
        db.executemany('''INSERT INTO music_tracks(track_id,library_id,relative_path,title,artist,album,album_id,
            size_bytes,mtime_ns,sha256,mime,playable,reason,added_at,duration_ms) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',rows())
        db.execute('INSERT INTO music_fts SELECT track_id,title,artist,album FROM music_tracks')
        assert db.execute('SELECT COUNT(*) FROM music_tracks').fetchone()[0]==10_000


def main():
    with fixture(source_builder=None,prepare_app=seed) as url, sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        page=browser.new_page(http_credentials={'username':'kit','password':'fixture-only'},
                              viewport={'width':1440,'height':1000})
        requests=[]
        errors=[]
        page.on('request',lambda request:requests.append(urlsplit(request.url)))
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(url)
        page.get_by_role('navigation',name='Main navigation').get_by_role('button',name='Library',exact=True).click()
        page.get_by_role('group',name='Library categories').get_by_role('button',name='Music',exact=True).click()
        view=page.get_by_role('region',name='Music library')
        tabs=view.get_by_role('group',name='Music views')
        expect(view.locator('.music-songs li')).to_have_count(5)
        timings={'open':[], 'paginate':[], 'search':[]}
        request_counts=[]
        max_rows=0

        def observe(action,first,rows,kind,event='click'):
            nonlocal max_rows
            # Observe the real DOM at consecutive animation frames after the user's input.
            page.evaluate('''([label,count,event])=>{
              window.sample=null;
              document.addEventListener(event,()=>{
                const start=performance.now();
                function check(){
                  const rows=document.querySelectorAll('.music-view .music-songs>li');
                  if(rows.length===count && rows[0]?.querySelector('.music-title-button')?.textContent===label){
                    requestAnimationFrame(()=>window.sample=performance.now()-start);
                  }else requestAnimationFrame(check);
                }
                requestAnimationFrame(check);
              },{once:true,capture:true});
            }''',[first,rows,event])
            before=len(requests)
            action()
            page.wait_for_function('()=>Number.isFinite(window.sample)',timeout=6000)
            elapsed=page.evaluate('window.sample')
            queried=[u.path for u in requests[before:] if u.path.startswith('/api/music/')]
            assert queried==['/api/music/tracks'],queried
            request_counts.append(len(queried))
            rendered=view.locator('.music-songs>li').count()
            assert rendered<=24
            max_rows=max(max_rows,rendered)
            timings[kind].append(round(elapsed,2))

        observe(lambda:tabs.get_by_role('button',name='Songs',exact=True).click(),'Song 00000',24,'open')
        first=view.locator('.music-songs>li').first
        expect(first.get_by_role('button',name='Play Song 00000')).to_be_disabled()
        expect(first.get_by_text('This browser cannot play this audio format.')).to_be_visible()
        for page_number in range(1,9):
            observe(lambda:view.get_by_role('button',name='Next page').click(),f'Song {24*page_number:05d}',24,'paginate')
        for number in range(6200,6220):
            query=f'Song {number:05d}'
            observe(lambda:view.get_by_role('searchbox').fill(query),query,1,'search','input')
        assert not errors,errors
        assert all(request.hostname=='127.0.0.1' for request in requests)
        result={
            'browser':browser.version, 'os':platform.mac_ver()[0] or platform.release(), 'architecture':platform.machine(),
            'records':10_000,'viewport':[1440,1000],'storage':'Temporary generated catalog on host filesystem',
            'method':'Input event through matched DOM row and following animation frame, authenticated loopback UI on localhost',
            'page_size':24,'peak_rendered_song_rows':max_rows,'actions':{k:len(v) for k,v in timings.items()},
            'open_songs_ms':timings['open'][0],
            'pagination_p95_ms':sorted(timings['paginate'])[math.ceil(.95*len(timings['paginate']))-1],
            'search_p95_ms':sorted(timings['search'])[math.ceil(.95*len(timings['search']))-1],
            'music_api_requests_per_action':dict(Counter(request_counts)), 'external_requests':0,'page_errors':0,
            'unsupported_browser_mime':'Row showed the decoder reason and Play was disabled'
        }
        print(json.dumps(result,indent=2))
        browser.close()


if __name__=='__main__':
    main()
