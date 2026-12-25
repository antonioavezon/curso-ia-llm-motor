import{E,api,avisar}from'/util.js'
const I={play:'M6 4l14 8-14 8z',pausa:'M6 4h4v16H6zM14 4h4v16h-4z',stop:'M5 5h14v14H5z',reinicio:'M12 5V1L6 6l6 5V7a5 5 0 1 1-5 5H5a7 7 0 1 0 7-7z',vol:'M4 9v6h4l5 5V4L8 9zM16 8a5 5 0 0 1 0 8z',mudo:'M4 9v6h4l5 5V4L8 9zM16 9l5 6-1.500 1.200-5-6zM21 9l-5 6-1.500-1.200 5-6z',sub:'M3 5h18v14H3zM5 12h6v2H5zM13 12h6v2h-6z',pant:'M4 4h6v2H6v4H4zM14 4h6v6h-2V6h-4zM4 14h2v4h4v2H4zM18 14h2v6h-6v-2h4z'}
const icono=n=>{const s=document.createElementNS('http://www.w3.org/2000/svg','svg'),p=document.createElementNS('http://www.w3.org/2000/svg','path');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');p.setAttribute('d',I[n]);p.setAttribute('fill-rule','evenodd');s.append(p);return s}
const hora=t=>{t=Math.floor(t||0);return`${Math.floor(t/60)}:${String(t%60).padStart(2,'0')}`}
export function reproductor(c,yo,{terminado}){
let voz=c.voces[yo.voz]?yo.voz:c.voz_principal,desde=0,ultima=0,cerrado=false,saltando=false;const base=()=>`/medios/${c.id}/${voz}/`
const v=E('video',{playsInline:true,preload:'metadata',poster:base()+'miniatura.jpg'}),t=E('span',{className:'t num'},'0:00'),pos=E('input',{type:'range',id:'posicion',min:0,max:100,step:.1,value:0,'aria-label':'Posición del video'})
const b=(n,ico,f)=>{const x=E('button',{type:'button',title:n,'aria-label':n,onclick:f},icono(ico));return x}
// Informa solo tramos realmente reproducidos; un salto cierra el tramo anterior.
const informa=(evento,hasta=ultima,cierre=false)=>{if(yo.gestion)return Promise.resolve();const cuerpo={desde,posicion:hasta,evento,voz};desde=hasta;const ruta=`curso/${c.id}/avance`;return cierre?fetch('/api/'+ruta,{method:'POST',keepalive:true,headers:{'content-type':'application/json','x-llm':'1'},body:JSON.stringify(cuerpo)}).catch(()=>{}):api(ruta,cuerpo)}
const enSilencio=p=>p.catch(()=>{})
const juega=b('Reproducir','play',()=>v.paused?v.play().catch(()=>avisar('No se pudo reproducir el video.')):v.pause())
const mudo=b('Silenciar','vol',()=>{v.muted=!v.muted}),vol=E('input',{type:'range',id:'volumen',className:'solo-ancho',min:0,max:1,step:.05,value:1,'aria-label':'Volumen',oninput(){v.volume=+this.value;v.muted=false}})
const vel=E('select',{'aria-label':'Velocidad',title:'Velocidad',onchange(){v.playbackRate=+this.value}},[.75,1,1.25,1.5,1.75,2].map(x=>E('option',{value:x,selected:x==1},String(x).replace('.',',')+'×')))
const sub=b('Subtítulos','sub',()=>{const k=v.textTracks[0];if(!k)return;k.mode=k.mode=='showing'?'hidden':'showing';sub.setAttribute('aria-pressed',k.mode=='showing')})
const caja=E('div',{id:'video'}),pant=b('Pantalla completa','pant',()=>document.fullscreenElement?document.exitFullscreen():caja.requestFullscreen?caja.requestFullscreen():v.webkitEnterFullscreen?.())
const claves=Object.entries(c.voces),selVoz=claves.length>1&&E('select',{'aria-label':'Voz',title:'Voz del narrador',async onchange(){const razon=v.duration?ultima/v.duration:0,sonando=!v.paused;await enSilencio(informa('posicion'));voz=this.value;yo.voz=voz;lista();enSilencio(api('voz',{voz},'PUT'));fuente(razon*c.voces[voz].duracion,sonando)}},claves.map(([k,x])=>E('option',{value:k,selected:k==voz},x.nombre)))
function fuente(en,sonar){const ritmo=v.playbackRate,visible=v.textTracks[0]?.mode!='hidden';saltando=true;v.replaceChildren(E('track',{kind:'subtitles',srclang:'es',label:'Español',src:base()+'subtitulos.vtt',default:true}));v.src=base()+'video.mp4';v.addEventListener('loadedmetadata',()=>{if(en>1&&en<v.duration-2)v.currentTime=en;desde=ultima=v.currentTime;saltando=false;v.playbackRate=ritmo;if(v.textTracks[0])v.textTracks[0].mode=visible?'showing':'hidden';sub.setAttribute('aria-pressed',visible);pinta();if(sonar)v.play().catch(()=>{})},{once:true})}
const pinta=()=>{const d=v.duration||c.voces[voz].duracion;t.textContent=`${hora(v.currentTime)} / ${hora(d)}`;pos.value=100*v.currentTime/d;pos.setAttribute('aria-valuetext',hora(v.currentTime))}
const salta=x=>{v.currentTime=Math.min(Math.max(0,x),(v.duration||0)-.05)}
pos.oninput=()=>salta(pos.value/100*(v.duration||0))
v.onclick=()=>juega.click()
v.onplay=()=>{juega.replaceChildren(icono('pausa'));juega.title='Pausar';juega.setAttribute('aria-label','Pausar');enSilencio(informa(ultima>1?'reanudacion':'inicio'))}
v.onpause=()=>{juega.replaceChildren(icono('play'));juega.title='Reproducir';juega.setAttribute('aria-label','Reproducir');if(!v.ended&&!saltando)enSilencio(informa('pausa'))}
v.onseeking=()=>{if(saltando)return;enSilencio(informa('posicion'));saltando=true}
v.onseeked=()=>{desde=ultima=v.currentTime;saltando=false;pinta()}
v.ontimeupdate=()=>{if(!saltando){ultima=v.currentTime;if(ultima-desde>=10)enSilencio(informa('posicion'))}pinta()}
v.onended=async()=>{ultima=v.duration;for(let i=0;i<4;i++)try{await informa('fin',ultima);if(!cerrado)terminado();return}catch(e){if(i==3)avisar('No se pudo guardar el avance. Revise su conexión y reproduzca los últimos segundos.');else await new Promise(r=>setTimeout(r,1500*(i+1)))}}
v.onvolumechange=()=>{mudo.replaceChildren(icono(v.muted||!v.volume?'mudo':'vol'));mudo.title=v.muted?'Activar sonido':'Silenciar';mudo.setAttribute('aria-label',mudo.title);if(!v.muted)vol.value=v.volume}
v.onerror=()=>avisar('El video no se pudo cargar. Revise su conexión.')
caja.append(v,E('div',{className:'controles'},pos,juega,b('Detener','stop',()=>{v.pause();enSilencio(informa('detencion'));salta(0)}),b('Reiniciar','reinicio',()=>{enSilencio(informa('repeticion'));salta(0);v.play().catch(()=>{})}),mudo,vol,t,E('span',{className:'sep'}),vel,selVoz,sub,pant))
const teclas=e=>{if(e.target.closest('input,select,button,a,dialog'))return;const k=e.key;if(k==' '){e.preventDefault();juega.click()}else if(k=='ArrowRight')salta(v.currentTime+10);else if(k=='ArrowLeft')salta(v.currentTime-10)}
const sale=()=>{if(!v.paused||ultima>desde)informa('pausa',ultima,true)}
document.addEventListener('keydown',teclas);addEventListener('pagehide',sale);fuente(c.posicion*c.voces[voz].duracion/c.voces[voz].duracion||0,false)
const indice=E('div',{className:'capitulos'})
const lista=()=>{const cs=c.voces[voz].capitulos||[];indice.replaceChildren(...(cs.length>1?[E('h2',{},'Capítulos'),E('ol',{},cs.map(k=>E('li',{},E('button',{type:'button',className:'texto',onclick(){salta(k.inicio+.05);v.play().catch(()=>{});caja.scrollIntoView({block:'nearest'})}},E('span',{className:'num'},hora(k.inicio)),' ',k.titulo))))]:[]))};lista()
return{nodo:caja,capitulos:indice,cerrar(){cerrado=true;sale();saltando=true;document.removeEventListener('keydown',teclas);removeEventListener('pagehide',sale);v.pause();v.removeAttribute('src');v.replaceChildren();v.load()}}}
