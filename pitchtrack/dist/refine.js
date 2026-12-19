// A job has one current set of tracks. Video and data share its revision.
const refineUI=(()=>{
  const revision=j=>j.result?.revision||'sample';
  const available=j=>j?.id==='sample'||!!j?.result?.available;
  const names={A:'Tim A',B:'Tim B','?':'Tim belum pasti'};
  const teamKey=p=>p?.team==='A'?'a':p?.team==='B'?'b':'unknown';
  function dot(meta,id){
    const p=meta.profiles?.[id];
    return p?'<span class="teamDot '+teamKey(p)+'" title="'+names[p.team]+'"></span>':'';
  }
  function profile(meta,id){
    const p=meta.profiles?.[id];
    $('refinePlayer').hidden=!p;
    if(!p)return;
    $('teamName').innerHTML=dot(meta,id)+names[p.team]+' · ID '+id;
    $('sourceList').textContent=[p.name,p.number?'#'+p.number:'',p.members.length+' potongan lintasan'].filter(Boolean).join(' · ');
    $('trackQuality').textContent='Kualitas lintasan '+p.quality+'/100';
  }
  function show(j){
    const r=j?.result;
    $('refineBar').hidden=!r?.available||archive();
    if($('refineBar').hidden)return;
    $('refineTitle').textContent=j.tracks?j.tracks+' ID sementara':'Tidak ada lintasan yang cukup panjang';
    $('refineText').textContent=r.warning||(r.stale?'Kalibrasi berubah. Perbarui analisis untuk menghitung ulang identitas.':
      r.anchors?(r.automatic?'Kalibrasi otomatis':'Kalibrasi manual')+' · '+r.anchors+' acuan lapangan':
      'Tandai acuan lapangan untuk melihat heatmap 2D dan kecepatan.');
    $('refinePitch').textContent=r.anchors?'Periksa lapangan':'Tandai acuan';
    $('recalibrate').hidden=!r.stale&&!r.warning;
    $('recalibrate').disabled=r.busy;
    if(!inspecting())$('refinePlayer').hidden=true;
  }
  $('recalibrate').onclick=()=>{
    const id=selected().id;
    modal('Perbarui analisis?','<p>Perhitungan ulang menggunakan kalibrasi terbaru dan membuat registri baru. Profil serta penggabungan manual sebelumnya tetap tersimpan dalam arsip lokal, tetapi tidak ikut diterapkan.</p><button id="applyField" class="primary">Perbarui analisis</button>');
    $('applyField').onclick=()=>{dialog.close();mutate(id+'/refine','POST')};
  };
  return {available,revision,show,profile,dot};
})();
