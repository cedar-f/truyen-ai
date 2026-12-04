export const h = value => String(value ?? "").replace(/[&<>"']/g, char => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[char]);

const effortNames = {none:"Không", minimal:"Tối thiểu", low:"Thấp", medium:"Vừa", high:"Cao", xhigh:"Rất cao", max:"Tối đa", ultra:"Ultra"};
export const states = {done:"Hoàn tất", skipped:"Đã bỏ qua", ready:"Sẵn sàng", waiting:"Cần bạn", blocked:"Chờ đầu vào", running:"Đang chạy", error:"Có lỗi", paused:"Đã dừng để sửa", cancelled:"Đã hủy", published:"Đã duyệt", preview:"Bản xem", history:"Bản trước"};
export const live = job => !!job && (job.ended === null || ["queued","running"].includes(job.state));
const statusShapes = {
  done:'<path d="m3.5 8 3 3 6-6"/>',
  error:'<path d="m4.5 4.5 7 7m0-7-7 7"/>',
  waiting:'<path d="M8 3v6m0 3.5v.5"/>',
  running:'<circle cx="8" cy="8" r="5.5" opacity=".25"/><path d="M8 2.5a5.5 5.5 0 0 1 5.5 5.5"/>',
  blocked:'<circle cx="8" cy="8" r="5.5"/><path d="M8 5v3l2 1.5"/>',
  ready:'<circle cx="8" cy="8" r="2" fill="currentColor" stroke="none"/>',
  skipped:'<path d="m4 4 4 4-4 4m7-8v8"/>',
  preview:'<path d="m6 4 6 4-6 4z"/>',
  history:'<path d="M3.5 4v4h4M4 7.5a4.5 4.5 0 1 1 1.5 4"/>',
  paused:'<path d="M6 4v8m4-8v8"/>',
  cancelled:'<circle cx="8" cy="8" r="5.5"/><path d="m4.5 11.5 7-7"/>',
};
export function statusIcon(state, label = states[state] || "Bản nháp", inButton=false) {
  const shape=statusShapes[state==="published"?"done":state] || statusShapes.ready;
  return '<span class="status-icon '+h(state)+'" role="img" aria-label="'+h(label)+'" data-label="'+h(label)+'"'+
    (inButton?"":' tabindex="0"')+'><svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true" fill="none" '+
    'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'+shape+'</svg></span>';
}
const artStatus = {"Đã duyệt":"done","Chờ duyệt":"waiting","Cần tạo lại":"waiting","Chờ mẫu":"blocked",
  "Chờ bối cảnh":"blocked","Chờ chọn hồi tưởng":"waiting","Chờ vật mốc":"waiting","Chờ ảnh":"ready"};
export const imageStatus = item => statusIcon(artStatus[item.status], item.status);
export const imageLocked = item => ["Chờ mẫu","Chờ bối cảnh","Chờ chọn hồi tưởng","Chờ vật mốc"].includes(item.status);
export const imageBatchApprovable = item => item.status==="Chờ duyệt" && !item.quality?.issues.length &&
  (item.origin!=="vast-comfy" || item.quality?.checked);
export const imageCreation = ["create-characters","create-sets","create-shots"];
export const imageApproval = ["approve-characters","approve-sets","gemini"];
export const option = (value, label, picked) => '<option value="'+h(value)+'"'+(String(value)===String(picked)?" selected":"")+'>'+h(label)+'</option>';
export const button = (label, action, extra = "", value = "", disabled = false) =>
  '<button type="button" class="button '+h(extra)+'" data-action="'+h(action)+'" data-value="'+h(value)+'"'+(disabled?" disabled":"")+'>'+h(label)+'</button>';
export function stopButtons(job) {
  if (!live(job)) return "";
  return '<div class="actions job-controls">'+
    (job.stepAction==="write"?button(job.stopRequested==="pause"?"Đang chờ hết đoạn":"Dừng sau đoạn để sửa",
      "pause-job","small",job.id,!!job.stopRequested):"")+
    button(job.stopRequested==="cancel"?"Đang hủy":"Hủy lượt chạy","cancel-job","small danger",job.id,job.stopRequested==="cancel")+'</div>';
}
export const callout = (message, type = "") => '<div class="callout '+h(type)+'">'+h(message)+'</div>';
export const empty = (title, message) => '<div class="empty"><h2>'+h(title)+'</h2><p>'+h(message)+'</p></div>';
export const field = (label, input) => '<label class="field"><span>'+h(label)+'</span>'+input+'</label>';
const area = (id, text, rows = 5) => '<textarea id="'+h(id)+'" rows="'+rows+'">'+h(text)+'</textarea>';
const collapsible = (label, content) => '<details><summary>'+h(label)+'</summary><div class="stack">'+content+'</div></details>';
const getDownload = (label, url, name) => '<a class="button small" href="'+h(url)+'" download="'+h(name)+'">'+h(label)+'</a>';

export function modelFields(models, picked, prefix, inherited = {}) {
  const model = models.find(item => item.id === (picked.model || inherited.model)) || models.find(item => item.default);
  const stale = picked.model && !models.some(item => item.id === picked.model);
  const effort = picked.effort || "";
  const id = h(prefix);
  const modelSelect = '<select id="'+id+'-model" class="model-select" data-prefix="'+id+'">'+
    option("", inherited.model ? "Theo dự án · "+(models.find(item=>item.id===inherited.model)?.name || inherited.model) : "Mặc định của Codex", picked.model) +
    (stale ? option(picked.model, picked.model+" · không khả dụng", picked.model) : "") +
    models.map(item => option(item.id, item.name, picked.model)).join("")+'</select>';
  const effortSelect = '<select id="'+id+'-effort">'+
    option("", inherited.effort && !picked.model ? "Theo dự án" : "Mặc định theo model", effort)+
    (effort && !model?.efforts.includes(effort) ? option(effort, effort+" · không khả dụng", effort) : "")+
    (model?.efforts || []).map(value => option(value, effortNames[value] ?? value, effort)).join("")+'</select>';
  return '<div class="field-row">'+field("Model Codex",modelSelect)+field("Mức suy luận",effortSelect)+'</div>';
}

export function stepSuggestion(recommendation, models) {
  if (!recommendation) return null;
  const model=recommendation.models?.map(id=>models.find(item=>item.id===id)).find(Boolean) ||
    (recommendation.models ? models.find(item=>item.default) : null);
  const effort=model?.efforts.includes(recommendation.effort) ? recommendation.effort : model?.effort;
  const label=model ? model.name+(effort?" · "+(effortNames[effort]||effort):"") :
    (recommendation.label || recommendation.models?.[0] || "");
  return {label, model:model?.id, effort, reason:recommendation.reason};
}

export function videoPlayer(video) {
  if (!video) return empty("Chưa có video", "Khi ảnh và tiếng đã đủ, chạy bước Dựng video.");
  const track = video.subtitles ? '<track kind="subtitles" label="Tiếng Việt" srclang="vi" src="'+h(video.subtitles)+'?vtt=1">' : "";
  return '<div class="video-shell"><video controls preload="metadata" playsinline aria-label="Xem bản dựng" src="'+h(video.video)+'"'+
    (video.poster ? ' poster="'+h(video.poster)+'"' : '')+'>'+track+'</video></div>';
}

export function videoButtons(video) {
  if (!video) return "";
  return '<div class="actions">'+getDownload("Tải MP4",video.video,"chuong.mp4")+
    (video.subtitles ? getDownload("Tải SRT",video.subtitles,"chuong.srt") : "")+'</div>';
}

export const localDate = (seconds, precise=false) => new Date(seconds*1000).toLocaleString("vi-VN", {
  dateStyle:"short",timeStyle:precise?"medium":"short",
});
const imageTile = (url, label) => url ? '<figure class="image-tile"><img src="'+h(url)+'" alt="'+h(label)+'" loading="lazy"><figcaption>'+h(label)+'</figcaption></figure>' : "";

function videoStudio(data, ui, node) {
  const video = data.videos.find(item => item.id === ui.video) ||
    data.videos.find(item => item.state === "preview") || data.videos.find(item => item.state === "published") || data.videos[0];
  if (!video) return videoPlayer();
  return '<div class="media-title">'+statusIcon(video.state)+'<span class="muted">'+h(localDate(video.date))+'</span></div>'+
    videoPlayer(video)+
    field("Phiên bản video",'<select id="video-choice">'+data.videos.map(item => option(item.id,
      (states[item.state] || item.state)+" · "+localDate(item.date),video.id)).join("")+"</select>")+
    videoButtons(video)+(node.action === "approve-video" && node.status === "waiting" && video.state==="preview"
      ? button("Duyệt bản dựng và bàn giao","confirm","primary",node.id) : "");
}

export function sceneLabel(section, scene) {
  return "Đoạn "+section+" · "+(scene>0?"Cảnh "+String(scene).padStart(2,"0"):"Toàn đoạn");
}

const impactScore = issue => issue.severity==="error"?10:
  Number.isInteger(issue.impact) && issue.impact>=0 && issue.impact<=10?Math.min(issue.impact,9):null;

export function impactLabel(issue) {
  const score=impactScore(issue);
  return score===null?"Chưa chấm":score+"/10";
}

export function reviewIssues(data) {
  const sectionIndexes = new Map((data.script?.sections || []).map((part, index) => [part.segment_id, index]));
  const issues = (data.review.sections || []).flatMap(part => part.issues.map((issue,index) => ({
    ...issue, section: part.segment_id, number:index+1, id: part.segment_id+"#"+(index+1),
    sceneKey: issue.scene>0 && sectionIndexes.has(part.segment_id)?
      sectionIndexes.get(part.segment_id)+"-"+(issue.scene-1):"",
  })));
  return issues.sort((a,b)=>Number(b.severity==="error")-Number(a.severity==="error") ||
    (impactScore(b)??10)-(impactScore(a)??10));
}

export function reviewIssueList(issues, {repair=false, linkScenes=false, selected=""}={}) {
  return '<ul class="review-list">'+issues.map(item=>{
    const title=(item.severity==="error"?"Lỗi":"Góp ý")+" · "+impactLabel(item)+" · "+sceneLabel(item.section,item.scene);
    const message='<b>'+h(title)+'</b><span>'+h(item.message)+'</span>'+
      (item.evidence_verified?'<small>Bằng chứng “'+h(item.evidence_quote)+'”</small>':"")+
      (item.manual_reason?'<small>'+h(item.manual_reason)+'</small>':"");
    const content=repair?
      '<button type="button" class="review-item" data-action="open-repair-issue" data-value="'+h(item.id)+
      '" aria-pressed="'+(item.id===selected)+'">'+message+'</button>':
      message+(linkScenes && item.sceneKey?button("Mở cảnh","edit-review-scene","small",item.sceneKey):"");
    return '<li class="review-row '+h(item.severity)+'">'+content+'</li>';
  }).join("")+'</ul>';
}

export function manualApprovalButton(data) {
  return data.canApproveManually?button("Bỏ qua kiểm định và duyệt","approve-script-manually","small"):"";
}

function batchOverview(data, action) {
  const preview=data.batchPreviews?.[action];
  if (!preview) return "";
  const unit=action==="art"?" nhóm prompt":" đoạn";
  const content=action==="write"?button("Xem bản kịch bản đang viết","open-writing-preview","small primary"):
    preview.sections.map(part=>{
      let details;
      if (action==="read") {
        details='<pre class="prose">'+h(JSON.stringify(part.facts,null,2))+'</pre>';
      } else if (action==="review") {
        const issues=reviewIssues({...data,review:{sections:[part]}});
        details=issues.length?reviewIssueList(issues):'<p class="muted">Đoạn này chưa có lỗi hoặc góp ý.</p>';
      } else {
        details=part.prompts.map(item=>'<div><h3>'+h(item.id+" · "+item.title)+'</h3><p class="prose">'+h(item.prompt)+'</p></div>').join("");
      }
      return '<details data-preview-part="'+h(action+"-"+part.segment_id)+'"><summary>'+h(part.segment_id)+
        '</summary><div class="stack">'+details+'</div></details>';
    }).join("");
  return '<section class="stack batch-preview"><div class="media-title"><h3>Bản xem trước</h3><small>'+
    h(preview.sections.length+"/"+preview.total+unit)+'</small></div>'+content+'</section>';
}

function scriptStudio(data, node, repairs, selectedIssue) {
  const partial=batchOverview(data,node.action);
  if (node.action==="read") {
    return partial+field("Văn bản chương",'<pre class="prose">'+h(data.source)+'</pre>')+
      button("Sửa văn bản chương","panel","small","source")+
      (data.reading ? collapsible("Dữ kiện đã đọc",'<pre class="prose">'+h(JSON.stringify(data.reading.sections,null,2))+'</pre>') : "");
  }
  if (!data.script) return partial||empty("Chưa có kịch bản","Chạy Đọc hiểu rồi Biên kịch.");
  const issues = reviewIssues(data);
  const errors = issues.filter(item=>item.severity==="error");
  const currentReport = !!data.reviewRevision;
  let body = "";
  if (node.skipped) body += callout("Đã bỏ qua kiểm định AI. Kịch bản đã được duyệt thủ công.","info");
  if (data.review.sections && (currentReport || !data.approved)) {
    body += '<div class="media-title"><strong>Kết quả kiểm định</strong><span class="muted">'+
      h(errors.length+" lỗi · "+(issues.length-errors.length)+" góp ý")+'</span></div>';
    if (!currentReport) body += callout("Chạy lại Kiểm định để cập nhật báo cáo cho bản kịch bản hiện tại.");
    body += issues.length?reviewIssueList(issues,{
      repair:currentReport && !!data.scriptRepairs, linkScenes:currentReport, selected:selectedIssue,
    }):callout("Báo cáo không có lỗi hoặc góp ý.","info");
  }
  let approval = "";
  let repairActions = "";
  if (node.action==="approve-script") {
    const qa=currentReport?data.review.qa:null;
    if (qa?.rejected?.length) {
      body += collapsible("Bản vá đã loại khi xác minh",'<div class="stack">'+qa.rejected.map(patch=>
        '<div><b>'+h(sceneLabel(patch.unit[0],patch.unit[1]))+'</b>'+Object.entries(patch.changes).map(([field,[before,after]])=>
          '<p class="muted">'+h(field)+'</p><p><strong>Đang giữ</strong> '+h(before??"—")+
          '</p><p><strong>Bản thử</strong> '+h(after??"—")+'</p>').join("")+'</div>').join("")+'</div>');
    }
    if (data.approved) {
      const reason=Number.isInteger(data.approvalImpactLimit)?
        "Studio đã tự duyệt khi hết mục chặn ở ngưỡng "+data.approvalImpactLimit+"/10.":
        "Studio đã tự duyệt sau khi kiểm định sạch.";
      body += callout(data.automaticApproval?reason:
        data.manualApproval?"Bản kịch bản này đã được duyệt thủ công.":"Bản kịch bản này đã được duyệt.","info");
    } else if (node.status==="blocked" && !currentReport && data.steps["2"].some(row=>row.action==="review"&&row.status==="ready")) {
      approval = button("Chạy Kiểm định lại","run-repair-review","primary");
    } else if (node.status==="waiting" && currentReport) {
      if (issues.length) {
        repairActions='<div class="actions script-repair-batches">'+
          button("AI sửa tất cả lỗi","repair-batch","small","errors",!errors.length)+
          button("AI sửa tất cả lỗi và góp ý","repair-batch","small","all")+'</div>';
      }
      if (errors.length) {
        body += callout("Còn "+errors.length+" lỗi kiểm định. Bạn có thể sửa các cảnh hoặc xác nhận dùng bản kịch bản này.");
        approval = button("Duyệt với lỗi còn lại","approve-script-errors","primary",node.id);
      } else {
        approval = button("Duyệt kịch bản","confirm","primary",node.id);
      }
    }
  }
  const manual = ["review","approve-script"].includes(node.action)?manualApprovalButton(data):"";
  body += repairActions+'<div class="actions">'+button("Sửa kịch bản","panel","small","script")+approval+manual+'</div>'+repairs;
  return partial+body+'<div class="reading-list">'+data.script.sections.flatMap(part=>part.scenes.map((scene,index)=>
    collapsible(sceneLabel(part.segment_id,index+1)+" · "+scene.title,
      scene.lines.map(line=>'<p class="prose"><strong>'+h(line.speaker)+'</strong> '+h(line.text)+'</p>').join("")))).join("")+'</div>';
}

const reviewDraftKey = job => job.id+"@"+job.imageRevision;
export const imageRepairText = (ui, job) => ui.imageRepairs?.get(reviewDraftKey(job)) ?? job.quality?.prompt ?? "";
export function keepImageRepair(ui, job, value) {
  ui.imageRepairs??=new Map();
  ui.imageRepairs.set(reviewDraftKey(job),value);
}

function sceneSetup(data, ui, group, job) {
  const draft=ui.sceneDrafts?.get(group.id);
  const matches=data.backgrounds.filter(set=>set.style===data.story.style &&
    set.location.localeCompare(group.location,"vi",{sensitivity:"accent"})===0 && set.variant);
  const variant=field("Biến thể bối cảnh",
    '<input id="scene-variant" name="variant" list="scene-variants" maxlength="100" placeholder="Bối cảnh gốc" value="'+
    h(draft?.variant??group.variant)+'"><datalist id="scene-variants">'+matches.map(set=>option(set.variant,set.variant)).join("")+'</datalist>');
  const staging=field("Bố trí đầu cảnh",
    '<textarea id="scene-staging" name="staging" rows="3" maxlength="4500" required>'+h(draft?.staging??group.staging)+'</textarea>');
  return '<div class="scene-settings"><div class="media-title"><h3>'+h(group.location)+'</h3>'+
    (job.version?'<span class="muted">v'+h(job.version)+'</span>':"")+'</div>'+
    '<p class="muted">'+h(group.shots.join(" · "))+'</p>'+
    '<details'+(draft?" open":"")+'><summary>Bố trí và biến thể</summary>'+
    '<form class="stack" data-form="scene-group" data-id="'+h(group.id)+'" data-revision="'+h(group.revision)+'">'+
    variant+staging+'<div class="actions"><button class="button small" type="submit">Lưu bố trí</button></div></form>'+
    (group.shots.length>1?'<form class="stack scene-split" data-form="scene-split" data-id="'+h(group.id)+'" data-revision="'+h(group.revision)+'">'+
    field("Bắt đầu cụm mới từ khung",'<select name="splitAt">'+group.shots.slice(1).map(tag=>option(tag,tag)).join("")+'</select>')+
    '<div class="actions"><button class="button small" type="submit">Tách cụm</button></div></form>':"")+'</details></div>';
}

function sceneComparison(data, group, job) {
  const index=group.shots.indexOf(job.id);
  const tiles=[["Ảnh chuẩn",group.background],["Khung trước",group.shots[index-1]],["Khung hiện tại",job.id],
    ["Khung sau",group.shots[index+1]]];
  return '<div class="scene-comparison" aria-label="So bối cảnh và các khung trong cùng cảnh">'+tiles.map(([label,tag])=>{
    const item=data.images.find(row=>row.id===tag);
    const set=item?.kind==="background";
    const picture=item?.image&&(!set||item.status==="Đã duyệt")?
      '<img src="'+h(item.image)+'" alt="" loading="lazy">':'<span class="compare-empty">'+(tag?"Chưa có ảnh":"—")+'</span>';
    const contents=picture+'<span>'+h(label+(tag&&!set?" · "+tag:""))+'</span>';
    return item&&!set&&tag!==job.id?
      '<button type="button" class="compare-tile" data-action="select-image" data-value="'+h(tag)+'">'+contents+'</button>':
      '<div class="compare-tile'+(tag===job.id?" current":"")+'">'+contents+'</div>';
  }).join("")+'</div>';
}

function qualityPanel(data, ui, job) {
  if (!job.quality) return "";
  const quality=job.quality;
  const current=["Chờ duyệt","Đã duyệt"].includes(job.status);
  const title=current && quality.issues.length?"Cần xem lại ảnh":"Kiểm tra hình ảnh";
  const size=quality.size.join(" × ")+" · khung xuất "+quality.target.join(" × ");
  const inspectionStatus=quality.error?statusIcon("error","Chưa hoàn tất kiểm tra bằng AI"):
    quality.checked?statusIcon(quality.issues.length?"waiting":"done",quality.issues.length?"Có cảnh báo cần xem":"AI đã kiểm tra ảnh"):
    statusIcon("ready","Chưa kiểm tra bằng AI");
  const issueList = values => '<ul class="image-issues">'+values.map(issue=>'<li>'+
    (issue.impact===undefined?"":'<strong>'+h(issue.impact)+'/10</strong> · ')+h(issue.message)+'</li>').join("")+'</ul>';
  const issues=current && quality.issues.length?issueList(quality.issues):"";
  const suggestions=current && quality.suggestions?.length?
    '<p class="muted">Góp ý dưới ngưỡng</p>'+issueList(quality.suggestions):"";
  const notes=current && quality.notes?.length?
    '<p class="muted">Góp ý về mẫu</p><ul>'+quality.notes.map(note=>'<li>'+h(note)+'</li>').join("")+'</ul>':"";
  const mask=["qwen-image-edit-2511-fp8","qwen-2512-2511-fp8"].includes(data.imageSettings?.settings?.vastModel);
  const correction=current&&quality.prompt?
    field("Prompt sửa đề xuất",'<textarea id="image-repair" rows="4" maxlength="24000">'+h(imageRepairText(ui,job))+'</textarea>')+
    '<div class="actions">'+button("Áp dụng và tạo lại","image-repair-apply","small primary",job.id)+
    button("Sao chép prompt sửa","copy-image-repair","small")+'</div>':"";
  const comparison=job.repairRejected ? callout(job.image_repair.hold,"info")+
    collapsible("So sánh ảnh giữ lại và bản thử",'<div class="image-grid">'+
    imageTile(job.image,"Đang giữ")+imageTile(job.repairRejected,"Bản thử")+'</div>'):
    job.repairBefore ? collapsible("Ảnh trước và sau khi sửa",'<div class="image-grid">'+
    imageTile(job.repairBefore,"Trước khi sửa")+imageTile(job.image,"Sau khi sửa")+'</div>'):"";
  const repairSource=current && quality.repairScope==="FIX_BASE_ASSET"?
    callout("Kiểm tra lại ảnh tham chiếu đã duyệt · "+quality.suspectAsset,"info"):"";
  return '<section class="image-quality stack'+(issues?" flagged":"")+'"><div class="media-title"><h3>'+h(title)+'</h3>'+
    inspectionStatus+'</div><p class="muted">'+h(size)+'</p>'+issues+suggestions+notes+comparison+repairSource+
    (current && quality.error?'<p class="muted">'+h(quality.error)+'</p>':"")+correction+
    (current?'<div class="actions">'+button(quality.checked?"Kiểm tra lại bằng AI":"Kiểm tra bằng AI","image-audit","small",job.id)+
      (mask?button("Sửa vùng","edit-image-mask","small",job.id):"")+
      (quality.canUpscale?button("Tăng kích thước ảnh","image-upscale","small",job.id):"")+'</div>':"")+'</section>';
}

function imageStudio(data, ui, kind, creation=false) {
  const samples=kind==="reference";
  const backgrounds=kind==="background";
  const label=samples?"Mẫu nhân vật":backgrounds?"Bối cảnh":"Khung truyện";
  const jobs = data.images.filter(item=>item.kind===kind);
  const addSample=samples?button("Thêm mẫu nhân vật","add-image-reference","small"):"";
  const reused=samples?(data.chapterReferences||[]).filter(ref=>!jobs.some(job=>job.character_id===ref.character_id)):[];
  const gallery=reused.length?'<details><summary>Mẫu đã kế thừa · '+reused.length+'</summary><div class="image-grid">'+
    reused.map(ref=>imageTile(ref.image,ref.name+" · v"+ref.version)).join("")+'</div></details>':"";
  if (!jobs.length) {
    if (!data.images.length) return empty("Chưa có công việc hình ảnh","Duyệt kịch bản rồi chạy Chuẩn bị tạo hình.");
    if (backgrounds) {
      const art=data.steps["2"].find(row=>row.action==="art");
      return callout("Chương đang dùng ảnh từ quy trình trước. Chuẩn bị lại để tạo cụm cảnh và ảnh bối cảnh chung.","info")+
        (art?button("Chuẩn bị lại hình chương","run-step","small primary",art.id):"");
    }
    return (reused.length?callout("Chương này đã có đủ ảnh mẫu nhân vật.","info"):
      callout(samples?"Chương này không cần thêm mẫu nhân vật.":"Chương chưa có khung hình.","info"))+gallery+
      (addSample?'<div class="actions">'+addSample+'</div>':"");
  }
  const preferred=jobs.find(item=>item.id===ui.imageSelections?.[kind]) || jobs.find(item=>item.status==="Chờ duyệt") ||
    jobs.find(item=>["Chờ ảnh","Cần tạo lại"].includes(item.status)) || jobs[0];
  const group=backgrounds?(data.sceneGroups.find(item=>item.id===ui.sceneGroup) ||
    data.sceneGroups.find(item=>item.background===preferred.id)):
    data.sceneGroups.find(item=>item.id===preferred.group);
  const job=backgrounds?jobs.find(item=>item.id===group?.background) || preferred:preferred;
  ui.image = job.id;
  if (backgrounds) ui.sceneGroup=group?.id;
  const required=jobs.filter(item=>!item.extraReference);
  const count=required.filter(item=>item.status==="Đã duyệt").length+reused.length;
  const total=required.length+reused.length;
  const locked=imageLocked(job);
  const lockMessage={"Chờ mẫu":"Duyệt mẫu nhân vật để mở khung này.",
    "Chờ bối cảnh":backgrounds?"Duyệt ảnh chuẩn gốc trước khi tạo biến thể này.":"Duyệt ảnh chuẩn bối cảnh để mở khung này.",
    "Chờ chọn hồi tưởng":"Mở storyboard để chọn khung gốc của hồi tưởng.",
    "Chờ vật mốc":"Mở storyboard để đối chiếu vật mốc với mặt bằng của cảnh."};
  const mode=ui.imageMode??"codex";
  const draft=ui.imagePrompts?.get(job.id)?.value??job.prompt;
  const origins={"vast-comfy":"Vast.ai · ComfyUI","codex-imagegen":"Codex ImageGen","imagegen":"ImageGen","gemini-apps":"Gemini","nhap-tep":"Tệp nhập",
    "mau-ban-dau":"Mẫu bản đầu","khung-ban-dau":"Khung bản đầu","upscaled":"Ảnh đã tăng kích thước"};
  const preview=job.image?
    '<figure class="image-job-preview"><a href="'+h(job.image)+'" target="_blank" rel="noopener" aria-label="Mở ảnh kích thước gốc">'+
    '<img src="'+h(job.image)+'" alt="'+h(job.title)+'"></a><figcaption>'+
    h(origins[job.origin]||"Ảnh của cảnh")+
    '<span>Mở ảnh kích thước gốc</span></figcaption></figure>':"";
  const roleLabels={character:"Mẫu nhân vật",background:"Ảnh chuẩn bối cảnh",previous:"Khung trước cùng cảnh",base:"Bối cảnh gốc",
    event:"Khung hồi tưởng gốc",scale:"Ảnh so tỷ lệ",equipment:"Ảnh mẫu đạo cụ",layout:"Phác thảo bố cục"};
  const references=job.referenceImages.map(ref=>imageTile(ref.image,
    (roleLabels[ref.role]||"Ảnh tham chiếu")+" · "+ref.name+(ref.version?" · v"+ref.version:""))).join("");
  const modes='<div class="tabs image-modes" aria-label="Cách tạo ảnh">'+
    [["codex","Tạo trong Studio"],["external","Dùng AI khác"]].map(([key,label])=>
      '<button type="button" class="tab'+(mode===key?" selected":"")+'" data-action="image-mode" data-value="'+key+
      '" aria-pressed="'+(mode===key)+'">'+h(label)+'</button>').join("")+'</div>';
  const edit='<details'+(draft!==job.prompt?" open":"")+'><summary>Chỉnh prompt gốc</summary><div class="stack">'+
    field("Prompt ảnh",'<textarea id="image-prompt" aria-label="Prompt ảnh" rows="4" maxlength="24000">'+h(draft)+'</textarea>')+
    '<div class="actions">'+button("Lưu prompt","save-image-prompt","small")+'</div></div></details>'+
    '<p class="muted" id="image-prompt-notice" hidden>Lưu prompt để dùng nội dung vừa sửa.</p>';
  const external=field("Prompt chi tiết",'<textarea id="image-detailed-prompt" aria-label="Prompt chi tiết" rows="8" readonly>'+
    h(job.detailedPrompt)+'</textarea>')+
    '<div class="actions">'+button("Sao chép prompt","copy-image-prompt","small")+
    button("Tải prompt + mẫu","bundle","small",job.id,locked)+
    '<a class="button small" href="https://gemini.google.com/app" target="_blank" rel="noopener">Mở Gemini</a></div>'+
    '<form class="stack" data-form="image-upload" data-image-id="'+h(job.id)+'" data-image-revision="'+h(job.imageRevision)+'">'+
    field("Ảnh trả về",'<input name="file" type="file" aria-label="Ảnh trả về" accept=".png,.jpg,.jpeg,.webp" required'+(locked?" disabled":"")+'>')+
    field("Nguồn ảnh",'<select name="origin">'+option("gemini-apps","Gemini","gemini-apps")+option("nhap-tep","AI hoặc nguồn khác","")+'</select>')+
    '<div class="actions"><button type="submit" class="button small"'+(locked?" disabled":"")+'>Nhập ảnh</button></div></form>';
  const creator=data.imageSettings?.settings?.imageProvider==="vast"?"Vast.ai":"AI";
  const internal='<div class="actions">'+button((job.image?"Tạo lại bằng ":"Tạo ảnh bằng ")+creator,"generate-image","primary",job.id,locked)+'</div>'+
    collapsible("Xem prompt đầy đủ",'<p class="prose">'+h(job.detailedPrompt)+'</p>');
  const choice=backgrounds?field("Cụm cảnh",'<select id="scene-group-choice">'+data.sceneGroups.map(item=>
    option(item.id,item.location+" · "+item.shots[0]+(item.variant?" · "+item.variant:""),group?.id)).join("")+'</select>'):
    field(label,'<select id="image-choice" aria-label="'+h(label)+'" data-image-kind="'+h(kind)+'">'+
      jobs.map(item=>option(item.id,(samples?"":item.id+" · ")+item.title+(item.extraReference?" · Mẫu bổ sung":""),job.id)).join("")+'</select>');
  const flags=jobs.filter(item=>item.status==="Chờ duyệt" && item.quality?.issues.length);
  const openSet=data.steps["2"].some(row=>row.action==="approve-sets");
  const continuity=group&&!backgrounds?'<div class="media-title"><strong>'+h(group.location+(group.variant?" · "+group.variant:""))+
    '</strong>'+(openSet?button("Mở bối cảnh","open-scene-group","small",group.id):"")+'</div>'+
    sceneComparison(data,group,job)+collapsible("Chi tiết cần giữ và thay đổi",
      '<h3>Chi tiết cần giữ</h3><p class="prose">'+h(job.keep)+'</p><h3>Thay đổi ở khung này</h3><p class="prose">'+h(job.change)+'</p>'):"";
  const execution=job.execSync?collapsible("Chỉ dẫn thực thi tiếng Anh",
    '<p class="muted">'+h({pending:"Đồng bộ khi chạy",synced:"Đã đồng bộ",override:"Đã khóa bản chỉnh tay"}[job.execSync])+'</p>'+
    (job.execEn?'<p class="prose">'+h([job.execEn.camera,job.execEn.pose_action,job.execEn.expression,job.execEn.lighting_mood]
      .filter(Boolean).join("\n"))+'</p>':"")+
    '<div class="actions">'+button("Chỉnh chỉ dẫn EN","edit-image-exec","small",job.id)+'</div>'):"";
  const canApprove=["Chờ duyệt","Đã duyệt"].includes(job.status);
  const replacingSample=samples && job.status!=="Đã duyệt" &&
    data.chapterReferences.some(ref=>ref.character_id===job.character_id);
  return '<section class="stack image-workbench" id="image-workbench">'+
    '<div class="media-title"><strong>'+count+'/'+total+(samples?" mẫu nhân vật":backgrounds?" bối cảnh":" khung")+
    '</strong>'+imageStatus(job)+'</div>'+
    '<div class="actions">'+button("Chạy tất cả","image-run-all","small primary",kind,true)+
    button("Duyệt tất cả","image-approve-all","small",kind,true)+
    (samples?button("Hồ sơ tạo hình","design-library","small"):
      backgrounds?button("Vật mốc mặt bằng","background-landmarks","small",job.id):
        job.group?button("Storyboard và khung nguồn","shot-brief","small",job.id):"")+
    (flags.length?button("Khung cần xem ("+flags.length+")","next-flagged-image","small",kind):"")+'</div>'+
    '<p class="muted" id="image-batch-note" hidden></p>'+
    '<div class="stack" id="image-job-progress" aria-live="polite"></div>'+
    choice+(job.render_route?'<p class="muted">'+h({NEW_2512:"Qwen 2512 · Tạo mới",
      EDIT_2511:"Edit-2511 · Ảnh tham chiếu",MASK_INPAINT:"Edit-2511 · Sửa vùng"}[job.render_route.mode])+
      (job.render_route.deferredCharacter?" · Có kiểm định nhận diện riêng":"")+'</p>':"")+
    (backgrounds&&group?sceneSetup(data,ui,group,job):continuity)+
    (addSample?'<div class="actions">'+addSample+'</div>':"")+
    (job.extraReference?'<p class="muted">Mẫu bổ sung. Duyệt ảnh để lưu vào hồ sơ bộ truyện.</p>':"")+
    (replacingSample?callout("Chương vẫn dùng mẫu đã duyệt. Duyệt mẫu mới sẽ mở lại các khung có nhân vật này.","info"):"")+
    gallery+(locked?callout(lockMessage[job.status]):"")+
    (job.status==="Cần tạo lại"?callout("Chỉ dẫn hoặc ảnh tham chiếu đã đổi. Ảnh đang xem thuộc bản trước."): "")+
    preview+qualityPanel(data,ui,job)+execution+(job.image&&canApprove&&!creation?'<div class="actions">'+
    button("Duyệt ảnh","approve-image","small primary",job.id,job.status==="Đã duyệt")+'</div>':"")+
    (references?collapsible("Ảnh tham chiếu ("+job.referenceImages.length+")",'<div class="image-grid">'+references+'</div>'):"")+modes+edit+
    (mode==="codex"?internal:external)+'</section>';
}

function artOverview(data) {
  const partial=batchOverview(data,"art");
  const research=data.designCast?.length?'<div class="actions">'+button("Hồ sơ tạo hình","design-library","small")+
    button("Tra cứu vai còn thiếu","research-design","small")+'</div>':"";
  if (!data.images.length) return research+(partial||empty("Chưa có công việc hình ảnh","Chạy bước này để chuẩn bị mẫu và prompt cho từng khung."));
  const targets=data.steps["2"];
  const samples=targets.find(row=>row.action==="approve-characters");
  const backgrounds=targets.find(row=>row.action==="approve-sets");
  const frames=targets.find(row=>row.action==="gemini");
  const newSamples=data.images.filter(job=>job.kind==="reference").length;
  const shots=data.images.filter(job=>job.kind==="shot").length;
  return research+partial+'<p>'+h(newSamples+" việc mẫu nhân vật · "+data.sceneGroups.length+" cụm cảnh · "+shots+" khung truyện")+'</p><div class="actions">'+
    (samples?button("Mở mẫu nhân vật","node","small",samples.id):"")+
    (backgrounds?button("Mở bối cảnh","node","small",backgrounds.id):"")+
    (frames?button("Mở khung truyện","node","small",frames.id):"")+'</div>';
}

function voiceStudio(boot,data,ui) {
  const voice = ui.voice || data.voices.default || boot.voices[0]?.id || "";
  const roles = [...new Set(data.lines.map(line=>line.speaker))];
  const line = data.lines.find(item=>item.id===ui.line) || data.lines.find(item=>!item.audio) || data.lines[0];
  if (line) ui.line=line.id;
  ui.voice=voice;
  const finished=data.lines.filter(item=>item.audio).length;
  return '<form class="stack" data-form="audition">'+
    field("Giọng nghe thử",'<select name="voice" id="voice-choice">'+boot.voices.map(item=>option(item.id,item.name,voice)).join("")+'</select>')+
    field("Câu nghe thử",'<textarea name="text" rows="2" maxlength="550" required>'+h(ui.sample ?? boot.auditionText)+'</textarea>')+
    '<div class="actions"><button class="button small primary"'+(!boot.voices.length?" disabled":"")+'>Nghe thử giọng</button>'+
    button("Gán giọng mặc định","assign-voice","small")+'</div><div id="sample-player"></div></form>'+
    (roles.length ? '<div class="field-row">'+field("Vai",'<select id="speaker-choice">'+roles.map(role=>option(role,role,ui.speaker)).join("")+'</select>')+
      '<div class="actions">'+button("Gán cho vai","assign-role","small")+'</div></div>' : "")+
    '<div id="audition-progress"></div><div class="divider"></div><div class="media-title"><strong>'+finished+'/'+data.lines.length+' lượt có âm thanh</strong>'+
    button("Tải bộ lời Vbee","bundle","small","vbee",!line)+'</div>'+
    (line ? field("Lượt lời",'<select id="line-choice">'+data.lines.map(item=>option(item.id,item.id+" · "+item.speaker+(item.audio?" ✓":""),line.id)).join("")+'</select>')+
      '<p class="prose">'+h(line.text)+'</p>'+
      (line.audio ? '<audio controls class="audio-player" preload="none" src="'+h(line.audio)+'"></audio>' : "")+
      '<form class="stack" data-form="audio-upload">'+field("Nhập âm thanh",'<input name="file" type="file" accept=".wav,.mp3,.m4a,.ogg" required>')+
      '<div class="actions"><label class="inline-check"><input type="checkbox" name="vbee"> HN-Ngọc Huyền · Vbee</label><button class="button small">Nhập lượt lời</button></div></form>'
      : '<p class="muted">Duyệt kịch bản trước khi tạo hoặc nhập lượt lời.</p>');
}

function projectStudio(data, node) {
  if (node.action === "project") {
    const gallery=data.backgrounds.filter(entry=>entry.style===data.story.style);
    return '<p class="prose">'+h(data.story.style||"Chưa có mô tả phong cách cho bộ.")+'</p><div class="image-grid">'+
      data.references.map(ref=>imageTile(ref.image,ref.name+" · v"+ref.version)).join("")+'</div>'+
      '<h3>Thư viện bối cảnh</h3>'+(gallery.length?'<div class="image-grid">'+gallery.map(set=>
        imageTile(set.image,[set.location,set.variant,"v"+set.version].filter(Boolean).join(" · "))).join("")+'</div>':
        '<p class="muted">Ảnh chuẩn đã duyệt ở Flow 2 sẽ xuất hiện tại đây.</p>');
  }
  if (node.action === "chapter") {
    const completed=data.steps["2"].filter(row=>row.status==="done").length;
    return '<p><strong>'+completed+'/'+data.steps["2"].length+'</strong> bước của chương đã hoàn tất.</p>'+
      button("Mở Flow 2","scope","primary","2");
  }
  if (!data.handoff) return empty("Chưa có bản bàn giao","Duyệt bản dựng của chương để lưu diễn biến và trạng thái nhân vật.");
  const blocks=[["Diễn biến","events"],["Chi tiết đã hé lộ","revealed"],["Tuyến còn mở","open_threads"]];
  return blocks.map(([title,key])=>collapsible(title,(data.handoff[key]||[]).map(row=>'<p class="prose">'+h(row.text)+'</p>').join(""))).join("")+
    collapsible("Trạng thái nhân vật",'<pre class="prose">'+h(JSON.stringify(data.handoff.states,null,2))+'</pre>');
}

export function stepStudio(boot,data,ui,node,repairs="",selectedIssue="") {
  switch (node.action) {
    case "project":case "chapter":case "handoff": return projectStudio(data,node);
    case "read":case "write":case "review":case "approve-script":return scriptStudio(data,node,repairs,selectedIssue);
    case "art":return artOverview(data);
    case "create-characters":return imageStudio(data,ui,"reference",true);
    case "create-sets":return imageStudio(data,ui,"background",true);
    case "create-shots":return imageStudio(data,ui,"shot",true);
    case "approve-characters":return imageStudio(data,ui,"reference");
    case "approve-sets":return imageStudio(data,ui,"background");
    case "gemini":return imageStudio(data,ui,"shot");
    case "voice":return voiceStudio(boot,data,ui);
    case "render":case "approve-video":return videoStudio(data,ui,node);
    case "manual":return '<p class="prose">'+h(node.description)+'</p>'+
      (node.prompt?'<p class="prose">'+h(node.prompt)+'</p>':"")+
      (node.status==="waiting" ? button("Xác nhận hoàn tất","confirm","primary",node.id):"");
    default:return node.record?.result ? '<p class="prose">'+h(node.record.result)+'</p>' :
      empty("Chưa có kết quả", "Lưu yêu cầu ở Cấu hình bước rồi bấm Chạy bước.");
  }
}

export function vastPricing(settings, defaults) {
  return Object.fromEntries(Object.entries(defaults).map(([key,value])=>[key,settings[key]??value]));
}

export function vastPriceKey(settings, defaults) {
  const values=vastPricing(settings,defaults);
  return [values.vastMinRate,values.vastRate,values.vastMinutes].map(Number).join("|");
}

function vastFields(settings, gpu) {
  const {models,defaults,quote}=gpu;
  const values=vastPricing(settings,defaults);
  const rows=quote?.offers||[];
  const saved=settings.vastModel+(settings.vastOffer?"|"+settings.vastOffer:"");
  const chosen=settings.vastModel?saved:"";
  const offered=rows.some(row=>row.model+"|"+row.id===chosen);
  const match=rows.find(row=>row.model+"|"+row.id===chosen)||(!chosen?rows[0]:null);
  const auto=rows[0]?"Đề xuất · "+rows[0].gpu+" · "+rows[0].label:"Đề xuất tự động khi chạy";
  const money=value=>Number(value).toLocaleString("vi-VN",{minimumFractionDigits:2,maximumFractionDigits:4});
  const batch=match?.batchMax||models.find(row=>row.id===settings.vastModel)?.batchMax||8;
  return '<fieldset class="gpu-options stack"><legend>Máy Vast.ai và model tạo ảnh</legend><div class="field-row">'+
    field("Giá tối thiểu (USD/giờ)",'<input type="number" name="vastMinRate" min="0" max="2" step="0.001" required value="'+h(values.vastMinRate)+'">')+
    field("Giá tối đa (USD/giờ)",'<input type="number" name="vastRate" min="0.01" max="2" step="0.001" required value="'+h(values.vastRate)+'">')+
    field("Phút tối đa mỗi lượt",'<input type="number" name="vastMinutes" min="5" max="60" required value="'+h(values.vastMinutes)+'">')+'</div>'+
    '<div class="actions">'+button("Tải máy và model","vast-load-offers","small", "",quote?.loading)+'</div>'+
    (quote?.error?callout(quote.error,"info"):quote?.loading?'<p role="status" class="muted">Đang lấy báo giá Vast.ai…</p>':
      quote?.offers?.length===0?callout("Chưa có máy phù hợp với tầm giá này.","info"):"")+
    field("Chọn máy và model",'<select name="vastChoice" aria-label="Chọn máy và model">'+option("",auto,chosen)+
      models.map(row=>option(row.id,"Máy tự chọn · "+row.label,chosen)).join("")+
      (settings.vastOffer&&!offered?option(chosen,"Máy đã lưu #"+settings.vastOffer+" · Tải để đối chiếu giá",chosen):"")+
      rows.map((row,index)=>option(row.model+"|"+row.id,
        (index===0?"Đề xuất · ":"")+row.gpu+" · "+row.vramGiB+" GiB · "+money(row.hourlyUsd)+" USD/giờ · "+row.label,
        chosen)).join("")+'</select>')+
    (match?'<p class="gpu-quote" role="status">'+h(match.gpu)+" · "+h(match.ramGiB)+" GiB RAM · "+h(match.diskGB)+
      " GB đĩa. Ước tính theo thời lượng đã nhập và một lượt tải model <strong>"+
      h(money(match.estimatedUsd))+" USD</strong>, trong đó tải model khoảng "+h(money(match.downloadUsd))+" USD.</p>":"")+
    field("Batch tối đa",'<input type="number" name="vastBatch" min="1" max="'+batch+'" required value="'+h(Math.min(Number(values.vastBatch),batch))+'">')+
    '<p class="muted">Studio kiểm tra lại giá khi bắt đầu. Các bước ảnh dùng chung một máy trong lượt thuê.</p></fieldset>';
}

export function projectImageForm(story, config, gpu) {
  const settings={...config.settings};
  const provider=settings.imageProvider||"vast";
  return '<form class="stack" data-form="project-images" data-story="'+h(story)+
    '" data-vast-range="'+h(vastPriceKey(settings,gpu.defaults))+'">'+
    field("Nhà cung cấp tạo ảnh",'<select name="imageProvider">'+option("vast","Vast.ai · ComfyUI",provider)+
      option("codex","ChatGPT · ImageGen",provider)+'</select>')+
    (config.needsReview?callout("Các bước cũ dùng giới hạn khác nhau. Lưu một cấu hình chung để chuyển sang flow mới.","info"):"")+
    (provider==="vast"?vastFields(settings,gpu):"")+
    '<div class="actions"><button class="button primary">Lưu cấu hình ảnh</button>'+
    button("Thuật ngữ và phát âm","series-language","small")+'</div></form>';
}

const loraStates={approved:"Đang dùng",draft:"Chưa duyệt",stale:"Mẫu nguồn đã đổi",missing:"Thiếu file"};

export function loraTask(job) {
  if (!job) return "";
  const message=job.message||job.logs?.at(-1)||"Đang chuẩn bị LoRA.";
  const stop=live(job)?button("Hủy tác vụ","cancel-lora-task","small danger",job.id,!!job.stopRequested):"";
  const units={"lora-training":"bước train","style-trial":"ảnh thử"};
  const progress=units[job.value?.type]&&live(job)?
    '<p>'+h(job.value.completed)+' / '+h(job.value.total)+' '+units[job.value.type]+'</p>'+
    '<progress aria-label="Tiến độ LoRA" value="'+h(job.value.completed)+'" max="'+h(job.value.total)+'"></progress>':"";
  return '<div class="media-title"><p>'+statusIcon(job.state)+' '+h(message)+'</p>'+stop+'</div>'+progress;
}

function loraTrainingForm(story, training, busy) {
  if (!training?.ready) return callout(training?.reason||"Cần tải lại Studio để mở chức năng train.","info")+
    button("Mở cấu hình ảnh","project-images","small");
  if (!training.characters.length) return callout("Để chạy cả chương từ đầu, bật Tự tạo và nạp LoRA khi thiếu trong Run all with AI. " +
    "Muốn train riêng, hãy duyệt mẫu nhân vật trước.","info");
  const choices=training.characters.map(row=>option(row.character_id,
    row.name+" · mẫu v"+row.version+" · "+row.examples+" ảnh đã duyệt",false)).join("");
  return '<form class="stack" data-form="lora-train" data-story="'+h(story)+'" data-max-upload="'+h(training.maxUpload)+
    '" data-max-image="'+h(training.maxImageBytes)+'" data-max-files="'+h(training.maximum)+'">'+
    field("Nhân vật",'<select name="character" required>'+option("","Chọn mẫu nhân vật","")+choices+'</select>')+
    field("Ảnh riêng của nhân vật để bổ sung",'<input type="file" name="photos" accept="image/png,image/jpeg,image/webp" multiple>')+
    '<p class="muted">Studio lấy các khung một nhân vật đã duyệt đúng phiên bản mẫu và gộp với ảnh bạn chọn. Cần '+
    h(training.minimum)+'–'+h(training.maximum)+' ảnh khác nhau. Chọn nhiều góc và biểu cảm, mỗi ảnh chỉ có một nhân vật.</p>'+
    '<div class="field-row">'+field("Số bước train",'<input type="number" name="steps" value="300" min="50" max="1500" required>')+
    field("Giới hạn thuê (phút)",'<input name="minutes" type="number" value="90" min="20" max="180" required>')+'</div>'+
    '<label class="inline-check"><input type="checkbox" name="autoEnable" value="1"> Bật tự động sau khi lưu đúng phiên bản mẫu</label>'+
    '<p class="muted">Studio tự chọn một GPU 48 GB trở lên trong cấu hình giá của dự án, tối đa '+h(training.rate)+
    ' USD/giờ. Tính từ lúc thuê, gồm thời gian cài đặt. Tải model nền khoảng 58 GB có thể tính phí lưu lượng.</p>'+
    '<div class="actions"><button type="submit" class="button primary"'+(busy?' disabled':'')+'>Thuê máy và train LoRA</button></div></form>';
}

function styleLoraPanel(story, data) {
  const labels={NEW_2512:"2512 · Tạo mới",EDIT_2511:"Edit-2511 · Đa tham chiếu",MASK_INPAINT:"Edit-2511 · Sửa vùng"};
  const prompts={NEW_2512:"A lone monk beside a stone lantern in an ancient courtyard, wide view, dusk light.",
    EDIT_2511:"Compose a new panel with the approved character in this courtyard, preserving landmarks and light direction.",
    MASK_INPAINT:"Refine the selected region while preserving the existing colors, lighting, and surrounding details."};
  const busy=live(data.job);
  const cards=data.items.filter(row=>row.scopedStyle).map(row=>
    '<article class="design-card stack"><h3>'+h(row.name)+'</h3><p class="muted">'+
    h(row.model+(row.trigger?" · "+row.trigger:"")+(row.license?" · "+row.license:""))+'</p>'+
    Object.entries(data.styleModes).map(([mode,[checkpoint,checksum,strengths]])=>{
      const trial=row.styleTrials?.[mode];
      const approval=row.verifiedCheckpoints?.[checkpoint]?.[mode];
      const valid=approval?.checkpointSha256===checksum && !["stale","missing"].includes(row.status);
      const requiresShot=mode!=="NEW_2512", mask=mode==="MASK_INPAINT";
      const buttons=trial?.samples.map(sample=>
        '<div class="stack"><a href="'+h(sample.image)+'" target="_blank" rel="noopener"><img class="recall-thumb" loading="lazy" src="'+
        h(sample.image)+'" alt="Ảnh thử mức '+h(sample.strength.toFixed(2))+'"></a>'+
        button(sample.strength===0?"Dùng ảnh đối chứng 0.0":"Duyệt "+sample.strength.toFixed(2),
          "style-lora-approve","small",[row.id,mode,trial.id,sample.strength].join("|"),
          busy||row.status==="stale"||row.status==="missing")+'</div>').join("")||"";
      return '<details'+(trial?" open":"")+'><summary>'+h(labels[mode])+(valid?" · Đang dùng "+h(approval.strength):"")+
        '</summary><div class="stack style-trial"><form class="stack" data-form="style-lora-trial" data-story="'+h(story)+
        '" data-id="'+h(row.id)+'" data-mode="'+h(mode)+'">'+
        (requiresShot?field("Khung mẫu đã duyệt trong chương đang mở",'<select name="shot" required>'+
          option("","Chọn khung","")+(data.styleShots||[]).map(s=>
            option(s.id+"|"+s.revision,s.id+" · "+s.title,"")).join("")+'</select>'):"")+
        (mask?field("Vùng sửa, bốn tọa độ 0–1000",'<input name="box" value="350,300,650,700" required>'):"")+
        field("Prompt tiếng Anh",'<textarea name="prompt" maxlength="3000" rows="2" required>'+h(prompts[mode])+'</textarea>')+
        field("Seed",'<input name="seed" type="number" min="0" max="4503599627370495" step="1" value="42" required>')+
        '<p class="muted">So sánh '+h(strengths.map(value=>value.toFixed(2)).join(" · "))+
        ' trong một phiên thuê. Mức 0.0 tắt adapter.</p><button class="button small"'+
        (busy||requiresShot&&!data.styleShots?.length||row.status==="missing"||row.status==="stale"?" disabled":"")+
        '>Thuê máy và thử ảnh</button></form>'+
        (buttons?'<p class="muted">Seed '+h(trial.seed)+'</p><div class="image-grid">'+buttons+'</div>':"")+
        (valid?button("Tắt cho chế độ này","style-lora-approve","small",row.id+"|"+mode+"||off",busy):"")+
        '</div></details>';
    }).join("")+'</article>').join("");
  const shared=(data.sharedStyles||[]).filter(row=>row.story!==story);
  return '<div class="stack"><p class="muted">Duyệt ảnh thử theo từng chế độ. Để dùng trong chương, chọn '+
    '<strong>Qwen 2512 tạo mới + Edit-2511 FP8</strong> trong Cấu hình ảnh.</p>'+
    button("Cấu hình ảnh","project-images","small")+
    '<form class="stack design-card" data-form="style-lora-import" data-story="'+h(story)+'" data-max-bytes="'+data.maxBytes+'">'+
    field("Tệp Style LoRA",'<input name="file" type="file" accept=".safetensors" required>')+
    '<div class="field-row">'+field("Tên",'<input name="name" maxlength="120" placeholder="Theo tên tệp">')+
    field("Model nền đã train",'<select name="baseModel">'+option("qwen-image-2512","Qwen-Image-2512","qwen-image-2512")+
      option("qwen-image-edit-2511","Qwen-Image-Edit-2511","")+option("qwen-image-20b-base","Qwen-Image 20B gốc","")+'</select>')+'</div>'+
    '<div class="field-row">'+field("Từ khóa kích hoạt",'<input name="trigger" maxlength="120">')+
    field("Giấy phép",'<input name="license" maxlength="160">')+'</div>'+
    '<label class="inline-check"><input name="shared" type="checkbox" value="1"> Cho bộ truyện khác dùng lại tệp</label>'+
    '<button class="button primary">Nhập Style LoRA</button></form>'+
    (shared.length?'<form class="stack design-card" data-form="style-lora-attach" data-story="'+h(story)+'">'+
      field("Style LoRA đã chia sẻ",'<select name="asset">'+shared.map(row=>option(row.story+"|"+row.id,row.name+" · "+row.story,""))
        .join("")+'</select>')+'<button class="button small">Gắn vào bộ truyện</button></form>':"")+
    cards+'</div>';
}

export function loraLibrary(story, data, mode) {
  const remote=mode==="vast";
  const rows=data.items.filter(row=>!row.scopedStyle).map(row=>{
    const person=data.characters.find(item=>item.character_id===row.character);
    const assignment=row.kind==="style"?"Phong cách của bộ":(person?.name||row.character)+" · mẫu v"+row.sampleVersion;
    return '<article class="design-card stack"><div class="media-title"><strong>'+h(row.name)+'</strong>'+
      '<small>'+h(row.status==="draft"&&row.pendingActivation?"Chờ lượt dựng nạp vào ComfyUI":loraStates[row.status])+'</small></div>'+
      '<p class="muted">'+h(assignment)+" · "+h(row.strength)+" · "+h((row.bytes/(1024**2)).toFixed(1))+" MiB"+
      (row.trigger?' · <code>'+h(row.trigger)+'</code>':"")+'</p>'+
      (row.training?'<p class="muted">Studio train · '+h(row.training.images)+' ảnh · '+h(row.training.steps)+' bước</p>':"")+
      '<details><summary>Tên file trên host</summary><p class="prose"><code>'+h(row.sha256)+'.safetensors</code></p></details>'+
      '<div class="actions">'+(row.approved?button("Tắt LoRA","lora-disable","small",row.id):
        button("Duyệt và bật","lora-enable","small",row.id,row.status!=="draft"))+'</div></article>';
  }).join("");
  return '<div class="stack" data-lora-library="'+h(story)+'" data-lora-mode="'+h(mode)+'">'+
    '<p>'+h(data.model)+' · <span class="muted">Lưu trên máy Studio</span></p>'+
    '<details><summary>Thư mục trên host</summary><p class="prose"><code>'+h(data.folder)+'</code></p></details>'+
    '<div id="lora-task" aria-live="polite">'+loraTask(data.job)+'</div>'+
    '<div class="tabs" aria-label="Nguồn LoRA">'+
    [["style","Phong cách tranh"],["train","Tự train nhân vật"],["file","Nhập file"],["vast","Thu từ Vast.ai"]].map(([key,label])=>
      '<button type="button" class="tab'+(key===mode?" selected":"")+'" data-action="lora-mode" data-value="'+key+
      '" aria-pressed="'+(key===mode)+'">'+h(label)+'</button>').join("")+'</div>'+
    (mode==="style"?styleLoraPanel(story,data):mode==="train"?loraTrainingForm(story,data.training,live(data.job)):
    '<form class="stack" data-form="lora-'+mode+'" data-story="'+h(story)+'" data-max-bytes="'+data.maxBytes+'">'+
    (remote?'<div class="field-row">'+
      field("ID máy train Vast.ai",'<input name="instance" type="number" min="1" max="999999999999" step="1" required>')+
      field("Phút chờ file",'<input name="minutes" type="number" min="1" max="120" value="45" required>')+'</div>'+
      field("Đường dẫn file trên máy train",'<input name="path" type="text" maxlength="600" placeholder="/workspace/output/final.safetensors" required>')+
      '<p class="muted">Studio nhận file khi trainer ghi dấu <code>.ready</code> có SHA-256 cùng thư mục.</p>':
      field("File LoRA đã train",'<input type="file" name="file" accept=".safetensors" required>'))+
    '<div class="field-row">'+field("Gắn cho",'<select name="asset" required>'+option("","Chọn đối tượng","")+
      option("style","Phong cách của bộ",false)+data.characters.map(row=>option("character:"+row.character_id,
        row.name+" · mẫu v"+row.version,false)).join("")+'</select>')+
    field("Tên phiên bản",'<input name="name" maxlength="120" placeholder="Mặc định theo tên file">')+'</div>'+
    '<div class="field-row">'+field("Từ khóa kích hoạt",'<input name="trigger" maxlength="120">')+
    field("Cường độ",'<input name="strength" type="number" min="0.05" max="2" step="0.01" value="0.85" required>')+'</div>'+
    (!remote&&data.enableAfterUpload?'<label class="inline-check"><input type="checkbox" name="enable" value="1"> Bật sau khi kiểm file</label>':"")+
    '<div class="actions"><button type="submit" class="button primary"'+(remote&&live(data.job)?" disabled":"")+'>'+
    (remote?"Chờ và tự tải về":"Lưu trên host")+'</button></div></form>')+
    (mode==="style"?"":rows||'<p class="muted">Chưa có LoRA trong thư viện dự án.</p>')+'</div>';
}

export function stepForm(data, models, geminiModels, node, scope, editing, suggestion, gpu, geminiAccount) {
  const art = node.action === "art";
  const creation=imageCreation.includes(node.action);
  const inspection=imageApproval.includes(node.action);
  const projectImages=!!data.imageSettings?.settings?.imageProvider;
  const imageAI=inspection||creation;
  const canUseAI = ["read","write","review","ai","approve-script"].includes(node.action) || imageAI || art;
  const list = data.flows[scope].nodes;
  const settings = node.settings || {};
  const read = node.action === "read";
  const gemini = read && settings.provider === "gemini";
  const vast = imageAI && (data.imageSettings?.settings?.imageProvider||settings.imageProvider) === "vast";
  const description=field("Tên bước",'<input id="config-title" type="text" name="title" maxlength="120" required value="'+h(node.title)+'">')+
    field("Ghi chú hiển thị",'<input id="config-note" type="text" name="note" maxlength="1000" value="'+h(node.note)+'">')+
    field(canUseAI?"Mô tả công việc (dùng khi chạy)":"Mô tả công việc",'<textarea id="config-description" name="description" rows="2" maxlength="3000">'+h(node.description)+'</textarea>')+
    field(art?"Chỉ dẫn tạo hình":"Prompt của bước",'<textarea id="config-prompt" name="prompt" rows="4" maxlength="18000">'+h(node.prompt)+'</textarea>');
  const executionFirst=!editing && (read || imageAI);
  return '<form class="stack" data-form="step-config" data-vast-range="'+h(vastPriceKey(settings,gpu.defaults))+'">'+
    (executionFirst?"":description)+
    (art ? field("Cách chuẩn bị prompt",'<select name="artMode">'+option("","Tự động dùng Codex khi đã kết nối",settings.artMode||"")+
      option("local","Từ kịch bản trên máy",settings.artMode)+
      option("codex","Codex soạn prompt",settings.artMode)+'</select>')+
      field("Nguồn tạo hình",'<select name="researchMode">'+option("","Theo cách chuẩn bị đã chọn",settings.researchMode||"")+
        option("web","Tra cứu web các vai còn thiếu",settings.researchMode)+
        option("saved","Dùng hồ sơ đã lưu",settings.researchMode)+'</select>') : "")+
    (read ? field("Nhà cung cấp đọc hiểu",'<select name="provider">'+
      option("codex","ChatGPT · Codex",settings.provider||"codex")+
      option("gemini","Gemini · Antigravity",settings.provider)+'</select>'):"")+
    (imageAI && !projectImages ? field("Nhà cung cấp tạo ảnh",'<select name="imageProvider">'+
      option("codex","ChatGPT · ImageGen",settings.imageProvider||"codex")+
      option("vast","Vast.ai · ComfyUI",settings.imageProvider)+'</select>'):
      imageAI && creation ? '<div class="actions">'+button("Mở cấu hình ảnh của dự án","project-images","small")+'</div>':"")+
    (gemini ? field("Model Gemini",'<select id="step-gemini-model" name="geminiModel">'+
      option("","Đề xuất theo tài khoản",settings.geminiModel||"")+
      (settings.geminiModel&&!geminiModels.some(model=>model.id===settings.geminiModel)?
        option(settings.geminiModel,settings.geminiModel+" · Chưa có trong danh sách",settings.geminiModel):"")+
      geminiModels.map(model=>option(model.id,model.name,settings.geminiModel)).join("")+'</select>')+
      (geminiAccount.state!=="connected"?button("Kết nối Gemini","gemini-account","small"):"") :
      canUseAI && !vast ? modelFields(models,settings,"step",data.defaults) : "")+
    (vast&&!projectImages?vastFields(settings,gpu):"")+
    (inspection?collapsible("Model ChatGPT kiểm định ảnh",modelFields(models,{model:settings.auditModel,effort:settings.auditEffort},
      "audit",vast?data.defaults:{...data.defaults,...settings})):"")+
    (read&&!gemini?field("Số đoạn đọc cùng lúc",'<select name="readWorkers">'+
      option("","Mặc định theo kết nối",settings.readWorkers||"")+option("1","1 · Tuần tự",settings.readWorkers)+
      option("2","2 · Song song",settings.readWorkers)+'</select>'):"")+
    (suggestion?'<div class="suggestion-line"><span class="suggest-tag">Suggest</span><div><strong>'+h(suggestion.label)+
      '</strong><p class="muted">'+h(suggestion.reason)+'</p></div>'+
      (canUseAI&&suggestion.model?button("Điền đề xuất","suggest-model","small"):"")+'</div>':"")+
    (node.action==="voice" ? field("Cách lấy giọng",'<select name="voiceMode">'+option("local","Tạo trên máy",settings.voiceMode||"local")+
      option("manual","Chờ nhập tệp (Vbee hoặc nguồn khác)",settings.voiceMode)+'</select>') : "")+
    (node.action==="render" ? field("Bố cục video",'<select name="comicLayout">'+option("comic","Trang truyện ghép khung",settings.comicLayout||"comic")+
      option("plain","Một khung mỗi cảnh",settings.comicLayout)+'</select>')+
      field("Nhãn thời điểm",'<select name="sceneLabels">'+option("hide","Ẩn nhãn trên hình",settings.sceneLabels||"hide")+
      option("show","Hiện nhãn trên hình",settings.sceneLabels)+'</select>')+
      field("Khổ video",'<select name="resolution">'+option("720p","HD · 1280 × 720",settings.resolution||"720p")+
      option("1080p","Full HD · 1920 × 1080",settings.resolution)+'</select>') : "")+
    (executionFirst?description:"")+
    (editing ? '<div class="stack"><p class="label">Chạy sau các bước</p>'+
      (list.filter(row=>row.id!==node.id).map(row=>'<label class="inline-check"><input type="checkbox" name="after" value="'+h(row.id)+'"'+
        (node.after.includes(row.id)?" checked":"")+'> '+h(row.title)+'</label>').join("")||'<p class="muted">Bước đầu tiên của flow.</p>')+'</div>' : "")+
    '<div class="actions"><button class="button primary">'+(editing?"Áp dụng vào bản nháp":"Lưu cấu hình bước")+'</button>'+
    (editing?"":button("Nạp cấu hình đã lưu","reset-config","small"))+'</div></form>';
}

export function usageHTML(job) {
  if (!job) return "";
  const accounting = job.usage || {};
  const total = accounting.totalTokens;
  const context = job.context?.used != null && job.context?.size ? Math.min(100,Math.round(100*job.context.used/job.context.size)) : null;
  const n = value => new Intl.NumberFormat("vi-VN").format(value);
  return '<div class="meter-line">'+
    (job.model ? '<strong>'+h(job.model)+'</strong>':'')+
    (total != null ? '<span><strong>'+n(total)+'</strong> token</span><span>'+n(accounting.inputTokens||0)+' vào · '+n(accounting.outputTokens||0)+' ra</span>'+
      (accounting.cachedInputTokens!=null?'<span>'+n(accounting.cachedInputTokens)+' đọc cache</span>':''):
      live(job) && job.model && !job.gpu ? '<span>Chờ số liệu sử dụng…</span>' : '')+
    (context!=null ? '<span>Ngữ cảnh khoảng '+context+'%</span>' : '')+'</div>'+gpuStats(job.gpu||job.lastGpu);
}

export function gpuStats(row) {
  if (!row) return "";
  const metrics=row.lastSample||{};
  const metric=(key,label,suffix,totalKey)=>metrics[key]==null?"":'<span>'+label+' '+
    h(Math.round(metrics[key]))+(metrics[totalKey]?' / '+h(Math.round(metrics[totalKey])):"")+suffix+'</span>';
  return '<div class="meter-line gpu-metrics">'+
    '<strong>'+h(row.gpu)+'</strong>'+
    (row.state==="reviewing"?'<span>ChatGPT đang kiểm ảnh</span>':'')+
    (row.instanceId?'<span>#'+h(row.instanceId)+'</span>':'')+
    (row.lastBatch?'<span>Batch '+h(row.lastBatch.batchSize)+'</span>':'')+
    metric("cpuPct","CPU","%")+metric("gpuPct","GPU","%")+
    metric("ramUsedMiB","RAM"," MiB","ramLimitMiB")+metric("vramUsedMiB","VRAM"," MiB","vramTotalMiB")+
    (row.estimatedRentalUsd!=null?'<span>~'+h(row.estimatedRentalUsd)+' USD tiền thuê</span>':'')+'</div>';
}

export function durationText(seconds) {
  if (seconds < 1) return "< 1 giây";
  const rounded = Math.floor(seconds);
  const minutes = Math.floor(rounded / 60);
  return (minutes ? minutes+" phút " : "")+(rounded % 60)+" giây";
}

export function stepLog(node, status, run) {
  const liveDuration=run?.started && !run.ended;
  const duration=run?.started?
    h(durationText(Math.max(0,(run.ended??Date.now()/1000)-run.started))):"—";
  const time=timestamp=>timestamp?localDate(timestamp,true):"—";
  return '<div class="step-status-header"><strong>Trạng thái hiện tại</strong>'+statusIcon(status)+'</div>'+
    (node.message && ["waiting","blocked"].includes(status)?callout(node.message,status==="blocked"?"info":""):"")+
    (run?'<div class="step-run-info"><div class="media-title"><h3>Lần chạy gần nhất</h3>'+statusIcon(run.state)+'</div>'+
      '<dl class="run-details">'+
      '<div><dt>Bắt đầu</dt><dd>'+h(time(run.started))+'</dd></div>'+
      '<div><dt>Kết thúc</dt><dd>'+h(time(run.ended))+'</dd></div>'+
      '<div><dt>Thời lượng</dt><dd'+(liveDuration?' data-step-clock="'+h(run.started)+'"':"")+'>'+duration+'</dd></div>'+
      '<div><dt>Model AI</dt><dd>'+h(run.models?.join(", ")||
        (run.modelConfigured?run.modelConfigured+" (cấu hình)":"—"))+'</dd></div>'+
      (run.effort?'<div><dt>Mức suy luận</dt><dd>'+h(effortNames[run.effort]||run.effort)+'</dd></div>':"")+'</dl>'+
      usageHTML(run)+(run.message?callout(run.message,run.state==="error"?"error":run.state==="waiting"?"":"info"):"")+
      (run.logs?.length?'<ol class="step-log step-timeline">'+run.logs.map(entry=>
        '<li><time>'+h(new Date(entry.time*1000).toLocaleTimeString("vi-VN"))+'</time><span>'+h(entry.text)+'</span></li>').join("")+'</ol>':"")+
      '</div>':'<p class="muted">Chưa có nhật ký thực thi cho bước này.</p>');
}
