import {anatomyNotes, eventNotes, button, chapterHandoff, chapterImageControls, compilerDetails, directorLock, manualImageButton, empty, field, h, imagePager, imageReviewLabel, live, option, referenceList, statusIcon, videoButtons, videoPlayer} from "/panels.js";

const statuses={"Chờ khung trước":"blocked","Chờ mẫu":"blocked","Chờ bối cảnh":"blocked","Chờ chọn hồi tưởng":"blocked","Chờ vật mốc":"blocked",
  "Đạt · Chờ duyệt":"waiting","Chờ kiểm định":"ready","Cần xem":"waiting","Lỗi kiểm định":"error",
  "Sẵn sàng":"ready","Đang chạy":"running","Cần sửa":"error","Đã duyệt":"done","Chờ chuẩn bị":"blocked",
  "Director đang sửa":"running","Cần bạn xử lý":"waiting"};
const workspaces={storyboard:"Storyboard",assets:"Tài sản",frames:"Khung và kiểm định",reader:"Đọc truyện",output:"Bản dựng",work:"Các bước sản xuất"};

export function productionBar(data, job, busy, tab, passage, stopAtReader=true) {
  if (!data?.narrativeHandoff || !data.directorLimits) return "";
  if (live(passage) && passage.imageBatch==="passage") {
    const p=passage.value;
    const text={art:"Phân cảnh và môi trường",sequence:"Kiểm tra mạch hình",director:"Điều chỉnh khung"}[passage.stage]||"Tạo và duyệt ảnh";
    return '<div class="director-top"><div><strong>Đoạn đã chọn · '+h(text)+'</strong><p class="muted">'+
      h(p?.total?"Đã duyệt "+p.completed+"/"+p.total+" · Đang tạo "+p.generating.length+" · Kiểm định "+p.reviewing.length:
      passage.logs?.at(-1)||"Đang chuẩn bị")+'</p></div>'+(passage.canPausePassage?button("Tạm dừng","pause-job","",passage.id,!!passage.stopRequested):"")+
      '</div>'+(p?.total?'<progress aria-label="Tiến độ đoạn" value="'+p.completed+'" max="'+p.total+'"></progress>':"");
  }
  const auto=job?.previewOnly && job.scriptRevision===data.scriptRevision ? job:null;
  const active=live(auto), progress=active?auto.value:null;
  const checked=action=>data.steps["2"].find(row=>row.action===action)?.status==="done";
  const all=data.images.filter(item=>item.kind==="shot");
  const approved=all.filter(item=>item.status==="Đã duyệt").length;
  const complete=checked("render") && !active;
  const sequence=data.sequenceReview;
  const readerStage=data.serialFrames || auto?.readerReady;
  const atReader=!!auto?.readerReady && auto.state==="waiting";
  const stages=[["Storyboard",checked("art")],["Tài sản",checked("approve-characters")&&checked("approve-sets")],
    ["Khung truyện",checked("gemini")],readerStage?
      ["Đọc truyện",!atReader && (checked("voice") || auto?.stopAtReader===false)]:
      ["Liên kết",!!sequence?.frames||!!sequence?.error],
    ["Giọng đọc",checked("voice")],["Dựng video",complete]];
  const pending=stages.findIndex(([,done])=>!done);
  const stage=atReader?3:active?({art:0,sequence:3,reader:3,voice:4,render:5})[auto.stage]??pending:pending;
  const rail=stages.map(([name,done],index)=>{
    const current=stage===index&&!complete;
    if (index===3 && readerStage) return '<span class="'+(current?"now":done?"passed":"")+'"'+
      (current?' aria-current="step"':"")+'><b>'+(done?"✓":4)+'</b>'+button("Đọc truyện","flow3-tab","small reader-link","reader")+'</span>';
    const browse=index===4&&!readerStage?button("Đọc truyện","flow3-tab","small reader-link","reader")+'<i></i>':"";
    return browse+'<span class="'+(current?'now':done||complete?'passed':'')+'"'+(current?' aria-current="step"':'')+'>'+
      '<b>'+(done&&!current||complete?'✓':index+1)+'</b>'+name+'</span>';
  }).join('<i></i>');
  const resume=!complete&&!active&&auto&&["error","waiting","paused","cancelled"].includes(auto.state);
  const held=resume?Object.entries(auto.directorHolds||{}).filter(([tag])=>
    !all.some(item=>item.id===tag&&item.directorLocked&&item.status==="Đã duyệt")):[];
  const need=active&&auto.stopRequested;
  const reading=resume&&auto.readerReady;
  const mode=!complete&&!active&&!resume?'<select id="reader-mode" aria-label="Điểm dừng tự động">'+
    option("reader","Dừng ở Đọc truyện",stopAtReader?"reader":"preview")+option("preview","Đến bản xem thử",stopAtReader?"reader":"preview")+'</select>':"";
  const main=active?button(need?"Đang dừng…":"Tạm dừng","pause-job","",auto.id,!!need):
    complete?(tab==="output"?"":button("Xem bản dựng","flow3-tab","primary","output")):
    button(resume?"Tiếp tục":stopAtReader?"Chạy đến Đọc truyện":"Chạy tự động đến bản xem thử","flow3-preview","primary",resume?auto.id:"",busy);
  const count=all.length?("Đã duyệt "+approved+"/"+all.length+" khung"):"Kịch bản đã duyệt";
  const title=complete?(checked("approve-video")?"Đã bàn giao video":"Đã dựng video · Chờ bạn duyệt"):
    reading?"Đọc truyện · Chờ bạn biên tập":held.length?"Cần bạn xử lý · "+held.length+" ảnh":resume?({paused:"Đã tạm dừng",error:"Có lỗi",waiting:"Đang chờ",cancelled:"Đã hủy"})[auto.state]:count;
  let status=reading?"Bấm Tiếp tục để tạo giọng và dựng bản xem thử":complete||resume?count:
    stopAtReader?"Chốt từng ảnh và dừng trước khi tạo giọng":"Tạo ảnh, kiểm định, tạo giọng và dựng video";
  if (active) {
    status=need?"Đợi tác vụ đang chạy kết thúc an toàn":auto.stage==="director"&&auto.directorCurrent?
      "Director · "+auto.directorCurrent:progress?.type==="image"?
      "Đang tạo "+progress.generating.length+" · Đang kiểm định "+progress.reviewing.length:
      auto.stage==="sequence"?"Đang kiểm tra liên kết giữa các khung":
      (auto.stepTitle||"Đang khởi động")+(progress?.total?" · "+progress.completed+"/"+progress.total:"");
  }
  const changes=data.images.filter(item=>item.directorHistory?.length);
  const links=changes.length?button("Director đã sửa "+changes.length+" ảnh","director-log","small"):"";
  return '<div class="director-top"><div><strong>'+h(title)+'</strong><p class="muted">'+h(status)+'</p></div>'+
    '<div class="actions">'+links+mode+(reading&&tab!=="reader"?button("Mở Đọc truyện","flow3-tab","","reader"):"")+main+'</div></div>'+
    (all.length?'<progress aria-label="Khung đã duyệt" value="'+approved+'" max="'+all.length+'"></progress>':'')+
    '<div class="director-rail">'+rail+'</div>'+
    (held.length?'<div class="director-hold">'+held.map(([tag,note])=>'<div>'+
      button(tag,"director-open","small",tag)+'<span>'+h(note)+'</span></div>').join("")+'</div>':
      resume&&Object.keys(auto.directorHolds||{}).length?'<p class="muted">Đã xử lý ảnh chờ duyệt. Bấm Tiếp tục để đi tiếp.</p>':
      resume&&auto.message?'<p class="director-hold">'+h(auto.message)+'</p>':"")+
    (!active&&!complete&&!resume?'<p class="muted director-note">ChatGPT qua 9Router · Từng khung được kiểm định, kiểm tra mạch truyện rồi khóa trước khi tạo khung tiếp theo. Bạn duyệt video cuối.</p>':"");
}

