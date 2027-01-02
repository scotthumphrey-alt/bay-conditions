// Runs in the background: downloads one day of Marine Cadastre AIS, keeps only the Bay, and reports progress
importScripts('fzstd.js');
// files before 2018 use these older ship type codes
const OLD={1001:30,1002:30,1003:70,1004:70,1012:60,1013:60,1014:60,1015:60,1016:70,1017:80,1019:37,1023:80,1024:80,1025:31};
const Y0=37.6,Y1=38.2,X0=-122.92,X1=-121.72;
onmessage=async e=>{const url=e.data;try{
 const r=await fetch(url);if(!r.ok)throw Error(r.status===404?'none':'net');
 const tot=+r.headers.get('content-length')||0,rd=r.body.getReader(),ships=new Map(),dec=new TextDecoder();let got=0,left=new Uint8Array(0),H=null,last=0,rows=0;
 const line=(b,s,n)=>{const p=dec.decode(b.subarray(s,n)).split(','),g=k=>H[k]===undefined?'':p[H[k]]||'';const la=+g('latitude'),lo=+g('longitude');if(!(la>Y0&&la<Y1&&lo>X0&&lo<X1))return;const t=Date.parse(g('base_date_time').replace(' ','T').replace(/Z?$/,'Z'))/6e4;if(!(t>0))return;rows++;
  const m=g('mmsi');let o=ships.get(m);if(!o)ships.set(m,o={i:[0,0,0,0,0],p:[],s:[]});['vessel_type','length','width','draft','cargo'].forEach((k,i)=>{let v=+g(k);if(!i)v=OLD[v]||v;if(v)o.i[i]=v});o.s.push([t,g('status')===''?-1:+g('status')]);const h=g('heading');o.p.push([t,la,lo,+g('sog')||0,+g('cog')||0,h===''||+h>=360?-1:+h])};
 // a quick look at the bytes before reading a line in full: ",-12" then ",37." or ",38."
 const scan=b=>{let s=0;const n=b.length;for(;;){const e=b.indexOf(10,s);if(e<0)break;if(!H){H={};dec.decode(b.subarray(s,e)).trim().split(',').forEach((k,i)=>H[k.trim().toLowerCase()]=i);if(H.longitude===undefined)throw Error('format')}
   else{let c=b.indexOf(44,s);c=b.indexOf(44,c+1);if(H.longitude===2&&H.latitude===3){if(b[c+1]===45&&b[c+2]===49&&b[c+3]===50){const d=b.indexOf(44,c+4);if(b[d+1]===51&&(b[d+2]===55||b[d+2]===56))line(b,s,e)}}else line(b,s,e)}
   s=e+1}return b.subarray(s,n)};
 const z=new fzstd.Decompress(c=>{let b=c;if(left.length){b=new Uint8Array(left.length+c.length);b.set(left);b.set(c,left.length)}left=scan(b).slice()});
 for(;;){const{done,value}=await rd.read();if(done)break;z.push(value);got+=value.length;const n=performance.now();if(n-last>200){last=n;postMessage({got,tot})}}
 z.push(new Uint8Array(0),true);if(left.length&&H)line(left,0,left.length);
 if(tot&&got<tot)throw Error('net');
 const out=[];let k=0;for(const o of ships.values()){o.p.sort((a,b)=>a[0]-b[0]);
  // keep a stopped ship about every ten minutes, and everything that moves
  const q=[];for(let i=0;i<o.p.length;i++){const a=q.at(-1),c=o.p[i],nx=o.p[i+1];if(a&&c[0]-a[0]<.2)continue;if(a&&nx&&nx[0]-a[0]<10&&c[3]<.3&&a[3]<.3&&Math.hypot((c[1]-a[1])*111200,(c[2]-a[2])*87800)<12)continue;q.push(c)}out.push({i:o.i,p:q,s:o.s.sort((a,b)=>a[0]-b[0]).filter((x,i,a)=>!i||x[1]!==a[i-1][1])})}
 // the same ship on two days joins up by this key, which never leaves the browser
 let n=0;for(const m of ships.keys()){let h=7;for(const c of m)h=(h*31+c.charCodeAt(0))>>>0;out[n++].q=h}
 postMessage({done:out,got})}catch(x){postMessage({err:/none|format/.test(x.message)?x.message:'net'})}};
