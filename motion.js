"use strict";
(()=>{
const off=()=>document.body.classList.contains("no-motion");
const add=(tag,cls)=>{const e=document.createElement(tag);e.className=cls;e.setAttribute("aria-hidden","true");document.body.append(e);return e};
const cv=add("canvas","fx"),g=cv.getContext("2d"),wipe=add("div","wipe"),view=document.getElementById("view");
const rnd=(a,b)=>a+Math.random()*(b-a),colors=["#ff5369","#ffb75c","#c32139","#65c4ed"];
const embers=Array.from({length:innerWidth<700?22:50},()=>({x:Math.random(),y:Math.random(),r:rnd(1,3),v:rnd(.02,.07),p:rnd(0,7)}));
let bits=[],prev=performance.now(),shot=0,tx=0;
const burst=(x,y,n,f)=>{if(off())return;for(let i=0;i<n;i++){const a=rnd(0,6.28),v=rnd(.2,1)*f;bits.push({x,y,vx:Math.cos(a)*v,vy:Math.sin(a)*v-f*.6,l:1,c:colors[i%4],a:rnd(0,6)})}};
function ball(x,y,r,spin){g.save();g.translate(x,y);g.rotate(spin);g.fillStyle="#e8741e";g.strokeStyle="#4a2108";g.lineWidth=1.5;g.beginPath();g.arc(0,0,r,0,7);g.fill();g.stroke();
 g.beginPath();g.moveTo(-r,0);g.lineTo(r,0);g.moveTo(0,-r);g.lineTo(0,r);g.stroke();for(const s of[-1,1]){g.beginPath();g.arc(s*r*1.5,0,r*1.15,0,7);g.save();g.beginPath();g.arc(0,0,r,0,7);g.clip();g.beginPath();g.arc(s*r*1.5,0,r*1.15,0,7);g.stroke();g.restore()}g.restore()}
function draw(now){
 requestAnimationFrame(draw);const dt=Math.min(now-prev,50)/1000;prev=now;if(off()){bits=[];return}
 const w=innerWidth,h=innerHeight,d=devicePixelRatio||1;
 if(cv.width!==Math.round(w*d)||cv.height!==Math.round(h*d)){cv.width=Math.round(w*d);cv.height=Math.round(h*d)}
 g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,w,h);
 for(const e of embers){e.y=(e.y-e.v*dt+1)%1;g.globalAlpha=.15+.35*Math.sin(now*.003+e.p)**2;g.fillStyle="#e8455a";g.beginPath();g.arc(e.x*w+Math.sin(now*.001+e.p)*20,e.y*h,e.r,0,7);g.fill()}
 g.globalAlpha=1;const hero=document.querySelector(".home-hero");
 if(hero){const r=hero.getBoundingClientRect(),k=((now-shot)%3800)/1600;
  if(k<1&&r.bottom>0){const at=t=>[r.left+r.width*(.5+.42*t),r.top+r.height*(.85-2.4*t+2.05*t*t)];
   for(let i=8;i>0;i--){const[x,y]=at(Math.max(0,k-i*.025));g.globalAlpha=.25*(1-i/9);g.fillStyle="#ff9a3c";g.beginPath();g.arc(x,y,13*(1-i/12),0,7);g.fill()}
   g.globalAlpha=1;ball(...at(k),14,now*.012)}}
 bits=bits.filter(b=>b.l>0).slice(-400);
 for(const b of bits){b.l-=dt*.8;b.vy+=520*dt;b.x+=b.vx*dt;b.y+=b.vy*dt;b.a+=dt*9;g.save();g.translate(b.x,b.y);g.rotate(b.a);g.globalAlpha=Math.max(0,b.l);g.fillStyle=b.c;g.fillRect(-4,-2,8,4);g.restore()}
}
requestAnimationFrame(draw);
addEventListener("pointerdown",e=>burst(e.clientX,e.clientY,22,260));
addEventListener("pointermove",e=>{if(off()||e.timeStamp-tx<30)return;tx=e.timeStamp;
 for(const c of document.querySelectorAll(".panel,.player-card")){const r=c.getBoundingClientRect(),x=(e.clientX-r.left)/r.width,y=(e.clientY-r.top)/r.height,on=x>0&&x<1&&y>0&&y<1&&!e.target.closest("input,select,table");
  c.style.setProperty("--rx",on?(.5-y)*2.5+"deg":"0deg");c.style.setProperty("--ry",on?(x-.5)*2.5+"deg":"0deg")}});
document.getElementById("primary-nav").addEventListener("click",e=>{if(off()||!e.target.closest("button"))return;
 wipe.animate([{transform:"translateX(-130%) skewX(-12deg)"},{transform:"translateX(130%) skewX(-12deg)"}],{duration:850,easing:"cubic-bezier(.7,0,.3,1)"})});
function count(el){const final=el.textContent,m=final.match(/^([\d.]+)(\D*)$/);if(!m)return;const dp=(m[1].split(".")[1]||"").length,t0=performance.now();let shown=final;
 (function step(now){if(el.textContent!==shown)return;const p=Math.max(0,Math.min(1,(now-t0)/1200));shown=p<1?(m[1]*(1-(1-p)**3)).toFixed(dp)+m[2]:final;el.textContent=shown;if(p<1)requestAnimationFrame(step)})(t0)}
new MutationObserver(list=>{if(off())return;let i=0;
 for(const m of list)for(const n of m.addedNodes){if(n.nodeType!==1)continue;
  const all=s=>[...(n.matches(s)?[n]:[]),...n.querySelectorAll(s)];
  for(const el of all(".panel,.player-card,.stat,.explore-link,tbody tr"))if(i<30)el.animate([{opacity:0,translate:"0 34px",scale:.95},{opacity:1,translate:"0 0",scale:1}],{duration:700,delay:i++*65,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});
  all(".prob-label b,.stat strong,.bar-label strong").forEach(count);
  for(const r of all(".result")){const b=r.getBoundingClientRect();burst(b.left+b.width/2,b.top+40,160,520)}
 }}).observe(view,{childList:true,subtree:true});
})();