export function directorLog(data) {
  return '<div class="stack">'+data.images.flatMap(item=>(item.directorHistory||[]).map((entry,i)=>
    '<article class="director-entry"><div class="media-title"><strong>'+h(item.id)+' · Lần '+(i+1)+'</strong>'+
    button("Mở ảnh","director-open","small",item.id)+'</div><p>'+h(entry.reason)+'</p><p>'+h(entry.decision)+'</p>'+
    (entry.added?'<p>Đã bổ sung '+h(entry.added)+'</p>':'')+'<small>'+h(imageReviewLabel(item))+'</small>'+
    '<details><summary>So sánh ảnh và chỉ dẫn</summary><div class="director-compare">'+image(entry.image,"Trước sửa")+
    image(item.directorHistory[i+1]?.image||(!item.needs_regeneration?item.image:""),"Sau sửa")+
    '</div><p class="prose">'+h(entry.before)+'</p><hr><p class="prose">'+h(entry.after)+'</p></details></article>')).join("")+'</div>';
}

function reviewHistory(photo, state) {
  const history=photo?.directorHistory;
  if (!history?.length) return "";
  const latest=history.at(-1), before=state.before===photo.id;
  const ready=!!photo.image&&!photo.needs_regeneration;
  const evidence=[...new Set(latest.findings.map(f=>f.evidence))].join(" ");
  const verdict=photo.quality?.checked&&photo.quality.issues.length?
    photo.quality.issues.map(i=>i.message).join(" "):imageReviewLabel(photo);
  const toggle=ready?'<div class="actions">'+button("Trước sửa","director-compare",before?"small selected":"small",photo.id)+
    button("Sau sửa","director-compare",before?"small":"small selected","")+'</div>':"";
  return '<section class="director-review stack"><div class="media-title"><strong>Director · Lần '+history.length+'</strong>'+toggle+'</div>'+
    '<div class="director-compare">'+image(before||!ready?latest.image:photo.image,before||!ready?"Trước sửa":"Sau sửa")+
    '<div class="director-decisions"><div><strong>Kiểm định ban đầu</strong><p>'+h(evidence)+'</p></div>'+
    '<div><strong>Director · '+h(latest.mode==="split"?"Thêm khung":latest.mode==="asset"?"Sửa mẫu":"Đổi bố cục")+'</strong>'+
    '<p>'+h(latest.reason)+'</p><p>'+h(latest.decision)+'</p>'+
    (latest.added?button("Mở "+latest.added,"director-open","small",latest.added):"")+'</div>'+
    '<div><strong>Kiểm định lại</strong><p>'+h(ready?verdict:"Chờ tạo ảnh")+'</p></div></div></div>'+
    '<details data-preview-part="director-'+h(photo.id)+'"><summary>Xem thay đổi trong storyboard</summary>'+
    history.map((entry,i)=>'<div class="director-entry"><strong>Lần '+(i+1)+' · Trước sửa</strong>'+
      '<p class="prose">'+h(entry.before)+'</p><strong>Sau sửa</strong><p class="prose">'+h(entry.after)+'</p></div>').join("")+
    '</details></section>';
}

export function visualTabs(active) {
  return '<nav class="tabs flow3-tabs" aria-label="Dựng hình chương">'+Object.entries(workspaces).map(([key,label])=>
    '<button type="button" class="tab'+(key===active?" selected":"")+'" aria-pressed="'+(key===active)+
    '" data-action="flow3-tab" data-value="'+key+'">'+label+'</button>').join("")+'</nav>';
}

