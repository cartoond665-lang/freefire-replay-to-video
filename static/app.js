const form=document.getElementById("uploadForm");
const msg=document.getElementById("message");
const statusEl=document.getElementById("jobStatus");
const button=document.getElementById("submit");
const download=document.getElementById("download");
async function refreshCredits(){try{const r=await fetch("/api/credits");const d=await r.json();document.getElementById("balance").textContent=d.balance??0}catch{}}
form.addEventListener("submit",async e=>{
 e.preventDefault();const file=document.getElementById("replay").files[0];
 if(!file){msg.textContent="Please choose a replay file.";return}
 const data=new FormData(form);button.disabled=true;button.textContent="Uploading…";download.classList.add("hidden");
 try{
  const r=await fetch("/api/jobs",{method:"POST",body:data});const d=await r.json();
  if(!r.ok)throw new Error(d.detail||"Upload failed");
  msg.textContent=d.message;statusEl.textContent=`Job ${d.job_id} · ${d.status}`;
  // Polls status, but this starter has no renderer worker.
  const poll=async()=>{const s=await fetch(`/api/jobs/${d.job_id}`);const j=await s.json();statusEl.textContent=`Job ${j.job_id} · ${j.status}`;
   if(j.status==="completed"&&j.download_url){download.href=j.download_url;download.classList.remove("hidden");return}
   if(j.status==="failed"){msg.textContent=j.error||"Conversion failed.";return}
   setTimeout(poll,5000)};
  setTimeout(poll,1500);
 }catch(err){msg.textContent=err.message;statusEl.textContent="Upload could not be completed."}
 finally{button.disabled=false;button.textContent="Upload replay"}
});
refreshCredits();
