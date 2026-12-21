// All data stays on the same origin. Only the selected clip is indexed in memory.
const analysis = (() => {
  const layer = $('mapLayer'), focus = $('focusLayer');
  const ctx = layer.getContext('2d'), marker = focus.getContext('2d');
  const {stride} = Motion;
  let jobKey, revision, worker, meta, tracks, track, summary, summaries;
  let view = 'heat', start, end, lastFrame, animation, pending, pageSize = 10;
  const format = (n, digits=2) => n.toLocaleString('id-ID',{maximumFractionDigits:digits});
  const seconds = count => format(count/meta.fps,3)+' dtk';
  const percent = value => format(100*value,1)+'%';
  function timestamp(frame) {
    const ms = Math.round(frame*1000/meta.fps);
    return clock(ms/1000)+','+String(ms%1000).padStart(3,'0').replace(/0$/,'');
  }
  function frameNow() {
    return Math.min(meta.frame_count-1,Math.max(0,Math.floor(player.currentTime*meta.fps+1e-5)));
  }
  function stopLoading() {
    pitchUI.hide();
    perfUI.hide();
    worker?.terminate();
    worker = null;
    cancelAnimationFrame(animation);
    cancelAnimationFrame(pending);
    jobKey = meta = tracks = track = summaries = summary = null;
    lastFrame = -1;
  }
  function hide() {
    if(jobKey) stopLoading();
    $('analysisMessage').hidden = $('trackList').hidden = true;
  }
  function message(text, retry=false) {
    $('workspace').hidden = $('trackList').hidden = true;
    const status = $('analysisMessage');
    status.hidden=false;
    status.textContent=text;
    if(retry) {
      const button=document.createElement('button');
      button.textContent='Muat ulang';
      button.onclick=()=>{stopLoading();show(selected())};
      status.append(button);
    }
  }
  function show(job) {
    const options=jobs.filter(j=>refineUI.available(j)||j.id===job?.id);
    const clip=$('clip');
    const html=options.map(j=>{
      const detail=j.id==='sample'?'Contoh':new Date(j.created*1000).toLocaleString('id-ID');
      return '<option value="'+j.id+'">'+escapeText(j.name)+' · '+detail+'</option>';
    }).join('');
    if(clip.innerHTML!==html)clip.innerHTML=html;
    clip.value=job?.id||'';
    if(!refineUI.available(job)){
      stopLoading();
      message(job?.status==='error'?'Tracking gagal. Buka Dashboard untuk mencoba lagi.':'Pilih video yang sudah selesai atau tunggu proses tracking selesai.');
      return;
    }
    if(job.id===jobKey&&revision===refineUI.revision(job)){
      $('workspace').hidden=!summary;
      if(summary){drawMap();drawFocus(true)}
      return;
    }
    stopLoading();
    jobKey=job.id;
    revision=refineUI.revision(job);
    $('refinePlayer').hidden=true;
    $('groupFilter').hidden=true;
    message('Membaca hasil tracking lokal…');
    const reader=worker=new Worker('read-tracks.js?v=2');
    function failed(){
      if(worker!==reader)return;
      reader.terminate();
      worker=null;
      message('Data tracking tidak dapat dibaca. Periksa berkas JSON dan server lokal.',true);
    }
    reader.onerror=failed;
    reader.onmessage=({data})=>{
      if(worker!==reader)return;
      if(data.error){failed();return}
      if('progress' in data){
        message('Membaca hasil tracking lokal · '+percent(data.progress));
        return;
      }
      reader.terminate();
      worker=null;
      if(!data.tracks.length){
        message(job.result?.review?'Belum ada ID yang cukup pasti. Buka Pemain dan tinjau potongan untuk memberi ID.':'Tidak ada ID yang terdeteksi. Pilih video lain untuk melihat analisis.');
        return;
      }
      meta=data.meta;
      tracks=data.tracks;
      if(meta.profiles)tracks.sort((a,b)=>a.id-b.id);
      $('teamFilter').value='';
      $('groupFilter').hidden=!meta.profiles;
      track=tracks.find(t=>t.id===registryUI.focus())||tracks[0];
      registryUI.clearFocus();
      start=0;end=meta.frame_count;
      for(const c of [layer,focus]){c.width=meta.width;c.height=meta.height}
      for(const id of ['startRange','endRange'])$(id).max=end;
      $('trackId').innerHTML=tracks.slice().sort((a,b)=>a.id-b.id)
        .map(t=>'<option value="'+t.id+'">'+refineUI.label(meta,t.id)+' · '+seconds(t.n)+' dalam video</option>').join('');
      $('filterId').value='';
      pageSize=10;
      $('analysisMessage').hidden=true;
      $('workspace').hidden=$('trackList').hidden=false;
      updateRange();
      if(!Motion.locate(track,frameNow()) && player.readyState>=1) goTo(summary.first);
    };
    reader.postMessage(url(job,'json'));
  }
  $('clip').onchange=()=>{active=$('clip').value;render()};

  function goTo(frame){
    if(frame==null || !meta)return;
    player.pause();
    player.currentTime=(frame+.05)/meta.fps;
    syncTime();
    drawFocus(true);
  }
  function choose(id, jump=true) {
    const next=tracks.find(t=>t.id===id);
    if(!next)return;
    track=next;
    showPlayer();
    drawList();
    if(jump && !Motion.locate(track,frameNow()))goTo(summary.first);
  }
  $('trackId').onchange=()=>choose(Number($('trackId').value));
  $('firstSeen').onclick=()=>goTo(summary.first);
  $('lastSeen').onclick=()=>goTo(summary.last);
  $('filterId').oninput=()=>{pageSize=10;drawList()};
  $('teamFilter').onchange=()=>{pageSize=10;drawList()};
  $('moreIds').onclick=()=>{pageSize+=20;drawList()};
  $('trackRows').onclick=e=>{
    const row=e.target.closest('[data-track]');
    if(!row)return;
    choose(Number(row.dataset.track));
    $('workspace').scrollIntoView({block:'start'});
  };

  function updateRange(){
    $('startRange').value=start;
    $('endRange').value=end;
    $('period').style.setProperty('--start',100*start/meta.frame_count+'%');
    $('period').style.setProperty('--end',100*end/meta.frame_count+'%');
    for(const [which,value] of [['start',start],['end',end]]){
      $(which+'Time').textContent=timestamp(value);
      $(which+'Range').setAttribute('aria-valuetext',timestamp(value));
    }
    summaries=tracks.map(t=>Motion.summarize(t,start,end)).sort((a,b)=>b.count-a.count||a.id-b.id);
    showPlayer();
    drawList();
    syncTime();
  }
  function adjust(edge){
    player.pause();
    if(edge==='start')start=Math.min(+$('startRange').value,end-1);
    else end=Math.max(+$('endRange').value,start+1);
    cancelAnimationFrame(pending);
    pending=requestAnimationFrame(()=>{
      updateRange();
      goTo(edge==='start'?start:end-1);
    });
  }
  $('startRange').oninput=()=>adjust('start');
  $('endRange').oninput=()=>adjust('end');
  $('resetPeriod').onclick=()=>{
    cancelAnimationFrame(pending);
    start=0;end=meta.frame_count;
    updateRange();
  };

  function showPlayer(){
    summary=summaries.find(s=>s.id===track.id);
    refineUI.profile(meta,track.id);
    $('trackId').value=track.id;
    $('seenTime').textContent=seconds(summary.count);
    $('coverage').value=summary.ratio;
    $('frameCount').textContent=format(summary.count)+' dari '+format(end-start)+' frame · '+percent(summary.ratio);
    for(const [id,frame] of [['firstSeen',summary.first],['lastSeen',summary.last]]){
      $(id).disabled=frame===null;
      $(id).textContent=frame===null?'—':timestamp(frame);
    }
    $('meanScore').textContent=summary.count?percent(summary.score):'—';
    $('segments').textContent=format(summary.spans.length);
    $('exportTrack').disabled=$('saveMap').disabled=!summary.count;
    drawMap();
    drawFocus(true);
  }

  function drawList(){
    const filter=$('filterId').value.trim().replace(/^#/, '');
    const team=$('teamFilter').value;
    const rows=summaries.filter(s=>s.count&&String(refineUI.slot(meta,s.id)).includes(filter)&&
      (!team||meta.profiles?.[s.id]?.team===team));
    $('idCount').textContent=rows.length+' ID';
    $('moreIds').hidden=rows.length<=pageSize;
    $('trackRows').innerHTML=rows.slice(0,pageSize).map(s=>
      '<tr data-track="'+s.id+'" class="'+(s.id===track.id?'picked':'')+'">'+
      '<td><button class="plain" aria-pressed="'+(s.id===track.id)+'">'+refineUI.dot(meta,s.id)+refineUI.label(meta,s.id)+'</button></td>'+
      '<td>'+seconds(s.count)+'</td><td><canvas width="800" height="12" aria-label="'+s.spans.length+' segmen"></canvas></td>'+
      '<td>'+percent(s.ratio)+'</td></tr>').join('')||
      '<tr><td colspan="4">Tidak ada ID yang cocok dalam rentang ini.</td></tr>';
    $('trackRows').querySelectorAll('canvas').forEach((canvas,i)=>{
      const c=canvas.getContext('2d'), scale=canvas.width/(end-start);
      c.fillStyle=rows[i].id===track.id?'#00875f':'#77cab1';
      for(const [first,after] of rows[i].spans)c.fillRect((first-start)*scale,0,Math.max(1,(after-first)*scale),canvas.height);
    });
  }

  function dot(c,x,y,r,fill,border){
    c.beginPath();c.arc(x,y,r,0,Math.PI*2);
    c.fillStyle=fill;c.fill();
    c.strokeStyle=border;c.lineWidth=Math.max(1,r*.3);c.stroke();
  }
  function drawPath(){
    const d=summary.data, unit=Math.max(1,layer.width/640);
    ctx.lineCap='round';ctx.lineJoin='round';
    ctx.beginPath();
    for(let i=summary.from;i<summary.to;i+=stride){
      if(i===summary.from||d[i]!==d[i-stride]+1)ctx.moveTo(d[i+1],d[i+2]);
      ctx.lineTo(d[i+1],d[i+2]);
    }
    ctx.lineWidth=unit*4;ctx.strokeStyle='#092536b0';ctx.stroke();
    ctx.lineWidth=unit*2;ctx.strokeStyle='#f7fffe';ctx.stroke();
    let offset=summary.from;
    for(const [first,after] of summary.spans){
      dot(ctx,d[offset+1],d[offset+2],4*unit,'#02b9de','white');
      offset+=(after-first)*stride;
      if(after-first>1)dot(ctx,d[offset-stride+1],d[offset-stride+2],4*unit,'#fe8838','white');
    }
  }
  function drawMap(){
    ctx.clearRect(0,0,layer.width,layer.height);
    if(perfMode()){
      perfUI.show({jobKey,meta,tracks,summary,start,end,frameNow,goTo,choose,timestamp,download,fileBase});
      return;
    }
    if(fieldMode()){
      pitchUI.show({jobKey,meta,tracks,summary,start,end,layer,frameNow,goTo,choose,timestamp,download,fileBase});
      return;
    }
    const heat=view==='heat';
    for(const name of ['heat','path']){
      $(name).classList.toggle('active',name===view);
      $(name).setAttribute('aria-pressed',String(name===view));
    }
    $('legend').innerHTML=heat?'Jarang <span class="scale"></span> Sering':
      '<span class="begin"></span> Awal <span class="finish"></span> Akhir';
    if(!summary.count){$('legend').textContent='ID tidak terlihat dalam rentang ini.';return}
    if(heat)Motion.paintHeat(ctx,summary,meta);else drawPath();
  }
  $('heat').onclick=()=>{view='heat';drawMap()};
  $('path').onclick=()=>{view='path';drawMap()};

  function drawFocus(force=false){
    if(!summary)return;
    const frame=frameNow();
    if(!force&&frame===lastFrame)return;
    lastFrame=frame;
    if(fieldMode())pitchUI.frame(frame);
    if(perfMode())perfUI.frame(frame);
    marker.clearRect(0,0,focus.width,focus.height);
    const box=frame>=start&&frame<end?Motion.locate(track,frame):null;
    $('visibleNow').textContent=box?'Terlihat':'Tidak terlihat';
    $('visibleNow').classList.toggle('absent',!box);
    if(!box)return;
    const u=Math.max(.6,Math.max(meta.width,meta.height)/960);
    const {x,y,w,h}=box;
    marker.lineWidth=u*2;
    marker.strokeStyle='white';
    marker.shadowColor='#001630aa';
    marker.shadowBlur=u*4;
    marker.strokeRect(x-w/2-u*2,y-h-u*2,w+u*4,h+u*4);
    marker.font='bold '+18*u+'px "Plus Jakarta Sans", sans-serif';
    const identity=meta.profiles?.[track.id];
    const text=identity?.number?identity.team+' #'+identity.number:refineUI.label(meta,track.id), tw=marker.measureText(text).width+16*u;
    const left=Math.max(0,Math.min(focus.width-tw,x-tw/2)), top=Math.max(0,y-h-32*u);
    marker.fillStyle='#164ce9';
    marker.beginPath();marker.roundRect(left,top,tw,27*u,5*u);marker.fill();
    marker.shadowBlur=0;
    marker.textBaseline='middle';marker.fillStyle='white';marker.fillText(text,left+8*u,top+14*u);
    dot(marker,x,y,5*u,'#205afb','white');
  }
  focus.onclick=e=>{
    if(!summary)return;
    const rect=focus.getBoundingClientRect();
    const scale=Math.min(rect.width/meta.width,rect.height/meta.height);
    const x=(e.clientX-rect.left-rect.width/2)/scale+meta.width/2;
    const y=(e.clientY-rect.top-rect.height/2)/scale+meta.height/2;
    const id=Motion.hit(tracks,frameNow(),x,y,6/scale);
    if(id!=null)choose(id,false);
    else toast('Tidak ada ID di titik ini. Pilih pemain lain atau gunakan daftar ID.');
  };
  function tick(){
    if(!summary)return;
    if(frameNow()>=end){goTo(end-1);return}
    drawFocus();
    if(!player.paused)animation=requestAnimationFrame(tick);
  }
  player.addEventListener('play',()=>{
    if(!summary)return;
    if(frameNow()<start||frameNow()>=end-1)player.currentTime=start/meta.fps;
    cancelAnimationFrame(animation);
    tick();
  });
  for(const event of ['seeked','loadeddata','pause'])player.addEventListener(event,()=>drawFocus(true));

  function download(blob,name){
    if(!blob){toast('Berkas gagal dibuat.');return}
    const link=document.createElement('a');
    link.href=URL.createObjectURL(blob);link.download=name;
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),30000);
  }
  const fileBase=()=>selected().name.replace(/\.[^.]+$/,'')+'-ID'+refineUI.slot(meta,track.id)+'-P'+track.id+'-'+start+'-'+(end-1);
  $('exportTrack').onclick=()=>{
    const csv=['frame,time_s,person_id,slot,foot_x_px,foot_y_px,confidence,segment\r\n'];
    const {from,to,data}=summary;
    let segment=0;
    for(let i=from;i<to;i+=stride){
      if(i===from||data[i]!==data[i-stride]+1)segment++;
      csv.push([data[i],(data[i]/meta.fps).toFixed(5),track.id,refineUI.slot(meta,track.id),data[i+1].toFixed(3),data[i+2].toFixed(3),data[i+5].toFixed(4),segment].join(',')+'\r\n');
    }
    download(new Blob(csv,{type:'text/csv;charset=utf-8'}),fileBase()+'.csv');
  };
  $('saveMap').onclick=()=>{
    if(player.readyState<2){toast('Tunggu hingga video siap.');return}
    const image=document.createElement('canvas');
    image.width=meta.width;
    const margin=Math.ceil(meta.width/20);
    image.height=meta.height+margin;
    const c=image.getContext('2d');
    c.drawImage(player,0,0,meta.width,meta.height);
    c.drawImage(layer,0,0);
    c.fillStyle='#101f39';c.fillRect(0,meta.height,image.width,margin);
    c.font='600 '+margin*.39+'px "Plus Jakarta Sans", sans-serif';c.fillStyle='white';c.textBaseline='middle';
    const label=view==='heat'?'Heatmap · biru ke merah, jarang ke sering':'Lintasan · biru awal, oranye akhir';
    c.fillText(refineUI.label(meta,track.id)+'  ·  '+label+'  ·  '+timestamp(start)+' – '+timestamp(end),margin*.4,meta.height+margin/2,image.width-margin*.8);
    const name=fileBase()+(view==='heat'?'-heatmap':'-lintasan')+'.png';
    image.toBlob(blob=>download(blob,name));
  };

  function bounds(){
    if(!summary)return null;
    return [start/meta.fps,(end-1+.05)/meta.fps];
  }
  function timeLabel(){
    return summary?timestamp(frameNow())+' / '+timestamp(end):null;
  }
  return {show,hide,bounds,timeLabel};
})();
