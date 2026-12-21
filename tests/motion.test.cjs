// Run offline with node --test tests/motion.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {createReadStream} = require('node:fs');
const {Readable} = require('node:stream');
const {join} = require('node:path');
const M = require('../pitchtrack/dist/motion.js');

function input(rows) {
  const header={fps:25,width:300,height:150,frame_count:rows.length,bbox_format:'xyxy_px'};
  const body=rows.map((players,frame)=>JSON.stringify({frame,players})).join(',\n');
  return JSON.stringify(header).slice(0,-1)+',"frames":[\n'+body+'\n]}';
}
const stream = s=>new Blob([s]).stream();
const detection=(x,confidence=.5)=>({id:3,bbox:[x-5,10,x+5,50],confidence});

test('substitutions keep separate motion histories even in adjacent frames',async()=>{
  const {tracks}=await M.read(stream(input([[{...detection(10),personId:3}],[{...detection(200),personId:23}]])));
  assert.deepEqual(tracks.map(t=>[t.id,t.n]),[[3,1],[23,1]]);
  assert.equal(M.locate(tracks[0],1),null);
});

test('reads the existing sample across chunk boundaries without changing track IDs',async()=>{
  const file=join(__dirname,'../pitchtrack/dist/sample/tracking.json');
  const data=await M.read(Readable.toWeb(createReadStream(file,{highWaterMark:713})));
  assert.equal(data.tracks.length,46);
  assert.equal(data.meta.frame_count,200);
  const track=data.tracks.find(t=>t.id===4);
  assert.deepEqual(M.summarize(track,0,200).spans,[[0,164],[165,200]]);
  assert.equal(M.locate(track,164),null);
});

test('gaps do not count towards visible time or connect adjacent segments', async()=>{
  const {tracks:[track]}=await M.read(stream(input([[detection(5)],[detection(10,.75)],[],[detection(35,.25)]])));
  const s=M.summarize(track,1,4);
  assert.equal(s.count,2);
  assert.equal(s.ratio,2/3);
  assert.equal(s.score,.5);
  assert.deepEqual(s.spans,[[1,2],[3,4]]);
  assert.deepEqual([s.first,s.last],[1,3]);
  assert.deepEqual(M.locate(track,1),{x:10,y:50,w:10,h:40});
  assert.equal(M.hit([track],1,10,25,0),3);
  assert.equal(M.hit([track],2,10,25,0),undefined);
  const empty=M.summarize(track,2,3);
  assert.equal(empty.count,0);
  assert.equal(empty.score,null);
  assert.equal(empty.first,null);
});

test('heat intensity counts repeated foot locations only within selected frames',async()=>{
  const {tracks:[track],meta}=await M.read(stream(input([[detection(50)],[detection(50)],[detection(250)]])));
  const all=M.density(M.summarize(track,0,3),meta);
  assert.equal(all.peak,2);
  assert.equal(all.values[50*all.w+50],2);
  assert.equal(all.values[50*all.w+250],1);
  const one=M.density(M.summarize(track,2,3),meta);
  assert.equal(one.values[50*one.w+50],0);
  assert.equal(one.peak,1);
});

test('accepts empty detections and rejects incomplete or duplicated data', async()=>{
  assert.deepEqual((await M.read(stream(input([[],[]])))).tracks,[]);
  await assert.rejects(M.read(stream(input([[]]).slice(0,-2))));
  await assert.rejects(M.read(stream(input([[detection(4),detection(7)]]))));
});
