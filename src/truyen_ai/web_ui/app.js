import {h, statusIcon, button, option, field, empty, callout, live, modelFields, videoPlayer, videoButtons, stopButtons,
  localDate, durationText, stepLog, stepStudio, stepForm, stepSuggestion, usageHTML, reviewIssues, reviewIssueList,
  imageLocked, imageBatchApprovable, imageBatchLabels, imageRepairText, keepImageRepair,
  imageCreation, imageApproval, imagePager, chapterHandoff, narrativeDetails} from "/panels.js";
import {sourceEditor, scriptEditor, sceneRows, repairEditor, repairRows, repairIssueScenes, repairComparison,
  appliedRepairEditor, editorialDetails} from "/editors.js";
import {usagePage, usageCalls} from "/usage.js";
import {designLibrary, designProfileForm, shotBriefForm, landmarksForm, designBoardsForm} from "/visual_design.js";
import {combatForm, directorLog, flowThree, productionBar, reportControls, visualTabs} from "/flow_three.js";
import {bibleView} from "/world_bible.js";

const $ = selector => document.querySelector(selector);
const clone = value => JSON.parse(JSON.stringify(value));
const modal = $("#modal");
const panelNames={step:"Bước",source:"Văn bản",script:"Kịch bản",chat:"Chat AI"};
const drafts = new Map();
const configDrafts = new Map();
const chatDrafts = new Map();
const chapterKey = () => app.story+":"+app.chapter;
const configKey = (id=app.node,scope=app.scope) => app.story+":"+scope+":"+id;
const chatKey = () => chapterKey()+":"+app.chatId;
const currentChatJob = () => app.chatJobs.get(app.chatId);
function editorDrafts() {
  const key=chapterKey();
  if (!drafts.has(key)) drafts.set(key,{});
  return drafts.get(key);
}
function repairDraft() {
  const current=editorDrafts();
  const revision=app.data.reviewRevision;
  if (current.repairs?.revision!==revision) {
    current.repairs={revision,edits:new Map(),selected:new Map(),guidance:new Map(),scene:"",issue:null,
      manualRequest:null,starting:false,error:""};
  }
  return current.repairs;
}
function selectedRepair(draft) {
  return repairRows(app.data,draft).find(row=>row.id===draft.scene);
}
function editableRepairScene(draft,pick) {
  if (!draft.edits.has(pick.id)) draft.edits.set(pick.id,clone(pick.sceneValue));
  draft.selected.set(pick.id,true);
  return draft.edits.get(pick.id);
}
function syncRepairDraft(data) {
  const draft=editorDrafts().repairs;
  const request=draft?.manualRequest;
  if (!request || draft.revision!==data.reviewRevision) return;
  if (data.scriptRepairs?.suggestions[request.scene]?.job===request.job) {
    if (JSON.stringify(draft.edits.get(request.scene))===request.edit) draft.edits.delete(request.scene);
    draft.manualRequest=null;
  } else if (data.repairJob?.id===request.job && !live(data.repairJob)) {
    draft.manualRequest=null;
  }
}
const nodeIcons = {project:"▤", chapter:"↳", handoff:"↗", read:"≡", write:"✎", review:"✓",
  "approve-script":"✓", art:"◈", "approve-characters":"♙", "approve-sets":"▧", gemini:"◇",
  "create-characters":"♙", "create-sets":"▧", "create-shots":"◇",
  voice:"♫", render:"▶", "approve-video":"✓", ai:"✦", manual:"✓"};
const app = {
  geminiAccount: {state:"unavailable",groups:[]},
  geminiModels: [],
  flow3ByChapter:new Map(),
  boot: null, data: null, story: "", chapter: 0, scope: "2", page: "flow",
  node: "", tab:"studio", panel:"step", models:[], account:{}, edit:null, viewEpoch:0, viewError:"",
  ui:{}, library:[], libraryChoice:"", trash:[], chatSettings:{}, chatId:"", chatJobs:new Map(), activeJobs:[],
  videoTrash:[], libraryEpisode:"", libraryOrder:"desc", libraryMode:"all", librarySelected:new Set(),
  flowJob:null, repairJob:null, imageJob:null, auditionJob:null, selectedSample:null,
  usage:null, usageFilters:{}, usageEpoch:0, researchJob:null, voiceJob:null, sequenceJob:null,
};
let toastTimer = 0;
let channel = null;
let channelKey = "";
let viewRequest=null;
let resultTimer=0, syncingResults=false, pendingResults="";
const flowStatuses = ["done","skipped","ready","waiting","blocked","running","error","paused","cancelled"];
const canResumeJob = job => !!job && ["paused","cancelled","error"].includes(job.state);
const completedState = state => state==="done" || state==="skipped";

async function request(path, options = {}) {
  const payload = options.body;
  const formData = payload instanceof FormData;
  const headers = {};
  if (payload !== undefined) {
    headers["X-Studio-Token"] = app.boot.token;
    if (!formData) headers["Content-Type"] = options.raw ? "application/octet-stream" : "application/json";
  }
  const response = await fetch(path, {
    method: payload === undefined ? "GET" : "POST", headers, signal:options.signal,
    ...(payload === undefined ? {} : {body: options.raw || formData ? payload : JSON.stringify(payload)}),
  });
  const value = await response.json();
  if (!response.ok) throw Error(value.error || "Yêu cầu chưa hoàn tất.");
  return value;
}

const query = values => new URLSearchParams(values).toString();
const context = values => ({story:app.story, chapter:app.chapter, ...values});
const action = (path, values = {}) => request("/api/"+path,{body:context(values)});

function notice(message, error = false) {
  clearTimeout(toastTimer);
  $("#toast").innerHTML = '<div class="toast'+(error?" error":"")+'">'+h(message)+'</div>';
  toastTimer = setTimeout(()=>$("#toast").replaceChildren(), error?8500:3900);
}
function showDialog(title, content) {
  $("#modal-body").innerHTML='<div class="dialog-head"><h2>'+h(title)+'</h2>'+
    '<button type="button" class="icon-button" data-action="close" aria-label="Đóng">×</button></div>'+
    '<div class="dialog-content">'+content+'</div>';
  if (!modal.open) modal.showModal();
}
function saveSelection() {
  localStorage.setItem("truyen-studio-selection",JSON.stringify({
    story:app.story,chapter:app.chapter,scope:app.scope,panel:app.panel,chatId:app.chatId,
  }));
}
function currentProject() {
  return app.boot.projects.find(project=>project.id===app.story);
}
const chapterScopes={"1":"Cả bộ","2":"Kịch bản chương","3":"Dựng hình chương"};
const scriptActions=["read","write","review","approve-script"];
// Both chapter tabs operate on the same saved DAG. A script belongs to
// Flow 2 in the UI, while the matching production branch belongs to Flow 3.
const storedScope = (scope=app.scope) => scope==="3"?"2":scope;
function rowsForTab(rows, scope, ids) {
  if (scope==="1") return rows;
  return rows.filter(row=>{
    const script=ids?ids.includes(row.id):scriptActions.includes(row.action);
    return scope==="2"?script:!script;
  });
}
function steps(scope=app.scope) {
  return rowsForTab(app.data?.steps[storedScope(scope)]||[],scope,app.data?.contentSteps);
}
function editRows() {
  return rowsForTab(app.edit.nodes,app.scope,app.edit.contentSteps);
}
function jobTab(job) {
  if (job?.scope==="2" && steps("3").some(node=>node.id===job.step)) return "3";
  return job?.scope;
}
function currentNode() {
  if (app.edit) return editRows().find(node=>node.id===app.node);
  return steps().find(node=>node.id===app.node);
}
function chooseNode() {
  const rows=steps();
  const waiting = rows.find(row=>row.status==="waiting");
  app.node=(waiting || rows.find(row=>row.action==="chapter") ||
    rows.find(row=>row.status==="ready") || rows.find(row=>row.action==="approve-script") || rows[0])?.id || "";
}
function stepRun(node) {
  const job=app.flowJob;
  const key=storedScope()+":"+node.id;
  let latest=job?.stepRuns?.[key];
  if (job && !job.stepRuns && job.scope===storedScope() && job.step===node.id && ["waiting","error"].includes(job.state)) {
    latest={job:job.id,state:job.state,ended:job.ended,message:job.message,models:job.model?[job.model]:[]};
  }
  const saved=node.lastRun;
  const timestamp=run=>run?.ended??run?.started??0;
  for (const job of [app.imageJob,app.voiceJob]) {
    const auxiliary=job?.stepRuns?.[key];
    if (auxiliary && timestamp(auxiliary)>=timestamp(latest)) latest=auxiliary;
  }
  return latest && timestamp(latest)>=timestamp(saved)?latest:saved;
}
function visibleState(node) {
  if ([app.imageJob,app.voiceJob].some(job=>live(job)&&job.scope===storedScope()&&job.step===node.id)) return "running";
  const actual=app.flowJob;
  const run=stepRun(node);
  if (live(actual) && !actual.stepRuns && actual.scope===storedScope() && actual.step===node.id) return "running";
  if (live(actual) && run?.job===actual.id) {
    if (run.state==="running" || run.state==="done") return run.state;
    if (run.state==="waiting" && node.status!=="done") return "waiting";
  }
  if (actual?.state==="waiting" && actual.scope===storedScope() && actual.step===node.id && node.status!=="done") return "waiting";
  if (run?.state==="error" && ["ready","waiting"].includes(node.status) && run.mark===node.mark) return "error";
  if (["paused","cancelled"].includes(run?.state) && ["ready","waiting"].includes(node.status) && run.mark===node.mark) return run.state;
  return node.skipped?"skipped":node.status;
}
async function loadView(preserve = true) {
  const epoch=++app.viewEpoch;
  viewRequest?.abort();
  viewRequest=null;
  const origin=chapterKey();
  if (!app.chapter) {
    app.data=null;
  } else {
    const opening=!preserve||!app.data;
    if (opening) {
      app.data=null;
      app.viewError="";
      app.node="";
      saveSelection();
      render();
    }
    const controller=new AbortController();
    viewRequest=controller;
    let data;
    try {
      data=await request("/api/view?"+query(context({chatId:app.chatId})),{signal:controller.signal});
      if (epoch!==app.viewEpoch || origin!==chapterKey()) return false;
      if (data.chapter?.number!==app.chapter || data.story?.id!==app.story)
        throw Error("Máy chủ trả về chương khác. Vui lòng thử lại.");
    } catch (error) {
      if (epoch!==app.viewEpoch || origin!==chapterKey()) return false;
      if (!opening) throw error;
      app.viewError=error.message || "Không tải được chương.";
      render();
      return false;
    } finally {
      if (viewRequest===controller) viewRequest=null;
    }
    app.data=data;
    if (app.flowJob?.sourceRevision && app.flowJob.sourceRevision!==data.sourceRevision) app.flowJob=null;
    app.flowJob=laterJob(app.flowJob,data.flowJob);
    if (app.imageJob?.sourceRevision!==data.sourceRevision) app.imageJob=null;
    app.imageJob=laterJob(app.imageJob,data.imageJob);
    if (app.repairJob?.reviewRevision!==data.reviewRevision || !data.scriptRepairs) app.repairJob=null;
    app.repairJob=laterJob(app.repairJob,data.repairJob);
    app.researchJob=laterJob(app.researchJob,data.researchJob);
    app.voiceJob=laterJob(app.voiceJob,data.voiceJob);
    app.sequenceJob=laterJob(app.sequenceJob,data.sequenceJob);
    syncRepairDraft(data);
    app.chatId=data.chatId??"";
    if (data.chatJob) app.chatJobs.set(data.chatId,laterJob(currentChatJob(),data.chatJob));
    const stopped=app.flowJob;
    if (app.scope==="3" && stopped?.state==="waiting" && stopped.readerReady &&
        stopped.scriptRevision===data.scriptRevision && currentFlow3().readerCheckpoint!==stopped.id) {
      const view=currentFlow3();
      view.readerCheckpoint=stopped.id;
      if (!app.edit && !modal.open) view.tab="reader";
    }
    const pending=stopped?.state==="waiting" && stopped.scope===storedScope() && steps().find(
      row=>row.id===stopped.step && row.status==="waiting",
    );
    if (!preserve && pending) {
      app.node=pending.id;
      app.tab="studio";
    } else if (!preserve || !currentNode()) chooseNode();
  }
  saveSelection();
  render();
  connectUpdates();
  return true;
}
async function refreshCatalogue() {
  app.boot=await request("/api/bootstrap");
}
async function selectProject(story) {
  app.story=story;
  const project=currentProject();
  app.chapter=(project?.chapters.find(row=>!row.published) || project?.chapters.at(-1))?.number || 0;
  app.scope="2"; app.page="flow"; app.edit=null; app.tab="studio";
  resetChapterView();
  app.libraryChoice="";
  app.libraryEpisode="";
  app.librarySelected.clear();
  await loadView(false);
}
async function selectChapter(number) {
  app.chapter=Number(number); app.edit=null; app.tab="studio";
  resetChapterView();
  app.page="flow";
  return loadView(false);
}
function resetChapterView() {
  clearTimeout(resultTimer);
  resultTimer=0;
  pendingResults="";
  channel?.close();
  channel=null;
  channelKey="";
  app.ui={}; app.chatId=""; app.chatJobs.clear();
  app.flowJob=null; app.repairJob=null; app.imageJob=null; app.auditionJob=null; app.selectedSample=null;
  app.researchJob=null;
  app.voiceJob=null; app.sequenceJob=null;
}
async function showPage(page) {
  app.page=page;
  const story=app.story;
  if (page==="trash") {
    const [rows,videos]=await Promise.all([request("/api/trash"),request("/api/video-trash")]);
    if (app.page!==page) return;
    app.trash=rows;
    app.videoTrash=videos;
  }
  if (page==="library" && story) {
    const versions=await request("/api/library?"+query({story}));
    if (app.page!==page || app.story!==story) return;
    app.library=versions;
    const visible=new Set(versions.map(videoKey));
    app.librarySelected=new Set([...app.librarySelected].filter(key=>visible.has(key)));
  }
  if (page==="usage") await loadUsage();
  render();
}

function currentFlow3() {
  const key=chapterKey();
  const state=app.flow3ByChapter.get(key)||{tab:"storyboard",scene:"",filter:""};
  app.flow3ByChapter.set(key,state);
  return state;
}

async function loadUsage(page=1) {
  const epoch=++app.usageEpoch;
  const {fromDate,toDate,...selected}=app.usageFilters;
  const filters=Object.fromEntries(Object.entries(selected).filter(([,value])=>value));
  if (fromDate) filters.from=new Date(fromDate+"T00:00:00").getTime()/1000;
  if (toDate) {
    const until=new Date(toDate+"T00:00:00");
    until.setDate(until.getDate()+1);
    filters.until=until.getTime()/1000;
  }
  const data=await request("/api/usage?"+query({...filters,page}));
  if (epoch===app.usageEpoch && app.page==="usage") app.usage=data;
}

const runStates={queued:"Chờ chạy",running:"Đang chạy",paused:"Tạm dừng",waiting:"Chờ duyệt",cancelled:"Đã hủy"};
function renderActiveJobs() {
  const [first]=app.activeJobs;
  const current=first?.stopRequested==="cancel"?"Đang hủy":first?.phase;
  $("#jobs-count").textContent=app.activeJobs.length?String(app.activeJobs.length):"";
  const activeLabel=current||first?.stepTitle||"";
  const summary=$("#jobs-current");
  if (summary.textContent!==activeLabel) summary.textContent=activeLabel;
  $("#jobs-button").title=activeLabel||"Xem công việc đang chạy";
  const area=$("#active-jobs-list");
  if (!area) return;
  const labels={flow:"Quy trình",cluster:"Cụm chương",image:"Hình ảnh",chat:"Chat AI",repair:"Sửa kịch bản",audition:"Nghe thử",
    voice:"Giọng đọc",sequence:"Góp ý liên kết",research:"Hồ sơ tạo hình"};
  const rows=app.activeJobs.map(job=>{
    const project=app.boot.projects.find(row=>row.id===job.story);
    const step=job.stepTitle||app.boot.actions[job.stepAction]?.title||labels[job.kind]||"Công việc";
    const state=job.state, progress=job.progress||job.value||{};
    const phase=job.stopRequested==="cancel"?"Đang hủy":job.phase;
    const chapter=job.kind==="cluster"?"Chương "+job.firstChapter+"–"+job.lastChapter:job.chapter?"Chương "+job.chapter:"";
    const parallel=Array.isArray(job.value?.generating)||Array.isArray(job.value?.reviewing);
    const details=[runStates[state]||state,phase,
      !parallel&&progress.total>0&&progress.completed!=null?progress.completed+"/"+progress.total:"",
      !parallel&&progress.total>0?progress.current:""].filter(Boolean);
    return '<article class="job-list-row"><div><h3>'+h(step+(job.imageId?" · "+job.imageId:""))+
      '</h3><p class="muted">'+h([project?.title||job.story,chapter].filter(Boolean).join(" · "))+
      '</p><p>'+h(details.join(" · "))+'</p>'+(parallel?imageBatchProgress(job):"")+'</div>'+stopButtons(job)+'</article>';
  }).join("");
  const contents=rows||'<p class="muted">Hiện không có công việc nào đang chạy.</p>';
  if (area.innerHTML!==contents) area.innerHTML=contents;
}

async function refreshActiveJobs() {
  const jobs=await request("/api/active-jobs");
  app.activeJobs=jobs;
  renderActiveJobs();
  refreshChapterImageControls();
  await refreshClusters();
}

async function refreshClusters() {
  const area=$("#cluster-runs");
  if (!area || !app.story) return;
  const story=app.story;
  const [runs,handoffs]=await Promise.all([request("/api/clusters?"+query({story})),
    app.data.contentSteps?request("/api/handoffs?"+query({story})):Promise.resolve([])]);
  if (story!==app.story || area!==$("#cluster-runs")) return;
  app.clusterRuns=runs;
  const overview=$("#chapter-handoffs");
  if (overview && handoffs.length) {
    const content='<table class="chapter-handoff-table"><thead><tr><th scope="col">Chương</th>'+
      '<th scope="col">Bàn giao nội dung</th><th scope="col">Bàn giao bản dựng</th></tr></thead><tbody>'+
      handoffs.map(row=>'<tr'+(row.chapter===app.chapter?' class="selected"':"")+'><th scope="row">'+
        '<button type="button" class="button small" data-action="chapter" data-value="'+h(row.chapter)+'"'+
        (row.chapter===app.chapter?' aria-current="true"':"")+'>Chương '+h(row.chapter)+' · '+h(row.title)+'</button></th><td>'+
        (row.content?'Đã bàn giao · <code>'+h(row.content.revision.slice(0,12))+'</code>':'Chờ duyệt kịch bản')+
        '</td><td>'+(row.render?(row.render.current?'Đã bàn giao':'Bản dựng phiên bản trước'):'Chưa có bản dựng')+
        '</td></tr>').join("")+'</tbody></table>';
    if (overview.innerHTML!==content) overview.innerHTML=content;
  }
  const phases={content:"Nội dung","content-complete":"Đã bàn giao nội dung",production:"Sản xuất","queued-production":"Chờ nhánh sản xuất",
    "visual-prep":"Chuẩn bị storyboard",images:"Dựng hình bằng ChatGPT",export:"Xuất chương",review:"Chờ xử lý"};
  const rows=runs.slice(0,8).map(run=>{
    const chapters=run.chapters||[];
    const done=chapters.filter(chapter=>chapter.content==="done").length;
    const published=chapters.filter(chapter=>chapter.production==="done").length;
    const count=run.lastChapter-run.firstChapter+1;
    const active=["queued","running"].includes(run.state);
    const state=active?"running":run.state==="interrupted"?"paused":run.state;
    const visual=chapters.some(chapter=>chapter.images&&chapter.images!=="queued")?
      ' · Ảnh '+chapters.filter(chapter=>chapter.images==="done").length+'/'+count:"";
    const imageJob=chapters.find(chapter=>chapter.images==="running"&&chapter.imageProgress?.total);
    const imageInfo=imageJob?' · Chương '+h(imageJob.chapter)+' '+h(imageJob.imageProgress.completed)+'/'+
      h(imageJob.imageProgress.total)+" ảnh":"";
    const assetRows=visual?'<details><summary>Tiến độ dựng hình theo chương</summary><ul>'+
      chapters.map(chapter=>'<li>'+statusIcon(chapter.images==="queued"?"ready":chapter.images)+
        ' Chương '+h(chapter.chapter)+(chapter.message?' · '+h(chapter.message):'')+' '+
        button("Mở chương","cluster-chapter","small",chapter.chapter)+'</li>').join("")+'</ul></details>':"";
    return '<article class="job-list-row"><div><h3>'+statusIcon(state)+' Chương '+h(run.firstChapter)+"–"+
      h(run.lastChapter)+'</h3><p class="muted">Nội dung '+done+'/'+count+visual+
      (run.contentOnly?"":' · Sản xuất '+published+'/'+count)+
      (phases[run.phase]?' · '+h(phases[run.phase]):'')+imageInfo+'</p>'+
      (run.message?'<p>'+h(run.message)+'</p>':'')+assetRows+'</div><div class="actions">'+
      (run.currentChapter?button("Mở chương","cluster-chapter","small",run.currentChapter):'')+
      (active?stopButtons(run):run.state==="done"?'':
        button("Tiếp tục cụm","resume-cluster","small",run.firstChapter+":"+run.lastChapter))+'</div></article>';
  }).join("");
  const contents=rows?'<h2>Cụm chương</h2>'+rows:"";
  if (area.innerHTML!==contents) area.innerHTML=contents;
}
function nav() {
  const project=currentProject();
  $("#project-list").innerHTML=app.boot.projects.map(row=>
    '<button class="side-row'+(app.story===row.id?" selected":"")+'" type="button" data-action="project" data-value="'+h(row.id)+'">'+
    '<span class="project-mark">'+h(row.title.split(/\s+/).slice(0,2).map(part=>part[0]).join("").toUpperCase())+'</span>'+
    '<span class="truncate" title="'+h(row.title)+'">'+h(row.title)+'</span></button>').join("");
  $("#chapter-list").innerHTML=(project?.chapters || []).map(row=>
    '<button class="side-row'+(app.chapter===row.number?" selected":"")+'" type="button" data-action="chapter" data-value="'+row.number+'"'+
    (app.chapter===row.number?' aria-current="page"':'')+'>'+
    '<span class="chapter-number">'+String(row.number).padStart(2,"0")+'</span><span class="truncate">'+h(row.title)+'</span></button>').join("");
  $("#new-chapter").disabled=!project;
  $("#project-settings").disabled=!project;
  $("#project-actions").hidden=!project;
  $("#project-actions [data-action='project-style']").disabled=live(app.flowJob);
  $("#side-chat").disabled=!app.data||!!app.edit;
  $("#side-chat").classList.toggle("selected",app.page==="flow"&&app.panel==="chat");
  document.querySelectorAll('[data-action="page"]').forEach(item=>item.classList.toggle("selected",app.page===item.dataset.value));
}

