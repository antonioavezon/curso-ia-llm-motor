import{$,E,api,avisar,barra,formulario,campo}from'/util.js'
import{reproductor}from'/video.js'
let yo=null,curso=null,limpiar=()=>{},vuelta=0
const ir=h=>{location.hash==h?ruta():location.hash=h},pct=x=>x==null?'–':x+' %'
const pinta=(...h)=>{$('principal').replaceChildren(...h.flat().filter(Boolean));window.scrollTo(0,0)}
const capsulas=()=>curso.modulos.flatMap(m=>m.capsulas.map(c=>({...c,modulo:m})))
const carga=async()=>{curso=await api('curso')}

function cabecera(){const h=$('cabecera');if(!yo){h.replaceChildren();return}
const menu=E('button',{id:'ver-temario',onclick(){const a=$('temario').classList.toggle('abierto');menu.setAttribute('aria-expanded',a);menu.textContent=a?'Cerrar':'Temario'}},'Temario');menu.setAttribute('aria-expanded',false);menu.setAttribute('aria-controls','temario')
h.replaceChildren(...[curso&&document.body.classList.contains('con-temario')&&menu,E('strong',{},'Ingeniería de IA y LLM'),E('span',{className:'sep'}),
curso&&!yo.gestion&&E('span',{className:'cifra num'},`Avance ${curso.avance} %`),
yo.gestion&&E('a',{className:'boton',href:location.hash.startsWith('#/gestion')?'#/':'#/gestion'},location.hash.startsWith('#/gestion')?'Ver curso':'Gestión'),
E('button',{async onclick(){limpiar();await api('sesion',null,'DELETE').catch(()=>{});yo=curso=null;ir('#/')}},'Salir')].filter(Boolean))}

function temario(aqui){document.body.classList.toggle('con-temario',!!curso);const n=$('temario');n.classList.remove('abierto');if(!curso){n.replaceChildren();return}
const link=(h,t,ab,porque)=>ab?E('a',{href:h},t):E('button',{type:'button',className:'pendiente',onclick(){avisar(porque)}},t)
n.replaceChildren(E('div',{className:'resumen'},E('h2',{},'Temario'),!yo.gestion&&[barra(curso.avance,'Avance del curso'),E('p',{className:'num'},`Avance ${curso.avance} % · Éxito en los tests ${pct(curso.exito)}`)],yo.gestion&&E('p',{className:'s'},'Vista previa: no registra avance.')),
...curso.modulos.flatMap(m=>[E('h3',{},`${m.numero}. ${m.titulo}`),E('ol',{},m.capsulas.map(c=>{const li=E('li',{className:'item'+(aqui==c.id?' actual':'')},E('span',{className:'num'},c.numero),E('div',{},E('div',{className:'tit'},c.titulo),E('div',{className:'enlaces'},link('#/c/'+c.id,c.video_terminado?'Video ✓':'Video',c.abierta,c.lista?'Se habilita al responder el test de la cápsula anterior.':'Este video se publicará pronto.'),!yo.gestion&&link('#/test/'+c.id,c.test?`Test ${c.test.mejor} %`:'Test',c.test_abierto&&c.abierta,'Se habilita al terminar el video de esta cápsula.'))));if(aqui==c.id)li.setAttribute('aria-current','true');return li}))]),
!yo.gestion&&E('ol',{},E('li',{className:'item'+(aqui=='final'?' actual':'')},E('span',{},'★'),E('div',{},E('div',{className:'tit'},'Test final'),E('div',{className:'enlaces'},link('#/test/final',curso.final.resultado?`Test ${curso.final.resultado.mejor} %`:`${curso.final.preguntas} preguntas`,curso.final.abierto,'Se habilita al responder los tests de todas las cápsulas.'),E('a',{href:'#/resultados'},'Mis resultados'))))))
n.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>{if(a.getAttribute('href')==location.hash)ruta()}))
n.querySelector('.actual')?.scrollIntoView({block:'center'})}

const pie=(a,s)=>E('div',{className:'pie'},a&&E('a',{className:'boton',href:a[0]},'← '+a[1]),s&&(s[2]===false?E('button',{disabled:true,id:'siguiente'},s[1]+' →'):E('a',{className:'boton primario',href:s[0],id:'siguiente'},s[1]+' →')))

