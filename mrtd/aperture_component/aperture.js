"use strict";
const canvas=document.querySelector("canvas"),ctx=canvas.getContext("2d"),panel=document.querySelector(".panel");
const tile=document.createElement("canvas"),tileCtx=tile.getContext("2d");
const reduced=window.matchMedia("(prefers-reduced-motion: reduce)");
let payload,openedAt,cycleId,scheduled=false,tileKey;
function send(type,fields={}){window.parent.postMessage({isStreamlitMessage:true,type,...fields},"*");}
function requestPaint(){if(!scheduled){scheduled=true;requestAnimationFrame(paint);}}
function resize(){
 const box=canvas.getBoundingClientRect(),ratio=window.devicePixelRatio||1;
 const n=Math.max(1,Math.round(box.width*ratio));
 if(canvas.width!==n||canvas.height!==n){canvas.width=n;canvas.height=n;}
 send("streamlit:setFrameHeight",{height:Math.ceil(panel.getBoundingClientRect().height)});requestPaint();
}
function noise(frame){
 const key=`${payload.seed}:${payload.strength}:${frame}`;
 if(key===tileKey)return;
 tile.width=36;tile.height=32;const pixels=tileCtx.createImageData(36,32);
 let state=(payload.seed+Math.imul(frame,0x9e3779b9))>>>0;
 for(let i=0;i<pixels.data.length;i+=4){
  state=(Math.imul(1664525,state)+1013904223)>>>0;
  const offset=(state>>>24)-128,light=offset>=0,color=light?255:0;
  pixels.data[i]=pixels.data[i+1]=pixels.data[i+2]=color;
  pixels.data[i+3]=Math.round(255*Math.abs(offset)/128*payload.strength/(light ? 0.84 : 0.16));
 }
 tileCtx.putImageData(pixels,0,0);tileKey=key;
}
function paint(now){
 scheduled=false;if(!payload)return;
 const n=canvas.width;
 ctx.setTransform(1,0,0,1,0,0);ctx.globalAlpha=1;ctx.fillStyle="#0d1929";ctx.fillRect(0,0,n,n);
 ctx.save();ctx.beginPath();ctx.arc(n/2,n/2,n/2-2,0,2*Math.PI);ctx.clip();
 ctx.fillStyle="#12283d";ctx.fillRect(0,0,n,n);
 ctx.save();ctx.globalAlpha=payload.opacity;ctx.fillStyle=payload.cold?"#000000":"#edf4fa";
 if(payload.flood)ctx.fillRect(0,0,n,n);
 else{
  ctx.translate(n/2,n/2);ctx.scale(n/76.2,n/76.2);
  if(payload.horizontal)ctx.rotate(Math.PI/2);
  for(const [x0,y0,x1,y1] of payload.rectangles)ctx.fillRect(x0,y0,x1-x0,y1-y0);
 }
 ctx.restore();
 if(payload.strength){
  const frame=reduced.matches?0:Math.floor((now-openedAt)/1000*payload.rate);
  noise(frame);ctx.imageSmoothingEnabled=false;ctx.drawImage(tile,0,0,n,n);
 }
 ctx.restore();
 if(payload.strength&&!reduced.matches)requestPaint();
}
window.addEventListener("message",({source,data})=>{
 if(source!==window.parent||data?.type!=="streamlit:render")return;
 const next=data.args.payload;
 if(next.cycle_id!==cycleId){cycleId=next.cycle_id;openedAt=performance.now();tileKey=undefined;}
 payload=next;resize();
});
new ResizeObserver(resize).observe(panel);
send("streamlit:componentReady",{apiVersion:1});resize();
