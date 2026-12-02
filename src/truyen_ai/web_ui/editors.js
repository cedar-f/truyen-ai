import {h, option, button, field, empty, callout, statusIcon, manualApprovalButton} from "/panels.js";

function editorHeader(title, actions="") {
  return '<header class="panel-head editor-head"><h2>'+h(title)+'</h2>'+
    (actions?'<div class="actions">'+actions+'</div>':"")+'</header>';
}
function saveEditor(form, label, disabled) {
  return '<button type="submit" class="button primary small" form="'+h(form)+'" data-when-idle'+
    (disabled?" disabled":"")+'>'+h(label)+'</button>';
}

export function sourceEditor(data, draft, busy) {
  const revision=draft?.revision ?? data.sourceRevision;
  const source=draft?.value ?? data.source;
  const changed=revision!==data.sourceRevision;
  return editorHeader("Văn bản chương",saveEditor("source-editor","Lưu văn bản",busy||changed))+
    '<form class="studio-body chapter-editor" id="source-editor" data-form="source-edit" data-revision="'+h(revision)+'">'+
    (changed ? callout("Văn bản gốc đã đổi. Nạp bản hiện tại trước khi lưu.","error") : "")+
    '<div class="editor-controls"><label class="button small file-button" for="replace-source-file">Nhập tệp TXT</label>'+
    '<input type="file" class="visually-hidden" id="replace-source-file" accept=".txt,text/plain">'+
    '<span class="muted" id="source-length">'+source.length.toLocaleString("vi-VN")+' ký tự</span></div>'+
    field("Nội dung chương",'<textarea name="source" id="chapter-source" rows="16" maxlength="2000000" required>'+h(source)+'</textarea>')+
    '<p class="muted">Khi thay nguồn, chương quay về bước Đọc hiểu. Bản nguồn trước và các video đã xuất được giữ lại.</p>'+
    '<div class="actions editor-actions">'+
    button("Nạp bản đã lưu","reset-editor","small","source")+'</div></form>';
}

export function sceneRows(script) {
  if (!Array.isArray(script?.sections)) return [];
  return script.sections.flatMap((part,section)=>Array.isArray(part?.scenes) ? part.scenes.map(
    (scene,index)=>({id:section+"-"+index,scene,section,index,group:part.segment_id}),
  ) : []);
}

function scriptField(title, key, value, options={}) {
  const extras=(options.line===undefined?"":" data-line=\""+options.line+"\"")+
    (options.cast===undefined?"":" data-cast=\""+options.cast+"\"")+
    ' aria-label="'+h(title)+'" data-script-key="'+h(key)+'"'+(options.required?" required":"");
  let input;
  if (options.choices) {
    input='<select'+extras+'>'+options.choices.map(([tag,name])=>option(tag,name,value??"")).join("")+'</select>';
  } else if (options.rows) {
    input='<textarea rows="'+options.rows+'"'+extras+'>'+h(value)+'</textarea>';
  } else if (options.number) {
    input='<input type="number" min="0" max="3000" step="1" value="'+h(value)+'"'+extras+'>';
  } else {
    input='<input type="text" value="'+h(value)+'"'+extras+'>';
  }
  return field(title,input);
}

function sceneFields(boot,scene,showCast=false) {
  const prefix=showCast?"repair-":"";
  return scriptField("Tiêu đề cảnh","title",scene.title,{required:true})+
      scriptField("Mô tả khung hình","shot",scene.shot,{rows:3,required:true})+
      '<details data-preview-part="'+prefix+'scene-timeline"><summary>Bối cảnh và mốc kể</summary><div class="stack">'+
      scriptField("Địa điểm","location",scene.location)+
      scriptField("Mốc thời gian","timeline",scene.timeline,{required:true})+
      scriptField("Lớp kể","narrative_mode",scene.narrative_mode,{choices:[["","Theo kịch bản"],...Object.entries(boot.narrativeModes)]})+
      '</div></details>'+(showCast?castFields(scene):"")+'<div class="editor-lines">'+scene.lines.map((line,index)=>
        '<section class="script-line"><div class="editor-controls"><h3>Lượt '+(index+1)+'</h3>'+
        button("Xóa lượt",prefix+"delete-line","small danger",index,scene.lines.length<=1)+'</div>'+
        '<div class="field-row">'+scriptField("Người nói","speaker",line.speaker,{line:index,required:true})+
        scriptField("Loại lời","kind",line.kind,{line:index,choices:[["","Mặc định"],...Object.entries(boot.lineKinds)]})+
        '</div>'+scriptField("Lời đọc","text",line.text,{line:index,rows:3,required:true})+
        '<details data-preview-part="'+prefix+'scene-line-'+index+'"><summary>Người nghe, biểu cảm và khoảng nghỉ</summary><div class="stack">'+
        scriptField("Người nghe","listener",line.listener,{line:index})+
        '<div class="field-row">'+scriptField("Biểu cảm","emotion",line.emotion,{line:index,choices:[["","Mặc định"],...Object.entries(boot.emotions)]})+
        scriptField("Khoảng nghỉ (ms)","pause_ms",line.pause_ms,{line:index,number:true})+
        '</div></div></details></section>').join("")+
        button("Thêm lượt lời",prefix+"add-line","small")+'</div>';
}