function entrar(){document.body.classList.remove('con-temario','ancho');pinta(E('div',{className:'tarjeta'},E('h1',{},'Ingeniería de IA y LLM'),E('p',{className:'s'},'Ingrese para continuar su curso.'),
formulario([campo('Usuario o correo',{name:'usuario',autocomplete:'username',autocapitalize:'none',spellcheck:false}),campo('Contraseña',{name:'clave',type:'password',autocomplete:'current-password'})],'Ingresar',async d=>{yo=await api('sesion',d);ir(yo.gestion?'#/gestion':'#/');ruta()}),E('p',{},E('a',{className:'boton texto',href:'#/recuperar'},'Olvidé mi contraseña'))))}

function recuperar(){pinta(E('div',{className:'tarjeta'},E('h1',{},'Recuperar contraseña'),formulario([campo('Correo con el que fue inscrito',{name:'correo',type:'email',autocomplete:'email'})],'Solicitar enlace',async(d,f)=>{const r=await api('recuperar',d);f.replaceWith(E('p',{role:'status'},r.mensaje))}),E('p',{},E('a',{className:'boton texto',href:'#/'},'Volver'))))}

async function clave(token){let d;try{d=await api('enlace',{token})}catch(e){return pinta(E('div',{className:'tarjeta'},E('h1',{},'Enlace no disponible'),E('p',{},e.message),E('a',{className:'boton primario',href:'#/recuperar'},'Solicitar otro enlace')))}
const c=E('input',{name:'clave',type:'password',required:true,minLength:10,autocomplete:'new-password','aria-describedby':'regla'}),r=E('input',{name:'otra',type:'password',required:true,autocomplete:'new-password'})
pinta(E('div',{className:'tarjeta'},E('h1',{},d.nueva?'Active su cuenta':'Cree una nueva contraseña'),E('p',{},'Usuario: ',E('b',{},d.usuario)),
formulario([E('input',{type:'text',name:'u',value:d.usuario,autocomplete:'username',hidden:true}),d.pide_correo&&campo('Su correo',{name:'correo',type:'email',autocomplete:'email'}),E('label',{},'Contraseña',c),E('label',{},'Repita la contraseña',r),
E('p',{className:'s',id:'regla'},'Al menos 10 caracteres, con mayúsculas, minúsculas, números o símbolos; o una frase de 16 o más.'),E('p',{},E('button',{type:'button',className:'texto',onclick(){c.type=r.type='text';c.value=r.value=d.sugerida;avisar('Guarde esta contraseña antes de continuar.')}},'Sugerir una contraseña segura')),
d.nueva&&E('p',{className:'s'},'La plataforma registra su avance, tiempo de uso y resultados para la gestión del curso.')],'Guardar contraseña',async v=>{if(v.clave!=v.otra)throw Error('Las contraseñas no coinciden.');await api('enlace/usar',{token,clave:v.clave,correo:v.correo||''});avisar('Contraseña guardada. Ya puede ingresar.');yo=null;ir('#/')})))}

async function acerca(){const d=await api('acerca');pinta(E('h1',{},d.nombre),E('p',{className:'lema'},d.lema),
E('h2',{},'El curso'),E('p',{},`${d.capsulas} cápsulas en video de unos 30 minutos, con capítulos, tests, retroalimentación y material de estudio, sobre cuatro temas:`),E('ul',{className:'lista'},d.temas.map(t=>E('li',{},t))),
E('h2',{},'Libros y fuentes'),E('ul',{className:'lista'},d.libros.map(t=>E('li',{},t))),E('p',{},'Cada lámina técnica y cada material de estudio indican el libro y la página del PDF de origen, para que pueda profundizar en ellos.'),
E('p',{},E('a',{className:'boton primario',href:'#/'},yo?'Volver al curso':'Ingresar')))}

function sinAcceso(){const f=x=>x?.split('-').reverse().join('-');pinta(E('div',{className:'tarjeta'},E('h1',{},yo.acceso=='por_comenzar'?'Su curso aún no comienza':yo.acceso=='terminado'?'Su curso terminó':'Sin curso asignado'),E('p',{},yo.acceso=='por_comenzar'?`Podrá ingresar desde el ${f(yo.inicio)}.`:yo.acceso=='terminado'?`El acceso estuvo disponible hasta el ${f(yo.termino)}.`:'Contacte a la administración del curso.')))}

