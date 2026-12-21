const registryUI=(()=>{
  let job,data,key,cache,request,pin,saving=false,comparisons=[];
  let reviewRequested=false;
  $('reviewLink').addEventListener('click',()=>{reviewRequested=true});
  const endpoint=id=>'/api/players/'+id;
  const team=t=>t==='?'?'Belum pasti':'Tim '+t;
  const stamp=n=>(n/data.fps).toLocaleString('id-ID',{maximumFractionDigits:2})+' dtk';
  const span=k=>{const f=data.fragments[k];return stamp(f.first)+' – '+stamp(f.last)};
  const known=p=>!!(p.name||p.number);
  const pending=p=>data.lineup&&!p.slot;
  const positions={field:'Pemain lapangan',goalkeeper:'Kiper',referee:'Wasit',unknown:'Belum pasti'};
  const warnings={crossing:'Lintasan berpotongan, ID mungkin tertukar',appearance:'Penampilan pemain berubah',
    number:'Nomor punggung berbeda',jump:'Posisi berpindah tiba-tiba',gap:'Periksa sambungan setelah jeda'};
  const filters={flagged:'Risiko ID',goalkeeper:'Kiper',referee:'Wasit'};
  for(const [value,title] of Object.entries(filters))$('squad').add(new Option(title,value));
  const label=(id,p)=>[pending(p)?'Potongan '+primary(p):refineUI.label({profiles:data.players},id),p.number?'#'+p.number:'',p.name].filter(Boolean).join(' · ');
  const photo=k=>data.fragments[k].photo?'<img alt="Potongan '+k+'" loading="lazy" src="'+endpoint(job.id)+'/photo/'+k+'?v='+job.result.revision+'">':'<i>'+icon('person')+'</i>';
  const entries=()=>Object.entries(data.players);
  const dot=p=>'<span class="teamDot '+(p.team==='A'?'a':p.team==='B'?'b':'unknown')+'"></span>';
  const primary=p=>p.members.reduce((a,b)=>data.fragments[a].frames>=data.fragments[b].frames?a:b);
  const duration=p=>stamp(p.members.reduce((sum,k)=>sum+data.fragments[k].frames,0));
  function hide(){request?.abort();request=null;cache=null;job=data=null;$('clip').disabled=false}
  async function run(id){
    try{
      const res=await fetch(endpoint(id)+'/run',{method:'POST',headers:{'X-PitchTrack':'1'}});
      if(!res.ok)throw Error((await res.json()).detail);
      await refresh(true);
    }catch(e){toast(e.message)}
  }
  function empty(text,action){
    $('rosterReady').hidden=true;$('rosterEmpty').hidden=false;
    $('rosterEmpty').replaceChildren(text);
    if(action){
      const link=document.createElement('a');
      link.className='button';link.href='#dashboard';link.textContent='Buka Dashboard';
      if(action==='run'){
        link.textContent='Lanjutkan proses';link.onclick=e=>{e.preventDefault();run(job.id)};
      }
      $('rosterEmpty').append(link);
    }
  }
  async function show(j){
    if(job?.id!==j?.id){hide();key=null;$('findPlayer').value='';$('squad').value=''}
    job=j;
    $('clipSelect').hidden=false;
    const choices=jobs.filter(o=>o.id!=='sample'&&refineUI.available(o));
    $('clip').replaceChildren(...choices.map(o=>new Option(o.name+' · '+new Date(o.created*1000).toLocaleString('id-ID'),o.id)));
    if(!choices.some(o=>o.id===j?.id))$('clip').prepend(new Option('Pilih video hasil tracking',''));
    $('clip').value=choices.some(o=>o.id===j?.id)?j.id:'';
    $('clip').disabled=!choices.length;
    const v=j?.result;
    if(!v?.available||(!j.tracks&&!v.review)){
      cache=null;request?.abort();data=null;
      if(v?.busy)return empty(v.step+' · '+j.progress+'%');
      if(v?.available)return empty('Belum ada lintasan pemain yang cukup panjang dalam video ini.','home');
      return empty(j?.error||'Pilih video yang sudah diproses. Registri tersedia untuk unggahan lokal.','home');
    }
    if(cache===v.revision){if(data)exportPanel();return}
    cache=v.revision;
    request?.abort();
    const controller=request=new AbortController();
    empty('Membaca registri lokal…');
    try{
      const res=await fetch(endpoint(j.id),{signal:controller.signal,cache:'no-store'});
      if(!res.ok)throw Error();
      const result=await res.json();
      if(controller.signal.aborted)return;
      data=result;
      if(reviewRequested){
        reviewRequested=false;
        key=entries().find(([,p])=>pending(p))?.[0];
        $('squad').value=key?'review':'';
      }
      if(!data.players[key]){
        key=entries().find(([,p])=>!pending(p))?.[0]||entries()[0][0];
        $('squad').value=pending(data.players[key])?'review':'';
      }
      renderAll();
    }catch(e){if(!controller.signal.aborted){cache=null;empty('Registri tidak dapat dimuat. Periksa server lokal.','home')}}
  }
  function exportPanel(){
    const v=job.result;
    const info=v.busy?v.step+' · '+job.progress+'%':job.error||(v.rendered?'Video dan JSON sesuai dengan registri tersimpan.':'Render ulang untuk memperbarui label video.');
    $('rosterExport').innerHTML='<p>'+escapeText(info)+'</p><a class="button" href="'+url(job,'json',true)+'" download>Unduh JSON</a>'+
      (v.rendered?'<a class="button primary" href="'+url(job,'video',true)+'" download>Unduh video</a>':'<button class="primary" id="renderRoster" '+(v.busy?'disabled':'')+'>Render ulang video</button>');
    if($('renderRoster'))$('renderRoster').onclick=()=>run(job.id);
    $('undoRoster').disabled=!data.canUndo||!!v.busy;
    $('playerEditor').inert=!!v.busy;
  }
  function renderAll(){
    $('rosterEmpty').hidden=true;$('rosterReady').hidden=false;
    const players=Object.values(data.players);
    const card=(title,num,desc)=>'<div class="panel"><span>'+title+'</span><strong>'+num+'</strong><small>'+desc+'</small></div>';
    const s=data.stats;
    $('reviewTools').hidden=!data.advanced;
    $('positionLabel').hidden=!data.advanced;
    for(const option of $('squad').options)if(filters[option.value])option.hidden=!data.advanced;
    if(data.advanced){
      $('reviewTools').innerHTML='<strong>'+s.recovered+' sambungan otomatis</strong>'+
        [['flagged',s.flagged+' ID perlu dicek'],['goalkeeper',s.goalkeepers+' kandidat kiper'],['referee',s.referees+' potongan wasit']]
        .map(([value,title])=>'<button type="button" data-filter="'+value+'" aria-pressed="'+($('squad').value===value)+'">'+title+'</button>').join('');
    }
    $('lineupNote').hidden=!s;
    $('showReview').hidden=!s?.review;
    $('squad').querySelector('[value="review"]').hidden=!s;
    $('squadStats').innerHTML=(s?
      card('ID lapangan',s.slots+' / 22',(100*s.assignedDetections/Math.max(1,s.totalDetections)).toLocaleString('id-ID',{maximumFractionDigits:1})+'% deteksi ber-ID')+
      card('Perlu ditinjau',s.review,'kelompok di luar statistik'):
      card('Identitas',players.length,'kelompok lintasan')+card('Profil terisi',players.filter(known).length,'nama atau nomor'))+['A','B'].map(t=>{
        const list=players.filter(p=>p.team===t);
        return card('Pemain awal · Tim '+t,list.filter(p=>p.role==='starter').length+' / 11',list.filter(p=>p.role==='sub').length+' pemain pengganti');
      }).join('');
    list();editor();exportPanel();
  }
  function list(){
    const q=$('findPlayer').value.trim().toLowerCase(),filter=$('squad').value;
    const shown=entries().filter(([id,p])=>{
      if(!label(id,p).toLowerCase().includes(q))return false;
      if(filter==='flagged')return !pending(p)&&p.alerts?.length;
      if(filter==='referee'||filter==='goalkeeper')return p.position===filter;
      if(filter==='review')return pending(p);
      return !pending(p)&&(!filter||p.team===filter||filter==='open'&&!known(p)||filter==='joined'&&p.members.length>1||filter==='sub'&&p.role==='sub');
    });
    for(const btn of $('reviewTools').querySelectorAll('button'))btn.setAttribute('aria-pressed',String(filter===btn.dataset.filter));
    $('playerEditor').hidden=!shown.length;
    if(shown.length&&!shown.some(([id])=>id===key)){key=shown[0][0];editor()}
    $('rosterRows').innerHTML=shown.map(([id,p])=>'<button type="button" data-player="'+id+'" aria-pressed="'+(id===key)+'">'+photo(primary(p))+
      '<span><b>'+escapeText(label(id,p))+'</b><small>'+dot(p)+team(p.team)+' · '+duration(p)+'</small></span>'+
      (p.identityScore!=null?'<em class="'+(p.alerts?.length?'caution':'')+'">'+(p.alerts?.length?'Cek · ':'')+p.identityScore+'/100</em>':
        p.position==='referee'||p.position==='goalkeeper'?'<em>'+positions[p.position]+'</em>':
        p.members.length>1?'<em>'+p.members.length+' bagian</em>':'')+'</button>').join('')||'<p>Tidak ada lintasan yang cocok.</p>';
  }
  function editor(){
    const p=data.players[key],frags=data.fragments;
    $('identityHeading').innerHTML=photo(primary(p))+'<div><h2>'+escapeText(label(key,p))+'</h2><p>'+team(p.team)+' · '+duration(p)+(pending(p)?' · Di luar statistik':'')+'</p></div><button class="plain" id="seePerformance">Lihat performa</button>';
    $('seePerformance').hidden=!!pending(p);
    const info=$('identityEvidence');
    info.hidden=!data.advanced;
    if(data.advanced){
      const reason=p.position==='referee'?'Kandidat wasit tidak masuk statistik pemain. Koreksi kategori jika perlu.':
        p.position==='goalkeeper'?'Perkiraan kiper berdasarkan warna jersey dan posisi dekat gawang. Periksa timnya.':
        pending(p)?'Belum ada cukup bukti untuk menetapkan ID.':'Skor perkiraan berdasarkan kualitas lintasan, konsistensi visual, jumlah cuplikan, dan kekuatan sambungan.';
      info.innerHTML='<div><strong>'+(pending(p)?'Tanpa ID':'Skor identitas '+p.identityScore+'/100')+'</strong><span>'+positions[p.position]+'</span></div>'+
        '<p>'+reason+'</p>'+(p.weakestLink!=null?'<small>Skor sambungan terendah '+p.weakestLink+'/100</small>':'')+
        p.alerts.map(a=>'<button type="button" data-watch="'+a.member+'" data-frame="'+a.frame+'">'+
          warnings[a.reason]+(a.peerSlot?' · ID '+a.peerSlot:'')+' · Putar '+stamp(a.frame)+'</button>').join('');
      $('positionRole').value=p.position;
    }
    $('seePerformance').onclick=()=>{pin=Number(key);location.hash='performa'};
    $('realName').value=p.name;$('shirtTeam').value=p.team;$('shirtNumber').value=p.number;$('squadRole').value=p.role;
    const suggestions=data.advanced?[p.suggestedNumber].filter(Boolean):[...new Set(p.members.map(k=>frags[k].ocr).filter(Boolean))];
    $('ocrHint').dataset.original=suggestions.length?'Saran nomor '+suggestions.join(' / ')+' · Periksa di video.':'Nomor belum terbaca konsisten.';
    slotOptions();
    $('fragmentList').innerHTML='<h2>Lintasan asal</h2>'+p.members.map(k=>'<div class="fragment">'+photo(k)+'<span>Potongan '+k+'<small>'+span(k)+'</small></span><button class="plain" data-watch="'+k+'">Putar</button>'+
      ((data.lineup?k!==p.members[0]:k!==key)?'<button class="plain" data-split="'+k+'">Pisahkan</button>':'')+'</div>').join('');
    comparisons=[];
    const owner={};
    for(const [id,other] of entries())for(const k of other.members)owner[k]=id;
    const matches={};
    for(const link of data.links){
      const a=owner[link.a],b=owner[link.b];
      if(a!==key&&b!==key)continue;
      const other=a===key?b:a;
      if(!matches[other])matches[other]=link;
    }
    for(const [id,q] of entries()){
      if(p.position==='referee'||q.position==='referee')continue;
      if(p.position&&q.position&&p.position!==q.position&&![p.position,q.position].includes('unknown'))continue;
      if(id===key||p.team!=='?'&&q.team!=='?'&&p.team!==q.team)continue;
      if(p.members.some(a=>q.members.some(b=>frags[a].first<=frags[b].last&&frags[a].last>=frags[b].first)))continue;
      const link=matches[id];
      comparisons.push({id,q,link});
    }
    comparisons.sort((a,b)=>(b.link?.score||0)-(a.link?.score||0));
    $('joinTarget').replaceChildren(...comparisons.map(({id,q,link})=>new Option(label(id,q)+' · '+team(q.team)+(link?' · skor '+Math.round(100*link.score)+'/100':' · manual'),id)));
    $('joinTarget').hidden=!comparisons.length;
    preview();
  }
  function preview(){
    const choice=comparisons.find(c=>c.id===$('joinTarget').value);
    if(!choice){$('matchPreview').textContent='Belum ada pasangan yang sesuai.';return}
    const {id,q,link}=choice;
    const p=data.players[key];
    const pair=link?[link.a,link.b]:[primary(p),primary(q)];
    const item=k=>'<div>'+photo(k)+'<span>Potongan '+k+'<small>'+span(k)+'</small><button class="plain" data-watch="'+k+'">Putar</button></span></div>';
    $('matchPreview').innerHTML='<div class="matchPair">'+pair.map(item).join('')+'</div><p>'+
      (link?'Kemiripan visual '+Math.round(link.similarity*100)+'% · Jeda '+link.gap+' dtk'+(link.distance==null?'':' · Jarak '+link.distance+' m')+'. Skor ini hanya petunjuk.':'Tanpa saran otomatis. Periksa kedua cuplikan sebelum menggabungkan.')+
      '</p><button id="mergeNow">Gabungkan kedua lintasan</button>';
    $('mergeNow').onclick=()=>change({op:'merge',other:id});
  }
  $('playerEditor').addEventListener('click',e=>{
    const k=e.target.dataset.watch;
    if(!k)return;
    const part=data.fragments[k],target=Number(e.target.dataset.frame);
    const start=Number.isFinite(target)?Math.max(0,target/data.fps-1.5):part.first/data.fps;
    const end=Number.isFinite(target)?Math.min(job.duration,target/data.fps+2):(part.last+1)/data.fps;
    const source=job;
    modal('Potongan '+k,'<p>'+(Number.isFinite(target)?'Periksa sekitar '+stamp(target):span(k))+' · Kotak biru muncul saat pemain terdeteksi.</p><div id="segmentStage"><video id="partVideo" controls playsinline muted></video><canvas id="partBox"></canvas></div>');
    const video=$('partVideo'),canvas=$('partBox'),ctx=canvas.getContext('2d');
    const fps=data.fps,controller=new AbortController();
    let boxes={},raf;
    canvas.width=source.width;canvas.height=source.height;
    function draw(){
      const t=video.currentTime;
      ctx.clearRect(0,0,canvas.width,canvas.height);
      const box=boxes[Math.floor(t*fps+.0001)];
      if(box){
        const [x,y,r,b]=box;
        ctx.strokeStyle='#fff';ctx.lineWidth=Math.max(5,source.width/220);
        ctx.strokeRect(x,y,r-x,b-y);
        ctx.strokeStyle='#285bf3';ctx.lineWidth*=.65;ctx.strokeRect(x,y,r-x,b-y);
      }
      if(t>=end&&!video.paused){video.pause();video.currentTime=start;return}
      if(!video.paused)raf=requestAnimationFrame(draw);
    }
    video.onloadedmetadata=()=>{video.currentTime=start;video.play().catch(()=>{})};
    video.onplay=()=>{if(video.currentTime>=end||video.currentTime<start)video.currentTime=start;cancelAnimationFrame(raf);draw()};
    video.onseeked=video.onpause=()=>{cancelAnimationFrame(raf);draw()};
    fetch(endpoint(source.id)+'/fragment/'+k+'?rev='+source.result.revision,{signal:controller.signal})
      .then(async res=>{
        if(!res.ok)throw Error();
        boxes=await res.json();
        if(!controller.signal.aborted)video.src=url(source,source.preview?'preview':'original')+'#t='+start+','+end;
      }).catch(()=>{if(!controller.signal.aborted)$('dialogBody').querySelector('p').textContent='Cuplikan tidak tersedia. Muat ulang halaman.'});
    dialog.addEventListener('close',()=>{controller.abort();cancelAnimationFrame(raf);video.pause();video.removeAttribute('src');video.load()},{once:true});
  });
  async function change(action){
    if(saving||!data)return;
    const id=job.id;
    saving=true;
    try{
      const res=await fetch(endpoint(id),{method:'POST',headers:{'Content-Type':'application/json','X-PitchTrack':'1'},body:JSON.stringify({...action,id:key,revision:data.revision})});
      const next=await res.json();
      if(!res.ok)throw Error(next.detail||'Gagal menyimpan profil.');
      if(job?.id===id){
        const first=data.players[key]?.members[0];
        data=next;cache=data.revision;
        key=entries().find(([,p])=>p.members.includes(first))?.[0]||entries()[0][0];
        $('findPlayer').value='';
        $('squad').value=pending(data.players[key])?'review':'';
        renderAll();
        toast('Registri tersimpan di komputer ini.');
      }
      await refresh(true);
    }catch(e){toast(e.message)}finally{saving=false}
  }
  function slotOptions(){
    const referee=data.advanced&&$('positionRole').value==='referee';
    for(const id of ['shirtTeam','squadRole','shirtNumber'])$(id).disabled=!!referee;
    if(referee){
      $('shirtTeam').value='?';$('squadRole').value='unknown';$('shirtNumber').value='';
    }
    $('ocrHint').textContent=$('ocrHint').dataset.original;
    const team=$('shirtTeam').value,role=$('squadRole').value,box=$('playerSlot');
    const enabled=data.lineup&&role!=='unknown'&&team!=='?';
    $('slotLabel').hidden=!enabled;
    box.disabled=!enabled;
    box.required=!!enabled;
    if(!enabled)return;
    const p=data.players[key];
    const ids=Array.from({length:11},(_,i)=>i+(team==='A'?1:12));
    const first=data.fragments[p.members[0]].first,last=data.fragments[p.members.at(-1)].last;
    const available=ids.filter(n=>{
      const group=entries().filter(([id,q])=>id!==key&&q.slot===n);
      if(role==='starter')return !group.some(([,q])=>q.role==='starter');
      return group.some(([,q])=>q.role==='starter'&&data.fragments[q.members.at(-1)].last<first)&&
        group.every(([,q])=>data.fragments[q.members.at(-1)].last<first||data.fragments[q.members[0]].first>last);
    });
    box.replaceChildren(new Option(available.length?'Pilih ID':'Tidak ada ID yang cocok',''),
      ...available.map(n=>new Option((role==='sub'?'Gantikan ID ':'ID ')+n,n)));
    if(!available.length)$('ocrHint').textContent=role==='starter'?'Semua ID tim terisi. Gabungkan dengan pemain yang sesuai atau kosongkan ID melalui status Perlu ditinjau.':'Tidak ada pemain awal yang lintasannya selesai sebelum potongan ini.';
    if(available.includes(p.slot))box.value=p.slot;
    else if(available.length===1)box.value=available[0];
  }
  $('positionRole').onchange=$('shirtTeam').onchange=$('squadRole').onchange=slotOptions;
  $('reviewTools').onclick=e=>{
    const choice=e.target.dataset.filter;
    if(!choice)return;
    $('squad').value=$('squad').value===choice?'':choice;
    $('findPlayer').value='';list();$('rosterList').scrollIntoView({block:'start'});
  };
  $('showReview').onclick=()=>{
    $('findPlayer').value='';$('squad').value='review';list();
    $('rosterList').scrollIntoView({block:'start'});
  };
  $('identityForm').onsubmit=e=>{
    e.preventDefault();
    change({op:'profile',position:$('positionRole').value,slot:$('playerSlot').disabled?null:Number($('playerSlot').value),name:$('realName').value,number:$('shirtNumber').value,team:$('shirtTeam').value,role:$('squadRole').value});
  };
  $('undoRoster').onclick=()=>change({op:'undo'});
  $('rosterRows').onclick=e=>{
    const btn=e.target.closest('[data-player]');
    if(btn){key=btn.dataset.player;list();editor();if(innerWidth<820)$('playerEditor').scrollIntoView({block:'start'})}
  };
  $('fragmentList').onclick=e=>{if(e.target.dataset.split)change({op:'split',member:e.target.dataset.split})};
  $('findPlayer').oninput=$('squad').onchange=list;
  $('joinTarget').onchange=preview;
  return {show,hide,run,focus:()=>pin,clearFocus:()=>{pin=null}};
})();
