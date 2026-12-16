import {h, option, button, field, empty, callout, statusIcon, manualApprovalButton, sceneLabel, impactLabel} from "/panels.js";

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
        '</div>'+scriptField("Lời và phụ đề","text",line.text,{line:index,rows:3,required:true})+
        '<details data-preview-part="'+prefix+'scene-line-'+index+'"><summary>Người nghe, biểu cảm và khoảng nghỉ</summary><div class="stack">'+
        scriptField("Người nghe","listener",line.listener,{line:index})+
        scriptField("Cách đọc riêng cho TTS","tts_text_vi",line.tts_text_vi,{line:index,rows:2})+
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
    const sceneValue=edit??suggestion?.revised??original;
    const changed=JSON.stringify(sceneValue)!==JSON.stringify(original);
    return {...target,original,edit,suggestion,sceneValue,changed,note:source.notes?.[target.id],
      locations:source.locations?.[target.id]||[], checked:source.checked?.[target.id]||[],
      issueNotes:source.issueNotes?.[target.id]||{}, selected:changed && (draft.selected.get(target.id)??false)};
  }).filter(row=>row.original);
}

export function repairIssueScenes(rows,issue) {
  const candidates=rows.filter(row=>row.section===issue.section);
  if (issue.scene>0) return candidates.filter(row=>row.scene===issue.scene);
  const mentioned=new Set();
  for (const [,references] of issue.message.matchAll(/\bcảnh\s+(\d{1,3}(?:(?:\s*[,–—-]\s*|\s+(?:đến|và|hoặc)\s+)(?:cảnh\s+)?\d{1,3})*)/giu)) {
    for (const number of references.match(/\d+/g)) mentioned.add(Number(number));
    for (const [,from,to] of references.matchAll(/(\d+)\s*(?:[–—-]|đến)\s*(\d+)/giu)) {
      for (const row of candidates) if (row.scene>=Number(from) && row.scene<=Number(to)) mentioned.add(row.scene);
    }
  }
  const scoped=candidates.filter(row=>mentioned.has(row.scene));
  return scoped.length?scoped:candidates;
}

const sceneFieldsForReview={title:"Tiêu đề cảnh",shot:"Mô tả khung hình",location:"Địa điểm",timeline:"Mốc thời gian",narrative_mode:"Lớp kể"};
const lineFieldsForReview={speaker:"Người nói",listener:"Người nghe",text:"Lời đọc",kind:"Loại lời",emotion:"Biểu cảm",pause_ms:"Khoảng nghỉ (ms)"};
const castFieldsForReview={name:"Tên nhân vật",outfit:"Ngoại trang",props:"Đạo cụ"};

function alignSceneRows(before,after,fields) {
  const n=before.length,m=after.length;
  if (!n || !m || n*m>40000) {
    return Array.from({length:Math.max(n,m)},(_,i)=>[i<n?i:-1,i<m?i:-1]);
  }
  const keys=Object.keys(fields);
  const values=rows=>rows.map(row=>keys.map(key=>row[key]??""));
  const left=values(before),right=values(after);
  const gap=12;
  const cost=Array.from({length:n+1},()=>new Uint32Array(m+1));
  const amend=Array.from({length:n},()=>new Uint8Array(m));
  for (let i=n;i>=0;i--) cost[i][m]=(n-i)*gap;
  for (let j=m;j>=0;j--) cost[n][j]=(m-j)*gap;
  // Preserve exact matches and pair nearby edits by the fields they still share.
  for (let i=n-1;i>=0;i--) for (let j=m-1;j>=0;j--) {
    let changed=0;
    for (let k=0;k<keys.length;k++) if (left[i][k]!==right[j][k]) changed++;
    amend[i][j]=changed?6+2*changed:0;
    cost[i][j]=Math.min(amend[i][j]+cost[i+1][j+1],gap+cost[i+1][j],gap+cost[i][j+1]);
  }
  const paired=[];
  let i=0,j=0;
  while (i<n || j<m) {
    if (i<n && j<m && cost[i][j]===amend[i][j]+cost[i+1][j+1]) paired.push([i++,j++]);
    else if (i<n && cost[i][j]===gap+cost[i+1][j]) paired.push([i++,-1]);
    else paired.push([-1,j++]);
  }
  return paired;
}

