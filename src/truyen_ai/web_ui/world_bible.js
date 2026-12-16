import {eventNotes, h, button, option, field, callout} from "/panels.js";

const names={character:"Nhân vật",relationship:"Quan hệ",event:"Sự kiện",location:"Địa điểm",rule:"Quy luật",
  ability:"Năng lực",script:"Lời đã duyệt",
  secret:"Bí mật",state:"Trạng thái",item:"Vật phẩm",design:"Tạo hình",original:"Sáng tác mới",
  adaptation:"Chuyển thể",retelling:"Phóng tác",prequel:"Tiền truyện",sequel:"Hậu truyện",parallel:"Vũ trụ song song",
  source:"Văn bản nguồn",approved:"Kịch bản đã duyệt",author:"Tác giả",explicit:"Đã nêu",reported:"Theo lời kể",
  suggestion:"Gợi ý",locked:"Đã khóa",none:"Không kế thừa",low:"Thấp",medium:"Vừa",high:"Cao",
  incremental:"Theo chương",hybrid:"Kết hợp",full:"Toàn bộ chương đã nhập",inferred:"Suy luận",story:"Trong truyện",
  present:"Có mặt",hidden:"Ẩn",offscreen:"Ngoài khung",lost:"Thất lạc",transferred:"Chuyển chủ",
  forbidden:"Không xuất hiện",unknown:"Chưa rõ",default:"Mặc định"};
const name=k=>h(names[k]||k);
const select=(key,values,chosen)=>'<select name="'+key+'">'+values.map(k=>option(k,names[k]||"Tất cả nhóm",chosen)).join("")+'</select>';

function facts(rows) {
  return rows.map(r=>'<article class="wb-row"><div class="wb-meta"><b>'+name(r.kind)+'</b> Ch. '+r.chapter+
    ' · '+h(r.source)+' · '+name(r.layer)+' · '+name(r.status)+'</div><h3>'+h(r.subject)+'</h3><p>'+h(r.detail)+'</p>'+
    '<small>'+h([r.period,r.known_by.length?"Người biết · "+r.known_by.join(", "):"",
    r.valid_until?"Đến chương "+r.valid_until:"",r.revealed_at!==r.chapter?"Hé lộ chương "+r.revealed_at:""].filter(Boolean).join(" · "))+
    '</small><details><summary>Nguồn và chỉnh sửa</summary><p>'+h(r.evidence||"Thiết lập do tác giả chốt.")+'</p>'+
    button("Ẩn khỏi bộ nhớ","wb-hide","small",r.id)+'</details></article>').join("");
}

function characters(data) {
  const cast=Object.values(data.catalog||{}).filter(row=>row.art);
  if (!cast.length) return "";
  const states={required:"Bắt buộc nếu thấy",default:"Mặc định",contextual:"Theo hoàn cảnh",
    offscreen:"Ngoài khung",occluded:"Bị che",removed:"Đã tháo",lost:"Đã mất",transferred:"Đã chuyển chủ",
    not_yet:"Chưa có",unknown:"Chưa xác định"};
  return '<details class="wb-wardrobe"><summary>Nhân vật · '+cast.length+' hình thái theo thời kỳ</summary>'+
    '<p class="muted">Hồ sơ đã qua bước duyệt thiết kế. Xem phần lọt hình và ảnh tham chiếu trong Storyboard. '+
    'Để khóa một chi tiết, dùng mục khóa dữ kiện với đúng tên và thời kỳ.</p>'+
    cast.map(({art:a,frames})=>{
      const groups=new Map();
      for (const [scene,look] of Object.entries(a.looks)) {
        const key=JSON.stringify(look);
        if (!groups.has(key)) groups.set(key,{look,scenes:[]});
        groups.get(key).scenes.push(scene);
      }
      return '<details class="wb-actor"><summary>'+h(a.name)+' · '+h(a.period)+' · '+frames.length+' khung</summary>'+
        '<p>'+h(a.body)+'</p>'+(a.face!==a.body?'<p>'+h(a.face)+'</p>':"")+
        (a.effects?'<p>Dấu hiệu thị giác · '+h(a.effects)+'</p>':"")+
        '<p class="muted">Duyệt thiết kế · '+h(a.review)+'</p>'+
        Array.from(groups.values(),({look,scenes})=>'<article class="wb-row"><b>'+h(look.role)+' · '+h(scenes.join(", "))+
          '</b><p>'+h(look.outfit)+'</p><p>'+h(look.reason)+'</p>'+
          (look.change?'<small>Đổi trang phục từ '+h(look.change)+'</small>':"")+
          '<ul>'+look.parts.map(p=>'<li><b>'+h(p.name)+'</b> · '+h(p.visual)+'<br><small>'+
            h([states[p.state],p.confidence,p.source==="book"?"Tư liệu nền":p.origin==="script"?p.source:""].filter(Boolean).join(" · "))+
            '</small></li>').join("")+'</ul>'+
          look.conflicts.map(text=>'<p class="muted">'+h(text)+'</p>').join("")+'</article>').join("")+'</details>';
    }).join("")+'</details>';
}

