import {h, button, field, option, empty, callout} from "/panels.js";

export function designLibrary(data, job) {
  const cards=data.designCast.map(person=>{
    const profile=data.designProfiles[person.id];
    const draft=data.designDrafts?.[person.id];
    return '<article class="design-card stack"><div class="media-title"><h3>'+h(person.name)+'</h3>'+
      (profile?'<span class="muted">v'+profile.version+'</span>':'<span class="muted">Chưa có hồ sơ</span>')+'</div>'+
      (profile?'<dl class="design-facts">'+Object.entries(data.designFields).filter(([key])=>profile[key]).map(([key,label])=>
        '<div><dt>'+h(label)+'</dt><dd>'+h(profile[key])+'</dd></div>').join("")+'</dl>'+
        (profile.aliases?.length?'<p class="muted">Tên gọi · '+h(profile.aliases.join(", "))+'</p>':"")+
        '<ul class="design-sources">'+(profile.sources||[]).map(source=>'<li><a href="'+h(source.url)+'" target="_blank" rel="noopener noreferrer">'+
          h(source.title)+'</a><p class="muted">'+h(source.fact)+'</p></li>').join("")+'</ul>':"")+
      (draft?callout("Có bản nháp cần xác nhận nguồn.","info"):"")+
      '<div class="actions">'+button(draft?"Xác nhận nguồn":profile?"Sửa hồ sơ":"Tạo hồ sơ","edit-design-profile","small",person.id)+
      (profile?button("Ảnh so dáng và phụ kiện","design-boards","small",person.id):"")+'</div></article>';
  }).join("");
  const report=job?.message?callout(job.message,job.state==="error"?"error":"info"):"";
  return report+(cards?'<div class="stack">'+cards+'</div>':
    empty("Chưa có vai để thiết kế","Duyệt kịch bản để lấy danh sách nhân vật của chương."));
}

export function designProfileForm(data, id, contextKey) {
  const saved=data.designProfiles[id]||{};
  const profile=data.designDrafts?.[id]||saved;
  const sources=profile.sources || [];
  return '<form class="stack" data-form="design-profile" data-id="'+h(id)+'" data-version="'+(saved.version||0)+
    '" data-chapter-key="'+h(contextKey)+'">'+
    '<p class="muted">Lưu nhận diện và tên gọi của nhân vật, sau đó gắn ảnh phụ kiện vào hồ sơ.</p>'+
    Object.entries(data.designFields).map(([key,label])=>
    field(label,'<textarea name="'+h(key)+'" rows="2" maxlength="800">'+h(profile[key])+'</textarea>')).join("")+
    field("Bí danh đã xác nhận, mỗi dòng một tên",'<textarea name="aliases" rows="2" maxlength="2600">'+
      h((saved.aliases||[]).join("\n"))+'</textarea>')+
    '<details'+(sources.length?" open":"")+'><summary>Nguồn tham khảo (không bắt buộc)</summary>'+Array.from({length:Math.max(3,sources.length)},(_,index)=>{
      const source=sources[index]||{};
      return '<div class="design-card stack">'+field("Tên nguồn",'<input name="title" maxlength="180" value="'+h(source.title)+'">')+
        field("Đường dẫn",'<input name="url" type="url" maxlength="1800" value="'+h(source.url)+'">')+
        field("Dữ kiện dùng làm tham khảo",'<textarea name="fact" rows="2" maxlength="1200">'+h(source.fact)+'</textarea>')+'</div>';
    }).join("")+'</details><div class="actions"><button class="button primary">Lưu phiên bản</button></div></form>';
}