function comparisonFields(boot,before,after) {
  const values={narrative_mode:boot.narrativeModes,kind:boot.lineKinds,emotion:boot.emotions};
  const rows=[];
  const add=(fields,oldRow,newRow,prefix="",left="",right="",context="")=>{
    for (const [key,name] of Object.entries(fields)) {
      const from=oldRow?.[key]??"",to=newRow?.[key]??"";
      rows.push({label:prefix+name,oldKey:oldRow?left+key:"",key:newRow?right+key:"",raw:from,context:key==="text"?"":context,
        before:values[key]?.[from]??from,after:values[key]?.[to]??to,changed:from!==to});
    }
  };
  add(sceneFieldsForReview,before,after);
  for (const [group,label,fields] of [["lines","Lượt lời",lineFieldsForReview],["cast","Nhân vật",castFieldsForReview]]) {
    for (const [i,j] of alignSceneRows(before[group],after[group],fields)) {
      const original=before[group][i], revised=after[group][j];
      const excerpt=(original??revised)?.text??"";
      add(fields,original,revised,label+" "+String((j>=0?j:i)+1).padStart(2,"0")+" · ",
        group+"."+(i+1)+".",group+"."+(j+1)+".",excerpt.length>170?excerpt.slice(0,167)+"…":excerpt);
    }
  }
  return rows;
}

function comparisonMarkup(rows, editable=false) {
  return rows.map(row=>{
    const value=(text,tag)=>'<div class="repair-value"><small>'+(tag==="del"?"Trước khi sửa":"Sau khi sửa")+'</small>'+
      (text===""?'<span class="muted">—</span>':'<'+tag+'>'+h(text)+'</'+tag+'>')+'</div>';
    const label=editable && row.key?
      '<button type="button" class="repair-field-link" data-action="repair-go-to" data-value="'+h(row.key)+
      '" aria-label="Tới ô '+h(row.label)+'">'+h(row.label)+' <span aria-hidden="true">↘</span></button>':h(row.label);
    return '<div class="repair-change'+(row.focus?" focused":"")+'"><h4>'+label+
      (row.context?'<span class="repair-line-context">'+h(row.context)+'</span>':"")+'</h4><div class="repair-values">'+
      value(row.before,"del")+value(row.after,"ins")+'</div></div>';
  }).join("");
}

function issueFields(rows,pick,issue) {
  if (!issue) return [];
  const pinned=new Set(pick.locations.filter(item=>item.issue===issue.number).map(item=>item.field));
  if (issue.field) pinned.add(issue.field);
  if (pinned.size) return rows.filter(row=>pinned.has(row.oldKey));
  const normalize=value=>String(value).normalize("NFC").toLocaleLowerCase("vi").replace(/\s+/g," ").trim();
  const quote=issue.message.match(/^\s*(?:(?:ở\s+)?(?:cụm(?:\s+từ)?|câu|lời(?:\s+(?:đọc|thoại))?)\s+)?(?:“([^”]+)”|«([^»]+)»|"([^"]+)")/iu);
  const excerpt=quote?normalize(quote[1]??quote[2]??quote[3]).replace(/[…]+$|\.{3}$/u,"").trim():"";
  if (excerpt.length<5) return [];
  const matching=rows.filter(row=>row.oldKey.endsWith(".text") && normalize(row.raw).includes(excerpt));
  return matching.length===1?matching:[];
}

