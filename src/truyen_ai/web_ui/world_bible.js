import {h, button, option, field, callout} from "/panels.js";

const names={character:"Nhân vật",relationship:"Quan hệ",event:"Sự kiện",location:"Địa điểm",rule:"Quy luật",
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

export function bibleView(data,chapter,term,kind) {
  const s=data.settings, m=data.migration, d=data.design, book=data.books;
  const list=data.facts.length?facts(data.facts):callout("Chưa có dữ kiện phù hợp tại mốc này.","info");
  const pager='<div class="actions">'+button("Trước","wb-page","small",String(data.page-1),!data.page)+
    '<span>Trang '+(data.page+1)+' / '+Math.max(1,Math.ceil(data.count/40))+'</span>'+
    button("Sau","wb-page","small",String(data.page+1),data.count<=(data.page+1)*40)+'</div>';
  return '<div id="world-bible" class="stack"><div class="wb-summary"><strong>'+data.docs+' chương đã đọc</strong><span>'+
    data.approved+' kịch bản đã duyệt</span><span>'+data.count+' dữ kiện phù hợp đến chương '+chapter+'</span></div>'+
    '<details><summary>Thiết lập bộ truyện · '+name(s.mode)+' · '+name(s.policy)+'</summary>'+
    '<form class="stack" data-form="wb-config"><div class="field-row">'+field("Loại truyện",select("mode",data.modes,s.mode))+
    field("Tác phẩm nền",'<input name="base" maxlength="300" value="'+h(s.base)+'">')+'</div><div class="field-row">'+
    field("Kế thừa",select("inheritance",["none","low","medium","high"],s.inheritance))+
    field("Phân tích",select("policy",["incremental","hybrid","full"],s.policy))+'</div>'+
    field("Thiết lập chung, không ghi bí mật tương lai",'<textarea name="notes" rows="3" maxlength="4000">'+h(s.notes)+'</textarea>')+
    '<button class="button primary">Lưu thiết lập</button></form>'+
    '<form data-form="wb-book" class="stack">'+field("EPUB tham khảo · tối đa 48 MB",'<input required name="file" type="file" accept=".epub">')+
    '<span class="muted">Lập chỉ mục trên máy. Khi có kế thừa, các đoạn liên quan từ chương trước có thể được gửi kèm yêu cầu AI.</span>'+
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
    d.forms.map(f=>'<article class="wb-row"><b>'+h(f.form)+' · '+name(f.confidence)+'</b><p>'+h(f.signature)+'</p><p>'+
    h(f.accessory)+'</p><small>'+h(f.effects)+' · Tránh '+h(f.avoid)+'</small></article>').join("")+
    d.changes.map(c=>'<p><strong>'+h(c.scene)+' · '+h(c.item)+'</strong> · '+name(c.status)+' · '+h(c.owner)+'<br>'+h(c.evidence)+'</p>').join("")+'</details>':"")+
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