function video(id){const cs=capsulas(),i=cs.findIndex(c=>c.id==id),c=cs[i];if(!c)return ir('#/');if(!c.abierta){if(id==curso.actual)return pinta(E('h1',{},c.titulo),E('p',{},'Este video se publicará pronto. Mientras tanto, puede repasar las cápsulas anteriores desde el temario.')),temario(id),cabecera();avisar(c.lista?'Responda primero el test de la cápsula anterior.':'Este video se publicará pronto.');return ir('#/')}
temario(id);cabecera();const sig=cs[i+1],paso=E('div',{className:'paso'})
const guia=()=>{const listo=c.video_terminado||c.test;paso.replaceChildren(...[E('p',{},c.test?`Test respondido. Su mejor resultado es ${c.test.mejor} %.`:listo?'Video terminado. Ahora responda tres preguntas para continuar.':'Vea el video completo para abrir el test.'),listo&&!yo.gestion&&E('a',{className:'boton'+(c.test?'':' primario'),href:'#/test/'+id},c.test?'Repetir el test':'Comenzar el test')].filter(Boolean))}
guia();const r=reproductor(c,yo,{terminado(){if(yo.gestion)return;carga().then(()=>{c.video_terminado=capsulas()[i].video_terminado;guia();temario(id);if(!c.video_terminado)return avisar(`Para abrir el test debe ver al menos el ${curso.visto_minimo} % del video. Lleva ${capsulas()[i].visto} %.`);$('siguiente')?.replaceWith(E('a',{className:'boton primario',id:'siguiente',href:'#/test/'+id},'Siguiente: test →'))}).catch(()=>{})}});limpiar=r.cerrar
const s=yo.gestion?sig&&['#/c/'+sig.id,'Siguiente']:c.test?(sig?['#/c/'+sig.id,'Siguiente']:['#/test/final','Siguiente: test final',curso.final.abierto]):['#/test/'+id,'Siguiente: test',!!c.video_terminado]
pinta(E('p',{className:'s'},`Módulo ${c.modulo.numero}. ${c.modulo.titulo}`),E('h1',{},`${c.numero} ${c.titulo}`),E('div',{className:'vid'},r.nodo),E('p',{className:'bajo'},c.material&&E('a',{className:'boton',href:'/material/'+id,download:''},'↓ Descargar material de estudio (PDF)')),r.capitulos,!yo.gestion&&paso,E('h2',{},'Al terminar podrá'),E('p',{},c.objetivo+'.'),
pie(i>0&&['#/c/'+cs[i-1].id,'Anterior'],s))}

