#!/usr/bin/env python3
"""Build the GitHub Pages site for Emulsion Studio.

Takes the Claude artifact's index.html (the desktop app) and produces:
  site/index.html          desktop version (phones are sent to /mobile/)
  site/mobile/index.html   mobile version: phone layout everywhere, bottom tab bar,
                           section chips, hold-to-compare, share-sheet export
plus the RAW decoder, icons, web-app manifests and an offline service worker.

Usage: python3 build.py <artifact index.html> <libraw wasm> <icons dir> <out dir>
"""
import hashlib, json, os, shutil, sys

src, wasm, icons, out = sys.argv[1:5]
S = open(src, encoding='utf-8').read()


def rep(s, old, new, count=1):
    n = s.count(old)
    if n != count:
        raise SystemExit(f'anchor found {n}x (wanted {count}): {old[:70]!r}')
    return s.replace(old, new)


VIEWPORT = '<meta name="viewport" content="width=device-width,initial-scale=1">'

HEAD_COMMON = '''
<meta name="theme-color" content="#0c0c0d">
<meta name="description" content="Emulsion Studio: a GPU photo editor in your browser. RAW processing, smart masks, presets and film looks.">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="{title}">
<link rel="icon" type="image/png" sizes="192x192" href="{root}icons/icon-192.png">
<link rel="apple-touch-icon" href="{root}icons/apple-touch-icon.png">
<link rel="manifest" href="manifest.webmanifest">'''

# Export without the Claude save dialog: download on a computer, share sheet on a phone.
SAVE_OLD = (" const u=URL.createObjectURL(blob),isImg=blob.type.startsWith('image/');\n"
            " modal('Your export is ready',`${isImg?`<img class=\"prev\" src=\"${u}\" alt=\"Exported photo\">`:''}"
            "<p class=\"note\" style=\"margin:0\">${esc(name)} · ${(blob.size/1048576).toFixed(1)} MB. "
            "${isImg?'Right-click or long-press the image and choose Save Image.':'This view cannot save files directly; "
            "open the page in your browser to download it.'}</p>`);}\n")
SAVE_NEW = r""" const u=URL.createObjectURL(blob),isImg=blob.type.startsWith('image/');setTimeout(()=>URL.revokeObjectURL(u),300000);
 const dl=()=>{const a=document.createElement('a');a.href=u;a.download=name;document.body.append(a);a.click();a.remove();};
 let file=null;try{file=new File([blob],name,{type:blob.type||'application/octet-stream'});}catch(e){}
 const canShare=!!(file&&navigator.canShare&&navigator.canShare({files:[file]}));
 if(!matchMedia('(pointer:coarse)').matches){dl();toast('Downloaded '+name);return;}
 const d=modal('Your export is ready',`${isImg?`<img class="prev" src="${u}" alt="Exported photo">`:''}<p class="note" style="margin:0">${esc(name)} · ${(blob.size/1048576).toFixed(1)} MB</p>`,
  `${canShare?`<button class="btn pri" data-sh>${isImg?'Save to Photos / Share':'Share'}</button>`:''}<button class="btn${canShare?'':' pri'}" data-dl>Download</button>`);
 const sh=d.m.querySelector('[data-sh]');if(sh)sh.onclick=async()=>{try{await navigator.share({files:[file],title:name});d.close();}catch(e){if(e&&e.name!=='AbortError')toast('Sharing did not work here. Try Download');}};
 d.m.querySelector('[data-dl]').onclick=()=>{dl();d.close();};}
"""

SW_REG = '''<script>
if('serviceWorker' in navigator&&location.protocol==='https:')addEventListener('load',()=>navigator.serviceWorker.register('{root}sw.js',{{scope:'{root}'}}).catch(()=>{{}}));
</script>
'''