function image(url, label) {
  return url?'<figure class="gallery-sample"><a href="'+h(url)+'" target="_blank" rel="noopener"><img src="'+h(url)+'" alt="'+h(label)+
    '" loading="lazy"></a><figcaption>'+h(label)+'</figcaption></figure>':"";
}
function sample(data,id) {
  return [...(data.chapterReferences||[]),...data.references].find(row=>row.character_id===id&&row.image);
}
function shotStatus(scene, photo, data) {
  const job=live(data.flowJob)&&data.flowJob.previewOnly?data.flowJob:data.imageJob;
  if (data.flowJob?.previewOnly&&data.flowJob.scriptRevision===data.scriptRevision) {
    if (live(data.flowJob)&&data.flowJob.directorCurrent===scene.scene_id) return "Director đang sửa";
    if (data.flowJob.state==="waiting"&&data.flowJob.directorHolds?.[scene.scene_id]&&!photo?.needs_regeneration&&!photo?.directorLocked)
      return "Cần bạn xử lý";
  }
  if (job?.ended===null && ((job.imageId||job.value?.current)===scene.scene_id ||
      job.value?.generating?.includes(scene.scene_id) || job.value?.reviewing?.includes(scene.scene_id))) return "Đang chạy";
  if (photo?.status==="Cần tạo lại") return "Cần sửa";
  if (photo?.status==="Chờ ảnh") return "Sẵn sàng";
  if (photo?.status) return imageReviewLabel(photo);
  return scene.cast.some(person=>!sample(data,person.id))?"Chờ mẫu":"Chờ chuẩn bị";
}
function openStep(label, action, tag="", extra="small") {
  return button(label,"flow3-step",extra,tag?action+"|"+tag:action);
}

// The server builds storyboard in render order. Its narration contains the exact
// slice spoken over each frame, including lines split across multiple shots.
function anchorList(scene) {
  if (!scene.links?.length) return "";
  return '<details class="reader-notes"><summary>Mốc liên kết · '+scene.links.length+'</summary>'+
    scene.links.map(link=>'<div class="reader-anchor">'+(link.image?'<a href="'+h(link.image)+'" target="_blank" rel="noopener">'+
      '<img loading="lazy" src="'+h(link.image)+'" alt=""></a>':"")+'<div><strong>Chương '+h(link.chapter)+' · '+h(link.id)+'</strong>'+
      (link.keep?'<p>Giữ '+h(link.keep)+'</p>':"")+(link.change?'<p>Thay đổi '+h(link.change)+'</p>':"")+'</div></div>').join("")+'</details>';
}
export function reportControls(data,job) {
  if (!data.serialFrames || !data.readerEnabled) return "";
  const report=data.sequenceReview;
  if (live(job)) {
    const p=job.value, stopping=job.stopRequested==="cancel";
    return '<strong>'+(stopping?"Đang dừng báo cáo":"Đang lấy góp ý liên kết")+
      (p?.total?" · "+p.completed+"/"+p.total+" nhóm":"")+'</strong>'+
      button("Dừng báo cáo","cancel-job","small",job.id,stopping)+
      '<small>Bạn vẫn có thể biên tập hoặc tiếp tục tạo giọng.</small>';
  }
  const same=job?.artRevision===data.artRevision;
  const warning=same&&["error","cancelled"].includes(job.state)?job.message:"";
  if (report?.readerTimeline && report.revision===data.artRevision)
    return '<strong>Đã kiểm tra '+report.frames+' khung · '+report.suggestions.length+' góp ý</strong>';
  return button(warning?"Chạy tiếp báo cáo":"Lấy góp ý liên kết","sequence-report","small","",live(data.flowJob)||live(data.imageJob))+
    '<small>Tùy chọn · Chạy nền qua 9Router, chỉ góp ý. Không sửa ảnh hoặc chặn tạo giọng.</small>'+
    (warning?'<small>'+h(warning)+'</small>':"");
}