function wardrobe(data) {
  const groups=new Map(), changes=data.design.changes||[], catalog=Object.entries(data.catalog||{});
  if(!catalog.length) return "";
  for(const [id,info] of catalog) {
    if(!groups.has(info.name)) groups.set(info.name,[]);
    groups.get(info.name).push({id,...info});
  }
  const count=catalog.reduce((n,[,row])=>n+row.suggestions.length,0);
  const book=data.books.chapters && data.settings.mode!=="original" && data.settings.inheritance==="high" &&
    data.settings.policy!=="incremental";
  return '<details class="wb-wardrobe"><summary>Vật phẩm và phụ kiện · '+groups.size+' nhân vật và nhóm · '+
    changes.length+' mốc · '+count+' gợi ý từ EPUB</summary><p class="muted">Mốc ghi theo cảnh và thời kỳ. Số khung là số lần xuất hiện của vai. Gợi ý từ sách chưa xác nhận vật có mặt trong cảnh.</p>'+
    (book?button("Tra cứu tạo hình trong EPUB qua 9Router","wb-job","small","art"):"")+
    Array.from(groups,([actor,forms])=>{
      const events=changes.filter(c=>forms.some(f=>c.form===f.id));
      const items=[...new Set(events.map(c=>c.item))];
      return '<details class="wb-actor"><summary>'+h(actor)+' · '+(items.length?h(items.join(", ")):"Chưa ghi nhận mốc vật phẩm")+
        '</summary>'+forms.map(f=>{
          const props=(f.storyboard||[]).map(row=>'<p><small>'+h(row.frames.join(", "))+
            '</small><br>'+h(row.text)+'</p>').join("");
          const notes=f.suggestions.map(s=>'<li>'+h(s.phrase)+' <small>· EPUB '+
            (s.chapter?'chương '+h(s.chapter)+' · ':"")+'mục và đoạn '+h(s.source)+'</small></li>').join("");
          return '<article class="wb-row"><b>'+h(f.period)+'</b> · '+f.frames.length+' khung'+
            (f.costume?'<p>'+h(f.costume)+' <small>· Mẫu tạo hình</small></p>':"")+
            (f.accessory?'<p>'+h(f.accessory)+' <small>· '+name(f.confidence)+'</small></p>':"")+
            (props?'<details><summary>Đạo cụ trong storyboard · '+f.storyboard.length+' ghi chú</summary>'+props+'</details>':"")+
            events.filter(c=>c.form===f.id).map(c=>'<p><b>'+h(c.scene)+' · '+h(c.item)+' · '+name(c.status)+
              '</b><br>'+h(c.evidence)+'</p>').join("")+
            (notes?'<div class="wb-hints"><b>Gợi ý mỹ thuật từ sách</b><ul>'+notes+'</ul></div>':"")+
            (f.frames.length?'<small>'+h(f.frames.join(", "))+'</small>':"")+'</article>';
        }).join("")+'</details>';
    }).join("")+'</details>';
}

