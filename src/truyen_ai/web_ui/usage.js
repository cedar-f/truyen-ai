import {h, button, field, option, localDate, durationText, statusIcon, empty, states} from "/panels.js";

const count = value => new Intl.NumberFormat("vi-VN").format(value || 0);
const time = value => value == null ? "—" : h(localDate(value,true));
const stateLabels = {...states, timeout:"Hết thời gian", interrupted:"Phiên đã gián đoạn"};

function select(name, rows, current) {
  return '<select name="'+h(name)+'">'+rows.map(([id,label])=>option(id,label,current)).join("")+'</select>';
}

export function usagePage(result, filters, projects) {
  const data=result||{rows:[],summary:{},models:[],accounts:[],steps:[],page:1,pageSize:30};
  const {summary,page,pageSize}=data;
  const choices = (key, rows) => select(key,[["","Tất cả"],...rows],filters[key]||"");
  const stories=new Map(projects.map(project=>[project.id,project.title]));
  for (const row of data.stories||[]) if (!stories.has(row.id)) stories.set(row.id,row.label);
  const totalPages=Math.max(1,Math.ceil(summary.count/pageSize)||1);
  const filtersForm='<form class="usage-filters" data-form="usage-filter">'+
    field("Dự án",choices("story",[...stories]))+
    field("Chương",'<input name="chapter" type="number" min="1" inputmode="numeric" placeholder="Tất cả" value="'+h(filters.chapter)+'">')+
    field("Bước",choices("step",data.steps.map(row=>[row.id,row.label])))+
    field("Trạng thái",choices("state",["running","done","error","waiting","paused","cancelled","interrupted"].map(key=>[key,stateLabels[key]])))+
    field("Model",choices("model",data.models.map(model=>[model,model])))+
    field("Tài khoản",choices("account",data.accounts.map(account=>[account.id,account.label])))+
    field("Từ ngày",'<input name="fromDate" type="date" value="'+h(filters.fromDate)+'">')+
    field("Đến ngày",'<input name="toDate" type="date" value="'+h(filters.toDate)+'">')+
    field("Sắp xếp theo",select("sort",[["start","Bắt đầu"],["end","Kết thúc"],["duration","Thời lượng"],["tokens","Tổng token"]],filters.sort||"start"))+
    field("Thứ tự",select("order",[["desc","Giảm dần"],["asc","Tăng dần"]],filters.order||"desc"))+
    '<div class="actions"><button class="button primary">Lọc</button>'+button("Xóa lọc","usage-reset","")+'</div></form>';
  const totals='<div class="usage-totals">'+
    [["Lượt chạy",summary.count],["Token ghi nhận",summary.totalTokens],["Đầu vào",summary.inputTokens],
      ["Đã cache",summary.cachedInputTokens],["Đầu ra",summary.outputTokens]].map(([label,value])=>
      '<div><span>'+h(label)+'</span><strong>'+count(value)+'</strong></div>').join("")+'</div>';
  const rows=data.rows.map(row=>'<tr><td><strong>'+h(row.title)+'</strong><small>'+h(stories.get(row.story)||row.story)+
    (row.chapter?' · Chương '+row.chapter:"")+'</small></td><td>'+statusIcon(row.state,stateLabels[row.state])+'</td>'+
    '<td>'+time(row.started)+'<small>'+time(row.ended)+'</small></td>'+
    '<td>'+h(row.duration==null?"—":durationText(row.duration))+'</td>'+
    '<td>'+h(row.models||"—")+'<small>'+h(row.accounts||"—")+'</small></td>'+
    '<td class="usage-number"><strong>'+count(row.totalTokens)+'</strong><small>'+count(row.calls)+' lượt AI · '+count(row.saved)+' dùng lại</small></td>'+
    '<td>'+button("Chi tiết","usage-calls","small",row.id)+'</td></tr>').join("");
  const resultTable=rows?'<div class="usage-scroll"><table class="usage-table"><thead><tr><th>Bước</th><th>Trạng thái</th>'+
    '<th>Bắt đầu / kết thúc</th><th>Thời lượng</th><th>Model / tài khoản</th><th>Token</th><th>Chi tiết</th></tr></thead>'+
    '<tbody>'+rows+'</tbody></table></div>':empty("Chưa có lượt chạy phù hợp","Lịch sử được ghi từ phiên bản Studio v2.");
  return '<section class="panel usage-panel">'+filtersForm+totals+resultTable+
    '<footer class="usage-pagination"><span>Trang '+page+'/'+totalPages+'</span><div class="actions">'+
    button("Trang trước","usage-page","small",String(page-1),page<=1)+
    button("Trang sau","usage-page","small",String(page+1),page>=totalPages)+'</div></footer></section>';
}

export function usageCalls(calls) {
  if (!calls.length) return empty("Bước này không có lượt AI","Studio lưu cả bước trên máy và bước dùng lại kết quả.");
  return '<div class="stack">'+calls.map(call=>'<article class="usage-call"><div class="media-title"><strong>'+h(call.operation)+
    '</strong>'+statusIcon(call.state,stateLabels[call.state])+'</div><p>'+h(call.model||"—")+
    (call.effort?" · "+h(call.effort):"")+' · '+h(call.accountLabel)+'</p><p class="muted">'+time(call.started)+' → '+time(call.ended)+
    '</p><p><strong>'+count(call.totalTokens)+'</strong> token · '+count(call.inputTokens)+' vào · '+count(call.cachedInputTokens)+
    ' đã cache · '+count(call.outputTokens)+' ra · '+count(call.reasoningOutputTokens)+' suy luận</p></article>').join("")+'</div>';
}