function chapterReader(data,state) {
  const originals=new Map((data.storyboard||[]).map(s=>[s.scene_id,s]));
  const reader=data.reader;
  const frames=reader?.frames?.length?reader.frames.map(r=>({...originals.get(r.base),scene_id:r.id,narration:r.text,row:r})):data.storyboard||[];
  if (!frames.length) return empty("Chưa có khung truyện","Mở lại sau khi chương có storyboard.");
  const scene=frames.find(s=>s.scene_id===state.reading)||frames[0];
  const id=scene.scene_id, row=scene.row, base=row?.base||id;
  const photo=data.images.find(item=>item.kind==="shot"&&item.id===base);
  const art=row?.edited?row.image:photo?.image&&!photo.needs_regeneration&&photo.status!=="Cần tạo lại"?photo.image:"";
  const report=data.sequenceReview||{};
  const notes=[...(report.suggestions||[]),...(report.issues||[])];
  const flagged=new Set(notes.map(n=>n.frame));
  const noteId=report.readerTimeline?id:base;
  const choices=frames.map((s,i)=>option(s.scene_id,(i+1)+". "+s.scene_id+" · "+s.title+(flagged.has(report.readerTimeline?s.scene_id:s.row?.base||s.scene_id)?" · Góp ý":""),id)).join("");
  const decision=reader?.decisions?.[base];
  const text=scene.narration?.trim();
  const editing=row&&data.readerEnabled&&!live(data.flowJob)&&!live(data.imageJob);
  const i=frames.indexOf(scene);
  const strip=row?'<div class="reader-strip" aria-label="Các khung lân cận">'+frames.slice(Math.max(0,i-3),i+4).map(s=>
    '<button type="button" data-action="read-frame" data-value="'+h(s.scene_id)+'" aria-pressed="'+(id===s.scene_id)+'" title="'+h(s.scene_id)+'">'+
    (s.row.image?'<img loading="lazy" alt="'+h(s.scene_id)+'" src="'+h(s.row.image)+'">':h(s.scene_id))+'</button>').join("")+'</div>':"";
  const tools=editing?'<div class="reader-tools"><div class="actions">'+
    button("Thay ảnh","reader-edit","primary","replace|"+id)+button("Chèn ảnh","reader-edit","","insert|"+id,!row.cut)+
    button("Xóa ảnh","reader-edit","","delete|"+id,!row.previous&&!row.following)+
    button("Hoàn tác"+(reader.history.length?" ("+reader.history.length+")":""),"reader-undo","",id,!reader.history.length)+'</div>'+
    '<small>'+(row.edited?"Đã biên tập · ":"")+(row.previous||row.following?"Giữ nguyên lời khi xóa":"Ảnh duy nhất của cảnh · Chỉ thay hoặc chèn")+'</small></div>':"";
  const summary=notes.length?'<details class="reader-notes"><summary>Góp ý toàn chương · '+notes.length+(report.beforeEdits?' · Trước biên tập':'')+'</summary>'+
    notes.map(n=>'<div class="reader-anchor">'+button(n.frame,"read-frame","small",n.frame,!frames.some(f=>f.scene_id===n.frame))+
      '<div>'+h(n.evidence)+' '+h(n.fix)+'</div></div>').join("")+'</details>':"";
  return '<section class="panel chapter-reader" aria-label="Đọc truyện theo thứ tự video">'+
    '<header class="reader-tools"><select id="reader-choice" aria-label="Chọn khung để đọc">'+choices+'</select>'+
      imagePager(frames.map(s=>s.scene_id),id,"read-frame","Lật trang truyện")+'</header>'+
    '<figure class="reader-page" aria-live="polite" aria-atomic="true">'+
      (art?'<a class="reader-picture" href="'+h(art)+'" target="_blank" rel="noopener">'+
          '<img alt="'+h(id+" · "+scene.title)+'" src="'+h(art)+'"></a>':
        '<div class="reader-picture reader-missing">'+h(photo?.image?"Đang chờ ảnh thay thế":"Chưa có ảnh cho khung này")+'</div>')+
      '<figcaption>'+(text?h(text):'<span class="muted">Khung không lời</span>')+'</figcaption></figure>'+
    '<footer><small>Dùng phím ← → để chuyển khung</small><small>'+(row?(row.exact?"Theo giọng đọc":"Ước tính")+" · "+row.seconds.toFixed(2)+" giây":"Chỉ xem · Không cần duyệt")+'</small></footer>'+
    (art&&!row?.edited&&photo?.canSelectVersion?'<div class="actions">'+manualImageButton(data,photo)+'</div>':"")+
    tools+strip+'<div class="actions" id="reader-report" aria-live="polite">'+reportControls(data,data.sequenceJob)+'</div>'+
    (report.error?'<p class="reader-notes">Báo cáo chưa hoàn tất · '+h(report.error)+'</p>':"")+
    notes.filter(n=>n.frame===noteId).map(n=>'<p class="reader-notes"><strong>'+(report.readerTimeline?"Góp ý khung này":"Góp ý ảnh gốc")+'</strong> '+h(n.evidence)+' '+h(n.fix)+'</p>').join("")+
    (decision&&!row?.edited?'<details class="reader-notes"><summary>Director · Lý do chốt</summary><p>'+h(decision.evidence)+'</p>'+
      [...decision.notes,...decision.issues.map(n=>n.evidence)].map(n=>'<p>'+h(n)+'</p>').join("")+'</details>':"")+
    anchorList(scene)+summary+'</section>';
}
function storyboardList(rows, selected, filter) {
  return field("Trạng thái khung",'<select id="flow3-filter">'+option("","Tất cả",filter)+
    Object.keys(statuses).map(label=>option(label,label,filter)).join("")+'</select>')+
    (rows.length?'<ul class="flow3-scenes">'+rows.map(({scene,status,photo})=>{
      const current=scene.scene_id===selected;
      return '<li><button type="button" class="button '+(current?"selected":"")+
        '" data-action="flow3-scene" data-value="'+h(scene.scene_id)+'" aria-pressed="'+current+'">'+
        (photo?.image?'<img class="flow3-thumb" alt="" loading="lazy" src="'+h(photo.image)+'">':"")+
        '<span class="flow3-name">'+h(scene.scene_id+" · "+scene.title)+'<small>'+h(status)+
        (photo?.directorLocked?" · Đã khóa":photo?.directorHistory?.length?" · Director đã sửa":"")+'</small></span></button></li>';
    }).join("")+'</ul>':empty("Không có khung","Đổi bộ lọc để xem các khung khác."));
}
const shotTypes={dialogue:"Đối thoại",thought:"Nội tâm",explore:"Khám phá",chase:"Truy đuổi",combat:"Giao tranh",power:"Thần thông",climax:"Cao trào",aftermath:"Hậu quả"};
const phases={build:"Lấy đà",rush:"Tăng tốc",peak:"Điểm nhấn",echo:"Dư chấn",pause:"Nhịp lắng"};
const spectacle={auto:"Tự động",subtle:"Tiết chế",epic:"Hoành tráng",extreme:"Cực đại"};
const creativity={faithful:"Bám sát lời",expanded:"Mở rộng hợp lý",cinematic:"Điện ảnh"};
const layers={body:"Nhân vật",energy:"Năng lực",motion:"Chuyển động",impact:"Điểm nhấn",surroundings:"Môi trường",residue:"Dấu tích"};

export function combatForm(data,key) {
  const conf=data.combatSettings;
  const select=(name,title,choices)=>field(title,'<select name="'+name+'">'+
    Object.entries(choices).map(([v,label])=>option(v,label,conf[name])).join("")+'</select>');
  const levels=Object.fromEntries(data.combatLevels.map((v,i)=>[i+1,(i+1)+" · "+v]));
  return '<form class="stack" data-form="combat-settings" data-script="'+h(data.scriptRevision)+'" data-chapter-key="'+h(key)+'">'+
    '<p class="muted">Thiết lập cho lần phân cảnh qua 9Router tiếp theo. Lưu sẽ giữ nguyên các ảnh và kịch bản đã duyệt.</p>'+
    '<div class="field-row">'+select("mode","Biên đạo hành động",{auto:"Tự nhận diện",off:"Tắt · Giữ nhịp v7.1"})+
    select("scale","Giới hạn cấp độ",{...levels,auto:"Tự động theo truyện"})+'</div>'+
    '<div class="field-row">'+select("spectacle","Độ hoành tráng",spectacle)+select("creativity","Sáng tạo",creativity)+'</div>'+
    select("effects","Hiệu ứng trong tranh",{auto:"Theo nhịp",subtle:"Tiết chế",high:"Cao"})+
    field("Mã cảnh cần nhấn mạnh",'<input name="focus" value="'+h(conf.focus.join(", "))+'" placeholder="Để trống để tự nhận diện">')+
    '<small class="muted">Từ '+h(data.combatScenes[0])+' đến '+h(data.combatScenes.at(-1))+'. Ngăn cách bằng dấu phẩy. Chỉ chọn cảnh có giao tranh hoặc thi triển năng lực.</small>'+
    field("Chỉ dẫn của chương",'<textarea name="guidance" rows="5" maxlength="2400">'+h(conf.guidance)+'</textarea>')+
    '<div class="actions"><button class="button primary">Lưu cho chương này</button></div></form>';
}

