// Maps normalised pitch coordinates to normalised image coordinates.
// A separate camera motion timeline lets corrections reuse the optical flow.
const Geometry=(()=>{
  const identity=[1,0,0,0,1,0,0,0,1];
  function multiply(a,b){
    return a.map((_,i)=>{
      const r=i-i%3,c=i%3;
      return a[r]*b[c]+a[r+1]*b[c+3]+a[r+2]*b[c+6];
    });
  }
  function inverse([a,b,c,d,e,f,g,h,i]){
    const m=[e*i-f*h,c*h-b*i,b*f-c*e,f*g-d*i,a*i-c*g,c*d-a*f,d*h-e*g,b*g-a*h,a*e-b*d];
    const det=a*m[0]+b*m[3]+c*m[6];
    return Math.abs(det)<1e-10?null:m.map(n=>n/det);
  }
  function project(m,x,y){
    const z=m[6]*x+m[7]*y+m[8];
    if(!Number.isFinite(z)||Math.abs(z)<1e-9)return null;
    return [(m[0]*x+m[1]*y+m[2])/z,(m[3]*x+m[4]*y+m[5])/z];
  }
  function previous(list,frame){
    let low=0,high=list.length;
    while(low<high){
      const mid=(low+high)>>1;
      if(list[mid].frame<=frame)low=mid+1;else high=mid;
    }
    return low-1;
  }
  function blend(a,b,frame){
    if(!a)return b.m;
    if(!b||a.frame===frame)return a.m;
    const alpha=(frame-a.frame)/(b.frame-a.frame);
    return a.m.map((v,i)=>v+(b.m[i]-v)*alpha);
  }
  function timeline(config){
    const camera=config.useCamera?config.camera.map(([frame,scene,...m])=>({frame,scene,m:[...m,0,0,1]})):[];
    const cuts=config.anchors.filter(a=>a.cut);
    function motion(frame){
      const i=previous(camera,frame),a=camera[i],b=camera[i+1];
      const scene=a?.scene||0;
      const group=scene+'/'+previous(cuts,frame);
      return {group, m:a?blend(a,b?.scene===scene?b:null,frame):identity};
    }
    const groups=new Map();
    for(const a of config.anchors){
      const {group,m}=motion(a.frame),inv=inverse(m);
      if(!inv)continue;
      const adjusted=multiply(inv,a.matrix);
      if(!groups.has(group))groups.set(group,[]);
      groups.get(group).push({frame:a.frame,m:adjusted});
    }
    return frame=>{
      const {group,m}=motion(frame), list=groups.get(group);
      if(!list)return null;
      const i=previous(list,frame);
      const h=multiply(m,blend(list[i],list[i+1],frame));
      const inv=inverse(h);
      return inv?{h,inv,group}:null;
    };
  }
  function inside(p){
    return p && p.every(n=>Number.isFinite(n)&&n>=-1e-8&&n<=1+1e-8);
  }
  function mapTrack(summary,meta,at){
    const points=[];
    let missing=0,outside=0,segment=0,lastFrame=-2,lastGroup;
    for(let i=summary.from;i<summary.to;i+=6){
      const d=summary.data,frame=d[i],cal=at(frame);
      if(!cal){missing++;continue}
      const p=project(cal.inv,d[i+1]/meta.width,d[i+2]/meta.height);
      if(!inside(p)){outside++;continue}
      if(lastFrame+1!==frame||cal.group!==lastGroup)segment++;
      points.push({frame,x:p[0],y:p[1],score:d[i+5],segment});
      lastFrame=frame;lastGroup=cal.group;
    }
    return {points,missing,outside};
  }
  return {timeline,project,inverse,multiply,inside,mapTrack};
})();
if(typeof module!=='undefined')module.exports=Geometry;
