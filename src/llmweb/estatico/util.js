export const $=i=>document.getElementById(i)
export const E=(t,a={},...h)=>{const e=document.createElement(t);for(const k in a)if(a[k]!=null)k in e&&k!='list'?e[k]=a[k]:e.setAttribute(k,a[k]);e.append(...h.flat(Infinity).filter(x=>x!=null&&x!==false));return e}
export class Falla extends Error{constructor(m,c){super(m);this.codigo=c}}
export async function api(ruta,cuerpo,metodo){let r;try{r=await fetch('/api/'+ruta,{method:metodo||(cuerpo?'POST':'GET'),headers:{'x-llm':'1',...(cuerpo?{'content-type':'application/json'}:{})},body:cuerpo?JSON.stringify(cuerpo):undefined})}catch{throw new Falla('No hay conexión con la plataforma. Revise su red e inténtelo otra vez.',0)}
const j=await r.json().catch(()=>({}));if(!r.ok)throw new Falla(typeof j.detail=='string'?j.detail:'Revise los datos ingresados.',r.status);return j}
let reloj;export function avisar(t){$('aviso').textContent=t;clearTimeout(reloj);reloj=setTimeout(()=>$('aviso').textContent='',6000)}
export const barra=(p,n)=>{const i=E('i');i.style.width=(p||0)+'%';return E('div',{className:'barra',role:'progressbar','aria-valuenow':p||0,'aria-valuemin':0,'aria-valuemax':100,'aria-label':n},i)}
export const formulario=(campos,boton,enviar)=>{const m=E('p',{className:'mal',role:'alert'}),b=E('button',{className:'primario'},boton);return E('form',{async onsubmit(e){e.preventDefault();b.disabled=true;m.textContent='';try{await enviar(Object.fromEntries(new FormData(e.target)),e.target)}catch(x){m.textContent=x.message}finally{b.disabled=false}}},campos,m,b)}
export const campo=(t,a)=>E('label',{},t,E('input',{required:true,...a}))