function pageHeader(title, subtitle, actions="") {
  return '<header class="page-header"><div><h1>'+h(title)+'</h1><p class="page-subtitle">'+h(subtitle)+'</p></div>'+
    (actions?'<div class="actions">'+actions+'</div>':"")+'</header>';
}

function flowBands(rows) {
  const depth=new Map(), bands=[], visible=new Set(rows.map(row=>row.id));
  let pending=rows.slice();
  while (pending.length) {
    const ready=pending.filter(row=>row.after.every(id=>depth.has(id)||!visible.has(id)));
    if (!ready.length) {bands.push(pending); break;}
    for (const row of ready) {
      const level=Math.max(-1,...row.after.map(id=>depth.get(id)??-1))+1;
      depth.set(row.id,level);
      (bands[level]??=[]).push(row);
    }
    pending=pending.filter(row=>!depth.has(row.id));
  }
  return bands.filter(Boolean);
}

function flowProviderLabel(node) {
  const settings=node.settings||{};
  if (node.action==="read" && settings.provider==="gemini") return "Gemini · Antigravity";
  if (imageCreation.includes(node.action)) return "ChatGPT · 9Router";
  if (imageApproval.includes(node.action)) return "Kiểm định · ChatGPT";
  if (node.action==="art" && settings.artMode!=="local") return "ChatGPT · 9Router";
  return ["read","write","review","ai"].includes(node.action)
    ?(app.account.method==="9router"?"ChatGPT · 9Router":"Codex"):"";
}

function scopeTabs(editing, progress="") {
  return '<div class="scope-bar"><div class="tabs" aria-label="Chọn flow">'+Object.entries(chapterScopes).map(([scope,title])=>
    '<button type="button" class="tab'+(scope===app.scope?" selected":"")+'" data-action="scope" data-value="'+scope+
    '" aria-pressed="'+(scope===app.scope)+'"'+(editing?" disabled":"")+'>Flow '+scope+' · '+title+'</button>').join("")+
    '</div>'+(!editing&&app.chapter?button("World Bible","world-bible","subtle"):"")+progress+'</div>';
}

function presentFlow() {
  const chapter=app.data.chapter;
  const subtitle="Chương "+String(chapter.number).padStart(2,"0")+" · "+chapter.title;
  if (!app.data.contentSteps) {
    return pageHeader(app.data.story.title,subtitle)+scopeTabs(false)+
      callout("Tải lại Studio để nạp các bước của chương.","info");
  }
  const editing=!!app.edit;
  const visual=app.scope==="3";
  const visualState=visual?currentFlow3():null;
  const productionTabs=visual&&!editing?(app.data.narrativeHandoff?
    '<section id="director-progress" class="panel director-progress" aria-label="Tiến độ Flow 3"></section>':"")+
    visualTabs(visualState.tab):"";
  if (visual && !editing && (visualState.tab!=="work" || !app.data.narrativeHandoff)) {
    return pageHeader(app.data.story.title,subtitle)+scopeTabs(false)+productionTabs+
      flowThree({...app.data,flowJob:app.flowJob,imageJob:app.imageJob},visualState);
  }
  const rows=editing?editRows():steps();
  const node=currentNode();
  const complete=steps().filter(row=>completedState(visibleState(row))).length;
  const flowJob=app.flowJob;
  const working=live(flowJob);
  const runBlocked=working || live(app.imageJob);
  const waitingForChapter=app.scope==="2"&&app.data.awaitingHandoff;
  const batchBlocked=runBlocked || live(app.repairJob) || waitingForChapter;
  const heading=pageHeader(app.data.story.title,subtitle,
    editing ? button("Hủy chỉnh sửa","cancel-edit")+button("Lưu flow","save-flow","primary"):
      button("Chỉnh flow","edit-flow","", "",working)+
      button(app.scope==="1"?"Chạy cụm kịch bản":visual?"Chạy đến bước duyệt":"Chạy kịch bản chương","run-all",visual?"":"primary","",batchBlocked||!app.data.contentSteps));
  const tabs=scopeTabs(editing,'<div class="progress-caption"><strong id="progress-count" aria-live="polite">'+
    complete+'/'+steps().length+'</strong> bước hoàn tất</div>');
  const tools=editing&&app.scope==="1"?'<div class="actions">'+button("Sao chép flow","copy-flow","small")+
    button("＋ Thêm bước","add-step","small subtle")+'</div>':"";
  const nodes=flowBands(rows).map(band=>'<li class="flow-band"><ul class="flow-lane'+
    (band.length>1?' parallel':'')+'">'+band.map(row=>{
    const view=editing?"":visibleState(row);
    const kind=app.boot.actions[row.action]?.kind || "";
    const provider=flowProviderLabel(row);
    const suggestion=providerSuggestion(row);
    const after=row.after.length && (row.after.length>1 || band.length>1 || editing)
      ? "Sau "+row.after.map(id=>app.data.steps[storedScope()].find(item=>item.id===id)?.title||id).join(", ") : "";
    // Reading is a shortcut in the diagram, never a production dependency.
    const reader=visual&&!editing&&row.action==="voice"?
      '<button type="button" class="node reader-node" data-action="flow3-tab" data-value="reader">'+
      '<span class="node-icon" aria-hidden="true">◫</span><span><span class="node-title">Đọc truyện</span>'+
      '<span class="node-detail">Xem ảnh và lời thoại · Không cần duyệt</span></span><span aria-hidden="true">→</span></button>':"";
    return '<li class="flow-entry'+(reader?' with-reader':'')+'">'+reader+'<button type="button" class="node '+h(view)+(row.id===app.node?" selected":"")+
      '" data-action="node" data-value="'+h(row.id)+'"><span class="node-icon '+h(kind)+'" aria-hidden="true">'+h(nodeIcons[row.action]||"·")+
      '</span><span><span class="node-title">'+h(row.title)+'</span>'+
      (provider?'<span class="node-provider">'+h(provider)+
        (suggestion?' <span class="suggest-tag" title="'+h(suggestion.label)+'">Suggest</span>':"")+'</span>':"")+
      '<span class="node-detail" title="'+h(after||row.note||row.description)+'">'+h(after||row.note||row.description)+'</span></span>'+
      (editing?'<small>'+String(rows.indexOf(row)+1).padStart(2,"0")+'</small>':statusIcon(view,undefined,true))+'</button></li>';
  }).join("")+'</ul></li>').join("");
  const pipeline='<section class="panel"><header class="panel-head"><div><h2>'+ (editing?"Chỉnh quy trình":"Sơ đồ quy trình")+'</h2>'+
    '</div>'+tools+'</header><div class="flow-board"><ol class="flow-nodes">'+nodes+'</ol></div><div id="flow-activity" class="activity"></div></section>';
  let inspector;
  if (!node) {
    inspector='<section class="panel inspector"><div class="studio-body">'+empty("Chọn một bước","Mở studio để xem công việc của bước.")+'</div></section>';
  } else {
    const view=editing?"":visibleState(node);
    const index=rows.findIndex(row=>row.id===node.id)+1;
    const configured=editing||app.tab==="config";
    const logging=!editing && app.tab==="log";
    const draft=configured&&!editing?configDrafts.get(configKey()):null;
    const currentData=editing ? {...app.data,flows:{...app.data.flows,[storedScope()]:app.edit}} : app.data;
    const hasSubtasks=["read","write","review","art",...imageCreation,...imageApproval].includes(node.action) ||
      (node.action==="voice" && node.settings.voiceMode!=="manual");
    const toolsForStep=editing ? '<div class="actions">'+button("↑","move-step","small","-1",index===1)+
      button("↓","move-step","small","1",index===rows.length)+button("Xóa","remove-step","small danger","",
         rows.length===1||app.scope==="2"&&scriptActions.includes(node.action)||visual&&node.action!=="ai"&&node.action!=="manual")+"</div>":
      (node.action==="handoff"||imageApproval.includes(node.action))?"":button(hasSubtasks?"▷ Chạy tất cả":"▷ Chạy bước","run-step","small",node.id,
        runBlocked || waitingForChapter || view==="blocked");
    const activeMessage=flowJob?.scope===storedScope() && flowJob.step===node.id && flowJob.state==="waiting";
    const waitingMessage=activeMessage && (!flowJob.reviewHold||flowJob.reviewHold.revision===app.data.reviewRevision)
      ?flowJob.message:node.message;
    const summary=!configured && waitingMessage && ["waiting","blocked"].includes(view) ?
      callout(node.action==="approve-script" && app.data.canApproveManually && view==="blocked" ?
        "Bạn có thể chạy Kiểm định hoặc duyệt thủ công sau khi tự xem." : waitingMessage,view==="blocked"?"info":""):"";
    const draftRepair=app.data.scriptRepairs?repairDraft():null;
    const repairs=node.action==="approve-script" && app.panel==="step" && !configured && !logging
      ? appliedRepairEditor(app.boot,app.data.appliedRepairs||[],app.ui.appliedRepair)+
        (draftRepair?repairEditor(app.boot,app.data,draftRepair,working):"") : "";
    const gatePrompt=!configured && node.prompt && ["approve-script","approve-characters","approve-sets","gemini","approve-video"].includes(node.action)
      ? '<details><summary>Yêu cầu của bước</summary><p class="prose">'+h(node.prompt)+'</p></details>' : "";
    inspector='<section class="panel inspector" id="inspector"><header class="panel-head"><div>'+
      '<span class="inspector-index">Bước '+String(index).padStart(2,"0")+'</span><h2>'+h(node.title)+'</h2></div>'+toolsForStep+'</header>'+
      (!editing?'<div class="inspector-tabs">'+Object.entries({studio:"Studio",config:"Cấu hình bước",log:"Nhật ký"}).map(([tag,title])=>
        '<button type="button" class="'+(app.tab===tag?"selected":"")+'" data-action="tab" data-value="'+tag+
        '" aria-pressed="'+(app.tab===tag)+'">'+h(title)+'</button>').join("")+'</div>':"")+
      '<div class="studio-body">'+(logging?'<section id="step-log-detail" aria-label="Nhật ký của bước"></section>':
        configured?stepForm(currentData,app.models,app.geminiModels,draft?.value??node,storedScope(),editing,
          providerSuggestion(draft?.value??node),app.geminiAccount):
        '<div id="step-summary"></div>'+summary+gatePrompt+
          (node.action==="write"&&!app.data.batchPreviews?.write?editorialDetails(app.data.editorial):"")+
          stepStudio(app.boot,app.data,app.ui,node,repairs,draftRepair?.issue?.id)+
          (node.action==="approve-script"?chapterHandoff(app.data,{sources:true}):""))+'</div></section>';
  }
  const panel=editing?inspector:presentWorkbench(inspector,working);
  return heading+tabs+productionTabs+
    (waitingForChapter&&!editing?callout("Chờ Chương "+waitingForChapter+" bàn giao nội dung trước khi chạy kịch bản.","info"):"")+
    (app.scope==="2"&&!editing&&app.data.handoffSources?.some(row=>row.stale)&&node?.action!=="approve-script"?
      callout("Nguồn nối mạch đã thay đổi. Mở Duyệt kịch bản để đối chiếu bản bàn giao đã dùng.","info"):"")+
    '<div class="flow-layout">'+pipeline+panel+'</div>'+
    (app.scope==="1"&&!editing?'<section class="panel studio-body stack"><h2>Bàn giao theo chương</h2>'+
      '<div id="chapter-handoffs"></div></section><section class="stack" id="cluster-runs" aria-label="Tiến độ cụm chương"></section>':'');
}

function presentWorkbench(inspector,working) {
  const menu='<nav class="workbench-tabs" aria-label="Panel bên phải">'+Object.entries(panelNames).map(([id,label])=>
    '<button type="button" class="workbench-tab'+(app.panel===id?" selected":"")+'" data-action="panel" data-value="'+id+
    '" aria-pressed="'+(app.panel===id)+'">'+h(label)+'</button>').join("")+'</nav>';
  const current=editorDrafts();
  const selectors={
    step:()=>inspector,
    source:()=>sourceEditor(app.data,current.source,working),
    script:()=>scriptEditor(app.boot,app.data,app.ui,current.script,working,current.writing),
    chat:()=>presentChat(),
  };
  return '<aside class="panel workbench" aria-label="Studio chương">'+menu+
    '<div class="workbench-inner">'+selectors[app.panel]()+'</div></aside>';
}

function presentTrash() {
  const rows=app.trash;
  const list=rows.map(row=>'<article class="trash-row"><div><h2>'+h(row.title)+'</h2><p>'+
    h(row.chapters+" chương · "+localDate(row.deleted_at))+'</p></div><div class="actions">'+
    button("Khôi phục","restore-project","small",row.id)+
    button("Xóa vĩnh viễn","purge-project","small danger",row.id)+'</div></article>').join("");
  const videos=app.videoTrash.map(row=>'<article class="trash-row"><div><h2>'+h("Tập "+row.chapter+" · "+row.title)+
    '</h2><p>'+h(row.storyTitle+" · Xuất "+localDate(row.date,true)+" · Đưa vào thùng rác "+localDate(row.deletedAt))+
    '</p></div><div class="actions">'+button("Khôi phục video","restore-video","small",row.story+"/"+videoKey(row))+
    '</div></article>').join("");
  return pageHeader("Thùng rác","Dự án và video đã xóa")+
    '<div class="stack trash-sections"><h2>Video</h2>'+
    (videos?'<div class="panel trash-list">'+videos+'</div>':'<p class="muted">Thùng rác video trống.</p>')+
    '<h2>Dự án</h2>'+(list?'<div class="panel trash-list">'+list+'</div>':'<p class="muted">Thùng rác dự án trống.</p>')+'</div>';
}

const videoKey = item => item.chapter+":"+item.id;

function libraryGroups() {
  const grouped=new Map();
  const versions=[...app.library].sort((a,b)=>b.date-a.date||a.id.localeCompare(b.id));
  for (const row of versions) {
    if (!grouped.has(row.chapter)) grouped.set(row.chapter,[]);
    grouped.get(row.chapter).push(row);
  }
  return [...grouped].sort(([a],[b])=>app.libraryOrder==="asc"?a-b:b-a)
    .filter(([chapter])=>!app.libraryEpisode||String(chapter)===app.libraryEpisode)
    .map(([chapter,rows])=>[chapter,app.libraryMode==="latest"?rows.slice(0,1):
      app.libraryMode==="older"?rows.slice(1):rows,rows[0]])
    .filter(([,rows])=>rows.length);
}

function presentLibrary() {
  const project=currentProject();
  const groups=libraryGroups();
  const result=groups.flatMap(([,rows])=>rows);
  const video=result.find(item=>videoKey(item)===app.libraryChoice) || result.find(item=>item.state!=="history") || result[0];
  const count=app.librarySelected.size;
  const episodes=[...project.chapters].sort((a,b)=>a.number-b.number);
  const filters='<div class="panel library-controls">'+
    '<label class="field"><span>Lọc tập</span><select id="library-episode" aria-label="Lọc tập">'+option("","Tất cả các tập",app.libraryEpisode)+
    episodes.map(row=>option(row.number,"Tập "+row.number+" · "+row.title,app.libraryEpisode)).join("")+'</select></label>'+
    '<label class="field"><span>Phiên bản</span><select id="library-mode" aria-label="Phiên bản">'+
    [["all","Tất cả phiên bản"],["latest","Chỉ hiện bản mới nhất"],["older","Ẩn bản mới nhất"]]
      .map(([key,label])=>option(key,label,app.libraryMode)).join("")+'</select></label>'+
    button(app.libraryOrder==="asc"?"Tập tăng dần ↑":"Tập giảm dần ↓","library-sort","small")+
    button("Chuyển vào Thùng rác"+(count?" ("+count+")":""),"trash-selected-videos","small danger","",!count)+
    (count?button("Bỏ chọn","clear-video-selection","small"):"")+'</div>';
  const groupHTML=groups.map(([chapter,rows,latest])=>{
    const chapterVideos=app.library.filter(row=>row.chapter===chapter);
    const selected=chapterVideos.every(row=>app.librarySelected.has(videoKey(row)));
    const cards=rows.map(row=>'<article class="panel library-card'+(videoKey(row)===videoKey(video)?" selected":"")+'">'+
      '<button type="button" class="library-open" data-action="library-video" data-value="'+h(videoKey(row))+
      '" aria-label="'+h("Xem tập "+row.chapter+" · "+localDate(row.date,true))+'"><div class="video-shell">'+
      (row.poster?'<img src="'+h(row.poster)+'" alt="" loading="lazy">':"▶")+'</div></button>'+
      '<footer><div class="media-title">'+statusIcon(row.state)+'<small>'+h(localDate(row.date,true))+'</small>'+
      (row===latest?'<small class="label">Mới nhất</small>':"")+'</div><div class="media-title">'+
      '<label class="inline-check"><input type="checkbox" data-video-key="'+h(videoKey(row))+'"'+
      (app.librarySelected.has(videoKey(row))?" checked":"")+'> Chọn video</label>'+
      button("Xóa video","trash-one-video","small danger",videoKey(row))+'</div></footer></article>').join("");
    return '<section class="library-episode stack"><div class="media-title"><h2>'+h("Tập "+chapter+" · "+latest.title)+'</h2>'+
      button(selected?"Bỏ chọn cả tập":"Chọn cả tập","select-episode","small",chapter)+'</div><div class="library-grid">'+cards+'</div></section>';
  }).join("");
  const player=video?'<section class="panel library-player">'+videoPlayer(video)+'<div class="stack"><h2>'+
    h("Tập "+video.chapter+" · "+video.title)+'</h2><div>'+statusIcon(video.state)+'</div><p class="muted">'+
    h(localDate(video.date,true))+'</p>'+videoButtons(video)+'</div></section>':"";
  return pageHeader("Thư viện video",project.title+" · "+app.library.length+" phiên bản")+filters+player+
    (groupHTML||empty("Chưa có video trong bộ lọc","Thay đổi bộ lọc để xem các phiên bản khác."));
}

function presentChat() {
  const node=currentNode();
  const working=live(currentChatJob());
  const contextLabel="Flow "+app.scope+(node?" · "+node.title:"");
  const history=app.data.chat.map(msg=>'<article class="message '+h(msg.role)+'"><strong>'+h(msg.role==="user"?"Bạn":msg.model||"Codex")+
    '</strong>'+h(msg.text)+'</article>').join("");
  const canRun=node && node.action!=="handoff" && visibleState(node)!=="blocked";
  const lists=app.data.chats??[];
  const picker=lists.length?'<div class="chat-picker"><label class="field"><span>Cuộc chat</span>'+
    '<select id="chat-picker">'+lists.map(row=>option(row.id,row.title+
      (live(app.chatJobs.get(row.id))?" · Đang chạy":""),app.chatId)).join("")+'</select></label></div>':"";
  return '<header class="panel-head chat-head"><div><h2>Chat AI</h2><p id="chat-context">'+h(contextLabel)+'</p></div>'+
    '<div class="actions">'+button("Chat mới","new-chat","small subtle")+
    (app.chatId?button("Xóa chat","delete-chat","small danger",app.chatId,working):"")+'</div></header>'+picker+
    '<div class="chat-settings">'+modelFields(app.models,app.chatSettings,"chat",app.data.defaults)+'</div>'+
    '<div class="chat-messages" id="messages">'+(history||'<p class="muted chat-empty">Hỏi về chương hoặc gửi chỉ dẫn cho một bước.</p>')+
    '<div class="chat-live" id="chat-live" aria-live="polite"></div></div><div id="chat-run-status" aria-live="polite"></div>'+
    '<div class="activity" id="chat-usage"></div>'+
    '<form class="chat-compose" data-form="chat"><label class="field"><span>Tin nhắn</span><textarea name="message" id="chat-message" maxlength="10000" placeholder="Giữ đúng cách xưng hô của nhân vật">'+
    h(chatDrafts.get(chatKey())||"")+'</textarea></label><div class="actions">'+
    '<button class="button primary" data-chat-idle'+(working?" disabled":"")+'>Gửi tin</button>'+
    button("Chạy bước đang chọn","run-from-chat","small","step",!canRun||live(app.flowJob))+
    button("Chạy Flow "+app.scope,"run-from-chat","small","all",live(app.flowJob))+
    '</div></form>';
}

