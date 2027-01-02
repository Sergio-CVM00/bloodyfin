const shell='bloodyfin-shell-3', block=4194304;
self.addEventListener('install',e=>e.waitUntil((async()=>{
 const c=await caches.open(shell);
 await c.add(new Request('/',{cache:'reload'}));
 await self.skipWaiting()
})()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{
 for(const name of await caches.keys())if(/^(reserva|bloodyfin)-shell-/.test(name)&&name!==shell)await caches.delete(name);
 await self.clients.claim()
})()));
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url);
 if(u.origin!==self.location.origin)return;
 if(u.pathname==='/'&&e.request.mode==='navigate'){
   e.respondWith(page(e.request));return
 }
 if(u.pathname.startsWith('/still/')){e.respondWith(still(e.request));return}
 if(u.pathname==='/offline')e.respondWith(serve(e.request,u.searchParams.get('key')))
});
// A server that is unreachable through a VPN does not refuse: it stays silent. What is saved must open anyway.
async function page(request){
 const kept=await caches.match('/');if(!kept)return fetch(request);
 try{
   const got=await Promise.race([fetch(request),new Promise((_,fail)=>setTimeout(fail,4000))]);
   return got.status<500?got:kept
 }catch{return kept}
}
// Stills never change and are small: kept, so saved films show theirs with no connection.
async function still(request){
 const c=await caches.open('bloodyfin-stills'),had=await c.match(request);if(had)return had;
 const got=await fetch(request);if(got.ok)await c.put(request,got.clone());return got
}
async function serve(request,key){
 const db=await new Promise((ok,fail)=>{const r=indexedDB.open('reserva',1);r.onsuccess=()=>ok(r.result);r.onerror=()=>fail(r.error)});
 const read=k=>new Promise((ok,fail)=>{const r=db.transaction('videos').objectStore('videos').get(k);r.onsuccess=()=>ok(r.result);r.onerror=()=>fail(r.error)});
 const meta=await read(key);
 if(!meta?.blocks){db.close();return new Response(null,{status:404})}
 const size=meta.size,range=request.headers.get('range');
 const m=range&&/^bytes=(\d*)-(\d*)$/.exec(range);
 let start=0,end=size-1;
 if(m){
   if(m[1]){start=Number(m[1]);if(m[2])end=Math.min(end,Number(m[2]))}
   else start=Math.max(0,size-Number(m[2]))
 }
 if(start>end||(range&&!m)){
   db.close();return new Response(null,{status:416,headers:{'Content-Range':'bytes */'+size}})
 }
 const headers={'Accept-Ranges':'bytes','Content-Type':'video/mp4','Content-Length':String(end-start+1),'Cache-Control':'no-store'};
 if(m)headers['Content-Range']='bytes '+start+'-'+end+'/'+size;
 let offset=start,closed=false;
 const close=()=>{closed=true;db.close()};
 const stream=new ReadableStream({
   async pull(controller){
     try{
       const idx=Math.floor(offset/block),data=await read([meta.from||key,idx]);
       if(closed)return;
       const bytes=new Uint8Array(data,offset%block,Math.min(end-offset+1,data.byteLength-offset%block));
       if(!bytes.length)throw Error('Missing local data');
       offset+=bytes.length;controller.enqueue(bytes);
       if(offset>end){controller.close();close()}
     }catch(err){if(!closed){controller.error(err);close()}}
   },cancel:close
 });
 return new Response(stream,{status:m?206:200,headers})
}
