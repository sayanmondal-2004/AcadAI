/* UI only: the server remains authoritative. Never retry a request automatically. */
window.AcadaiRateLimit = (() => {
    const states = new Map();
    function bind(key, button, label, host) {
        const note = document.createElement('p');
        note.hidden = true;
        note.setAttribute('role', 'status');
        note.style.cssText = 'font-size:12px;line-height:1.4;color:inherit;overflow-wrap:anywhere;margin:4px 0';
        if (host) host.prepend(note); else button.after(note);
        const state = {button, label, note, until:0, busy:false, timer:null};
        states.set(key,state);
        return state;
    }
    function remaining(s) { return Math.max(0, Math.ceil((s.until-Date.now())/1000)); }
    function render(s) {
        const n = remaining(s);
        s.button.disabled = s.busy || n > 0;
        s.note.hidden = !n;
        s.note.style.display = n ? "block" : "none";
        const text = n ? `${s.label}: retry in ${Math.floor(n/60)}:${String(n%60).padStart(2,'0')}.` : '';
        // Avoid announcing every second to screen readers.
        s.note.setAttribute('aria-live', 'off');
        s.note.textContent = text;
        if (!n && s.timer !== null) { clearInterval(s.timer); s.timer=null; }
    }
    function busy(key,value) { const s=states.get(key); if(s){s.busy=value;render(s);} }
    function blocked(key) { const s=states.get(key); return !!s && (s.busy || remaining(s)>0); }
    function seconds(header) {
        if (!header) return null;
        if (/^\d+$/.test(header.trim())) { const n=Number(header); return Number.isSafeInteger(n)?Math.max(1,n):null; }
        const date=Date.parse(header); return Number.isFinite(date)?Math.max(1,Math.ceil((date-Date.now())/1000)):null;
    }
    function check(response,key) {
        if (response.status !== 429) return;
        const s=states.get(key), wait=seconds(response.headers.get('Retry-After'));
        if(s && wait !== null) {
            s.until=Math.max(s.until,Date.now()+wait*1000);
            if(s.timer===null) s.timer=setInterval(()=>render(s),250);
            render(s);
        }
        const error=new Error(wait===null?'Request limit reached. Please try again later.':'Request was rate limited. Retry when the countdown ends.');
        error.status=429;
        error.cooldownKey = s && wait !== null ? key : null;
        throw error;
    }
    function hasCountdown(error) {
        const s = states.get(error?.cooldownKey);
        return error?.status === 429 && !!s && remaining(s) > 0;
    }
    return {bind,busy,blocked,check,hasCountdown};
})();
