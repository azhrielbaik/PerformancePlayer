// Pitch coordinates start at the top-left corner of the plan, in metres.
const Field=(()=>{
  const pad=.036;
  function diagram(length,width){
    const mx=length/2,my=width/2;
    const lines=[],marks=[[mx,my],[mx,0],[mx,width],[0,0],[0,width],[length,0],[length,width]];
    function arc(x,y,r,a=0,b=Math.PI*2){
      lines.push(Array.from({length:97},(_,i)=>{
        const angle=a+(b-a)*i/96;
        return [x+Math.cos(angle)*r,y+Math.sin(angle)*r];
      }));
    }
    lines.push([[0,0],[length,0],[length,width],[0,width],[0,0]],[[mx,0],[mx,width]]);
    arc(mx,my,9.15);arc(mx,my,.24);
    marks.push([mx-9.15,my],[mx+9.15,my],[mx,my-9.15],[mx,my+9.15]);
    for(const side of [1,-1]){
      const end=side===1?0:length;
      for(const [depth,half] of [[16.5,20.16],[5.5,9.16]]){
        if(my<=half)continue;
        const x=end+side*depth;
        const box=[[end,my-half],[x,my-half],[x,my+half],[end,my+half]];
        lines.push(box);marks.push(...box);
      }
      const centre=end+side*11;
      if(my>20.16){
        marks.push([centre,my]);arc(centre,my,.24);
        const theta=Math.acos(5.5/9.15),angle=side===1?0:Math.PI;
        arc(centre,my,9.15,angle-theta,angle+theta);
        for(const sign of [-1,1])marks.push([end+side*16.5,my+sign*Math.sin(theta)*9.15]);
      }
    }
    const norm=([x,y])=>[x/length,y/width];
    return {lines:lines.map(path=>path.map(norm)),marks:marks.map(norm)};
  }
  function rect(canvas){
    const {width:w,height:h}=canvas;
    return [pad*w,pad*h,w*(1-2*pad),h*(1-2*pad)];
  }
  function pixel(c,x,y){
    const [l,t,w,h]=rect(c);
    return [l+w*x,t+h*y];
  }
  function toField(x,y){
    return [(x-pad)/(1-2*pad),(y-pad)/(1-2*pad)];
  }
  function dot(ctx,[x,y],r,color,stroke='white'){
    ctx.fillStyle=color;ctx.beginPath();ctx.arc(x,y,r,0,2*Math.PI);ctx.fill();
    if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=r*.2;ctx.stroke()}
  }
  function markings(c,model,h=null){
    const ctx=c.getContext('2d');
    ctx.save();
    ctx.beginPath();
    for(const line of model.lines){
      line.forEach(([x,y],i)=>{
        const p=h?Geometry.project(h,x,y):pixel(c,x,y);
        if(!p)return;
        if(h){p[0]*=c.width;p[1]*=c.height}
        if(!i)ctx.moveTo(...p);else ctx.lineTo(...p);
      });
    }
    ctx.strokeStyle=h?'#73ffed':'#ecfff4cf';
    ctx.lineWidth=Math.max(c.width/470,1.5);
    if(h){ctx.shadowColor='#003b45';ctx.shadowBlur=3;ctx.setLineDash([c.width/100,c.width/160])}
    ctx.stroke();ctx.restore();
  }
  function draw(c,config,model){
    c.width=1320;c.height=Math.round(c.width*config.width/config.length);
    const ctx=c.getContext('2d');
    ctx.fillStyle='#106449';ctx.fillRect(0,0,c.width,c.height);
    const [l,t,w,h]=rect(c);
    for(let i=0;i<12;i++){
      ctx.fillStyle=i%2?'#177c59':'#1a845e';
      ctx.fillRect(l+w*i/12,t,w/12+1,h);
    }
    markings(c,model);
  }
  function track(c,points,heat){
    if(!points.length)return;
    const ctx=c.getContext('2d');
    if(heat){
      const data=new Float32Array(points.length*6);
      for(let i=0;i<points.length;i++){
        const xy=pixel(c,points[i].x,points[i].y);
        data[6*i+1]=xy[0];data[6*i+2]=xy[1];
      }
      Motion.paintHeat(ctx,{data,from:0,to:data.length},c);
      return;
    }
    ctx.lineJoin=ctx.lineCap='round';
    ctx.beginPath();
    points.forEach((p,i)=>{
      const pos=pixel(c,p.x,p.y);
      if(i===0||p.segment!==points[i-1].segment)ctx.moveTo(...pos);
      else ctx.lineTo(...pos);
    });
    ctx.strokeStyle='#0c3635c4';ctx.lineWidth=12;ctx.stroke();
    ctx.strokeStyle='#ffe364';ctx.lineWidth=7;ctx.stroke();
    for(let i=0;i<points.length;i++){
      const p=points[i],pos=pixel(c,p.x,p.y);
      if(p.segment!==points[i-1]?.segment)dot(ctx,pos,10,'#11c9ff');
      else if(p.segment!==points[i+1]?.segment)dot(ctx,pos,10,'#ff8c23');
    }
  }
  return {diagram,draw,dot,markings,pixel,toField,track};
})();
