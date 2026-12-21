const $ = id => document.getElementById(id);
const icons = {
 menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',
 cpu:'<rect x="5" y="5" width="14" height="14" rx="3"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 2v3m6-3v3m-6 14v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3"/>',
 users:'<circle cx="9" cy="8" r="3.5"/><path d="M2 20v-1.5q0-4.5 7-4.5t7 4.5V20m0-15a3.5 3.5 0 0 1 0 6.5m2 3c3 .8 4 2 4 4.5v1"/>',
 gauge:'<path d="M3 18a10 10 0 1 1 18 0M12 14l5-6"/><circle cx="12" cy="14" r="1.8"/>',
 bolt:'<path d="m14 2-11 12h8l-1 8 11-13h-8z"/>',
 pitch:'<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M12 5v14M2 9h3v6H2m20-6h-3v6h3"/><circle cx="12" cy="12" r="3"/>',
 chart:'<path d="M4 4v16h17M9 15v-4m5 4V5m5 10V8"/>',
 motion:'<circle cx="5" cy="17" r="3"/><circle cx="19" cy="6" r="3"/><path d="M8 17h8a2.75 2.75 0 0 0 0-5.5H8A2.75 2.75 0 0 1 8 6h8"/>',
 person:'<circle cx="12" cy="7" r="4"/><path d="M4 21v-2q0-5 8-5t8 5v2"/>',
 chevron:'<path d="m6 9 6 6 6-6"/>',
 grid:'<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
 history:'<path d="M3 11a9 9 0 1 1 2 7M3 5v6h6m3-4v5l3 2"/>',
 help:'<circle cx="12" cy="12" r="9.5"/><path d="M9.3 9a2.8 2.8 0 1 1 4 2.5c-1 .6-1.3 1-1.3 2M12 17h.01"/>',
 film:'<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M7 3v18M17 3v18M3 8h4m10 0h4M3 16h4m10 0h4M3 12h18"/>',
 monitor:'<rect x="2.5" y="4" width="19" height="16" rx="3"/><path d="m10 9 5 3-5 3z" fill="currentColor"/>',
 activity:'<path d="M2 12h5l3.5-9 4 18 3-9H22"/>',
 upload:'<path d="M12 16V3m-5 5 5-5 5 5M4 14v4a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3v-4"/>',
 check:'<path d="m5 12 5 5 9-10"/>',
 download:'<path d="M12 3v12m-5-5 5 5 5-5M4 15v3a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3v-3"/>',
 json:'<path d="M9 3H7c-2 0-2 2-2 4v2q0 3-3 3 3 0 3 3v2c0 2 0 4 2 4h2M15 3h2c2 0 2 2 2 4v2q0 3 3 3-3 0-3 3v2c0 2 0 4-2 4h-2"/>',
 external:'<path d="M13 4h7v7m0-7L10 14M9 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
 play:'<path d="M5 4q0-2 2-1l14 8q1.5 1 0 2L7 21q-2 1-2-1Z" fill="currentColor" stroke="none"/>',
 pause:'<path d="M7 4v16M17 4v16" stroke-width="4"/>',
 muted:'<path d="M11 4 6 9H2v6h4l5 5zM16 9l6 6m0-6-6 6"/>',
 volume:'<path d="M11 4 6 9H2v6h4l5 5zM15 8q4 4 0 8m3-11q7 7 0 14"/>',
 full:'<path d="M3 9V4h6m6 0h6v5M3 15v5h6m6 0h6v-5"/>',
 shield:'<path d="M12 2 3.5 5v6q0 7 8.5 11 8.5-4 8.5-11V5Z"/><path d="m8.5 12 2 2 5-5"/>',
 trash:'<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
 x:'<path d="m6 6 12 12M6 18 18 6"/>'
};
const icon = n => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+icons[n]+'</svg>';
document.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon));
const escapeText = text=>String(text).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const clock = s=>[Math.floor(s/3600)||null,Math.floor((s||0)/60)%60,Math.floor(s||0)%60].filter(i=>i!==null).map(i=>String(i).padStart(2,'0')).join(':');
const size = b=> (b/1048576).toLocaleString('id-ID',{maximumFractionDigits:1})+' MB';
const duration = n=>n<1?'< 1 dtk':n<60?Math.round(n)+' dtk':clock(n);
const labels = {done:'Selesai',running:'Diproses',queued:'Antrean',pending:'Perlu tindakan',error:'Gagal'};
const badge = j=>`<span class="chip ${j.status}">${labels[j.status]}</span>`;
function url(j,type,download=false){
  if(j.id==='sample')return 'sample/'+({video:'tracking.mp4',original:'original.mp4',json:'tracking.json',poster:'poster.jpg',cover:'cover.jpg'})[type];
  const params=new URLSearchParams();
  if(download)params.set('download','true');
  if(j.result?.revision&&['video','json','cover'].includes(type))params.set('rev',j.result.revision);
  return '/api/jobs/'+j.id+'/'+type+(params.size?'?'+params:'');
}
const player = $('player'), dialog=$('dialog');
let jobs=[], sample, active, mode, mediaKey, online=false, prev='', loading=false, toastTimer, hideTimer;
function toggleMenu(open){
  $('menuToggle').setAttribute('aria-expanded',String(open));
  $('menuToggle').setAttribute('aria-label',open?'Tutup navigasi':'Buka navigasi');
  $('menuToggle').innerHTML=icon(open?'x':'menu');
}
$('menuToggle').onclick=()=>toggleMenu($('menuToggle').getAttribute('aria-expanded')!=='true');
document.addEventListener('click',e=>{
  if(!e.composedPath().includes($('menuToggle'))&&$('menuToggle').getAttribute('aria-expanded')==='true')toggleMenu(false);
});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'&&$('menuToggle').getAttribute('aria-expanded')==='true'){toggleMenu(false);$('menuToggle').focus()}
});
const selected=()=>jobs.find(j=>j.id===active)||jobs[0];
const archive=()=>location.hash==='#riwayat';
const fieldMode=()=>location.hash==='#lapangan';
const perfMode=()=>location.hash==='#performa';
const inspecting=()=>location.hash==='#analisis'||fieldMode()||perfMode();
function toast(text){
  $('toast').textContent=text; $('toast').hidden=false;
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,4100);
}
function modal(title,html){
  $('dialogTitle').textContent=title;$('dialogBody').innerHTML=html;dialog.showModal();
}
$('close').onclick=()=>dialog.close();
dialog.onclick=e=>{if(e.target===dialog && (e.clientX<dialog.getBoundingClientRect().left||e.clientX>dialog.getBoundingClientRect().right))dialog.close()};
$('help').onclick=()=>modal('Panduan tracking',`<ol>
<li><b>Unggah video pertandingan.</b> Pilih klip dari komputer, lalu klik Mulai tracking.</li>
<li><b>Pantau proses.</b> YOLO11n mendeteksi orang di setiap frame. ByteTrack mencocokkan posisi untuk mempertahankan ID saat pemain bergerak.</li>
<li><b>Periksa hasil.</b> Setelah pencocokan pemain selesai, aplikasi merender satu video dengan kotak dan jejak. Pilih Asli untuk melihat rekaman sumber.</li>
<li><b>Registri pemain.</b> Tim A memakai ID 1–11 dan Tim B memakai ID 12–22, termasuk kiper. Buka Pemain → Tinjau potongan untuk mencocokkan lintasan yang belum masuk statistik. Pemain pengganti memakai ID lapangan yang sama dengan statistik terpisah. Render ulang video setelah mengedit.</li>
<li><b>Periksa ID.</b> Biru muda menunjukkan Tim A, kuning Tim B, dan ungu menandai tim yang belum pasti. Label tim bersifat perkiraan. Tinjau cuplikan asal saat memeriksa sambungan dan gunakan filter tim di tabel visibilitas.</li>
<li><b>Analisis gerak.</b> Di Analisis, pilih video dan ID atau klik pemain di video. Geser batas waktu untuk membandingkan heatmap dan lintasan pada bagian tertentu. Warna merah menandai area yang paling sering teramati dalam pilihan itu. Garis terputus saat deteksi hilang.</li>
<li><b>Kalibrasi lapangan.</b> Periksa ukuran dan garis putus-putus di Lapangan. Jika acuan otomatis tidak tersedia atau bergeser, tandai minimal empat pasang titik di video dan denah. Gunakan Ikuti kamera untuk mengoreksi pergeseran dan zoom. Klik Perbarui analisis setelah memperbaiki kalibrasi.</li>
<li><b>Periksa performa.</b> Pilih ID dan rentang waktu. Klik grafik untuk memeriksa posisi pemain pada waktu tertentu. Sesuaikan ambang dan durasi minimum di panel Sprint pemain, lalu pilih Terapkan.</li>
<li><b>Simpan hasil.</b> Unduh MP4 atau JSON berisi ID, waktu, koordinat kotak dalam piksel, dan skor deteksi per frame.</li></ol>
<p>Jalankan <b>Mulai.bat</b> dan biarkan terminal Python terbuka. Pemrosesan berlangsung di komputer ini tanpa API berbayar. Gunakan Riwayat untuk membuka atau menghapus hasil.</p>`);
function showHistory(){
  refineUI.show(selected());
  const roster=location.hash==='#players';
  const dashboard=!roster&&!archive()&&!inspecting();
  const job=selected(),result=job?.result;
  document.body.classList.toggle('dashboard',dashboard);
  $('overview').hidden=!dashboard||!result?.available||!result.lineup;
  if(!$('overview').hidden){
    $('overviewPlayers').innerHTML=Number(job.tracks)+' <em>/ 22</em>';
    $('overviewReview').textContent=result.review;
    $('overviewAnchors').textContent=result.anchors;
    $('overviewCalibration').textContent=result.anchors?(result.automatic?'Kalibrasi otomatis':'Kalibrasi manual'):'Belum dikalibrasi';
  }
  if(dashboard&&!result?.warning&&!result?.stale&&result?.lineup)$('refineBar').hidden=true;
  $('roster').hidden=!roster;
  $('playersTab').classList.toggle('active',roster);
  const all=archive();
  const inspect=inspecting();
  $('workspace').hidden=all;
  $('title').textContent=inspect?'Analisis pergerakan':all?'Riwayat proses':'Dashboard';
  $('subtitle').textContent=inspect?'Lihat area yang sering ditempati dan lintasan setiap ID di video.':all?'Buka kembali video dan hasil tracking di komputer ini.':'Pantau proses tracking dan hasil analisis pertandingan.';
  $('homeTab').classList.toggle('active',!all&&!inspect&&!roster);$('historyTab').classList.toggle('active',all);
  $('analysisTab').classList.toggle('active',inspect&&!fieldMode()&&!perfMode());
  $('perfTab').classList.toggle('active',perfMode());
  $('pitchTab').classList.toggle('active',fieldMode());
  for(const link of document.querySelectorAll('#navigation a')){
    if(link.classList.contains('active'))link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  }
  for(const id of ['upload','history','videoHeading','videoInfo','process']) $(id).hidden=inspect;
  for(const id of ['clipSelect','mapHeading','mapCaption','profile','mapLayer','focusLayer']) $(id).hidden=!inspect;
  $('workspace').classList.toggle('fieldMode',fieldMode());
  for(const id of ['pitchPane','frameTools','refHeading']) $(id).hidden=!fieldMode();
  $('mapTools').hidden=fieldMode()||perfMode();
  $('workspace').classList.toggle('perfMode',perfMode());
  $('perfHeading').hidden=$('perfPane').hidden=!perfMode();
  if(perfMode()){
    $('title').textContent='Performa pemain';
    $('subtitle').textContent='Estimasi jarak, kecepatan, dan sprint berdasarkan kalibrasi lapangan.';
    $('mapHeading').hidden=$('profile').hidden=true;
  }else perfUI.hide();
  if(fieldMode()){
    $('title').textContent='Pemetaan lapangan';
    $('subtitle').textContent='Cocokkan garis video dengan denah untuk memperkirakan posisi pemain dalam meter.';
    $('mapHeading').hidden=$('profile').hidden=true;
  }else pitchUI.hide();
  if(roster){
    $('title').textContent='Registri pemain';
    $('subtitle').textContent='Periksa identitas, nomor punggung, dan sambungan lintasan dalam satu video.';
    player.pause();analysis.hide();
    $('workspace').hidden=$('refineBar').hidden=$('upload').hidden=$('history').hidden=true;
    registryUI.show(selected());
    return;
  }
  registryUI.hide();
  if(inspect){analysis.show(selected());return}
  analysis.hide();
  $('seeAll').hidden=all;$('search').hidden=!all;
  $('historyTitle').textContent=all?'Semua video':'Riwayat terbaru';
  if(all)player.pause();
  const filtered=all?jobs.filter(j=>j.name.toLowerCase().includes($('search').value.toLowerCase())):jobs.slice(0,3);
  $('rows').innerHTML=filtered.map(j=>`<tr>
    <td><button class="plain rowFile" data-open="${j.id}">${j.poster?'<img alt="" src="'+url(j,'poster')+'">':icon('film')}<span>${escapeText(j.name)}</span>${j.id==='sample'?'<small>Contoh</small>':''}</button></td>
    <td>${j.duration?clock(j.duration):'—'}</td><td>${j.created?new Date(j.created*1000).toLocaleString('id-ID',{dateStyle:'medium',timeStyle:'short'}):'Video contoh'}</td>
    <td>${badge(j)}</td><td><div class="actions"><button class="plain" data-open="${j.id}">${j.status==='done'?'Buka hasil':'Lihat'}</button>
    ${j.id!=='sample'&&['done','pending','error'].includes(j.status)&&!j.result?.busy?'<button class="plain delete" aria-label="Hapus video" data-delete="'+j.id+'">'+icon('trash')+'</button>':''}</div></td></tr>`).join('')||'<tr><td colspan="5">Video tidak ditemukan.</td></tr>';
}
function render(){
  showHistory();
  document.title=$('title').textContent+' · PitchTrack';
  if(location.hash==='#players')return;
  const j=selected();
  if(!j){
    $('workspace').hidden=true;
    if(!inspecting()){
      $('analysisMessage').hidden=archive();
      $('analysisMessage').textContent='Unggah video pertandingan untuk mulai melacak pemain.';
    }
    return;
  }
  const done=j.status==='done', ready=refineUI.available(j), info=j.result;
  $('badge').innerHTML=badge(j);$('percent').textContent=j.progress+'%';$('progress').value=j.progress;
  $('filename').textContent=j.name;$('filename').title=j.name;$('example').hidden=j.id!=='sample';
  $('meta').textContent=[j.width&&j.width+' × '+j.height,j.fps&&j.fps+' FPS',size(j.size)].filter(Boolean).join('   ·   ');
  $('openResult').hidden=!done;$('result').disabled=!done;
  const steps=[['Unggah video','Video lokal'],['Deteksi pemain','YOLO11n'],['Tracking pemain','ByteTrack']];
  if(j.id!=='sample')steps.push(['Pencocokan pemain','Kalibrasi, tim, dan identitas']);
  steps.push(['Render video','Kotak dan jejak pemain']);
  $('steps').innerHTML=steps.map(([title,desc],i)=>{
    const complete=i<j.stage, failed=i===j.stage&&j.status==='error', current=i===j.stage&&j.status==='running';
    const note=complete&&j.times[i]!=null?escapeText(duration(j.times[i])):current&&j.frames&&j.current?Math.min(99,Math.floor(100*j.current/j.frames))+'%':failed?'Gagal':'';
    if(current&&info?.step)desc=info.step;
    return `<li class="${complete?'complete':failed?'failed':current?'current':''}"><span class="mark">${complete?icon('check'):failed?icon('x'):i+1}</span><div><strong>${title}</strong><p>${escapeText(desc)}</p></div><time>${note}</time></li>`;
  }).join('');
  const output=$('output');
  output.classList.toggle('ready',ready);
  output.replaceChildren();
  const add=(tag,text,cls='')=>{
    const el=document.createElement(tag);el.className=cls;el.textContent=text;output.append(el);return el;
  };
  if(ready){
    if(j.tracks){
      const link=add('a','Analisis gerak','button primary');
      link.href='#analisis';
      link.insertAdjacentHTML('afterbegin',icon('chart'));
    }
    else if(info?.review)add('a','Tinjau potongan pemain','button primary').href='#players';
    else add('p','Tidak ada lintasan yang cukup panjang pada klip ini.');
  }
  if(!done){
    add('p',j.error|| (j.status==='queued'?'Menunggu giliran di komputer ini.':
      j.current&&j.frames?'Frame '+j.current+' dari '+j.frames:info?.step||'Menyiapkan proses…'));
    if(['error','pending'].includes(j.status)){
      const action=info?.action;
      add('button',ready?'Render ulang video':j.status==='pending'?'Lanjutkan proses':'Coba lagi').onclick=()=>
        action==='identity'?registryUI.run(j.id):mutate(j.id+'/'+(action||'retry'),'POST');
    }
  }
  for(const type of done?['video','json']:ready?['json']:[]){
    const a=add('a',type==='video'?'Unduh video':'Unduh JSON','button');
    a.href=url(j,type,true);a.download=j.name.replace(/\.[^.]+$/,'')+'-tracking.'+(type==='video'?'mp4':'json');
    a.insertAdjacentHTML('afterbegin',icon('download'));
  }
  const key=[j.id,done,j.preview,j.poster,inspecting(),inspecting()?'':info?.revision].join('/');
  if(key!==mediaKey){
    const sameVideo=mediaKey?.split('/')[0]===j.id;
    player.pause();
    mediaKey=key;
    switchMode(done&&!inspecting()?'video':'original',sameVideo&&done&&!archive());
  }
}
function switchMode(next,keep=true){
  const pos=keep?player.currentTime:0, playing=keep&&!player.paused, j=selected();
  $('centerPlay').hidden=inspecting()||!player.paused;
  mode=next; const tracking=mode==='video';
  $('original').classList.toggle('active',!tracking);$('result').classList.toggle('active',tracking);
  $('original').setAttribute('aria-pressed',String(!tracking));
  $('result').setAttribute('aria-pressed',String(tracking));
  $('unavailable').hidden=true;
  if(inspecting())player.removeAttribute('poster');
  else player.poster=tracking?url(j,'cover'):j.poster?url(j,'poster'):'';
  player.onloadedmetadata=()=>{if(pos>0)player.currentTime=Math.min(pos,player.duration);player.playbackRate=parseFloat($('speed').textContent);syncTime();if(playing)play()};
  player.src=url(j,!tracking&&j.preview?'preview':mode);player.load();syncTime();
}
$('original').onclick=()=>{if(mode!=='original')switchMode('original')};
$('result').onclick=()=>{if(mode!=='video')switchMode('video')};
$('openResult').onclick=()=>{player.pause();window.open(url(selected(),'video'),'_blank','noopener')};
function syncTime(){
  const total=player.duration||selected()?.duration||0;
  const [lo,hi]=analysis.bounds()||[0,total];
  $('time').textContent=analysis.timeLabel()||clock(player.currentTime)+' / '+clock(total);
  $('seek').value=hi>lo?1000*(player.currentTime-lo)/(hi-lo):0;
  $('seek').style.setProperty('--pos',$('seek').value/10+'%');
}
async function play(){try{await player.play()}catch{toast('Pemutar belum siap. Coba lagi setelah render selesai.')}}
$('centerPlay').onclick=$('play').onclick=player.onclick=()=>player.paused?play():player.pause();
function syncPlay(){
  $('centerPlay').hidden=inspecting()||!player.paused;
  $('play').innerHTML=icon(player.paused?'play':'pause');$('play').ariaLabel=player.paused?'Putar video':'Jeda';wake();
}
player.onplay=player.onpause=syncPlay;player.ontimeupdate=syncTime;
player.onerror=()=>{$('centerPlay').hidden=true;$('unavailable').hidden=false;$('unavailable').textContent='Pratinjau tidak tersedia untuk format ini.'};
player.muted=true;
$('audio').onclick=()=>{player.muted=!player.muted;$('audio').innerHTML=icon(player.muted?'muted':'volume');$('audio').ariaLabel=player.muted?'Aktifkan audio':'Bisukan'};
$('seek').oninput=()=>{
  const [lo,hi]=analysis.bounds()||[0,player.duration];
  if(player.duration)player.currentTime=lo+(hi-lo)*$('seek').value/1000;
  syncTime();
};
$('speed').onclick=()=>{const rates=[.5,1,1.5,2];player.playbackRate=rates[(rates.indexOf(player.playbackRate)+1)%4];$('speed').textContent=player.playbackRate+'×'};
$('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():$('screen').requestFullscreen?.()||player.webkitEnterFullscreen?.();
function wake(){clearTimeout(hideTimer);$('screen').classList.remove('sleep');if(!player.paused)hideTimer=setTimeout(()=>$('screen').classList.add('sleep'),2500)}
$('screen').onpointermove=$('screen').onfocusin=wake;

async function refresh(force=false){
  if(loading&&!force)return;
  loading=true;
  try{
    const res=await fetch('/api/jobs',{cache:'no-store',signal:AbortSignal.timeout(5000)});
    if(!res.ok)throw Error();
    const list=await res.json();
    online=true;
    const state=JSON.stringify(list);
    if(state!==prev||force){
      jobs=sample?[...list,sample]:list;prev=state;
      if(!jobs.some(j=>j.id===active))active=jobs[0]?.id;
      render();
    }
  }catch{
    online=false;
    if(!jobs.length&&sample){jobs=[sample];active='sample';render()}
  }finally{
    loading=false;
    $('connection').classList.toggle('error',!online);
    $('connectionText').textContent=online?'Terhubung':'Terputus';
  }
}
async function mutate(path,method){
  try{
    const res=await fetch('/api/jobs/'+path,{method,headers:{'X-PitchTrack':'1'}});
    if(!res.ok)throw Error((await res.json()).detail);
    await refresh(true);
  }catch(e){toast(e.message||'Server lokal tidak merespons.')}
}
$('rows').onclick=e=>{
  const btn=e.target.closest('button');if(!btn)return;
  if(btn.dataset.open){
    active=btn.dataset.open;location.hash='dashboard';render();window.scrollTo(0,0);return;
  }
  const id=btn.dataset.delete,j=jobs.find(j=>j.id===id);if(!j)return;
  modal('Hapus video?',`<p>Salinan lokal ${escapeText(j.name)}, JSON, dan video hasil akan dihapus dari PitchTrack. File asli di luar proyek tetap aman.</p><button class="primary" id="confirmDelete">Hapus dari riwayat</button>`);
  $('confirmDelete').onclick=async()=>{
    if(active===id){player.pause();player.removeAttribute('src');player.load();mediaKey=null}
    dialog.close();await mutate(id,'DELETE');
  }
};
$('search').oninput=showHistory;
window.onhashchange=()=>{render();window.scrollTo(0,0)};
$('upload').onclick=async()=>{
  if(!online)await refresh(true);
  if(!online){modal('Server Python terputus','<p>Jalankan <b>Mulai.bat</b> di folder proyek, lalu buka dashboard di <a href="http://127.0.0.1:8765/">http://127.0.0.1:8765/</a> untuk mengunggah video.</p>');return}
  modal('Unggah video pertandingan',`
    <input id="pick" hidden type="file" accept=".mp4,.avi,.mov,.mkv,.webm">
    <div id="drop" tabindex="0" role="button">${icon('upload')}<b id="fileLabel">Pilih atau letakkan video di sini</b><span id="format">MP4, MOV, AVI, MKV, WebM · Maks. 2 GB</span></div>
    <p id="hint">Video diproses di komputer ini dengan YOLO11n dan ByteTrack.</p>
    <progress hidden max="100" id="uploadBar" aria-label="Progres unggah"></progress>
    <button class="primary" id="submit" disabled>Mulai tracking</button>`);
  const drop=$('drop'),pick=$('pick'),submit=$('submit'),hint=$('hint');
  let file,request;
  function choose(f){
    if(!f||request)return;
    file=f;
    $('fileLabel').textContent=f.name;$('format').textContent=size(f.size)+' · Klik untuk mengganti';
    const valid=/\.(mp4|mov|avi|mkv|webm)$/i.test(f.name)&&f.size>0&&f.size<=2147483648;
    hint.textContent=valid?'Siap diproses secara lokal.':'Pilih video MP4, MOV, AVI, MKV, atau WebM berukuran hingga 2 GB.';
    submit.disabled=!valid;
  }
  pick.onchange=()=>choose(pick.files[0]);
  drop.onclick=()=>{if(!request)pick.click()};
  drop.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();drop.click()}};
  drop.ondragover=e=>{e.preventDefault();drop.classList.add('drag')};
  drop.ondragleave=()=>drop.classList.remove('drag');
  drop.ondrop=e=>{e.preventDefault();drop.classList.remove('drag');choose(e.dataTransfer.files[0])};
  dialog.addEventListener('close',()=>request?.abort(),{once:true});
  submit.onclick=()=>{
    if(!file||request)return;
    submit.disabled=true;
    const bar=$('uploadBar');bar.hidden=false;
    request=new XMLHttpRequest();
    request.open('POST','/api/jobs?name='+encodeURIComponent(file.name));
    request.setRequestHeader('X-PitchTrack','1');
    request.responseType='json';
    request.upload.onprogress=e=>{bar.value=100*e.loaded/file.size;hint.textContent='Mengunggah ke server lokal · '+Math.round(bar.value)+'%'};
    function fail(){hint.textContent=request.response?.detail||'Unggahan gagal. Periksa koneksi ke server lokal.';submit.disabled=false;request=null;bar.hidden=true}
    request.onerror=fail;
    request.onload=async()=>{
      if(request.status!==202){fail();return}
      active=request.response.id;request=null;dialog.close();location.hash='dashboard';
      await refresh(true);window.scrollTo(0,0);
    };
    request.send(file);
  }
};
async function init(){
  try{sample=await (await fetch('sample/state.json')).json()}catch{}
  await refresh(true);
  setInterval(()=>refresh(),1400);
}
window.addEventListener('DOMContentLoaded', init);