# ---------------------------------------------------------------- desktop
D = S
D = rep(D, VIEWPORT, VIEWPORT + HEAD_COMMON.format(title='Emulsion', root='') + '''
<script>/* phones go to the mobile version; ?desktop=1 keeps this one */
(function(){try{var q=new URLSearchParams(location.search);if(q.has('desktop'))sessionStorage.setItem('emulsion.desk','1');
else if(!sessionStorage.getItem('emulsion.desk')&&matchMedia('(max-width:640px) and (pointer:coarse)').matches)location.replace('mobile/');}catch(e){}})();
</script>''')
D = rep(D, SAVE_OLD, SAVE_NEW)
D = rep(D, '</body>', SW_REG.format(root='') + '</body>')

# ---------------------------------------------------------------- mobile
M = S
for q in ('(max-width:640px)', '(max-width:1120px)', '(max-width:900px)'):
    M = M.replace(q, '(min-width:0px)')
M = rep(M, VIEWPORT, '<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">'
        + HEAD_COMMON.format(title='Emulsion', root='../'))
M = rep(M, '<title>Emulsion Studio</title>', '<title>Emulsion Mobile</title>')
M = rep(M, "fetch('libraw-0221.wasm')", "fetch('../libraw-0221.wasm')")
M = rep(M, SAVE_OLD, SAVE_NEW)

MOBILE_CSS = r"""
/* ===== Emulsion Mobile ===== */
html,body{overscroll-behavior:none}
#app{grid-template-columns:minmax(0,1fr)!important;grid-template-rows:calc(48px + env(safe-area-inset-top,0px)) minmax(0,1fr) auto minmax(168px,37svh) calc(60px + env(safe-area-inset-bottom,0px))!important;grid-template-areas:"top" "center" "mrail" "panel" "mtabs"!important}
body[data-module=library] #app,body[data-mtab=looks] #app{grid-template-rows:calc(48px + env(safe-area-inset-top,0px)) minmax(0,1fr) 0 0 calc(60px + env(safe-area-inset-bottom,0px))!important}
body[data-mtab=looks][data-module=develop] #app{grid-template-rows:calc(48px + env(safe-area-inset-top,0px)) minmax(0,1fr) 0 minmax(200px,44svh) calc(60px + env(safe-area-inset-bottom,0px))!important}
#top{padding-top:env(safe-area-inset-top,0px);padding-left:max(10px,env(safe-area-inset-left,0px));padding-right:max(8px,env(safe-area-inset-right,0px))}
.brand b::after{content:"mobile";margin-left:6px;font:600 10px/1 Inter,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--acc2);vertical-align:3px}
#bVision{display:none!important}
#right .tools,#right .rfoot,#right #histo,#right #exif,#say{display:none!important}
#vbar{height:44px}
#lib .grid{grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:8px;padding:10px}#vbar .stars,#vbar #visSel{display:none}
#mrail{grid-area:mrail;display:flex;gap:6px;overflow-x:auto;padding:8px 10px;background:var(--c1);border-top:1px solid var(--ln);scrollbar-width:none;-webkit-overflow-scrolling:touch}
#mrail::-webkit-scrollbar{display:none}
#mrail button{flex:none;height:32px;padding:0 14px;border-radius:16px;background:var(--c2);color:var(--ink2);font-size:13.5px;font-weight:500;white-space:nowrap;border:1px solid var(--c3);display:inline-flex;align-items:center;gap:6px}
#mrail button.on{background:var(--ink);color:#111;border-color:var(--ink)}
#mrail button.ed::after{content:"";width:6px;height:6px;border-radius:50%;background:var(--acc)}
body:not([data-module=develop]) #mrail,body:not([data-mtab=edit]) #mrail,body[data-tool]:not([data-tool=edit]) #mrail{display:none!important}
#pEdit>.mhide{display:none!important}
#pEdit.msingle>.sec>summary{position:sticky;top:0;z-index:2;background:var(--c1)}
#mtabs{grid-area:mtabs;display:flex!important;padding-bottom:env(safe-area-inset-bottom,0px)}
#mtabs button{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;color:var(--ink3);font-size:11.5px;font-weight:500;min-width:0}
#mtabs button.on{color:var(--ink)}#mtabs button.on svg{color:var(--acc)}
.mcmp{position:absolute;left:50%;top:12px;transform:translateX(-50%);z-index:7;padding:5px 12px;border-radius:14px;background:rgba(12,12,13,.78);backdrop-filter:blur(6px);font-size:12.5px;font-weight:600;pointer-events:none}
body.mholding #vstate{display:none!important}
.mhint{position:absolute;left:50%;bottom:12px;transform:translateX(-50%);z-index:6;padding:6px 12px;border-radius:14px;background:rgba(12,12,13,.72);font-size:12.5px;color:var(--ink2);pointer-events:none;white-space:nowrap;transition:opacity .4s}
.msheet{display:flex;flex-direction:column;gap:2px;margin:-6px -8px}
.msheet button,.msheet a{display:flex;align-items:center;gap:14px;min-height:50px;padding:0 10px;border-radius:9px;color:var(--ink);text-decoration:none;font-size:15px;text-align:left}
.msheet button:active,.msheet a:active{background:var(--c3)}
.msheet svg{color:var(--ink2);flex:none}
.msheet small{display:block;color:var(--ink3);font-size:12.5px;margin-top:1px}
.msheet hr{border:0;border-top:1px solid var(--ln);margin:4px 0}
.modal{align-items:end;padding:0}
.modal .dlg{border-radius:16px 16px 0 0;width:100%;max-height:88svh;padding-bottom:env(safe-area-inset-bottom,0px);border-bottom:0}
"""
M = rep(M, '</style>\n</head>', MOBILE_CSS + '</style>\n</head>')

