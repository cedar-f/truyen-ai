import {button, chapterHandoff, chapterImageControls, empty, field, h, imageReviewLabel, option, referenceList, statusIcon, videoButtons, videoPlayer} from "/panels.js";

const statuses={"Chờ khung trước":"blocked","Chờ mẫu":"blocked","Chờ bối cảnh":"blocked","Chờ chọn hồi tưởng":"blocked","Chờ vật mốc":"blocked",
  "Đạt · Chờ duyệt":"waiting","Chờ kiểm định":"ready","Cần xem":"waiting","Lỗi kiểm định":"error",
  "Sẵn sàng":"ready","Đang chạy":"running","Cần sửa":"error","Đã duyệt":"done","Chờ chuẩn bị":"blocked"};
const workspaces={storyboard:"Storyboard",assets:"Tài sản",frames:"Khung và kiểm định",output:"Bản dựng",work:"Các bước sản xuất"};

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
  const job=data.imageJob;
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
function storyboardList(rows, selected, filter) {
  return field("Trạng thái khung",'<select id="flow3-filter">'+option("","Tất cả",filter)+
    Object.keys(statuses).map(label=>option(label,label,filter)).join("")+'</select>')+
    (rows.length?'<ul class="flow3-scenes">'+rows.map(({scene,status})=>{
      const current=scene.scene_id===selected;
      return '<li><button type="button" class="button '+(current?"selected":"")+
        '" data-action="flow3-scene" data-value="'+h(scene.scene_id)+'" aria-pressed="'+current+'">'+
        '<span>'+h(scene.scene_id+" · "+scene.title)+'</span><span class="muted">'+h(status)+'</span></button></li>';
    }).join("")+'</ul>':empty("Không có khung","Đổi bộ lọc để xem các khung khác."));
}
function sceneDetails(row,data,frames) {
  if (!row) return "";
  const {scene,photo,status}=row;
  const quality=photo?.quality;
  const review=photo?.status==="Chờ duyệt" || photo?.status==="Đã duyệt";
  const controls=photo?openStep(review?"Mở ảnh và kiểm định":"Mở prompt và tạo ảnh",review?"gemini":"create-shots",photo.id,"primary")+
    (photo.group?button("Chỉnh storyboard và phụ kiện","shot-brief","small",photo.id):""):"";
  return '<article class="stack"><header><h3>'+h(scene.scene_id+" · "+scene.title)+'</h3><p class="media-title">'+
    statusIcon(statuses[status]||"waiting",status,true)+' '+h(status)+'</p></header>'+
    '<p class="muted">'+h([scene.location,scene.timeline,scene.segment_id].filter(Boolean).join(" · "))+'</p>'+
    (scene.duration?'<p><strong>'+h(scene.source_scene_id)+' · '+h(scene.duration)+' giây</strong></p>'+
      '<blockquote>'+h(scene.narration)+'</blockquote><p>'+h(scene.transition)+'</p>'+
      (scene.offscreen.length?'<p class="muted">Ngoài khung · '+h(scene.offscreen.join(", "))+'</p>':""):"")+
    '<p class="prose">'+h(scene.shot)+'</p>'+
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
    (frames?'<h3>Kết quả và kiểm định</h3>'+
      (photo?.image?'<div class="gallery-models">'+image(photo.image,"Ảnh hiện tại")+image(photo.repairBefore,"Trước khi sửa")+
        image(photo.repairRejected,"Bản thử bị loại")+'</div>':'<p class="muted">Chưa có ảnh cho khung này.</p>')+
      (quality?.issues?.length?'<ul class="image-issues">'+quality.issues.map(issue=>'<li>'+h(issue.message)+'</li>').join("")+'</ul>':
        quality?.checked?'<p>Đã kiểm định ảnh.</p>':quality?.error?'<p>'+h(quality.error)+'</p>':"")+
      (photo?.detailedPrompt?'<details><summary>Prompt đầy đủ</summary><p class="prose">'+
        h(photo.detailedPrompt)+'</p></details>':""):"")+'</article>';
}
function assetList(data) {
  return '<div class="media-title"><h3>Phong cách của bộ</h3>'+
    button(data.styleReference?"Đổi ảnh phong cách":"Gắn ảnh phong cách","style-reference","small")+'</div>'+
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
    '<h3>Bối cảnh của bộ</h3><div class="actions">'+openStep("Tạo bối cảnh","create-sets")+
    openStep("Duyệt bối cảnh","approve-sets")+'</div>'+
    (data.backgrounds.length?'<div class="gallery-models">'+data.backgrounds.map(row=>image(row.image,
      [row.location,row.variant,row.version?"v"+row.version:""].filter(Boolean).join(" · "))).join("")+'</div>':
      '<p class="muted">Chưa có bối cảnh đã duyệt.</p>');
}

export function flowThree(data,state) {
  const active=state.tab;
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
      active==="assets"?assetList(data):'<div class="flow3-layout"><section class="stack"><h3>'+
        (frames?"Khung truyện":"Cảnh từ kịch bản đã duyệt")+'</h3>'+
        storyboardList(rows,selected?.scene.scene_id,state.filter)+'</section>'+sceneDetails(selected,data,frames)+'</div>';
  return '<section class="panel gallery-card stack">'+
    (data.sequenceReview?.frames?'<details '+(data.sequenceReview.issues.length?"open":"")+'><summary>Kiểm tra liên kết · '+
      data.sequenceReview.frames+' khung · '+data.sequenceReview.lines+' câu · '+data.sequenceReview.issues.length+' lỗi</summary>'+
      data.sequenceReview.issues.map(i=>'<p>'+openStep(i.frame,"gemini",i.frame)+' '+h(i.evidence)+' '+h(i.fix)+'</p>').join("")+'</details>':"")+
    (data.directionChecks?.length?'<details><summary>'+new Set(data.storyboard.map(s=>s.source_scene_id)).size+
      ' cảnh · '+photos.size+' khung · '+data.directionChecks.length+' lượt kiểm tra storyboard</summary>'+
      data.directionChecks.map(row=>'<p><b>'+h(row.first)+'</b> · '+h(row.assessment)+'</p>').join("")+'</details>':"")+
    (data.narrativeHandoff?'<div class="media-title"><div class="actions">'+
      openStep("Chuẩn bị tạo hình","art","",data.images.length?"small":"primary")+
      (data.images.length?openStep("Tạo khung truyện","create-shots")+openStep("Kiểm định ảnh","gemini"):"")+
      button("Cập nhật","flow3-refresh","small")+'</div><strong>ChatGPT · 9Router</strong></div>':"")+
    (frames&&data.narrativeHandoff?chapterImageControls():"")+content+'</section>';
}
