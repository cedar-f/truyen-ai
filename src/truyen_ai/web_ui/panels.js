export const h = value => String(value ?? "").replace(/[&<>"']/g, char => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[char]);

export function anatomyNotes(quality) {
  if(!quality?.anatomy?.length) return "";
  const parts={head:"Đầu và mặt", neck:"Cổ và cột sống", shoulders:"Vai và ngực", left_arm:"Tay trái",
    right_arm:"Tay phải", hands:"Bàn tay và ngón", pelvis:"Hông và trọng tâm", left_leg:"Chân trái",
    right_leg:"Chân phải",feet:"Bàn chân",contact:"Điểm tiếp xúc"};
  const groups={error:"Cần sửa",uncertain:"Cần xem",hidden:"Khuất hoặc không áp dụng",ok:"Đạt"};
  return '<details class="stage-notes"><summary>Kiểm tra hình thể · '+quality.anatomy.length+' vai'+
    (quality.cropCount?' · '+h(quality.cropCount)+' vùng cắt':'')+(quality.secondOpinion?' · Đã đối chiếu độc lập':'')+'</summary>'+
    quality.anatomy.map(r=>'<p><b>'+h(r.name)+'</b> · '+h(r.evidence)+'</p>'+
      Object.entries(groups).map(([state,title])=>{
        const names=Object.keys(parts).filter(k=>r[k]===state).map(k=>parts[k]);
        return names.length?'<p class="'+(state==="error"?"image-issues":"muted")+'"><b>'+title+'</b> · '+names.join(", ")+'</p>':"";
      }).join("")).join("")+'</details>';
}

export function eventNotes(e) {
  if(!e) return "";
  const levels=["Cá nhân","Khu vực","Chiến trường","Sơn hà","Thiên địa","Vũ trụ"];
  const fields={quote:"Lời kể",meaning:"Ý nghĩa",anchor:"Mốc tỷ lệ",cause:"Cơ chế",response:"Phản ứng",
    trace:"Dấu vết",framing:"Gợi ý góc máy",avoid:"Tránh"};
  return '<details class="stage-notes"><summary>'+h(e.beat)+' · Quy mô '+h(e.scale)+'/6 · '+h(levels[e.scale-1])+' · '+h(e.type)+'</summary>'+
    Object.entries(fields).filter(([k])=>e[k]).map(([k,title])=>'<p><b>'+title+'</b> · '+h(e[k])+'</p>').join("")+'</details>';
}

const effortNames = {none:"Không", minimal:"Tối thiểu", low:"Thấp", medium:"Vừa", high:"Cao", xhigh:"Rất cao (xhigh)", max:"Tối đa", ultra:"Ultra"};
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
const artStatus = {"Đã duyệt":"done","Đạt · Chờ duyệt":"waiting","Cần xem":"waiting","Lỗi kiểm định":"error",
  "Chờ kiểm định":"ready","Cần tạo lại":"waiting","Chờ mẫu":"blocked","Chờ bối cảnh":"blocked",
  "Chờ chọn hồi tưởng":"waiting","Chờ khung trước":"waiting","Chờ vật mốc":"waiting","Chờ ảnh":"ready"};
export function imageReviewLabel(item) {
  if (item?.status!=="Chờ duyệt") return item?.status||"";
  if (item.quality?.error) return "Lỗi kiểm định";
  if (!item.quality?.checked) return "Chờ kiểm định";
  return item.quality.issues?.length?"Cần xem":"Đạt · Chờ duyệt";
}
export function manualImageButton(data,item) {
  if (!item?.image || item.directorLocked || item.status!=="Chờ duyệt") return "";
  return button(item.canSelectVersion?"Duyệt tay và khóa ảnh này":"Duyệt tay ảnh này",
    "manual-image","small primary",item.id,live(data.flowJob)||live(data.imageJob))+
    '<small class="muted">Bỏ qua kiểm định AI cho ảnh đang xem.</small>';
}
export function directorLock(data, item) {
  if (item?.kind!=="shot" || !item.image || (!item.directorLocked && item.status!=="Đã duyệt")) return "";
  const busy=live(data.flowJob)||live(data.imageJob);
  const hint=busy?"Tạm dừng và đợi lưu kết quả để đổi khóa.":
    item.directorLocked?(item.sealed_by==="viewer"?"Đã duyệt tay và khóa ảnh.":"Giữ nguyên ảnh này. Mở khóa để chỉnh sửa."):"Khóa để Director và các lượt tự động giữ nguyên ảnh.";
  return '<div class="actions">'+button(item.directorLocked?"Mở khóa khung":"Khóa khung","director-lock","small",item.id,busy)+
    '<small class="muted">'+h(hint)+'</small></div>';
}
export function imageStatus(item) {
  const label=imageReviewLabel(item);
  return '<span class="actions" role="status"><span aria-hidden="true">'+
    statusIcon(artStatus[label]||"waiting",label,true)+'</span>'+h(label)+'</span>';
}
export const imageLocked = item => ["Chờ mẫu","Chờ bối cảnh","Chờ chọn hồi tưởng","Chờ vật mốc","Chờ khung trước"].includes(item.status);
export const imageBatchApprovable = item => item.status==="Chờ duyệt" && !!item.quality?.checked && !item.quality.error && !item.quality.issues.length;
export const imageBatchLabels = {
  "image-run-all":"Tạo ảnh đang chờ",
  "image-audit-all":"Kiểm định ảnh đang chờ",
  "image-repair-all":"Áp dụng và tạo lại tất cả",
  "image-approve-all":"Duyệt ảnh đạt",
};
export const imageCreation = ["create-characters","create-sets","create-shots"];
export const imageApproval = ["approve-characters","approve-sets","gemini"];
export const option = (value, label, picked) => '<option value="'+h(value)+'"'+(String(value)===String(picked)?" selected":"")+'>'+h(label)+'</option>';
export const button = (label, action, extra = "", value = "", disabled = false) =>
  '<button type="button" class="button '+h(extra)+'" data-action="'+h(action)+'" data-value="'+h(value)+'"'+(disabled?" disabled":"")+'>'+h(label)+'</button>';

// A page is identified by its id, even when live updates insert another frame.
export function imagePager(ids, selected, action, label) {
  const index=ids.indexOf(selected);
  if (index<0) return "";
  return '<nav class="image-pager" aria-label="'+h(label)+'">'+
    button("← Trước",action,"pager-prev",ids[index-1],index===0)+
    '<span aria-live="polite">'+(index+1)+' / '+ids.length+'</span>'+
    button("Tiếp →",action,"primary pager-next",ids[index+1],index===ids.length-1)+'</nav>';
}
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
    option("", inherited.model ? "Theo dự án · "+(models.find(item=>item.id===inherited.model)?.name || inherited.model) : ["Mặc định theo kết nối", models.find(item=>item.default)?.name].filter(Boolean).join(" · "), picked.model) +
    (stale ? option(picked.model, picked.model+" · không khả dụng", picked.model) : "") +
    models.map(item => option(item.id, item.name, picked.model)).join("")+'</select>';
  const effortSelect = '<select id="'+id+'-effort">'+
    option("", inherited.effort && !picked.model ? "Theo dự án" : "Mặc định theo model", effort)+
    (effort && !model?.efforts.includes(effort) ? option(effort, effort+" · không khả dụng", effort) : "")+
    (model?.efforts || []).map(value => option(value, effortNames[value] ?? value, effort)).join("")+'</select>';
  return '<div class="field-row">'+field("Model AI",modelSelect)+field("Mức suy luận",effortSelect)+'</div>';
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
const imageTile = (url, label) => url ? '<figure class="image-tile"><a href="'+h(url)+'" target="_blank" rel="noopener"><img src="'+h(url)+'" alt="'+h(label)+'" loading="lazy"></a><figcaption>'+h(label)+'</figcaption></figure>' : "";
const referenceRoles={style:"Phong cách",character:"Mẫu nhân vật",background:"Bối cảnh",previous:"Khung trước cùng cảnh",base:"Bối cảnh gốc",
  event:"Khung hồi tưởng gốc",scale:"Ảnh so tỷ lệ",equipment:"Phụ kiện",weapon:"Đạo cụ",layout:"Phác thảo bố cục",continuity:"Mốc tư thế"};
export function compilerDetails(job) {
  const info=job?.compiler;
  if (!info) return "";
  const text=job.detailedPrompt, boundary=text.lastIndexOf("\n\nNEGATIVE PROMPT · ");
  const section=(name,content)=>'<details><summary>'+h(name)+'</summary><pre class="prose">'+h(content)+'</pre></details>';
  const state=info.fallback?"Giữ prompt gốc":info.manual?"Ưu tiên chỉnh tay":info.phase||"Theo storyboard";
  return '<details class="compiler-notes"'+(info.warnings.length?" open":"")+'><summary>Prompt Compiler · '+h(state)+'</summary>'+
    (info.prior?'<p class="muted">Đây là prompt cho lần tạo tiếp theo. Việc kiểm định ảnh hiện tại vẫn dùng định dạng cũ.</p>':"")+
    info.warnings.map(row=>'<p class="compiler-warning">'+h(row)+'</p>').join("")+
    info.notes.map(row=>'<p class="muted">'+h(row)+'</p>').join("")+
    (info.layers.length?'<p><strong>Lớp hiệu ứng được dùng</strong> · '+h(info.layers.join(", "))+'</p>':"")+
    section("Mô tả gốc",job.prompt)+
    (boundary<0?section("Prompt đầy đủ",text):section("Positive Prompt · Nội dung cần vẽ",text.slice(0,boundary))+
      section("Negative Prompt · Chi tiết cần tránh và yêu cầu xuất ảnh",text.slice(boundary+2)))+
    '<p class="muted">Studio gắn các mẫu theo danh sách ảnh tham chiếu. Chỉ dẫn riêng của bước tạo hoặc sửa ảnh sẽ được bổ sung khi chạy.</p></details>';
}
export function referenceList(job) {
  if (!job?.referenceImages?.length) return "";
  const images=job.referenceImages.map((ref,index)=>imageTile(ref.image,
    [index+1+". "+(referenceRoles[ref.role]||"Ảnh tham chiếu"),ref.name,ref.version?"v"+String(ref.version).slice(0,8):""].filter(Boolean).join(" · "))).join("");
  return '<details class="reference-list" open><summary>Ảnh tự gắn khi tạo · '+job.referenceImages.length+
    '</summary><div class="image-grid">'+images+'</div></details>';
}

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

function scriptHistory(data) {
  const rounds=data.scriptReviewMaxRounds||3;
  const history=data.scriptHistory||[];
  const labels={checked:"Đã kiểm định",applied:"Đã áp dụng bản sửa",rejected:"Đã loại bản sửa",
    stopped:"Dừng sửa tự động",edited:"Đã lưu chỉnh sửa"};
  const textValue=value=>value==null?"—":typeof value==="object"?JSON.stringify(value,null,2):String(value);
  const entries=history.map(row=>{
    const issues=row.issues;
    const errors=issues?.filter(item=>item.severity==="error")||[];
    const suggestions=issues?.filter(item=>item.severity!=="error")||[];
    const count=issues?" · "+errors.length+" lỗi · "+suggestions.length+" góp ý":"";
    const title=(row.round?"Vòng "+row.round+" · ":"")+(labels[row.outcome]||"Lịch sử")+count;
    const changes=row.changes.map(edit=>'<article class="script-history-edit"><strong>'+
      h(sceneLabel(edit.section,edit.scene)+" · "+edit.field)+'</strong>'+
      '<div class="repair-diff"><div><b>Trước</b><pre class="prose">'+h(textValue(edit.before))+'</pre></div>'+
      '<div><b>Sau</b><pre class="prose">'+h(textValue(edit.after))+'</pre></div></div></article>').join("");
    return '<details data-preview-part="script-history-'+h(row.id)+'"><summary>'+h(title)+'</summary><div class="stack">'+
      '<p class="muted">'+h(localDate(row.time,true))+(row.revision?' · Kịch bản <code>'+h(row.revision.slice(0,12))+'</code>':"")+'</p>'+
      (row.message?'<p>'+h(row.message)+'</p>':"")+
      (changes?'<h4>Thay đổi kịch bản</h4>'+changes:"")+
      (issues?.length?'<h4>Lỗi</h4>'+(errors.length?reviewIssueList(errors):'<p class="muted">0 lỗi</p>')+
        '<h4>Góp ý</h4>'+(suggestions.length?reviewIssueList(suggestions):'<p class="muted">0 góp ý</p>'):
        row.kind==="review"?'<p class="muted">'+(issues?"0 lỗi · 0 góp ý":"Bản ghi cũ chỉ có thông tin vòng và bản sửa.")+'</p>':"")+
      '</div></details>';
  }).join("");
  return '<section class="script-history stack" aria-labelledby="script-history-heading">'+
    '<h3 id="script-history-heading">Lịch sử sửa và kiểm định</h3>'+
    '<p class="muted">Chạy kịch bản tự động kiểm định tối đa '+h(rounds)+' vòng, gồm một vòng đầu và tối đa '+
    h(rounds-1)+' vòng xác minh bản sửa.</p>'+
    (entries||'<p class="muted">Các vòng kiểm định và bản sửa đã lưu sẽ xuất hiện ở đây.</p>')+'</section>';
}

function scriptStudio(data, node, repairs, selectedIssue) {
  const partial=batchOverview(data,node.action);
  if (node.action==="read") {
    return partial+field("Văn bản chương",'<pre class="prose">'+h(data.source)+'</pre>')+
      button("Sửa văn bản chương","panel","small","source")+
      (data.reading ? collapsible("Dữ kiện đã đọc",'<pre class="prose">'+h(JSON.stringify(data.reading.sections,null,2))+'</pre>') : "");
  }
  const history=["review","approve-script"].includes(node.action)?scriptHistory(data):"";
  if (!data.script) return (partial||empty("Chưa có kịch bản","Chạy Đọc hiểu rồi Biên kịch."))+history;
  const issues = reviewIssues(data);
  const errors = issues.filter(item=>item.severity==="error");
  const currentReport = !!data.reviewRevision;
  let body = "";
  if (node.skipped) body += callout("Đã bỏ qua kiểm định AI. Kịch bản đã được duyệt thủ công.","info");
  if (data.review.sections && (currentReport || !data.approved)) {
    body += '<div class="media-title"><strong>Kết quả kiểm định</strong><span class="muted">'+
      h(errors.length+" lỗi · "+(issues.length-errors.length)+" góp ý")+'</span>'+
      (history?'<a href="#script-history-heading">Xem lịch sử</a>':"")+'</div>';
    if (!currentReport) body += callout("Chạy lại Kiểm định để cập nhật báo cáo cho bản kịch bản hiện tại.");
    body += issues.length?reviewIssueList(issues,{
      repair:currentReport && !!data.scriptRepairs, linkScenes:currentReport, selected:selectedIssue,
    }):callout("Báo cáo không có lỗi hoặc góp ý.","info");
  }
  let approval = "";
  let repairActions = "";
  if (node.action==="approve-script") {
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
  return partial+body+history+'<div class="reading-list">'+data.script.sections.flatMap(part=>part.scenes.map((scene,index)=>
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
  if (!job.quality) return job.status==="Chờ duyệt"?'<div class="actions">'+
    button("Kiểm tra bằng ChatGPT","image-audit","small",job.id)+'</div>':"";
  const quality=job.quality;
  const current=["Chờ duyệt","Đã duyệt"].includes(job.status);
  const title=current && quality.issues.length?"Cần xem lại ảnh":"Kiểm tra hình ảnh";
  const size="Ảnh "+quality.size.join(" × ")+(job.kind==="reference"?" · mẫu tham chiếu":
    " · video "+quality.target.join(" × ")+" · tự căn khi dựng");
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
    inspectionStatus+'</div><p class="muted">'+h(size)+'</p>'+
    (quality.sizeNotice?callout(quality.sizeNotice,"info"):"")+issues+anatomyNotes(quality)+suggestions+notes+comparison+repairSource+
    (current && quality.error?'<p class="muted">'+h(quality.error)+'</p>':"")+correction+
    (current?'<div class="actions">'+button(quality.checked?"Kiểm tra lại bằng ChatGPT":"Kiểm tra bằng ChatGPT","image-audit","small",job.id)+
      button("Chỉ định vùng sửa","edit-image-mask","small",job.id)+
      (quality.canUpscale?button("Tăng kích thước ảnh","image-upscale","small",job.id):"")+'</div>':"")+'</section>';
}

export function chapterImageControls() {
  return '<section class="image-auto">'+
    '<div><p id="image-auto-description">Studio tự tạo, kiểm định, sửa tối đa 2 lần mỗi ảnh và <strong>tự duyệt ảnh đạt</strong>. '+
    'Khung phụ thuộc chờ khung trước được duyệt. Studio giữ nguyên giọng đọc và các ảnh còn hợp lệ.</p>'+
    '<label><input type="checkbox" id="image-auto-preview"> Dựng bản xem thử khi đã đủ ảnh và giọng đọc</label>'+
    '<p id="image-auto-note" hidden></p></div>'+
    '<button type="button" class="button primary" data-action="image-auto-all" disabled '+
    'aria-describedby="image-auto-description image-auto-note">Chạy tất cả ảnh chương</button></section>'+
    '<div class="stack" id="image-job-progress" aria-live="polite"></div>';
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
  const lockMessage={"Chờ mẫu":"Kiểm tra mẫu nhân vật và ảnh phụ kiện. Cần đủ ảnh đã duyệt trước khi dựng khung.",
    "Chờ bối cảnh":backgrounds?"Duyệt ảnh chuẩn gốc trước khi tạo biến thể này.":"Duyệt ảnh chuẩn bối cảnh để mở khung này.",
    "Chờ khung trước":"Duyệt khung liền trước trong cùng cảnh để tiếp tục.",
    "Chờ chọn hồi tưởng":"Mở storyboard để chọn khung gốc của hồi tưởng.",
    "Chờ vật mốc":"Mở storyboard để đối chiếu vật mốc với mặt bằng của cảnh."};
  const mode=ui.imageMode??"9router";
  const draft=ui.imagePrompts?.get(job.id)?.value??job.prompt;
  const origins={"9router-image":"ChatGPT · 9Router","nhap-tep":"Tệp nhập",
    "mau-ban-dau":"Mẫu bản đầu","khung-ban-dau":"Khung bản đầu","upscaled":"Ảnh đã tăng kích thước"};
  const preview=job.image?
    '<figure class="image-job-preview"><a href="'+h(job.image)+'" target="_blank" rel="noopener" aria-label="Mở ảnh kích thước gốc">'+
    '<img src="'+h(job.image)+'" alt="'+h(job.title)+'"></a><figcaption>'+
    h(origins[job.origin]||"Ảnh của cảnh")+
    '<span>Mở ảnh kích thước gốc</span></figcaption></figure>':"";
  const references=referenceList(job);
  const modes='<div class="tabs image-modes" aria-label="Cách tạo ảnh">'+
    [["9router","ChatGPT · 9Router"],["external","Nhập ảnh có sẵn"]].map(([key,label])=>
      '<button type="button" class="tab'+(mode===key?" selected":"")+'" data-action="image-mode" data-value="'+key+
      '" aria-pressed="'+(mode===key)+'">'+h(label)+'</button>').join("")+'</div>';
  const edit='<details'+(draft!==job.prompt?" open":"")+'><summary>Chỉnh prompt gốc</summary><div class="stack">'+
    field("Prompt ảnh",'<textarea id="image-prompt" aria-label="Prompt ảnh" rows="4" maxlength="24000">'+h(draft)+'</textarea>')+
    '<div class="actions">'+button("Lưu prompt","save-image-prompt","small")+'</div></div></details>'+
    '<p class="muted" id="image-prompt-notice" hidden>Lưu prompt để dùng nội dung vừa sửa.</p>';
  const external=field("Prompt chi tiết",'<textarea id="image-detailed-prompt" aria-label="Prompt chi tiết" rows="8" readonly>'+
    h(job.detailedPrompt)+'</textarea>')+
    '<div class="actions">'+button("Sao chép prompt","copy-image-prompt","small")+
    button("Tải prompt + mẫu","bundle","small",job.id,locked)+"</div>"+
    '<form class="stack" data-form="image-upload" data-image-id="'+h(job.id)+'" data-image-revision="'+h(job.imageRevision)+'">'+
    field("Ảnh trả về",'<input name="file" type="file" aria-label="Ảnh trả về" accept=".png,.jpg,.jpeg,.webp" required'+(locked?" disabled":"")+'>')+
    '<input type="hidden" name="origin" value="nhap-tep">'+
    '<div class="actions"><button type="submit" class="button small"'+(locked?" disabled":"")+'>Nhập ảnh</button></div></form>';
  const creator="ChatGPT";
  const internal='<div class="actions">'+button((job.image?"Tạo lại bằng ":"Tạo ảnh bằng ")+creator,"generate-image","primary",job.id,locked)+'</div>'+
    (compilerDetails(job)||collapsible("Xem prompt đầy đủ",'<p class="prose">'+h(job.detailedPrompt)+'</p>'));
  const sets=backgrounds?new Map(jobs.map(item=>[item.id,item])):null;
  const choice=field(label,'<select id="image-choice" aria-label="'+h(label)+'" data-image-kind="'+h(kind)+'">'+
    jobs.map(item=>option(item.id,[samples?item.title:item.id,imageReviewLabel(item),item.directorLocked?"Đã khóa":"",
      item.view?"Góc phụ":"",samples?"":item.title,item.extraReference?"Mẫu bổ sung":""].filter(Boolean).join(" · "),job.id)).join("")+'</select>');
  const groupChoice=backgrounds&&data.sceneGroups.length?field("Cụm cảnh",'<select id="scene-group-choice">'+
    (!group?'<option value="" disabled selected>Chọn cụm để xem nền chính</option>':"")+
    data.sceneGroups.map(item=>option(item.id,[item.shots[0],imageReviewLabel(sets.get(item.background)),item.location,
      item.variant].filter(Boolean).join(" · "),group?.id)).join("")+'</select>'):"";
  const flags=jobs.filter(item=>item.status==="Chờ duyệt" && !imageBatchApprovable(item));
  const openSet=data.steps["2"].some(row=>row.action==="approve-sets");
  const continuity=group&&!backgrounds?'<div class="media-title"><strong>'+h(group.location+(group.variant?" · "+group.variant:""))+
    '</strong>'+(openSet?button("Mở bối cảnh","open-scene-group","small",group.id):"")+'</div>'+
    sceneComparison(data,group,job)+collapsible("Chi tiết cần giữ và thay đổi",
      '<h3>Chi tiết cần giữ</h3><p class="prose">'+h(job.keep)+'</p><h3>Thay đổi ở khung này</h3><p class="prose">'+h(job.change)+'</p>'):"";
  const canApprove=["Chờ duyệt","Đã duyệt"].includes(job.status);
  const replacingSample=samples && job.status!=="Đã duyệt" &&
    data.chapterReferences.some(ref=>ref.character_id===job.character_id);
  return '<section class="stack image-workbench" id="image-workbench">'+
    '<div class="media-title"><strong>'+count+'/'+total+(samples?" mẫu nhân vật":backgrounds?" bối cảnh":" khung")+
    '</strong>'+imageStatus(job)+'</div>'+chapterImageControls()+
    '<div class="actions image-batches">'+Object.entries(imageBatchLabels).map(([action,label])=>
      button(label,action,"small",kind,true)).join("")+'</div>'+
    '<p class="muted" id="image-batch-note" hidden></p>'+
    '<div class="actions">'+
    (samples?button("Hồ sơ tạo hình","design-library","small"):
      backgrounds?button("Vật mốc mặt bằng","background-landmarks","small",job.id):
        job.group?button("Storyboard và khung nguồn","shot-brief","small",job.id):"")+
    (flags.length?button((samples?"Mẫu":backgrounds?"Bối cảnh":"Khung")+" cần xem ("+flags.length+")","next-flagged-image","small",kind):"")+'</div>'+
    choice+groupChoice+
    (backgrounds&&group?sceneSetup(data,ui,group,job):continuity)+
    (addSample?'<div class="actions">'+addSample+'</div>':"")+
    (job.extraReference?'<p class="muted">Mẫu bổ sung. Duyệt ảnh để lưu vào hồ sơ bộ truyện.</p>':"")+
    (replacingSample?callout("Chương vẫn dùng mẫu đã duyệt. Duyệt mẫu mới sẽ mở lại các khung có nhân vật này.","info"):"")+
    gallery+(locked?callout(lockMessage[job.status]):"")+
    (job.status==="Cần tạo lại"?callout("Chỉ dẫn hoặc ảnh tham chiếu đã đổi. Ảnh đang xem thuộc bản trước."): "")+
    '<div class="stack image-browse">'+imagePager(jobs.map(item=>item.id),job.id,"browse-image","Chuyển ảnh · "+label)+
    preview+directorLock(data,job)+qualityPanel(data,ui,job)+'</div>'+
    (job.image&&canApprove&&!creation?'<div class="actions">'+
    manualImageButton(data,job)+'</div>':"")+
    (creation && job.status==="Chờ duyệt"?'<div class="actions">'+
      button("Mở bước duyệt ảnh","flow3-step","small",[samples?"approve-characters":backgrounds?"approve-sets":"gemini",job.id].join("|"))+'</div>':"")+
    references+modes+edit+
    (mode==="9router"?internal:external)+'</section>';
}

function artOverview(data) {
  const partial=batchOverview(data,"art");
  const research=data.designCast?.length?'<div class="actions">'+button("Hồ sơ tạo hình","design-library","small")+
    button("Nhân vật và phụ kiện","flow3-tab","small","assets")+'</div>':"";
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
        '<p class="muted">Ảnh chuẩn đã duyệt ở Flow 3 sẽ xuất hiện tại đây.</p>');
  }
  if (node.action === "chapter") {
    const contentSteps=data.steps["2"].filter(row=>data.contentSteps?.includes(row.id)??["read","write","review","approve-script"].includes(row.action));
    const completed=contentSteps.filter(row=>row.status==="done").length;
    return '<p><strong>'+completed+'/'+contentSteps.length+'</strong> bước kịch bản của chương đã hoàn tất.</p>'+
      button("Mở Flow 2","scope","primary","2");
  }
  return chapterHandoff(data);
}

export function narrativeDetails(record) {
  const handoff=record.handoff;
  const blocks=[["Diễn biến","events"],["Chi tiết đã hé lộ","revealed"],["Tuyến còn mở","open_threads"]];
  const states=(handoff.states||[]).map(row=>'<li><strong>'+h(row.name)+'</strong> · '+h(
    [row.timeline,row.location,row.outfit,row.props].filter(Boolean).join(" · "))+'</li>').join("");
  return '<p class="muted">Phiên bản <code>'+h(record.revision.slice(0,12))+'</code>'+
    (record.approved_at?' · '+h(localDate(record.approved_at,true)):"")+'</p>'+
    blocks.map(([title,key])=>handoff[key]?.length?collapsible(title,
      handoff[key].map(row=>'<p class="prose">'+h(row.text)+(row.segment_id?' <small class="muted">· '+h(row.segment_id)+'</small>':"")+'</p>').join("")):"").join("")+
    (states?collapsible("Trạng thái nhân vật",'<ul>'+states+'</ul>'):"");
}

export function chapterHandoff(data, {sources=false}={}) {
  const content=data.narrativeHandoff;
  const render=data.renderHandoff;
  const dependencies=data.handoffSources||[];
  const dependencyRows=dependencies.map(row=>'<li><strong>Chương '+h(row.chapter)+'</strong> · <code>'+
    h(row.revision.slice(0,12))+'</code> · '+(row.stale?'Cần đối chiếu'+
      (row.current_revision?' · Bản hiện tại <code>'+h(row.current_revision.slice(0,12))+'</code>':' · Đang thiếu bản hiện hành'):'Đang dùng')+' '+
    button("Xem bản đã dùng","open-handoff-version","small",row.chapter+":"+row.revision)+'</li>').join("");
  return '<section class="chapter-handoff stack" aria-label="Bàn giao chương"><h3>Bàn giao chương</h3>'+
    '<p>'+statusIcon(content?"done":"waiting",content?"Nội dung đã bàn giao":"Chờ duyệt kịch bản",true)+
    (content?" Nội dung đã bàn giao":" Chờ duyệt kịch bản để bàn giao nội dung")+'</p>'+
    (content?narrativeDetails(content):"")+
    '<p>'+statusIcon(render?.current?"done":"waiting",render?.current?"Bản dựng đã bàn giao":"Chờ bản dựng",true)+
    (render?(render.current?" Bản dựng đã bàn giao":" Bản dựng của phiên bản trước"):" Chưa có bản dựng được duyệt")+'</p>'+
    (sources&&dependencies.length?'<section class="stack"><h4>Nguồn nối mạch đã dùng</h4>'+
      (dependencies.some(row=>row.stale)?callout("Bàn giao của chương nguồn đã thay đổi. Đối chiếu dữ kiện trước khi dùng lại bản này.","info"):"")+
      '<ul>'+dependencyRows+'</ul></section>':"")+'</section>';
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

export function stepForm(data, models, geminiModels, node, scope, editing, suggestion, geminiAccount) {
  const art = node.action === "art";
  const creation=imageCreation.includes(node.action);
  const inspection=imageApproval.includes(node.action);
  const imageAI=inspection||creation;
  const canUseAI = ["read","write","review","ai","approve-script"].includes(node.action) || imageAI || art;
  const list = data.flows[scope].nodes;
  const settings = node.settings || {};
  const read = node.action === "read";
  const gemini = read && settings.provider === "gemini";
  const description=field("Tên bước",'<input id="config-title" type="text" name="title" maxlength="120" required value="'+h(node.title)+'">')+
    field("Ghi chú hiển thị",'<input id="config-note" type="text" name="note" maxlength="1000" value="'+h(node.note)+'">')+
    field(canUseAI?"Mô tả công việc (dùng khi chạy)":"Mô tả công việc",'<textarea id="config-description" name="description" rows="2" maxlength="3000">'+h(node.description)+'</textarea>')+
    field(art?"Chỉ dẫn tạo hình":"Prompt của bước",'<textarea id="config-prompt" name="prompt" rows="4" maxlength="18000">'+h(node.prompt)+'</textarea>');
  const executionFirst=!editing && (read || imageAI);
  return '<form class="stack" data-form="step-config">'+
    (executionFirst?"":description)+
    (art ? field("Cách chuẩn bị prompt",'<select name="artMode">'+option("director","Studio v8.0 · Phân cảnh qua 9Router",settings.artMode||"director")+
      option("offline","Ngoại tuyến · Mỗi cảnh một khung",settings.artMode)+'</select><input type="hidden" name="researchMode" value="saved">')+
      (data.combatSettings&&!editing?'<div class="actions">'+button("Combat Director · Chương "+data.chapter.number,"combat-settings","small")+'</div>':"")+
      field("Mật độ cảnh hành động",'<select name="actionDensity">'+option("normal","Vừa phải · khoảng 2,5–3,5 giây mỗi ảnh",settings.actionDensity||"normal")+
      option("compact","Ít khung hơn",settings.actionDensity)+option("intense","Dày hơn ở cao trào",settings.actionDensity)+'</select>') : "")+
    (read ? field("Nhà cung cấp đọc hiểu",'<select name="provider">'+
      option("codex","ChatGPT",settings.provider||"codex")+
      option("gemini","Gemini · Antigravity",settings.provider)+'</select>'):"")+
    (imageAI?'<div class="actions">'+button("Kết nối ChatGPT qua 9Router","9router","small")+"</div>":"")+
    (gemini ? field("Model Gemini",'<select id="step-gemini-model" name="geminiModel">'+
      option("","Đề xuất theo tài khoản",settings.geminiModel||"")+
      (settings.geminiModel&&!geminiModels.some(model=>model.id===settings.geminiModel)?
        option(settings.geminiModel,settings.geminiModel+" · Chưa có trong danh sách",settings.geminiModel):"")+
      geminiModels.map(model=>option(model.id,model.name,settings.geminiModel)).join("")+'</select>')+
      (geminiAccount.state!=="connected"?button("Kết nối Gemini","gemini-account","small"):"") :
      canUseAI && !imageAI ? modelFields(models,settings,"step",data.defaults) : "")+
    (imageAI?collapsible(creation?"Model kiểm định sau khi tạo ảnh":"Model kiểm định lại qua 9Router",modelFields(models,{model:settings.auditModel,effort:settings.auditEffort},
      "audit",data.defaults)):"")+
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
      field("Chuyển động máy và ánh sáng",'<select name="motionEffects">'+option("auto","Theo nhịp hành động",settings.motionEffects||"auto")+
      option("off","Tắt hiệu ứng khi dựng",settings.motionEffects)+'</select>')+
      field("Nhãn thời điểm",'<select name="sceneLabels">'+option("hide","Ẩn nhãn trên hình",settings.sceneLabels||"hide")+
      option("show","Hiện nhãn trên hình",settings.sceneLabels)+'</select>')+
      field("Khổ video",'<select name="resolution">'+option("720p","HD · 1280 × 720",settings.resolution||"720p")+
      option("1080p","Full HD · 1920 × 1080",settings.resolution)+'</select>')+
      '<p class="muted">Studio yêu cầu khổ này cho bối cảnh và khung truyện mới. Nếu ChatGPT trả khổ khác, Studio giữ ảnh gốc và căn khi dựng.</p>' : "")+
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
      live(job) && job.model ? '<span>Chờ số liệu sử dụng…</span>' : '')+
    (context!=null ? '<span>Ngữ cảnh khoảng '+context+'%</span>' : '')+'</div>';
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