async function test(p){const fin=p=='final',cs=capsulas(),c=cs.find(x=>x.id==p);if(!fin&&!c)return ir('#/');temario(p);cabecera()
const previo=fin?curso.final.resultado:c.test;if(!vuelta&&(previo||fin)){pinta(E('h1',{},fin?'Test final':`Test: ${c.titulo}`),E('p',{},fin?`Son ${curso.final.preguntas} preguntas, ${curso.final.preguntas/4} por cada tema. Se aprueba con ${curso.aprobacion} %. Puede salir y continuar después: sus respuestas se guardan.`:'Al repetirlo recibirá otras preguntas, si están disponibles, y las respuestas en distinto orden.'),previo&&E('p',{},`Mejor resultado: ${previo.mejor} %. Intentos: ${previo.intentos}.`),fin&&curso.final.restantes!=null&&E('p',{},`Intentos disponibles: ${curso.final.restantes}.`),fin&&curso.final.restantes===0?E('p',{},E('a',{className:'boton primario',href:'#/resultados'},'Ver mis resultados')):!curso.final.abierto&&fin?E('p',{className:'mal'},'Se abrirá cuando responda los tests de todas las cápsulas.'):E('button',{className:'primario',onclick(){vuelta=1;ruta()}},previo?'Comenzar otra vez':'Comenzar'));return}
vuelta=0;const t=await api('pruebas/'+p,{});let n=Math.max(0,t.preguntas.findIndex(q=>q.elegida==null))
const muestra=()=>{const q=t.preguntas[n],faltan=t.preguntas.filter(x=>x.elegida==null).length,m=E('p',{className:'mal',role:'alert'}),env=E('button',{className:'primario',disabled:faltan>0,async onclick(){env.disabled=true;try{const r=await api(`intentos/${t.id}/terminar`,{});await carga();temario(p);cabecera();retro(r)}catch(e){m.textContent=e.message;env.disabled=false}}},'Enviar respuestas')
const nums=E('div',{className:'numeros'},t.preguntas.map((x,k)=>{const b=E('button',{className:x.elegida==null?'':'hecha',onclick(){n=k;muestra()},'aria-label':`Pregunta ${k+1}, ${x.elegida==null?'pendiente':'respondida'}`},String(k+1));b.setAttribute('aria-current',k==n);return b}))
pinta(E('p',{className:'s num'},`${fin?'Test final':'Test: '+c.titulo}. Pregunta ${n+1} de ${t.total}`),E('fieldset',{},E('legend',{},q.enunciado),q.alternativas.map((a,k)=>E('label',{className:'alt'},E('input',{type:'radio',name:'r',checked:q.elegida===k,async onchange(){const antes=q.elegida;q.elegida=k;try{await api(`intentos/${t.id}/${q.orden}`,{alternativa:k},'PUT');if(!t.preguntas.some(x=>x.elegida==null))env.disabled=false;nums.children[n].className='hecha';cuenta.textContent=texto()}catch(e){q.elegida=antes;m.textContent=e.message;this.checked=false}}}),E('span',{},a.texto)))),m,
E('div',{className:'pie'},n>0&&E('button',{onclick(){n--;muestra()}},'← Anterior'),n<t.total-1?E('button',{className:'primario',onclick(){n++;muestra()}},'Siguiente →'):env),nums,cuenta=E('p',{className:'s'},texto()),n<t.total-1&&fin&&!faltan&&E('p',{},env));$('principal').querySelector('legend').focus?.()}
let cuenta;const texto=()=>{const f=t.preguntas.filter(x=>x.elegida==null).length;return f?`Faltan ${f} por responder.`:'Todas respondidas. Ya puede enviarlas desde la última pregunta.'};muestra()}

function retro(r){const fin=r.prueba=='final',cs=capsulas(),i=cs.findIndex(c=>c.id==r.prueba),sig=cs[i+1],bien=r.porcentaje>=r.aprobacion
pinta(E('p',{className:'s'},fin?'Resultado del test final':`Resultado del test: ${cs[i].titulo}`),E('p',{className:'gran num'},r.porcentaje+' %'),E('h1',{},bien?(r.porcentaje==100?'Excelente: todas correctas':'Buen trabajo'):'Conviene repasar algunos puntos'),E('p',{},`Acertó ${r.aciertos} de ${r.total}. Revise la explicación de cada pregunta.`),fin&&E('p',{},E('a',{className:'boton primario',href:'#/resultados'},'Ver mi mensaje final')),
r.preguntas.map(q=>E('section',{className:'rev'},E('h3',{},`${q.orden}. ${q.enunciado}`),E('p',{className:q.correcta?'ok':'mal'},q.correcta?'✓ Correcta':'✗ Incorrecta'),E('ul',{},q.alternativas.map((a,k)=>(a.correcta||k===q.elegida)&&E('li',{className:a.correcta?'bien':'error'},E('b',{},a.correcta&&k===q.elegida?'Su respuesta, correcta: ':a.correcta?'Respuesta correcta: ':'Su respuesta: '),a.texto,a.retroalimentacion&&E('p',{},a.retroalimentacion)))),q.explicacion&&E('p',{},q.explicacion),E('p',{className:'s'},q.fuentes?.length?'Fuente: '+q.fuentes.join('; ')+'. ':'',fin&&!q.correcta&&E('a',{href:'#/c/'+q.capsula},'Repasar: '+q.capsula_titulo)))),
fin?pie(['#/c/'+cs.at(-1).id,'Anterior'],['#/resultados','Siguiente: mis resultados']):pie(['#/c/'+r.prueba,'Volver al video'],sig?['#/c/'+sig.id,'Siguiente video']:['#/test/final','Siguiente: test final',curso.final.abierto]))}