function keepField(root) {
  const field=document.activeElement;
  if (!root?.contains(field) || !field.matches("textarea,input:not([type=file]),select")) return null;
  let selector;
  if (field.id) selector="#"+CSS.escape(field.id);
  else if (field.dataset.scriptKey) {
    selector='[data-script-key="'+field.dataset.scriptKey+'"]'+
      (field.dataset.line===undefined?":not([data-line])":'[data-line="'+field.dataset.line+'"]')+
      (field.dataset.cast===undefined?":not([data-cast])":'[data-cast="'+field.dataset.cast+'"]');
  }
  return selector?{selector,start:field.selectionStart,end:field.selectionEnd}:null;
}
function render() {
  if (!app.boot) return;
  nav();
  const box=$("#workspace");
  const previous=box.querySelector(".workbench-inner");
  const panelKey=chapterKey()+":"+app.panel+(app.panel==="chat"?":"+app.chatId:"");
  const samePanel=previous && box.dataset.panelKey===panelKey;
  const panelScroll=samePanel?previous.scrollTop:0;
  const listScroll=box.dataset.panelKey===panelKey?box.querySelector(".flow3-scenes")?.scrollTop:0;
  const findingsScroll=samePanel?previous.querySelector(".review-item")?.closest(".review-list").scrollTop:0;
  const focus=samePanel?keepField(previous):null;
  const opened=[...box.querySelectorAll("details[data-preview-part][open]")].map(detail=>detail.dataset.previewPart);
  const playback=samePanel?[...box.querySelectorAll("audio[src],video[src]")].map(media=>({
    src:media.getAttribute("src"), time:media.currentTime, playing:!media.paused, volume:media.volume,
    muted:media.muted, rate:media.playbackRate,
  })).filter(media=>media.time || media.playing):[];
  const oldMessages=samePanel?$("#messages"):null;
  const scrollChat=oldMessages&&oldMessages.scrollHeight-oldMessages.scrollTop-oldMessages.clientHeight>80?
    oldMessages.scrollTop:null;
  if (app.page==="trash") {
    box.innerHTML=presentTrash();
  } else if (app.page==="usage") {
    box.innerHTML=pageHeader("Nhật ký token","Theo dõi thời lượng và token theo lượt chạy",
      button("Làm mới","usage-refresh"))+usagePage(app.usage,app.usageFilters,app.boot.projects);
  } else if (!app.story) {
    box.innerHTML=pageHeader("Dự án truyện","")+empty("Tạo dự án đầu tiên","Nhập một truyện để mở ba flow của Studio.")+button("Thêm dự án","new-project","primary");
  } else if (app.page==="library") {
    box.innerHTML=presentLibrary();
  } else if (!app.data && app.chapter) {
    const project=currentProject();
    const target=project.chapters.find(row=>row.number===app.chapter);
    const subtitle="Chương "+String(app.chapter).padStart(2,"0")+(target?" · "+target.title:"");
    box.innerHTML=pageHeader(project.title,subtitle)+scopeTabs(false)+
      (app.viewError?'<div class="stack" role="alert">'+callout(app.viewError,"error")+
        '<div>'+button("Tải lại chương","retry-chapter","primary",app.chapter)+'</div></div>':
        '<div class="chapter-loading" role="status" aria-busy="true">Đang tải '+h(subtitle)+'…</div>');
  } else if (!app.data) {
    box.innerHTML=pageHeader(currentProject().title,"Chưa có chương")+empty("Nhập chương truyện","Dùng văn bản tiếng Việt hoặc tệp TXT.")+button("Nhập chương","new-chapter","primary");
  } else {
    box.innerHTML=presentFlow();
  }
  box.dataset.panelKey=panelKey;
  refreshRepairComparison(true);
  refreshFlowBoard();
  refreshActivity();
  for (const detail of box.querySelectorAll("details[data-preview-part]")) {
    if (opened.includes(detail.dataset.previewPart)) detail.open=true;
  }
  for (const media of box.querySelectorAll("audio[src],video[src]")) {
    const last=playback.find(row=>row.src===media.getAttribute("src"));
    if (!last) continue;
    media.volume=last.volume;
    media.muted=last.muted;
    media.playbackRate=last.rate;
    media.currentTime=last.time;
    if (last.playing) media.play().catch(()=>{});
  }
  if (panelScroll && box.querySelector(".workbench-inner")) box.querySelector(".workbench-inner").scrollTop=panelScroll;
  const list=box.querySelector(".flow3-scenes");
  if (list && listScroll) list.scrollTop=listScroll;
  const findings=box.querySelector(".workbench-inner .review-item")?.closest(".review-list");
  if (findings && findingsScroll) findings.scrollTop=findingsScroll;
  if (app.panel==="chat" && $("#messages")) $("#messages").scrollTop=scrollChat??$("#messages").scrollHeight;
  const field=focus?box.querySelector(".workbench-inner "+focus.selector):null;
  if (field && field.getClientRects().length) {
    field.focus({preventScroll:true});
    if (Number.isInteger(focus.start)) field.setSelectionRange(focus.start,focus.end);
  }
  if ($("#repair-progress")) {
    const draft=repairDraft();
    if (!draft.starting && !live(app.flowJob) && app.flowJob?.repairReviewRevision!==app.data.reviewRevision &&
      !draft.error && !app.repairJob && app.data.scriptRepairs.automatic.length) {
      void startScriptRepairs();
    }
  }
}

function imageBatchProgress(job) {
  const progress=job.value;
  if (!progress?.total) return live(job)?'<p class="label">Đang xếp lượt xử lý ảnh…</p>':"";
  const title=job.passageOnly?"Đoạn đã chọn":({create:"Tạo ảnh",audit:"Kiểm định ảnh",repair:"Sửa và kiểm định ảnh",auto:"Tất cả ảnh chương"}[progress.operation]||"Xử lý ảnh");
  const count='<p class="label">'+h(title+" · Hoàn tất "+progress.completed+"/"+progress.total)+'</p>';
  if (!live(job)) return count;
  const stages=[["Đang tạo",progress.generating],["Đang kiểm định",progress.reviewing]];
  const running=stages.filter(([,ids])=>ids?.length).map(([label,ids])=>
    '<p>'+h(label+" ("+ids.length+"/5) · "+ids.join(", "))+'</p>').join("");
  return count+(running||(progress.current?'<p>'+h(progress.current)+'</p>':""));
}
function activeFeedback(job) {
  if (!job) return "";
  const state=live(job)?"running":job.state;
  const message=job.message? callout(job.message,state==="error"?"error":state==="waiting"?"":"info"):"";
  const logs=job.logs?.length ? '<div class="step-log">'+job.logs.slice(-5).map(msg=>'<span>'+h(msg)+'</span>').join("")+'</div>':"";
  const progress=job.value;
  const units={read:"đoạn đã đọc",write:"đoạn đã viết",review:"đoạn đã kiểm định",repair:"đoạn đã xử lý",
    art:"nhóm prompt",voice:"lượt giọng",render:"cảnh đã ráp",image:"ảnh",images:"ảnh"};
  const unit=units[progress?.type];
  const counted=job.imageBatch||progress?.generating||progress?.reviewing?imageBatchProgress(job):
    unit?'<p class="muted">'+h(progress.completed+"/"+progress.total+" "+unit+(progress.current?" · "+progress.current:""))+'</p>':"";
  return '<div class="media-title">'+statusIcon(state)+
    (job.ended?'<small>'+h(localDate(job.ended))+'</small>':"")+stopButtons(job)+'</div>'+counted+message+usageHTML(job)+logs;
}
function refreshStepDetails() {
  const log=$("#step-log-detail");
  const summary=$("#step-summary");
  const node=currentNode();
  if (!node || (!log && !summary)) return;
  const status=visibleState(node);
  const latest=stepRun(node);
  if (log) log.innerHTML=stepLog(node,status,latest);
  if (summary) {
    const start=latest?.started;
    const model=latest?.models?.join(", ");
    summary.innerHTML=statusIcon(status)+
      (start?'<small class="muted"'+(!latest.ended?' data-step-clock="'+h(start)+'"':"")+'>'+
        h(durationText(Math.max(0,(latest.ended??Date.now()/1000)-start)))+'</small>':"")+
      (model?'<small class="muted">'+h(model)+'</small>':"");
  }
}
function refreshRepairProgress() {
  const box=$("#repair-progress");
  if (!box) return;
  const draft=repairDraft();
  const job=app.repairJob;
  const run=$("#repair-guidance-panel [data-action='request-repair']");
  if (run) run.disabled=draft.starting || live(app.flowJob) || live(job);
  if (live(app.flowJob)) {
    box.innerHTML='<p class="muted">Đang chờ lượt chạy flow kết thúc.</p>';
  } else if (draft.starting || live(job)) {
    const progress=job?.value;
    const label=progress?"Đang tạo đề xuất · "+progress.completed+"/"+progress.total+" đoạn":"Đang tạo đề xuất sửa…";
    box.innerHTML='<div class="media-title">'+statusIcon("running")+'<p class="muted">'+h(label)+'</p></div>'+usageHTML(job)+
      (job?.logs?.length?'<p class="muted">'+h(job.logs.at(-1))+'</p>':"")+stopButtons(job);
  } else {
    const {automatic}=app.data.scriptRepairs;
    const stopped=draft.error || (canResumeJob(job)?job.message:"");
    const retry=automatic.length?button(stopped?"Thử lại các cảnh có lỗi":"Tạo đề xuất cho các cảnh có lỗi","request-repair","small"):"";
    box.innerHTML=(stopped?callout(stopped,job?.state==="cancelled"?"info":"error"):"")+
      (retry?'<div class="actions">'+retry+'</div>':"");
  }
}
function refreshRepairActions() {
  const apply=$("#repair-apply");
  if (!apply) return;
  const draft=repairDraft();
  const rows=repairRows(app.data,draft);
  const count=rows.filter(row=>row.selected).length;
  apply.disabled=!count || live(app.flowJob) || !!apply.form.dataset.submitting;
  apply.textContent="Áp dụng nhóm"+(count?" ("+count+")":"");
  const current=rows.find(row=>row.id===draft.scene);
  const include=$("#repair-include");
  include.checked=!!current?.selected;
  include.disabled=!current?.changed;
  $("#repair-apply-scene").disabled=!current?.changed || live(app.flowJob) || !!apply.form.dataset.submitting;
  if (current?.edit) $("#repair-edit-label").textContent="Bản bạn đang sửa";
}
function repairFieldKey(field) {
  const {line,cast,scriptKey}=field.dataset;
  if (line!==undefined) return "lines."+(Number(line)+1)+"."+scriptKey;
  if (cast!==undefined) return "cast."+(Number(cast)+1)+"."+scriptKey;
  return scriptKey;
}
function refreshRepairComparison(placeFields=false) {
  const target=$("#repair-comparison");
  if (!target) return;
  const draft=repairDraft();
  const pick=selectedRepair(draft);
  if (!pick) return;
  const issue=draft.issue;
  const open=target.querySelector("details")?.open;
  const comparison=repairComparison(app.boot,pick,issue);
  target.innerHTML=comparison.html;
  $("#repair-original-excerpt").innerHTML=comparison.preview;
  if (open && target.querySelector("details")) target.querySelector("details").open=true;
  const mainFields=$("#repair-focused-fields");
  document.querySelectorAll('[data-form="script-repairs-apply"] [data-script-key]').forEach(field=>{
    const key=repairFieldKey(field);
    const label=field.closest(".field");
    const caption=comparison.focused.get(key);
    label.classList.toggle("repair-field-focus",!!caption);
    label.classList.toggle("repair-field-changed",comparison.changed.has(key));
    if (placeFields && caption) {
      label.firstElementChild.textContent=caption;
      mainFields.append(label);
    }
  });
  if (placeFields) {
    const allFields=$("#repair-all-fields");
    allFields.open=!mainFields.childElementCount;
    if (mainFields.childElementCount) allFields.querySelector("summary").textContent="Các trường khác của cảnh";
  }
}
function revealRepair(target) {
  target?.focus({preventScroll:true});
  target?.scrollIntoView({block:"start",inline:"nearest"});
}
async function startScriptRepairs(sceneId="") {
  const draft=repairDraft();
  if (draft.starting || live(app.flowJob) || live(app.repairJob)) return;
  const pick=sceneId?selectedRepair(draft):null;
  if (sceneId && pick?.id!==sceneId) throw Error("Mở lại cảnh cần sửa trước khi chạy AI.");
  const edit=JSON.stringify(pick?.edit);
  const input=pick?{issueNumber:draft.issue?.number, guidance:$("#repair-guidance")?.value||"",sceneDraft:pick.edit}:{};
  const origin=chapterKey();
  draft.starting=true;
  draft.error="";
  refreshRepairProgress();
  try {
    const result=await action("script-repairs",{reviewRevision:draft.revision,sceneId,...input});
    if (result.job && pick) draft.manualRequest={scene:pick.id,job:result.job.id,edit};
    if (chapterKey()===origin && app.data?.reviewRevision===draft.revision) {
      if (result.job) {
        syncRepairDraft(app.data);
        applyJob(result.job);
      }
      else await loadView();
    }
  } catch (error) {
    draft.error=error.message;
  } finally {
    draft.starting=false;
    if (chapterKey()===origin) refreshRepairProgress();
  }
}
function canRepairImage(item) {
  const quality=item.quality;
  return item.status==="Chờ duyệt" && quality?.checked && !quality.error &&
    quality.repairScope!=="FIX_BASE_ASSET" && quality.issues.length && quality.prompt?.trim();
}
function imageBatchItems(kind, action) {
  // Use image jobs, not scene groups. Several groups can share one background.
  return app.data.images.filter(item=>{
    if (item.kind!==kind) return false;
    if (item.directorLocked && ["image-run-all","image-repair-all"].includes(action)) return false;
    if (action==="image-run-all") return ["Chờ ảnh","Cần tạo lại"].includes(item.status);
    if (action==="image-approve-all") return imageBatchApprovable(item);
    if (action==="image-audit-all") return item.status==="Chờ duyệt" && (!item.quality?.checked || item.quality.error);
    return action==="image-repair-all" && canRepairImage(item);
  });
}
function selectImage(item) {
  if (!item) return;
  app.ui.imageSelections??={};
  app.ui.imageSelections[item.kind]=item.id;
  if (item.kind==="background") {
    const groups=app.data.sceneGroups.filter(group=>group.background===item.id);
    if (!groups.some(group=>group.id===app.ui.sceneGroup)) app.ui.sceneGroup=groups[0]?.id;
  }
  render();
}

function showReader(id) {
  const state=currentFlow3();
  const opening=state.tab!=="reader";
  state.tab="reader";
  if (id) state.reading=id;
  render();
  const reader=$(".chapter-reader");
  if (reader && (opening || reader.getBoundingClientRect().bottom>innerHeight ||
      reader.getBoundingClientRect().top<$(".studio-header").offsetHeight)) {
    reader.scrollIntoView({block:"start"});
  }
}

async function openReaderEdit(choice, draft={}) {
  const [op,id]=choice.split("|"), key=chapterKey(), rev=app.data.artRevision;
  const row=app.data.reader?.frames?.find(r=>r.id===id);
  if (!row || !app.data.readerEnabled) throw Error("Chờ chốt xong ảnh của chương.");
  const versions=op==="delete"?[]:await request("/api/reader-versions?"+query(context({id:row.base})));
  if (key!==chapterKey()||app.data.artRevision!==rev) return;
  const title={replace:"Thay ảnh",insert:"Chèn ảnh",delete:"Xóa ảnh"}[op];
  const tokens=row.text.trim().split(/\s+/);
  const split=op==="insert"?field("Vị trí ảnh mới",'<select name="place">'+option("after","Sau ảnh này",draft.before?"before":"after")+
    option("before","Trước ảnh này",draft.before?"before":"after")+'</select>')+
    field("Điểm chuyển giữa hai ảnh",'<select name="cut">'+tokens.slice(1).map((_,i)=>option(i+1,
      tokens.slice(Math.max(0,i-3),i+1).join(" ")+"  |  "+tokens.slice(i+1,i+5).join(" "),draft.cut||row.cut)).join("")+'</select>'):"";
  const pick=versions.length?'<details class="reader-versions"'+(draft.variant?" open":"")+'><summary>Phiên bản đã lưu · '+versions.length+'</summary>'+
    '<div class="reader-grid">'+versions.map((v,i)=>'<label><img src="'+h(v.image)+'" loading="lazy" alt="">'+
    '<span><input type="radio" name="variant" value="'+h(v.file)+'"'+(draft.variant===v.file?' checked':'')+'>'+
    (v.image===row.image?"Đang dùng":draft.variant===v.file?"AI vừa tạo":"Bản "+(versions.length-i))+'</span></label>').join("")+'</div>'+
    '<button class="button primary" type="submit" value="version">Áp dụng phiên bản</button></details>':"";
  const source=op==="delete"?field("Chuyển nguyên lời và thời lượng sang",'<select name="receive">'+
    (row.previous?option("previous","Ảnh trước","previous"):"")+(row.following?option("next","Ảnh sau",row.previous?"":"next"):"")+
    '</select>')+'<button class="button primary" type="submit" value="delete">Xóa khỏi bản dựng</button>':
    '<label><input name="anchor" type="checkbox"'+(draft.anchor?" checked":"")+'> Dùng ảnh mới làm mốc cho chương sau</label>'+
    pick+'<div class="reader-input">'+field("Ảnh từ máy",'<input type="file" name="file" accept=".png,.jpg,.jpeg,.webp">')+
      '<button type="submit" value="upload" class="button">Áp dụng tệp</button></div>'+
    field("Yêu cầu cho ChatGPT qua 9Router",'<textarea name="instruction" rows="3" maxlength="8000" placeholder="Mô tả phần cần sửa hoặc khoảnh khắc cần chèn">'+h(draft.instruction||"")+'</textarea>')+
    '<div class="actions">'+(op==="replace"?'<button class="button" value="patch" type="submit">AI sửa ảnh</button>':"")+
    '<button class="button" value="generate" type="submit">AI tạo ảnh mới</button></div>'+
    '<small>AI lưu ảnh đề xuất trong Phiên bản. Bạn chọn áp dụng sau khi xem. Ảnh tự chọn sẽ vào bản dựng ngay, không kiểm định lại.</small>';
  showDialog(title+" · "+id,'<form class="stack" data-form="reader-editor" data-id="'+h(id)+'" data-op="'+op+
    '" data-chapter-key="'+h(key)+'" data-revision="'+h(rev)+'">'+
    '<div class="reader-anchor"><img alt="" src="'+h(row.image)+'"><div>'+h(row.text)+'</div></div>'+
    (row.affected.length?'<small>Các khung dùng mốc gốc vẫn được giữ nguyên · '+h(row.affected.join(", "))+'</small>':"")+
    split+source+'</form>');
}

async function applyReaderEdit(form,values,method) {
  const key=chapterKey(), {id,op,revision}=form.dataset;
  if (form.dataset.chapterKey!==key || revision!==app.data.artRevision) throw Error("Bản dựng đã đổi. Mở lại ảnh cần sửa.");
  const body={id,action:op,revision,before:values.place==="before",anchor:!!values.anchor,
    toNext:values.receive==="next",cut:Number(values.cut||0)};
  let result;
  if (method==="upload") {
    if (!values.file?.size || values.file.size>48*1024*1024) throw Error("Chọn một tệp ảnh tối đa 48 MB.");
    result=await request("/api/upload?"+query(context({...body,kind:"reader",name:values.file.name,
      before:body.before?"1":"0",anchor:body.anchor?"1":"0"})),{body:values.file,raw:true});
  } else if (method==="generate"||method==="patch") {
    const proposal={...body,patch:method==="patch",instruction:values.instruction.trim()};
    if (!proposal.instruction) throw Error("Nhập yêu cầu cho AI.");
    const job=await action("reader-ai",proposal);
    if (chapterKey()!==key) return;
    currentFlow3().proposal={...proposal,job:job.id};
    modal.close();
    applyJob(job);
    notice("Đang tạo đề xuất. Bản dựng vẫn giữ nguyên.");
    return;
  } else {
    if (method!=="delete"&&!values.variant) throw Error("Chọn phiên bản cần áp dụng.");
    result=await action("reader-edit",{...body,file:values.variant});
  }
  if (chapterKey()!==key) return;
  modal.close();
  await loadView();
  if (chapterKey()===key) showReader(result.id);
}