MOBILE_JS = r"""
/* ================= Emulsion Mobile: tab bar, section chips, hold to compare ================= */
const MDOTS='<svg class="ic" width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><circle cx="5" cy="12" r="1.8" fill="currentColor"/><circle cx="12" cy="12" r="1.8" fill="currentColor"/><circle cx="19" cy="12" r="1.8" fill="currentColor"/></svg>';
const MTABS=[['photos','grid','Photos'],['presets','looks','Presets'],['edit','sliders','Edit'],['crop','crop','Crop'],['masks','mask','Masks'],['more','','More']];
let mSec=(()=>{try{return localStorage.getItem('emulsion.m.sec')||'Basic';}catch(e){return 'Basic';}})();
function mActive(){const b=document.body.dataset;if(b.module!=='develop')return 'photos';if(b.mtab==='looks')return 'presets';if(b.mtab==='hist')return 'more';
 const t=A.tool;return t==='crop'?'crop':t==='mask'?'masks':(t==='retouch'||t==='layers'||t==='lmask')?'more':'edit';}
function mSync(){const k=mActive();$$('#mtabs button').forEach(b=>b.classList.toggle('on',b.dataset.k===k));mRail();}
buildMTabs=function(){const t=$('#mtabs');t.innerHTML=MTABS.map(([k,i,l])=>`<button data-k="${k}" aria-label="${l}">${i?ic(i,21):MDOTS}<span>${l}</span></button>`).join('');
 t.onclick=e=>{const b=e.target.closest('button');if(!b)return;const k=b.dataset.k,bd=document.body.dataset;
  if(k==='photos'){setModule('library');return;}
  if(k==='more'){mMore();return;}
  if(k==='presets'){bd.mtab='looks';setModule('develop');return;}
  bd.mtab='edit';setModule('develop');setTool(k==='crop'?'crop':k==='masks'?'mask':'edit');};};
{const _sm=setModule;setModule=function(m){_sm(m);mSync();};const _st=setTool;setTool=function(t){_st(t);mSync();};}
/* one Develop section at a time, picked from a chip rail */
function mSecs(){return $$('#pEdit>details.sec');}
const mName=s=>{const t=s.querySelector('summary .ttl');return t?t.textContent.trim():'';};
function mRail(){const r=$('#mrail');if(!r||!$('#pEdit'))return;const secs=mSecs();if(!secs.length)return;
 const names=secs.map(mName);if(!names.includes(mSec)&&mSec!=='Smart')mSec=names.includes('Basic')?'Basic':names[0];
 const key=names.join('|')+'#'+secs.map(s=>s.classList.contains('edited')?1:0).join('')+'#'+mSec;
 if(r.dataset.key!==key){r.dataset.key=key;
  r.innerHTML=`<button data-s="Smart" class="${mSec==='Smart'?'on':''}">${ic('spark',14)}Smart</button>`+secs.map(s=>{const n=mName(s);return `<button data-s="${esc(n)}" class="${n===mSec?'on':''}${s.classList.contains('edited')?' ed':''}">${esc(n)}</button>`;}).join('');
  const on=r.querySelector('.on');if(on)on.scrollIntoView({inline:'nearest',block:'nearest'});}
 mApply();}
function mApply(){const p=$('#pEdit');if(!p)return;p.classList.add('msingle');
 for(const c of p.children){if(c.matches('details.sec')){const hit=mName(c)===mSec;c.classList.toggle('mhide',!hit);if(hit&&!c.open)c.open=true;}else c.classList.toggle('mhide',mSec!=='Smart');}}
function mPick(n){mSec=n;try{localStorage.setItem('emulsion.m.sec',n);}catch(e){}mRail();const r=$('#right');if(r)r.scrollTop=0;}
/* the More sheet */
function mMore(){const it=(k,i,l,s)=>`<button data-m="${k}">${i}<span>${l}${s?`<small>${s}</small>`:''}</span></button>`;
 const d=modal('More',`<div class="msheet">
  ${it('retouch',ic('remove',20),'Remove','Tap an object or brush to erase it')}
  ${it('layers',ic('layers',20),'Layers','Add text, shapes and images')}
  ${it('hist',ic('hist',20),'History and snapshots')}
  <hr>
  ${it('prev',ic('copy',20),'Copy previous photo’s edit')}
  ${it('reset',ic('reset',20),'Reset all edits')}
  ${it('vision',ic('eye',20),'Vision and colour settings')}
  <hr>
  ${it('install',ic('device',20),'Install on this phone','Full-screen app with its own icon, works offline')}
  <a href="../?desktop=1">${ic('panel',20)}<span>Desktop version<small>The full studio for laptops and tablets</small></span></a>
 </div>`);
 d.m.querySelector('.msheet').onclick=e=>{const b=e.target.closest('button[data-m]');if(!b)return;const k=b.dataset.m,bd=document.body.dataset;d.close();
  if(k==='retouch'||k==='layers'){bd.mtab='edit';setModule('develop');setTool(k);}
  else if(k==='hist'){bd.mtab='hist';setModule('develop');}
  else if(k==='prev')$('#bPrevS').click();else if(k==='reset')$('#bReset').click();
  else if(k==='vision')visionDlg();else if(k==='install')appDlg();};}
/* press and hold the photo to see the original */
function mHold(){const v=$('#viewer');let t=null,x0=0,y0=0,held=false,n=0;const badge=el('div','mcmp');badge.textContent='Original';badge.hidden=true;v.append(badge);
 const end=()=>{clearTimeout(t);t=null;if(held){held=false;A.before=0;badge.hidden=true;document.body.classList.remove('mholding');requestRender();renderBar();}};
 v.addEventListener('pointerdown',e=>{n++;if(n>1||A.module!=='develop'||A.tool!=='edit'||v.classList.contains('pick')||A.before){end();return;}
  x0=e.clientX;y0=e.clientY;t=setTimeout(()=>{t=null;held=true;A.before=1;badge.hidden=false;document.body.classList.add('mholding');requestRender();try{navigator.vibrate&&navigator.vibrate(8);}catch(x){}},320);});
 v.addEventListener('pointermove',e=>{if(t&&Math.hypot(e.clientX-x0,e.clientY-y0)>10){clearTimeout(t);t=null;}});
 for(const ev of['pointerup','pointercancel','pointerleave'])v.addEventListener(ev,()=>{n=Math.max(0,n-1);end();});
 let seen=false;try{seen=!!localStorage.getItem('emulsion.m.hint');}catch(e){}
 if(!seen){const h=el('div','mhint');h.textContent='Press and hold the photo to see the original';v.append(h);setTimeout(()=>{h.style.opacity=0;setTimeout(()=>h.remove(),500);try{localStorage.setItem('emulsion.m.hint','1');}catch(e){}},5200);}}
function mobileInit(){const rail=el('nav');rail.id='mrail';rail.setAttribute('aria-label','Edit sections');$('#app').insertBefore(rail,$('#mtabs'));
 rail.onclick=e=>{const b=e.target.closest('button[data-s]');if(b)mPick(b.dataset.s);};
 let q=0;const mo=new MutationObserver(()=>{if(!q)q=requestAnimationFrame(()=>{q=0;mRail();});});
 const pe=$('#pEdit');if(pe)mo.observe(pe,{childList:true,subtree:true,attributes:true,attributeFilter:['class']});
 mHold();}
mobileInit();
"""
M = rep(M, '\nboot();\n}', '\n' + MOBILE_JS + '\nboot().finally(()=>{try{mSync();}catch(e){console.error(e);}});\n}')
M = rep(M, '</body>', SW_REG.format(root='../') + '</body>')

