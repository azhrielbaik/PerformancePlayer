const pitchUI=(()=>{
  const base=document.createElement('canvas'),field=$('tactics'),dialog=$('calDialog');
  let state,config,model,at,mapped,heat=true,players=[],poll,session=0,editor,busy=false;
  const decimal=n=>n.toLocaleString('id-ID',{maximumFractionDigits:2});
  const ready=()=>!!(state&&config&&at);
  const cleanAnchor=({frame,cut,points})=>({frame,cut,points});
  const markerColors=['#234bfd','#f56812','#aa36da','#028899','#db2372','#9c5b19'];

  async function request(suffix='',payload){
    const res=await fetch('/api/pitch/'+state.jobKey+suffix,payload?
      {method:'POST',headers:{'X-PitchTrack':'1','Content-Type':'application/json'},body:JSON.stringify(payload)}:
      {cache:'no-store'});
    const result=await res.json();
    if(!res.ok)throw Error(typeof result.detail==='string'?result.detail:'Kalibrasi tidak dapat dimuat.');
    return result;
  }
  function hide(){
    if(!state)return;
    session++;
    clearTimeout(poll);
    state=config=model=at=mapped=editor=null;
    busy=false;
    if(dialog.open)dialog.close();
    $('calPanel').hidden=true;
  }
  function message(text){
    $('fieldEmpty').hidden=!text;
    $('fieldEmpty').textContent=text;
  }
  function show(data){
    const changed=state?.jobKey!==data.jobKey;
    if(changed)hide();
    state=data;
    $('fieldId').value=state.summary.id;
    if(!changed){
      if(ready())update();
      return;
    }
    $('calPanel').hidden=false;
    $('fieldId').innerHTML=state.tracks.slice().sort((a,b)=>a.id-b.id)
      .map(t=>'<option value="'+t.id+'">'+refineUI.label(state.meta,t.id)+'</option>').join('');
    $('fieldId').value=state.summary.id;
    $('editAnchor').disabled=$('fieldCSV').disabled=$('fieldPNG').disabled=$('cameraButton').disabled=true;
    for(const id of ['position','pitchFrame','mappedCount','fieldSize','calHint','anchorList','cameraInfo','fieldInfo','camMode'])$(id).textContent='';
    field.width=field.width;
    message('Memuat kalibrasi…');
    load();
  }
  async function load(){
    const stamp=session;
    try{
      const result=await request();
      if(stamp!==session)return;
      config=result;
      setup();
      if(config.status.state==='running')watchCamera(stamp);
    }catch(e){
      if(stamp!==session)return;
      message('Kalibrasi belum dapat dimuat. Periksa server lokal dan muat ulang halaman.');
      $('calHint').textContent=e.message;
    }
  }
  function setup(){
    const {length,width,anchors,useCamera,camera}=config;
    model=Field.diagram(length,width);
    at=Geometry.timeline(config);
    $('fieldSize').textContent=decimal(length)+' × '+decimal(width)+' m';
    $('camMode').textContent=!anchors.length?'Belum diatur':useCamera&&camera.length?'Kamera otomatis':anchors.length===1?'Kamera tetap':'Beberapa acuan';
    $('camMode').classList.toggle('queued',!anchors.length);
    $('calHint').textContent=config.automatic?
      'Acuan otomatis dari garis tepi dan lingkaran tengah. Periksa ukuran lapangan dan keselarasan garis putus-putus sebelum memakai angka performa.':anchors.length?
      'Pilih waktu untuk memeriksa acuan. Garis putus-putus seharusnya mengikuti marka asli. Nilai piksel menunjukkan selisih proyeksi pada titik acuan.':
      'Jeda video saat beberapa garis terlihat jelas, lalu pilih Tandai acuan. Gunakan garis tengah, lingkaran tengah atau sudut kotak penalti.';
    $('anchorList').replaceChildren();
    for(const a of anchors){
      const button=document.createElement('button');
      button.textContent=state.timestamp(a.frame)+' · '+a.points.length+' titik'+
        (a.points.length>4?' · '+decimal(a.error)+' px':'')+(a.cut?' · Sudut baru':'');
      button.title='Selisih proyeksi pada titik acuan '+decimal(a.error)+' px';
      button.onclick=()=>{
        if(a.frame<state.start||a.frame>=state.end)$('resetPeriod').click();
        state.goTo(a.frame);
        $('workspace').scrollIntoView({block:'start'});
      };
      $('anchorList').append(button);
    }
    $('editAnchor').disabled=false;
    const running=config.status.state==='running';
    $('cameraButton').disabled=running||busy||!anchors.length;
    $('cameraButton').textContent=running?'Memproses kamera…':useCamera&&camera.length?'Matikan koreksi':'Ikuti kamera';
    $('cameraInfo').textContent=running?'Progres '+config.status.progress+'%':
      config.status.state==='error'?config.status.error:
      useCamera&&camera.length?'Koreksi pergeseran dan zoom aktif. Tambah acuan jika marka bergeser atau tampilan kamera berubah.':
      'Untuk video bergerak, aktifkan koreksi kamera lokal atau tambahkan acuan di beberapa waktu.';
    update();
  }
  function update(){
    mapped=Geometry.mapTrack(state.summary,state.meta,at);
    Field.draw(base,config,model);
    Field.track(base,mapped.points,heat);
    field.width=base.width;field.height=base.height;
    const count=mapped.points.length;
    $('fieldId').value=state.summary.id;
    $('mappedCount').textContent=count+' dari '+state.summary.count+' posisi terpetakan';
    $('fieldCSV').disabled=$('fieldPNG').disabled=!count;
    $('fieldInfo').textContent=(state.jobKey==='sample'?'Contoh memakai acuan perkiraan. ':'')+
      'Koordinat dihitung dari sudut kiri atas denah. '+
      (mapped.missing?mapped.missing+' posisi tanpa acuan dilewati. ':'')+
      (mapped.outside?mapped.outside+' posisi di luar lapangan dilewati. ':'')+
      (heat?'Merah berarti lebih sering teramati.':'Biru menandai awal segmen, oranye menandai akhir.');
    frame(state.frameNow());
  }
  function frame(n){
    if(!ready())return;
    const {meta,tracks,summary,layer}=state;
    const cal=at(n), ctx=field.getContext('2d');
    $('pitchFrame').textContent='Frame '+(n+1);
    $('backFrame').disabled=n<=state.start;
    $('nextFrame').disabled=n>=state.end-1;
    $('editAnchor').textContent=config.anchors.some(a=>a.frame===n)?'Edit acuan':'Tandai acuan';
    layer.getContext('2d').clearRect(0,0,layer.width,layer.height);
    if(cal&&$('showLines').checked)Field.markings(layer,model,cal.h);
    ctx.drawImage(base,0,0);
    players=[];
    $('position').textContent='Tidak terlihat';
    if(!cal){
      $('position').textContent='Belum terpetakan';
      message(config.anchors.length?'Sudut kamera ini perlu acuan baru.':'Tandai minimal empat titik acuan untuk melihat posisi pemain.');
      return;
    }
    message('');
    for(const t of tracks){
      const box=Motion.locate(t,n);
      if(!box)continue;
      const p=Geometry.project(cal.inv,box.x/meta.width,box.y/meta.height);
      const chosen=t.id===summary.id;
      if(!Geometry.inside(p)){
        if(chosen)$('position').textContent='Di luar lapangan';
        continue;
      }
      const pos=Field.pixel(field,...p);
      players.push({pos,id:t.id,chosen});
      if(chosen)$('position').textContent='X '+decimal(p[0]*config.length)+' m  ·  Y '+decimal(p[1]*config.width)+' m';
    }
    ctx.save();
    ctx.textAlign='center';ctx.textBaseline='middle';
    for(const {pos,id,chosen} of players.sort((a,b)=>a.chosen-b.chosen)){
      ctx.shadowColor='#123e4670';ctx.shadowBlur=6;
      const radius=chosen?28:Math.max(19,Math.min(26,10500/Math.max(1,field.clientWidth)));
      const tint={A:'#65e4fd',B:'#ffdf60','?':'#dfd3ff'}[meta.profiles?.[id]?.team];
      Field.dot(ctx,pos,radius,chosen?'#235bff':tint||'#f9fffe',chosen?'white':'#10594e');
      ctx.shadowBlur=0;
      ctx.font='bold '+Math.round(radius*1.1)+'px "Plus Jakarta Sans", sans-serif';
      ctx.fillStyle=chosen?'white':'#10594e';ctx.fillText(refineUI.slot(state.meta,id),pos[0],pos[1]+1);
    }
    ctx.restore();
  }
  function coords(c,e){
    const r=c.getBoundingClientRect();
    return [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height];
  }
  field.onclick=e=>{
    if(!ready())return;
    const [x,y]=coords(field,e);
    let nearest,distance=34;
    for(const obj of players){
      const delta=Math.hypot(obj.pos[0]-x*field.width,obj.pos[1]-y*field.height);
      if(delta<distance){distance=delta;nearest=obj.id}
    }
    if(nearest!=null)state.choose(nearest,false);
  };
  $('fieldId').onchange=()=>state.choose(+$('fieldId').value);
  $('showLines').onchange=()=>frame(state.frameNow());
  $('backFrame').onclick=()=>state.goTo(Math.max(state.start,state.frameNow()-1));
  $('nextFrame').onclick=()=>state.goTo(Math.min(state.end-1,state.frameNow()+1));
  for(const id of ['fieldHeat','fieldPath'])$(id).onclick=()=>{
    heat=id==='fieldHeat';
    for(const name of ['fieldHeat','fieldPath']){
      $(name).classList.toggle('active',name===id);
      $(name).setAttribute('aria-pressed',String(name===id));
    }
    if(ready())update();
  };
  $('fieldCSV').onclick=()=>{
    const rows=['frame,time_s,person_id,slot,x_m,y_m,confidence,segment,length_m,width_m\r\n'];
    const {length,width}=config;
    for(const p of mapped.points){
      rows.push([p.frame,(p.frame/state.meta.fps).toFixed(5),state.summary.id,refineUI.slot(state.meta,state.summary.id),(p.x*length).toFixed(3),
        (p.y*width).toFixed(3),p.score.toFixed(4),p.segment,length,width].join(',')+'\r\n');
    }
    state.download(new Blob(rows,{type:'text/csv;charset=utf-8'}),state.fileBase()+'-lapangan.csv');
  };
  $('fieldPNG').onclick=()=>{
    const output=document.createElement('canvas');
    output.width=base.width;output.height=base.height+72;
    const c=output.getContext('2d');
    c.drawImage(base,0,0);
    c.fillStyle='#14223a';c.fillRect(0,base.height,output.width,72);
    c.fillStyle='white';c.font='600 26px "Plus Jakarta Sans", sans-serif';
    c.fillText(refineUI.label(state.meta,state.summary.id)+'   ·   '+(heat?'Heatmap':'Lintasan')+'   ·   '+$('fieldSize').textContent+
      '   ·   '+state.timestamp(state.start)+' – '+state.timestamp(state.end)+'   ·   Estimasi',32,base.height+46,1250);
    const {download,fileBase}=state,name=fileBase()+(heat?'-heatmap':'-lintasan')+'-lapangan.png';
    output.toBlob(blob=>download(blob,name));
  };

  async function save(changes){
    const stamp=session;
    const input={length:config.length,width:config.width,useCamera:config.useCamera,
      anchors:config.anchors.map(cleanAnchor),...changes};
    const result=await request('',input);
    if(stamp!==session)return;
    Object.assign(config,result);
      config.automatic=false;
    setup();
  }
  function watchCamera(stamp){
    clearTimeout(poll);
    poll=setTimeout(async()=>{
      if(stamp!==session)return;
      try{
        const status=await request('/camera');
        if(stamp!==session)return;
        if(status.state!=='running'){await load();return}
        $('cameraInfo').textContent='Mengikuti kamera · '+status.progress+'%';
        watchCamera(stamp);
      }catch(e){
        if(stamp===session)$('cameraInfo').textContent='Koneksi terputus. Muat ulang halaman untuk melihat status.';
      }
    },1000);
  }
  $('cameraButton').onclick=async()=>{
    const stamp=session;
    busy=true;$('cameraButton').disabled=true;
    try{
      const enable=!config.useCamera||!config.camera.length;
      await save({useCamera:enable});
      if(stamp!==session)return;
      if(enable&&!config.camera.length){
        const status=await request('/camera',{});
        if(stamp!==session)return;
        config.status=status;
        watchCamera(stamp);
      }
    }catch(e){toast(e.message)}
    finally{
      if(session===stamp){busy=false;setup()}
    }
  };

  const videoCanvas=$('frameCanvas'),pitchCanvas=$('pitchCanvas');
  function dimensions(){
    return {length:Number($('pitchLength').value),width:Number($('pitchWidth').value)};
  }
  function drawEditor(){
    const {length,width}=dimensions();
    const valid=length>=45&&length<=130&&width>=25&&width<=100&&length>width;
    const dim=valid?{length,width}:config;
    const layout=Field.diagram(dim.length,dim.width);
    editor.marks=layout.marks;
    Field.draw(pitchCanvas,dim,layout);
    const pc=pitchCanvas.getContext('2d'),vc=videoCanvas.getContext('2d');
    vc.drawImage(editor.still,0,0);
    if($('snap').checked){
      for(const p of layout.marks)Field.dot(pc,Field.pixel(pitchCanvas,...p),10,'#ffde4f','#143a28');
    }
    function number(canvas,pos,index){
      const c=canvas.getContext('2d'),unit=canvas.width/640;
      Field.dot(c,pos,11*unit,markerColors[index%markerColors.length]);
      c.font='bold '+13*unit+'px "Plus Jakarta Sans", sans-serif';
      c.fillStyle='white';c.textAlign='center';c.textBaseline='middle';c.fillText(index+1,pos[0],pos[1]);
    }
    const {pairs,pending}=editor;
    pairs.forEach(([u,v,x,y],i)=>{
      number(videoCanvas,[u*videoCanvas.width,v*videoCanvas.height],i);
      number(pitchCanvas,Field.pixel(pitchCanvas,x,y),i);
    });
    if(pending)number(videoCanvas,[pending[0]*videoCanvas.width,pending[1]*videoCanvas.height],pairs.length);
    $('videoStep').classList.toggle('stepActive',!pending);
    $('pitchStep').classList.toggle('stepActive',!!pending);
    $('pairCount').textContent=pairs.length+' pasangan · '+(pending?'Pilih lokasi di denah':pairs.length<4?'Pilih titik di video':'Tambah titik atau simpan');
    $('saveAnchor').disabled=!valid||pairs.length<4||!!pending||busy;
    $('undoPoint').disabled=$('clearPoints').disabled=!pairs.length&&!pending;
    $('calError').textContent=valid?'':'Periksa panjang dan lebar lapangan.';
  }
  $('editAnchor').onclick=()=>{
    if(!ready()||player.readyState<2||player.seeking){toast('Tunggu hingga frame siap.');return}
    player.pause();
    const frame=state.frameNow(),anchor=config.anchors.find(a=>a.frame===frame);
    const still=document.createElement('canvas');
    still.width=videoCanvas.width=state.meta.width;
    still.height=videoCanvas.height=state.meta.height;
    still.getContext('2d').drawImage(player,0,0,still.width,still.height);
    editor={still,frame,pairs:anchor?anchor.points.slice():[],pending:null};
    $('calTitle').textContent='Kalibrasi · '+state.timestamp(frame);
    $('pitchLength').value=config.length;$('pitchWidth').value=config.width;
    $('sceneCut').checked=!!anchor?.cut;
    $('removeAnchor').hidden=!anchor;
    $('removeAnchor').textContent='Hapus acuan';
    $('snap').checked=true;
    drawEditor();
    dialog.showModal();
  };
  $('dismissCal').onclick=()=>dialog.close();
  dialog.onclose=()=>{editor=null};
  dialog.oncancel=e=>{if(busy)e.preventDefault()};
  for(const id of ['pitchLength','pitchWidth','snap'])$(id).oninput=drawEditor;
  videoCanvas.onclick=e=>{
    if(editor.pairs.length>=32)return;
    editor.pending=coords(videoCanvas,e);
    drawEditor();
  };
  pitchCanvas.onclick=e=>{
    if(!editor.pending){$('calError').textContent='Tandai titik di video terlebih dahulu.';return}
    const p=Field.toField(...coords(pitchCanvas,e));
    let target=p;
    if($('snap').checked){
      let dist=0.027;
      for(const mark of editor.marks){
        const d=Math.hypot(mark[0]-p[0],mark[1]-p[1]);
        if(d<dist){dist=d;target=mark}
      }
    }
    if(!Geometry.inside(target)){$('calError').textContent='Pilih bagian dalam garis lapangan.';return}
    editor.pairs.push([...editor.pending,...target]);
    editor.pending=null;drawEditor();
  };
  $('undoPoint').onclick=()=>{
    if(editor.pending)editor.pending=null;else editor.pairs.pop();
    drawEditor();
  };
  $('clearPoints').onclick=()=>{editor.pairs=[];editor.pending=null;drawEditor()};
  async function commit(remove){
    if(busy||!editor)return;
    const anchors=config.anchors.filter(a=>a.frame!==editor.frame).map(cleanAnchor);
    if(!remove)anchors.push({frame:editor.frame,points:editor.pairs,cut:$('sceneCut').checked});
    busy=true;
    $('dismissCal').disabled=$('removeAnchor').disabled=$('saveAnchor').disabled=true;
    try{
      await save(remove?{anchors}:{...dimensions(),anchors});
      dialog.close();
      toast(remove?'Acuan dihapus.':'Kalibrasi tersimpan di komputer ini.');
    }catch(e){
      $('calError').textContent=e.message;
    }finally{
      busy=false;
      $('dismissCal').disabled=$('removeAnchor').disabled=$('saveAnchor').disabled=false;
      if(ready())setup();
    }
  }
  $('removeAnchor').onclick=()=>{
    if($('removeAnchor').textContent==='Hapus acuan'){
      $('removeAnchor').textContent='Ya, hapus acuan';return;
    }
    commit(true);
  };
  $('saveAnchor').onclick=()=>commit(false);
  return {show,hide,frame};
})();