function browseAssets(url) {
  const images=new Map();
  for (const img of document.querySelectorAll("#asset-list .gallery-sample img")) {
    const title=img.closest("article")?.querySelector("h4,strong,b")?.textContent;
    if (!images.has(img.src)) images.set(img.src,[title,img.alt].filter(Boolean).join(" · "));
  }
  if (!images.size) return notice("Chưa có ảnh tài sản để xem.");
  const current=images.has(url)?url:images.keys().next().value;
  showDialog("Tài sản của chương",'<section class="asset-viewer">'+
    imagePager([...images.keys()],current,"asset-browse","Chuyển ảnh tài sản")+
    '<figure><a href="'+h(current)+'" target="_blank" rel="noopener"><img src="'+h(current)+'" alt="'+h(images.get(current))+'"></a>'+
    '<figcaption>'+h(images.get(current))+'</figcaption></figure></section>');
}
function hasImagePromptDraft(item) {
  const draft=app.ui.imagePrompts?.get(item.id);
  return draft!==undefined && draft.value.trim()!==item.prompt;
}
function chapterImagePlan() {
  const {images,chapterReferences=[],sceneGroups=[]}=app.data;
  const approvedCast=new Set(chapterReferences.map(ref=>ref.character_id));
  const pending=images.filter(item=>item.status!=="Đã duyệt" && !item.extraReference &&
    !(item.kind==="reference" && item.status!=="Cần tạo lại" && approvedCast.has(item.character_id)));
  const edits=pending.filter(item=>canRepairImage(item) && imageRepairText(app.ui,item)!==item.quality.prompt);
  const dirty=images.find(hasImagePromptDraft);
  const blank=edits.find(item=>!imageRepairText(app.ui,item).trim());
  const group=sceneGroups.find(row=>{
    const draft=app.ui.sceneDrafts?.get(row.id);
    return draft && (draft.variant!==(row.variant||"") || draft.staging!==row.staging);
  });
  const otherJob=app.activeJobs.some(job=>job.story===app.story && ["cluster","flow","image","research"].includes(job.kind) &&
    job.id!==app.imageJob?.id && job.id!==app.flowJob?.id && job.id!==app.researchJob?.id);
  const blocked=!images.length?"Chạy Chuẩn bị tạo hình để lập danh sách ảnh.":
    !pending.length?"Đã duyệt đủ ảnh cần cho chương.":
    dirty?"Lưu prompt ảnh "+dirty.id+" trước khi chạy cả chương.":
    group?"Lưu bố trí cảnh "+group.location+" trước khi chạy cả chương.":
    blank?"Nhập prompt sửa cho "+blank.id+" trước khi chạy cả chương.":
    otherJob||live(app.researchJob)?"Chờ tác vụ của bộ truyện hoàn tất.":"";
  return {blocked,edits,dirty,group,otherJob};
}
function refreshChapterImageControls() {
  const control=$('[data-action="image-auto-all"]');
  if (!control||!app.data) return;
  const {blocked}=chapterImagePlan();
  control.disabled=!!blocked||live(app.flowJob)||live(app.imageJob)||!!app.ui.startingImages;
  const note=$("#image-auto-note");
  if (note.textContent!==blocked) note.textContent=blocked;
  note.hidden=!blocked;
}
function refreshImageControls() {
  refreshChapterImageControls();
  const pane=$("#image-workbench");
  if (!pane) return;
  const item=app.data.images.find(row=>row.id===app.ui.image);
  if (!item) return;
  const dirty=hasImagePromptDraft(item);
  const locked=imageLocked(item);
  const busy=live(app.flowJob)||live(app.imageJob)||!!app.ui.startingImages;
  const batches=Object.fromEntries(Object.keys(imageBatchLabels).map(action=>[action,imageBatchItems(item.kind,action)]));
  const pending=batches["image-run-all"];
  const regenerate=pending.filter(row=>row.status==="Cần tạo lại").length;
  const held=app.data.images.filter(row=>row.kind===item.kind && imageLocked(row)).length;
  const flags=app.data.images.filter(row=>row.kind===item.kind && row.status==="Chờ duyệt" && !imageBatchApprovable(row)).length;
  const dirtyBatch=Object.values(batches).some(items=>items.some(hasImagePromptDraft));
  const repairs=batches["image-repair-all"];
  const emptyRepairs=repairs.filter(row=>!imageRepairText(app.ui,row).trim());
  for (const [action,items] of Object.entries(batches)) {
    const control=pane.querySelector('[data-action="'+action+'"]');
    control.disabled=busy || !items.length || items.some(hasImagePromptDraft) || (action==="image-repair-all" && !!emptyRepairs.length);
    control.classList.toggle("primary",items.length>0 && action===(pending.length?"image-run-all":
      batches["image-audit-all"].length?"image-audit-all":repairs.length?"image-repair-all":"image-approve-all"));
    const caption=imageBatchLabels[action]+" ("+items.length+")";
    if (control.textContent!==caption) control.textContent=caption;
  }
  const note=pane.querySelector("#image-batch-note");
  const noteText=[
    pending.length||repairs.length?"Tạo và kiểm định lần lượt từng ảnh qua 9Router.":
      batches["image-audit-all"].length?"Kiểm định lần lượt từng ảnh qua 9Router.":"",
    item.kind==="shot" && (pending.length||repairs.length||batches["image-audit-all"].length)?
      "Khung phụ thuộc sẽ chờ khung trước. Nếu tham chiếu đổi, Studio tự kiểm định lại khung bị ảnh hưởng.":"",
    repairs.length?"Mỗi ảnh dùng prompt sửa riêng. Studio bỏ qua ảnh đạt, ảnh đã duyệt và ảnh cần sửa mẫu gốc.":"",
    emptyRepairs.length?"Nhập prompt sửa cho "+emptyRepairs.map(row=>row.id).join(", ")+" để tạo lại tất cả.":"",
    regenerate?(item.kind==="shot"?regenerate+" khung cần tạo lại.":regenerate+" ảnh cần tạo lại."):"",
    held?(item.kind==="background"?held+" biến thể chờ ảnh chuẩn gốc.":held+" khung cần mẫu nhân vật hoặc bối cảnh."):"",
    flags?flags+" ảnh cần kiểm tra hoặc sửa trước khi duyệt.":"",
    dirtyBatch?"Lưu prompt đã chỉnh để xử lý các ảnh đó.":"",
  ].filter(Boolean).join(" ");
  if (note.textContent!==noteText) note.textContent=noteText;
  note.hidden=!noteText;
  pane.querySelector("#image-prompt-notice").hidden=!dirty;
  pane.querySelector('[data-action="save-image-prompt"]').disabled=!dirty||busy||item.directorLocked;
  const directorLock=pane.querySelector('[data-action="director-lock"]');
  if (directorLock) directorLock.disabled=dirty||busy;
  const generate=pane.querySelector('[data-action="generate-image"]');
  if (generate) generate.disabled=locked||dirty||busy||item.directorLocked;
  const bundle=pane.querySelector('[data-action="bundle"]');
  if (bundle) bundle.disabled=locked||dirty;
  const copy=pane.querySelector('[data-action="copy-image-prompt"]');
  if (copy) copy.disabled=dirty;
  const approve=pane.querySelector('[data-action="manual-image"]');
  if (approve) approve.disabled=locked||dirty||busy||item.directorLocked||item.status!=="Chờ duyệt";
  const submit=pane.querySelector('[data-form="image-upload"] button[type="submit"]');
  if (submit) submit.disabled=locked||dirty||busy||item.directorLocked||!!submit.form.dataset.submitting;
  const repair=pane.querySelector('[data-action="image-repair-apply"]');
  if (repair) repair.disabled=locked||dirty||busy||item.directorLocked||!imageRepairText(app.ui,item).trim();
  pane.querySelectorAll('[data-action="image-audit"],[data-action="image-upscale"],[data-action="edit-image-mask"]').forEach(control=>{
    control.disabled=locked||dirty||busy||(item.directorLocked && control.dataset.action!=="image-audit");
  });
  pane.querySelectorAll('[data-form="scene-group"] button,[data-form="scene-split"] button').forEach(control=>{
    control.disabled=busy||!!control.form.dataset.submitting;
  });
}
function refreshActivity() {
  const report=$("#reader-report");
  if (report && app.data) {
    const markup=reportControls({...app.data,flowJob:app.flowJob,imageJob:app.imageJob},app.sequenceJob);
    if (markup!==report.lastMarkup) {
      report.innerHTML=markup;
      report.lastMarkup=markup;
    }
  }
  const director=$("#director-progress");
  if (director) {
    const busy=[app.flowJob,app.imageJob,app.repairJob,app.researchJob,app.voiceJob].some(live)||app.ui.startingPreview;
    const markup=productionBar(app.data,app.flowJob,busy,currentFlow3().tab,app.imageJob,currentFlow3().stopAtReader!==false);
    if (director.lastMarkup!==markup) {
      director.innerHTML=markup;
      director.lastMarkup=markup;
    }
  }
  refreshStepDetails();
  refreshRepairProgress();
  const imageProgress=$("#image-job-progress");
  if (imageProgress) {
    const job=app.imageJob;
    const batch=job?.imageBatch==="all" || (job?.imageBatch && $('[data-action="image-run-all"]')?.dataset.value===job.imageBatch);
    if (batch || (!job?.imageBatch && (job?.imageId||job?.step)===app.ui.image)) {
      imageProgress.innerHTML=activeFeedback(job);
    } else {
      imageProgress.innerHTML=live(job)?'<p class="muted">Đang xử lý một lượt ảnh khác.</p>':"";
    }
  }
  const area=$("#flow-activity");
  if (area) area.innerHTML=activeFeedback(app.flowJob);
  const scriptControls=$("#script-run-controls");
  if (scriptControls) scriptControls.innerHTML=app.flowJob?.stepAction==="write"?stopButtons(app.flowJob):"";
  const chatBox=$("#chat-live");
  if (chatBox) {
    const job=currentChatJob();
    const messages=$("#messages");
    const atEnd=messages.scrollHeight-messages.scrollTop-messages.clientHeight<80;
    const prompt=job?.requestText;
    const content=job?.state==="error" ? callout(job.message,"error") : live(job) ?
      (prompt?'<article class="message user"><strong>Bạn</strong>'+h(prompt)+'</article>':"")+
        '<article class="message"><strong>'+h(job.model||"Codex")+'</strong>'+h(job.answer||"Đang chuẩn bị câu trả lời…")+'</article>' : "";
    chatBox.innerHTML=content+stopButtons(job)+(job?.state==="cancelled"?callout(job.message,"info"):"")+(job?.logs?.length?
      '<div class="step-log">'+job.logs.map(message=>'<span>'+h(message)+'</span>').join("")+'</div>':"");
    const emptyChat=messages.querySelector(".chat-empty");
    if (emptyChat) emptyChat.hidden=!!content;
    if (atEnd) messages.scrollTop=messages.scrollHeight;
  }
  const chatRun=$("#chat-run-status");
  if (chatRun) {
    const job=app.flowJob;
    if (job?.surface==="chat" && (!job.chatId || job.chatId===app.chatId)) {
      const row=app.data.steps[job.scope]?.find(node=>node.id===job.step);
      const state=live(job)&&job.state!=="waiting" ? "running" : job.state;
      const waiting=state==="waiting"&&(!job.ended || row?.status==="waiting");
      chatRun.innerHTML='<div class="chat-run-card"><div class="media-title"><strong>'+h(row?.title||"Flow "+job.rootScope)+'</strong>'+
        (waiting?statusIcon("waiting"):state==="waiting"?statusIcon("ready","Lượt trước"):statusIcon(state))+'</div>'+
        (job.requestText?'<p class="chat-instruction">'+h(job.requestText)+'</p>':"")+
        (job.message&&(waiting||state==="error")?'<p class="muted">'+h(job.message)+'</p>':"")+
        (waiting?button("Mở bước đang chờ","open-job-step","small subtle"):"")+
        usageHTML(job)+'</div>';
    } else chatRun.replaceChildren();
  }
  const counter=$("#chat-usage");
  if (counter) counter.innerHTML=usageHTML(currentChatJob());
  const auditionProgress=$("#audition-progress");
  if (auditionProgress) auditionProgress.innerHTML=live(app.auditionJob)?stopButtons(app.auditionJob):"";
  const player=$("#sample-player");
  if (player && app.selectedSample && player.dataset.audio!==app.selectedSample.audio) {
    player.innerHTML='<audio controls class="audio-player" preload="metadata" src="'+h(app.selectedSample.audio)+'" aria-label="Mẫu nghe thử"></audio>';
    player.dataset.audio=app.selectedSample.audio;
  }
}

function refreshFlowBoard() {
  if (app.page!=="flow" || !app.data) return;
  const rows=steps();
  const working=live(app.flowJob);
  const runBlocked=working || live(app.imageJob);
  const blockedByHandoff=app.scope==="2"&&app.data.awaitingHandoff;
  const batchBlocked=runBlocked || live(app.repairJob) || blockedByHandoff || !app.data.contentSteps;
  $("#project-actions [data-action='project-style']").disabled=runBlocked;
  const view=new Map(rows.map(row=>[row.id,visibleState(row)]));
  if (!app.edit) document.querySelectorAll(".node").forEach(item=>{
    const state=view.get(item.dataset.value);
    const status=item.querySelector(".status-icon");
    if (!state || !status || status.classList.contains(state)) return;
    item.classList.remove(...flowStatuses);
    item.classList.add(state);
    status.outerHTML=statusIcon(state,undefined,true);
  });
  const count=$("#progress-count");
  const total=rows.filter(row=>completedState(view.get(row.id))).length+"/"+rows.length;
  if (count && count.textContent!==total) count.textContent=total;
  document.querySelectorAll('[data-action="edit-flow"],[data-action="approve-script-manually"]').forEach(
    control=>{control.disabled=working;},
  );
  document.querySelectorAll('[data-action="run-all"],[data-action="run-repair-review"]').forEach(
    control=>{control.disabled=control.dataset.action==="run-repair-review"?runBlocked:batchBlocked;},
  );
  const repairButtons=document.querySelectorAll('[data-action="repair-batch"]');
  if (repairButtons.length) {
    const hasErrors=reviewIssues(app.data).some(item=>item.severity==="error");
    for (const control of repairButtons) control.disabled=batchBlocked || (control.dataset.value==="errors" && !hasErrors);
  }
  document.querySelectorAll('[data-action="run-step"],[data-action="run-from-chat"]').forEach(control=>{
    const target=control.dataset.action==="run-step"?control.dataset.value:control.dataset.value==="step"?app.node:"";
    control.disabled=blockedByHandoff || (target?runBlocked:batchBlocked) || (!!target && view.get(target)==="blocked");
  });
  const stepInChat=$('[data-action="run-from-chat"][data-value="step"]');
  if (stepInChat&&(!currentNode()||currentNode().action==="handoff")) stepInChat.disabled=true;
  const send=$("[data-chat-idle]");
  if (send) send.disabled=live(currentChatJob())||!!send.form?.dataset.submitting;
  const deleteChat=$('[data-action="delete-chat"]');
  if (deleteChat) deleteChat.disabled=live(currentChatJob());
  for (const item of $("#chat-picker")?.options||[]) {
    const chat=app.data.chats.find(row=>row.id===item.value);
    if (chat) {
      const label=chat.title+(live(app.chatJobs.get(chat.id))?" · Đang chạy":"");
      if (item.textContent!==label) item.textContent=label;
    }
  }
  document.querySelectorAll("[data-when-idle]").forEach(control=>{
    const revisions={"source-edit":app.data.sourceRevision,"script-edit":app.data.scriptRevision,
      "script-preview-edit":app.data.batchPreviews?.write?.revision};
    const revision=revisions[control.form.dataset.form];
    control.disabled=working || revision!==control.form.dataset.revision || !!control.form.dataset.submitting;
  });
  const scriptFields=$("#script-fields");
  if (scriptFields) scriptFields.disabled=working;
  const writeMore=$('[data-action="resume-writing"]');
  if (writeMore) writeMore.disabled=runBlocked;
  refreshRepairActions();
  refreshImageControls();
}

function updateHeader() {
  const state=app.account.state;
  const connected=state==="connected";
  const router=app.account.method==="9router";
  const plan=app.account.plan || "";
  $("#nine-router-button .account-dot").classList.toggle("live",router&&connected);
  $("#nine-router-button").title=router?(app.account.notice||"ChatGPT qua 9Router"):"Cấu hình ChatGPT qua 9Router";
  $("#account-button").hidden=router;
  $("#quota-button").hidden=router;
  $("#account-button").innerHTML='<span class="account-dot'+(connected&&!router?" live":"")+'"></span>'+
    (connected ? "Codex"+(plan ? " "+h(plan.charAt(0).toUpperCase()+plan.slice(1)):"") :
     state==="waiting"?"Đang đăng nhập":"Đăng nhập Codex");
  const quota=(app.account.limits||[]).find(limit=>limit.limitId==="codex") || app.account.limits?.[0];
  const percent=quota?.primary?.usedPercent;
  $("#quota-value").textContent=percent!=null?percent+"%":"—";
  $("#quota-fill").style.width=(percent!=null?Math.max(0,Math.min(100,percent)):0)+"%";
}
let modelFetched=false, accountEpoch=0;
async function fetchAccount(refresh=false) {
  const epoch=++accountEpoch;
  const account=await request("/api/account"+(refresh?"?refresh=1":""));
  if (epoch!==accountEpoch) return;
  if (account.method!==app.account.method) modelFetched=false;
  app.account=account;
  updateHeader();
  if (app.account.state==="connected" && (!modelFetched || refresh)) {
    const models=await request("/api/models");
    if (epoch!==accountEpoch) return;
    app.models=models;
    modelFetched=true;
    if (app.page==="flow" && app.panel==="chat" && !app.edit) render();
    else if ((app.tab==="config"||app.edit) && !$("#workspace input:focus, #workspace textarea:focus, #workspace select:focus")) render();
  } else if (app.account.state!=="connected") {
    app.models=[];
    modelFetched=false;
  }
}
function providerSuggestion(node) {
  if (!node) return null;
  if (node.action==="read" && node.settings?.provider==="gemini") {
    const model=app.geminiModels.find(row=>row.default);
    return {label:model?.name||"Gemini",model:model?.id,reason:"Đọc theo cụm đoạn, lưu kết quả theo mã nguồn."};
  }
  if (imageCreation.includes(node.action) || imageApproval.includes(node.action)) {
    return stepSuggestion(app.boot.modelSuggestions?.[node.action]||app.boot.modelSuggestions?.gemini,app.models);
  }
  return stepSuggestion(app.boot.modelSuggestions?.[node.action],app.models);
}
async function fetchGemini(refresh=false) {
  app.geminiAccount=await request("/api/gemini/account"+(refresh?"?refresh=1":""));
  app.geminiModels=app.geminiAccount.state==="connected"?await request("/api/gemini/models"):[];
  const control=$("#gemini-button");
  control.querySelector(".account-dot").classList.toggle("live",app.geminiAccount.state==="connected");
  const quota=app.geminiAccount.groups?.flatMap(row=>row.buckets.map(bucket=>bucket.remaining))||[];
  control.title=quota.length?"Hạn mức thấp nhất còn "+Math.round(Math.min(...quota)*100)+"%":app.geminiAccount.notice||"Gemini · Antigravity";
  const content=$("#gemini-quota");
  if (content) content.innerHTML=geminiQuota();
}
function geminiQuota() {
  const {state, notice:status, groups=[], quotaStatus, quotaUpdatedAt}=app.geminiAccount;
  const quotas=groups.map(group=>'<div><strong>'+h(group.name)+'</strong>'+
    group.buckets.map(bucket=>'<p>'+h(bucket.window)+' · Còn '+h(Math.round(bucket.remaining*100))+'%'+
      (bucket.resetAt?' · Đặt lại '+h(new Date(bucket.resetAt).toLocaleString("vi-VN")):"")+'</p>').join("")+'</div>').join("");
  return callout(state==="connected"?"Đã kết nối tài khoản Google cho bước Đọc hiểu.":status||"Đăng nhập Google từ cửa sổ Antigravity CLI.","info")+
    (quotaUpdatedAt?'<p class="muted">'+(quotaStatus==="stale"?"Số liệu lần trước · ":"Cập nhật · ")+
      h(new Date(quotaUpdatedAt*1000).toLocaleString("vi-VN"))+'</p>':"")+
    (quotas||'<p class="muted">Chưa có số liệu hạn mức.</p>');
}
function geminiDialog() {
  showDialog("Gemini qua Antigravity",'<div class="stack"><div id="gemini-quota" class="stack">'+geminiQuota()+
    '</div><div class="actions">'+button("Mở đăng nhập Gemini","gemini-login","primary")+
    button("Kiểm tra kết nối","gemini-refresh")+'</div></div>');
}
function accountDialog() {
  if (app.account.method==="9router") {
    showDialog("ChatGPT và hạn mức",callout("Studio đang dùng ChatGPT qua 9Router.","info")+
      '<div class="actions">'+button("Cấu hình 9Router","9router")+'</div>');
    return;
  }
  const connected=app.account.state==="connected";
  const rows=(app.account.limits || []).flatMap(group=>[
    ["Cửa sổ chính",group.primary],["Cửa sổ phụ",group.secondary],
  ].filter(([,value])=>value).map(([label,value])=>
    '<p><strong>'+h(label)+'</strong> · '+h(value.usedPercent)+'% đã dùng'+
    (value.windowDurationMins?" · "+h(value.windowDurationMins)+" phút":"")+
    (value.resetsAt?" · Làm mới "+h(localDate(value.resetsAt)):"")+'</p>')).join("");
  showDialog("ChatGPT và hạn mức",'<div class="stack">'+
    (connected?callout("Đã kết nối ChatGPT qua Codex.","info"):callout(app.account.notice||"Kết nối tài khoản để chạy các bước AI và chat.","info"))+
    (rows||'<p class="muted">Chưa nhận số liệu hạn mức.</p>')+'</div>'+
    '<div class="actions">'+button(connected?"Đăng nhập lại":"Đăng nhập ChatGPT","login","primary")+
    button("Kiểm tra kết nối","refresh-account")+'</div>');
}

