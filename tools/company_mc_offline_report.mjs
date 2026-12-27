import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";

export function renderOfflineReport(input){
 const p=input.projection,s=input.supplement;
 const required=(x,msg)=>{if(!x)throw Error(msg)};
 const digest=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
 const date=x=>typeof x==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&!Number.isNaN(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
 const count=x=>Number.isSafeInteger(x)&&x>=0;
 const metric=x=>x===null||count(x);
 const val=x=>x===null?"неизвестно":count(x)?String(x):(()=>{throw Error("invalid count");})();
 const esc=x=>String(x).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
 const stable=x=>x===null||typeof x!=="object"?JSON.stringify(x):Array.isArray(x)?"["+x.map(stable).join(",")+"]":"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";
 required(digest(input.base_brief_sha256)&&date(input.as_of)&&date(input.supplement_as_of),"invalid source date or hash");
 required(s.schema==="company.mc.source-supplements/1"&&s.base_brief_sha256===input.base_brief_sha256&&digest(s.remote_report_sha256),"supplement source binding");
 required(p.coverage==="partial"&&p.actual_acceptance_verified===false&&p.complete_company_coverage===false&&s.projection.coverage==="supplemental_partial"&&s.projection.local_counts_modified===false&&s.projection.actual_acceptance_verified===false&&s.projection.complete_company_coverage===false&&s.projection.remote_current_verified===false,"invalid coverage qualification");
 required(stable(p.summary)===stable(s.local_summary),"summary not bound");
 required(Array.isArray(p.cards)&&Array.isArray(s.projection.cards)&&p.cards.length===p.summary.projects&&s.projection.cards.length===p.cards.length,"identity set");
 const byId=new Map(s.projection.cards.map(c=>[c.project_id,c]));
 required(byId.size===p.cards.length&&new Set(p.cards.map(c=>c.project_id)).size===p.cards.length&&new Set(p.cards.map(c=>c.label)).size===p.cards.length,"duplicate project");
 const coverage={
 "examined_native_boards_partial":["observed","Доски источника прочитаны; охват частичный"],
 "no_native_board_observed_in_examined_path":["none","Доски не найдены в проверенном пути"],
 "source_unknown_or_shared_attribution":["unknown","Источники не подтверждены или общие"]
 };
 const remoteKey="public_remote_main_observed",isolatedKey="isolated_local_commit_not_canonical";
 const scopeName={[remoteKey]:"Удалённый main, снимок",[isolatedKey]:"Нека­нонический локальный коммит"};
 const totals=p.summary.marker_id_counts,rr=s.projection.summary[remoteKey],ii=s.projection.summary[isolatedKey];
 required([totals.checked_unverified,totals.open,totals.unknown_duplicate_id,p.summary.native_boards,p.summary.unparsed_marker_rows,rr.counts.open_markers,ii.counts.open_markers].every(metric),"summary count shape");
 // Supplemental totals describe only known values, not every observed project.
 const supplementalMetrics=["native_boards","open_markers","literal_definition_ids","unparsed_marker_rows"];
 const exactMetrics=o=>o!==null&&typeof o==="object"&&!Array.isArray(o)&&
  Object.keys(o).length===supplementalMetrics.length&&supplementalMetrics.every(k=>Object.hasOwn(o,k));
 for(const [scope,summary] of [[remoteKey,rr],[isolatedKey,ii]]){
  required(summary&&count(summary.observed_projects)&&summary.observed_projects<=p.cards.length&&
   exactMetrics(summary.counts)&&exactMetrics(summary.known_observations),"invalid supplemental metric coverage");
  const rows=[];
  for(const c of s.projection.cards){
   required(Array.isArray(c.supplements),"invalid supplements");
   const matches=c.supplements.filter(a=>a?.source_scope===scope);
   required(matches.length<=1,"duplicate supplemental project scope");
   for(const a of matches){
    required(a.project_id===c.project_id&&exactMetrics(a.counts)&&Object.values(a.counts).every(metric),"invalid supplemental metric row");
    rows.push(a);
   }
  }
  required(rows.length===summary.observed_projects,"supplemental observed project count mismatch");
  for(const k of supplementalMetrics){
   const values=rows.map(a=>a.counts[k]).filter(v=>v!==null);
   const sum=values.length?values.reduce((n,v)=>n+v,0):null;
   required(metric(sum)&&count(summary.known_observations[k])&&summary.known_observations[k]<=summary.observed_projects&&
    summary.known_observations[k]===values.length&&summary.counts[k]===sum,"supplemental metric does not match known observations");
  }
 }
 const knownCoverage=(summary,key)=>`<small>(данные по ${summary.known_observations[key]} из ${summary.observed_projects} проектов)</small>`;
 const markerParts=[totals.checked_unverified,totals.open,totals.unknown_duplicate_id];
 const markerTotal=markerParts.every(count)?markerParts.reduce((a,b)=>a+b,0):null;
 const priorityLabel=input.owner_priority_project??null;
 required(priorityLabel===null||typeof priorityLabel==="string"&&p.cards.some(c=>c.label===priorityLabel),"unknown priority label");
 const scopedLabels=key=>s.projection.cards.filter(c=>c.supplements.some(a=>a.source_scope===key)).map(c=>c.label).sort((a,b)=>a.localeCompare(b,"ru")).join(", ")||"Не предоставлено";
 const stat=(label,n,sub="")=>`<div class="stat"><b>${esc(val(n))}</b><span>${esc(label)}</span>${sub?`<small>${esc(sub)}</small>`:""}</div>`;
 const dt=(label,n)=>`<div><dt>${esc(label)}</dt><dd class="${n===null?"muted":""}">${esc(val(n))}</dd></div>`;
 // This is a separate point-in-time observation of only the prior pinned paths.
 // It does not replace the historical local or supplemental counts.
 const refresh=input.current_refresh,assessment=input.current_refresh_age;
 required(assessment===undefined||refresh!==undefined,"refresh age requires a refresh");
 const currentPrimary=new Map(),currentSupplement=new Map(),unrefreshed=new Map();
 const ageState=r=>!r?"unknown":
  Date.parse(assessment.assessed_at)-Date.parse(r.observed_utc)>assessment.max_age_seconds*1000?
   "stale":"within_threshold";
 const ageLabel=r=>{
  if(assessment===undefined)return "";
  const state=ageState(r);
  const label={stale:"Наблюдение устарело",within_threshold:"Возраст наблюдения в пределах порога",
               unknown:"Возраст неизвестен: наблюдение отсутствует"}[state];
  return `<p data-refresh-age="${state}">${label}.</p>`;
 };
 let refreshSummary="";
 if(refresh!==undefined){
  const iso=x=>typeof x==="string"&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(x)&&!Number.isNaN(Date.parse(x))&&new Date(x).toISOString()===x;
  const oid=x=>typeof x==="string"&&/^[a-f0-9]{40}$/.test(x);
  const exactKeys=(o,keys)=>o!==null&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).length===keys.length&&keys.every(k=>Object.hasOwn(o,k));
  const pk=["native_boards","checked_unverified","open","unknown_duplicate_id","unparsed_marker_rows"],
        sk=["native_boards","open_markers","checked_unverified","unknown_duplicate_id","unparsed_marker_rows"];
  const sumRows=(rows,keys)=>Object.fromEntries(keys.map(k=>{const vals=rows.map(r=>r.counts[k]);return [k,vals.length&&vals.every(count)?vals.reduce((a,b)=>a+b,0):null]}));
  const baseById=new Map(p.cards.map(c=>[c.project_id,c]));
  const repos=new Set();
  const validateRow=(row,scope,keys)=>{
   const c=baseById.get(row.project_id);
   required(c&&c.label===row.label&&typeof row.repository==="string"&&/^[A-Za-z0-9_.-]+$/.test(row.repository)&&!repos.has(row.repository.toLowerCase())&&row.source_scope===scope&&oid(row.base_commit)&&oid(row.current_commit)&&iso(row.observed_utc)&&row.observed_utc<=refresh.as_of&&row.observed_utc.slice(0,10)===refresh.date&&row.complete_project_coverage===false&&row.actual_acceptance_verified===false&&exactKeys(row.counts,keys),"invalid current observation");
   repos.add(row.repository.toLowerCase());
   return c;
  };
  required(refresh&&refresh.schema==="company.mc.current-refresh/1"&&digest(input.base_inventory_sha256)&&refresh.base_inventory_sha256===input.base_inventory_sha256&&digest(refresh.primary_refresh_report_sha256)&&digest(refresh.supplemental_refresh_report_sha256)&&refresh.scope==="confirmed_current_remote_revision_for_prior_exact_board_paths_only; no new path discovery; historical local and supplemental reports unchanged"&&date(refresh.date)&&iso(refresh.as_of)&&refresh.as_of.slice(0,10)===refresh.date&&refresh.date>=input.as_of&&refresh.date>=input.supplement_as_of&&refresh.complete_company_coverage===false&&refresh.actual_acceptance_verified===false&&refresh.live_monitoring===false&&refresh.base_projection_modified===false,"invalid refresh binding or qualification");
  if(assessment!==undefined)
   required(exactKeys(assessment,["assessed_at","max_age_seconds"])&&iso(assessment.assessed_at)&&
    assessment.assessed_at>=refresh.as_of&&count(assessment.max_age_seconds)&&
    assessment.max_age_seconds<=Math.floor(Number.MAX_SAFE_INTEGER/1000),"invalid refresh age assessment");
  const a=refresh.primary,b=refresh.supplemental;
  required(a&&b&&Array.isArray(a.rows)&&Array.isArray(a.unrefreshed_rows)&&Array.isArray(b.rows)&&a.observed_projects===a.rows.length&&a.unrefreshed_projects===a.unrefreshed_rows.length&&b.observed_projects===b.rows.length&&a.rows.length+a.unrefreshed_rows.length===p.cards.length,"refresh coverage mismatch");
  for(const r of a.rows){
   const c=validateRow(r,"prior_pinned_native_boards_at_observed_public_remote_main",pk);
   const prior={native_boards:c.counts.native_boards_observed,checked_unverified:c.counts.checked_unverified,open:c.counts.open,unknown_duplicate_id:c.counts.unknown_duplicate_id,unparsed_marker_rows:c.counts.unparsed_marker_rows};
   required(!currentPrimary.has(r.project_id)&&c.coverage==="examined_native_boards_partial"&&c.source_commit===r.base_commit&&Object.values(r.counts).every(count)&&stable(prior)===stable(r.counts)&&((r.verification_method==="same_exact_commit_and_prior_verified_content"&&r.current_commit===r.base_commit)||(r.verification_method==="all_scoped_files_read_exact_current_commit_oid_sha_bytes_equal")),"primary refresh does not match prior observed paths and counts");
   currentPrimary.set(r.project_id,r);
  }
  for(const r of a.unrefreshed_rows){
   const c=baseById.get(r.project_id);
   required(c&&c.label===r.label&&!currentPrimary.has(r.project_id)&&!unrefreshed.has(r.project_id)&&r.current_observation===null&&r.current_counts===null&&["outside_verified_primary_refresh_scope","prior_exact_pins_unavailable_remote"].includes(r.reason),"unrefreshed identity or unknown mismatch");
   unrefreshed.set(r.project_id,r);
  }
  for(const r of b.rows){
   validateRow(r,remoteKey,sk);
   const prior=byId.get(r.project_id)?.supplements.filter(x=>x.source_scope===remoteKey)??[];
   required(prior.length===1&&!currentSupplement.has(r.project_id)&&r.base_commit===prior[0].source_commit&&r.current_commit===r.base_commit&&r.verification_method==="same_exact_commit_as_prior_accepted_supplement"&&typeof prior[0].source_id==="string"&&prior[0].source_id.split("/").slice(-1)[0].toLowerCase()===r.repository.toLowerCase()&&count(r.counts.native_boards)&&r.counts.native_boards===prior[0].counts.native_boards&&count(r.counts.open_markers)&&r.counts.open_markers===prior[0].counts.open_markers&&r.counts.checked_unverified===null&&r.counts.unknown_duplicate_id===null&&r.counts.unparsed_marker_rows===null,"supplemental refresh does not match prior pin and counts");
   currentSupplement.set(r.project_id,r);
  }
  required(stable(a.counts)===stable(sumRows(a.rows,pk))&&stable(b.counts)===stable(sumRows(b.rows,sk))&&refresh.isolated?.refresh_performed===false&&refresh.isolated.current_observations===null&&refresh.isolated.reason==="isolated_noncanonical_source_not_reexamined","refresh totals or isolated qualification mismatch");
  let ageSummary="";
  if(assessment!==undefined){
   const tally=rows=>{
    const states={within_threshold:0,stale:0,unknown:0};
    for(const row of rows)states[ageState(row)]++;
    return `в пределах порога ${states.within_threshold}, устарело ${states.stale}, неизвестно ${states.unknown}`;
   };
   const primary=p.cards.map(c=>currentPrimary.get(c.project_id));
   const supplemental=s.projection.cards.filter(c=>c.supplements.some(r=>r.source_scope===remoteKey))
    .map(c=>currentSupplement.get(c.project_id));
   ageSummary=`<div aria-label="Возраст наблюдений"><p>Возраст на ${esc(assessment.assessed_at)} UTC; порог ${assessment.max_age_seconds} с. Основные источники: ${tally(primary)}. Дополнительные (по прежним публичным источникам): ${tally(supplemental)}.</p><p>Оценка по переданным датам. Устаревшие количества остаются наблюдениями на свою дату; порог не подтверждает полноту, текущий статус задач или приёмку.</p></div>`;
  }
  refreshSummary=`<section class="refresh-summary" aria-label="Повторное наблюдение известных источников"><h3>Повторное наблюдение remote main · ${esc(refresh.as_of)} UTC</h3><p><strong>${a.observed_projects} из ${p.cards.length} проектов</strong> — проверены прежние точные пути; ${a.unrefreshed_projects} проектов — текущее основное наблюдение неизвестно. Известные доски: ${val(a.counts.native_boards)}; открытые маркеры: ${val(a.counts.open)}; отметки без приёмки: ${val(a.counts.checked_unverified)}; дубли ID: ${val(a.counts.unknown_duplicate_id)}; неразобранные строки: ${val(a.counts.unparsed_marker_rows)}.</p><p><strong>Отдельно дополнительные remote main:</strong> ${b.observed_projects} проектов; ${val(b.counts.native_boards)} прежних досок; ${val(b.counts.open_markers)} открытых маркеров. Не канонический локальный источник не перепроверен. Эти показатели не добавляются к исторической базе.</p>${ageSummary}<small>Это observation в указанный момент, не непрерывный мониторинг и не полное покрытие проекта. Primary report SHA-256: <code>${esc(refresh.primary_refresh_report_sha256)}</code>; supplemental report SHA-256: <code>${esc(refresh.supplemental_refresh_report_sha256)}</code>.</small></section>`;
 }
 const currentBlock=c=>{
  if(refresh===undefined)return "";
  const r=currentPrimary.get(c.project_id);
  if(!r){const why=unrefreshed.get(c.project_id).reason==="prior_exact_pins_unavailable_remote"?"Прежние точные исходники недоступны удалённо.":"За пределами проверенного основного охвата.";
   return `<section class="current unknown" data-current-primary="unknown"><h4>Основное remote main: неизвестно</h4><p>${esc(why)} Текущий коммит и текущие количества не подтверждены.</p>${ageLabel(r)}</section>`;}
  const method=r.current_commit===r.base_commit?"та же ревизия":"прежние точные файлы совпали по содержанию";
  return `<section class="current observed" data-current-primary="known"><h4>Основное remote main: наблюдалось</h4><p>UTC ${esc(r.observed_utc)} · коммит <code title="${esc(r.current_commit)}">${esc(r.current_commit.slice(0,12))}</code> · ${esc(method)}</p>${ageLabel(r)}<dl>${dt("Прежние доски",r.counts.native_boards)}${dt("Открытые маркеры",r.counts.open)}${dt("Отметки без приёмки",r.counts.checked_unverified)}${dt("Дубли ID",r.counts.unknown_duplicate_id)}${dt("Неразобранные строки",r.counts.unparsed_marker_rows)}</dl><small>Охват частичный; приёмка не установлена.</small></section>`;
 };
 const supplementCurrent=(c,a)=>{
  if(refresh===undefined)return "";
  if(a.source_scope===isolatedKey)return '<p class="muted" data-current-supplement="unknown">Изолированный неканонический источник не перепроверен.</p>';
  const r=currentSupplement.get(c.project_id);
  if(!r)return `<p class="muted" data-current-supplement="unknown">Дополнительное текущее наблюдение неизвестно.</p>${ageLabel(r)}`;
  return `<div class="supp-current" data-current-supplement="known"><h4>Дополнительное remote main: наблюдалось</h4><p>UTC ${esc(r.observed_utc)} · коммит <code title="${esc(r.current_commit)}">${esc(r.current_commit.slice(0,12))}</code> · та же ревизия.</p>${ageLabel(r)}<dl>${dt("Прежние доски",r.counts.native_boards)}${dt("Открытые маркеры",r.counts.open_markers)}${dt("Отметки без приёмки",r.counts.checked_unverified)}${dt("Дубли ID",r.counts.unknown_duplicate_id)}${dt("Неразобранные строки",r.counts.unparsed_marker_rows)}</dl></div>`;
 };
 // A local-object receipt is not a current remote-main observation. Render the
 // supplied prior subset separately and never overwrite either existing layer.
 const local=input.local_board_review, localByProject=new Map();
 let localSummary="";
 if(local!==undefined){
  const oid=x=>typeof x==="string"&&/^[a-f0-9]{40}$/.test(x),utc=x=>typeof x==="string"&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$/.test(x)&&!Number.isNaN(Date.parse(x))&&new Date(x).toISOString()===x.replace(/Z$/,"").padEnd(23,".000")+"Z";
  const fields=(v,keys)=>v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
  const ids=["project_id","source_scope","repository","path"],fp=["blob_oid","sha256","bytes"],
        marks=["checked_unverified","open","unknown_duplicate_id","unknown_marker","unparsed_marker_rows","marker_occurrences"];
  const primaryKey="prior_pinned_native_boards_at_observed_public_remote_main";
  const statusKnown=["unchanged_text_counted","changed_text_counted"];
  const statusUnknown=["unknown_missing_receipt","unknown_inconsistent_fingerprint","unchanged_fingerprint_counts_not_recomputed","unknown_changed_content_without_text","unknown_invalid_text_encoding","unknown_receipt_content_mismatch"];
  const key=r=>JSON.stringify(ids.map(k=>r[k])),finger=r=>Object.fromEntries(fp.map(k=>[k,r[k]]));
  const validFp=o=>fields(o,fp)&&oid(o.blob_oid)&&digest(o.sha256)&&count(o.bytes);
  const validPath=x=>typeof x==="string"&&x.trim()===x&&!/[\\\u0000\r\n]/.test(x)&&x.split("/").at(-1)==="tasks.md"&&!x.split("/").some(k=>["",".",".."].includes(k));
  const falseFlags=(o,keys)=>o&&keys.every(k=>o[k]===false);
  required(local&&local.schema==="company.mc.local-board-review-input/1"&&local.base_brief_sha256===input.base_brief_sha256&&digest(input.base_inventory_sha256)&&local.base_inventory_sha256===input.base_inventory_sha256&&digest(local.receipt_report_sha256)&&Array.isArray(local.prior_boards)&&local.prior_boards.length>0,"invalid local review binding");
  const report=local.report,review=report?.receipt_review;
  required(report?.schema==="company.mc.local-board-read-review/1"&&report.scope==="explicit_local_git_objects_only"&&falseFlags(report,["remote_current_verified","complete_company_coverage","actual_acceptance_verified","execution_authorized","historic_base_modified"])&&Array.isArray(report.missing)&&review?.schema==="company.mc.supplied-board-receipt-review/1"&&review.scope==="supplied_prior_board_paths_only"&&falseFlags(review,["receipt_authentication_verified","complete_company_coverage","actual_acceptance_verified","execution_authorized","historic_base_modified"])&&Array.isArray(review.source_results)&&review.source_results.length===local.prior_boards.length&&Array.isArray(review.project_scope_summaries),"invalid local report qualification");
  const baseCards=new Map(p.cards.map(c=>[c.project_id,c])),prior=new Map(),pathKeys=new Set(),groups=new Map(),repoPins=new Map();
  for(const b of local.prior_boards){
   const c=baseCards.get(b.project_id),repo=typeof b.repository==="string"?b.repository.toLowerCase():"",pathKey=JSON.stringify([repo,b.path]);
   const priorRemote=byId.get(b.project_id)?.supplements.filter(a=>a.source_scope===remoteKey)??[];
   const priorCount=b.source_scope===primaryKey?c?.counts.native_boards_observed:priorRemote[0]?.counts.native_boards;
   const pinOK=b.source_scope===primaryKey?c?.coverage==="examined_native_boards_partial"&&b.base_commit===c.source_commit:b.source_scope===remoteKey&&priorRemote.length===1&&b.base_commit===priorRemote[0].source_commit&&priorRemote[0].source_id.split("/").at(-1).toLowerCase()===repo;
   required(fields(b,[...ids,...fp,"base_commit"])&&c&&/^[a-z0-9][a-z0-9_.-]*$/.test(repo)&&validPath(b.path)&&oid(b.base_commit)&&validFp(finger(b))&&pinOK&&count(priorCount)&&priorCount>0&&!prior.has(key(b))&&!pathKeys.has(pathKey)&&(!repoPins.has(repo)||repoPins.get(repo)===b.base_commit),"invalid prior local board identity or pin");
   prior.set(key(b),b);pathKeys.add(pathKey);repoPins.set(repo,b.base_commit);
   const gkey=JSON.stringify([b.project_id,b.source_scope]);
   if(!groups.has(gkey))groups.set(gkey,{project_id:b.project_id,source_scope:b.source_scope,priorCount,rows:[]});
   groups.get(gkey).rows.push(null);
   required(groups.get(gkey).rows.length<=priorCount,"supplied board count exceeds prior scope");
  }
  const seen=new Set(),unknownMissing=new Set(),currentPins=new Map();
  for(const r of review.source_results){
   const b=prior.get(key(r)),g=groups.get(JSON.stringify([r.project_id,r.source_scope]));
   required(b&&g&&!seen.has(key(r))&&fields(r,[...ids,"base_commit","prior_fingerprint","current_commit","supplied_current_fingerprint","supplied_observed_utc","status","counts"])&&r.base_commit===b.base_commit&&stable(r.prior_fingerprint)===stable(finger(b))&&(statusKnown.includes(r.status)||statusUnknown.includes(r.status)),"local receipt outside supplied prior scope");
   seen.add(key(r));
   const repo=r.repository.toLowerCase();
   if(r.status==="unknown_missing_receipt"){
    required(r.current_commit===null&&r.supplied_current_fingerprint===null&&r.supplied_observed_utc===null&&r.counts===null,"missing receipt contains observations");
    unknownMissing.add(key(r));
   }else{
    required(oid(r.current_commit)&&validFp(r.supplied_current_fingerprint)&&utc(r.supplied_observed_utc)&&(!currentPins.has(repo)||currentPins.get(repo)===r.current_commit),"invalid local observation metadata");
    currentPins.set(repo,r.current_commit);
    if(statusKnown.includes(r.status)){
     const f=r.supplied_current_fingerprint,same=f.sha256===b.sha256;
     required((f.blob_oid===b.blob_oid)===same&&(!same||f.bytes===b.bytes)&&(r.current_commit!==b.base_commit||same)&&same===(r.status==="unchanged_text_counted")&&fields(r.counts,marks)&&Object.values(r.counts).every(count),"invalid counted local receipt");
     const q=r.counts,min=q.checked_unverified+q.open+q.unknown_marker+q.unparsed_marker_rows+2*q.unknown_duplicate_id;
     required(q.marker_occurrences>=min&&(q.unknown_duplicate_id!==0||q.marker_occurrences===min),"local marker conservation");
    }else required(r.counts===null,"unknown local receipt must have null counts");
   }
   g.rows[g.rows.indexOf(null)]=r;
  }
  required(seen.size===prior.size&&report.missing.length===unknownMissing.size,"local receipt coverage mismatch");
  const missingSeen=new Set();
  for(const m of report.missing){
   required(fields(m,[...ids,"reason"])&&unknownMissing.has(key(m))&&!missingSeen.has(key(m))&&["unknown_local_repository_not_supplied","unknown_exact_local_board_unreadable"].includes(m.reason),"local missing list mismatch");missingSeen.add(key(m));
  }
  const sums=new Map();
  for(const a of review.project_scope_summaries){
   const gkey=JSON.stringify([a.project_id,a.source_scope]),g=groups.get(gkey);
   required(g&&!sums.has(gkey)&&fields(a,["project_id","source_scope","expected_prior_paths","counted_paths","paths_without_recomputed_counts","counts"]),"invalid local scope summary");
   const known=g.rows.filter(r=>r.counts!==null);
   const totals=known.length===g.rows.length?Object.fromEntries(marks.map(k=>[k,known.reduce((n,r)=>n+r.counts[k],0)])):null;
   required(a.expected_prior_paths===g.rows.length&&a.counted_paths===known.length&&a.paths_without_recomputed_counts===g.rows.length-known.length&&stable(a.counts)===stable(totals),"local scope summary mismatch");
   sums.set(gkey,a);
   if(!localByProject.has(g.project_id))localByProject.set(g.project_id,[]);
   localByProject.get(g.project_id).push({...g,summary:a});
  }
  required(sums.size===groups.size,"missing local scope summary");
  localSummary=`<section class="refresh-summary" aria-label="Локальные исходные доски"><h3>Отдельное локальное чтение Git-объектов</h3><p>${prior.size} явно указанных путей; ${review.source_results.filter(r=>r.counts!==null).length} с пересчитанными маркерами; ${review.source_results.filter(r=>r.status==="changed_text_counted").length} с изменившимся исходным текстом; остальные неизвестны. Это не проверка текущего remote main. Исторические и удалённые данные не заменяются.</p><small>SHA-256 входного отчёта <code>${esc(local.receipt_report_sha256)}</code>; структурная сверка, не аутентификация источника.</small></section>`;
 }
 const localBlock=c=>{
  if(local===undefined)return "";
  const groups=localByProject.get(c.project_id)??[];
  if(!groups.length)return '<section class="current unknown" data-local-board="unknown"><h4>Локальное чтение: не предоставлено</h4><p>Количество пересчитанных маркеров неизвестно.</p></section>';
  return groups.map(g=>{
   const a=g.summary,scope=g.source_scope===remoteKey?"Дополнительный исторический scope":"Основной исторический scope";
   const counted=g.rows.map(r=>`<li><code>${esc(r.path)}</code> · ${r.counts===null?"неизвестно":r.status==="changed_text_counted"?"исходный текст изменён":"исходный текст без изменений"}${r.current_commit===null?"":` · локальный коммит <code>${esc(r.current_commit.slice(0,12))}</code>, UTC ${esc(r.supplied_observed_utc)}`}${r.counts===null?"":` · открытых маркеров ${val(r.counts.open)}, отметок без приёмки ${val(r.counts.checked_unverified)}, неизвестных ID/маркеров/строк ${val(r.counts.unknown_duplicate_id)}/${val(r.counts.unknown_marker)}/${val(r.counts.unparsed_marker_rows)}`}</li>`).join("");
   const totals=a.expected_prior_paths===g.priorCount?a.counts:null;
   return `<section class="current ${totals===null?"unknown":"observed"}" data-local-board="${totals===null?"partial":"counted"}"><h4>Локальное чтение · ${esc(scope)}</h4><p>Предоставлено ${a.expected_prior_paths} из ${g.priorCount} ранее наблюдавшихся досок; пересчитано ${a.counted_paths}. Совпадение количества путей не доказывает полноту проекта.</p><dl>${dt("Открытые (только данные пути)",totals?.open??null)}${dt("Отметки без приёмки",totals?.checked_unverified??null)}${dt("Дубли ID",totals?.unknown_duplicate_id??null)}${dt("Неизвестные маркеры",totals?.unknown_marker??null)}${dt("Неразобранные строки",totals?.unparsed_marker_rows??null)}</dl><details><summary>Пути и локальные наблюдения</summary><ul>${counted}</ul></details><small>Не current remote main; результат не подтверждает приёмку.</small></section>`;
  }).join("");
 };
 // This is a sanitized summary supplied by the caller, not the admitted
 // F11 reader. It cannot change the separate project/task-board scopes.
 const watch=input.source_watch_summary;
 let watchSummary="";
 if(watch!==undefined){
  const keys=["changed_source_review_required","observed_source_unchanged","unscoped_repo_activity_review","incomplete_source_evidence","existing_os_collector_review_required"];
  const flags=["automatic_approval","automatic_source_repin","canonical_status_modified","organizational_authority_provided","execution_authorized","business_stage_updated","actual_acceptance_verified"];
  const fields=(v,k)=>v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===k.length&&k.every(x=>Object.hasOwn(v,x));
  // Preserve all supplied fractional precision for ordering and the threshold.
  const utcMicros=x=>{
   if(typeof x!=="string")return null;
   const m=/^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,6}))?(?:Z|\+00:00)$/.exec(x);
   if(!m)return null;
   const second=Date.parse(m[1]+"Z");
   if(!Number.isSafeInteger(second)||new Date(second).toISOString().slice(0,19)!==m[1])return null;
   return BigInt(second)*1000n+BigInt((m[2]??"").padEnd(6,"0"));
  };
  const scanned=utcMicros(watch?.scanned_at),assessed=utcMicros(watch?.assessed_at);
  required(fields(watch,["schema","source_schema","scanned_at","assessed_at","source_as_of","report_sha256","source_sha256","source_blob","coverage",...flags])
    &&watch.schema==="company.mc.existing-source-watch-summary/1"&&watch.source_schema==="arvectum.company.project-source-watch-report/1"
    &&watch.source_as_of==="2026-11-20"&&watch.source_sha256==="1911e34f4056d7201bae5524c366be698079da581219ff30aa244b87f1e1b126"&&watch.source_blob==="c4addaacf3381f789f2798d0b74cd2413a45d60e"
    &&digest(watch.report_sha256)&&scanned!==null&&(watch.assessed_at===null||assessed!==null&&assessed>=scanned)
    &&flags.every(k=>watch[k]===false)&&fields(watch.coverage,["projects","source_refs","os_exact_paths_delegated","review_signals"])
    &&watch.coverage.projects===22&&watch.coverage.source_refs===35&&watch.coverage.os_exact_paths_delegated===5
    &&fields(watch.coverage.review_signals,keys)&&keys.every(k=>metric(watch.coverage.review_signals[k])),"invalid supplied source-watch summary");
  const signals=watch.coverage.review_signals,known=keys.filter(k=>signals[k]!==null);
  const knownSum=known.reduce((a,k)=>a+signals[k],0);
  required(knownSum<=22&&(known.length!==keys.length||knownSum===22),"source-watch review-signal coverage mismatch");
  const elapsed=watch.assessed_at===null?null:assessed-scanned;
  const freshness=elapsed===null?"unknown":elapsed>108000000000n?"stale":"within_threshold";
  const ageText=elapsed===null?"Возраст на момент сверки неизвестен.":`Возраст на ${esc(watch.assessed_at)} UTC: ≈${(Number(elapsed)/3600000000).toFixed(1)} ч; ${freshness==="stale"?"снимок за порогом 30 ч":"снимок в пределах 30 ч"}.`;
  const qualified=known.length===keys.length?"Все 22 проекта распределены по переданным сигналам.":`Числа известны для ${known.length} из 5 категорий, сумма известных сигналов ${knownSum} из 22; остальные значения неизвестны.`;
  watchSummary=`<section class="refresh-summary" data-source-watch="supplied" data-watch-freshness="${freshness}" aria-label="Отдельный существующий Company Source Watch"><h3>Существующий Company Source Watch · отдельный снимок</h3><p>Проверка ${esc(watch.scanned_at)} UTC · историческая бизнес-очередь от ${esc(watch.source_as_of)}: 22 проекта, 35 ссылок на источники. Это не охват ${p.summary.projects} проектных карточек с задачами и не сумма задач.</p><p>${ageText} Порог — только индикатор возраста сохранённого отчёта, не здоровье сборщика.</p><div class="summary">${stat("Изменения отслеживаемых файлов",signals.changed_source_review_required)}${stat("Отслеживаемые файлы без изменений",signals.observed_source_unchanged)}${stat("Другая активность репозиториев",signals.unscoped_repo_activity_review)}${stat("Недостаточно подтверждений",signals.incomplete_source_evidence)}${stat("Отдельное наблюдение WSF-07A",signals.existing_os_collector_review_required)}</div><p>${qualified} Пять точных путей делегированы WSF-07A; это не подтверждает состояние его сборщика. Сигналы требуют сверки, не устанавливают бизнес-статус, исполнение или приёмку.</p><small>SHA-256 предоставленного отчёта <code>${esc(watch.report_sha256)}</code>; SHA-256 источника <code>${esc(watch.source_sha256)}</code>. Отображение только переданной сводки, не аутентификация и не оперативная проверка.</small></section>`;
 }
 const sorted=[...p.cards].sort((a,b)=>Number(b.label===priorityLabel)-Number(a.label===priorityLabel)||a.label.localeCompare(b.label,"ru"));
 const cards=sorted.map(c=>{
  const z=byId.get(c.project_id),cover=coverage[c.coverage];
  required(z&&z.label===c.label&&Object.hasOwn(coverage,c.coverage)&&cover&&Array.isArray(z.supplements)&&c.actual_acceptance_verified===false&&c.remote_current_verified===false,"project mismatch");
  const q=c.counts; const localFields=["native_boards_observed","open","checked_unverified","unknown_duplicate_id","unparsed_marker_rows","strict_parser_pass","strict_parser_hold","roadmap_sources_observed"];localFields.forEach(k=>val(q[k]));
  const supplements=z.supplements.map(a=>{
   required(a.project_id===c.project_id&&a.source_report_sha256===s.remote_report_sha256&&Object.hasOwn(scopeName,a.source_scope)&&typeof a.source_commit==="string"&&/^[a-f0-9]{40}$/.test(a.source_commit),"bad supplemental pin");
   return `<div class="supp ${a.source_scope===isolatedKey?"noncanonical":""}"><h4>${esc(scopeName[a.source_scope])}</h4><p>На ${esc(input.supplement_as_of)} · коммит <code>${esc(a.source_commit.slice(0,12))}</code></p><dl>${dt("Открытые маркеры",a.counts.open_markers)}${dt("Доски",a.counts.native_boards)}${dt("Явные ID требований",a.counts.literal_definition_ids)}${dt("Неразобранные строки",a.counts.unparsed_marker_rows)}</dl>${supplementCurrent(c,a)}</div>`;
  }).join("");
  const id=esc(c.project_id);const pin=typeof c.source_commit==="string"?esc(c.source_commit.slice(0,12)):"неизвестно";
  const localOpen=q.open===null?"unknown":q.open===0?"zero":"has_open";
  const primaryObservation=refresh===undefined?"not_supplied":currentPrimary.has(c.project_id)?"observed":"unknown";
  return `<article class="card" data-project="${id}" data-label="${esc(c.label.toLocaleLowerCase("ru"))}" data-coverage="${cover[0]}" data-supplement="${z.supplements.length?"yes":"no"}" data-local-open="${localOpen}" data-primary-observation="${primaryObservation}" data-priority="${c.label===priorityLabel?"yes":"no"}"><header><h2>${esc(c.label)}</h2>${c.label===priorityLabel?'<span class="p0" title="Приоритет владельца, не результат приёмки">P0 · приоритет владельца</span>':""}</header><p class="status ${cover[0]}">${esc(cover[1])}</p><p class="pin">Локальный снимок на ${esc(input.as_of)} · коммит <code>${pin}</code></p><dl class="metrics">${dt("Открытые маркеры",q.open)}${dt("Отмечено, не принято",q.checked_unverified)}${dt("Дубли: неопределённо",q.unknown_duplicate_id)}${dt("Неразобранные строки",q.unparsed_marker_rows)}${dt("Доски",q.native_boards_observed)}${dt("Строгий разбор PASS",q.strict_parser_pass)}${dt("Строгий разбор HOLD",q.strict_parser_hold)}${dt("Источники roadmap",q.roadmap_sources_observed)}</dl>${currentBlock(c)}${localBlock(c)}${supplements||'<p class="muted empty-supp">Дополнительных наблюдений не предоставлено.</p>'}</article>`;
 }).join("");
 return `<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><meta name="color-scheme" content="dark light"><title>Arvectum Mission Control · снимок ${esc(input.as_of)}</title><style>
 :root{color-scheme:dark;--bg:#101319;--panel:#1b2028;--text:#edf3f7;--muted:#a8b3c0;--line:#333d49;--accent:#79ded0;--gold:#ffca75;--violet:#c1b0ff}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.45 system-ui,-apple-system,sans-serif}main{max-width:1360px;margin:auto;padding:clamp(16px,3vw,36px)}h1,h2,h3,h4,p{margin:0}h1{font-size:clamp(24px,4vw,40px);line-height:1.14}h2{font-size:20px;overflow-wrap:anywhere}h3{font-size:18px}h4{font-size:14px}p{margin:.55em 0}small,.muted,.pin{color:var(--muted)}code{font-size:12px;overflow-wrap:anywhere}.eyebrow{color:var(--accent);font-size:12px;letter-spacing:.13em;font-weight:700}.notice{border-left:4px solid var(--gold);padding:12px;background:#252620;border-radius:5px;margin:16px 0}.summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:12px 0 24px}.stat,.card,.scope{border:1px solid var(--line);background:var(--panel);padding:14px;border-radius:12px}.stat b{display:block;font-size:29px;color:var(--accent);line-height:1.1}.stat span,.stat small{display:block;font-size:13px;margin-top:5px}.scopes{display:grid;grid-template-columns:repeat(auto-fit,minmax(245px,1fr));gap:12px;margin-bottom:22px}.scope b{font-size:25px;color:var(--violet)}.scope .tag{color:var(--violet);font-size:12px;font-weight:700}.controls{display:flex;flex-wrap:wrap;gap:12px;align-items:end;padding:12px 0;border-top:1px solid var(--line)}label{display:flex;flex-direction:column;gap:5px;color:var(--muted);font-size:13px}input,select{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:8px;padding:9px 11px;font:inherit;min-width:140px}input[type=search]{min-width:min(270px,88vw)}input:focus,select:focus{outline:2px solid var(--accent);outline-offset:2px}.result{color:var(--muted);margin:5px 0 12px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,350px),1fr));gap:14px}.card header{display:flex;align-items:flex-start;justify-content:space-between;gap:8px;flex-wrap:wrap}.card[data-priority="yes"]{border:2px solid var(--gold)}.p0{background:#51412e;color:var(--gold);font-size:12px;padding:4px 8px;border-radius:6px;font-weight:700}.status{font-size:13px;border-radius:6px;padding:5px 8px}.observed{color:var(--accent);background:#19332f}.none,.unknown{color:var(--muted);background:#2c3037}.pin{font-size:12px;overflow-wrap:anywhere}dl{margin:8px 0}.metrics,.supp dl{display:grid;grid-template-columns:1fr 1fr;gap:8px 12px}dl div{min-width:0;border-bottom:1px solid var(--line);padding:5px 0}dt{font-size:12px;color:var(--muted)}dd{font-size:16px;font-weight:600;margin:1px 0}dd.muted{font-size:13px;font-weight:400}.supp{border-top:2px solid var(--violet);padding:10px 0 0;margin:12px 0}.supp h4{color:var(--violet)}.supp.noncanonical h4{color:var(--gold)}.supp p,.empty-supp{font-size:12px}.refresh-summary{border:1px solid var(--line);background:var(--panel);border-radius:12px;padding:14px;margin:0 0 22px;overflow-wrap:anywhere}.current{margin:12px 0 0;padding:9px;border-radius:8px}.current p,.supp-current p{font-size:12px;overflow-wrap:anywhere}.current dl,.supp-current dl{display:grid;grid-template-columns:1fr 1fr;gap:6px}.supp-current{border-top:1px dashed var(--line);margin-top:10px;padding:8px 0}.sources{margin:28px 0 8px;color:var(--muted);font-size:13px;overflow-wrap:anywhere} [hidden]{display:none!important}@media(prefers-color-scheme:light){:root{color-scheme:light;--bg:#f4f6f8;--panel:#fff;--text:#17212b;--muted:#4d6173;--line:#d8e1e7;--accent:#14776b;--gold:#91530b;--violet:#6548b2}.notice{background:#fff3d8}.observed{background:#dff5ef}.none,.unknown{background:#edf1f4}.p0{background:#f9e5ca}}@media(max-width:480px){.controls>*{width:100%}.metrics,.supp dl{gap:5px}.card{padding:12px}.summary{gap:8px;grid-template-columns:1fr 1fr}}
 </style></head><body><main><p class="eyebrow">ARVECTUM · MISSION CONTROL</p><h1>Сопровождение портфеля</h1><p>Офлайн-снимок данных на <time datetime="${esc(input.as_of)}">${esc(input.as_of)}</time>. Не рабочая панель и не онлайн-мониторинг.</p><aside class="notice"><strong>Частичный охват источников.</strong> Чекбокс в дорожной карте не заменяет приёмку. Неизвестное не равно нулю, отсутствие доски не означает отсутствие задач. Здесь нет подтверждения исполнения, свежести удалённого main или решений владельца.</aside><h3>Локальный исходный реестр</h3><div class="summary">${stat("Проектов",p.summary.projects)}${stat("ID маркеров",markerTotal,"из прочитанных досок")}${stat("Открытых",totals.open)}${stat("Отмечено без приёмки",totals.checked_unverified)}${stat("Неопределённый дубль ID",totals.unknown_duplicate_id)}${stat("Неразобранных строк",p.summary.unparsed_marker_rows)}${stat("Досок источников",p.summary.native_boards)}</div><h3>Дополнительные источники · отдельные показатели, не суммируются</h3><div class="scopes"><section class="scope"><span class="tag">ПУБЛИЧНЫЙ REMOTE MAIN · ${esc(input.supplement_as_of)}</span><h3><b>${val(rr.counts.open_markers)}</b> открытых маркеров ${knownCoverage(rr,"open_markers")}</h3><p>${val(rr.observed_projects)} проекта · ${val(rr.counts.native_boards)} доски ${knownCoverage(rr,"native_boards")} · ${val(rr.counts.literal_definition_ids)} явных ID определений ${knownCoverage(rr,"literal_definition_ids")} · ${val(rr.counts.unparsed_marker_rows)} неразобранных строк ${knownCoverage(rr,"unparsed_marker_rows")}.</p><small>${esc(scopedLabels(remoteKey))}; наблюдение конкретной ревизии, не текущее состояние.</small></section><section class="scope"><span class="tag">НЕ КАНОНИЧЕСКИЙ ЛОКАЛЬНЫЙ · ${esc(input.supplement_as_of)}</span><h3><b>${val(ii.counts.open_markers)}</b> открытых маркеров ${knownCoverage(ii,"open_markers")}</h3><p>${val(ii.observed_projects)} проект · ${val(ii.counts.native_boards)} досок ${knownCoverage(ii,"native_boards")} · ${val(ii.counts.literal_definition_ids)} явных ID определений ${knownCoverage(ii,"literal_definition_ids")} · ${val(ii.counts.unparsed_marker_rows)} неразобранная строка ${knownCoverage(ii,"unparsed_marker_rows")}.</p><small>${esc(scopedLabels(isolatedKey))}; канонический источник не установлен.</small></section></div>${refreshSummary}${localSummary}${watchSummary}<h3>Карточки проектов</h3><div class="controls"><label>Поиск проекта<input id="search" type="search" placeholder="Название проекта"></label><label>Охват локального источника<select id="coverage"><option value="all">Все</option><option value="observed">Доски прочитаны</option><option value="none">Доски не найдены</option><option value="unknown">Источник неизвестен</option></select></label><label>Дополнительный источник<select id="supplement"><option value="all">Все</option><option value="yes">Есть наблюдение</option><option value="no">Не предоставлено</option></select></label><label>Открытые маркеры · локальный снимок<select id="local-open"><option value="all">Все</option><option value="has_open">Есть открытые</option><option value="zero">0 по прочитанным доскам</option><option value="unknown">Количество неизвестно</option></select></label><label>Повторное основное remote main<select id="primary-observation"><option value="all">Все</option><option value="observed">Наблюдалось</option><option value="unknown">Не подтверждено</option><option value="not_supplied">Повторный снимок не предоставлен</option></select></label></div><p class="muted">Фильтры отражают только наблюдения источников. Они не определяют готовность задач к исполнению, приёмку или отсутствие других задач.</p><p id="result" class="result" role="status" aria-live="polite">Показано ${p.cards.length} из ${p.cards.length}</p><section class="cards" aria-label="Проекты">${cards}</section><noscript><p>Список всех карточек сохранён; фильтры требуют JavaScript.</p></noscript><footer class="sources"><p>Входной снимок карточек SHA-256: <code>${esc(input.base_brief_sha256)}</code></p><p>Дополнительный отчёт SHA-256: <code>${esc(s.remote_report_sha256)}</code></p><p>Локальные и дополнительные количества показаны раздельно; отчёт не подключается к серверу и не изменяет данные.</p></footer></main><script>
 (()=>{const cards=[...document.querySelectorAll(".card")],q=document.getElementById("search"),cov=document.getElementById("coverage"),sup=document.getElementById("supplement"),open=document.getElementById("local-open"),primary=document.getElementById("primary-observation"),result=document.getElementById("result");function filter(){const term=q.value.trim().toLocaleLowerCase("ru");let n=0;for(const c of cards){const show=c.dataset.label.includes(term)&&(cov.value==="all"||c.dataset.coverage===cov.value)&&(sup.value==="all"||c.dataset.supplement===sup.value)&&(open.value==="all"||c.dataset.localOpen===open.value)&&(primary.value==="all"||c.dataset.primaryObservation===primary.value);c.hidden=!show;if(show)n++;}result.textContent="Показано "+n+" из "+cards.length;}q.addEventListener("input",filter);cov.addEventListener("change",filter);sup.addEventListener("change",filter);open.addEventListener("change",filter);primary.addEventListener("change",filter);filter();})();
 </script></body></html>\n`;
}

/** One explicit JSON input path. Complete the render before emitting stdout. */
export function runCli(argv, {
 read=path=>readFileSync(path,"utf8"),
 write=body=>process.stdout.write(body),
 error=body=>process.stderr.write(body)
}={}){
 if(!Array.isArray(argv)||argv.length!==1||typeof argv[0]!=="string"||!argv[0].trim()||argv[0].startsWith("-")){
  error("Usage: node tools/company_mc_offline_report.mjs INPUT.json\n");return 2;
 }
 let html;
 try{html=renderOfflineReport(JSON.parse(read(argv[0])));}
 catch{error("Invalid or unreadable report input; no HTML emitted.\n");return 1;}
 write(html);return 0;
}

if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
 process.exitCode=runCli(process.argv.slice(2));
}
