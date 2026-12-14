(function(){
if(!window.THREE){document.body.insertAdjacentHTML("beforeend","<p style='padding:80px 20px'>three.js gagal dimuat. Periksa koneksi lalu buka ulang.</p>");return}
var T=THREE,$=function(i){return document.getElementById(i)},R=function(a,b){return a+Math.random()*(b-a)},P=function(a){return a[(Math.random()*a.length)|0]},cl=function(v,a,b){return Math.max(a,Math.min(b,v))};
var dark=window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches,BG=dark?0x150f25:0xece7f6;
var cv=$("c"),rd=new T.WebGLRenderer({canvas:cv,antialias:true}),sc=new T.Scene(),cam=new T.PerspectiveCamera(34,1,.3,600);
rd.setPixelRatio(Math.min(window.devicePixelRatio||1,2));rd.shadowMap.enabled=true;rd.shadowMap.type=T.PCFSoftShadowMap;
sc.background=new T.Color(BG);sc.fog=new T.Fog(BG,200,420);
var hemi=new T.HemisphereLight(0xffffff,dark?0x2a2140:0xd9cfe8,dark?.75:.9);sc.add(hemi);
var mLamp=new T.MeshStandardMaterial({color:0xfff2c0,emissive:0xffd970,emissiveIntensity:0});
var sun=new T.DirectionalLight(0xffffff,dark?.55:.8);sun.position.set(14,26,16);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);
sun.shadow.bias=-.0004;sun.shadow.normalBias=.03;var sh=sun.shadow.camera;sh.left=-32;sh.right=32;sh.top=32;sh.bottom=-32;sh.near=1;sh.far=90;sun.target.position.set(0,0,-4);sc.add(sun);sc.add(sun.target);
function M(c,o){o=o||{};o.color=c;if(o.roughness===undefined)o.roughness=.7;return new T.MeshStandardMaterial(o)}
function mesh(g,m,x,y,z,par){var e=new T.Mesh(g,m);e.position.set(x,y,z);e.castShadow=true;e.receiveShadow=true;(par||sc).add(e);return e}
function box(w,h,d,m,x,y,z,par){return mesh(new T.BoxGeometry(w,h,d),m,x,y,z,par)}
var mDesk=M(dark?0x8c6a49:0xc9a37a),mCh=M(dark?0x4d4670:0x7a7296),mLid=M(0xaab2c6,{metalness:.3,roughness:.5}),mWh=M(0xffffff,{roughness:.9}),mWall=M(dark?0x3a3058:0xf4f0fb,{roughness:.95});
/* ruangan */
function floor(x,z,w,d,c,step){var cn=document.createElement("canvas");cn.width=cn.height=128;var g=cn.getContext("2d");g.fillStyle=c;g.fillRect(0,0,128,128);g.fillStyle="rgba(0,0,0,.13)";g.fillRect(0,0,128,3);g.fillRect(0,0,3,128);var t=new T.CanvasTexture(cn);t.wrapS=t.wrapT=T.RepeatWrapping;t.repeat.set(w/step,d/step);box(w,.1,d,M(0xffffff,{map:t,roughness:.85}),x,-.05,z)}
mesh(new T.PlaneGeometry(420,360),M(dark?0x1d1731:0xdcd4ea,{roughness:1}),0,-9.71,-4).rotation.x=-Math.PI/2;
floor(-10,-11.5,10,9,"#cdb08a",1);floor(0,-11.5,10,9,"#8a5a3c",.8);floor(10,-11.5,10,9,"#8fa6bd",1.4);
floor(0,-5.5,30,3,"#d9d5cf",1.2);floor(0,3,3,14,"#d9d5cf",1.2);floor(-8.25,3,13.5,14,"#7f9cc4",1.5);floor(8.25,3,13.5,14,"#86b89a",1.5);
var mGl=new T.MeshStandardMaterial({color:0x9fd6ff,transparent:true,opacity:.22,roughness:.1,depthWrite:false}),mFr=M(0x4a4f5e),mWood=M(0x8a6244);
var cCeo=M(0x6e2f45),cLob=M(0xe3a857),cMt=M(0x3f6f9f),cOch=M(0x3d5a98),cWp=M(0x2f7d5b),cOut=M(0xd9d2c3);
function wx(a,b,z,h,m){box(b-a,h,.22,m,(a+b)/2,h/2,z);box(b-a,.07,.28,mFr,(a+b)/2,h+.035,z)}
function wz(a,b,x,h,m){box(.22,h,b-a,m,x,h/2,(a+b)/2);box(.28,.07,b-a,mFr,x,h+.035,(a+b)/2)}
function glass(a,b,z){var w=b-a,n=Math.max(1,Math.round(w/1.6)),i;wx(a,b,z,.8,cOut);var p=box(w,1,.05,mGl,(a+b)/2,1.37,z);p.castShadow=false;for(i=0;i<=n;i++)box(.07,1,.09,mFr,a+i*w/n,1.37,z);box(w,.07,.1,mFr,(a+b)/2,1.9,z)}
function door(x,z){box(.14,2.2,.3,mWood,x-1.1,1.1,z);box(.14,2.2,.3,mWood,x+1.1,1.1,z);box(2.34,.14,.3,mWood,x,2.25,z)}
/* dinding luar */
wx(-15,-5,-16,3,cLob);wx(-5,5,-16,3,cCeo);wx(5,15,-16,3,cMt);
wz(-16,-7,-15,3,cLob);wz(-7,-4,-15,3,cOut);wz(-4,10,-15,2.4,cOch);
wz(-16,-4,15,.9,cMt);wz(-4,10,15,.9,cWp);wx(-15,-1.5,10,.5,cOch);wx(1.5,15,10,.5,cWp);
/* ruang CEO tersendiri, berpintu */
wz(-16,-7,-5,2.2,cCeo);wz(-16,-7,5,2.2,cCeo);glass(-5,-1.1,-7);glass(1.1,5,-7);door(0,-7);
glass(6.5,15,-7);
/* ruang divisi */
wx(-15,-1.5,-4,1.5,cOch);wx(1.5,15,-4,1.5,cWp);
[[-1.5,cOch],[1.5,cWp]].forEach(function(s){wz(-4,-1.1,s[0],1.1,s[1]);wz(1.1,10,s[0],1.1,s[1])});
function sign(t,x,y,z,w,bg,fg,ry){var c=document.createElement("canvas");c.width=1024;c.height=192;var g=c.getContext("2d");g.fillStyle=bg;g.fillRect(0,0,1024,192);g.strokeStyle=fg;g.lineWidth=8;g.strokeRect(10,10,1004,172);g.fillStyle=fg;g.textAlign="center";g.textBaseline="middle";var fs=96;do{g.font="bold "+fs+"px Georgia,serif";fs-=4}while(g.measureText(t).width>950);g.fillText(t,512,100);
  var p=new T.Mesh(new T.PlaneGeometry(w,w*.1875),new T.MeshBasicMaterial({map:new T.CanvasTexture(c)}));p.position.set(x,y,z);p.rotation.y=ry||0;sc.add(p)}
sign("OLYPHANTS OFFICE",0,2.35,-15.87,7,"#2a1420","#f5d58a");
sign("RUANG RAPAT",10,2.55,-15.87,5,"#ffffff","#1f3f66");
sign("KANTIN & BAR KOPI",-10,2.55,-15.87,5,"#ffffff","#7a4a10");
sign("DIVISI OCH",-8.25,1.95,-3.86,6.4,"#ffffff","#2a3f75");
sign("WORK SPACE",8.25,1.95,-3.86,6.4,"#ffffff","#1d5c40");
/* perabot */
function plant(x,z){mesh(new T.CylinderGeometry(.3,.24,.45,14),M(0xc77b5a),x,.22,z);var s=mesh(new T.SphereGeometry(.5,14,12),M(0x3fae6a),x,.85,z);s.scale.set(1,1.2,1)}
function chair(x,z,ry){var g=new T.Group();g.position.set(x,0,z);g.rotation.y=ry;sc.add(g);box(.7,.12,.7,mCh,0,.48,0,g);box(.7,.7,.1,mCh,0,.85,-.32,g);box(.12,.44,.12,mFr,0,.22,0,g)}
function shelf(x,z,ry){var g=new T.Group();g.position.set(x,0,z);g.rotation.y=ry||0;sc.add(g);box(2,1.9,.45,mWood,0,.95,0,g);[.45,.95,1.45].forEach(function(y){for(var i=0;i<9;i++)box(.14,.34,.08,M([0xd9534f,0x3a87c8,0xf0b429,0x4caf7d,0x8e6bc9][(i+y*4|0)%5]),-.76+i*.19,y,.22,g)})}
function sofa(x,z,ry,c){var g=new T.Group(),m=M(c);g.position.set(x,0,z);g.rotation.y=ry;sc.add(g);box(2.6,.4,.9,m,0,.3,0,g);box(2.6,.7,.25,m,0,.75,-.36,g);box(.25,.65,.9,m,-1.3,.45,0,g);box(.25,.65,.9,m,1.3,.45,0,g)}
function screen(x,y,z,w,h){box(w+.16,h+.16,.08,mFr,x,y,z);box(w,h,.03,new T.MeshStandardMaterial({color:0x14233f,emissive:0x2f6fb5,emissiveIntensity:.5}),x,y,z+.05);for(var i=0;i<6;i++)box(.22,.2+((i*37)%60)/100,.02,M(0x7ee0b0),x-w*.36+i*w*.145,y-h*.18,z+.08)}
/* CEO */
var rg=mesh(new T.PlaneGeometry(6,4.5),M(0xb08d57,{roughness:1}),0,.02,-12.5);rg.rotation.x=-Math.PI/2;
shelf(-3.6,-15.55);shelf(3.6,-15.55);sofa(-4.2,-9.6,Math.PI/2,0x4a2a38);plant(4.3,-15);plant(4.3,-7.8);
/* rapat */
box(5.4,.12,2.2,mWood,10,.76,-11.5);box(1,.7,.6,mFr,10,.35,-11.5);
[8.2,10,11.8].forEach(function(x){chair(x,-13.1,0);chair(x,-9.9,Math.PI)});chair(6.8,-11.5,Math.PI/2);chair(13.2,-11.5,-Math.PI/2);
[8.4,10,11.6].forEach(function(x){box(.5,.03,.36,mLid,x,.84,-11.5)});screen(10,1.45,-15.82,3.4,1.4);plant(14.2,-15.1);plant(14.2,-7.8);
/* kantin dan bar kopi */
box(3.6,.95,.7,mWh,-9.5,.48,-15.5);box(.9,.6,.5,M(0x9a2f2f,{metalness:.4}),-10.4,1.25,-15.5);box(.5,.4,.4,mFr,-9.2,1.15,-15.5);box(.9,1.9,.8,M(0xcfd6dd),-6.2,.95,-15.4);
box(6,1,.7,mWood,-10,.5,-13.9);box(6.3,.09,.95,M(0x2b1d14),-10,1.04,-13.9);
[-12,-11,-10,-9,-8].forEach(function(x,i){mesh(new T.CylinderGeometry(.09,.07,.18,12),M([0xffffff,0xf0b429,0x4caf7d][i%3]),x,1.18,-13.85);mesh(new T.CylinderGeometry(.27,.27,.1,14),mCh,x,.62,-13.15);mesh(new T.CylinderGeometry(.05,.08,.6,8),mFr,x,.3,-13.15)});
[[-12.8,-9.7],[-7.5,-9.7]].forEach(function(p){mesh(new T.CylinderGeometry(.75,.75,.08,24),mWh,p[0],.72,p[1]);mesh(new T.CylinderGeometry(.08,.2,.7,10),mFr,p[0],.36,p[1]);chair(p[0],p[1]-1.1,0);chair(p[0]+1.2,p[1],-Math.PI/2);
  mesh(new T.CylinderGeometry(.26,.2,.05,18),M(0xe8e2d6),p[0]-.2,.79,p[1]);mesh(new T.SphereGeometry(.14,12,10),M(0xe08a3c),p[0]-.2,.87,p[1]);mesh(new T.CylinderGeometry(.08,.06,.16,12),M(0xd9534f),p[0]+.3,.84,p[1]+.1)});
sign("BAR KOPI",-10,1.6,-15.82,2.6,"#2b1d14","#f5d58a");plant(-14.2,-15.1);plant(-5.8,-7.8);plant(-14.2,-4.9);plant(14.2,-4.9);
/* divisi */
shelf(-14.6,1,Math.PI/2);shelf(-14.6,5,Math.PI/2);box(.8,.7,.7,mWh,-2.4,.35,8.9);box(.9,.3,.75,mFr,-2.4,.85,8.9);plant(-14.2,9.2);plant(-14.2,-3.2);
[-12,-10.8,-9.6].forEach(function(x){box(1,1.9,.8,M(0x252a36),x,.95,9);for(var i=0;i<6;i++)box(.5,.05,.02,new T.MeshBasicMaterial({color:i%2?0x55f0a0:0x4ab8ff}),x,.4+i*.25,8.59)});
/* jalan raya, parkir, pintu masuk */
function flat(x,z,w,d,c,y){var p=mesh(new T.PlaneGeometry(w,d),M(c,{roughness:1}),x,y,z);p.rotation.x=-Math.PI/2;p.castShadow=false}
flat(0,16.2,40,2.2,0xc9c4bc,-.07);flat(0,19.6,42,4.6,0x6b6f78,-.08);flat(0,24.4,140,5.2,0x3b3e46,-.085);flat(0,28,140,2,0xc9c4bc,-.07);
for(var li=-66;li<70;li+=4)flat(li,24.4,2,.14,0xffffff,-.06);flat(0,22,140,.12,0xf5c542,-.06);flat(0,26.9,140,.12,0xffffff,-.06);
var SLOT=[3.5,-3.5,6.4,-6.4,9.3,-9.3,12.2,-12.2,15.1,-15.1,-18];
SLOT.concat([18]).forEach(function(x){flat(x-1.45,19.3,.08,3.6,0xffffff,-.06)});
for(var zi=0;zi<4;zi++)flat(0,18+zi*.8,2.4,.4,0xffffff,-.05);
door(0,15);sign("OLYPHANTS OFFICE",0,2.75,15.05,4.4,"#2a1420","#f5d58a");
[-20,-12,12,20].forEach(function(x){mesh(new T.CylinderGeometry(.08,.1,3.6,8),mFr,x,1.8,28);box(.8,.18,.35,mLamp,x,3.65,27.7)});
[-27,-22,-17,22,27,-8,7].forEach(function(x){var z=Math.abs(x)<10?29.6:16;mesh(new T.CylinderGeometry(.15,.2,1.2,8),mWood,x,.6,z);mesh(new T.SphereGeometry(.9,12,10),M(0x3a9a5c),x,1.9,z)});
function mkCar(col){var g=new T.Group(),m=M(col,{roughness:.35,metalness:.25});box(3,.55,1.55,m,0,.55,0,g);box(1.6,.55,1.45,m,-.2,1.08,0,g);box(1.62,.36,1.47,M(0x243247,{roughness:.15}),-.2,1.1,0,g);box(1.1,.08,1.46,m,-.2,1.38,0,g);
  [-1,1].forEach(function(a){[-.78,.78].forEach(function(z){var w=mesh(new T.CylinderGeometry(.34,.34,.24,16),M(0x17181c),a*.98,.34,z,g);w.rotation.x=Math.PI/2});box(.06,.14,.3,new T.MeshBasicMaterial({color:0xfff6c8}),1.52,.6,a*.5,g);box(.06,.14,.3,new T.MeshBasicMaterial({color:0xe23b3b}),-1.52,.6,a*.5,g)});sc.add(g);return g}
/* lobi depan */
floor(0,12.5,30,5,"#e6d3b8",1.25);
wz(10,15,-15,1.4,cLob);wz(10,15,15,.6,cLob);wx(-15,-1.1,15,.6,cLob);wx(1.1,15,15,.6,cLob);
box(3.4,1.05,.8,mWood,-5,.52,12.4);box(3.6,.08,.95,mWh,-5,1.09,12.4);screen(-6.2,1.4,12.2,.7,.4);
sign("LOBI · RESEPSIONIS",-5,.62,12.82,3.2,"#ffffff","#7a4a10");
sofa(7,10.8,0,0xd9704f);sofa(11,13.9,Math.PI,0xd9704f);box(1.6,.4,.8,mWood,9,.2,12.4);
plant(-2,14.3);plant(-14.2,14.2);plant(14.2,14.2);plant(-14.2,10.8);plant(14.2,10.8);
var kotaAwal=sc.children.length;
/* kota maju: pencakar langit kaca tinggi di belakang dan kiri, sedang di kanan, toko modern, monorel layang */
var mKota=[],MC={},seed=11;
function rnd(){seed=(seed*16807)%2147483647;return seed/2147483647}
function jendela(dasar,kaca){var c=document.createElement("canvas");c.width=c.height=64;var g=c.getContext("2d");g.fillStyle=dasar;g.fillRect(0,0,64,64);g.fillStyle=kaca;g.fillRect(6,8,52,46);g.fillStyle="rgba(255,255,255,.28)";g.fillRect(6,8,52,5);g.fillStyle="rgba(0,0,0,.18)";g.fillRect(31,8,2,46);return c}
function sisiKota(warna,kaca,lebar,tg){
  var k=warna+kaca+Math.round(lebar)+"_"+Math.round(tg);if(MC[k])return MC[k];
  var rx=Math.max(1,Math.round(lebar/1.5)),ry=Math.max(1,Math.round(tg/1.5));
  var a=new T.CanvasTexture(jendela(warna,kaca)),b=new T.CanvasTexture(jendela("#000000","#ffd982"));
  [a,b].forEach(function(t){t.wrapS=t.wrapT=T.RepeatWrapping;t.repeat.set(rx,ry)});
  var m=new T.MeshStandardMaterial({map:a,emissive:0xffffff,emissiveMap:b,emissiveIntensity:0,roughness:.35,metalness:.25});
  mKota.push(m);MC[k]=m;return m}
var atapKota=M(0x6f7684);
function gedung(x,z,w,h,d,warna,kaca,bertingkat,y0){
  y0=y0||0;
  var sx=sisiKota(warna,kaca,d,h),sz=sisiKota(warna,kaca,w,h),
      e=new T.Mesh(new T.BoxGeometry(w,h,d),[sx,sx,atapKota,atapKota,sz,sz]);
  e.position.set(x,y0+h/2-.1,z);sc.add(e);
  box(w+.3,.3,d+.3,atapKota,x,y0+h,z).castShadow=false;
  if(bertingkat){
    gedung(x,z,w*.66,h*.3,d*.66,warna,kaca,0,y0+h);
    var th=y0+h*1.3,ta=Math.max(3,h*.18);
    mesh(new T.CylinderGeometry(.06,.14,ta,6),mFr,x,th+ta/2,z).castShadow=false;
    box(.3,.3,.3,mLamp,x,th+ta+.15,z).castShadow=false}
  else box(w*.3,.7,d*.3,M(0x9aa0ad),x+w*.2,y0+h+.45,z-d*.15).castShadow=false}
var WG=["#9fb4c8","#6f8aa3","#c3ccd6","#4b5d73","#d8dde3","#7d93ad"],KC=["#4f86b5","#3f7fb0","#7aa7c9","#35607f","#6fb0c9"];
function pk(i){return i%5}
var gi=0;
/* lokasi lima kantor teknologi: diacak tiap halaman dibuka (barisan belakang, sisi kiri, sisi kanan) */
var HQS=(function(){var C=[],i,j,t;for(i=1;i<10;i++)if(Math.abs(-70+i*14+1)>24)C.push({x:-70+i*14+1,z:-48,ry:0});
  [-40,-27,-14,-1].forEach(function(z){C.push({x:-50,z:z,ry:Math.PI/2});C.push({x:50,z:z,ry:-Math.PI/2})});
  for(i=C.length-1;i>0;i--){j=(Math.random()*(i+1))|0;t=C[i];C[i]=C[j];C[j]=t}return C.slice(0,5)})();
function celah(x){if(Math.abs(x)>24)gedung.apply(null,arguments)}
function gdg(x,z){if(z===-48&&Math.abs(x)<24)return;for(var i=0;i<HQS.length;i++)if(Math.abs(x-HQS[i].x)<5&&Math.abs(z-HQS[i].z)<5)return;gedung.apply(null,arguments)}
var tekI=0;
function tekV(){var h=HQS[tekI++%HQS.length];return [h.x+Math.sin(h.ry)*4,h.z+Math.cos(h.ry)*4,60,h.ry+.3,.5]}
/* belakang: tiga lapis, makin jauh makin tinggi */
for(gi=0;gi<11;gi++)gdg(-70+gi*14+rnd()*2,-48,8,(28+rnd()*34)*.75,8,WG[gi%6],KC[pk(gi)],true);
for(gi=0;gi<11;gi++)celah(-75+gi*15+rnd()*2,-66,9,(50+rnd()*48)*.75,9,WG[(gi+2)%6],KC[pk(gi+1)],true);
for(gi=0;gi<11;gi++)celah(-80+gi*16+rnd()*2,-84,10,(70+rnd()*60)*.75,10,WG[(gi+4)%6],KC[pk(gi+3)],true);
/* kiri: tinggi, dua lapis */
for(gi=0;gi<8;gi++){gdg(-50,-40+gi*13,9,(30+rnd()*34)*.75,10,WG[(gi+1)%6],KC[pk(gi)],true);gedung(-68,-42+gi*13,10,(50+rnd()*44)*.75,10,WG[(gi+3)%6],KC[pk(gi+2)],true)}
/* kanan: sedang agar kantor tidak tertutup */
for(gi=0;gi<8;gi++){gdg(50,-40+gi*13,9,(25+rnd()*25)*.75,10,WG[(gi+3)%6],KC[pk(gi+1)],true);gedung(68,-42+gi*13,10,(40+rnd()*40)*.75,10,WG[(gi+5)%6],KC[pk(gi+4)],true)}
/* seberang jalan: toko modern berkanopi */
[-36,-27,-18,-9,9,18,27,36].forEach(function(x,i){var hh=4+(i%3)*1.2;gedung(x,38,8,hh,5,WG[(i+5)%6],KC[pk(i)],false);box(8,.2,1.8,M([0xd9534f,0x3a87c8,0x4caf7d,0xf0b429][i%4]),x,2.2,35.1).castShadow=false});
/* lima kantor teknologi fiktif */
(function(){
var pl=M(0xe7e2d8,{roughness:1}),glD=M(0x16202e,{roughness:.08,metalness:.5}),dk=M(0x20242c);
function mb(c){return new T.MeshBasicMaterial({color:c})}
function tex(c){var t=new T.CanvasTexture(c);t.anisotropy=rd.capabilities.getMaxAnisotropy();return t}
function mk(W,H,bg,fn,k){var c=document.createElement("canvas"),g;c.width=W*k;c.height=H*k;g=c.getContext("2d");g.scale(k,k);g.fillStyle=bg;g.fillRect(0,0,W,H);fn(g);g.strokeStyle="rgba(0,0,0,.16)";g.lineWidth=8;g.strokeRect(4,4,W-8,H-8);return tex(c)}
function tx(g,s,col,y,f,z){g.fillStyle=col;g.textAlign="center";g.textBaseline="middle";g.font="bold "+(z||110)+"px "+(f||"Arial,Helvetica,sans-serif");g.fillText(s,512,y)}
function ikon(g,cx,cy,r,n,col){var i,a;g.fillStyle=col;g.beginPath();for(i=0;i<n;i++){a=-Math.PI/2+i/n*Math.PI*2;g[i?"lineTo":"moveTo"](cx+r*Math.cos(a),cy+r*Math.sin(a))}g.closePath();g.fill()}
function firma(nama,n,h,w,k,warna){return{h:h,w:w,k:k,f:0xeef1f4,bg:"#ffffff",c:[warna],
  P:function(g){var c="#"+("000000"+warna.toString(16)).slice(-6);ikon(g,512,185,140,n,c);tx(g,nama,"#1b1f27",430,null,90)},
  R:function(g){ikon(g,256,256,180,n,"#"+("000000"+warna.toString(16)).slice(-6))}}}
var CO=[firma("NUSA AWAN",3,26,"#cfd9e8","#4a6fa5",0x2b6f8f),firma("LENTERA DATA",4,31,"#d9d2c3","#8a7a55",0xb7791f),
  firma("KARANG LABS",5,24,"#e4ecec","#5b9a96",0x1f7a72),firma("BINTANG KODE",6,29,"#e8e4f0","#8577b5",0x6a4fb0),firma("TELAGA SISTEM",8,27,"#e6dcd6","#a5796a",0x9c4a32)];
function build(q,hq){
  var n0=sc.children.length,w=12,d=9.5,ph=4.2,h=q.h*.75,fz=d/2,ym=ph+h,nn=q.c.length,i,x,
      fm=M(q.f,{roughness:.5}),pm=M(0xd9d5cc,{roughness:.8}),c0=mb(q.c[0]),pn,gr=new T.Group();
  /* podium + lobi kaca */
  box(w+2.6,ph,d+2.6,pm,0,ph/2,0);box(w+2.7,.12,d+2.7,c0,0,ph+.02,0).castShadow=false;
  box(w+1.5,2.9,.1,glD,0,1.75,fz+1.35);for(x=-6;x<=6;x+=1.5)box(.1,2.9,.12,mWh,x,1.75,fz+1.4).castShadow=false;
  box(w+2.9,.28,2.4,c0,0,3.5,fz+2.4);[-5.5,5.5].forEach(function(a){mesh(new T.CylinderGeometry(.12,.12,3.5,10),mWh,a,1.75,fz+3.1)});
  /* menara kaca + sirip */
  gedung(0,0,w,h,d,q.w,q.k,false,ph);
  for(x=-5;x<=5;x+=2.5)box(.16,h,.34,fm,x,ph+h/2,fz+.12).castShadow=false;
  [-1,1].forEach(function(s,j){box(.34,h,.34,mb(q.c[j%nn]),s*w/2,ph+h/2,fz).castShadow=false});
  for(i=0;i<nn;i++)box(w/nn,.7,d+.4,mb(q.c[i]),-w/2+(i+.5)*w/nn,ym+.35,0).castShadow=false;
  /* papan logo depan + logo di atap */
  box(10.9,5.5,.14,dk,0,ph+3.7,fz+.3);
  pn=new T.Mesh(new T.PlaneGeometry(10.5,5.25),new T.MeshBasicMaterial({map:mk(1024,512,q.bg,q.P,1.5)}));pn.position.set(0,ph+3.7,fz+.4);sc.add(pn);
  [-2.2,2.2].forEach(function(a){box(.3,1.8,.3,mFr,a,ym+1,fz-1.2).castShadow=false});
  box(5.9,5.9,.16,dk,0,ym+4.6,fz-1.2);
  pn=new T.Mesh(new T.PlaneGeometry(5.6,5.6),new T.MeshBasicMaterial({map:mk(512,512,q.bg,q.R,1.5)}));pn.position.set(0,ym+4.6,fz-1.1);sc.add(pn);
  /* halaman: lantai, jalur warna, pot tanaman, lampu, bendera */
  box(w+3,.1,7,pl,0,.07,9.5).castShadow=false;box(3,.04,6.9,c0,0,.13,9.5).castShadow=false;
  [-5.5,5.5].forEach(function(a){mesh(new T.CylinderGeometry(.6,.5,.6,12),pm,a,.4,11.8);mesh(new T.SphereGeometry(.75,10,8),M(0x3fae6a),a,1.15,11.8);
    mesh(new T.CylinderGeometry(.06,.08,3,8),mFr,a*1.15,1.5,8.2).castShadow=false;box(.45,.16,.28,mLamp,a*1.15,3.1,8.2).castShadow=false});
  mesh(new T.CylinderGeometry(.05,.07,5,8),mFr,6.8,2.5,12.2).castShadow=false;
  pn=new T.Mesh(new T.PlaneGeometry(1.9,1.2),new T.MeshBasicMaterial({color:q.c[0],side:T.DoubleSide}));pn.position.set(7.8,4.3,12.2);sc.add(pn);
  sc.children.slice(n0).forEach(function(o){gr.add(o)});gr.position.set(hq.x,0,hq.z);gr.rotation.y=hq.ry;sc.add(gr)}
HQS.forEach(function(hq,i){build(CO[i],hq)});
})();
/* monorel layang di seberang jalan */
var rel=M(0x8d96a3,{metalness:.4,roughness:.4});
box(240,.5,2.6,rel,0,9,34.5).castShadow=false;box(240,.12,.2,mLamp,0,8.7,33.1).castShadow=false;
for(gi=-112;gi<=112;gi+=16)box(1.2,9,1.2,rel,gi,4.5,34.5).castShadow=false;
var kereta=[],KCOL=[0xe9e9ee,0x2f6fd0,0xe9e9ee,0x2f6fd0];
KCOL.forEach(function(c){var g=new T.Group(),b=mesh(new T.BoxGeometry(6,2,2.2),M(c,{roughness:.3,metalness:.3}),0,1.25,0,g);b.castShadow=false;
  var w=mesh(new T.BoxGeometry(5.2,.7,2.25),M(0x182338,{roughness:.1}),0,1.6,0,g);w.castShadow=false;g.position.set(0,9.25,34.5);sc.add(g);kereta.push(g)});
function monorel(t){var px=((t*13)%300)-150;kereta.forEach(function(g,i){g.position.x=px-i*6.4})}
/* gedung 10: 10 lantai, kantor di lantai 4; kota ada di permukaan tanah, 3 lantai di bawah */
var LT=3.2,HP=LT*3,kotaG=new T.Group();
sc.children.slice(kotaAwal).forEach(function(c){kotaG.add(c)});kotaG.position.y=-HP;sc.add(kotaG);
function pel(w,h,d,x,y,z,warna,kaca){var a=sisiKota(warna,kaca,d,h),b=sisiKota(warna,kaca,w,h),e=new T.Mesh(new T.BoxGeometry(w,h,d),[a,a,atapKota,atapKota,b,b]);e.position.set(x,y,z);e.castShadow=true;e.receiveShadow=true;sc.add(e)}
pel(30.8,HP-.1,31.5,0,-HP/2-.05,-.45,"#c3ccd6","#4f86b5");
pel(140,HP-.1,15.2,0,-HP/2-.05,22.9,"#9fb4c8","#6f8aa3");
box(160,.12,3.4,M(0xd8d4cc,{roughness:1}),0,-HP-.06,32.2);
var ti;
for(ti=1;ti<=4;ti++){if(ti===4)sign("LT 4 · OLYPHANTS",15.55,LT*.5,-10,4.8,"#2a1420","#f5d58a",Math.PI/2);else sign("LT "+ti,15.55,(ti-4)*LT+LT*.5,-10,2,"#ffffff","#3a2c66",Math.PI/2)}
/* taman di ruang kosong sekitar gedung (permukaan tanah) */
(function(){
  var gy=-HP,rum=M(dark?0x2f6b4a:0x6fb36a,{roughness:1}),jln=M(0xd8d0c0,{roughness:1});
  function tb(w,d,x,z,m,dy){var e=box(w,.06,d,m,x,gy+.03+(dy||0),z);e.castShadow=false;return e}
  tb(92,74,0,-7,rum,0);
  tb(92,2.4,0,-30,jln,.02);tb(2.4,74,-30,-7,jln,.02);tb(2.4,74,30,-7,jln,.02);tb(2.4,26,0,-30,jln,.02);
  /* kolam kiri, air mancur kanan */
  mesh(new T.CylinderGeometry(5.5,5.5,.12,32),M(0xb9b3a6),-31,gy+.06,-21).castShadow=false;
  mesh(new T.CylinderGeometry(5,5,.1,32),M(0x5bb8e8,{metalness:.2,roughness:.1}),-31,gy+.1,-21).castShadow=false;
  mesh(new T.CylinderGeometry(4,4,.5,28),M(0xb9b3a6),31,gy+.25,-21);
  mesh(new T.CylinderGeometry(3.6,3.6,.1,28),M(0x5bb8e8,{metalness:.2,roughness:.1}),31,gy+.5,-21).castShadow=false;
  mesh(new T.CylinderGeometry(.25,.4,1.8,10),M(0xb9b3a6),31,gy+1.2,-21);
  mesh(new T.SphereGeometry(.5,12,10),M(0x9fe0ff,{transparent:true,opacity:.7}),31,gy+2.3,-21).castShadow=false;
  /* pohon */
  function pohon(x,z){var h=1.6+rnd()*1.6,pn=Math.random()<.35,k,tr=mesh(new T.CylinderGeometry(.18,.26,h,8),mWood,x,gy+h/2,z);tr.castShadow=false;
    if(pn){for(k=0;k<3;k++){mesh(new T.ConeGeometry(1.5-k*.35,1.7,10),M(0x2c7a4f),x,gy+h+.6+k,z).castShadow=false}}
    else{mesh(new T.SphereGeometry(1.3+rnd()*.8,12,10),M([0x3fae6a,0x2f8f5b,0x5cbf6a,0x8ccf5a][(rnd()*4)|0]),x,gy+h+.9,z).castShadow=false}}
  var n=0,tr2=0,px,pz;
  while(n<64&&tr2<800){tr2++;px=-45+rnd()*90;pz=-43+rnd()*55;
    if(Math.abs(px)<18&&pz>-18.5)continue;
    if(Math.abs(pz+30)<2.6||Math.abs(Math.abs(px)-30)<2.6||(Math.abs(px)<2.6&&pz<-17))continue;
    if(Math.hypot(px+31,pz+21)<8||Math.hypot(px-31,pz+21)<6.5)continue;
    if(HQS.some(function(h){var dx=px-h.x,dz=pz-h.z,c=Math.cos(h.ry),sn=Math.sin(h.ry),lx=dx*c-dz*sn,lz=dx*sn+dz*c;return Math.abs(lx)<8.5&&lz>-6&&lz<13.5}))continue;
    pohon(px,pz);n++}
  /* bangku dan lampu taman */
  [[-40,-27.4],[-20,-27.4],[20,-27.4],[40,-27.4]].forEach(function(p){var b=new T.Group();b.position.set(p[0],gy,p[1]);b.rotation.y=Math.PI;sc.add(b);
    box(1.8,.12,.5,mWood,0,.45,0,b);box(1.8,.5,.08,mWood,0,.8,-.22,b);box(.1,.45,.4,mFr,-.8,.22,0,b);box(.1,.45,.4,mFr,.8,.22,0,b)});
  [-40,-24,-8,8,24,40].forEach(function(x){mesh(new T.CylinderGeometry(.07,.09,3.2,8),mFr,x,gy+1.6,-28.3).castShadow=false;box(.5,.2,.3,mLamp,x,gy+3.3,-28.3).castShadow=false});
  /* bunga di tepi jalan setapak */
  var fx,fc=[0xe74c3c,0xf1c40f,0xec407a,0x9b59b6,0xffffff,0xff9800];
  for(fx=-44;fx<=44;fx+=2.2){if(Math.abs(fx)<1.8||Math.abs(Math.abs(fx)-30)<1.8)continue;
    mesh(new T.SphereGeometry(.28,8,6),M(fc[(rnd()*6)|0]),fx,gy+.3,-32.2+rnd()*.5).castShadow=false}
})();
/* pegunungan di kejauhan: belakang dan sisi kota */
(function(){
  var dasar=-9.7,batu=[0x5f7f8f,0x4f7266,0x6d8aa0].map(function(c){return M(c,{roughness:1,flatShading:true,fog:false})}),salju=M(0xf4f7fb,{roughness:.9,flatShading:true,fog:false});
  function puncak(x,z,r,h,i){var g=mesh(new T.ConeGeometry(r,h,9),batu[i%3],x,dasar+h/2,z);g.castShadow=false;g.receiveShadow=false;
    if(h>40){var s=mesh(new T.ConeGeometry(r*.28,h*.28,9),salju,x,dasar+h*.862,z);s.castShadow=false;s.receiveShadow=false}}
  [[0,-165,55,58],[-42,-150,45,40],[40,-155,48,46],[-95,-170,60,62],[98,-168,62,56],[-150,-140,55,44],[150,-135,55,48],[-20,-180,50,44],[24,-182,52,38]].forEach(function(p,i){puncak(p[0],p[1],p[2],p[3],i)});
  [-90,-30,30].forEach(function(z,i){puncak(-170,z,42,34+i*6,i);puncak(170,z,42,42-i*5,i+1)});
})();
/* Oko */
function rr(R_,H,c,rt){var p=[new T.Vector2(0,0)],i,a;for(i=0;i<=8;i++){a=i/8*Math.PI/2;p.push(new T.Vector2(R_-c+Math.sin(a)*c,c-Math.cos(a)*c))}
  if(rt){for(i=0;i<=8;i++){a=i/8*Math.PI/2;p.push(new T.Vector2(R_-c+Math.cos(a)*c,H-c+Math.sin(a)*c))}}else p.push(new T.Vector2(R_,H));
  p.push(new T.Vector2(0,H));return p}
function limb(len,r,col,foot){var g=new T.Group();var c=mesh(new T.CylinderGeometry(r,r,len,8),M(col),0,-len/2,0,g);c.castShadow=true;mesh(new T.SphereGeometry(foot,12,10),M(col),0,-len,0,g);return g}
function mkOko(lead,s,tie){
  var g=new T.Group(),body=new T.Group(),Rd=.42,Hh=.95,geo=new T.LatheGeometry(rr(Rd,Hh,.24,true),28),bm;
  if(lead){var pa=geo.attributes.position,col=new Float32Array(pa.count*3),k,t,u,A,B;for(k=0;k<pa.count;k++){t=cl(pa.getY(k)/Hh,0,1);if(t>.5){u=(t-.5)*2;A=[.72,.61,1];B=[.56,.9,.96]}else{u=t*2;A=[.97,.64,.86];B=[.72,.61,1]}
    col[k*3]=A[0]+(B[0]-A[0])*u;col[k*3+1]=A[1]+(B[1]-A[1])*u;col[k*3+2]=A[2]+(B[2]-A[2])*u}
    geo.setAttribute("color",new T.BufferAttribute(col,3));bm=new T.Mesh(geo,M(0xffffff,{vertexColors:true,side:T.DoubleSide,roughness:.4}))}
  else bm=new T.Mesh(geo,M(0xff7a63,{side:T.DoubleSide,roughness:.4}));
  bm.castShadow=true;body.add(bm);g.add(body);
  var jk=new T.Mesh(new T.LatheGeometry(rr(Rd+.012,.3,.24,false),28),M(0x2d3250,{side:T.DoubleSide}));jk.castShadow=true;body.add(jk);
  box(.15,.16,.02,mWh,0,.22,.438,body);box(.06,.2,.02,M(tie||(lead?0xf5c542:0xd63a4a)),0,.2,.45,body);
  var eye=new T.Group();eye.position.set(0,.68,.38);body.add(eye);var ew=new T.Mesh(new T.SphereGeometry(.24,20,16),M(0xffffff,{roughness:.3}));ew.scale.set(1,1,.5);eye.add(ew);
  var pg=new T.Group();pg.position.set(0,0,.12);eye.add(pg);var pu=new T.Mesh(new T.SphereGeometry(.115,14,12),M(lead?0x3a2214:0x241b3a,{roughness:.2}));pu.scale.set(1,1,.4);pg.add(pu);
  mesh(new T.SphereGeometry(.035,8,8),M(0xffffff,{roughness:.1}),.04,.045,.04,pg).castShadow=false;
  var sm=new T.Mesh(new T.TorusGeometry(.07,.012,6,16,Math.PI),M(lead?0x6b5bd6:0x241b3a));sm.rotation.z=Math.PI;sm.position.set(0,.385,.425);body.add(sm);
  var lc=lead?0x46c9ee:0xe0573f,fc=lead?0xf08bd0:0xe0573f,aL=limb(.7,.035,lc,.075),aR=limb(.7,.035,lc,.075),lL=limb(.45,.035,fc,.09),lR=limb(.45,.035,fc,.09);
  aL.position.set(-.44,.64,0);aR.position.set(.44,.64,0);lL.position.set(-.16,.04,0);lR.position.set(.16,.04,0);body.add(aL);body.add(aR);body.add(lL);body.add(lR);
  g.scale.set(s,s,s);sc.add(g);return{g:g,body:body,eye:eye,pg:pg,aL:aL,aR:aR,lL:lL,lR:lR}
}
function seat(name,x,z,s,lead,tie,px){
  var d=new T.Group();d.position.set(x,0,z);d.scale.set(s,s,s);sc.add(d);
  box(2.1,.08,.8,mDesk,0,.74,0,d);[-1,1].forEach(function(a){[-1,1].forEach(function(b){box(.07,.72,.07,mDesk,a*.95,.36,b*.33,d)})});
  box(.7,.03,.5,mLid,0,.795,.02,d);var scr=box(.7,.46,.025,mLid,0,1.03,.27,d);scr.rotation.x=.2;
  var gm=new T.MeshStandardMaterial({color:0x111a33,emissive:0x4aa8ff,emissiveIntensity:.2}),gl=new T.Mesh(new T.PlaneGeometry(.62,.38),gm);gl.position.z=-.014;gl.rotation.y=Math.PI;scr.add(gl);
  var lg=new T.Mesh(new T.CircleGeometry(.05,16),new T.MeshBasicMaterial({color:0xffffff}));lg.position.z=.014;scr.add(lg);
  var mug=mesh(new T.CylinderGeometry(.06,.05,.1,12),M(0xffffff),.62,.83,.05,d);
  var ch=new T.Group();ch.position.set(x,0,z-.9*s);ch.scale.set(s,s,s);sc.add(ch);
  box(.8,.06,.8,mCh,0,.47,0,ch);box(.8,.75,.07,mCh,0,.85,-.42,ch);box(.1,.47,.1,mCh,0,.235,0,ch);box(.7,.05,.7,mCh,0,.025,0,ch);
  var o=mkOko(lead,s,tie);o.g.position.set(x,0,z-.85*s);o.name=name;o.lead=lead;o.s=s;o.dx=x;o.dz=z;o.sx=x;o.sz=z-.85*s;o.gm=gm;o.mug=mug;
  o.id=all.length;o.t=0;o.e=0;o.away=0;o.sk=1;o.sitT=1;o.yaw=0;o.yawT=0;o.ph=0;o.walking=0;o.mv=null;o.st=lead?"work":"idle";o.lk="";
  o.cv=document.createElement("canvas");o.cv.width=320;o.cv.height=96;o.tex=new T.CanvasTexture(o.cv);
  var sp=new T.Sprite(new T.SpriteMaterial({map:o.tex,transparent:true,depthTest:false}));sp.scale.set(2.5,.75,1);sp.position.set(0,2.3,0);sp.renderOrder=10;o.g.add(sp);
  o.sp=sp;o.map=new T.Group();o.map.position.set(.36,.36,.54);o.body.add(o.map);box(.36,.44,.06,M(0xf2b134),0,0,0,o.map);box(.3,.36,.02,mWh,0,.02,.04,o.map);o.map.visible=false;
  o.meja=box(.42,.07,.3,M(0xf2b134),-.68,.82,0,d);o.meja.visible=false;o.pg.position.x=px||0;all.push(o);return o
}
var all=[];
var ceo=seat("CEO · Olyp",0,-13,1.25,true);
/* nama, divisi, x, z, warna, tugas */
var EX=[
["Orchestrator","OCH",-11.5,-1.5,0xe8643a,["rancang arsitektur WP","siapkan serah terima","analisis perintah"]],
["OpenCode Pusat","OCH",-5.5,-1.5,0xf5b52b,["bangun dashboard","perbarui isi dashboard","uji tombol dashboard"]],
["Tool Center","OCH",-11.5,2.5,0x3a6fd8,["data tools","cek sumber resmi","atur akses tools"]],
["Gerbang Izin","OCH",-5.5,2.5,0xd63a4a,["periksa permohonan","catat notif izin","uji aturan DENY"]],
["Keamanan","OCH",-11.5,6.5,0x7a4fd1,["uji isolasi","pantau ancaman","cek tombol darurat"]],
["Audit & Laporan","OCH",-5.5,6.5,0xe05aa0,["rekap hasil tes","cek bukti audit","susun laporan"]]];
var ex=EX.map(function(r){var o=seat(r[0],r[2],r[3],1,false,null,r[2]<0?.06:-.06);o.role=r[0];o.div=r[1];o.col=r[4];o.tk=r[5];o.task="";o.phase=0;o.bad=0;o.izin=0;return o});
/* staf ruang CEO: administrasi dan pemegang keuangan */
var adm=seat("Admin & Keuangan",3.8,-10.5,1,false,0x1b9e77);adm.admin=1;adm.col=0x1b9e77;adm.role="Admin & Keuangan";adm.task="";adm.phase=0;var ADT=["catat pembukuan","cek tagihan","rekap pengeluaran","siapkan gaji","periksa kas"];
var DIR=[["periksa keamanan akses",["Keamanan","Gerbang Izin"]],["rapikan dashboard",["OpenCode Pusat","Audit & Laporan"]],["siapkan tools baru",["Tool Center","Orchestrator"]]];
/* percantik interior kantor Olyphants: karpet, aksesori meja, lampu gantung, dispenser air */
(function(){
function rug(w,d,x,z,c){box(w,.03,d,M(c,{roughness:1}),x,.02,z).castShadow=false}
rug(7.2,3.8,10,-11.5,0x2f4a6b);rug(5.2,3.4,9,12.4,0xe9c9a8);
[[-12.8,-9.7],[-7.5,-9.7]].forEach(function(p){mesh(new T.CylinderGeometry(1.5,1.5,.03,28),M(0xc9a98b,{roughness:1}),p[0],.02,p[1]).castShadow=false});
all.forEach(function(o){var g=new T.Group(),s=o.s;g.position.set(o.dx,0,o.dz);g.scale.set(s,s,s);sc.add(g);
  mesh(new T.CylinderGeometry(.07,.08,.03,12),mFr,-.95,.8,.3,g);mesh(new T.CylinderGeometry(.012,.012,.36,6),mFr,-.95,.98,.3,g);
  mesh(new T.ConeGeometry(.13,.13,14,1,true),M(0xf2b134,{side:T.DoubleSide}),-.95,1.18,.3,g).castShadow=false;
  mesh(new T.CylinderGeometry(.045,.04,.1,10),M(0x3a87c8),.9,.83,.22,g);
  if(o===ceo){mesh(new T.CylinderGeometry(.09,.11,.04,12),mFr,.9,.8,-.05,g);mesh(new T.SphereGeometry(.14,16,12),M(0x2f7de1,{roughness:.3}),.9,.96,-.05,g)}
  else{box(.26,.02,.24,mWh,.9,.79,-.1,g);box(.24,.02,.22,M(0xdfe7f5),.9,.81,-.08,g)}});
/* lampu gantung: bar kopi dan meja rapat */
[-11,-10,-9].forEach(function(x){mesh(new T.CylinderGeometry(.01,.01,.7,6),mFr,x,2.65,-13.9).castShadow=false;mesh(new T.SphereGeometry(.17,14,12),mLamp,x,2.3,-13.9).castShadow=false});
[8.4,10,11.6].forEach(function(x){mesh(new T.CylinderGeometry(.01,.01,.6,6),mFr,x,2.7,-11.5).castShadow=false;mesh(new T.CylinderGeometry(.32,.38,.12,18),mLamp,x,2.35,-11.5).castShadow=false});
/* gelas di meja rapat dan dispenser air di lobi */
[[8.2,-12.4],[10,-12.4],[11.8,-12.4],[8.2,-10.6],[10,-10.6],[11.8,-10.6]].forEach(function(p){mesh(new T.CylinderGeometry(.06,.05,.1,10),M(0xffffff),p[0]+.4,.87,p[1]).castShadow=false});
box(.5,1,.5,mWh,-12.5,.5,12.5);mesh(new T.CylinderGeometry(.2,.2,.45,14),M(0x7fc8ff,{transparent:true,opacity:.8}),-12.5,1.22,12.5).castShadow=false;
})();
/* semua staf dan CEO: tubuh sama seperti satpam, tetapi berjas */
(function(){
all.forEach(function(o){
  var b=o.body,isC=o===ceo,jm=M(isC?0x4a2a6b:0x2d3250,{side:T.DoubleSide,roughness:.6}),lap=M(isC?0x5e3a85:0x3a4468,{roughness:.6}),
      jk=b.children[1],pt=M(0x1c2233,{roughness:.7}),sh=M(0x111118,{roughness:.5}),sk=M(0xf1c9a5,{roughness:.7});
  jk.geometry.dispose();jk.geometry=new T.LatheGeometry(rr(.432,.64,.24,false),28);jk.material=jm;
  [-1,1].forEach(function(s){var l=box(.12,.34,.02,lap,s*.11,.42,.438,b);l.rotation.z=-s*.3});
  if(o.col)b.children[3].material.color.setHex(o.col);
  if(isC)box(.07,.05,.02,mWh,-.2,.5,.44,b);
  [o.aL,o.aR].forEach(function(a){a.children[0].material=jm;a.children[0].scale.set(1.8,1,1.8);a.children[1].material=sk});
  [o.lL,o.lR].forEach(function(l){l.children[0].material=pt;l.children[0].scale.set(1.8,1,1.8);l.children[1].material=sh})});
})();
var paused=false,fl=[],slots=[null,null],pending=null,nextDir=2,ceoT=0,ceoWho=null;
function rect(x,a,b,w,h,r){x.beginPath();x.moveTo(a+r,b);x.arcTo(a+w,b,a+w,b+h,r);x.arcTo(a+w,b+h,a,b+h,r);x.arcTo(a,b+h,a,b,r);x.arcTo(a,b,a+w,b,r);x.closePath()}
function lab(o,l2,col){o.status=l2;var k=l2+"|"+col;if(o.lk===k)return;o.lk=k;var x=o.cv.getContext("2d");x.clearRect(0,0,320,96);
  
  x.textAlign="center";x.fillStyle=dark?"#ece8f7":"#241b3a";x.lineJoin="round";x.lineWidth=6;x.strokeStyle=dark?"rgba(21,15,37,.85)":"rgba(255,255,255,.9)";x.font="bold 34px system-ui,sans-serif";x.strokeText(o.name,168,44);x.fillText(o.name,168,44);x.fillStyle=col;x.font="22px system-ui,sans-serif";var tt2=l2.length>30?l2.slice(0,29)+"\u2026":l2;x.lineWidth=5;x.strokeText(tt2,168,76);x.fillText(tt2,168,76);o.tex.needsUpdate=true}
function say(s){$("ob").textContent=s}
function dist(p,q){return Math.sqrt((p[0]-q[0])*(p[0]-q[0])+(p[1]-q[1])*(p[1]-q[1]))}
function smooth(pts,r){var out=[pts[0]],i,k,u,v;
  for(i=1;i<pts.length-1;i++){var p0=pts[i-1],p1=pts[i],p2=pts[i+1],d1=dist(p0,p1),d2=dist(p1,p2),q=Math.min(r,d1/2,d2/2),a=[p1[0]+(p0[0]-p1[0])/d1*q,p1[1]+(p0[1]-p1[1])/d1*q],b=[p1[0]+(p2[0]-p1[0])/d2*q,p1[1]+(p2[1]-p1[1])/d2*q];
    for(k=0;k<=10;k++){u=k/10;v=1-u;out.push([v*v*a[0]+2*u*v*p1[0]+u*u*b[0],v*v*a[1]+2*u*v*p1[1]+u*u*b[1]])}}
  out.push(pts[pts.length-1]);return out}
function go(o,raw,cb){var pr=[raw[0]],i;for(i=1;i<raw.length;i++)if(dist(raw[i],pr[pr.length-1])>.01)pr.push(raw[i]);
  if(pr.length<2){cb();return}var p=smooth(pr,.9),c=[0];for(i=1;i<p.length;i++)c.push(c[i-1]+dist(p[i-1],p[i]));
  o.sitT=0;o.mv={p:p,c:c,L:c[c.length-1],T:Math.max(.2,c[c.length-1]/(o.spd||2.1)),t:0,cb:cb}}
/* supercar CEO: rancangan sendiri */
function mkSport(){var g=new T.Group(),m=M(0x5b21b6,{roughness:.2,metalness:.55}),au=M(0xf5c542,{roughness:.3,metalness:.6});
  box(3.4,.34,1.7,m,0,.45,0,g);box(1,.14,1.6,m,1.05,.67,0,g);box(1.5,.34,1.4,M(0x182338,{roughness:.08,metalness:.4}),-.25,.79,0,g);box(.8,.08,1.3,m,-.4,1,0,g);box(.7,.22,1.6,m,-1.3,.72,0,g);
  box(.45,.07,1.8,au,-1.6,1.06,0,g);[-.6,.6].forEach(function(z){box(.1,.28,.1,m,-1.6,.9,z,g)});[-.86,.86].forEach(function(z){box(3,.07,.03,au,0,.4,z,g)});
  [-1,1].forEach(function(a){[-.86,.86].forEach(function(z){var w=mesh(new T.CylinderGeometry(.36,.36,.26,18),M(0x121317),a*1.12,.36,z,g);w.rotation.x=Math.PI/2;var h=mesh(new T.CylinderGeometry(.18,.18,.28,10),au,a*1.12,.36,z,g);h.rotation.x=Math.PI/2});
    box(.05,.09,.45,new T.MeshBasicMaterial({color:0xdff4ff}),1.72,.5,a*.55,g);box(.05,.09,.55,new T.MeshBasicMaterial({color:0xff3b4e}),-1.72,.55,a*.45,g)});sc.add(g);return g}
var cars=[],CC=[0x23262e,0xd94a45,0x2f6fd0,0xe9e9ee,0xf0a92e,0x35936b,0x8b57b8,0x8d96a3,0x1f8fa8,0xb5532f,0x4558a8];
function drive(c,raw,spd,rev,cb){var p=smooth(raw,2.2),l=[0],i;for(i=1;i<p.length;i++)l.push(l[i-1]+dist(p[i-1],p[i]));c.mv={p:p,c:l,L:l[l.length-1],s:0,v:spd,rev:rev,cb:cb};place(c,0)}
function place(c,dt){var m=c.mv;m.s=Math.min(m.L,m.s+m.v*dt);var i=1;while(i<m.p.length-1&&m.c[i]<m.s)i++;var a=m.p[i-1],b=m.p[i],f=cl((m.s-m.c[i-1])/((m.c[i]-m.c[i-1])||1),0,1),dx=b[0]-a[0],dz=b[1]-a[1];
  c.g.position.set(a[0]+dx*f,0,a[1]+dz*f);if(dx||dz)c.g.rotation.y=Math.atan2(-dz,dx)+(m.rev?Math.PI:0)}
function moveCars(dt){cars.slice().forEach(function(c){if(!c.mv)return;place(c,dt);if(c.mv.s>=c.mv.L){var cb=c.mv.cb;c.mv=null;if(cb)cb()}})}
function drop(c){sc.remove(c.g);cars.splice(cars.indexOf(c),1)}
function newCar(col,sport){var c={g:sport?mkSport():mkCar(col),mv:null};cars.push(c);return c}
function deskRoute(o){return (o===ceo||o.admin)?[[0,16.2],[0,-8],[1.9,-9.2],[1.9,o.sz],[o.sx,o.sz]]:[[0,16.2],[0,0],[o.dx<0?-8.5:8.5,0],[o.dx<0?-8.5:8.5,o.sz],[o.sx,o.sz]]}
function arrive(o){var x=SLOT[o.id],c=newCar(CC[o.id],o===ceo);o.car=c;o.here=0;o.coming=1;
  drive(c,[[-48,23.1],[x,23.1],[x,19.2]],11,false,function(){
    o.g.visible=true;o.g.position.set(x+1.15,0,19);o.sk=0;o.spd=3;say(o.name+" tiba di kantor");
    go(o,[[x+1.15,19],[x+1.15,16.2]].concat(deskRoute(o)),function(){o.here=1;o.coming=0;o.spd=0;o.sitT=1;o.yawT=0;o.since=0;say(o.name+" mulai bekerja")})})}
function leave(o){var x=SLOT[o.id],c=o.car,r=deskRoute(o).reverse();o.here=0;o.coming=1;o.task="";o.phase=0;o.spd=3;say(o.name+" keluar kantor");
  go(o,r.concat([[x+1.15,16.2],[x+1.15,19]]),function(){o.g.visible=false;o.spd=0;
    drive(c,[[x,19.2],[x,23.1],[x-3.5,23.1]],4,true,function(){drive(c,[[x-3.5,23.1],[60,23.1]],11,false,function(){drop(c);o.coming=0;o.back=mode==="kerja"?Math.round(R(10,20)):0})})})}
var queue=[],qt=0,goT=50,trafT=1;
function commute(){
  if(mode==="pagi"&&queue.length&&--qt<=0){arrive(queue.shift());qt=2}
  ex.forEach(function(o){o.since++;if(mode==="kerja"&&!o.here&&!o.coming&&o.back>0&&--o.back===0)arrive(o)});
  if(mode==="kerja"&&--goT<=0){goT=Math.round(R(25,45));var f=ex.filter(function(o){return o.here&&!o.phase&&o.since>30});if(f.length&&ex.filter(function(o){return!o.here}).length<2)leave(P(f))}
  if(--trafT<=0){trafT=Math.round(R(1,3));var c=newCar(P(CC));drive(c,[[60,25.8],[-60,25.8]],R(9,14),false,function(){drop(c)})}}
/* tempat istirahat: x, z, arah hadap, duduk, label */
var BR=[{x:-11,z:-12.5,y:Math.PI,s:0,t:"ngopi di bar"},{x:-9,z:-12.5,y:Math.PI,s:0,t:"pesan kopi"},{x:-12.8,z:-10.75,y:0,s:1,t:"makan di kantin"},{x:-7.5,z:-10.75,y:0,s:1,t:"santai di kantin"}],brT=6;
function rest(o,b){var ax=-8.5,r=[[o.sx,o.sz],[ax,o.sz],[ax,0],[0,0],[0,-5.5],[-10.2,-7.5],[-10.2,b.s?b.z:-11.6],[b.x,b.z]];
  b.o=o;o.br=b;o.phase="break";o.spd=2.6;
  go(o,r,function(){o.yawT=b.y;o.sitT=b.s;o.stay=Math.round(R(8,14));o.at=1;
    o.endBreak=function(){o.at=0;b.o=null;go(o,r.slice().reverse(),function(){o.phase=0;o.br=null;o.spd=0;o.sitT=1;o.yawT=0;o.since=0})}})}
function breaks(){
  ex.forEach(function(o){if(o.phase==="break"&&o.at&&--o.stay<=0)o.endBreak()});
  if(mode==="kerja"&&--brT<=0){brT=Math.round(R(4,9));var f=ex.filter(function(o){return o.here&&!o.phase}),b=BR.filter(function(b){return!b.o});if(f.length&&b.length)rest(P(f),P(b))}}
/* penjaga: resepsionis, satpam, kantin */
var jaga=[];
function penjaga(nama,x,z,warna,tugas,sapa,topi){var o=mkOko(false,1.15,warna);o.g.position.set(x,0,z);o.body.position.y=.5;o.name=nama;o.col=warna;o.lk="";o.tugas=tugas;o.sapa=sapa;
  var m=M(topi);mesh(new T.CylinderGeometry(.34,.37,.18,18),m,0,1.01,0,o.body);box(.42,.04,.22,m,0,.93,.38,o.body);
  o.cv=document.createElement("canvas");o.cv.width=320;o.cv.height=96;o.tex=new T.CanvasTexture(o.cv);var sp=new T.Sprite(new T.SpriteMaterial({map:o.tex,transparent:true,depthTest:false}));sp.scale.set(2.5,.75,1);sp.position.set(0,1.95,0);sp.renderOrder=10;o.g.add(sp);o.sp=sp;jaga.push(o);return o}
penjaga("Resepsionis",-5,11.55,0xd65a8a,"jaga meja depan","selamat datang!",0xd65a8a);
penjaga("Satpam",2.4,13.8,0x1c2e5c,"jaga pintu masuk","siap, silakan masuk",0x1c2e5c);
penjaga("Penjaga Kantin",-10,-14.7,0x2f8f5b,"siap melayani","kopinya, silakan",0xffffff);
/* warga kota: baju macam-macam, jalan di trotoar (terpisah dari staf kantor) */
var warga=[],BAJU=[0xe74c3c,0x3498db,0xf1c40f,0x2ecc71,0x9b59b6,0xe67e22,0x1abc9c,0xec407a,0xffffff,0x34495e,0x8d6e63,0xff7043,0x16a085,0xc0392b],TOPI=[0xd32f2f,0x1976d2,0x388e3c,0xfbc02d,0x6a1b9a,0x263238,0xff8a65];
function bikinWarga(){
  var s=.95+Math.random()*.25,o=mkOko(false,s,P(BAJU)),r=Math.random(),tm=M(P(TOPI));
  o.body.children[0].material=M(P(BAJU),{side:T.DoubleSide,roughness:.4});
  o.body.children[1].material=M(P(BAJU),{side:T.DoubleSide,roughness:.8});
  if(r<.3){mesh(new T.CylinderGeometry(.3,.34,.16,16),tm,0,1,0,o.body);box(.4,.04,.2,tm,0,.94,.38,o.body)}
  else if(r<.55){mesh(new T.CylinderGeometry(.5,.5,.04,18),tm,0,.96,0,o.body);mesh(new T.CylinderGeometry(.28,.3,.2,16),tm,0,1.06,0,o.body)}
  else if(r<.75){box(.5,.5,.22,tm,0,.45,-.42,o.body)}
  else if(r<.88){mesh(new T.SphereGeometry(.3,12,10),tm,0,1.02,0,o.body)}
  var z=P([28.4,31.8]),dir=Math.random()<.5?1:-1;
  o.g.position.set(R(-75,75),z>30?-HP:0,z);o.body.position.y=.5;o.g.rotation.y=dir>0?Math.PI/2:-Math.PI/2;
  o.v=dir*R(1.1,2.2);o.sp=R(7,10);o.f=R(0,6.28);
  o.g.traverse(function(m){if(m.isMesh)m.castShadow=false});
  warga.push(o)}
for(var wi=0;wi<30;wi++)bikinWarga();
for(wi=0;wi<12;wi++){bikinWarga();var pw=warga[warga.length-1];pw.g.position.set(R(-44,44),-HP,-30+R(-.8,.8));pw.lim=44}
function wargaGerak(t,dt){warga.forEach(function(o){var L=o.lim||78,x=o.g.position.x+o.v*dt;if(x>L)x=-L;if(x<-L)x=L;o.g.position.x=x;
  var w=Math.sin(t*o.sp+o.f);o.lL.rotation.x=w*.7;o.lR.rotation.x=-w*.7;o.aL.rotation.x=-w*.6;o.aR.rotation.x=w*.6;o.body.position.y=.5+Math.abs(w)*.05})}
function dekat(j){return all.some(function(o){return o.g.visible&&Math.abs(o.g.position.x-j.g.position.x)<3.2&&Math.abs(o.g.position.z-j.g.position.z)<3})}
function jagaAnim(t,dt){jaga.forEach(function(j,i){var b=i<2&&ceo.coming&&ceo.g.visible&&Math.hypot(ceo.g.position.x-j.g.position.x,ceo.g.position.z-j.g.position.z)<7,n=!b&&dekat(j);lab(j,b?(mode==="pulang"?"selamat jalan, Pak!":"selamat pagi, Pak!"):n?j.sapa:j.tugas,b||n?"#1f8a5b":"#6d6486");
  j.aR.rotation.z+=((n?2.3+Math.sin(t*8)*.25:0)-j.aR.rotation.z)*Math.min(1,dt*6);
  j.body.position.y=.5+Math.sin(t*2+i)*.012;j.eye.scale.y=Math.sin(t*1.3+i*2.7)>.985?.1:1;j.bw=(j.bw||0)+((b?1:0)-(j.bw||0))*Math.min(1,dt*4);j.body.rotation.x=j.bw*.75;var yt=b?Math.atan2(ceo.g.position.x-j.g.position.x,ceo.g.position.z-j.g.position.z):Math.sin(t*.5+i*2)*.25;j.yw=(j.yw||0)+angd(yt,j.yw||0)*Math.min(1,dt*6);j.g.rotation.y=j.yw})}
/* jam kerja: pagi -> rapat -> kerja -> pulang -> malam */
var mode="pagi",jam=450,rapatT=0,terang=1,labelOn=true,sel=null,CL=new T.Color(BG),CN=new T.Color(0x0b0a1c),NOW=new T.Color(BG);
var KURSI=[{x:13.2,z:-11.5,y:-Math.PI/2},{x:8.2,z:-13.05,y:0},{x:10,z:-13.05,y:0},{x:11.8,z:-13.05,y:0},{x:8.2,z:-9.95,y:Math.PI},{x:10,z:-9.95,y:Math.PI},{x:11.8,z:-9.95,y:Math.PI},{x:6.8,z:-11.5,y:Math.PI/2}];
function keRapat(o){var k=KURSI[o.id],ax=o.dx<0?-8.5:8.5,r=(o===ceo||o.admin)?[[o.sx,o.sz],[1.9,o.sz],[1.9,-9.2],[0,-8],[0,-5.5]]:[[o.sx,o.sz],[ax,o.sz],[ax,0],[0,0],[0,-5.5]];
  r.push([5.75,-5.5]);
  if(o===ceo)r.push([5.75,-8.7],[14.3,-8.7],[14.3,k.z]);else if(k.z<-11.5)r.push([5.75,-14.3],[k.x,-14.3]);else r.push([5.75,-8.7],[k.x,-8.7]);
  r.push([k.x,k.z]);o.phase="meet";o.at=0;o.spd=2.8;o.rr=r;go(o,r,function(){o.at=1;o.sitT=1;o.yawT=k.y})}
function usaiRapat(o){o.at=0;go(o,o.rr.slice().reverse(),function(){o.phase=0;o.spd=0;o.sitT=1;o.yawT=0;o.since=0})}
function hari(){
  jam=(jam+(mode==="malam"?8:1.5))%1440;
  var h=Math.floor(jam/60),m=Math.floor(jam%60);$("jam").textContent=(h<10?"0":"")+h+":"+(m<10?"0":"")+m;
  if(mode==="pagi"&&!queue.length&&all.every(function(o){return o.here&&!o.phase})){mode="rapat";rapatT=-1;all.forEach(keRapat);say("Rapat pagi dimulai")}
  else if(mode==="rapat"){
    if(rapatT<0){if(all.every(function(o){return o.at}))rapatT=14}
    else if(rapatT>0){if(--rapatT===0){all.forEach(usaiRapat);say("Rapat selesai, kembali ke meja")}else if(rapatT%4===0)say("Rapat: "+P(ex).role+" memberi kabar")}
    else if(all.every(function(o){return!o.phase})){mode="kerja";nextDir=2}}
  else if(mode==="kerja"&&jam>=1020){mode="pulang";pending=null;say("Jam 17.00: waktunya pulang")}
  else if(mode==="pulang"){
    var f=ex.filter(function(o){return o.here&&!o.phase});if(f.length&&++qt%2===0)leave(f[0]);
    if(adm.here&&!adm.phase)leave(adm);
    if(ceo.here&&!ceo.phase&&ex.every(function(o){return!o.here&&!o.coming}))leave(ceo);
    if(all.every(function(o){return!o.here&&!o.coming})){mode="malam";say("Kantor tutup, satpam berjaga")}}
  else if(mode==="malam"&&jam>=450&&jam<1020){mode="pagi";queue=all.slice();qt=0;all.forEach(function(o){o.back=0});say("Selamat pagi, Olyphants")}}
function suasana(dt){var t=jam>=390&&jam<1020?1:jam>=1020&&jam<1140?1-(jam-1020)/120:jam>=330&&jam<390?(jam-330)/60:0;
  terang+=(t-terang)*Math.min(1,dt*2);NOW.copy(CN).lerp(CL,terang);sc.background.copy(NOW);sc.fog.color.copy(NOW);
  sun.intensity=(dark?.55:.8)*(.15+.85*terang);hemi.intensity=(dark?.75:.9)*(.5+.5*terang);mLamp.emissiveIntensity=1.2*(1-terang);mKota.forEach(function(m){m.emissiveIntensity=.9*(1-terang)})}
function detail(){var el=$("info");if(!sel||!sel.g.visible){el.hidden=true;sel=null;return}
  var div=sel===ceo?"Pimpinan":sel.admin?"Staf CEO":sel.div?"Divisi "+sel.div:"Layanan gedung",isi=sel.tugas||("Data tugas belum tersambung");
  el.hidden=false;el.textContent=sel.name+" · "+div+"\n"+(sel.status||isi)}
function ketuk(x,y){var best=null,bd=48,v=new T.Vector3();all.concat(jaga).forEach(function(o){if(!o.g.visible)return;v.set(o.g.position.x,1.1,o.g.position.z).project(cam);var d=Math.hypot((v.x+1)/2*window.innerWidth-x,(1-v.y)/2*window.innerHeight-y);if(d<bd){bd=d;best=o}});sel=best;goal=null;detail()}
function paint(o){
  if(o.phase==="meet"){o.away=1;o.st="away";lab(o,o.at?"rapat pagi":"jalan ke/dari rapat","#1f8a5b");return}
  if(!o.here){o.away=1;o.st="away";if(o.coming)lab(o,mode==="pulang"?"pulang":"di perjalanan","#b36b00");return}
  if(o.phase==="break"){o.away=1;o.st="away";lab(o,o.at?o.br.t:"istirahat","#1f8a5b");return}
  o.away=0;o.st="idle";lab(o,"data belum tersambung","#6d6486")}
function tick(){hari();commute();breaks();all.forEach(paint);detail()}
function angd(a,b){var d=a-b;while(d>Math.PI)d-=2*Math.PI;while(d<-Math.PI)d+=2*Math.PI;return d}
function move(o,dt){var m=o.mv;if(!m||o.sk>.2)return;m.t+=dt;
  var u=Math.min(1,m.t/m.T),s=u*u*(3-2*u)*m.L,i=1;while(i<m.p.length-1&&m.c[i]<s)i++;
  var p0=m.p[i-1],p1=m.p[i],sg=(m.c[i]-m.c[i-1])||1,f=cl((s-m.c[i-1])/sg,0,1),dx=p1[0]-p0[0],dz=p1[1]-p0[1];
  o.g.position.set(p0[0]+dx*f,0,p0[1]+dz*f);if(u<1&&(dx||dz))o.yawT=Math.atan2(dx,dz);
  o.ph+=dt*9;o.walking=(u<1&&u>0)?1:0;if(u>=1){o.mv=null;o.walking=0;m.cb()}}
function anim(o,t,dt){
  o.sk+=(o.sitT-o.sk)*Math.min(1,dt*6);o.yaw+=angd(o.yawT,o.yaw)*Math.min(1,dt*8);o.g.rotation.y=o.yaw;
  var sk=o.sk,w=o.walking?Math.sin(o.ph):0,work=o.st==="work",ty=work&&sk>.5?Math.sin(t*(o.lead?7:14)+o.id)*.12:0;
  o.lL.rotation.x=-1.45*sk+w*.7*(1-sk);o.lR.rotation.x=-1.45*sk-w*.7*(1-sk);
  o.aL.rotation.x=-1.05*sk+ty-w*.6*(1-sk);o.aR.rotation.x=-1.05*sk-ty+w*.6*(1-sk);
  o.body.position.y=.5+Math.abs(w)*.05+(o.st==="idle"?Math.sin(t*2+o.id)*.012:0);
  if(o.map&&o.map.visible)o.aR.rotation.x=-1.15;
  o.g.rotation.z=o.st==="err"?Math.sin(t*40)*.03:0;
  o.eye.scale.y=Math.sin(t*1.3+o.id*2.1)>.985?.1:1;
  o.gm.emissiveIntensity=work?.75+.3*Math.sin(t*10+o.id):o.st==="err"?.5:.2;
  o.mug.visible=o.st==="idle"&&!o.away;
}
/* kamera bebas */
var cs={tx:0,tz:5,d:74*Math.max(1,Math.min(1.7,.8/(window.innerWidth/window.innerHeight))),yaw:.5,pit:.85},goal=null,V={gunung:[0,-40,32,0,.16],all:[0,5,74,.45,.85],jalan:[0,19,34,.3,.55],ceo:[0,-11.5,17,.2,.72],och:[-8.5,2,23,.35,.8],wp:[8.5,2,23,.35,.8],lobi:[0,12.5,22,.25,.8],rapat:[10,-11.5,17,.2,.72],kantin:[-10,-11.5,17,.25,.75]};
function fit(){return Math.max(1,Math.min(1.7,.8/(window.innerWidth/window.innerHeight)))}
function placeCam(){var cp=Math.cos(cs.pit);cam.position.set(cs.tx+Math.sin(cs.yaw)*cp*cs.d,Math.sin(cs.pit)*cs.d+.5,cs.tz+Math.cos(cs.yaw)*cp*cs.d);cam.lookAt(cs.tx,.5,cs.tz)}
function pan(dx,dy){var k=cs.d*.0017;cs.tx=cl(cs.tx-Math.cos(cs.yaw)*dx*k-Math.sin(cs.yaw)*dy*k,-70,70);cs.tz=cl(cs.tz+Math.sin(cs.yaw)*dx*k-Math.cos(cs.yaw)*dy*k,-70,70)}
var ps={};
cv.addEventListener("pointerdown",function(e){cv.setPointerCapture(e.pointerId);ps[e.pointerId]={x:e.clientX,y:e.clientY};goal=null});
cv.addEventListener("pointermove",function(e){var p=ps[e.pointerId];if(!p)return;var ids=Object.keys(ps),np={x:e.clientX,y:e.clientY};
  if(ids.length===1){var dx=np.x-p.x,dy=np.y-p.y;if((e.buttons&2)||e.shiftKey)pan(dx,dy);else{cs.yaw-=dx*.006;cs.pit=cl(cs.pit+dy*.006,.08,1.5)}}
  else if(ids.length===2){var o=ps[ids[0]]===p?ps[ids[1]]:ps[ids[0]],d0=Math.sqrt((p.x-o.x)*(p.x-o.x)+(p.y-o.y)*(p.y-o.y)),d1=Math.sqrt((np.x-o.x)*(np.x-o.x)+(np.y-o.y)*(np.y-o.y));if(d1>1)cs.d=cl(cs.d*d0/d1,4,220);pan((np.x-p.x)/2,(np.y-p.y)/2)}
  p.x=np.x;p.y=np.y});
var tap=null;cv.addEventListener("pointerdown",function(e){tap=Object.keys(ps).length>1?null:{x:e.clientX,y:e.clientY}});
cv.addEventListener("pointermove",function(e){if(tap&&Math.hypot(e.clientX-tap.x,e.clientY-tap.y)>8){tap=null;sel=null;$("info").hidden=true}});
function up(e){delete ps[e.pointerId];if(tap&&e.type==="pointerup"){ketuk(tap.x,tap.y);tap=null}}cv.addEventListener("pointerup",up);cv.addEventListener("pointercancel",up);
cv.addEventListener("wheel",function(e){e.preventDefault();cs.d=cl(cs.d*Math.exp(e.deltaY*.001),4,220)},{passive:false});
cv.addEventListener("contextmenu",function(e){e.preventDefault()});
$("lb").addEventListener("click",function(){labelOn=!labelOn;this.textContent=labelOn?"Label: ada":"Label: mati";all.concat(jaga).forEach(function(o){o.sp.visible=labelOn})});
Array.prototype.forEach.call(document.querySelectorAll(".v"),function(b){b.addEventListener("click",function(){sel=null;$("info").hidden=true;var v=b.getAttribute("data-v")==="tek"?tekV():V[b.getAttribute("data-v")];goal={tx:v[0],tz:v[1],d:v[2]*fit(),yaw:v[3],pit:v[4]}})});
function rs(){var W=window.innerWidth,H=window.innerHeight;rd.setSize(W,H,false);cam.aspect=W/H;cam.updateProjectionMatrix()}
window.addEventListener("resize",rs);rs();
var tm=null,raf=null,ditutup=false;
$("tg").addEventListener("click",function(){paused=!paused;this.textContent=paused?"Lanjut":"Jeda";clearInterval(tm);tm=null;if(!paused&&raf!==null)tm=setInterval(tick,1200)});
var last=performance.now(),tt=0;
function frame(now){raf=requestAnimationFrame(frame);var dt=Math.min(.05,(now-last)/1000),da=paused?0:dt;last=now;tt+=da;
  if(goal){var k=Math.min(1,dt*4);["tx","tz","d","yaw","pit"].forEach(function(n){cs[n]+=(goal[n]-cs[n])*k});if(Math.abs(goal.d-cs.d)<.05&&Math.abs(goal.tx-cs.tx)<.05)goal=null}
  placeCam();all.forEach(function(o){move(o,da);anim(o,tt,da)});moveCars(da);monorel(tt);wargaGerak(tt,da);suasana(dt);
  if(sel&&!goal){var q=Math.min(1,dt*3);cs.tx+=(sel.g.position.x-cs.tx)*q;cs.tz+=(sel.g.position.z-cs.tz)*q}jagaAnim(tt,da);
  rd.render(sc,cam)}
all.forEach(function(o){o.g.visible=false;o.here=0;o.since=0;o.away=1});queue=all.slice();
function stop(){if(raf!==null)cancelAnimationFrame(raf);raf=null;clearInterval(tm);tm=null}
function jalan(){if(raf!==null||ditutup||document.hidden)return;if(!paused)tm=setInterval(tick,1200);last=performance.now();raf=requestAnimationFrame(frame)}
document.addEventListener("visibilitychange",function(){if(document.hidden)stop();else jalan()});
window.addEventListener("pagehide",stop);window.addEventListener("pageshow",jalan);
window.addEventListener("message",function(e){if(e.origin!==location.origin||e.source!==window.parent)return;var d=e.data&&e.data.type||e.data;
  if(d==="kantor-stop"){ditutup=true;stop()}else if(d==="kantor-start"){ditutup=false;rs();jalan()}});
tick();jalan();
})();
