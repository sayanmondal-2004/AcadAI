/* Course clicks are engagement, not evidence of mastery. */
window.CourseActivity = (() => {
  const rows = new Map();
  let loading;
  const base = () => `${API_URL}/students/${encodeURIComponent(STUDENT_ID)}/course-activity`;
  async function request(path = '', method = 'GET', body) {
    const res = await fetch(base()+path, {method, headers: {Authorization: 'Bearer '+(sessionStorage.getItem('access_token')||''), 'Content-Type':'application/json'}, ...(body ? {body:JSON.stringify(body)} : {})});
    if (!res.ok) throw new Error(res.status===401 ? 'Sign in again to save progress.' : 'Could not save course activity. Try again.');
    return res.json();
  }
  function load() {
    if (!loading) loading = request().then(data => {data.forEach(row => {if (!rows.has(row.course_id)) rows.set(row.course_id,row);});}).catch(e => {loading=null; throw e;});
    return loading;
  }
  function attach(card, link, course, source) {
    if (!course.id) return;
    const path = '/'+encodeURIComponent(course.id);
    const note = document.createElement('p'); note.className='text-xs text-slate-500'; note.setAttribute('aria-live','polite'); card.append(note);
    const select = document.createElement('select'); select.className='w-full min-w-0 rounded-lg border border-slate-300 bg-white p-2 text-xs'; select.setAttribute('aria-label','Progress for '+course.title);
    for (const [value,label] of [['not_started','Not started'],['in_progress','In progress'],['completed','Completed (self-reported)']]) {const opt=document.createElement('option'); opt.value=value; opt.textContent=label; select.append(opt);}
    const input=document.createElement('input'); input.type='number'; input.min='0'; input.max='99'; input.step='1'; input.className='w-full rounded-lg border border-slate-300 bg-white p-2 text-xs'; input.setAttribute('aria-label','Progress percentage');
    const save=document.createElement('button'); save.type='button'; save.textContent='Save progress'; save.className='rounded-lg border border-slate-300 p-2 text-xs font-semibold';
    card.append(select,input,save);
    const toggle=()=>{input.hidden=select.value!=='in_progress';};
    function show() {const row=rows.get(course.id); select.value=row?.status||'not_started'; input.value=String(Math.min(99,row?.progress_percent||0)); toggle();}
    select.onchange=toggle;
    select.disabled=input.disabled=save.disabled=true;
    show(); load().then(()=>{show(); select.disabled=input.disabled=save.disabled=false;}).catch(e=>{note.textContent=e.message;});
    save.onclick=async()=>{const status=select.value; const percent=status==='completed'?100:status==='not_started'?0:Number(input.value); if(!Number.isInteger(percent)||percent<0||percent>100||(status==='in_progress'&&percent===100)){note.textContent='Enter a whole percentage from 0 to 99.';return;} select.disabled=input.disabled=save.disabled=true; try {const row=await request(path+'/progress','PUT',{status,progress_percent:percent}); rows.set(course.id,row); show(); note.textContent='Progress saved.';} catch(e){note.textContent=e.message;} finally{select.disabled=input.disabled=save.disabled=false;}};
    function record(event) {if(event.type==='auxclick'&&event.button!==1)return; const body={event_id:crypto.randomUUID(),source_page:source}; request(path+'/click','POST',body).then(row=>{if(row)rows.set(course.id,row);}).catch(e=>{note.textContent=e.message;});}
    link.addEventListener('click',record); link.addEventListener('auxclick',record);
  }
  return {attach};
})();
