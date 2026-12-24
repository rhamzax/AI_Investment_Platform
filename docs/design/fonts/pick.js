// Compare fonts on the approved pages. Not part of the app.
const g='https://fonts.googleapis.com/css2?display=swap&';
const F={
 now:['Now: Schibsted Grotesk','','','',''],
 franklin:['1. Franklin','family=Libre+Franklin:wght@400;500;600;700;800','"Libre Franklin"','"Libre Franklin"','800;-.035em'],
 caslon:['2. Caslon + Franklin','family=Libre+Caslon+Condensed:wght@400;500;600;700&family=Libre+Franklin:wght@400;500;600;700','"Libre Caslon Condensed"','"Libre Franklin"','600;-.015em'],
 archivo:['3. Archivo Narrowed','family=Archivo:wdth,wght@75..100,400..800','Archivo','Archivo','750;-.02em;80%'],
 atkinson:['4. Atkinson','family=Atkinson+Hyperlegible+Next:wght@400;500;600;700;800','"Atkinson Hyperlegible Next"','"Atkinson Hyperlegible Next"','700;-.03em']};
const st=document.head.appendChild(document.createElement('style')),ln=document.head.appendChild(document.createElement('link'));ln.rel='stylesheet';
const bar=document.body.appendChild(document.createElement('div'));bar.style.cssText='position:fixed;left:50%;translate:-50% 0;bottom:16px;z-index:99;display:flex;flex-wrap:wrap;gap:6px;justify-content:center;width:max-content;max-width:94vw;background:#000;border:1px solid #555;border-radius:16px;padding:8px;font:600 14px system-ui';
function set(k){const[,url,h,b,o]=F[k],[w,ls,wd]=o.split(';');history.replaceState(0,'','?font='+k);if(url)ln.href=g+url;
 st.textContent=url?`body,button,textarea,input,select{font-family:${b},sans-serif!important}h1,h2,h3,.big,.num,[data-display]{font-family:${h},serif!important;font-weight:${w}!important;letter-spacing:${ls}!important;${wd?`font-stretch:${wd}!important`:''}}`:'';
 [...bar.children].forEach(x=>{const on=x.dataset.k===k;x.style.background=on?'#ffcd33':'#222';x.style.color=on?'#000':'#fff';x.setAttribute('aria-pressed',on)});
 document.querySelectorAll('a[href$=".html"],a[href*=".html?"]').forEach(a=>a.href=a.getAttribute('href').split('?')[0].split('#')[0]+'?font='+k)}
for(const k in F){const x=bar.appendChild(document.createElement('button'));x.type='button';x.dataset.k=k;x.textContent=F[k][0];x.style.cssText='border:0;border-radius:10px;padding:0 14px;min-height:44px;font:inherit;cursor:pointer';x.onclick=()=>set(k)}
set(F[new URLSearchParams(location.search).get('font')]?new URLSearchParams(location.search).get('font'):'franklin');
