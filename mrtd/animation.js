const canvas=document.getElementById('rig'),ctx=canvas.getContext('2d');
const r=DATA.record,c=DATA.config,start=performance.now();
const travel=r.end_angle-r.start_angle,A=c.wheel_accel_deg_s2;
const peak=Math.min(c.wheel_speed_deg_s,Math.sqrt(Math.abs(travel)*A));
const ramp=peak/A,total=r.motion_s;
function displacement(t){
  t=Math.max(0,Math.min(t,total));let x;
  if(t<ramp)x=.5*A*t*t;
  else if(t<=total-ramp)x=.5*A*ramp*ramp+peak*(t-ramp);
  else x=Math.abs(travel)-.5*A*(total-t)**2;
  return Math.sign(travel)*x;
}
function frame(now){
  const t=(now-start)/1000,angle=r.start_angle+displacement(t),opening=r.open_s-r.start_s;
  const shown=r.presented && t>=opening && t<opening+r.presentation_s;
  ctx.clearRect(0,0,600,500);ctx.save();ctx.translate(300,255);
  ctx.fillStyle='#14243a';ctx.strokeStyle='#38516a';ctx.beginPath();ctx.arc(0,0,196,0,Math.PI*2);ctx.fill();ctx.stroke();
  c.slots.forEach(p=>{
    const a=(180-angle-(p.slot-1)*30)*Math.PI/180,x=152*Math.cos(a),y=-152*Math.sin(a);
    ctx.save();ctx.translate(x,y);ctx.strokeStyle=p.slot===r.slot?'#42e4de':'#6585a4';
    ctx.fillStyle='#12283d';ctx.beginPath();ctx.arc(0,0,33,0,Math.PI*2);ctx.fill();ctx.stroke();
    ctx.rotate((angle+(p.slot-1)*30+(p.orientation==='Horizontal'?90:0))*Math.PI/180);
    ctx.fillStyle='#b8c8d8';const w=p.width_in*25.4*.87;
    if(p.target_type==='Four-bar')for(let b=0;b<4;b++)ctx.fillRect(-3.5*w+2*b*w,-3.5*w,w,7*w);
    else if(p.target_type==='Open aperture'){ctx.beginPath();ctx.arc(0,0,33,0,Math.PI*2);ctx.fill();}
    else if(p.target_type==='Window')ctx.fillRect(-w/2,-w/2,w,w);
    else if(p.target_type==='Crosshair'){const length=c.crosshair_length_in*25.4*.87;ctx.fillRect(-w/2,-length/2,w,length);ctx.fillRect(-length/2,-w/2,length,w);}
    ctx.restore();ctx.fillStyle=p.slot===r.slot?'#42e4de':'#859bb1';ctx.font='18px sans-serif';ctx.textAlign='center';ctx.fillText(p.slot,x,y+46);
  });
  ctx.strokeStyle=shown?'#42e4de':'#f6ad63';ctx.lineWidth=3;ctx.beginPath();ctx.arc(-152,0,33,0,Math.PI*2);ctx.stroke();
  ctx.fillStyle='#42e4de';ctx.font='21px sans-serif';ctx.fillText(c.model,0,6);ctx.restore();
  ctx.textAlign='left';
  const phase=t<r.indexing_s?'INDEXING':t<opening?'THERMAL / OPENING':shown?'PRESENTATION':t<r.cycle_s?'CLOSING':'COMPLETE';
  ctx.fillStyle=shown?'#42e4de':'#f6ad63';ctx.font='25px sans-serif';ctx.fillText(phase,20,34);
  ctx.fillStyle='#d5e3f1';ctx.font='21px sans-serif';ctx.fillText('Slot '+r.slot+' · '+r.target_type,20,482);
  ctx.textAlign='right';ctx.fillText(Math.min(t,r.cycle_s).toFixed(2)+' / '+r.cycle_s.toFixed(2)+' s',580,482);
  if(t<r.cycle_s)requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
