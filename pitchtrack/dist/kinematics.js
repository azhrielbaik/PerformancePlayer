// Input is a single player's calibrated track from Geometry.mapTrack.
// Each measurement belongs to [frame,frame+1), never to a missing frame.
const Kinematics = (() => {
  const defaults = {threshold:25, minDuration:.5};
  const maxKmh=45, noiseKmh=.5, windowSeconds=.5;

  function estimate(points,{length,width},fps){
    if(![length,width,fps].every(n=>Number.isFinite(n)&&n>0))throw new RangeError('Skala waktu atau lapangan tidak valid.');
    const intervals=[];
    const span=Math.max(1,Math.ceil(fps*windowSeconds));
    const maxStep=.8+maxKmh/(3.6*fps);
    let rejected=0, breaks=0, short=0, part=0, distance=0, peak=null;

    function measure(start,stop){
      if(stop-start<=span){short+=stop-start;return}
      // Fit x(t),y(t) separately in a centred window. Keep the full window
      // at each end and use coordinates relative to the first frame for stability.
      const n=span+1, centre=span/2;
      const denominator=n*(n*n-1)/12;
      let left=start,sx=0,sy=0,tx=0,ty=0;
      for(let j=0;j<n;j++){
        const p=points[start+j];
        sx+=p.x; sy+=p.y; tx+=p.x*j; ty+=p.y*j;
      }
      let connected=false;
      for(let i=start;i<stop-1;i++){
        const target=Math.min(stop-n,Math.max(start,i-Math.floor(span/2)));
        if(left<target){
          const first=points[left], last=points[left+n];
          sx-=first.x;sy-=first.y;
          tx+=span*last.x-sx;ty+=span*last.y-sy;
          sx+=last.x;sy+=last.y;
          left++;
        }
        const dx=length*(tx-centre*sx)/denominator;
        const dy=width*(ty-centre*sy)/denominator;
        let meters=Math.hypot(dx,dy);
        let speed=meters*fps*3.6;
        if(!Number.isFinite(speed)||speed>maxKmh+1e-6){
          rejected++;connected=false;continue;
        }
        if(speed<noiseKmh){speed=0;meters=0}
        if(!connected){part++;connected=true}
        distance+=meters;
        const row={frame:points[i].frame,part,meters,speed,distance};
        intervals.push(row);
        if(!peak||speed>peak.speed)peak=row;
      }
    }

    let start=0;
    for(let i=1;i<points.length;i++){
      const a=points[i-1],b=points[i];
      const continuous=b.segment===a.segment && b.frame===a.frame+1;
      const jump=continuous&&Math.hypot((b.x-a.x)*length,(b.y-a.y)*width)>maxStep;
      if(!continuous||jump){
        measure(start,i);start=i;
        if(jump)breaks++;
      }
    }
    measure(start,points.length);
    const seconds=intervals.length/fps;
    return {fps,intervals,seconds,distance:seconds?distance:null,peak,
      average:seconds?3.6*distance/seconds:null,rejected,breaks,short};
  }

  function sprints({intervals,fps},{threshold,minDuration}=defaults){
    if(!Number.isFinite(threshold)||threshold<=0||threshold>maxKmh||
        !Number.isFinite(minDuration)||minDuration<=0)throw new RangeError('Pengaturan sprint tidak valid.');
    const events=[];
    let run;
    function finish(){
      if(run && (run.end-run.start)/fps+1e-9>=minDuration){
        run.seconds=(run.end-run.start)/fps;
        events.push(run);
      }
      run=null;
    }
    for(const row of intervals){
      if(run&&(run.part!==row.part||run.end!==row.frame))finish();
      if(row.speed+1e-6<threshold){finish();continue}
      if(!run)run={start:row.frame,part:row.part,meters:0,peak:row};
      run.end=row.frame+1;
      run.meters+=row.meters;
      if(row.speed>run.peak.speed)run.peak=row;
    }
    finish();
    return events;
  }

  function atFrame(intervals,frame){
    let a=0,b=intervals.length;
    while(a<b){
      const mid=Math.floor((a+b)/2);
      if(intervals[mid].frame<frame)a=mid+1;else b=mid;
    }
    return intervals[a]?.frame===frame?intervals[a]:null;
  }

  return {defaults,estimate,sprints,atFrame};
})();
if(typeof module!=='undefined')module.exports=Kinematics;