function abilities(data) {
  const rows=Object.values(data.abilities||{});
  return '<details class="wb-wardrobe"><summary>Năng lực nhân vật · '+rows.length+' hình thái</summary>'+
    '<p class="muted">Hồ sơ theo thời kỳ được lập khi phân cảnh. Để dùng một gợi ý, tác giả cần khóa dữ kiện thuộc nhóm Năng lực với đúng tên nhân vật.</p>'+
    rows.map(r=>'<article class="wb-row"><h3>'+h(r.name)+' · Cấp tối đa '+h(r.ceiling)+'</h3><small>'+h(r.period)+'</small>'+
      '<p>'+h([r.style,r.palette,r.signature].join(" · "))+'</p><p>'+h([r.state,r.limits].join(" · "))+'</p>'+
      r.skills.map(s=>'<p><b>'+h(s.name)+'</b> · '+name(s.status)+' · '+h(s.effect)+
        '<br><small>'+h([s.chapter?"Ch. "+s.chapter:"",s.origin,s.quote].filter(Boolean).join(" · "))+'</small></p>').join("")+'</article>').join("")+'</details>';
}

function spacePlan(site) {
  if(!site.spaces?.length) return "";
  const labels={use:"Công năng",owner:"Chủ nhân",rank:"Địa vị",scale:"Quy mô",entrance:"Lối vào",
    axis:"Trục chính",focus:"Tâm kiến trúc",sides:"Hai cánh",levels:"Cao độ",motif:"Dấu ấn",
    condition:"Hiện trạng ban đầu",avoid:"Cần tránh",reason:"Căn cứ"};
  return site.spaces.map(z=>'<details class="wb-actor"><summary>Mặt bằng · '+h(z.zone)+'</summary>'+
    '<p class="muted">'+h(z.scenes.join(", "))+' · '+h(z.evidence==="art"?"Đề xuất mỹ thuật":"Căn cứ cảnh "+z.evidence)+'</p>'+
    Object.entries(labels).filter(([key])=>z[key]).map(([key,label])=>'<p><b>'+label+'</b> · '+h(z[key])+'</p>').join("")+
    '</details>').join("")+'<p><b>Duyệt mặt bằng</b> · '+h(site.spatial_review)+'</p>'+
    Object.values(site.sets||{}).map(bg=>'<p><b>'+h(bg.decision==="replace"?"Đề xuất thay nền cũ":"Giữ nền cũ")+
      '</b> · '+h(bg.id)+'<br>'+h(bg.observed)+' '+h(bg.reason)+'</p>').join("");
}

function locations(rows=[]) {
  if(!rows.length) return "";
  return '<details class="wb-locations"><summary>Địa danh · '+rows.length+' hồ sơ theo thời kỳ</summary>'+
    rows.map(r=>'<details class="wb-row"><summary>'+h(r.path.join(" → "))+' · '+r.frames.length+' khung</summary>'+
      '<small>'+h(r.period)+'</small>'+spacePlan(r)+
      (r.spaces?.length?'<details><summary>Tư liệu thiết kế ban đầu</summary>':"")+
      Object.values(r.fields).filter(f=>f.text).map(f=>'<p><b>'+h(f.label)+'</b> · '+h(f.text)+
        '<br><small>'+h(f.confidence+" · "+f.citation)+'</small></p>').join("")+
      (r.conflict?'<p><b>Đối chiếu nguồn</b> · '+h(r.conflict)+'</p>':"")+
      '<p><b>Kiểm tra thiết kế</b> · '+h(r.review.reason)+'</p>'+
      (r.spaces?.length?"</details>":"")+
      r.history.map(x=>'<p>Chương '+h(x.chapter)+' · '+h(x.period)+' · '+h(x.state)+'</p>').join("")+
      r.backgrounds.map(b=>(b.file?'<img class="wb-location-image" loading="lazy" alt="'+h(r.location)+
        '" src="/media/'+b.file.split("/").map(encodeURIComponent).join("/")+'">':"")+
        '<p>'+h([b.id,b.view?.camera,b.approved?"Đã duyệt":b.file?"Chờ duyệt":"Chờ tạo",b.state].filter(Boolean).join(" · "))+'</p>').join("")+
      '<p class="muted">'+h(r.frames.join(", "))+'</p>'+
      '<form class="stack" data-form="wb-location"><input type="hidden" name="key" value="'+h(r.key)+'">'+
      '<input type="hidden" name="revision" value="'+h(r.edit.revision||"")+'">'+
      field("Chỉ dẫn mỹ thuật ưu tiên · "+(r.edit.text?"Đã khóa":"Chưa khóa"),
        '<textarea name="description" rows="3" maxlength="1200">'+h(r.edit.text||"")+'</textarea>')+
      '<small>Áp dụng khi phân cảnh lại cho địa điểm và thời kỳ này. Xóa nội dung rồi lưu để mở khóa.</small>'+
      '<button class="button">Lưu thiết lập địa danh</button></form></details>').join("")+'</details>';
}