function nineRouterDialog(config) {
  showDialog("Kết nối 9Router",'<form class="stack" data-form="9router">'+
    field("API URL",'<input type="url" name="url" value="'+h(config.url)+'" placeholder="http://127.0.0.1:20128/v1" maxlength="1000" required>')+
    field("API key",'<input type="password" name="key" autocomplete="new-password" maxlength="1024" '+
      (config.hasKey?'placeholder="Đã lưu khóa. Để trống để giữ khóa hiện tại."':'required')+'>')+
    '<label><input type="checkbox" name="enabled"'+(config.enabled?' checked':'')+'> Dùng ChatGPT qua 9Router cho bước AI, chat, tạo và kiểm định ảnh</label>'+
    '<p class="muted">Cần bật kết nối này để tạo ảnh. Khi dựng khung, Studio gửi prompt cùng các ảnh tham chiếu của khung tới API URL trên.</p>'+
    '<div class="actions"><button class="button primary" type="submit">Lưu cấu hình</button>'+
    button("Kiểm tra cấu hình đã lưu","9router-check","", "",!config.hasKey)+'</div></form>');
}

async function startPreview(resumeId="") {
  if (app.ui.startingPreview || live(app.flowJob)) return;
  if (app.scope!=="3" || !app.data.narrativeHandoff) throw Error("Chọn chương đã duyệt kịch bản ở Flow 3.");
  if (resumeId && (!app.flowJob?.previewOnly || app.flowJob.id!==resumeId)) throw Error("Lượt chạy đã đổi. Tải lại chương.");
  const {dirty,group,edits,otherJob}=chapterImagePlan();
  if (dirty) throw Error("Lưu prompt của "+dirty.id+" trước khi chạy tự động.");
  if (group) throw Error("Lưu bố trí của cảnh "+group.location+" trước khi chạy tự động.");
  if (otherJob) throw Error("Chờ tác vụ của bộ truyện hoàn tất.");
  if (edits.length) throw Error("Có chỉ dẫn sửa ảnh chưa áp dụng. Lưu hoặc thực hiện sửa ảnh trước khi chạy tự động.");
  const ui=app.ui;
  ui.startingPreview=true;
  refreshActivity();
  try {
    await startFlow("",{resume:!!resumeId,automation:{scriptRevision:app.data.scriptRevision,stopAtReader:currentFlow3().stopAtReader!==false}});
  } finally {
    ui.startingPreview=false;
    refreshActivity();
  }
}

async function startFlow(target="", {next=false,resume=false,instruction="",model={},surface="",repairMode="",automation=null}={}) {
  const origin=chapterKey();
  const scope=resume ? app.flowJob?.rootScope || storedScope() : storedScope();
  const production=app.scope==="3";
  if (production && !app.data.narrativeHandoff) throw Error("Duyệt kịch bản trước khi dựng hình chương.");
  if (scope==="2"&&!app.data.contentSteps) throw Error("Tải lại Studio để nạp các bước của chương.");
  if (scope==="2"&&!production&&app.data.awaitingHandoff) throw Error("Chờ chương trước bàn giao nội dung.");
  const autoAll=Boolean(automation || (resume && app.flowJob?.autoAll));
  if (editorDrafts().writing && (!target || app.data.steps[scope]?.some(row=>row.id===target&&row.action==="write"))) {
    throw Error("Lưu đoạn đang sửa trước khi viết tiếp.");
  }
  const hold=app.flowJob?.reviewHold;
  if (resume && hold?.automatic && hold.revision===app.data.reviewRevision && (!app.data.approved || autoAll)) {
    openJobStep(app.flowJob);
    render();
    return;
  }
  const resumeJob=resume && (canResumeJob(app.flowJob) || (autoAll && app.flowJob?.state==="waiting"))?app.flowJob.id:"";
  const job=await action("run",{scope,step:target,next,instruction,settings:model,surface,resumeJob,autoRepair:!target,autoAll,
     contentOnly:scope==="2"&&!production,...(production?{phase:"production"}:{}),
    ...(automation || {}),
    repairMode,reviewRevision:repairMode?app.data.reviewRevision:"",chatId:surface==="chat"?app.chatId:""});
  if (chapterKey()!==origin) return;
  app.page="flow";
  if (job.chapter!==app.chapter) {
    app.chapter=job.chapter;
    app.edit=null;
    resetChapterView();
    await loadView(false);
  }
  applyJob(job);
}

function runAllDialog(range=null, instruction="", previousConfig=null) {
  if (!app.data.contentSteps) throw Error("Tải lại Studio để nạp các bước của chương.");
  if (app.scope==="3" && !range) {
    const jobs=app.data.images||[];
    const remaining=jobs.filter(row=>row.status==="Chờ ảnh"||row.status==="Cần tạo lại").length;
    showDialog("Chạy đến bước duyệt",'<form class="stack" data-form="run-production" data-chapter-key="'+h(chapterKey())+'">'+
      '<p>Chế độ từng bước dừng khi cần duyệt. Để Director tự xử lý đến khi có video, dùng nút Chạy tự động đến bản xem thử.</p>'+
      (remaining?'<p class="muted">'+remaining+' ảnh đang chờ tạo. Các khung thiếu ảnh mẫu sẽ chờ bạn duyệt.</p>':"")+
      (instruction?field("Yêu cầu từ chat",'<textarea name="instruction" rows="3">'+h(instruction)+'</textarea>'):'')+
      '<div class="actions"><button class="button primary">Chạy đến bước duyệt</button>'+button("Hủy","close")+'</div></form>');
    return;
  }
  if (editorDrafts().writing) throw Error("Lưu đoạn đang sửa trước khi viết tiếp.");
  const config=previousConfig||app.data.automation;
  const chapterOnly=app.scope==="2"&&!range;
  const lastImported=Math.max(...currentProject().chapters.map(chapter=>chapter.number));
  const [first,last]=range||[app.chapter,Math.min(lastImported,app.chapter+2)];
  const number=(name,value,min,max)=>'<input name="'+name+'" type="number" step="1" min="'+min+'"'+
    (max===undefined?"":' max="'+max+'"')+' required value="'+h(value)+'">';
  showDialog(chapterOnly?"Chạy kịch bản chương":"Chạy cụm kịch bản",'<form class="stack" data-form="run-cluster" data-story="'+h(app.story)+
    '" data-chapter="'+(chapterOnly?h(app.chapter):"")+'">'+
    (chapterOnly?"":'<div class="field-row">'+field("Từ chương",number("firstChapter",first,1))+
      field("Đến chương",number("lastChapter",last,1))+'</div>')+
    '<div class="field-row">'+field("Timeout mỗi lượt AI (phút)",number("timeoutMinutes",config.timeoutMinutes,1,1440))+
      field("Ngưỡng ảnh hưởng",number("impactLimit",config.impactLimit,0,10))+'</div>'+
    (instruction?field("Yêu cầu từ chat",'<textarea name="instruction" rows="3">'+h(instruction)+'</textarea>'):'')+
    '<p class="muted">Lượt này kết thúc sau khi công bố bàn giao nội dung.</p>'+
    '<div class="actions"><button type="submit" class="button primary">Chạy kịch bản</button></div></form>');
}

function laterJob(current,incoming) {
  if (!incoming) return current;
  if (!current) return incoming;
  if (current.id===incoming.id) return (incoming.sequence??0)>(current.sequence??0)?incoming:current;
  return incoming.started>=current.started?incoming:current;
}

function openJobStep(job, keepPanel=false) {
  if (!job?.step || !steps(jobTab(job)).some(node=>node.id===job.step)) return;
  app.scope=jobTab(job);
  if (app.scope==="3") currentFlow3().tab="work";
  app.node=job.step;
  app.tab="studio";
  if (!keepPanel) app.panel="step";
  saveSelection();
}

async function syncResults() {
  const origin=chapterKey();
  const story=app.story;
  try {
    await loadView();
    if (chapterKey()===origin && app.page==="library") {
      if (app.story===story) await showPage("library");
    }
  } catch (error) {
    if (chapterKey()===origin) notice(error.message,true);
  }
}

function scheduleResultSync() {
  pendingResults=chapterKey();
  if (syncingResults || resultTimer) return;
  resultTimer=window.setTimeout(async ()=>{
    resultTimer=0;
    if (pendingResults!==chapterKey()) return;
    pendingResults="";
    syncingResults=true;
    try {
      await syncResults();
    } finally {
      syncingResults=false;
      if (pendingResults===chapterKey()) scheduleResultSync();
    }
  },180);
}

function applyJob(job, auditionRequested=false) {
  if (!app.data || job.story!==app.story || job.chapter!==app.chapter) return;
  if (["flow","image"].includes(job.kind) && job.sourceRevision && job.sourceRevision!==app.data.sourceRevision) return;
  if (job.kind==="repair" && job.reviewRevision!==app.data.reviewRevision) return;
  const key={flow:"flowJob",audition:"auditionJob",repair:"repairJob",image:"imageJob",
    research:"researchJob",voice:"voiceJob",sequence:"sequenceJob"}[job.kind];
  if (!key && job.kind!=="chat") return;
  const previous=key?app[key]:app.chatJobs.get(job.chatId);
  const current=laterJob(previous,job);
  if (current===previous) return;
  if (key) app[key]=current;
  else app.chatJobs.set(job.chatId,current);
  if (!live(job) && job.kind==="audition") {
    if (job.state==="done") app.selectedSample=job.value;
    refreshActivity();
    if (auditionRequested || (previous?.id===job.id && live(previous))) {
      if (job.state==="done") {
        notice("Đã tạo mẫu "+job.value.voice+".");
        $("#sample-player audio")?.play().catch(()=>{});
      } else if (job.state!=="cancelled") notice(job.message,true);
    }
    return;
  }
  if (!live(job)) {
    if (job.kind==="image" && currentFlow3().proposal?.job===job.id) {
      const {proposal}=currentFlow3();
      delete currentFlow3().proposal;
      if (job.state==="done" && job.value?.variant && !modal.open && app.scope==="3" &&
          currentFlow3().tab==="reader" && proposal.revision===app.data.artRevision) {
        openReaderEdit(proposal.action+"|"+proposal.id,{...proposal,variant:job.value.variant}).catch(e=>notice(e.message,true));
      } else notice(job.message,job.state==="error");
    }
    if (job.kind==="research" && previous?.id===job.id && live(previous)) {
      notice(job.message||"Đã lưu hồ sơ tạo hình.",job.state==="error");
    }
    if (job.kind==="flow" && !job.previewOnly && jobTab(job)===app.scope && app.page==="flow" && !app.edit &&
        app.tab==="studio" && ["waiting","error"].includes(job.state)) {
      openJobStep(job,true);
      render();
    }
    scheduleResultSync();
  } else if ((job.resultVersion??0)>(previous?.id===job.id?previous.resultVersion??0:0)) {
    scheduleResultSync();
  }
  refreshFlowBoard();
  refreshActivity();
}

function connectUpdates() {
  const key=app.data?chapterKey():"";
  if (key===channelKey) return;
  channel?.close();
  channelKey=key;
  channel=key?new EventSource("/api/events?"+query(context())):null;
  const stream=channel;
  if (stream) stream.onmessage=event=>{
    if (channel===stream) JSON.parse(event.data).forEach(job=>applyJob(job));
  };
}

function modelValue(prefix) {
  return {model:$("#"+prefix+"-model")?.value || "", effort:$("#"+prefix+"-effort")?.value || ""};
}
function modelChange(select) {
  const prefix=select.dataset.prefix, field=$("#"+prefix+"-effort");
  if (!field) return;
  const inherited=prefix==="project"?"":prefix==="audit" ? $("#step-model")?.value || app.data?.defaults?.model :
    app.data?.defaults?.model;
  const chosen=app.models.find(item=>item.id===(select.value||inherited))||app.models.find(item=>item.default);
  const names={none:"Không",minimal:"Tối thiểu",low:"Thấp",medium:"Vừa",high:"Cao",xhigh:"Rất cao (xhigh)",max:"Tối đa",ultra:"Ultra"};
  field.innerHTML=option("","Mặc định theo model","")+(chosen?.efforts||[]).map(level=>option(level,names[level]||level,"")).join("");
}

function applyNode(form, node) {
  const data=new FormData(form);
  const choices={...node.settings};
  if (form.querySelector("#step-model")) Object.assign(choices,modelValue("step"));
  if (form.querySelector("#audit-model")) {
    const audit=modelValue("audit");
    Object.assign(choices,{auditModel:audit.model,auditEffort:audit.effort});
  }
  for (const key of ["artMode","actionDensity","motionEffects","researchMode","readWorkers","voiceMode","sceneLabels","resolution","comicLayout","provider",
    "geminiModel"]) {
    if (data.has(key)) choices[key]=data.get(key);
  }
  if (choices.provider==="codex") delete choices.provider;
  for (const [key,value] of Object.entries(choices)) if (!value) delete choices[key];
  const after=app.edit ? data.getAll("after") : node.after;
  return {...node,title:String(data.get("title")||"").trim(),note:String(data.get("note")||"").trim(),
    description:data.get("description"),prompt:data.get("prompt"),settings:choices,after};
}
function collectDraft() {
  const form=$('[data-form="step-config"]');
  if (app.edit && form && currentNode()) {
    const node=currentNode();
    const index=app.edit.nodes.indexOf(node);
    app.edit.nodes[index]=applyNode(form,node);
  }
}
function scriptDraft() {
  const current=editorDrafts();
  const form=$("#script-editor");
  const preview=form.dataset.form==="script-preview-edit";
  const key=preview?"writing":"script";
  if (!current[key]) {
    const value=preview?{sections:app.data.batchPreviews.write.sections}:app.data.script;
    current[key]={value:clone(value),revision:form.dataset.revision};
    $("#script-editor-status").innerHTML=statusIcon("ready","Chưa lưu");
  }
  return current[key];
}
function selectedScene(script) {
  const rows=sceneRows(script);
  return (rows.find(row=>row.id===app.ui.scene)||rows[0])?.scene;
}
function parseScript(value) {
  let script;
  try {script=JSON.parse(value);} catch {throw Error("JSON kịch bản chưa hợp lệ.");}
  if (!Array.isArray(script?.sections) || !script.sections.every(section=>
    Array.isArray(section?.scenes) && section.scenes.every(scene=>Array.isArray(scene?.lines) &&
      scene.lines.every(line=>line && typeof line==="object")))) {
    throw Error("Kịch bản cần có sections, scenes và lines.");
  }
  return script;
}
function copyScriptField(field) {
  const repair=field.form?.dataset.form==="script-repairs-apply";
  let scene;
  if (repair) {
    const draft=repairDraft();
    const pick=selectedRepair(draft);
    if (!pick) return;
    scene=editableRepairScene(draft,pick);
  } else {
    scene=selectedScene(scriptDraft().value);
  }
  const {line,cast,scriptKey:key}=field.dataset;
  const target=cast!==undefined?scene?.cast[Number(cast)]:line!==undefined?scene?.lines[Number(line)]:scene;
  if (!target) return;
  if (["kind","narrative_mode","emotion","pause_ms"].includes(key) && field.value==="") delete target[key];
  else target[key]=key==="pause_ms"?field.valueAsNumber:field.value;
  if (repair) {
    refreshRepairActions();
    refreshRepairComparison();
  }
}

function styleReference() {
  if (!app.data) throw Error("Nhập chương đầu tiên để gắn ảnh phong cách.");
  const url=app.data.styleReference;
  showDialog("Ảnh phong cách của bộ",'<form class="stack" data-form="style-reference" data-chapter-key="'+h(chapterKey())+'">'+
    '<p class="muted">Studio gửi ảnh này cùng prompt để giữ nét vẽ, chất liệu và bảng màu của bộ truyện. Ảnh nhân vật và phụ kiện được gắn riêng cho từng khung.</p>'+
    (url?'<a href="'+h(url)+'" target="_blank" rel="noopener"><img class="recall-thumb" src="'+h(url)+'" alt="Phong cách đã chọn"></a>':"")+
    field("Dùng ảnh này làm mẫu gốc cho",'<select name="character">'+
      option("","Chỉ lấy nét vẽ",app.data.styleCharacter)+(app.data.designCast||[]).map(person=>
        option(person.id,person.name,app.data.styleCharacter)).join("")+'</select>')+
    field("Ảnh mẫu đã chọn",'<input name="file" type="file" accept=".png,.jpeg,.jpg,.webp" required>')+
    '<div class="actions"><button class="button primary">'+(url?"Thay ảnh phong cách":"Gắn ảnh phong cách")+'</button>'+
    (url?button("Gỡ ảnh khỏi bộ","style-reference-remove","danger small",app.story):"")+'</div></form>');
}
function projectStyle() {
  const project=currentProject();
  showDialog("Phong cách hình ảnh",'<form class="stack" data-form="project-style" data-story="'+h(project.id)+'">'+
    '<p class="muted">'+h(project.title)+'</p>'+
    '<label class="field"><span>Phong cách hình ảnh</span><textarea name="style" rows="5" maxlength="5000" aria-label="Phong cách hình ảnh">'+h(project.style)+'</textarea></label>'+
    '<p class="muted">Khi phong cách đổi, Studio sẽ yêu cầu chuẩn bị lại hình. Bạn vẫn xem được video đã xuất.</p>'+
    '<div class="actions"><button class="button primary">Lưu phong cách</button>'+button("Hủy","close")+'</div></form>'+
    (app.data?'<div class="divider"></div><div class="stack">'+
      (app.data.styleReference?'<img class="recall-thumb" src="'+h(app.data.styleReference)+'" alt="Ảnh phong cách của bộ">':"")+
      '<div class="actions">'+button("Quản lý ảnh phong cách","style-reference","small")+
      button("Thuật ngữ và phát âm","series-language","small")+'</div></div>':""));
}
function projectDelete(project, permanently=false) {
  if (!project) throw Error("Dự án không còn trong danh sách.");
  const label=permanently?"Xóa vĩnh viễn":"Chuyển vào Thùng rác";
  showDialog(label,'<form class="stack" data-form="'+(permanently?"project-purge":"project-trash")+
    '" data-story="'+h(project.id)+'" data-deleted-at="'+h(project.deleted_at||"")+'">'+
    '<p><strong>'+h(project.title)+'</strong></p>'+
    '<p class="muted">'+(permanently?"Các chương, ảnh, âm thanh, chat và video của dự án sẽ bị xóa vĩnh viễn.":
      "Bạn có thể khôi phục dự án và các chương từ Thùng rác.")+'</p>'+
    '<div class="actions"><button class="button danger-solid">'+label+'</button>'+button("Hủy","close")+'</div></form>');
}
function chatDelete(id) {
  const chat=app.data.chats.find(row=>row.id===id);
  if (!chat) return;
  showDialog("Xóa cuộc chat",'<form class="stack" data-form="chat-delete" data-chat-id="'+h(id)+
    '" data-story="'+h(app.story)+'" data-chapter="'+app.chapter+'">'+
    '<p>Xóa <strong>'+h(chat.title)+'</strong> khỏi lịch sử của chương?</p>'+
    '<div class="actions"><button class="button danger-solid">Xóa cuộc chat</button>'+button("Hủy","close")+'</div></form>');
}
function keepStepConfig(field) {
  const form=field.closest('[data-form="step-config"]');
  if (!form || app.edit || !currentNode()) return;
  const key=configKey();
  const version=configDrafts.get(key)?.version??app.data.flows[storedScope()].version;
  configDrafts.set(key,{version,value:applyNode(form,currentNode())});
}

const maskFields=["left","top","right","bottom"];
function maskRepairDialog(image) {
  const suggested=image.quality?.issues?.find(issue=>issue.box)?.box||[200,200,800,800];
  showDialog("Sửa vùng · "+image.id,'<form class="stack" data-form="image-mask" data-image-id="'+h(image.id)+
    '" data-chapter-key="'+h(chapterKey())+'" data-revision="'+h(image.imageRevision)+'">'+
    '<div class="mask-preview"><img src="'+h(image.image)+'" alt="'+h(image.title)+'" draggable="false">'+
    '<span class="mask-preview-box" aria-hidden="true"></span></div>'+
    '<p class="muted">Kéo để khoanh vùng hoặc nhập tọa độ từ 0 đến 1000. Studio gửi phần ảnh đã cắt cho ChatGPT rồi ghép vào khung gốc. Kiểm tra đường viền sau khi sửa.</p>'+
    '<div class="field-row">'+["Trái","Trên","Phải","Dưới"].map((label,index)=>field(label,
      '<input name="'+maskFields[index]+'" type="number" step="1" min="0" max="1000" required value="'+
      h(suggested[index])+'">')).join("")+'</div>'+
    field("Chỉ dẫn sửa",'<textarea name="repair" rows="4" maxlength="24000" required>'+h(imageRepairText(app.ui,image))+'</textarea>')+
    '<div class="actions"><button class="button primary">Chạy sửa vùng</button></div></form>');
  updateMaskPreview($("#modal [data-form='image-mask']"));
}

function updateMaskPreview(form) {
  const [left,top,right,bottom]=maskFields.map(key=>Number(form.elements[key].value)/10);
  const overlay=form.querySelector(".mask-preview-box");
  overlay.style.left=left+"%";
  overlay.style.top=top+"%";
  overlay.style.width=Math.max(0,right-left)+"%";
  overlay.style.height=Math.max(0,bottom-top)+"%";
}