function castFields(scene) {
  const rows=scene.cast.map((person,index)=>
    '<section class="script-line"><div class="editor-controls"><h3>Nhân vật '+(index+1)+'</h3>'+
    button("Xóa nhân vật","repair-delete-cast","small danger",index)+'</div>'+
    scriptField("Tên nhân vật","name",person.name,{cast:index,required:true})+
    '<div class="field-row">'+scriptField("Ngoại trang","outfit",person.outfit,{cast:index})+
    scriptField("Đạo cụ","props",person.props,{cast:index})+'</div></section>').join("");
  return '<details class="repair-cast"><summary>Nhân vật trong khung · '+scene.cast.length+'</summary><div class="stack">'+rows+
    button("Thêm nhân vật","repair-add-cast","small")+'</div></details>';
}

export function repairRows(data,draft) {
  const source=data.scriptRepairs;
  const scenes=new Map((data.script?.sections||[]).map(part=>[part.segment_id,part.scenes]));
  return (source?.targets||[]).map(target=>{
    const original=scenes.get(target.section)?.[target.scene-1];
    const edit=draft.edits.get(target.id);
    const suggestion=source.suggestions[target.id];
    return {...target,original,edit,suggestion,note:source.notes?.[target.id],sceneValue:edit??suggestion?.revised??original,
      selected:draft.selected.get(target.id)??!!(edit||suggestion)};
  }).filter(row=>row.original);
}

export function repairEditor(boot,data,draft,busy) {
  const rows=repairRows(data,draft);
  if (!rows.length) return "";
  const pick=rows.find(row=>row.id===draft.scene)||rows[0];
  draft.scene=pick.id;
  const count=rows.filter(row=>row.selected).length;
  const choices=rows.map(row=>option(row.id,row.section+" · Cảnh "+row.scene+" · "+row.original.title,pick.id)).join("");
  const original=pick.original;
  const reviewNotes='<ul class="repair-issues">'+pick.issues.map(issue=>'<li>'+h(issue)+'</li>').join("")+'</ul>';
  const before='<details class="repair-before"><summary>Bản đang lưu</summary><div class="stack">'+
    '<p class="prose"><strong>Khung hình</strong> '+h(original.shot)+'</p>'+
    '<p class="prose"><strong>Nhân vật</strong> '+h(original.cast.map(person=>person.name).join(", ")||"Không có")+'</p>'+
    original.lines.map(line=>'<p class="prose"><strong>'+h(line.speaker)+'</strong> '+h(line.text)+'</p>').join("")+'</div></details>';
  const label=pick.edit?"Bản bạn đang sửa":pick.suggestion?"Bản sửa AI":"Bản đang lưu";
  const explanation=pick.suggestion?.reason||pick.note;
  return '<section class="repair-workbench" aria-labelledby="repair-heading"><h3 id="repair-heading">Bản sửa đề xuất</h3>'+
    '<div id="repair-progress" aria-live="polite"></div>'+
    '<form class="stack" data-form="script-repairs-apply" novalidate data-review-revision="'+h(data.reviewRevision)+'">'+
    field("Cảnh cần sửa",'<select id="repair-scene" aria-label="Cảnh cần sửa">'+choices+'</select>')+
    reviewNotes+before+'<div class="editor-controls repair-edit-header"><strong id="repair-edit-label">'+h(label)+'</strong>'+
    '<div class="actions">'+(pick.edit?button("Nạp bản đang lưu","repair-discard","small"):
      pick.suggestion?button("Bỏ bản AI","repair-discard","small"):"")+
    (pick.edit&&pick.suggestion?button("Lấy lại bản AI","repair-restore","small"):"")+'</div></div>'+
    (explanation&&!pick.edit?'<p class="muted" id="repair-reason">'+h(explanation)+'</p>':"")+
    '<div class="editor-controls repair-apply-controls"><label class="inline-check">'+
    '<input type="checkbox" id="repair-include"'+(pick.selected?" checked":"")+'> Chọn cảnh này để áp dụng</label>'+
    '<button type="submit" class="button primary" id="repair-apply"'+(busy||!count?" disabled":"")+'>Áp dụng'+(count?" ("+count+")":"")+'</button></div>'+
    sceneFields(boot,pick.sceneValue,true)+'</form></section>';
}