export function repairComparison(boot,pick,issue) {
  const rows=comparisonFields(boot,pick.original,pick.sceneValue);
  const anchors=issueFields(rows,pick,issue);
  const delta=rows.filter(row=>row.changed);
  const related=anchors.filter(row=>row.changed);
  const others=delta.filter(row=>!related.includes(row));
  const pending=issue?!pick.checked.includes(issue.number):pick.issues.some(item=>!pick.checked.includes(item.number));
  const notes=issue?pick.issueNotes[issue.number]:null;
  const otherMarkup=comparisonMarkup(others,true);
  let html=comparisonMarkup(related.map(row=>({...row,focus:true})),true);
  if (otherMarkup) {
    const unlinked=issue && !related.length;
    if (related.length || (unlinked && pending && !pick.edit)) {
      html+='<details data-preview-part="repair-more-'+h(pick.id)+'"><summary>Thay đổi khác trong cảnh · '+others.length+
        '</summary><div class="repair-diff">'+otherMarkup+'</div></details>';
    } else {
      html+=(unlinked?'<p class="muted">Các thay đổi trong cảnh</p>':"")+otherMarkup;
    }
  }
  if (!delta.length && !pending && !notes && !pick.note) {
    html='<p class="muted">'+(pick.edit?"Bản đang sửa chưa khác nội dung đã lưu.":"AI chưa đề xuất thay đổi nội dung của cảnh này.")+'</p>';
  }
  const fields=related.length?related:delta.length && !pending?[]:anchors;
  const preview=fields.length?fields.map(row=>'<div><b>'+h(row.label)+'</b><p>'+h(row.before||"—")+'</p>'+
    (row.context?'<p class="muted">'+h(row.context)+'</p>':"")+'</div>').join(""):
    '<div><b>'+h(pick.original.title)+'</b><p>'+h(pick.original.shot)+'</p></div>'+
    (issue?'<p class="muted">Xem trong phạm vi cảnh. Chưa có vị trí cụ thể cho mục này.</p>':"");
  return {html,preview,
    focused:new Map(fields.filter(row=>row.key).map(row=>[row.key,row.label])),
    changed:new Set(delta.map(row=>row.key))};
}

export function appliedRepairEditor(boot,comparisons,openId) {
  if (!comparisons.length) return "";
  const current=comparisons.find(row=>row.id===openId)||comparisons[0];
  return '<section class="repair-workbench" id="repair-applied" aria-labelledby="repair-applied-heading">'+
    '<h3 id="repair-applied-heading" tabindex="-1">Bản sửa đã áp dụng</h3>'+comparisons.map(row=>
      '<details data-preview-part="applied-'+h(row.id)+'"'+(row===current?' open':'')+'><summary>'+h(sceneLabel(row.section,row.scene)+" · "+row.after.title)+
      '</summary><div class="repair-diff">'+comparisonMarkup(comparisonFields(boot,row.before,row.after).filter(item=>item.changed))+
      '</div></details>').join("")+'</section>';
}

