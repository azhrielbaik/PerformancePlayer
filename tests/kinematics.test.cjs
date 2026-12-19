const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const K=require('../pitchtrack/dist/kinematics.js');
const M=require('../pitchtrack/dist/motion.js');
const G=require('../pitchtrack/dist/geometry.js');
const field={length:105,width:68};
const near=(actual,expected)=>assert.ok(Math.abs(actual-expected)<1e-6,actual+' vs '+expected);
const line=(fps,steps,vx,vy=0)=>Array.from({length:steps+1},(_,frame)=>({
  frame,segment:1,x:(5+vx*frame/fps)/field.length,y:(10+vy*frame/fps)/field.width
}));

test('both axes in metres and elapsed intervals at different frame rates',()=>{
  for(const fps of [10,25,29.97,60]){
    const stats=K.estimate(line(fps,75,3,4),field,fps);
    near(stats.distance,75*5/fps);
    near(stats.seconds,75/fps);
    near(stats.average,18);
    near(stats.peak.speed,18);
    near(stats.intervals.at(-1).distance,stats.distance);
    assert.equal(K.atFrame(stats.intervals,75),null);
    assert.equal(K.atFrame(stats.intervals,74).frame,74);
  }
});

test('stationary or very slow movement has measurable time and zero distance',()=>{
  for(const v of [0,.1]){
    const stats=K.estimate(line(25,50,v),field,25);
    assert.equal(stats.seconds,2);
    assert.equal(stats.distance,0);
    assert.equal(stats.average,0);
    assert.deepEqual(K.sprints(stats),[]);
  }
});

test('empty, short and implausibly fast segments do not produce measurements',()=>{
  for(const points of [[],line(25,12,8),line(25,25,15)]){
    const stats=K.estimate(points,field,25);
    assert.equal(stats.distance,null);
    assert.equal(stats.peak,null);
    assert.equal(stats.seconds,0);
    assert.equal(stats.average,null);
  }
  assert.throws(()=>K.estimate([],field,0),RangeError);
  assert.throws(()=>K.sprints({},{threshold:46,minDuration:1}),RangeError);
});

test('cuts, missing frames and position jumps split runs without adding travel',()=>{
  for(const kind of ['cut','gap','jump']){
    const points=line(20,41,8);
    for(const p of points.slice(21)){
      if(kind==='gap')p.frame++;
      if(kind==='cut')p.segment++;
      if(kind==='jump')p.x+=.4;
    }
    const stats=K.estimate(points,field,20);
    near(stats.distance,16);
    assert.equal(stats.seconds,2);
    assert.equal(K.atFrame(stats.intervals,20),null);
    assert.equal(K.sprints(stats).length,2);
    assert.equal(K.sprints(stats,{threshold:25,minDuration:1.1}).length,0);
  }
});

test('sprint limits are inclusive and require consecutive intervals',()=>{
  const stats=K.estimate(line(20,21,25/3.6),field,20);
  stats.intervals[10].speed=24;
  let runs=K.sprints(stats);
  assert.deepEqual(runs.map(r=>[r.start,r.end,r.seconds]),[[0,10,.5],[11,21,.5]]);
  near(runs[0].meters,25/7.2);
  stats.intervals[2].speed=20;
  runs=K.sprints(stats);
  assert.equal(runs.length,1);
  assert.equal(runs[0].start,11);
});

test('bundled clip uses V3 camera correction and retains real sprint timestamps',async()=>{
  const sample='../pitchtrack/dist/sample/';
  const config={...require(sample+'calibration.json'),camera:require(sample+'camera.json')};
  const bytes=fs.readFileSync(require.resolve(sample+'tracking.json'));
  const {meta,tracks}=await M.read(new Blob([bytes]).stream());
  const summary=M.summarize(tracks.find(t=>t.id===1),0,meta.frame_count);
  const {points}=G.mapTrack(summary,meta,G.timeline(config));
  const stats=K.estimate(points,config,meta.fps);
  assert.equal(stats.intervals.length,199);
  assert.equal(stats.distance.toFixed(2),'26.02');
  assert.equal(stats.peak.speed.toFixed(2),'21.80');
  assert.equal(K.sprints(stats).length,0);
  const runs=K.sprints(stats,{threshold:15,minDuration:.5});
  assert.deepEqual(runs.map(r=>[r.start,r.end]),[[65,133]]);
});