export function scriptEditor(boot, data, ui, savedDraft, busy, previewDraft) {
  const partial=data.batchPreviews?.write;
  const showing=!!partial && (ui.scriptVersion!=="saved" || !data.script);
  const draft=showing?previewDraft:savedDraft;
  const script=draft?.value ?? (showing?{sections:partial.sections}:data.script);
  const currentRevision=showing?partial.revision:data.scriptRevision;
  const revision=draft?.revision ?? currentRevision;
  const changed=revision!==currentRevision;
  const stop='<div id="script-run-controls"></div>';
  if (!script) {
    return editorHeader("Kịch bản chương")+
      '<div class="studio-body">'+stop+empty("Chưa có kịch bản","Các đoạn sẽ xuất hiện tại đây khi Biên kịch xử lý xong từng đoạn.")+'</div>';
  }
  const rows=sceneRows(script);
  const pick=rows.find(item=>item.id===ui.scene)||rows[0];
  const review=data.steps["2"].find(item=>item.action==="review");
  const approval=data.steps["2"].find(item=>item.action==="approve-script");
  const canApprove=data.reviewRevision && approval?.status==="waiting";
  const reviewPill='<span id="script-editor-status">'+
    (draft?statusIcon("ready","Chưa lưu"):showing?statusIcon("preview","Bản xem trước"):
      data.approved?statusIcon("done",data.manualApproval?"Duyệt thủ công":"Đã duyệt"):
      statusIcon("waiting",canApprove||data.canApproveManually?"Chờ duyệt":"Cần kiểm định"))+'</span>';
  const views='<div class="editor-controls"><div class="tabs editor-mode" aria-label="Chế độ sửa kịch bản">'+
    button("Theo cảnh","script-mode",ui.scriptMode!=="json"?"subtle small":"small","scene")+
    button("JSON","script-mode",ui.scriptMode==="json"?"subtle small":"small","json")+'</div>'+
    (rows.length?'<span class="muted">'+rows.length+' cảnh</span>':'')+'</div>';
  const switcher=partial&&data.script?'<div class="actions">'+
    button("Bản xem trước","script-version",showing?"small subtle":"small","preview")+
    button("Kịch bản đã lưu","script-version",showing?"small":"small subtle","saved")+'</div>':"";
  const info=showing?'<div class="batch-preview stack"><strong>'+
    h(partial.sections.length+"/"+partial.total+" đoạn · Bản xem trước")+'</strong><p class="muted">'+
    (busy?"Có thể đọc các đoạn đã xong. Dừng sau đoạn hiện tại nếu muốn sửa.":"Lưu phần chỉnh sửa rồi chọn Viết tiếp.")+
    '</p></div>':"";
  let fields, picker="";
  if (ui.scriptMode==="json") {
    const value=draft?.json ?? JSON.stringify(script,null,2);
    fields=field("JSON kịch bản",'<textarea id="script-json" aria-label="JSON kịch bản" class="editor script-json-text" rows="15" spellcheck="false" required>'+h(value)+'</textarea>');
  } else if (pick) {
    const scene=pick.scene;
    ui.scene=pick.id;
    picker=field("Cảnh",'<select id="script-scene">'+rows.map((row,i)=>option(row.id,
      (showing?row.group+" · ":"")+"Cảnh "+String(i+1).padStart(2,"0")+" · "+(row.scene?.title||row.group),pick.id)).join("")+'</select>');
    fields=sceneFields(boot,scene);
  } else {
    fields=callout("Chuyển sang JSON để kiểm tra cấu trúc kịch bản.","info");
  }
  const actions=showing?button("Nạp bản xem đã lưu","reset-editor","small","writing")+
    button("Viết tiếp","resume-writing","small primary","",busy):
    button("Nạp bản đã lưu","reset-editor","small","script")+
    (!draft&&canApprove?button("Mở Duyệt kịch bản","open-review","small","approve-script"):
      !draft&&review&&review.status!=="done"?button("Mở Kiểm định","open-review","small","review"):"")+
    (draft?"":manualApprovalButton(data));
  return editorHeader("Kịch bản chương",reviewPill+saveEditor("script-editor",showing?"Lưu đoạn đã sửa":"Lưu kịch bản",busy||changed))+
    '<form class="studio-body chapter-editor" id="script-editor" data-form="'+(showing?"script-preview-edit":"script-edit")+
    '" data-revision="'+h(revision)+'">'+switcher+stop+info+views+
    (changed ? callout("Có kịch bản mới hơn. Nạp bản hiện tại trước khi lưu.","error") : "")+
    picker+'<fieldset id="script-fields" class="stack"'+(busy?" disabled":"")+'>'+fields+'</fieldset>'+
    '<div class="actions editor-actions">'+actions+'</div></form>';
}
