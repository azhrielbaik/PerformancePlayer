// V4 shares the player, ID selection, calibrated track and time range with V2/V3.
const perfUI=(()=>{
  let state,config,at,stats,runs,settings={...Kinematics.defaults},request,poll;
  const chart=$('speedGraph'), cursor=$('graphCursor'), scrub=$('graphSeek');
  const fmt=(value,digits=2)=>value.toLocaleString('id-ID',{maximumFractionDigits:digits});
  const metric=(id,value,unit='')=>{
    $(id).replaceChildren(value==null?'—':fmt(value));
    if(value!=null&&unit){
      const suffix=document.createElement('span');
      suffix.textContent=' '+unit;
      $(id).append(suffix);
    }
  };

  function hide(){
    request?.abort();
    clearTimeout(poll);
    state=config=at=stats=runs=request=null;
    $('perfSummary').hidden=$('sprintPanel').hidden=true;
  }
  function unavailable(text,action=''){
    stats=runs=null;
    $('speedView').hidden=$('sprintPanel').hidden=true;
    $('speedCSV').disabled=true;
    $('perfMessage').hidden=false;
    $('perfMessage').replaceChildren(text);
    if(action){
      const link=document.createElement('a');
      link.className='button';
      link.href='#lapangan';
      link.textContent=action;
      $('perfMessage').append(link);
    }
    $('perfNote').textContent='';
    for(const id of ['totalMeters','avgSpeed','topSpeed','totalRuns','speedNow'])metric(id,null);
  }
  async function load(){
    const controller=request=new AbortController();
    const url='/api/pitch/'+state.jobKey;
    const get=async suffix=>{
      const res=await fetch(url+suffix,{signal:controller.signal,cache:'no-store'});
      if(!res.ok)throw Error();
      return res.json();
    };
    try{
      const result=await get('');
      if(request!==controller)return;
      if(result.status?.state==='running'){
        unavailable('Koreksi kamera sedang diproses. Grafik akan muncul setelah selesai.');
        async function check(){
          try{
            const status=await get('/camera');
            if(request!==controller)return;
            if(status.state==='running')poll=setTimeout(check,1500);
            else load();
          }catch{if(request===controller)unavailable('Server lokal tidak merespons. Muat ulang halaman.')}
        }
        poll=setTimeout(check,1500);
        return;
      }
      if(!result.anchors.length){
        unavailable('Kalibrasi video ini terlebih dahulu agar posisi dapat dihitung dalam meter.','Kalibrasi lapangan');
        return;
      }
      if(result.useCamera&&!result.camera.length){
        unavailable('Koreksi kamera belum tersedia. Periksa acuan dan status kamera di Lapangan.','Periksa kamera');
        return;
      }
      config=result;
      at=Geometry.timeline(config);
      calculate();
    }catch(e){
      if(controller.signal.aborted)return;
      unavailable('Kalibrasi tidak dapat dimuat. Periksa server lokal dan muat ulang halaman.','Buka Lapangan');
    }
  }
  function show(next){
    if(state?.jobKey!==next.jobKey){
      hide();
      state=next;
      $('perfSummary').hidden=false;
      $('perfId').replaceChildren(...state.tracks.slice().sort((a,b)=>a.id-b.id)
        .map(t=>new Option(refineUI.label(state.meta,t.id),String(t.id))));
      $('perfId').value=state.summary.id;
      unavailable('Memuat kalibrasi lokal…');
      load();
      return;
    }
    const changed=next.summary!==state.summary;
    state=next;
    $('perfId').value=state.summary.id;
    if(config&&changed)calculate();
  }
  $('perfId').onchange=()=>state.choose(Number($('perfId').value));
  function calculate(){
    const {meta,summary,end,start}=state;
    const mapped=Geometry.mapTrack(summary,meta,at);
    if(!mapped.points.length){
      if(!summary.count)unavailable('ID ini tidak terlihat. Pilih pemain lain atau perluas rentang waktu.');
      else if(mapped.missing)unavailable('Sudut kamera dalam rentang ini belum memiliki acuan.','Tambah acuan');
      else unavailable('Semua posisi ID ini berada di luar lapangan. Pilih pemain lain atau periksa kalibrasi.','Periksa kalibrasi');
      return;
    }
    stats=Kinematics.estimate(mapped.points,config,meta.fps);
    if(!stats.intervals.length){
      unavailable('Belum ada lintasan yang cukup panjang dan stabil. Gunakan rentang dengan minimal 0,5 detik gerak berurutan.','Periksa kalibrasi');
      return;
    }
    $('perfMessage').hidden=true;
    $('speedView').hidden=$('sprintPanel').hidden=false;
    $('speedCSV').disabled=false;
    metric('totalMeters',stats.distance,'m');
    metric('avgSpeed',stats.average,'km/jam');
    metric('topSpeed',stats.peak.speed,'km/jam');
    const duration=(end-start-1)/meta.fps;
    $('measuredTime').textContent=fmt(stats.seconds)+' dari '+fmt(duration)+' detik terukur';
    const partial=stats.intervals.length<end-start-1;
    const note=partial?'Jeda deteksi dan bagian yang tidak dapat diukur dilewati. ':'';
    $('perfNote').textContent=note+(config.useCamera?'Koreksi kamera aktif.':config.anchors.length===1?
      'Satu acuan dipakai untuk kamera tetap. Periksa kalibrasi jika kamera bergerak.':'Pergerakan kamera diperkirakan dari beberapa acuan.');
    scrub.min=start;scrub.max=end-1;
    updateRuns();
  }

  function updateRuns(){
    if(!stats)return;
    runs=Kinematics.sprints(stats,settings);
    metric('totalRuns',runs.length);
    $('thresholdLegend').textContent='Ambang '+fmt(settings.threshold)+' km/jam';
    $('runCSV').disabled=!runs.length;
    $('eventList').hidden=!runs.length;
    const meters=runs.reduce((sum,r)=>sum+r.meters,0);
    const seconds=runs.reduce((sum,r)=>sum+r.seconds,0);
    const criteria=fmt(settings.threshold)+' km/jam selama minimal '+fmt(settings.minDuration)+' detik';
    $('runSummary').textContent=runs.length?
      fmt(runs.length)+' sprint · '+fmt(meters)+' m · '+fmt(seconds)+' detik pada ambang '+criteria+'.':
      'Tidak ada sprint yang mencapai '+criteria+' dalam waktu terukur.';
    const labels=Array.from($('eventList').querySelectorAll('th'),th=>th.textContent);
    $('runRows').innerHTML=runs.map((r,i)=>{
      const cells=[state.timestamp(r.start),state.timestamp(r.end),fmt(r.seconds)+' dtk',
        fmt(r.meters)+' m',fmt(r.peak.speed)+' km/jam'];
      return '<tr>'+cells.map((v,j)=>'<td data-label="'+labels[j]+'">'+v+'</td>').join('')+
        '<td><button class="plain" data-sprint="'+i+'">'+icon('play')+'Lihat sprint</button></td></tr>';
    }).join('');
    drawChart();
    frame(state.frameNow());
  }
  $('runSettings').onsubmit=e=>{
    e.preventDefault();
    settings={threshold:$('minSpeed').valueAsNumber,minDuration:$('minTime').valueAsNumber};
    updateRuns();
  };
  $('resetRuns').onclick=()=>{
    settings={...Kinematics.defaults};
    $('minSpeed').value=settings.threshold;
    $('minTime').value=settings.minDuration;
    updateRuns();
  };
  function jump(n){
    state.goTo(n);
    $('workspace').scrollIntoView({block:'nearest'});
  }
  $('peakJump').onclick=()=>jump(stats.peak.frame);
  $('runRows').onclick=e=>{
    const btn=e.target.closest('[data-sprint]');
    if(btn)jump(runs[Number(btn.dataset.sprint)].start);
  };
  scrub.oninput=()=>{if(stats)state.goTo(+scrub.value)};

  // The chart is static while playing. A separate cursor follows the video.
  function drawChart(){
    if(!stats||!chart.clientWidth)return;
    const {start,end,meta}=state;
    const w=chart.clientWidth,h=chart.clientHeight,ratio=Math.min(2,devicePixelRatio||1);
    chart.width=Math.round(w*ratio);chart.height=Math.round(h*ratio);
    const c=chart.getContext('2d');
    c.scale(ratio,ratio);
    const l=31,r=w-10,t=12,b=h-29;
    const max=5*Math.ceil(Math.max(10,stats.peak.speed,settings.threshold)/5);
    const x=f=>l+(f-start)/(end-1-start)*(r-l);
    const y=v=>b-(b-t)*v/max;
    const line=(x0,y0,x1,y1,color,width=1)=>{
      c.strokeStyle=color;c.lineWidth=width;
      c.beginPath();c.moveTo(x0,y0);c.lineTo(x1,y1);c.stroke();
    };
    c.font='12px "Plus Jakarta Sans", sans-serif';c.fillStyle='#647087';c.textBaseline='middle';
    c.textAlign='right';
    for(let i=0;i<=5;i++){
      const v=i*max/5;
      line(l,y(v),r,y(v),'#e5ebf4');c.fillText(v,l-9,y(v));
    }
    const count=w<450?3:5;
    for(let i=0;i<count;i++){
      const f=Math.round(start+(end-1-start)*i/(count-1));
      c.textAlign=i===0?'left':i===count-1?'right':'center';
      const label=(end-start)/meta.fps<10?fmt(f/meta.fps,2)+' s':clock(f/meta.fps);
      c.fillText(label,x(f),b+18);
    }
    for(const run of runs){
      c.fillStyle='#fff0d8';
      c.fillRect(x(run.start),t,x(run.end)-x(run.start),b-t);
    }
    const fill=c.createLinearGradient(0,t,0,b);
    fill.addColorStop(0,'#00ad794d');fill.addColorStop(1,'#00ad7908');
    c.lineJoin='round';
    const rows=stats.intervals;
    for(let i=0;i<rows.length;){
      const first=rows[i],path=new Path2D();
      path.moveTo(x(first.frame),y(first.speed));
      let last;
      while(i<rows.length&&rows[i].part===first.part){
        last=rows[i++];
        path.lineTo(x(last.frame+.5),y(last.speed));
      }
      path.lineTo(x(last.frame+1),y(last.speed));
      c.lineWidth=2.4;c.strokeStyle='#00875f';c.stroke(path);
      path.lineTo(x(last.frame+1),b);path.lineTo(x(first.frame),b);
      path.closePath();c.fillStyle=fill;c.fill(path);
    }
    c.setLineDash([6,5]);line(l,y(settings.threshold),r,y(settings.threshold),'#d97712',1.6);c.setLineDash([]);
    const peak=stats.peak;
    c.beginPath();c.arc(x(peak.frame+.5),y(peak.speed),4.5,0,Math.PI*2);
    c.fillStyle='#00875f';c.fill();c.strokeStyle='#fff';c.lineWidth=2;c.stroke();
    frame(state.frameNow());
  }
  function frame(n){
    if(!stats)return;
    const row=Kinematics.atFrame(stats.intervals,n);
    metric('speedNow',row?.speed,'km/jam');
    const fraction=(n-state.start)/(state.end-1-state.start);
    cursor.style.left=(31+fraction*(chart.clientWidth-41))+'px';
    scrub.value=n;
    scrub.setAttribute('aria-valuetext',state.timestamp(n)+' · '+(row?fmt(row.speed)+' km/jam':'Tidak terukur'));
  }
  new ResizeObserver(drawChart).observe(chart);

  function exportCSV(sprintsOnly){
    const {fileBase,download,summary,meta}=state;
    const tags=[summary.id,refineUI.slot(meta,summary.id),settings.threshold,settings.minDuration];
    const head='person_id,slot,threshold_kmh,min_duration_s,';
    const rows=[];
    if(sprintsOnly){
      rows.push(head+'sprint,start_s,end_s,duration_s,distance_m,peak_kmh,peak_s');
      runs.forEach((r,i)=>rows.push([...tags,i+1,(r.start/meta.fps).toFixed(5),(r.end/meta.fps).toFixed(5),
        r.seconds.toFixed(5),r.meters.toFixed(4),r.peak.speed.toFixed(4),(r.peak.frame/meta.fps).toFixed(5)].join(',')));
    }else{
      rows.push(head+'start_frame,start_s,end_s,segment,speed_kmh,interval_m,total_m,sprint');
      let index=0;
      for(const row of stats.intervals){
        while(index<runs.length&&row.frame>=runs[index].end)index++;
        const sprint=runs[index]?.start<=row.frame?index+1:'';
        rows.push([...tags,row.frame,(row.frame/meta.fps).toFixed(5),((row.frame+1)/meta.fps).toFixed(5),row.part,
          row.speed.toFixed(4),row.meters.toFixed(6),row.distance.toFixed(4),sprint].join(','));
      }
    }
    download(new Blob([rows.join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'}),fileBase()+(sprintsOnly?'-sprint':'-performa')+'.csv');
  }
  $('speedCSV').onclick=()=>exportCSV(false);
  $('runCSV').onclick=()=>exportCSV(true);
  return {show,frame,hide};
})();
