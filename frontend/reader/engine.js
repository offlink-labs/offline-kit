// Runs only inside an separate-origin sandbox. Never receives credentials or paths.
import {makeBook} from '../vendor/foliate-js/view.js'
const view = document.createElement('foliate-view')
document.body.append(view)
let initialized = false, searchVersion = 0
const send = (type, data = {}) => parent.postMessage({channel:'offlink-reader', type, ...data}, '*')
const flatten = (items, depth = 0) => (items || []).flatMap(item => [
    {label:String(item.label || 'Chapter').slice(0,300), href:item.href, depth},
    ...flatten(depth < 8 ? item.subitems : [], depth + 1),
]).slice(0,1000)
function keys(event) {
    if (event.altKey || event.ctrlKey || event.metaKey || /INPUT|TEXTAREA|SELECT/.test(event.target?.tagName)) return
    if (event.key === 'ArrowRight' || event.key === 'PageDown') { event.preventDefault(); void view.next() }
    if (event.key === 'ArrowLeft' || event.key === 'PageUp') { event.preventDefault(); void view.prev() }
    if (event.key === 'Escape') send('focus-controls')
}
document.addEventListener('keydown', keys)
view.addEventListener('load', event => {
    const doc = event.detail.doc
    doc.addEventListener('keydown', keys)
    // Remove active/navigating elements before interaction; CSP also blocks scripts and network.
    doc.querySelectorAll('script,iframe,object,embed,form,meta[http-equiv]').forEach(node => node.remove())
    doc.addEventListener('click', event => {
        const link = event.target.closest?.('a[href]')
        if (link && /^(?:https?:|\/\/|javascript:|data:)/i.test(link.getAttribute('href'))) {
            event.preventDefault(); event.stopImmediatePropagation(); send('notice', {message:'External links are disabled while reading offline.'})
        }
    }, true)
})
view.addEventListener('external-link', event => {event.preventDefault();send('notice',{message:'External links are disabled while reading offline.'})})
view.addEventListener('relocate', ({detail}) => send('location', {
    location:detail.cfi, fraction:detail.fraction || 0, chapter:String(detail.tocItem?.label || '').slice(0,300),
}))
function style(prefs) {
    const colors = {light:['#fafaf7','#20211e'],sepia:['#f4ecd9','#3b3025'],dark:['#202321','#eeeede']}
    const [background,color] = colors[prefs.theme] || colors.light
    document.body.style.background = background
    view.renderer.setAttribute('flow', prefs.flow === 'scrolled' ? 'scrolled' : 'paginated')
    view.renderer.setAttribute('max-inline-size', `${Math.max(440,Math.min(960,prefs.width || 720))}px`)
    view.renderer.setAttribute('max-column-count','1')
    view.renderer.setStyles(`html { color: ${color} !important; background: ${background} !important; font-size: ${Math.max(14,Math.min(32,prefs.fontSize || 20))}px !important; } body {color:inherit !important; background:transparent !important;} p,li,blockquote {line-height:${Math.max(1.2,Math.min(2.2,prefs.lineHeight || 1.6))} !important;} a {color:inherit;} img,svg {max-width:100%;} pre {white-space:pre-wrap;}`)
}
window.addEventListener('message', async event => {
    if (event.source !== parent || event.data?.channel !== 'offlink-reader') return
    const data = event.data
    try {
        if (data.type === 'open' && !initialized) {
            initialized = true
            const book = await makeBook(data.file)
            const sanitizedURLs = []
            for (const section of book.sections) {
                const originalLoad = section.load.bind(section)
                let safeURL
                section.load = async () => {
                    if (safeURL) return safeURL
                    const original = await originalLoad()
                    const response = await fetch(original)
                    const doc = new DOMParser().parseFromString(await response.text(), 'text/html')
                    doc.querySelectorAll('script,iframe,object,embed,form,meta[http-equiv],base').forEach(node => node.remove())
                    for (const node of doc.querySelectorAll('*')) {
                        for (const attribute of [...node.attributes]) {
                            if (/^on/i.test(attribute.name) || attribute.name === 'srcdoc' ||
                                (['src','href','xlink:href','action','srcset'].includes(attribute.name) && /^(?:https?:|\/\/|javascript:)/i.test(attribute.value.trim()))) node.removeAttribute(attribute.name)
                        }
                    }
                    safeURL = URL.createObjectURL(new Blob([doc.documentElement.outerHTML], {type:'text/html'}))
                    sanitizedURLs.push(safeURL)
                    return safeURL
                }
            }
            window.addEventListener('pagehide', () => sanitizedURLs.forEach(url => URL.revokeObjectURL(url)), {once:true})
            await view.open(book)
            style(data.preferences)
            send('ready', {toc:flatten(view.book.toc)})
            await view.init({lastLocation:data.location || undefined, showTextStart:true})
        } else if (data.type === 'preferences') style(data.preferences)
        else if (data.type === 'next') await view.next()
        else if (data.type === 'previous') await view.prev()
        else if (data.type === 'goto') await view.goTo(data.location)
        else if (data.type === 'search') {
            const version = ++searchVersion
            const results = []
            if (data.query.trim()) for await (const group of view.search({query:data.query.slice(0,200)})) {
                if (version !== searchVersion) return
                for (const result of group.subitems || (group.cfi ? [group] : [])) {
                    results.push({location:result.cfi, text:typeof result.excerpt === 'string' ? result.excerpt : Object.values(result.excerpt || {}).join('')})
                    if (results.length >= 100) break
                }
                if (results.length >= 100) break
            }
            else view.clearSearch()
            send('results', {results, version:data.version})
        }
    } catch { send('error', {message:'This book couldn’t be opened or navigated. Try Calibre; damaged or protected books may not be readable.'}) }
})
send('boot')