function combatOverview(data) {
  const conf=data.combatSettings;
  if(!conf || !data.narrativeHandoff) return "";
  const groups=new Map();
  for(const s of data.storyboard){
    const c=s.combat;
    if(!c) continue;
    if(!groups.has(c.encounter)) groups.set(c.encounter,new Map());
    const turns=groups.get(c.encounter);
    if(!turns.has(c.beat)) turns.set(c.beat,{...c,shots:[]});
    turns.get(c.beat).shots.push(s.scene_id);
  }
  const status=conf.mode==="off"?"Tắt":spectacle[conf.spectacle]+" · "+creativity[conf.creativity]+
    (conf.focus.length?" · "+conf.focus.join(", "):"");
  return '<section class="combat-summary"><div class="media-title"><div><b>Combat Director</b>'+
    '<p class="muted">'+h(status)+'</p></div>'+button("Thiết lập chương","combat-settings","small")+'</div>'+
    Array.from(groups.values(),turns=>{
      const rows=Array.from(turns.values()),c=rows[0];
      return '<details><summary>'+h(c.title)+' · '+h(data.combatLevels[c.level-1])+' · '+rows.flatMap(t=>t.shots).length+
        ' khung</summary><p>'+h(c.goal)+'</p><ol>'+rows.map(t=>'<li><b>'+h(t.shots.join(" · "))+'</b> '+h(t.turn)+
        '<p class="muted">'+h([t.advantage,...t.skills.map(s=>s.owner+" · "+s.name),t.vfx.residue].filter(Boolean).join(" · "))+'</p></li>').join("")+
        '</ol><p><b>Kết quả</b> '+h(c.outcome)+'</p></details>';
    }).join("")+'</section>';
}

function combatNotes(c) {
  if(!c) return "";
  return '<div class="combat-notes"><b>'+h(c.title)+' · Cấp '+h(c.level)+'</b><p>'+h(c.advantage)+'</p>'+
    c.skills.map(s=>'<p><b>'+h(s.owner+" · "+s.name)+'</b> '+h(s.effect)+'<br><small>'+h(s.quote)+'</small></p>').join("")+
    Object.entries(layers).filter(([k])=>c.vfx[k]).map(([k,label])=>'<p><b>'+label+'</b> '+h(c.vfx[k])+'</p>').join("")+'</div>';
}

function spaceNotes(scene) {
  const z=scene.space, view=scene.setView;
  if(!z) return "";
  const fields={use:"Công năng",scale:"Quy mô",entrance:"Điểm vào",axis:"Trục cố định",focus:"Tâm không gian",
    sides:"Hai cánh",levels:"Cao độ",motif:"Dấu ấn",avoid:"Cần tránh"};
  return '<details class="stage-notes spatial-notes"><summary>Mặt bằng và góc máy · '+h(z.zone)+'</summary>'+
    Object.entries(fields).filter(([key])=>z[key]).map(([key,label])=>'<p><b>'+label+'</b> · '+h(z[key])+'</p>').join("")+
    '<p><b>Góc máy của khung</b> · '+h(scene.camera)+'</p>'+
    (view?'<p><b>Mẫu góc phụ</b> · '+h(view.camera)+'</p><p class="muted">'+h(view.reason)+'</p>':"")+'</details>';
}