export function repairEditor(boot,data,draft,busy) {
  const rows=repairRows(data,draft);
  if (!rows.length) return "";
  const issue=draft.issue;
  const acrossScenes=issue?.scene===0;
  const candidates=acrossScenes?repairIssueScenes(rows,issue):rows;
  const pick=candidates.find(row=>row.id===draft.scene)||(!acrossScenes?
    (rows.find(row=>row.issues.some(item=>item.severity==="error"))||rows[0]):null);
  draft.scene=pick?.id||"";
  const choices=(acrossScenes?option("","Chọn cảnh để sửa",draft.scene):"")+candidates.map(row=>
    option(row.id,sceneLabel(row.section,row.scene)+" · "+row.original.title,draft.scene)).join("");
  const findings=(issue?[issue]:pick.issues).map(item=>
    '<li><b>'+h((item.severity==="error"?"Lỗi":"Góp ý")+" · "+impactLabel(item)+(item.scene===0?" · Toàn đoạn":""))+'</b> '+h(item.message)+'</li>');
  const reviewNotes='<ul class="repair-issues'+(issue?" selected":"")+'">'+findings.join("")+'</ul>';
  const heading=pick?sceneLabel(pick.section,pick.scene)+" · "+pick.original.title:sceneLabel(issue.section,0);
  const header='<section class="repair-workbench" aria-labelledby="repair-heading"><div class="editor-controls">'+
    '<h3 id="repair-heading" tabindex="-1">'+h(heading)+'</h3>'+button("Về danh sách","repair-back-to-issues","small")+'</div>';
  const picker=field("Cảnh cần sửa",'<select id="repair-scene" aria-label="Cảnh cần sửa">'+choices+'</select>');
  if (!pick) return header+picker+reviewNotes+'<p class="muted">Chọn một cảnh để xem nội dung và hướng dẫn sửa.</p></section>';
  const count=rows.filter(row=>row.selected).length;
  const pending=issue?!pick.checked.includes(issue.number):pick.issues.some(item=>!pick.checked.includes(item.number));
  const issueNote=issue && pick.issueNotes[issue.number];
  const label=pick.edit?"Bản bạn đang sửa":pick.suggestion?"Bản sửa AI":"Sửa cảnh";
  const explanation=issueNote?.reason||(!pending&&(pick.note||pick.suggestion?.reason))||"";
  const changedByAI=issueNote?issueNote.changed:!pick.note && !!pick.suggestion;
  const explanationLabel=issue && !issueNote && pick.checked.length>1?"Tóm tắt bản sửa của cảnh":
    changedByAI?"Gợi ý sửa":"Nhận xét của AI";
  const guidanceKey=pick.id+"@"+(issue?.id||"");
  const guidance='<details id="repair-guidance-panel" data-preview-part="repair-guide-'+h(guidanceKey+(pending?"-pending":"-checked"))+'"'+(pending?" open":"")+'>'+
    '<summary>'+(pending?"Hướng dẫn AI sửa":"Yêu cầu AI sửa lại")+'</summary><div class="repair-values repair-request">'+
    '<div class="repair-value"><small>Nội dung đang lưu</small><div id="repair-original-excerpt" class="stack"></div></div>'+
    '<div class="repair-value"><small>Gợi ý từ kiểm định</small>'+reviewNotes+
    field("Hướng dẫn bổ sung (tùy chọn)",'<textarea id="repair-guidance" data-key="'+h(guidanceKey)+
      '" rows="2" maxlength="4000" placeholder="Để trống để dùng nhận xét kiểm định.">'+h(draft.guidance.get(guidanceKey)||"")+'</textarea>')+
    button(pending?"AI sửa theo hướng dẫn":"AI sửa lại theo hướng dẫn","request-repair","small primary",pick.id,busy)+
    '</div></div></details>';
  return header+
    '<form class="stack" data-form="script-repairs-apply" novalidate data-review-revision="'+h(data.reviewRevision)+'">'+
    picker+(pending?"":reviewNotes)+'<div id="repair-progress" aria-live="polite"></div>'+
    (explanation?'<p class="repair-reason"><strong>'+explanationLabel+'</strong> '+h(explanation)+'</p>':"")+
    '<div id="repair-comparison" class="repair-diff"></div>'+
    guidance+
    '<div class="editor-controls repair-edit-header"><strong id="repair-edit-label">'+h(label)+'</strong>'+
    '<div class="actions">'+(pick.edit?button("Nạp bản đang lưu","repair-discard","small"):
      pick.suggestion?button("Bỏ bản AI","repair-discard","small"):"")+
    (pick.edit&&pick.suggestion?button("Lấy lại bản AI","repair-restore","small"):"")+'</div></div>'+
    '<div id="repair-focused-fields" class="stack"></div>'+
    '<div class="editor-controls repair-apply-controls"><button type="submit" name="apply" value="scene" class="button primary" id="repair-apply-scene"'+
    (busy||!pick.changed?" disabled":"")+'>Áp dụng cảnh này</button><label class="inline-check">'+
    '<input type="checkbox" id="repair-include"'+(pick.selected?" checked":"")+(pick.changed?"":" disabled")+'> Chọn cho áp dụng nhóm</label>'+
    '<button type="submit" name="apply" value="selected" class="button" id="repair-apply"'+(busy||!count?" disabled":"")+'>Áp dụng nhóm'+(count?" ("+count+")":"")+'</button></div>'+
    '<details id="repair-all-fields" data-preview-part="repair-fields-'+h(pick.id)+'"><summary>Toàn bộ cảnh</summary>'+
    '<div class="stack">'+sceneFields(boot,pick.sceneValue,true)+'</div></details></form></section>';
}

