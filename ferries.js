// What the ferries did on a date, in words. Used by index.html and dates.html. Data: data/ferries/days.json (tools/ferry_days.py)
(()=>{let F=null;const ready=fetch('data/ferries/days.json').then(r=>{if(!r.ok)throw 0;return r.json()}).then(j=>{F=j}).catch(()=>{});
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])),no=t=>`<span class="muted">${t}</span>`,hr=h=>`${h%12||12} ${h<12?'AM':'PM'}`,pc=s=>Math.round(100*s[1]/s[0]),and=a=>a.length<2?a.join(''):a.slice(0,-1).join(', ')+' and '+a.at(-1);
const badS=s=>s[1]>=6&&pc(s)>=Math.max(8,2.5*s[2]),badG=g=>g[1]>=4&&g[1]/g[0]>=.12,low=(a,k)=>a[0]<k*a[1];
const none=d=>no(!F?'The ferry records did not load.':d<F.tracks[0]?'No ferry records before 2015.':d>F.to?'No records yet. They arrive once a month.':'No ferry records for this date.');
function bad(r){const P=[];if(r.s&&badS(r.s))P.push(`SF Bay Ferry: ${pc(r.s)}% of trips ran more than 5 minutes late${r.s[3]?`, starting about ${hr(r.s[3])}`:''}. About ${r.s[2]}% is normal.`);
 if(r.g&&badG(r.g))P.push(`Golden Gate Ferry: ${r.g[1]} of ${r.g[0]} scheduled trips do not show in the ship positions.`);if(r.c&&low(r.c,.75))P.push(`Golden Gate Ferry: ${r.c[0]} trips. About ${r.c[1]} is normal.`);if(r.a&&low(r.a,.6))P.push(`Alcatraz ferry: ${r.a[0]} departures. About ${r.a[1]} is normal.`);return P}
function day(d){const r=F?.d[d];if(!r)return none(d);const P=bad(r),ok=[];if(r.s&&!badS(r.s))ok.push('SF Bay Ferry');if(r.g&&!badG(r.g)||r.c&&!low(r.c,.75))ok.push('Golden Gate Ferry');if(r.a&&!low(r.a,.6))ok.push('the Alcatraz ferry');
 if(ok.length){const t=`${and(ok)} ran close to normal.`;P.push(t[0].toUpperCase()+t.slice(1))}
 for(const[c,t,u]of r.w||[])P.push(`Golden Gate Ferry rider alert for ${c==='tide'?'tides':'weather'}: ${/^https:\/\//.test(u)?`<a href="${esc(u)}" target="_blank" rel="noopener">read it</a>`:esc(t)}.`);
 if(!P.length)return no(r.h?'Holiday service, so we cannot compare it with a normal day.':'No ferry records for this date.');return P.join(' ')}
// several days: name the worst ones
function span(L,say){if(L.length===1)return day(L[0]);const D=L.filter(d=>F?.d[d]&&(F.d[d].s||F.d[d].g||F.d[d].c||F.d[d].a));if(!D.length)return none(L.at(-1));const B=D.filter(d=>bad(F.d[d]).length);if(!B.length)return`Ran close to normal on ${D.length===1?'the one day':`all ${D.length} days`} with records.`;
 const w=d=>{const r=F.d[d];return Math.max(r.s?r.s[1]/r.s[0]:0,r.g?r.g[1]/r.g[0]:0,r.c?1-r.c[0]/r.c[1]:0,r.a?(1-r.a[0]/r.a[1])*.8:0)},x=B.reduce((a,b)=>w(b)>w(a)?b:a);return`${B.length} of ${D.length} days with records had unusual delays or missing trips. Worst was ${say(x)}. ${bad(F.d[x]).join(' ')}`}
window.FERRIES={ready,day,span}})();