async function resultados(){const r=await api('resultados');temario('resultados');cabecera();const f=r.final
pinta(E('h1',{},f?(r.aprobado?'Felicitaciones: aprobó el curso':'Llegó al final del curso'):'Mis resultados'),f?E('p',{},r.aprobado?'Completó el recorrido y demostró que puede llevar estos criterios a sus decisiones.':`Su mejor test final es ${f.mejor} %. Para aprobar necesita ${r.aprobacion} %. Repase los temas señalados y vuelva a intentarlo.`):E('p',{},'Este es su avance hasta ahora. El mensaje final aparecerá cuando responda el test final.'),
E('div',{className:'datos num'},[[pct(r.avance),'de avance'],[pct(r.exito),'de éxito en los tests'],[pct(f?.mejor),'en el test final'],[r.tests,'tests respondidos'],[r.minutos+' min','de estudio']].map(([a,b])=>E('div',{},E('b',{},String(a)),b))),
r.fortalezas.length>0&&[E('h2',{},'Sus fortalezas'),E('p',{},'Sus respuestas muestran un buen dominio de ',r.fortalezas.map((m,i,l)=>[i?(i==l.length-1?' y ':', '):'',E('b',{},`${m.titulo} (${m.porcentaje} %)`)]).flat(),'.')],
r.repasar.length>0&&[E('h2',{},'Qué conviene repasar'),E('ul',{className:'lista'},r.repasar.map(k=>E('li',{},E('a',{href:'#/c/'+k.id},`${k.numero} ${k.titulo}`),` (${k.porcentaje} %). ${k.objetivo}.`)))],
r.tests>0&&!r.repasar.length&&E('p',{},'No hay cápsulas bajo el mínimo. Si quiere profundizar, descargue los materiales de estudio.'),
E('h2',{},'Resultado por tema'),r.modulos.map(m=>E('div',{className:'tema'},E('span',{},m.titulo),E('b',{className:'num'},pct(m.porcentaje)),barra(m.porcentaje,m.titulo))),
E('p',{},r.intento_final&&E('a',{className:'boton',href:'#/intento/'+r.intento_final},'Revisar mi mejor test final'),' ',E('a',{className:'boton',href:'#/c/'+curso.actual},'Volver al curso')))}

async function ruta(){limpiar();limpiar=()=>{};const[,a,b]=location.hash.split('/');if(!location.hash.startsWith('#/test'))vuelta=0
try{if(a=='clave'&&b){document.body.classList.remove('con-temario','ancho');$('cabecera').replaceChildren();return await clave(b)}
if(!yo)try{yo=await api('yo')}catch(e){if(e.codigo!=401)throw e}
if(a=='acerca'){document.body.classList.remove('ancho');if(yo&&yo.acceso=='vigente'){await carga();temario('acerca')}else temarioVacio();cabecera();return await acerca()}
if(!yo){cabecera();temarioVacio();return a=='recuperar'?recuperar():entrar()}
document.body.classList.toggle('ancho',a=='gestion');if(a=='gestion'&&yo.gestion){curso=null;document.body.classList.remove('con-temario');temarioVacio();cabecera();return (await import('/gestion.js')).panel(pinta)}
if(yo.acceso!='vigente'){cabecera();return sinAcceso()}
await carga();if(a=='c')video(b);else if(a=='test'&&!yo.gestion)await test(b);else if(a=='resultados'&&!yo.gestion)await resultados();else if(a=='intento'){const r=await api('intentos/'+Number(b));temario('resultados');cabecera();r.terminado?retro(r):ir('#/test/'+r.prueba)}
else{const c=capsulas().find(x=>x.id==curso.actual);ir(curso.respondidos==curso.total?(curso.final.resultado?'#/resultados':'#/test/final'):c.video_terminado&&!yo.gestion?'#/test/'+c.id:'#/c/'+c.id)}
}catch(e){if(e.codigo==401){yo=curso=null;cabecera();temarioVacio();entrar();avisar('Su sesión terminó. Ingrese otra vez.')}else pinta(E('div',{className:'tarjeta'},E('h1',{},'No se pudo abrir'),E('p',{},e.message),E('button',{className:'primario',onclick(){location.hash='#/';ruta()}},'Volver al inicio')))}}
const temarioVacio=()=>{$('temario').classList.remove('abierto');$('temario').replaceChildren()}
setInterval(()=>{if(yo&&!yo.gestion&&yo.acceso=='vigente'&&document.visibilityState=='visible')api('latido',{}).catch(()=>{})},20000)
addEventListener('hashchange',ruta);ruta()