function directionNotes(scene) {
  const e=scene.environment,m=scene.motion;
  if (!e || !m) return "";
  return '<details class="stage-notes"><summary>'+h([shotTypes[m.kind],phases[m.phase],e.area].filter(Boolean).join(" · "))+
    '</summary><p>'+h(m.intent)+'</p><p>'+h(m.direction)+'</p>'+combatNotes(scene.combat)+'<strong>Môi trường</strong><p>'+
    h([e.landmarks,e.light,e.weather,e.state].filter(Boolean).join(" "))+'</p>'+
    scene.cast.map(a=>{const role=scene.performance?.[a.form];return role?'<p><b>'+h(a.name)+'</b> · '+
      h([role.movement,role.effects,role.limits].join(" "))+'</p>':"";}).join("")+'</details>';
}
function passageControls(data,selected) {
  const scenes=data.storyboard;
  if (!data.artRevision || !scenes?.[0]?.source_scene_id) return "";
  const starts=scenes.map(s=>option(s.scene_id,s.scene_id+" · "+s.title,selected)).join("");
  const ends=new Set(data.sceneGroups.map(g=>g.shots.at(-1)));
  for (const g of data.sceneGroups) ends.delete(g.previous);
  const endScenes=scenes.filter(s=>ends.has(s.scene_id));
  const stop=endScenes.find(s=>scenes.indexOf(s)>=scenes.findIndex(x=>x.scene_id===selected))?.scene_id;
  const previous=data.passage;
  const report=data.passageReview;
  const message=data.imageJob?.imageBatch==="passage"&&data.imageJob?.message;
  return '<details data-preview-part="direct-range"><summary>Dàn lại một đoạn · Hành động và môi trường</summary>'+
    (previous?'<div class="actions"><b>'+h(previous.first+" → "+previous.last)+'</b>'+
      (report?.frames && !report.issues.length?'<span>Đã duyệt '+report.frames+' khung</span>':button("Tiếp tục đoạn đã chọn","direct-range","small","resume"))+'</div>':"")+
    (message?'<p>'+h(message)+'</p>':"")+
    '<div class="field-row">'+field("Khung đầu",'<select id="passage-first">'+starts+'</select>')+
    field("Đến hết cụm",'<select id="passage-last">'+endScenes.map(s=>option(s.scene_id,s.scene_id+" · "+s.title,stop)).join("")+'</select>')+'</div>'+
    field("Chỉ dẫn cho đoạn này",'<textarea id="passage-guidance" rows="2" maxlength="4000"></textarea>')+
    '<p class="muted">Studio sao lưu storyboard rồi thay các khung trong đoạn, kể cả ảnh đã duyệt. Giữ lời đọc và ảnh ngoài đoạn. Dùng lượt 9Router để tạo và kiểm định.</p>'+
    button("Dàn lại và tạo ảnh đoạn này","direct-range","primary","new")+'</details>';
}
function ratings(data) {
  const rows=data.sequenceReview?.ratings||data.passageReview?.ratings||[];
  if (!rows.length) return "";
  const labels={identity:"Nhận diện",narrative:"Diễn biến",force:"Sức mạnh",physics:"Vật lý",variety:"Đa dạng",framing:"Góc máy",effects:"Hiệu ứng",
    signature:"Bản sắc kỹ năng",pacing:"Nhịp và cao trào",environment:"Môi trường"};
  return '<details><summary>Đánh giá hành động · '+rows.length+' nhóm khung</summary>'+rows.map(row=>
    '<p><b>'+h([row.title,row.first+" → "+row.last,row.total+"/10"].filter(Boolean).join(" · "))+'</b><br>'+h(Object.entries(row.scores).map(([key,score])=>
    labels[key]+" "+score).join(" · "))+(row.evidence?'<br><small>'+h([row.weakest,row.evidence,row.fix].filter(Boolean).join(" · "))+'</small>':"")+'</p>').join("")+'</details>';
}
function characterNotes(scene,photo) {
  const rows=Object.values(scene.characterArt||{}), audit=scene.artDecision;
  if (!rows.length && !audit) return occasionNotes(scene.occasion);
  const actions={keep:"Giữ ảnh",replace:"Sửa cục bộ",new:"Vẽ mới"};
  return '<details class="stage-notes occasion-notes"><summary>Hồ sơ nhân vật · '+
    h([scene.occasion?.label,audit?actions[audit.action]:""].filter(Boolean).join(" · ")||"Theo thời kỳ")+'</summary>'+
    (audit?'<p><b>Đối chiếu khi nâng cấp</b> · '+h([audit.evidence,audit.held||(
      audit.action==="replace"?audit.fix:"")].filter(Boolean).join(" "))+'</p>':"")+
    rows.map(look=>'<p><strong>'+h(look.name)+'</strong> · '+h(look.role)+'</p><p>'+
      h(look.outfit)+'</p><p class="muted">'+h(look.reason)+'</p><ul>'+
      look.parts.map(p=>'<li><b>'+h(p.name)+'</b> · '+h(p.visual)+'<br><small>'+
        h([p.label,p.confidence,p.source==="book"?"Tư liệu nền":p.origin==="script"?p.source:""].filter(Boolean).join(" · "))+
        '</small></li>').join("")+'</ul>'+look.conflicts.map(t=>'<p class="muted">'+h(t)+'</p>').join("")).join("")+
    (photo?.referenceImages?.length?'<p>Mẫu tham chiếu · '+h(photo.referenceImages.map(r=>r.name).join(", "))+'</p>':"")+
    '</details>';
}
function occasionNotes(info) {
  if (!info) return "";
  if (info.retained) return '<p class="muted">'+h(info.label)+' · Giữ ảnh hoặc chỉ dẫn từ bản trước.</p>';
  return '<details class="stage-notes occasion-notes"><summary>Tạo hình theo hoàn cảnh · '+h(info.label)+'</summary>'+
    '<p>'+h(info.intent)+'</p>'+Object.values(info.looks).map(look=>
      '<p><strong>'+h(look.name)+'</strong> · '+h(look.period)+'</p>'+
      (look.wardrobe?'<p>Phục trang · '+h(look.wardrobe)+'</p>':"")+
      '<p>'+h([look.accent,look.status_label].filter(Boolean).join(" · "))+'</p>'+
      '<p class="muted">'+h([look.source_label,look.confidence,look.reason].filter(Boolean).join(" · "))+'</p>'+
      (look.warning?'<p>'+h(look.warning)+'</p>':"")).join("")+'</details>';
}
function sceneDetails(row,data,frames,state,rows) {
  if (!row) return "";
  const {scene,photo,status}=row;
  const quality=photo?.quality;
  const review=photo?.status==="Chờ duyệt" || photo?.status==="Đã duyệt";
  const controls=photo?openStep(review?"Mở ảnh và kiểm định":"Mở prompt và tạo ảnh",review?"gemini":"create-shots",photo.id,"primary")+
    (photo.group?button("Chỉnh storyboard và phụ kiện","shot-brief","small",photo.id,photo.directorLocked):""):"";
  return '<article class="stack"><div class="scene-tools">'+
    imagePager(rows.map(r=>r.scene.scene_id),scene.scene_id,"flow3-scene","Chuyển khung trong danh sách")+
    button("Đọc từ đây","reader-start","small",scene.scene_id)+'</div>'+
    '<header><h3>'+h(scene.scene_id+" · "+scene.title)+'</h3><p class="media-title">'+
    statusIcon(statuses[status]||"waiting",status,true)+' '+h(status)+'</p></header>'+
    (photo?.canSelectVersion?'<div class="actions">'+
      (state.before!==photo.id?manualImageButton(data,photo):"")+
      button("So sánh phiên bản","frame-versions","small",photo.id,
      live(data.flowJob)||live(data.imageJob))+'<small>Chọn và khóa ảnh khi đã dừng</small></div>':"")+
    (photo?.framePolicy?'<details class="reader-notes"><summary>Vai trò và yêu cầu của khung</summary>'+
      photo.framePolicy.required.cast.map(a=>'<p><strong>'+h(a.name)+'</strong> · '+h(a.role)+'</p>').join("")+
      '<p class="prose">'+h(photo.framePolicy.guide)+'</p></details>':"")+
    anchorList(scene)+directorLock(data,photo)+(frames?reviewHistory(photo,state):"")+
    (frames&&photo?.image&&!photo.directorHistory?.length?'<div class="gallery-models">'+image(photo.image,"Ảnh hiện tại")+
      image(photo.repairBefore,"Trước khi sửa")+image(photo.repairRejected,"Bản thử bị loại")+'</div>':"")+
    '<p class="muted">'+h([scene.location,scene.timeline,scene.segment_id].filter(Boolean).join(" · "))+'</p>'+
    (scene.duration?'<p><strong>'+h(scene.source_scene_id)+' · '+h(scene.duration)+' giây</strong></p>'+
      '<blockquote>'+h(scene.narration)+'</blockquote><p>'+h(scene.transition)+'</p>'+
      (scene.offscreen.length?'<p class="muted">Ngoài khung · '+h(scene.offscreen.join(", "))+'</p>':""):"")+
    eventNotes(scene.event)+directionNotes(scene)+spaceNotes(scene)+characterNotes(scene,photo)+compilerDetails(photo)+'<p class="prose">'+h(scene.shot)+'</p>'+
    (controls?'<div class="actions">'+controls+'</div>':'<p class="muted">Chạy bước Chuẩn bị tạo hình để tạo prompt và chọn ảnh tham chiếu cho từng khung.</p>')+
    '<h3>Nhân vật và phụ kiện trong kịch bản</h3>'+
    (scene.cast.length?'<ul class="flow3-cast">'+scene.cast.map(person=>{
      const ref=sample(data,person.sample||person.id);
      const profile=data.designProfiles[person.id];
      return '<li><div><strong>'+h(person.name)+'</strong><p class="muted">'+
        h([person.outfit,person.props,ref?"Mẫu v"+ref.version:"Chưa có mẫu"].filter(Boolean).join(" · "))+
        '</p></div>'+button(profile?"Ảnh phụ kiện":"Tạo hồ sơ",profile?"design-boards":"edit-design-profile","small",person.id)+'</li>';
    }).join("")+'</ul>':'<p class="muted">Khung bối cảnh.</p>')+
    referenceList(photo)+
    (frames?'<h3>Kết quả và kiểm định</h3>'+anatomyNotes(quality)+
      (photo?.image?"":'<p class="muted">Chưa có ảnh cho khung này.</p>')+
      (quality?.issues?.length?'<ul class="image-issues">'+quality.issues.map(issue=>'<li>'+h(issue.message)+'</li>').join("")+'</ul>':
        quality?.checked?'<p>Đã kiểm định ảnh.</p>':quality?.error?'<p>'+h(quality.error)+'</p>':"")+
      (photo?.detailedPrompt&&!photo.compiler?'<details><summary>Prompt đầy đủ</summary><p class="prose">'+
        h(photo.detailedPrompt)+'</p></details>':""):"")+'</article>';
}
function placeNotes(data) {
  if(!Object.keys(data.places||{}).length) return "";
  return '<h3>Bối cảnh chương · '+button("Hồ sơ địa danh","world-bible","small")+'</h3>'+
    '<div class="gallery-models">'+data.images.filter(i=>i.kind==="background").map(i=>{
      const rows=data.storyboard.filter(s=>data.sceneGroups.some(g=>(g.background===i.id||g.view_map?.[s.scene_id]===i.id)&&g.shots.includes(s.scene_id)));
      const site=data.places[i.environment?.place?.key]||Object.values(data.places).find(p=>p.location===i.location&&p.period===i.timeline);
      const score=i.quality?.locationScore;
      return '<article class="panel stack">'+image(i.image,i.location)+'<b>'+h(site?.path.join(" → ")||i.location)+'</b>'+
        '<small>'+h(i.status)+(score!=null?' · '+h(score)+'/100':"")+'</small>'+
        '<details><summary>Thiết kế và căn cứ · '+rows.length+' khung</summary>'+
        (i.view?'<p><b>Mẫu góc phụ</b> · '+h(i.view.camera)+'</p><p>'+h(i.view.reason)+'</p>':"")+
        (site?.spaces?.length?'<p>'+h(i.environment?.space?.axis||rows[0]?.space?.axis||"")+'</p><p>'+h(site.spatial_review)+'</p>':
          site?'<p>'+h(site.fields.anchors.text)+'</p><p>'+h(site.fields.anchors.citation)+'</p><p>'+h(site.review.reason)+'</p>':"")+
        '<p>'+h(i.environment?.state||"")+'</p><p class="muted">'+h(rows.map(s=>s.scene_id).join(", "))+'</p></details>'+
        openStep(i.image?"Xem kiểm định":"Xem prompt",i.image?"approve-sets":"create-sets",i.id)+'</article>';
    }).join("")+'</div>';
}
function assetList(data) {
  return '<div class="media-title"><h3>Phong cách của bộ</h3>'+
    '<div class="actions">'+button("Xem lần lượt","asset-browse","small")+
    button(data.styleReference?"Đổi ảnh phong cách":"Gắn ảnh phong cách","style-reference","small")+'</div></div>'+
    (data.styleReference?'<div class="style-sample">'+image(data.styleReference,"Mẫu phong cách tự gắn")+'</div>':"")+
    '<p class="prose">'+h(data.story.style||"Chưa có mô tả phong cách.")+'</p>'+
    '<h3>Nhân vật và phụ kiện</h3><p class="muted">Duyệt ảnh gốc của nhân vật, sau đó gắn mẫu phụ kiện vào hồ sơ. Studio tự chọn ảnh theo từng khung.</p>'+
    '<div class="actions">'+button("Hồ sơ tạo hình","design-library","small")+
    openStep("Tạo mẫu nhân vật","create-characters")+openStep("Duyệt mẫu","approve-characters")+'</div>'+
    '<div class="gallery-models">'+data.designCast.map(person=>{
    const ref=sample(data,person.id);
    const profile=data.designProfiles[person.id];
    const draft=data.designDrafts?.[person.id];
    const pending=data.images.find(item=>item.kind==="reference" && item.character_id===person.id &&
      item.image && item.status==="Chờ duyệt");
    const boards=Object.entries(profile?.boards||{}).filter(([,file])=>file);
    return '<article class="panel gallery-card stack"><h4>'+h(person.name)+'</h4>'+
      (ref?image(ref.image,"Mẫu đã duyệt · v"+ref.version):pending?"":'<p class="muted">Chưa có mẫu đã duyệt.</p>')+
      (pending?image(pending.image,imageReviewLabel(pending))+
        openStep("Xem và duyệt mẫu","approve-characters",pending.id,"small primary"):"")+
      (profile?'<details><summary>Hồ sơ tạo hình v'+h(profile.version)+'</summary><dl>'+
        Object.entries(data.designFields||{}).filter(([key])=>profile[key]).map(([key,label])=>
          '<dt>'+h(label)+'</dt><dd>'+h(profile[key])+'</dd>').join("")+'</dl></details>':"")+
      (boards.length?'<details><summary>Ảnh bổ sung · '+boards.length+'</summary>'+
        boards.map(([key,file])=>image("/media/"+file.split("/").map(encodeURIComponent).join("/"),data.designBoardTypes[key]||key)).join("")+'</details>':"")+
      '<div class="actions">'+button(draft?"Xem bản nháp":profile?"Sửa hồ sơ":"Tạo hồ sơ","edit-design-profile","small",person.id)+
      (profile?button("Gắn ảnh phụ kiện","design-boards","small",person.id):"")+'</div></article>';
  }).join("")+'</div>'+
    (data.images.some(row=>row.variant_of)?'<h3>Mẫu theo thời kỳ</h3><div class="gallery-models">'+
      data.images.filter(row=>row.variant_of).map(row=>'<article class="panel stack"><strong>'+h(row.title)+
        '</strong>'+image(row.image,row.period)+openStep(imageReviewLabel(row),row.image?"approve-characters":"create-characters",row.id)+'</article>').join("")+'</div>':"")+
    placeNotes(data)+'<h3>Bối cảnh của bộ</h3><div class="actions">'+openStep("Tạo bối cảnh","create-sets")+
    openStep("Duyệt bối cảnh","approve-sets")+'</div>'+
    (data.backgrounds.length?'<div class="gallery-models">'+data.backgrounds.map(row=>image(row.image,
      [row.location,row.variant,row.version?"v"+row.version:""].filter(Boolean).join(" · "))).join("")+'</div>':
      '<p class="muted">Chưa có bối cảnh đã duyệt.</p>');
}

