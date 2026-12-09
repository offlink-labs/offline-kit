/* Test-only harness for the actual Safari app. Never included in production. */
(async () => {
  const results=[], errors=[], messages=[];
  const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
  const visible=el=>el && el.getClientRects().length && !el.disabled;
  let phase='startup';
  window.addEventListener('error',e=>errors.push(String(e.message).slice(0,300)));
  window.addEventListener('message',e=>{
    const iframe=document.querySelector('.offlink-reader iframe');
    if(iframe?.getAttribute('src') && e.source===iframe.contentWindow && e.origin===new URL(iframe.src).origin && e.data?.channel==='offlink-reader')messages.push(e.data);
    if(e.data?.attack)errors.push('Book script executed');
  });
  async function wait(test,label,ms=15000){
    const end=performance.now()+ms;
    while(performance.now()<end){const result=test();if(result)return result;await sleep(50);}
    throw new Error('Timed out: '+label);
  }
  async function button(text,scope=document){
    const node=await wait(()=>[...(scope||document).querySelectorAll('button')].find(el=>visible(el)&&(el.textContent.trim()===text||el.getAttribute('aria-label')===text)),text);
    node.click();await sleep(100);return node;
  }
  async function check(name,test){phase=name;await test();results.push({name,passed:true});}
  const reader=()=>document.querySelector('.offlink-reader');
  async function open(id,name){
    (await wait(()=>document.getElementById('catalog-item-'+id),'catalog item')).click();
    await button('Read book');
    await wait(()=>reader()?.open,'reader dialog');
    await wait(()=>messages.some(m=>m.type==='location'),'rendered location');
    if(!reader().getAttribute('aria-label').includes(name))throw new Error('Wrong book');
  }
  async function close(){await button('← Back to library',reader());await wait(()=>!reader(),'reader closed');messages.length=0;}
  async function saved(id){return (await fetch(`/api/items/${id}/reading-state`)).json();}
  const status=document.createElement('p');status.id='safari-test-status';status.textContent='Safari reader checks running…';document.body.append(status);
  try{
    if(!/Version\/[\d.]+.*Safari\//.test(navigator.userAgent)||/Chrome|Chromium/.test(navigator.userAgent))throw new Error('This validation requires Safari');
    await check('Open EPUB and render position',async()=>{
      await button('Library',document.querySelector('nav[aria-label="Main navigation"]'));
      await button('Read',document.querySelector('[aria-label="Library categories"]'));
      await open(1,'field.epub');
      await wait(()=>document.querySelector('.reader-progress')?.textContent.includes('Getting started'),'EPUB chapter');
    });
    await check('Separate reader origin',async()=>{
      const iframe=reader().querySelector('iframe');
      if(new URL(iframe.src).origin===location.origin)throw new Error('Reader shares the UI origin');
      if(iframe.contentDocument!==null)throw new Error('Reader DOM unexpectedly accessible');
    });
    await check('Page navigation',async()=>{
      const old=messages.filter(m=>m.type==='location').at(-1).location;
      await button('Next ›',reader());
      await wait(()=>messages.filter(m=>m.type==='location').at(-1).location!==old,'next page');
    });
    await check('Contents and chapter navigation',async()=>{
      await button('Contents',reader());await button('Trail notes',reader());
      await wait(()=>document.querySelector('.reader-progress').textContent.includes('Trail notes'),'chapter navigation');
    });
    await check('Bookmarks and theme',async()=>{
      await button('Bookmarks',reader());await button('Bookmark this location',reader());
      await wait(()=>[...reader().querySelectorAll('button')].some(el=>el.textContent==='Remove current bookmark'),'saved bookmark');
      await button('Reading appearance',reader());
      const select=reader().querySelector('select[aria-label="Theme"]');
      select.value='sepia';select.dispatchEvent(new Event('change',{bubbles:true}));
      await wait(()=>reader().classList.contains('theme-sepia'),'sepia theme');
      await button('Close panel',reader());
    });
    await check('Resume and persisted bookmarks',async()=>{
      await close();const state=await saved(1);
      if(!state.location||state.bookmarks.length!==1||state.preferences.theme!=='sepia')throw new Error('Reading state did not persist');
      const selected=document.querySelector('[aria-label="Library categories"] button[aria-pressed="true"]');
      if(selected?.textContent!=='Read')throw new Error('Category lost');
      if([...document.querySelectorAll('button')].some(b=>visible(b)&&b.textContent==='Continue reading'))throw new Error('Separate resume button remained visible');
      const open=document.querySelector('select.catalog-open[aria-label="Open field.epub with"]');
      if(!open?.querySelector('option[value="offline-kit"]'))throw new Error('Offline Kit reader option missing');
      open.value='offline-kit';open.dispatchEvent(new Event('change',{bubbles:true}));
      await wait(()=>document.querySelector('.reader-progress')?.textContent.includes('Trail notes'),'resumed chapter');
      if(!reader().classList.contains('theme-sepia'))throw new Error('Theme not restored');
    });
    await check('Book search and result navigation',async()=>{
      await button('Find',reader());const input=reader().querySelector('input');
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,'Compass');
      input.dispatchEvent(new Event('input',{bubbles:true}));await sleep(100);
      await button('Search book',reader());
      await wait(()=>reader().textContent.includes('2 matches'),'search matches');
      reader().querySelector('.reader-toc-item').click();
      await wait(()=>!reader().querySelector('.reader-panel'),'search result navigation');
    });
    await check('Calibre fallback action',async()=>{
      reader().querySelector('summary').click();await button('Open in Calibre',reader());
      await wait(()=>reader().textContent.includes('Opened in the external app.'),'Calibre handoff');
      await close();
    });
    await check('Open and render MOBI',async()=>{
      await open(2,'notes.mobi');await button('Find',reader());
      const input=reader().querySelector('input');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,'Compass');input.dispatchEvent(new Event('input',{bubbles:true}));await sleep(100);
      await button('Search book',reader());await wait(()=>reader().textContent.includes('1 matches'),'MOBI content search');await close();
    });
    await check('Damaged-book fallback',async()=>{
      document.getElementById('catalog-item-3').click();await button('Read book');
      await wait(()=>reader()?.textContent.includes('This book couldn’t be opened'),'damaged book error');
      if(![...reader().querySelectorAll('button')].some(b=>b.textContent==='Open in Calibre'))throw new Error('No fallback');
      await close();
    });
    await check('PDF remains external Preview',async()=>{
      document.getElementById('catalog-item-4').click();
      const select=await wait(()=>document.querySelector('[aria-label="Open guide.pdf with"]'),'PDF action');
      if([...document.querySelectorAll('button')].some(b=>visible(b)&&b.textContent==='Read book'))throw new Error('PDF offered embedded reader');
      select.value='preview';select.dispatchEvent(new Event('change',{bubbles:true}));
      await wait(()=>document.body.textContent.includes('Sent to the installed local app.'),'Preview handoff');
    });
    if(errors.length)throw new Error(errors.join('; '));
    status.textContent='Safari reader checks passed. You can close this test tab.';
    await fetch('/safari-result',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({passed:true,results,errors,user_agent:navigator.userAgent})});
  }catch(error){
    status.textContent='Safari reader validation failed: '+phase+' — '+error.message;
    await fetch('/safari-result',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({passed:false,phase,message:error.message,results,errors,user_agent:navigator.userAgent})});
  }
})();
