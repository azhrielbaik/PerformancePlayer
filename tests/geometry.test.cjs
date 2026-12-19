const {test} = require('node:test');
const assert = require('node:assert/strict');
const G = require('../pitchtrack/dist/geometry.js');
const translation = x=>[1,0,x,0,1,0,0,0,1];
const anchor = (frame,x,cut=false)=>({frame,matrix:translation(x),cut});
const meta = {width:1000,height:500};

test('interpolates manual anchors without crossing a manual scene cut',()=>{
  const at=G.timeline({anchors:[anchor(1,0),anchor(11,.5),anchor(12,.2,true)]});
  assert.deepEqual(G.project(at(6).inv,.75,.5),[.5,.5]);
  assert.equal(at(11).h[2],.5);
  assert.equal(at(12).h[2],.2);
  assert.notEqual(at(11).group,at(12).group);
});

test('camera motion cancels a pan and skips scenes with no reference',()=>{
  const camera=[[0,0,1,0,0,0,1,0],[4,0,1,0,.4,0,1,0],[5,1,1,0,0,0,1,0]];
  const at=G.timeline({useCamera:true,camera,anchors:[anchor(2,.2)]});
  for(let frame=0;frame<5;frame++){
    const xy=G.project(at(frame).inv,.25+frame*.1,.5);
    assert.ok(Math.abs(xy[0]-.25)<1e-8);
  }
  assert.equal(at(5),null);
  const data=[0,250,100,0,0,.5,1,30,100,0,0,.9,2,450,100,0,0,.9,5,200,100,0,0,.9];
  const result=G.mapTrack({from:0,to:data.length,data},meta,at);
  assert.equal(result.outside,1);
  assert.equal(result.missing,1);
  assert.deepEqual(result.points.map(p=>p.segment),[1,2]);
});

test('singular matrices, empty anchors and points at infinity are not mapped',()=>{
  assert.equal(G.timeline({anchors:[]})(20),null);
  assert.equal(G.inverse([0,0,0,0,0,0,0,0,0]),null);
  assert.equal(G.project([1,0,0,0,1,0,0,1,0],.5,0),null);
});