export function editorialDetails(notes) {
  if (!notes) return "";
  const {outline,after,reported,edits,holds}=notes;
  const labels={normalize:"Thống nhất",neutral:"Diễn đạt trung tính",reported:"Lời thuật",hold:"Chờ xác nhận"};
  const labelEdit={shot:"Hình",text:"Lời đọc",props:"Đạo cụ",drop_comment:"Bỏ lời bình"};
  const group=(id,title,items)=>items.length?
    '<details data-preview-part="editor-'+id+'"><summary>'+h(title)+' · '+items.length+'</summary>'+
    '<div class="editor-notes-list">'+items.map(item=>'<article>'+item+'</article>').join("")+'</div></details>':"";
  const mark=row=>'<strong>'+h(row.scene+" · Lời "+row.line)+'</strong> “'+h(row.quote)+'”<p>'+h(row.reason)+'</p>';
  return '<details class="editor-notes" data-preview-part="editorial"><summary>Dàn ý và biên tập · '+
    h(after.scenes+" cảnh · "+after.lines+" lượt lời · "+after.comments+" lời bình")+'</summary>'+
    '<p><strong>Mạch truyện</strong> '+h(outline.arc)+'</p><p>'+h(notes.summary)+'</p>'+
    '<p><strong>Khả năng minh họa</strong> '+h(notes.visual_review)+'</p>'+
    group("holds","Cần xác nhận",holds.map(mark))+
    group("plan","Dàn ý theo đoạn",outline.sections.map((part,i)=>
      '<strong>'+h(part.segment_id+" · "+after.by_section[i]+" cảnh")+'</strong> '+h(part.transition)+
      '<ol>'+part.beats.map(b=>'<li><b>'+h(b.purpose)+'</b><p>'+h(b.picture)+'</p><small>'+h(b.rhythm)+'</small></li>').join("")+'</ol>'))+
    group("roles","Giọng và xưng hô",outline.voices.map(v=>'<strong>'+h(v.name)+'</strong> '+h(v.aliases.join(", "))+'<p>'+h(v.voice)+'</p>'))+
    group("source","Đối chiếu nguồn",outline.decisions.map(d=>'<strong>'+h(d.segment_id+" · "+labels[d.handling])+'</strong>'+
      '<p>“'+h(d.quote)+'”</p><p>'+h(d.direction)+'</p><small>'+h(d.reason)+'</small>'))+
    group("reports","Lời thuật, phỏng đoán và mệnh lệnh",reported.map(mark))+
    group("cuts","Thay đổi biên tập",edits.map(d=>'<strong>'+h(d.scene+" · "+labelEdit[d.field]+(d.line?" "+d.line:""))+'</strong>'+
      '<p><del>'+h(d.before)+'</del></p>'+(d.after?'<p>'+h(d.after)+'</p>':"")+'<small>'+h(d.reason)+'</small>'))+
    (notes.skipped.length?'<p>'+h("Đã giữ nguyên "+notes.skipped.length+" đề xuất không khớp hoặc thuộc đoạn đã khóa.")+'</p>':"")+
    '</details>';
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
    picker=field("Cảnh",'<select id="script-scene">'+rows.map(row=>option(row.id,
      sceneLabel(row.group,row.index+1)+" · "+(row.scene?.title||row.group),pick.id)).join("")+'</select>');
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
    '" data-revision="'+h(revision)+'">'+switcher+stop+info+
    (showing||draft?"":editorialDetails(data.editorial))+views+
    (changed ? callout("Có kịch bản mới hơn. Nạp bản hiện tại trước khi lưu.","error") : "")+
    picker+'<fieldset id="script-fields" class="stack"'+(busy?" disabled":"")+'>'+fields+'</fieldset>'+
    '<div class="actions editor-actions">'+actions+'</div></form>';
}
