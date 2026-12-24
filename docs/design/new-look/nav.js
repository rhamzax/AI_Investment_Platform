const mark='<a class="mark" href="home.html"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 1.5 22.5 22h-6.2L12 13.2 7.7 22H1.5z"/><circle cx="12" cy="20" r="2.6" class="logo-dot"/></svg>Agentum</a>';
const items=[["Home","home.html",'<path d="M4 11 12 4l8 7v9h-5v-6H9v6H4z"/>'],["New test","home.html#idea",'<path d="M12 5v14M5 12h14"/>'],["Tests","strategy.html",'<path d="M4 17l5-6 4 3 7-8"/>'],["Account","#",'<circle cx="12" cy="8" r="4"/><path d="M4.5 20c1-4 4-5.5 7.5-5.5s6.500 1.500 7.500 5.500"/>']];
document.body.insertAdjacentHTML("afterbegin",'<a class="skip" href="#content">Skip to content</a>');
const here=document.body.dataset.page;
const link=(i,ic)=>`<a href="${i[1]}"${i[0]===here?' aria-current="page"':''}>${ic?`<svg viewBox="0 0 24 24" aria-hidden="true">${i[2]}</svg>`:''}${i[0]}</a>`;
document.querySelector(".top").innerHTML=mark+`<nav>${items.map(i=>link(i)).join("")}</nav><button class="mode" type="button" id="mode"></button>`;
const root=document.documentElement,name=()=>mode.textContent=root.dataset.theme==="light"?"Dark mode":"Light mode";name();mode.onclick=()=>{const l=root.dataset.theme!=="light";root.dataset.theme=l?"light":"dark";localStorage.theme=root.dataset.theme;name()};
document.body.insertAdjacentHTML("beforeend",`<nav class="tabs" aria-label="Main">${items.map(i=>link(i,1)).join("")}</nav>`);
// A repeatable uneven line that ends exactly where the numbers say it does.
function walk(seed,n,end,vol){let s=seed,r=()=>((s=(s*16807)%2147483647)/2147483647)-.5,v=[0];for(let i=1;i<n;i++)v.push(v[i-1]+r()*vol);const off=(end-v[n-1])/(n-1);return v.map((x,i)=>x+off*i)}
function draw(el,lines,h){const w=1000,all=lines.flatMap(l=>l.d).concat(0),lo=Math.min(...all),hi=Math.max(...all),y=v=>h-6-(v-lo)/(hi-lo)*(h-12);
 el.setAttribute("viewBox",`0 0 ${w} ${h}`);el.setAttribute("preserveAspectRatio","none");
 el.insertAdjacentHTML("beforeend",lines.map(l=>{const p=l.d.map((v,i)=>`${(i/(l.d.length-1)*w).toFixed(1)},${y(v).toFixed(1)}`).join(" L");return `<path d="M${p}" fill="none" style="stroke:${l.c}" stroke-width="${l.w}" stroke-linejoin="round" vector-effect="non-scaling-stroke"${l.dash?` stroke-dasharray="${l.dash}"`:""}/>`}).join(""))}