export function shotBriefForm(brief, contextKey, resume="") {
  const memory=brief.recall || {};
  const candidates=memory.options || [];
  const automatic=brief.automaticEquipment!==false;
  const detected=brief.detectedEquipment||[];
  const chosen=automatic?detected:(brief.selectedEquipment||[]);
  const checked = condition => condition ? " checked" : "";
  const selectSource=field("Khung gốc",
    '<select name="recallId">'+option("","Chọn nguồn",memory.selected)+candidates.map(row=>
      option(row.id,"Chương "+row.chapter+" · "+row.scene+" · "+row.title,memory.selected)).join("")+'</select>');
  return '<form class="stack" data-form="shot-brief" data-id="'+h(brief.scene)+'" data-revision="'+h(brief.revision)+
    '" data-chapter-key="'+h(contextKey)+'">'+
    field("Góc máy và hành động",'<textarea name="shot" rows="5" maxlength="6000" required>'+h(brief.shot)+'</textarea>')+
    field("Vai trò ô trong trang",'<select name="panel">'+[["regular","Ô thường"],["wide","Ô rộng"],["detail","Ô đặc tả"]].map(
      ([id,name])=>option(id,name,brief.panel)).join("")+'</select>')+
    '<fieldset class="design-card stack"><legend>Ảnh tham chiếu</legend>'+
    '<p class="muted">Ảnh nhân vật đã duyệt luôn được gắn theo vai trong khung.</p>'+
    '<label class="inline-check"><input name="useDesign" type="checkbox"'+checked(brief.useDesign)+'> Dùng thêm hồ sơ tạo hình và ảnh phụ kiện</label>'+
    '<label class="inline-check"><input name="autoEquipment" type="checkbox"'+checked(automatic)+(brief.useDesign?"":" disabled")+
      '> Tự nhận diện phụ kiện trong cảnh</label>'+
    (brief.equipment?.length?brief.equipment.map(person=>'<label class="inline-check"><input type="checkbox" name="equipment" value="'+h(person.id)+'"'+
      ' data-detected="'+(detected.includes(person.id)?"1":"0")+'"'+checked(chosen.includes(person.id))+
      (!brief.useDesign||automatic?" disabled":"")+'> '+h(person.label||"Ảnh phụ kiện")+' · '+h(person.name)+'</label>').join(""):
      '<p class="muted">Chưa có ảnh phụ kiện. Gắn ảnh trong Tài sản → Hồ sơ tạo hình.</p>')+
    '<p class="muted">Tắt tự nhận diện để chọn thủ công. Sau khi sửa mô tả, lưu storyboard để cập nhật danh sách ảnh.</p></fieldset>'+
    (brief.landmarks.length?'<fieldset class="design-card stack"><legend>Vật mốc thấy hoặc tương tác</legend>'+
      brief.landmarks.map(point=>'<label class="inline-check" title="'+h(point.position)+'"><input name="landmark" type="checkbox" value="'+
        h(point.id)+'"'+checked(brief.selectedLandmarks.includes(point.id))+'> '+h(point.label)+'</label>').join("")+'</fieldset>':"")+
    (candidates.length?'<section class="design-card stack"><h3>Tham chiếu hồi tưởng</h3>'+selectSource+
      field("Cách dùng",'<select name="recallMode">'+[["","Chờ xác nhận"],["reuse","Dùng lại ảnh đã duyệt"],["redraw","Vẽ góc mới từ ảnh gốc"],
        ["independent","Dựng cảnh độc lập"]].map(([id,label])=>option(id,label,memory.mode)).join("")+'</select>')+
      '<div class="image-grid">'+candidates.map(row=>'<a href="/media/'+row.file.split("/").map(encodeURIComponent).join("/")+
        '" target="_blank" rel="noopener"><img class="recall-thumb" src="/media/'+row.file.split("/").map(encodeURIComponent).join("/")+
        '" alt="'+h(row.title)+'"><small>Chương '+row.chapter+' · '+h(row.scene)+'</small></a>').join("")+'</div></section>':"")+
    '<div class="actions"><button class="button'+(resume?"":" primary")+'">Lưu storyboard</button>'+
    (resume?'<button class="button primary" data-resume="'+h(resume)+'">Lưu và tiếp tục tự động</button>':"")+'</div></form>'+
    '<form class="stack design-card" data-form="shot-layout" data-id="'+h(brief.scene)+'" data-revision="'+h(brief.revision)+
    '" data-chapter-key="'+h(contextKey)+'"><h3>Phác thảo bố cục</h3>'+
    (brief.layout?'<img class="recall-thumb" src="/media/'+h(brief.layout.split("/").map(encodeURIComponent).join("/"))+
      '" alt="Phác thảo bố cục hiện tại">':"")+
    field("Ảnh phác thảo hoặc sơ đồ tư thế",'<input name="file" type="file" accept=".png,.jpg,.jpeg,.webp" required>')+
    '<div class="actions"><button class="button small">Gắn phác thảo</button>'+
    (brief.layout?button("Gỡ phác thảo","shot-layout-remove","small"):"")+'</div></form>';
}

export function landmarksForm(job, contextKey) {
  const text=(job.landmarks||[]).map(row=>row.label+" | "+row.position).join("\n");
  return '<form class="stack" data-form="background-landmarks" data-id="'+h(job.id)+'" data-revision="'+h(job.imageRevision)+
    '" data-chapter-key="'+h(contextKey)+'">'+field("Vật mốc và vị trí trên mặt bằng",
      '<textarea name="landmarks" rows="7" maxlength="18000" placeholder="Cổng đá | Sát bậc phía tây">'+h(text)+'</textarea>')+
    '<p class="muted">Nhập mỗi vật mốc trên một dòng. Dùng ký tự | giữa tên và vị trí.</p>'+
    '<div class="actions"><button class="button primary">Lưu mặt bằng</button></div></form>';
}

export function designBoardsForm(profile, id, contextKey, editable={"scale":"Ảnh so tỷ lệ","equipment":"Ảnh mẫu đạo cụ"}) {
  const boards={...editable};
  if (profile.boards?.weapon && !boards.weapon) boards.weapon="Ảnh mẫu vũ khí";
  return '<div class="stack"><p class="muted">Chỉ gắn ảnh đã duyệt. Studio dùng ảnh này làm mẫu khi nhân vật hoặc phụ kiện xuất hiện trong khung.</p>'+
    Object.entries(boards).map(([board,label])=>{
    const path=profile.boards?.[board];
    const url=path?"/media/"+path.split("/").map(encodeURIComponent).join("/"):"";
    const preview=url?'<a href="'+h(url)+'" target="_blank" rel="noopener"><img class="recall-thumb" src="'+h(url)+'" alt="'+h(label)+'"></a>':"";
    if (!editable[board]) return '<section class="design-card stack"><h3>'+h(label)+'</h3>'+preview+'</section>';
    return '<form class="design-card stack" data-form="design-board" data-board="'+board+'" data-revision="'+profile.version+
      '" data-id="'+h(id)+'" data-chapter-key="'+h(contextKey)+'"><h3>'+h(label)+'</h3>'+preview+
      field("Ảnh đã duyệt",'<input name="file" type="file" accept=".png,.jpeg,.jpg,.webp" required>')+
      '<div class="actions"><button class="button primary">Gắn ảnh vào hồ sơ</button></div></form>';
  }).join("")+'</div>';
}