const languageFields={
  script_terms_vi:"Cách gọi cần thay | tên chuẩn khi viết hoặc lưu kịch bản",
  glossary_vi_en:"Thuật ngữ Việt | cách gọi tiếng Anh",
  address_matrix_vi:"Người nói → người nghe | cách xưng hô",
  pronunciation_vi:"Từ trong phụ đề | cách đọc cho TTS",
};
function languageDialog(story, language) {
  showDialog("Thuật ngữ và phát âm",'<form class="stack" data-form="series-language" data-story="'+h(story)+'">'+
    field("Mô tả phong cách bằng tiếng Anh",'<textarea name="canonical_style_en" rows="3" maxlength="2000">'+
      h(language.canonical_style_en)+'</textarea>')+
    field("Chi tiết cần tránh trong ảnh (tiếng Anh)",'<textarea name="canonical_negative_en" rows="2" maxlength="3000">'+
      h(language.canonical_negative_en)+'</textarea>')+
    field("Từ cần tránh trong prompt (tiếng Anh), mỗi dòng một mục",'<textarea name="banned_terms_in_positive" rows="2">'+
      h((language.banned_terms_in_positive||[]).join("\n"))+'</textarea>')+
    Object.entries(languageFields).map(([key,label])=>field(label,'<textarea name="'+key+'" rows="4">'+
      h(Object.entries(language[key]||{}).map(([name,value])=>name+" | "+value).join("\n"))+'</textarea>')).join("")+
    '<div class="actions"><button class="button primary">Lưu hồ sơ ngôn ngữ</button></div></form>');
}

let maskDrag=null;
modal.addEventListener("pointerdown",event=>{
  const target=event.target.closest(".mask-preview");
  if (!target || event.button!==0) return;
  maskDrag={target,x:event.clientX,y:event.clientY};
  target.setPointerCapture(event.pointerId);
});
modal.addEventListener("pointermove",event=>{
  if (!maskDrag) return;
  const {target,x,y}=maskDrag, rect=target.getBoundingClientRect(), form=target.closest("form");
  if (!form || !rect.width || !rect.height) return;
  const toValue=(pixel,start,size)=>Math.min(1000,Math.max(0,Math.round((pixel-start)*1000/size)));
  const values=[toValue(Math.min(x,event.clientX),rect.left,rect.width),toValue(Math.min(y,event.clientY),rect.top,rect.height),
    toValue(Math.max(x,event.clientX),rect.left,rect.width),toValue(Math.max(y,event.clientY),rect.top,rect.height)];
  maskFields.forEach((key,index)=>form.elements[key].value=values[index]);
  updateMaskPreview(form);
});
modal.addEventListener("lostpointercapture",()=>{maskDrag=null;});

function approvalDialog(id) {
  const errors=reviewIssues(app.data).filter(issue=>issue.severity==="error");
  if (!app.data.reviewRevision || !errors.length) throw Error("Mở lại báo cáo Kiểm định trước khi duyệt.");
  showDialog("Duyệt với lỗi còn lại",'<form class="stack" data-form="approve-script-errors"'+
    ' data-chapter-key="'+h(chapterKey())+'" data-scope="'+h(app.scope)+'" data-step="'+h(id)+
    '" data-revision="'+h(app.data.reviewRevision)+'">'+
    '<p>Còn <strong>'+errors.length+' lỗi kiểm định</strong>. Xem các lỗi dưới đây trước khi dùng bản kịch bản này để tạo hình.</p>'+
    reviewIssueList(errors)+
    '<div class="actions"><button class="button primary">Chấp nhận '+errors.length+' lỗi và duyệt</button>'+
    button("Quay lại","close")+'</div></form>');
}
async function confirmStep(payload, closeDialog=false) {
  const origin=chapterKey();
  await action("confirm",payload);
  if (closeDialog) modal.close();
  await refreshCatalogue();
  if (chapterKey()===origin) await loadView();
  notice("Đã duyệt bước. Có thể tiếp tục flow.");
}
function setScriptMode(mode) {
  const key=$("#script-editor")?.dataset.form==="script-preview-edit"?"writing":"script";
  const draft=editorDrafts()[key];
  if (mode==="scene" && draft?.json!==undefined) {
    draft.value=parseScript(draft.json);
    delete draft.json;
  }
  app.ui.scriptMode=mode;
}

async function newProject() {
  showDialog("Thêm dự án",'<form class="stack" data-form="project">'+
    '<label class="field"><span>Tên bộ truyện</span><input name="title" type="text" maxlength="180" required></label>'+
    '<label class="field"><span>Mã bộ</span><input name="story" type="text" pattern="[a-z0-9]+(-[a-z0-9]+)*" maxlength="60" placeholder="ten-bo-truyen" required></label>'+
    '<label class="field"><span>Phong cách hình ảnh</span><textarea name="style" rows="3" maxlength="5000"></textarea></label>'+
    '<div class="actions"><button class="button primary">Tạo dự án</button></div></form>');
}
function newChapter() {
  showDialog("Nhập chương",'<form class="stack" data-form="chapter" data-story="'+h(app.story)+'">'+
    '<div class="field-row"><label class="field"><span>Số chương</span><input name="chapter" type="number" min="1" value="'+
    (Math.max(0,...(currentProject().chapters || []).map(row=>row.number))+1)+'" required></label>'+
    '<label class="field"><span>Tên chương</span><input name="title" type="text" maxlength="180" required></label></div>'+
    '<label class="field"><span>Tệp văn bản TXT</span><input id="source-file" type="file" accept=".txt,text/plain"></label>'+
    '<label class="field"><span>Văn bản chương</span><textarea id="source-text" name="source" rows="7" required></textarea></label>'+
    '<label class="field"><span>Link nguồn nếu có</span><input name="sourceUrl" type="url"></label>'+
    '<div class="actions"><button class="button primary">Nhập chương</button></div></form>');
}
function projectSettings() {
  if (!app.data) throw Error("Nhập một chương để cấu hình dự án.");
  showDialog("Cài đặt dự án",'<form class="stack" data-form="settings">'+
    '<p class="muted">Model mặc định cho các bước AI và cuộc chat trong '+h(app.data.story.title)+'.</p>'+
    modelFields(app.models,app.data.defaults,"project")+
    '<div class="actions"><button class="button primary">Lưu cài đặt</button></div></form>');
}
function addStep() {
  collectDraft();
  const used = new Set(app.edit.nodes.map(node=>node.action));
  const actions = app.boot.flowActions[storedScope()].filter(key=>["ai","manual"].includes(key)||!used.has(key));
  showDialog("Thêm bước",'<form class="stack" data-form="add-step">'+
    '<label class="field"><span>Loại bước</span><select name="action">'+
    actions.map(key=>option(key,app.boot.actions[key].title,"ai")).join("")+'</select></label>'+
    '<label class="field"><span>Tên bước</span><input name="title" type="text" maxlength="120" placeholder="Dùng tên của loại bước"></label>'+
    '<div class="actions"><button class="button primary">Thêm vào flow</button></div></form>');
}
function copyFlow() {
  const choices=app.boot.projects.filter(row=>row.id!==app.story && row.chapters.length);
  if (!choices.length) throw Error("Cần một dự án khác đã có chương để sao chép flow.");
  showDialog("Sao chép flow từ dự án",'<form class="stack" data-form="copy-flow">'+
    '<label class="field"><span>Dự án nguồn</span><select name="project">'+choices.map(row=>option(row.id,row.title,"")).join("")+'</select></label>'+
    '<p class="muted">Bản sao sẽ vào bản nháp. Bấm Lưu flow để gắn vào dự án hiện tại.</p>'+
    '<div class="actions"><button class="button primary">Sao chép</button></div></form>');
}

async function openBible(page=0,q="",kind="") {
  const origin=chapterKey();
  const data=await request("/api/world-bible?"+query(context({q,kind,page})));
  if(origin!==chapterKey()) return;
  showDialog("World Bible · "+currentProject().title,bibleView(data,app.chapter,q,kind));
  $("#world-bible").dataset.key=origin;
}

