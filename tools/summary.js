// Rebuilds data/summary.json, the worst hour at every place for every question and winter,
// using the same ranking code the page uses.
const fs=require('fs'),path=require('path'),A=path.join(__dirname,'..');
const h=fs.readFileSync(A+'/index.html','utf8'),core=h.slice(h.indexOf('/*CORE*/'),h.indexOf('/*END*/'));
const S=new Function('FS','DIR',`const HR=36e5;${core}
const un=(b,T)=>{const u=Uint8Array.from(Buffer.from(b,'base64'));return new T(u.buffer)},dec=(b,m)=>Array.from(un(b,Int16Array),x=>x===-32768?null:x/m);
const RC=JSON.parse(FS.readFileSync(DIR+'/recent.json'));
for(const [k,r] of Object.entries(RC.s)){const [g,x]=k.split('_'),j=JSON.parse(FS.readFileSync(DIR+'/'+k+'.json')),m=g==='wind'||g==='wave'?10:100,cat=(f,fn)=>fn(j[f]).slice(0,RC.from).concat(fn(r[f])),o={v:cat('v',b=>dec(b,m))};
 if(m===10){o.g=cat('g',b=>dec(b,10));o.d=cat('d',b=>Array.from(un(b,Uint8Array),q=>q===255?null:q*2))}
 if(g==='cur'){o.f=j.f;o.e=j.e}D[g][x]=o;N=o.v.length}
const e=new Date((H0+N)*HR),last=e.getUTCFullYear()-(e.getUTCMonth()<9?1:0),S={};
for(const y of [0,...Array.from({length:last-2008},(_,i)=>2009+i)]){S[y]={};for(const K of Object.keys(Q)){if(K==='mine'||Q[K].wv)continue;S[y][K]={};for(const P of Object.keys(PL)){const r=rank(P,K,1,y);if(r.length){const x=at(P,r[0]);S[y][K][P]=[r[0],x.w,x.d,x.g,x.c,x.t,x.to,x.h,x.hd,x.hp]}}}}
return S`)(fs,A+'/data');
const p=Object.keys(S[0].over).length;if(p<13)throw Error('only '+p+' places have a worst case');
fs.writeFileSync(A+'/data/summary.json',JSON.stringify(S));console.log('Worst cases rebuilt for',p,'places and',Object.keys(S).length-1,'winters');