# ---------------------------------------------------------------- write
if os.path.exists(out):
    shutil.rmtree(out)
os.makedirs(out + '/mobile')
os.makedirs(out + '/icons')
open(out + '/index.html', 'w', encoding='utf-8').write(D)
open(out + '/mobile/index.html', 'w', encoding='utf-8').write(M)
shutil.copy(wasm, out + '/libraw-0221.wasm')
for f in os.listdir(icons):
    shutil.copy(os.path.join(icons, f), out + '/icons/' + f)
open(out + '/.nojekyll', 'w').write('')


def manifest(name, short, start, scope, root, mid):
    return json.dumps({
        'id': mid, 'name': name, 'short_name': short, 'start_url': start, 'scope': scope,
        'display': 'standalone', 'background_color': '#0c0c0d', 'theme_color': '#0c0c0d',
        'description': 'GPU photo editor with RAW processing, smart masks, presets and film looks.',
        'icons': [
            {'src': root + 'icons/icon-192.png', 'sizes': '192x192', 'type': 'image/png'},
            {'src': root + 'icons/icon-512.png', 'sizes': '512x512', 'type': 'image/png'},
            {'src': root + 'icons/icon-maskable-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'}]},
        indent=1)


open(out + '/manifest.webmanifest', 'w').write(manifest('Emulsion Studio', 'Emulsion', './?desktop=1', './', '', './'))
open(out + '/mobile/manifest.webmanifest', 'w').write(manifest('Emulsion Mobile', 'Emulsion', './', './', '../', './mobile/'))