async function click(actionName, choice) {
  switch (actionName) {
    case "world-bible": await openBible();break;
    case "wb-page": {
      const search=new FormData($('[data-form="wb-search"]'));
      await openBible(Number(choice),search.get("q"),search.get("kind"));break;
    }
    case "wb-hide":
      if($("#world-bible").dataset.key!==chapterKey()) throw Error("Chương đã đổi.");
      await action("world-bible",{action:"hide",id:choice});await openBible();break;
    case "wb-job": {
      if($("#world-bible").dataset.key!==chapterKey()) throw Error("Chương đã đổi.");
      const key=chapterKey();
      let job=await action("world-bible",{action:choice});
      showDialog("World Bible",'<div id="wb-progress" role="status">Đang cập nhật…</div>');
      while(live(job)) {
        await new Promise(resolve=>setTimeout(resolve,2200));
        job=await request("/api/job?"+query({id:job.id}));
        if($("#wb-progress")) $("#wb-progress").textContent=job.logs.at(-1)||"Đang cập nhật…";
      }
      if(key===chapterKey()&&modal.open&&$("#wb-progress")) {
        await loadView();await openBible();
      }
      notice(job.message||"Đã cập nhật World Bible.",job.state!=="done");
      break;
    }
    case "flow3-preview": await startPreview(choice); break;
    case "combat-settings":
      showDialog("Combat Director · Chương "+app.chapter,combatForm(app.data,chapterKey()));
      break;
    case "direct-range": {
      if (app.ui.startingImages||live(app.flowJob)||live(app.imageJob)) break;
      const body={revision:app.data.artRevision,resume:choice==="resume"};
      if (!body.resume) {
        if (app.data.images.some(hasImagePromptDraft)) throw Error("Lưu prompt đã chỉnh trước khi dàn lại đoạn.");
        body.first=$("#passage-first").value;
        body.last=$("#passage-last").value;
        body.guidance=$("#passage-guidance").value.trim();
      }
      const ui=app.ui;
      ui.startingImages=true;
      try { applyJob(await action("direct-range",body)); }
      finally { ui.startingImages=false; refreshActivity(); }
      break;
    }
    case "director-log": showDialog("Nhật ký Director",directorLog(app.data)); break;
    case "frame-versions": {
      const key=chapterKey(), revision=app.data.artRevision;
      const versions=await request("/api/frame-versions?"+query(context({id:choice})));
      if (key!==chapterKey() || revision!==app.data.artRevision) break;
      if (!versions.length) throw Error("Không còn tệp ảnh cho khung này.");
      showDialog("So sánh phiên bản · "+choice,
        '<form class="stack" data-form="frame-select" data-id="'+h(choice)+'" data-chapter-key="'+h(key)+'" data-revision="'+h(revision)+'">'+
        '<p>Ưu tiên bản ít lỗi nghiêm trọng nhất trong các báo cáo đã lưu. Bấm vào ảnh để phóng to. '+
        'Bạn có thể chọn bản cũ dù còn cảnh báo. Duyệt thủ công sẽ khóa ảnh đã chọn và giữ các bản còn lại.</p>'+
        '<div class="reader-grid frame-versions">'+versions.map((v,i)=>
          '<article><a href="'+h(v.image)+'" target="_blank" rel="noopener"><img loading="lazy" alt="Bản '+(i+1)+'" src="'+h(v.image)+'"></a>'+
          '<label><span><input required type="radio" name="file" value="'+h(v.file)+'"'+(v.current?' checked':'')+'> Bản '+(i+1)+
          (v.current?" · Đang dùng":"")+(i===0&&v.score?" · Ưu tiên xem":"")+'</span>'+
          '<small>'+h(v.source)+(v.score?" · "+v.issues.length+" nhận xét cần xem":"")+'</small></label>'+
          (v.issues.length?'<details><summary>Nhận xét</summary>'+v.issues.map(t=>'<p>'+h(t)+'</p>').join("")+'</details>':"")+
          '</article>').join("")+'</div><button type="submit" class="button primary">Duyệt thủ công và khóa bản đã chọn</button></form>');
      break;
    }
    case "director-compare":
      currentFlow3().before=choice;
      render();
      break;
    case "director-open": {
      const photo=app.data.images.find(item=>item.id===choice);
      if (!photo) throw Error("Ảnh đã thay đổi. Nạp lại chương.");
      modal.close();
      if (photo.kind!=="shot") {
        await click("flow3-step",(photo.kind==="reference"?"approve-characters":"approve-sets")+"|"+photo.id);
      } else {
        Object.assign(currentFlow3(),{scene:photo.id,filter:"",tab:"frames",before:""});
        render();
        $(".flow3-scenes .selected")?.scrollIntoView({block:"nearest"});
        $(".flow3-layout article")?.scrollIntoView({block:"start"});
      }
      break;
    }
    case "asset-browse": browseAssets(choice); break;
    case "sequence-report": {
      if (!live(app.sequenceJob)) applyJob(await action("sequence-report",{revision:app.data.artRevision}));
      break;
    }
    case "reader-edit": await openReaderEdit(choice); break;
    case "reader-undo": {
      const origin=chapterKey();
      const changed=await action("reader-edit",{action:"undo",revision:app.data.artRevision});
      if (origin===chapterKey()) await loadView();
      if (origin===chapterKey()) showReader(changed.id);
      break;
    }
    case "reader-start":
    case "read-frame": showReader(choice); break;
    case "flow3-tab":
      if (choice==="reader") {showReader(); break;}
      currentFlow3().tab=choice;
      if (choice==="work") {app.panel="step";app.tab="studio";}
      render();
      break;
    case "flow3-scene":
      currentFlow3().scene=choice;
      currentFlow3().before="";
      render();
      $(".flow3-scenes .selected")?.scrollIntoView({block:"nearest"});
      $(".flow3-layout article")?.scrollIntoView({block:"start"});
      break;
    case "flow3-step": {
      const [action,tag]=choice.split("|");
      const step=steps("3").find(row=>row.action===action);
      if (!step) throw Error("Chương chưa có bước này.");
      openJobStep({scope:"2",step:step.id});
      const image=tag&&app.data.images.find(row=>row.id===tag);
      if (image) selectImage(image); else render();
      break;
    }
    case "flow3-refresh": await loadView(); break;
    case "project": if(choice!==app.story) await selectProject(choice); break;
    case "retry-chapter":
    case "chapter":
      if(Number(choice)!==app.chapter||app.page!=="flow"||app.viewError) await selectChapter(choice);
      break;
    case "cluster-chapter": {
      if ((Number(choice)!==app.chapter||!app.data) && !(await selectChapter(choice))) break;
      app.scope="2";
      chooseNode();
      openJobStep(app.flowJob);
      saveSelection();
      render();
      break;
    }
    case "page":
      await showPage(choice);
      break;
    case "usage-refresh": await loadUsage(app.usage?.page||1); render(); break;
    case "usage-reset": app.usageFilters={}; await loadUsage(); render(); break;
    case "usage-page": await loadUsage(Number(choice)); render(); break;
    case "usage-calls": {
      const calls=await request("/api/usage-calls?"+query({id:choice}));
      showDialog("Lượt gọi model",usageCalls(calls));
      break;
    }
    case "design-library":
      showDialog("Hồ sơ tạo hình",designLibrary(app.data,app.researchJob));
      break;
    case "edit-design-profile": {
      const person=app.data.designCast.find(row=>row.id===choice);
      if (person) showDialog(person.name,designProfileForm(app.data,choice,chapterKey()));
      break;
    }
    case "design-boards": {
      const profile=app.data.designProfiles[choice];
      if (profile) showDialog(profile.name,designBoardsForm(profile,choice,chapterKey(),app.data.designBoardTypes));
      break;
    }
    case "background-landmarks": {
      const job=app.data.images.find(row=>row.id===choice);
      if (job) showDialog("Mặt bằng · "+job.title,landmarksForm(job,chapterKey()));
      break;
    }
    case "shot-brief": {
      const origin=chapterKey();
      const brief=await request("/api/shot-brief?"+query(context({id:choice})));
      const stopped=app.flowJob?.previewOnly && app.flowJob.state==="waiting" &&
        app.flowJob.directorHolds?.[choice] && app.scope==="3";
      if (origin===chapterKey()) showDialog("Storyboard · "+brief.scene+" · "+brief.title,
        shotBriefForm(brief,origin,stopped?app.flowJob.id:""));
      break;
    }
    case "suggest-model": {
      const suggestion=providerSuggestion(configDrafts.get(configKey())?.value??currentNode());
      const model=$("#step-gemini-model")||$("#step-model")||$("#audit-model");
      if (!suggestion?.model || !model) break;
      model.value=suggestion.model;
      if (model.dataset.prefix) modelChange(model);
      const effort=$("#step-effort")||$("#audit-effort");
      if (effort) effort.value=suggestion.effort||"";
      if (app.edit) collectDraft(); else keepStepConfig(model);
      break;
    }
    case "panel":
      if (!app.data || app.edit || !Object.hasOwn(panelNames,choice)) break;
      app.page="flow"; app.panel=choice;
      if (app.scope==="3") currentFlow3().tab="work";
      saveSelection(); render();
      if (matchMedia("(max-width: 920px)").matches) $(".workbench")?.scrollIntoView({block:"start"});
      break;
    case "scope":
      if (!Object.hasOwn(chapterScopes,choice) || app.edit) break;
      if (!app.data) {
        app.scope=choice;
        render();
        break;
      }
      app.scope=choice; app.page="flow"; app.tab="studio"; app.panel="step"; chooseNode(); saveSelection();
      if(choice==="3") await loadView(); else render();
      break;
    case "open-handoff-version": {
      const [chapter,revision]=choice.split(":");
      const story=app.story;
      const snapshot=await request("/api/handoff?"+query({story,chapter,revision}));
      if (app.story===story) showDialog("Bàn giao nội dung · Chương "+chapter,narrativeDetails(snapshot));
      break;
    }
    case "node":
      collectDraft();
      app.node=choice;
      if (app.scope==="3") {app.panel="step";app.tab="studio";currentFlow3().tab="work";}
      render(); break;
    case "tab": app.tab=choice; render(); break;
    case "run-all": runAllDialog(); break;
    case "resume-cluster": {
      const [first,last]=choice.split(":").map(Number);
      const previous=app.clusterRuns?.find(run=>run.firstChapter===first && run.lastChapter===last);
      runAllDialog([first,last],previous?.instruction,previous?.automation);
      break;
    }
    case "run-step": {
      if (app.scope==="1" && steps().find(node=>node.id===choice)?.action==="chapter") runAllDialog();
      else await startFlow(choice);
      break;
    }
    case "open-writing-preview":
      app.ui.scriptVersion="preview";
      await click("panel","script");
      break;
    case "script-version":
      app.ui.scriptVersion=choice;
      app.ui.scene="";
      render();
      break;
    case "resume-writing": {
      const writer=app.data.steps["2"].find(row=>row.action==="write");
      if (!writer) throw Error("Flow hiện chưa có bước Biên kịch.");
      app.scope="2";
      const resume=canResumeJob(app.flowJob) && app.flowJob.stepAction==="write";
      await startFlow(resume?"":writer.id,{resume});
      break;
    }
    case "pause-job":
    case "cancel-job": {
      const all=[app.flowJob,app.imageJob,app.repairJob,app.auditionJob,app.voiceJob,app.researchJob,app.sequenceJob,currentChatJob(),...app.activeJobs];
      const prior=all.find(row=>row?.id===choice);
      if (!prior) throw Error("Lượt chạy này đã kết thúc.");
      const mode=actionName==="pause-job"?"pause":"cancel";
      const job=await action("job-control",{id:prior.id,story:prior.story,chapter:prior.chapter,mode});
      applyJob(job);
      await refreshActiveJobs();
      break;
    }
    case "active-jobs":
      showDialog("Công việc đang chạy",'<div class="stack" id="active-jobs-list"></div>');
      renderActiveJobs();
      await refreshActiveJobs();
      break;
    case "run-from-chat":
      if (choice==="step" && !currentNode()) throw Error("Chọn bước cần chạy.");
      app.chatSettings=modelValue("chat");
      if (choice==="step") await startFlow(app.node,{instruction:(chatDrafts.get(chatKey())||"").trim(),surface:"chat"});
      else runAllDialog(null,(chatDrafts.get(chatKey())||"").trim());
      break;
    case "open-job-step":
      openJobStep(app.flowJob);
      render();
      break;
    case "open-review": {
      const review=app.data.steps["2"].find(row=>row.action===(choice||"review"));
      if (review) {
        openJobStep({scope:"2",step:review.id});
        render();
      }
      break;
    }
    case "reset-editor": {
      const origin=chapterKey();
      await loadView();
      if (chapterKey()!==origin) break;
      delete editorDrafts()[choice];
      render();
      break;
    }
    case "script-mode":
      setScriptMode(choice);
      render();
      break;
    case "edit-review-scene":
      setScriptMode("scene");
      app.ui.scriptVersion="saved";
      app.ui.scene=choice;
      await click("panel","script");
      break;
    case "open-repair-issue": {
      const issue=reviewIssues(app.data).find(item=>item.id===choice);
      const approval=app.data.steps["2"].find(row=>row.action==="approve-script");
      if (!issue || !approval || !app.data.scriptRepairs) break;
      const draft=repairDraft();
      const matches=repairIssueScenes(app.data.scriptRepairs.targets,issue);
      if (!matches.length) break;
      const previous=draft.issue?.id===issue.id?draft.scene:"";
      draft.scene=matches.length===1?matches[0].id:matches.find(row=>row.id===previous)?.id||"";
      draft.issue=issue;
      openJobStep({scope:"2",step:approval.id});
      render();
      revealRepair($("#repair-heading"));
      break;
    }
    case "repair-go-to": {
      const fields=document.querySelectorAll('[data-form="script-repairs-apply"] [data-script-key]');
      const field=[...fields].find(item=>repairFieldKey(item)===choice);
      if (field) {
        for (let detail=field.closest("details");detail;detail=detail.parentElement.closest("details")) detail.open=true;
        revealRepair(field);
      }
      break;
    }
    case "repair-back-to-issues":
      revealRepair($('.review-item[aria-pressed="true"]')||$(".review-item"));
      break;
    case "add-line":
    case "delete-line": {
      const scene=selectedScene(scriptDraft().value);
      if (!scene) break;
      if (actionName==="add-line") scene.lines.push({speaker:"",listener:"",text:""});
      else if (scene.lines.length>1) scene.lines.splice(Number(choice),1);
      render();
      if (actionName==="add-line") $('.script-line:last-of-type [data-script-key="speaker"]')?.focus();
      break;
    }
    case "confirm":
      await confirmStep({scope:storedScope(),id:choice,revision:app.data.candidateRevision||"",
        reviewRevision:app.data.reviewRevision||""});
      break;
    case "approve-script-manually": {
      if (editorDrafts().script) throw Error("Lưu bản đang sửa hoặc nạp bản đã lưu trước khi duyệt.");
      const origin=chapterKey();
      try {
        await action("script-approve-manual",{scriptRevision:app.data.scriptRevision});
      } catch (error) {
        if (chapterKey()===origin) await loadView().catch(()=>{});
        throw error;
      }
      if (chapterKey()===origin) await loadView();
      notice("Đã duyệt kịch bản thủ công. Có thể tiếp tục flow.");
      break;
    }
    case "approve-script-errors":
      approvalDialog(choice);
      break;
    case "run-repair-review": {
      const review=app.data.steps["2"].find(row=>row.action==="review");
      if (review) await startFlow(review.id);
      break;
    }
    case "request-repair":
      await startScriptRepairs(choice);
      break;
    case "repair-batch": {
      const approval=currentNode();
      if (approval?.action==="approve-script") await startFlow(approval.id,{repairMode:choice});
      break;
    }
    case "repair-discard":
    case "repair-restore": {
      const draft=repairDraft();
      const pick=selectedRepair(draft);
      if (!pick) break;
      if (actionName==="repair-discard") {
        draft.edits.set(pick.id,clone(pick.original));
        draft.selected.set(pick.id,false);
      } else {
        draft.edits.delete(pick.id);
        draft.selected.set(pick.id,true);
      }
      render();
      break;
    }
    case "repair-add-line":
    case "repair-delete-line":
    case "repair-add-cast":
    case "repair-delete-cast": {
      const draft=repairDraft();
      const pick=selectedRepair(draft);
      if (!pick) break;
      const scene=editableRepairScene(draft,pick);
      if (actionName==="repair-add-line") scene.lines.push({speaker:"",listener:"",text:""});
      if (actionName==="repair-delete-line" && scene.lines.length>1) scene.lines.splice(Number(choice),1);
      if (actionName==="repair-add-cast") scene.cast.push({name:"",outfit:"",props:""});
      if (actionName==="repair-delete-cast") scene.cast.splice(Number(choice),1);
      render();
      if (actionName.endsWith("-cast")) $('details.repair-cast')?.setAttribute("open","");
      break;
    }
    case "new-project": await newProject(); break;
    case "new-chapter": newChapter(); break;
    case "project-style": projectStyle(); break;
    case "style-reference": styleReference(); break;
    case "style-reference-remove":
      if (choice!==app.story) throw Error("Dự án đã đổi. Mở lại ảnh phong cách.");
      await action("style-reference-remove",{story:choice});
      modal.close();
      await loadView();
      notice("Đã gỡ ảnh phong cách. Chuẩn bị lại hình để cập nhật.");
      break;
    case "series-language":
      languageDialog(app.story,await request("/api/series-language?"+query({story:app.story})));
      break;
    case "trash-project": projectDelete(currentProject()); break;
    case "purge-project": projectDelete(app.trash.find(row=>row.id===choice),true); break;
    case "restore-project": {
      const row=app.trash.find(item=>item.id===choice);
      if (!row) break;
      const restored=await action("project-restore",{story:row.id,deletedAt:row.deleted_at});
      await refreshCatalogue();
      await selectProject(restored.id);
      notice("Đã khôi phục "+restored.title+".");
      break;
    }
    case "new-chat": {
      const origin=chapterKey();
      const result=await action("chat-create");
      if (origin!==chapterKey()) break;
      app.chatId=result.id;
      await loadView();
      $("#chat-message")?.focus();
      break;
    }
    case "delete-chat": chatDelete(choice); break;
    case "reset-config":
      configDrafts.delete(configKey());
      await loadView();
      break;
    case "settings": projectSettings(); break;
    case "account":
      accountDialog();
      fetchAccount().then(()=>{if(modal.open&&$("#modal h2")?.textContent==="ChatGPT và hạn mức")accountDialog();}).catch(()=>{});
      break;
    case "refresh-account": await fetchAccount(true); accountDialog(); break;
    case "9router": nineRouterDialog(await request("/api/9router")); break;
    case "9router-check": {
      const result=await request("/api/9router/check",{body:{}});
      notice("Kết nối 9Router thành công · "+result.count+" model.");
      if (app.account.method==="9router") await fetchAccount();
      break;
    }
    case "gemini-account": geminiDialog(); await fetchGemini(); break;
    case "gemini-refresh": await fetchGemini(true); break;
    case "gemini-login": {
      const result=await action("gemini/login");
      app.geminiAccount={...result,groups:[]};
      geminiDialog();
      notice(result.notice);
      break;
    }
    case "login": {
      const tab=window.open("about:blank","_blank");
      try {
        const result=await action("login");
        if (tab) {tab.opener=null;tab.location.replace(result.url);}
        else window.location.assign(result.url);
        app.account.state="waiting";
        updateHeader(); modal.close();
        notice("Hoàn tất xác thực trong trang ChatGPT, rồi quay lại Studio.");
      } catch(error) {tab?.close();throw error;}
      break;
    }
    case "close": modal.close(); break;
    case "edit-flow":
      app.edit={...clone(app.data.flows[storedScope()]),contentSteps:app.data.contentSteps};
      render(); break;
    case "cancel-edit": app.edit=null; app.tab="studio"; render(); break;
    case "save-flow":
      collectDraft();
      await action("flow",{scope:storedScope(),flow:{version:app.edit.version,nodes:app.edit.nodes}});
      app.edit=null; app.tab="studio"; await loadView(); notice("Đã lưu phiên bản flow cho dự án."); break;
    case "add-step": addStep(); break;
    case "copy-flow": copyFlow(); break;
    case "move-step": {
      collectDraft();
      const rows=editRows();
      const index=rows.findIndex(row=>row.id===app.node);
      const adjacent=rows[index+Number(choice)];
      if (!adjacent || index<0) break;
      const first=app.edit.nodes.indexOf(rows[index]), second=app.edit.nodes.indexOf(adjacent);
      [app.edit.nodes[first],app.edit.nodes[second]]=[app.edit.nodes[second],app.edit.nodes[first]];
      render(); break;
    }
    case "remove-step": {
      collectDraft();
      const removed=currentNode();
      app.edit.nodes=app.edit.nodes.filter(node=>node.id!==removed.id).map(node=>({...node,
        after:node.after.includes(removed.id)?[...new Set(node.after.filter(key=>key!==removed.id).concat(removed.after))]:node.after}));
      app.node=editRows()[0]?.id||""; render(); break;
    }
    case "add-image-reference":
      showDialog("Thêm mẫu nhân vật",'<form class="stack" data-form="image-reference" data-chapter-key="'+h(chapterKey())+'">'+
        '<label class="field"><span>Tên nhân vật</span><input name="name" type="text" maxlength="120" required></label>'+
        '<label class="field"><span>Chỉ dẫn tạo hình</span><textarea name="prompt" rows="5" maxlength="24000" required></textarea></label>'+
        '<div class="actions"><button class="button primary">Thêm mẫu</button></div></form>');
      break;
    case "image-mode":
      app.ui.imageMode=choice;
      render();
      break;
    case "select-image":
      selectImage(app.data.images.find(item=>item.id===choice));
      break;
    case "edit-image-mask": {
      const image=app.data.images.find(item=>item.id===choice);
      if (image?.image) maskRepairDialog(image);
      break;
    }
    case "shot-layout-remove": {
      const form=$("#modal [data-form='shot-layout']");
      if (!form || form.dataset.chapterKey!==chapterKey()) break;
      await action("shot-layout-remove",{id:form.dataset.id,revision:form.dataset.revision});
      await loadView();
      await click("shot-brief",form.dataset.id);
      break;
    }
    case "open-scene-group": {
      const node=app.data.steps["2"].find(row=>row.action==="approve-sets");
      if (!node) break;
      app.ui.sceneGroup=choice;
      openJobStep({scope:"2",step:node.id});
      render();
      break;
    }
    case "browse-image": {
      selectImage(app.data.images.find(item=>item.id===choice));
      const browse=$("#image-workbench .image-browse");
      if (!browse) break;
      const pane=browse.closest(".workbench-inner");
      if (pane && getComputedStyle(pane).overflowY==="auto") {
        pane.scrollTop+=browse.getBoundingClientRect().top-pane.getBoundingClientRect().top;
      } else browse.scrollIntoView({block:"start"});
      break;
    }
    case "next-flagged-image": {
      const flagged=app.data.images.filter(item=>item.kind===choice && item.status==="Chờ duyệt" && !imageBatchApprovable(item));
      const next=flagged.findIndex(item=>item.id===app.ui.image)+1;
      selectImage(flagged[next%flagged.length]);
      requestAnimationFrame(()=>$(".image-quality")?.scrollIntoView({block:"nearest"}));
      break;
    }
    case "generate-image":
    case "image-repair-apply":
    case "image-audit":
    case "image-upscale": {
      const image=app.data.images.find(item=>item.id===choice);
      if (!image) throw Error("Chọn mã ảnh cần tạo.");
      const repair=actionName==="image-repair-apply"?imageRepairText(app.ui,image).trim():"";
      if (actionName==="image-repair-apply"&&!repair) throw Error("Nhập prompt sửa trước khi tạo lại.");
      const endpoint=["generate-image","image-repair-apply"].includes(actionName)?"image-generate":actionName;
      const job=await action(endpoint,{id:image.id,revision:image.imageRevision,repair});
      applyJob(job);
      break;
    }
    case "image-auto-all":
    case "image-run-all":
    case "image-audit-all":
    case "image-repair-all":
    case "image-approve-all": {
      if (app.ui.startingImages||live(app.flowJob)||live(app.imageJob)) break;
      const auto=actionName==="image-auto-all"?chapterImagePlan():null;
      if (auto?.blocked) throw Error(auto.blocked);
      const items=auto?app.data.images:imageBatchItems(choice,actionName);
      if (!items.length) throw Error("Không còn ảnh phù hợp cho thao tác này.");
      if (items.some(hasImagePromptDraft)) throw Error("Lưu prompt đã chỉnh trước khi xử lý tất cả.");
      const origin=chapterKey();
      const keyed=(rows,get)=>Object.fromEntries(rows.map(item=>[item.id,get(item)]));
      const body={revisions:keyed(items,item=>item.imageRevision)};
      if (auto) body.preview=!!$("#image-auto-preview")?.checked;
      if (!auto) body.kind=choice;
      if (auto||actionName==="image-repair-all") {
        const edits=auto?auto.edits:items;
        body.repairs=keyed(edits,item=>imageRepairText(app.ui,item));
        body.suggestions=keyed(edits,item=>item.quality.prompt);
        if (Object.values(body.repairs).some(prompt=>!prompt.trim())) throw Error("Nhập đủ prompt sửa trước khi tạo lại tất cả.");
      }
      let result;
      const ui=app.ui;
      ui.startingImages=true;
      refreshImageControls();
      try {
        result=await action(actionName,body);
        if (chapterKey()!==origin) break;
        if (actionName!=="image-approve-all") applyJob(result);
        else {
          await loadView();
          notice("Đã duyệt "+result.approved+" ảnh.");
        }
      } catch(error) {
        if (chapterKey()===origin) await loadView().catch(()=>{});
        throw error;
      } finally {
        ui.startingImages=false;
        if (app.ui===ui) refreshImageControls();
      }
      break;
    }
    case "save-image-prompt": {
      const id=app.ui.image;
      const origin=chapterKey();
      const prompt=$("#image-prompt").value;
      const revision=app.ui.imagePrompts?.get(id)?.revision??app.data.images.find(item=>item.id===id)?.imageRevision;
      await action("image-prompt",{id,prompt,revision});
      if (chapterKey()===origin) {
        if (app.ui.imagePrompts?.get(id)?.value===prompt) app.ui.imagePrompts.delete(id);
        await loadView();
      }
      notice("Đã lưu prompt của công việc ảnh.");
      break;
    }
    case "copy-image-prompt":
      await navigator.clipboard.writeText($("#image-detailed-prompt").value); notice("Đã sao chép prompt chi tiết."); break;
    case "copy-image-repair":
      await navigator.clipboard.writeText($("#image-repair").value); notice("Đã sao chép prompt sửa."); break;
    case "director-lock": {
      const item=app.data.images.find(row=>row.id===choice);
      if (!item) break;
      const locked=!item.directorLocked;
      await action("director-lock",{id:choice,revision:item.imageRevision,locked});
      await loadView();
      notice((locked?"Đã khóa khung ":"Đã mở khóa khung ")+choice+".");
      break;
    }
    case "manual-image": {
      const key=chapterKey(), item=app.data.images.find(row=>row.id===choice);
      if (!item?.file || item.status!=="Chờ duyệt" || item.directorLocked) break;
      if (hasImagePromptDraft(item)) throw Error("Lưu hoặc bỏ chỉnh sửa prompt trước khi duyệt ảnh.");
      if (item.canSelectVersion) {
        await action("frame-select",{id:choice,revision:app.data.artRevision,file:item.file});
      } else {
        await action("image-approve",{id:choice,revision:item.imageRevision,manual:true});
      }
      if (key!==chapterKey()) break;
      await loadView();
      notice("Đã duyệt tay "+choice+(item.canSelectVersion?" và khóa ảnh. Bấm Tiếp tục để đi tiếp.":"."));
      break;
    }
    case "bundle": {
      const bundle=await action("bundle",{id:choice});
      const link=Object.assign(document.createElement("a"),{href:bundle.url,download:bundle.name});
      link.click(); break;
    }
    case "assign-voice":
    case "assign-role": {
      const speaker=actionName==="assign-role"?$("#speaker-choice").value:"";
      await action("voice",{voice:$("#voice-choice").value,speaker});
      await loadView(); notice(speaker?"Đã gán giọng cho "+speaker+".":"Đã lưu giọng mặc định."); break;
    }
    case "library-video": app.libraryChoice=choice; render(); break;
    case "library-sort":
      app.libraryOrder=app.libraryOrder==="asc"?"desc":"asc";
      render();
      break;
    case "clear-video-selection":
      app.librarySelected.clear();
      render();
      break;
    case "select-episode": {
      const keys=app.library.filter(row=>row.chapter===Number(choice)).map(videoKey);
      const selected=keys.every(key=>app.librarySelected.has(key));
      for (const key of keys) selected?app.librarySelected.delete(key):app.librarySelected.add(key);
      render();
      break;
    }
    case "trash-one-video":
    case "trash-selected-videos": {
      const videos=actionName==="trash-one-video"?[choice]:[...app.librarySelected];
      if (!videos.length) break;
      const story=app.story;
      const result=await action("video-trash",{story,videos});
      if (app.story===story && app.page==="library") await showPage("library");
      notice("Đã chuyển "+result.count+" video vào Thùng rác.");
      break;
    }
    case "restore-video": {
      const [story,key]=choice.split("/");
      await action("video-restore",{story,videos:[key]});
      if (app.page==="trash") await showPage("trash");
      notice("Đã khôi phục video về Thư viện.");
      break;
    }
  }
}

