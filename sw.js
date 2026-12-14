/* Keep installation lightweight; other assets are cached on demand. */
const CACHE="tipsyplay-v73";
const FILES=["./","styles.css?v=34","home.css?v=17","home.js?v=1","app.js?v=24","sounds.js?v=18","manifest.webmanifest","icons/icon-192.png","icons/icon-512.png","fonts/bricolage-grotesque-latin-opsz-normal.woff2"];
function isFirebase(url){return /firebaseio\.com|firebasedatabase\.app|firebaseapp\.com|googleapis\.com|gstatic\.com\/firebasejs|identitytoolkit|securetoken/i.test(url)}
function isAnalytics(url){return /googletagmanager\.com|google-analytics\.com|analytics\.google\.com/i.test(url)}
function isSpotImage(url){return /\/images\/spots\//.test(url)}
/* Split Decision clips and stills load on demand and are never cached here. */
function isVideo(url){return /\/assets\/video\//.test(url)}
function isHTML(req){
 if(req.mode==="navigate")return true;
 var accept=req.headers.get("accept")||"";
 var path="";
 try{path=new URL(req.url).pathname}catch(e){return false}
 return accept.indexOf("text/html")!==-1||/\.html$/.test(path)||/\/$/.test(path);
}
function versioned(req){try{return new URL(req.url).searchParams.has("v")}catch(e){return false}}
function put(req,res){if(res&&res.ok){var copy=res.clone();caches.open(CACHE).then(function(c){c.put(req,copy)})}return res}
self.addEventListener("install",function(e){e.waitUntil(caches.open(CACHE).then(function(c){return c.addAll(FILES)}).then(function(){return self.skipWaiting()}))});
self.addEventListener("activate",function(e){e.waitUntil(caches.keys().then(function(keys){return Promise.all(keys.filter(function(k){return k!==CACHE}).map(function(k){return caches.delete(k)}))}).then(function(){return self.clients.claim()}))});
self.addEventListener("fetch",function(e){
 if(e.request.method!=="GET")return;
 if(isFirebase(e.request.url)||isSpotImage(e.request.url)||isVideo(e.request.url)||isAnalytics(e.request.url))return;
 var url;try{url=new URL(e.request.url)}catch(err){return}
 if(url.origin!==self.location.origin)return;
 if(url.pathname.endsWith("/sw.js"))return;
 if(url.pathname.endsWith("/frenzy-word.php"))return;
 if(isHTML(e.request)){
  e.respondWith(fetch(e.request).then(function(res){return put(e.request,res)}).catch(function(){return caches.match(e.request).then(function(r){return r||new Response("Offline. Reconnect or reopen a previously visited page.",{status:503,headers:{"Content-Type":"text/plain; charset=utf-8"}})})}));
  return;
 }
 var ignore=versioned(e.request)?false:true;
 e.respondWith(caches.match(e.request,{ignoreSearch:ignore}).then(function(hit){
  if(hit)return hit;
  return fetch(e.request).then(function(res){return put(e.request,res)}).catch(function(){return caches.match(e.request,{ignoreSearch:ignore})});
 }));
});
