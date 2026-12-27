"use strict";
const el = id => document.getElementById(id);
let report = null;
let dataset = "Synthetic sample dataset";
const fmt = n => Number(n).toLocaleString("en-US");
function node(tag, text, css) {
  const e = document.createElement(tag); e.textContent = text ?? "";
  if (css) e.className = css; return e;
}
function cellRow(values) {
  const row = document.createElement("tr");
  values.forEach(v => {const td = document.createElement("td"); if (v instanceof Node) td.append(v); else td.textContent = v ?? "—"; row.append(td);});
  return row;
}
function setStatus(message, error=false) {
  el("status").textContent = message; el("status").classList.toggle("error", error);
}
function renderColumns() {
  const filter = el("columnFilter").value.toLowerCase();
  const rows = report.columns.filter(c => c.name.toLowerCase().includes(filter)).map(c => cellRow([c.name,c.dtype,fmt(c.missing),fmt(c.unique),fmt(c.invalid),c.mean ?? "—"]));
  el("columnBody").replaceChildren(...rows);
}
function render() {
  const m = report.metrics;
  el("datasetName").textContent = dataset;
  el("datasetDescription").textContent = `${fmt(report.rows)} rows · ${fmt(report.column_count)} columns`;
  el("qualityScore").textContent = report.quality_score.toFixed(2);
  el("scoreBar").style.width = report.quality_score+"%";
  el("affectedRows").textContent = fmt(m.quality_issue_rows);
  el("affectedRate").textContent = (100*m.quality_issue_rows/report.rows).toFixed(2)+"% of rows";
  el("missingCells").textContent = fmt(m.missing_cells);
  el("missingRate").textContent = (100*m.missing_rate).toFixed(2)+"% of cells";
  el("invalidCells").textContent = fmt(m.invalid_cells);
  el("duplicates").textContent = fmt(m.duplicates);
  el("anomalies").textContent = fmt(m.anomalies);
  const groups = [["Missing cells",m.missing_cells],["Rule violations",m.invalid_cells],["Duplicates",m.duplicates],["ML anomaly flags",m.anomalies],["Absent schema columns",m.missing_schema_columns]];
  const max = Math.max(1,...groups.map(g=>g[1]));
  el("issueChart").replaceChildren(...groups.map(([name,value])=>{
    const row=node("div","","chartRow"), bar=node("div","","bar"), inner=node("div");
    inner.style.width = 100*value/max+"%"; bar.append(inner); row.append(node("span",name),bar,node("strong",fmt(value))); return row;
  }));
  const summary = [["Model",report.anomaly_detection.method],["Status",report.anomaly_detection.status],["Numeric features",report.anomaly_detection.features.join(", ") || "None"],["Sensitivity", (100*report.anomaly_detection.contamination).toFixed(0)+"%"],["Missing schema columns",m.missing_schema_columns]];
  el("summary").replaceChildren(...summary.flatMap(([k,v])=>[node("dt",k),node("dd",v)]));
  renderColumns();
  el("issueBody").replaceChildren(...(report.issues.length ? report.issues.map(i=>cellRow([node("span",i.severity,"tag "+i.severity),`${i.column ? i.column+": " : ""}${i.description}`,fmt(i.count)])):[cellRow(["—","No findings","0"])]));
  el("anomalyBody").replaceChildren(...(report.anomalies.length ? report.anomalies.slice(0,100).map(a=>cellRow([a.row,a.score,a.signals.map(s=>`${s.column} (${s.robust_deviation}×)`).join(", ") || "—"])):[cellRow(["—","—","No anomaly flags"])]));
  el("flaggedBody").replaceChildren(...(report.flagged_rows.length ? report.flagged_rows.slice(0,100).map(a=>cellRow([a.row,a.reasons.join("; ")])):[cellRow(["—","No quality issues"])]));
  el("report").hidden=false;
}
async function run(url, options, label) {
  el("analyzeButton").disabled=true; el("sampleButton").disabled=true;
  setStatus("Analyzing dataset…");
  try {
    const res=await fetch(url,options);
    const data=await res.json();
    if (!res.ok) throw new Error(typeof data.detail==="string"?data.detail:"Analysis failed.");
    report=data; dataset=label; el("columnFilter").value=""; render(); setStatus("Analysis complete.");
  } catch (err) {setStatus(err.message,true);}
  finally {el("analyzeButton").disabled=false;el("sampleButton").disabled=false;}
}
function sensitivity() {return Number(el("sensitivity").value)/100;}
function sample() {return run("/api/sample?contamination="+sensitivity(),{},"Synthetic sample dataset");}
el("sampleButton").addEventListener("click",sample);
el("sensitivity").addEventListener("input",()=>el("sensitivityValue").textContent=el("sensitivity").value+"%");
el("uploadForm").addEventListener("submit",async e=>{
  e.preventDefault(); const file=el("file").files[0]; if(!file)return;
  if(file.size>10*1024*1024){setStatus("CSV exceeds 10 MiB.",true);return;}
  const headers={"Content-Type":"text/csv"};
  try {
    const rules=el("rules").value.trim(); if(rules) headers["X-DataGuard-Rules"]=JSON.stringify(JSON.parse(rules));
  } catch {setStatus("Validation rules must be valid JSON.",true);return;}
  await run("/api/analyze?contamination="+sensitivity(),{method:"POST",headers,body:file},file.name);
});
el("columnFilter").addEventListener("input",()=>{if(report)renderColumns();});
el("downloadButton").addEventListener("click",()=>{
  if(!report)return;
  const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
  const a=document.createElement("a");a.href=url;a.download="dataguard-report.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
sample();