async function submit(form, submitter) {
  const formData=new FormData(form);
  const values=Object.fromEntries(formData);
  switch(form.dataset.form) {
    case "frame-select": {
      const {chapterKey:key,id,revision}=form.dataset;
      if (key!==chapterKey()||revision!==app.data.artRevision) throw Error("Chương vừa thay đổi. Mở lại danh sách ảnh.");
      await action("frame-select",{id,revision,file:values.file});
      modal.close();
      if (key===chapterKey()) await loadView();
      notice("Đã khóa "+id+". Bấm Tiếp tục để xử lý phần còn lại.");
      break;
    }
    case "reader-editor": await applyReaderEdit(form,values,submitter?.value);break;
    case "wb-search": await openBible(0,values.q,values.kind);break;
    case "combat-settings": {
      const key=chapterKey();
      if(form.dataset.chapterKey!==key) throw Error("Chương đã đổi. Mở lại thiết lập.");
      values.focus=values.focus.trim().split(/[\s,]+/).filter(Boolean);
      await action("combat-settings",{scriptRevision:form.dataset.script,options:values});
      if(key===chapterKey()){
        modal.close();
        await loadView();
        notice("Đã lưu cho lần phân cảnh tiếp theo của chương này.");
      }
      break;
    }
    case "wb-book": {
      if($("#world-bible").dataset.key!==chapterKey()) throw Error("Chương đã đổi.");
      const file=form.elements.file.files[0];
      if(!file||file.size>48*1024*1024) throw Error("Chọn tệp EPUB tối đa 48 MB.");
      await request("/api/upload?"+query(context({kind:"world-source",name:file.name})),{body:file,raw:true});
      await openBible();notice("Đã lập chỉ mục nguồn tham khảo trên máy.");break;
    }
    case "wb-location": {
      if($("#world-bible").dataset.key!==chapterKey()) throw Error("Chương đã đổi.");
      await action("world-bible",{...values,action:"location-lock"});
      await openBible();notice("Đã lưu thiết lập địa danh cho lần phân cảnh tiếp theo.");break;
    }
    case "wb-config":
    case "wb-add": {
      if($("#world-bible").dataset.key!==chapterKey()) throw Error("Chương đã đổi.");
      const body=form.dataset.form==="wb-config"?{action:"config",settings:values}:
        {...values,action:"add",start:+values.start,reveal:+values.reveal,until:+values.until,
         known_by:values.known_by.split(",").map(s=>s.trim()).filter(Boolean)};
      await action("world-bible",body);await openBible();notice("Đã lưu World Bible.");break;
    }
    case "style-reference": {
      if (form.dataset.chapterKey!==chapterKey()) throw Error("Chương đã đổi. Mở lại ảnh phong cách.");
      const file=form.elements.file.files[0];
      if (!file || file.size>48*1024*1024) throw Error("Chọn ảnh phong cách tối đa 48 MB.");
      await request("/api/upload?"+query(context({kind:"style-reference",name:file.name,character:values.character})),{body:file,raw:true});
      modal.close();
      await loadView();
      notice("Đã gắn ảnh phong cách. Chuẩn bị lại hình để dùng mẫu mới.");
      break;
    }
    case "series-language": {
      const language={canonical_style_en:values.canonical_style_en,canonical_negative_en:values.canonical_negative_en,
        banned_terms_in_positive:String(values.banned_terms_in_positive||"").split("\n").map(value=>value.trim()).filter(Boolean)};
      for (const field of Object.keys(languageFields)) {
        language[field]=Object.fromEntries(String(values[field]).split("\n").filter(line=>line.trim()).map(line=>{
          const sep=line.indexOf("|");
          if (sep<1) throw Error("Dùng một dấu | để ngăn hai phần trên mỗi dòng.");
          return [line.slice(0,sep).trim(),line.slice(sep+1).trim()];
        }));
      }
      await action("series-language",{story:form.dataset.story,language});
      modal.close();
      await loadView();
      notice("Đã lưu hồ sơ ngôn ngữ.");
      break;
    }
    case "image-mask": {
      if (form.dataset.chapterKey!==chapterKey()) throw Error("Mở lại ảnh của chương hiện tại.");
      const region=maskFields.map(key=>Number(values[key]));
      if (region[0]>=region[2] || region[1]>=region[3]) throw Error("Khoanh vùng có chiều rộng và chiều cao.");
      const job=await action("image-generate",{id:form.dataset.imageId,revision:form.dataset.revision,repair:values.repair,region});
      modal.close();
      applyJob(job);
      break;
    }
    case "shot-layout": {
      if (form.dataset.chapterKey!==chapterKey()) throw Error("Mở lại storyboard của chương hiện tại.");
      const file=form.elements.file.files[0];
      if (!file || file.size>48*1024*1024) throw Error("Chọn ảnh phác thảo tối đa 48 MB.");
      await request("/api/upload?"+query(context({kind:"shot-layout",id:form.dataset.id,revision:form.dataset.revision,name:file.name})),
        {body:file,raw:true});
      await loadView();
      await click("shot-brief",form.dataset.id);
      break;
    }
    case "usage-filter": app.usageFilters=values; await loadUsage(); render(); break;
    case "design-profile": {
      if (form.dataset.chapterKey!==chapterKey()) throw Error("Chương đã đổi. Mở lại hồ sơ.");
      const fields=new FormData(form);
      const profile=Object.fromEntries(Object.keys(app.data.designFields).map(key=>[key,fields.get(key)]));
      profile.aliases=String(fields.get("aliases")||"").split("\n").map(value=>value.trim()).filter(Boolean);
      const urls=fields.getAll("url");
      profile.sources=fields.getAll("title").map((title,index)=>({title,url:urls[index],fact:fields.getAll("fact")[index]}))
        .filter(row=>row.title||row.url||row.fact);
      await action("design-profile",{character:form.dataset.id,version:Number(form.dataset.version),profile});
      await loadView();
      showDialog("Hồ sơ tạo hình",designLibrary(app.data,app.researchJob));
      break;
    }
    case "design-board": {
      if (form.dataset.chapterKey!==chapterKey()) throw Error("Chương đã đổi. Mở lại hồ sơ.");
      const file=form.elements.file.files[0];
      if (!file || file.size>48*1024*1024) throw Error("Chọn ảnh mẫu tối đa 48 MB.");
      await request("/api/upload?"+query(context({kind:"design-board",id:form.dataset.id,board:form.dataset.board,
        revision:form.dataset.revision,name:file.name})),{body:file,raw:true});
      await loadView();
      const profile=app.data.designProfiles[form.dataset.id];
      if (profile) showDialog(profile.name,designBoardsForm(profile,form.dataset.id,chapterKey(),app.data.designBoardTypes));
      break;
    }
    case "background-landmarks":
    case "shot-brief": {
      if (form.dataset.chapterKey!==chapterKey()) throw Error("Chương đã đổi. Mở lại studio của khung.");
      const isShot=form.dataset.form==="shot-brief";
      await action(form.dataset.form,{...values,id:form.dataset.id,revision:form.dataset.revision,
        ...(isShot?{landmarks:formData.getAll("landmark"),equipment:!values.useDesign||values.autoEquipment?null:formData.getAll("equipment"),
          useDesign:!!values.useDesign}:{})});
      modal.close();
      await loadView();
      notice(isShot?"Đã lưu storyboard.":"Đã lưu mặt bằng.");
      if (isShot && submitter?.dataset.resume) await startPreview(submitter.dataset.resume);
      break;
    }
    case "run-production":
      if (form.dataset.chapterKey!==chapterKey() || app.scope!=="3") throw Error("Chương đã đổi. Mở lại hộp chạy dựng hình.");
      modal.close();
      await startFlow("",{instruction:values.instruction||"",surface:values.instruction?"chat":""});
      break;
    case "run-cluster": {
      if (form.dataset.story!==app.story) throw Error("Dự án đã đổi. Mở lại Run ALL.");
      const automation={timeoutMinutes:Number(values.timeoutMinutes),impactLimit:Number(values.impactLimit)};
      if (form.dataset.chapter) {
        if (Number(form.dataset.chapter)!==app.chapter) throw Error("Chương đã đổi. Mở lại hộp chạy kịch bản.");
        modal.close();
        await startFlow("",{automation,instruction:values.instruction||""});
        break;
      }
      await action("clusters",{...automation,contentOnly:true,firstChapter:Number(values.firstChapter),lastChapter:Number(values.lastChapter),
        instruction:values.instruction||""});
      Object.assign(app.data.automation,automation);
      modal.close();
      app.scope="1";
      app.page="flow";
      chooseNode();
      saveSelection();
      render();
      await refreshActiveJobs();
      break;
    }
    case "scene-group":
    case "scene-split": {
      const origin=chapterKey();
      const group=app.data.sceneGroups.find(item=>item.id===form.dataset.id);
      if (!group) throw Error("Cụm cảnh đã thay đổi. Mở lại trước khi lưu.");
      const draft=app.ui.sceneDrafts?.get(group.id);
      if (form.dataset.form==="scene-split" && draft) throw Error("Lưu bố trí đang sửa trước khi tách cụm.");
      const result=await action("scene-group",{
        id:group.id,revision:draft?.revision??form.dataset.revision,
        variant:values.variant??group.variant,staging:values.staging??group.staging,splitAt:values.splitAt??"",
      });
      if (origin===chapterKey()) {
        app.ui.sceneDrafts?.delete(group.id);
        app.ui.sceneGroup=result.id;
        await loadView();
        notice(values.splitAt?"Đã tách cụm cảnh.":"Đã lưu bố trí cảnh.");
      }
      break;
    }
    case "approve-script-errors":
      if (form.dataset.chapterKey!==chapterKey()) throw Error("Mở lại chương và báo cáo cần duyệt.");
      try {
        await confirmStep({scope:form.dataset.scope,id:form.dataset.step,
          reviewRevision:form.dataset.revision,acceptErrors:true},true);
      } catch (error) {
        modal.close();
        await loadView().catch(()=>{});
        throw error;
      }
      break;
    case "script-repairs-apply": {
      const origin=chapterKey();
      const reviewRevision=form.dataset.reviewRevision;
      if (reviewRevision!==app.data.reviewRevision) throw Error("Báo cáo kiểm định đã thay đổi.");
      const draft=repairDraft();
      const group=submitter?.value==="selected";
      const fixes=repairRows(app.data,draft).filter(row=>group?row.selected:row.changed && row.id===draft.scene)
        .map(row=>({id:row.id,revised:row.sceneValue}));
      if (!fixes.length) throw Error("Chọn cảnh đã sửa để áp dụng.");
      await action("script-repairs-apply",{reviewRevision,fixes});
      if (chapterKey()===origin) {
        app.ui.appliedRepair=fixes.find(row=>row.id===draft.scene)?.id||fixes[0].id;
        delete editorDrafts().repairs;
        await loadView();
        revealRepair($("#repair-applied-heading"));
        notice("Đã áp dụng sửa cho "+fixes.length+" cảnh. Bản mới cần được kiểm định.");
      }
      break;
    }
    case "image-reference": {
      const origin=chapterKey();
      if (form.dataset.chapterKey!==origin) throw Error("Mở lại chương cần thêm mẫu.");
      const added=await action("image-reference",values);
      modal.close();
      if (chapterKey()===origin) {
        app.ui.imageSelections??={};
        app.ui.imageSelections.reference=added.id;
        await loadView();
        notice("Đã thêm mẫu nhân vật.");
      }
      break;
    }
    case "project": {
      const created=await action("project",values);
      modal.close(); await refreshCatalogue(); await selectProject(created.id);
      notice("Đã tạo dự án."); break;
    }
    case "project-style": {
      const story=form.dataset.story;
      await action("project-style",{story,style:values.style});
      modal.close(); await refreshCatalogue(); await loadView();
      notice("Đã lưu phong cách hình ảnh."); break;
    }
    case "project-trash":
    case "project-purge": {
      const story=form.dataset.story;
      const trash=form.dataset.form==="project-trash";
      await action(form.dataset.form,{story,...(trash?{}:{deletedAt:Number(form.dataset.deletedAt)})});
      modal.close();
      if (!trash) [drafts,configDrafts,chatDrafts].forEach(items=>{
        for (const key of items.keys()) if (key.startsWith(story+":")) items.delete(key);
      });
      await refreshCatalogue();
      if (app.story===story) await selectProject(app.boot.projects[0]?.id||"");
      await showPage("trash");
      notice(trash?"Đã chuyển dự án vào Thùng rác.":"Đã xóa vĩnh viễn dự án.");
      break;
    }
    case "chat-delete": {
      const story=form.dataset.story;
      const chapter=Number(form.dataset.chapter);
      const id=form.dataset.chatId;
      await action("chat-delete",{story,chapter,chatId:id});
      modal.close();
      chatDrafts.delete(story+":"+chapter+":"+id);
      if (app.story===story && app.chapter===chapter) {
        app.chatJobs.delete(id);
        if (app.chatId===id) app.chatId="";
        await loadView();
      }
      notice("Đã xóa cuộc chat.");
      break;
    }
    case "chapter": {
      const story=form.dataset.story;
      const busy=live(app.flowJob)||live(app.imageJob)||app.activeJobs.some(job=>job.story===story);
      await action("chapter",{...values,story,chapter:Number(values.chapter)});
      modal.close();
      await refreshCatalogue();
      if (app.story===story && !busy) await selectChapter(values.chapter);
      else render();
      notice("Đã nhập chương "+values.chapter+".");
      break;
    }
    case "settings":
      await action("settings",{settings:modelValue("project")});
      modal.close(); await loadView(); notice("Đã lưu model mặc định."); break;
    case "9router": {
      const config=await request("/api/9router",{body:{
        url:values.url,key:values.key,enabled:formData.has("enabled"),
      }});
      if (modal.open && form.isConnected) nineRouterDialog(config);
      notice("Đã lưu cấu hình 9Router.");
      await fetchAccount();
      break;
    }
    case "step-config": {
      const node=currentNode();
      const edited=applyNode(form,node);
      if (app.edit) {
        app.edit.nodes=app.edit.nodes.map(row=>row.id===node.id?edited:row);
        render(); notice("Đã áp dụng vào bản nháp."); break;
      }
      const key=configKey();
      const flow=app.data.flows[storedScope()];
      const version=configDrafts.get(key)?.version??flow.version;
      await action("flow",{scope:storedScope(),flow:{...flow,version,nodes:flow.nodes.map(row=>row.id===node.id?edited:row)}});
      configDrafts.delete(key);
      await loadView(); notice("Đã lưu cấu hình bước."); break;
    }
    case "add-step": {
      const config=app.boot.actions[values.action];
      const id="buoc-"+crypto.randomUUID().slice(0,8);
      const after=app.node?[app.node]:[];
      app.edit.nodes.push({id,action:values.action,title:values.title.trim()||config.title,
        description:config.description,prompt:"",settings:{},after});
      app.node=id;
      modal.close(); render(); break;
    }
    case "copy-flow": {
      const project=app.boot.projects.find(item=>item.id===values.project);
      const source=await request("/api/view?"+query({story:project.id,chapter:project.chapters[0].number}));
      app.edit={...clone(source.flows[storedScope()]),version:app.data.flows[storedScope()].version,contentSteps:source.contentSteps};
      app.node=editRows()[0]?.id||"";
      modal.close(); render(); break;
    }
    case "script-preview-edit": {
      const origin=chapterKey();
      const allDrafts=editorDrafts();
      const script=app.ui.scriptMode==="json"?parseScript($("#script-json").value):
        allDrafts.writing?.value??{sections:app.data.batchPreviews.write.sections};
      const saved=await action("script-preview",{script,revision:form.dataset.revision});
      delete allDrafts.writing;
      if (chapterKey()!==origin) break;
      await loadView();
      notice(saved.changed?"Đã lưu đoạn sửa. Chọn Viết tiếp để xử lý phần còn lại.":"Bản xem đã được lưu.");
      break;
    }
    case "source-edit":
    case "script-edit": {
      const editor=form.dataset.form==="source-edit"?"source":"script";
      const origin=chapterKey();
      const draftsForChapter=editorDrafts();
      const revision=form.dataset.revision;
      const payload=editor==="source"?{source:values.source}:{
        script:app.ui.scriptMode==="json"?parseScript($("#script-json").value):
          draftsForChapter.script?.value??app.data.script,
      };
      let saved;
      try {
        saved=await action(editor,{...payload,revision});
      } catch (error) {
        if (chapterKey()===origin) await loadView().catch(()=>{});
        throw error;
      }
      delete draftsForChapter[editor];
      if (chapterKey()!==origin) break;
      await loadView();
      if (chapterKey()!==origin) break;
      if (!saved.changed) {
        notice("Nội dung đã được lưu.");
        break;
      }
      const rows=app.data.steps["2"];
      const target=rows.find(row=>row.action===(editor==="source"?"read":"review"));
      const next=target?.status==="blocked"?rows.find(row=>["ready","waiting"].includes(row.status)):target;
      if (next) openJobStep({scope:"2",step:next.id},true);
      render();
      if (editor==="source") notice("Đã lưu văn bản. Chương đã về bước Đọc hiểu.");
      else if (target?.status==="blocked" && next) notice("Đã lưu kịch bản. Hoàn tất "+next.title+" trước khi kiểm định.");
      else notice("Đã lưu kịch bản. Chạy Kiểm định để duyệt bản mới.");
      break;
    }
    case "chat": {
      const message=values.message.trim();
      if (!message) throw Error("Nhập lời nhắn.");
      const origin=chapterKey();
      const selected=app.chatId;
      const key=chatKey();
      app.chatSettings=modelValue("chat");
      const job=await action("chat",{message,chatId:selected,settings:app.chatSettings,scope:storedScope(),step:app.node});
      if (chapterKey()!==origin) break;
      if (chatDrafts.get(key)===values.message) {
        chatDrafts.delete(key);
        if (app.chatId===selected && $("#chat-message")) $("#chat-message").value="";
      }
      if (!selected && !app.chatId) {
        app.chatId=job.chatId;
        await loadView();
      }
      applyJob(job);
      break;
    }
    case "audition": {
      const origin=chapterKey();
      app.ui.sample=values.text;
      app.ui.voice=values.voice;
      const job=await action("audition",{voice:values.voice,text:values.text});
      if (chapterKey()!==origin) break;
      if (live(job)) notice("Đang tạo mẫu nghe thử.");
      applyJob(job,true);
      break;
    }
    case "image-upload":
    case "audio-upload": {
      const image=form.dataset.form==="image-upload";
      const file=values.file;
      if (!file?.size) throw Error("Chọn tệp để nhập.");
      const filters=context({kind:image?"image":"audio",id:image?form.dataset.imageId:app.ui.line,
        origin:image?values.origin:values.vbee?"vbee":"nhap-tep",name:file.name,
        ...(image?{revision:form.dataset.imageRevision}:{})});
      await request("/api/upload?"+query(filters),{body:file,raw:true});
      await loadView(); notice(image?"Đã nhập ảnh. Kiểm định trước khi duyệt.":"Đã nhập âm thanh."); break;
    }
  }
}
document.addEventListener("keydown",event=>{
  if (event.defaultPrevented||event.altKey||event.ctrlKey||event.metaKey||event.shiftKey||event.isComposing||
      event.target.closest("input,textarea,select,[contenteditable],audio,video")) return;
  if (event.key!=="ArrowLeft"&&event.key!=="ArrowRight") return;
  const root=modal.open?modal:$("#workspace");
  const control=root.querySelector(".image-pager "+(event.key==="ArrowLeft"?".pager-prev":".pager-next"));
  if (!control) return;
  event.preventDefault();
  control.click();
});
document.addEventListener("click",async event=>{
  const target=event.target.closest("[data-action]");
  if(!target||target.disabled||target.hasAttribute("data-loading")) return;
  target.setAttribute("data-loading","");
  try {await click(target.dataset.action,target.dataset.value||"");}
  catch(error){notice(error.message,true);}
  finally{target.removeAttribute("data-loading");}
});
document.addEventListener("submit",async event=>{
  if (!event.target.dataset.form) return;
  event.preventDefault();
  const form=event.target;
  const submitter=event.submitter;
  if (form.dataset.submitting || submitter?.disabled) return;
  form.dataset.submitting="1";
  if (submitter) submitter.disabled=true;
  try {await submit(form,submitter);}
  catch(error) {notice(error.message,true);}
  finally {
    delete form.dataset.submitting;
    if (submitter) submitter.disabled=false;
    refreshFlowBoard();
  }
});
document.addEventListener("change",async event=>{
  const field=event.target;
  if (field.form?.dataset.form==="shot-brief" && ["useDesign","autoEquipment"].includes(field.name)) {
    const form=field.form;
    const active=form.elements.useDesign.checked;
    const automatic=form.elements.autoEquipment;
    automatic.disabled=!active;
    for (const item of form.querySelectorAll('[name="equipment"]')) {
      if (automatic.checked) item.checked=item.dataset.detected==="1";
      item.disabled=!active||automatic.checked;
    }
    return;
  }
  if(field.id==="flow3-filter") {
    currentFlow3().filter=field.value;
    render();
    return;
  }
  if (field.id==="library-episode") {app.libraryEpisode=field.value;render();}
  if (field.id==="library-mode") {app.libraryMode=field.value;render();}
  if (field.dataset.videoKey) {
    if (field.checked) app.librarySelected.add(field.dataset.videoKey);
    else app.librarySelected.delete(field.dataset.videoKey);
    render();
  }
  if (field.matches(".model-select")) modelChange(field);
  keepStepConfig(field);
  if (field.matches('[data-form="step-config"] [name="provider"]')) {
    if (app.edit) collectDraft();
    render();
    if (field.name==="provider" && field.value==="gemini") {
      try {
        await fetchGemini();
        if ($("#step-gemini-model") && !$("#workspace :focus")) render();
      } catch(error) {notice(error.message,true);}
    }
  }
  if (field.matches("#chat-model,#chat-effort")) app.chatSettings=modelValue("chat");
  if (field.id==="chat-picker" && field.value!==app.chatId) {
    app.chatId=field.value;
    try {await loadView();} catch(error) {notice(error.message,true);}
  }
  if (field.id==="replace-source-file" && field.files[0]) {
    const origin=chapterKey();
    try {
      const file=field.files[0];
      if (file.size>6*1024*1024) throw Error("Chọn tệp TXT tối đa 6 MB.");
      const raw=await file.text();
      if (raw.length>2000000) throw Error("Văn bản vượt quá 2 triệu ký tự.");
      if (chapterKey()!==origin) return;
      const saved=editorDrafts().source;
      editorDrafts().source={value:raw,revision:saved?.revision??app.data.sourceRevision};
      if (app.panel==="source" && app.page==="flow") render();
    } catch(error) {notice(error.message,true);}
  }
  if (field.id==="script-scene") {app.ui.scene=field.value;render();}
  if (field.id==="repair-scene") {
    const draft=repairDraft();
    draft.scene=field.value;
    const pick=selectedRepair(draft);
    if (pick && draft.issue && !pick.issues.some(issue=>pick.section+"#"+issue.number===draft.issue.id)) draft.issue=null;
    render();
  }
  if (field.id==="repair-include") {
    const draft=repairDraft();
    draft.selected.set(draft.scene,field.checked);
    refreshRepairActions();
  }
  if (field.id==="source-file" && field.files[0]) {
    try {$("#source-text").value=await field.files[0].text();}
    catch(error){notice(error.message,true);}
  }
  if (field.id==="reader-mode") {
    currentFlow3().stopAtReader=field.value==="reader";
    refreshActivity();
  }
  if (field.id==="reader-choice") showReader(field.value);
  if (field.id==="image-choice") {
    selectImage(app.data.images.find(item=>item.id===field.value));
  }
  if (field.id==="scene-group-choice") {
    app.ui.sceneGroup=field.value;
    render();
  }
  if (field.id==="video-choice") {app.ui.video=field.value;render();}
  if (field.id==="line-choice") {app.ui.line=field.value;render();}
  if (field.id==="voice-choice") {app.ui.voice=field.value;}
  if (field.id==="speaker-choice") {app.ui.speaker=field.value;}
});
document.addEventListener("input",event=>{
  const field=event.target;
  if (field.id==="repair-guidance") repairDraft().guidance.set(field.dataset.key,field.value);
  if(field.id==="chat-message") chatDrafts.set(chatKey(),field.value);
  if (field.matches('[data-form="step-config"] input,[data-form="step-config"] textarea')) keepStepConfig(field);
  if (field.id==="chapter-source") {
    editorDrafts().source={value:field.value,revision:field.form.dataset.revision};
    $("#source-length").textContent=field.value.length.toLocaleString("vi-VN")+" ký tự";
  }
  if (field.id==="image-prompt") {
    app.ui.imagePrompts??=new Map();
    const item=app.data.images.find(row=>row.id===app.ui.image);
    const draft=app.ui.imagePrompts.get(item.id);
    app.ui.imagePrompts.set(item.id,{value:field.value,revision:draft?.revision??item.imageRevision});
    refreshImageControls();
  }
  if (field.id==="image-repair") {
    const item=app.data.images.find(row=>row.id===app.ui.image);
    if (item) keepImageRepair(app.ui,item,field.value);
    refreshImageControls();
  }
  if (field.form?.dataset.form==="scene-group") {
    app.ui.sceneDrafts??=new Map();
    const id=field.form.dataset.id;
    const draft=app.ui.sceneDrafts.get(id);
    const {variant,staging}=Object.fromEntries(new FormData(field.form));
    app.ui.sceneDrafts.set(id,{variant,staging,revision:draft?.revision??field.form.dataset.revision});
    refreshChapterImageControls();
  }
  if (field.id==="script-json") scriptDraft().json=field.value;
  if (field.dataset.scriptKey) copyScriptField(field);
  if (field.matches('[data-form="image-mask"] input[type="number"]')) updateMaskPreview(field.form);
  if(event.target.matches('[data-form="audition"] textarea')) app.ui.sample=event.target.value;
});
async function start() {
  try {
    await refreshCatalogue();
    const saved=JSON.parse(localStorage.getItem("truyen-studio-selection")||"{}");
    if (Object.hasOwn(panelNames,saved.panel)) app.panel=saved.panel;
    const project=app.boot.projects.find(item=>item.id===saved.story)||app.boot.projects[0];
    if (project) {
      const chapter=project.chapters.find(item=>item.number===saved.chapter) ||
        project.chapters.find(item=>!item.published)||project.chapters.at(-1);
      app.story=project.id; app.chapter=chapter?.number||0;
      app.scope=saved.story===project.id&&Object.hasOwn(chapterScopes,saved.scope)?saved.scope:"2";
      if (saved.story===app.story && saved.chapter===app.chapter && typeof saved.chatId==="string") app.chatId=saved.chatId;
      await loadView(false);
    } else render();
  } catch(error) {
    $("#workspace").innerHTML=callout(error.message,"error");
  }
  fetchAccount().catch(()=>{});
  fetchGemini().then(()=>{
    if (currentNode()?.settings?.provider==="gemini"&&!$("#workspace :focus")) render();
  }).catch(()=>{});
  refreshActiveJobs().catch(()=>{});
  const header=$(".studio-header");
  new ResizeObserver(()=>document.documentElement.style.setProperty("--top",header.offsetHeight+"px")).observe(header);
  setInterval(()=>fetchAccount().catch(()=>{}),6500);
  setInterval(()=>{
    if (modal.open && $("#gemini-quota")) fetchGemini().catch(()=>{});
  },30000);
  setInterval(()=>refreshActiveJobs().catch(()=>{}),2500);
  setInterval(()=>document.querySelectorAll("[data-step-clock]").forEach(clock=>{
    clock.textContent=durationText(Math.max(0,Date.now()/1000-Number(clock.dataset.stepClock)));
  }),1000);
}
start();