ver = hashlib.sha256((D + M).encode()).hexdigest()[:10]
open(out + '/sw.js', 'w').write(f"""/* Emulsion offline cache. Pages: network first, so updates arrive. Everything else: cache first. */
const V='emulsion-{ver}';
const CORE=['./','./index.html','./mobile/','./mobile/index.html','./libraw-0221.wasm','./manifest.webmanifest','./mobile/manifest.webmanifest',
 './icons/icon-192.png','./icons/icon-512.png','./icons/apple-touch-icon.png'];
self.addEventListener('install',e=>{{e.waitUntil(caches.open(V).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting()));}});
self.addEventListener('activate',e=>{{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));}});
self.addEventListener('fetch',e=>{{const r=e.request;if(r.method!=='GET')return;const u=new URL(r.url);
 const page=r.mode==='navigate'||u.pathname.endsWith('.html')||u.pathname.endsWith('/');
 const ok=u.origin===location.origin||/fonts\\.(googleapis|gstatic)\\.com$/.test(u.hostname);if(!ok)return;
 if(page&&u.origin===location.origin){{e.respondWith(fetch(r).then(res=>{{const c=res.clone();caches.open(V).then(x=>x.put(r,c));return res;}}).catch(()=>caches.match(r,{{ignoreSearch:true}})));return;}}
 e.respondWith(caches.match(r).then(hit=>hit||fetch(r).then(res=>{{const c=res.clone();caches.open(V).then(x=>x.put(r,c));return res;}})));}});
""")
print('built', out, 'desktop', len(D), 'mobile', len(M), 'sw', ver)