export function flowThree(data,state) {
  const active=state.tab;
  if (active==="reader"&&data.narrativeHandoff) return chapterReader(data,state);
  const frames=active==="frames";
  const photos=new Map(data.images.filter(row=>row.kind==="shot").map(row=>[row.id,row]));
  const rows=(data.storyboard||[]).map(scene=>{
    const photo=photos.get(scene.scene_id);
    return {scene,photo,status:shotStatus(scene,photo,data)};
  }).filter(row=>!state.filter||row.status===state.filter);
  const selected=rows.find(row=>row.scene.scene_id===state.scene)||rows[0];
  const content=active==="output"?chapterHandoff(data)+
    (data.narrativeHandoff?'<div class="actions">'+openStep("Giọng đọc","voice")+openStep("Dựng video","render")+
      openStep("Duyệt và bàn giao","approve-video")+'</div>':"")+data.videos.map(row=>videoPlayer(row)+videoButtons(row)).join(""):
    !data.narrativeHandoff?empty("Chờ bàn giao nội dung","Duyệt kịch bản ở Flow 2 để xem storyboard của chương.")+
      button("Mở kịch bản chương","scope","small","2"):
      active==="assets"?'<div id="asset-list" class="stack">'+assetList(data)+'</div>':'<div class="flow3-layout"><section class="stack"><h3>'+
        (frames?"Khung truyện":"Cảnh từ kịch bản đã duyệt")+'</h3>'+
        storyboardList(rows,selected?.scene.scene_id,state.filter)+'</section>'+sceneDetails(selected,data,frames,state,rows)+'</div>';
  return '<section class="panel gallery-card stack">'+
    ((frames||active==="storyboard")?combatOverview(data)+passageControls(data,selected?.scene.scene_id)+ratings(data):"")+
    (data.reader?.preflight?.summary?'<details class="reader-notes"><summary>Director · Liên kết trước khi tạo ảnh</summary><p>'+
      h(data.reader.preflight.summary)+'</p>'+data.reader.preflight.problems.map(n=>'<p>'+h(n.target+" · "+n.evidence)+'</p>').join("")+'</details>':"")+
    [data.sequenceReview,data.passageReview].filter(r=>r?.frames).map(r=>
      '<details '+(r.issues.length?"open":"")+'><summary>Kiểm tra liên kết '+(r.selection?"đoạn":"chương")+' · '+
      r.frames+' khung · '+r.lines+' câu · '+r.issues.length+' lỗi · '+(r.suggestions?.length||0)+' góp ý</summary>'+
      r.issues.map(i=>'<p>'+openStep(i.frame,"gemini",i.frame)+' '+h(i.impact+"/10 · "+i.evidence)+' '+h(i.fix)+'</p>').join("")+
      (r.suggestions||[]).map(i=>'<p class="muted">'+openStep(i.frame,"gemini",i.frame)+' '+
        h("Góp ý · "+i.impact+"/10 · "+i.evidence+" "+i.reason)+'</p>').join("")+'</details>').join("")+
    (data.directionChecks?.length?'<details><summary>'+new Set(data.storyboard.map(s=>s.source_scene_id)).size+
      ' cảnh · '+photos.size+' khung · '+data.directionChecks.length+' lượt kiểm tra storyboard</summary>'+
      data.directionChecks.map(row=>'<p><b>'+h(row.first)+'</b> · '+h(row.assessment)+'</p>').join("")+'</details>':"")+
    (data.narrativeHandoff?'<div class="media-title"><div class="actions">'+
      openStep("Chuẩn bị tạo hình","art")+
      (data.images.length?openStep("Tạo khung truyện","create-shots")+openStep("Kiểm định ảnh","gemini"):"")+
      button("Cập nhật","flow3-refresh","small")+'</div><strong>ChatGPT · 9Router</strong></div>':"")+
    (frames&&data.narrativeHandoff?'<details data-preview-part="images-only"><summary>Chỉ chạy phần hình ảnh</summary>'+
      chapterImageControls()+'</details>':"")+content+'</section>';
}