export function bibleView(data,chapter,term,kind) {
  const s=data.settings, m=data.migration, d=data.design, book=data.books;
  const list=data.facts.length?facts(data.facts):callout("Chưa có dữ kiện phù hợp tại mốc này.","info");
  const pager='<div class="actions">'+button("Trước","wb-page","small",String(data.page-1),!data.page)+
    '<span>Trang '+(data.page+1)+' / '+Math.max(1,Math.ceil(data.count/40))+'</span>'+
    button("Sau","wb-page","small",String(data.page+1),data.count<=(data.page+1)*40)+'</div>';
  return '<div id="world-bible" class="stack"><div class="wb-summary"><strong>'+data.docs+' chương đã đọc</strong><span>'+
    data.approved+' kịch bản đã duyệt</span><span>'+data.count+' dữ kiện phù hợp đến chương '+chapter+'</span></div>'+
    characters(data)+locations(data.visuals?.places)+abilities(data)+
    (data.visuals?.event_designs?.length?'<details><summary>Quy mô sự kiện và thần thông</summary><p class="muted">Gợi ý dàn dựng theo từng nhịp, tách riêng với dữ kiện đã xác nhận.</p>'+
      data.visuals.event_designs.map(eventNotes).join("")+'</details>':"")+wardrobe(data)+'<details><summary>Thiết lập bộ truyện · '+name(s.mode)+' · '+name(s.policy)+'</summary>'+
    '<form class="stack" data-form="wb-config"><div class="field-row">'+field("Loại truyện",select("mode",data.modes,s.mode))+
    field("Tác phẩm nền",'<input name="base" maxlength="300" value="'+h(s.base)+'">')+'</div><div class="field-row">'+
    field("Kế thừa",select("inheritance",["none","low","medium","high"],s.inheritance))+
    field("Phân tích",select("policy",["incremental","hybrid","full"],s.policy))+'</div>'+
    field("Thiết lập chung, không ghi bí mật tương lai",'<textarea name="notes" rows="3" maxlength="4000">'+h(s.notes)+'</textarea>')+
    '<button class="button primary">Lưu thiết lập</button></form>'+
    '<form data-form="wb-book" class="stack">'+field("EPUB tham khảo · tối đa 48 MB",'<input required name="file" type="file" accept=".epub">')+
    '<span class="muted">Lập chỉ mục trên máy. Kịch bản chỉ tham khảo chương trước. Ở mức kế thừa Cao, chế độ Kết hợp hoặc Toàn bộ có thể gửi trích đoạn liên quan trong cả sách cho 9Router để tra cứu mỹ thuật riêng.</span>'+
    '<button class="button">'+(book.chapters?"Thay chỉ mục EPUB hiện tại":"Lập chỉ mục EPUB")+'</button></form></details>'+
    '<details><summary>Thêm thiết lập tác giả</summary><form class="stack" data-form="wb-add"><div class="field-row">'+
    field("Nhóm",select("kind",data.kinds,"character"))+field("Tên",'<input name="subject" required maxlength="180">')+'</div>'+
    field("Nội dung ưu tiên",'<textarea name="detail" required maxlength="1500"></textarea>')+
    '<div class="field-row">'+field("Thời kỳ",'<input name="period" maxlength="180">')+
    field("Người biết",'<input name="known_by" placeholder="Các tên cách nhau bằng dấu phẩy">')+'</div>'+
    '<div class="wb-dates">'+["start","reveal","until"].map((k,i)=>field(["Có từ chương","Hé lộ từ chương","Hết chương"][i],
    '<input type="number" min="1" name="'+k+'" '+(i===2?'placeholder="Không hạn"':'value="'+chapter+'" required')+'>')).join("")+
    '</div><button class="button primary">Lưu và khóa</button></form></details>'+
    (d.forms?'<details><summary>Tạo hình · '+d.forms.length+' hình thái và '+d.changes.length+' mốc vật phẩm</summary>'+
    d.forms.map(f=>'<article class="wb-row"><b>'+h(data.catalog?.[f.form]?.name||f.form)+' · '+h(f.form)+' · '+name(f.confidence)+'</b><p>'+h(f.signature)+'</p><p>'+
    h(f.accessory)+'</p><small>'+h(f.effects)+' · Tránh '+h(f.avoid)+'</small></article>').join("")+
    d.changes.map(c=>'<p><strong>'+h(c.scene)+' · '+h(c.item)+'</strong> · '+name(c.status)+' · '+h(c.owner)+'<br>'+h(c.evidence)+'</p>').join("")+'</details>':"")+
    (data.visuals?.environments?.length?'<details><summary>Môi trường và chuyển động đã duyệt</summary>'+
      data.visuals.environments.map(e=>'<article class="wb-row"><b>'+h([e.location,e.area,e.timeline].filter(Boolean).join(" · "))+
        '</b><p>'+h([e.landmarks,e.light,e.weather,e.state].filter(Boolean).join(" "))+'</p><small>'+h(e.source)+'</small></article>').join("")+
      data.visuals.performances.map(p=>'<article class="wb-row"><b>'+h(p.name+" · "+p.timeline)+'</b><p>'+h([p.movement,p.effects,p.limits].filter(Boolean).join(" "))+
        '</p></article>').join("")+'</details>':"")+
    (m.version?'<details><summary>Đối chiếu v7 · '+m.checked+' ảnh · '+m.changed.length+' khung được sửa</summary>'+
    m.issues.map(i=>'<article class="wb-row"><b>'+h(i.frame)+'</b><p>'+h(i.evidence)+'</p><p>'+h(m.protected[i.frame]||i.fix)+'</p></article>').join("")+'</details>':"")+
    (book.chapters?'<details><summary>EPUB · '+book.chapters+' mục đã lập chỉ mục</summary><p>'+h(book.name)+'</p>'+
    '<p class="muted">Tra cứu theo số chương và thứ tự trong sách. Bỏ qua số trùng khi truy xuất.</p>'+
    book.matches.map(x=>'<p><strong>'+h(x.title)+' · '+x.line+'</strong><br>'+h(x.text)+'</p>').join("")+'</details>':"")+
    '<details><summary>Cập nhật bằng ChatGPT · 9Router</summary><p>Dùng lượt 9Router. Đối chiếu sẽ lưu bản cũ và đánh dấu khung cần thay. Chạy Flow 3 để vẽ lại.</p>'+
    '<div class="actions">'+button("Cập nhật các chương","wb-job","small","build")+button("Đối chiếu hình chương này","wb-job","small","migrate")+'</div></details>'+
    '<form class="wb-search" data-form="wb-search"><input aria-label="Tra cứu" maxlength="250" name="q" value="'+h(term)+'" placeholder="Tìm người, địa danh, sự kiện…">'+
    select("kind",["",...data.kinds],kind)+'<button class="button primary">Tra cứu</button></form>'+
    '<div class="wb-list">'+list+'</div>'+pager+'</div>';
}
