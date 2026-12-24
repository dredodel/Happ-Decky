import {definePlugin,callable} from '@decky/api';
import {PanelSection,PanelSectionRow,ButtonItem,DropdownItem} from '@decky/ui';
import {useEffect,useState,useRef} from 'react';

type Item={id:number,label:string,enabled:boolean,profile:boolean,checked:boolean};
type State={stars:string[],running:boolean,note:string,scores:Record<string,number|null>,connection:string,folders?:string[],detail?:string,clients?:number,tray?:boolean,bridge:boolean,menu:boolean,core:string,app:boolean,service:string,info:string,items:Item[],source:string};
const status=callable<[],State>('status');
const action=callable<[string,number,string],string>('action');
const pref=callable<[string,string],string>('preference');
const measure=callable<[string],string>('measure');
const countries:Record<string,string>={'германия':'🇩🇪','швеция':'🇸🇪','финляндия':'🇫🇮','нидерланды':'🇳🇱','сша':'🇺🇸','россия':'🇷🇺','латвия':'🇱🇻','эстония':'🇪🇪','литва':'🇱🇹','польша':'🇵🇱','франция':'🇫🇷','турция':'🇹🇷','великобритания':'🇬🇧','англия':'🇬🇧','чехия':'🇨🇿','швейцария':'🇨🇭','испания':'🇪🇸','италия':'🇮🇹','казахстан':'🇰🇿','япония':'🇯🇵','сингапур':'🇸🇬','австрия':'🇦🇹','исландия':'🇮🇸','норвегия':'🇳🇴','дания':'🇩🇰','канада':'🇨🇦','румыния':'🇷🇴','украина':'🇺🇦','болгария':'🇧🇬','венгрия':'🇭🇺','израиль':'🇮🇱','южная корея':'🇰🇷','армения':'🇦🇲','грузия':'🇬🇪','кипр':'🇨🇾','сербия':'🇷🇸','бразилия':'🇧🇷'};
function flag(t:string){
 if(/\p{Regional_Indicator}/u.test(t))return t;
 const key=Object.keys(countries).find(k=>t.toLowerCase().startsWith(k));
 return key?countries[key]+' '+t:t;
}
function Panel(){
 const [s,set]=useState<State>();
 const [message,msg]=useState('');
 const [busy,wait]=useState(false);
 const [details,show]=useState(false);
 const [test,open]=useState(false);

 const seq=useRef(0);
 async function refresh(){
   const token=++seq.current;
   try{const data=await status();if(token===seq.current)set(data)}
   catch{if(token===seq.current){set(undefined);msg('Нет связи с плагином')}}
 }
 useEffect(()=>{let alive=true;let t:ReturnType<typeof setTimeout>;
   async function tick(){await refresh();if(alive)t=setTimeout(tick,s?.running?1200:5000)}
   void tick();return ()=>{alive=false;clearTimeout(t);seq.current++}
 },[s?.running]);
 async function act(fn:()=>Promise<string>){
   if(busy)return;
   wait(true);msg('');;
   try{const answer=await fn();if(answer==='Команда отправлена')await new Promise(r=>setTimeout(r,850));
   else if(!answer.startsWith('Процесс Happ обнаружен'))msg(answer)}
   catch{msg('Не удалось выполнить действие')}
   finally{await refresh();wait(false)}
 }
 const profiles=s?.items.filter(x=>x.profile)??[];
 const commands=s?.items.filter(x=>!x.profile)??[];
 const active=profiles.find(i=>i.checked);
 const on=s?.connection==='on',off=s?.connection==='off';
 const color=on?'#63ecc5':off?'#a7c7df':'#fed080';
 const title=!s?'Проверка…':on?'Подключено':off?'Отключено':!s.app?'Happ не найден':!s.menu?'Нет меню':'Уточняем статус';
 const locked=busy||!!s?.running;
 const star=(i:Item)=>!!s?.stars.includes(i.label);
 const ms=(i:Item)=>s?.scores[i.label];
 const speed=(i:Item)=>typeof ms(i)==='number'?' · '+ms(i)+' мс':ms(i)===null?' · сбой':'';
 const sorted=[...profiles].sort((a,b)=>(ms(a)??Infinity)-(ms(b)??Infinity)||Number(star(b))-Number(star(a)));
 const measured=sorted.filter(i=>i.enabled&&typeof ms(i)==='number');
 const best=measured.length>1?measured[0]:undefined;
 const execute=(id:number,label='')=>act(()=>action(s?.source??'',id,label));
 const btn=(text:string,fn:()=>void,disabled=locked,key=text)=><PanelSectionRow key={key}><ButtonItem layout="below" disabled={disabled} onClick={fn}>{text}</ButtonItem></PanelSectionRow>;
 const hint=(text:string)=><PanelSectionRow><div style={{fontSize:13,lineHeight:1.45,overflowWrap:'anywhere'}}>{text}</div></PanelSectionRow>;
 return <>
 <PanelSection>
 <PanelSectionRow><div style={{background:'linear-gradient(115deg,#102632,#193849)',borderRadius:10,padding:'12px 14px',lineHeight:1.5}}>
 <div style={{fontWeight:600,fontSize:19,color}}>● {title}</div>
 <div style={{fontSize:14,color:'#c4dbe8',overflowWrap:'anywhere'}}>{active?flag(active.label)+speed(active):s?.info}</div>
 </div></PanelSectionRow>
 {s&&!s.app&&s.info==='Процесс Happ не найден'&&btn('Запустить Happ',()=>execute(-1))}
 {s&&!s.app&&s.tray===false&&hint('При запуске включится временный трей.')}
 {s?.app&&!s.menu&&s.tray===false&&!s.bridge&&btn('Включить временный трей',()=>execute(-2))}
 {!s?.running&&commands.map(i=>btn(i.label,()=>execute(i.id,i.label),locked||!i.enabled,String(i.id)))}
 {message&&hint(message)}
 {s?.running?<>{hint(s.note)}{btn('Остановить проверку',()=>act(()=>measure('stop')),busy)}</>:<>
 {!!profiles.length&&<PanelSectionRow><DropdownItem label={'Серверы · '+profiles.length} layout="below" disabled={locked}
 selectedOption={active?.id} strDefaultLabel="Выбрать сервер" rgOptions={sorted.filter(i=>i.enabled||i.checked).map(i=>({data:i.id,label:(star(i)?'★ ':'')+flag(i.label)+speed(i)}))}
 onChange={v=>{const i=profiles.find(x=>x.id===v.data);if(i&&i.enabled&&!i.checked)void execute(i.id,i.label)}}/></PanelSectionRow>}
 {active&&btn(star(active)?'★ Убрать из избранного':'☆ В избранное',()=>act(()=>pref('star',active.label)))}
 {best&&hint('Лучший из измеренных · '+flag(best.label)+speed(best))}
 {best&&!best.checked&&btn('Выбрать '+best.label,()=>execute(best.id,best.label))}
 {!!profiles.length&&btn(test?'Скрыть проверку':'Проверить задержку',()=>{open(!test);})}
 {s?.note&&hint(s.note)}
 {test&&!!profiles.length&&<>
 {hint('Три HTTPS-запроса через текущий TUN. Для сравнения выбери другой сервер вручную вне игры. Смена сервера может прервать связь со Steam.')}
 {btn('Измерить текущий сервер',()=>act(()=>measure('one')),locked||!on)}
 {measured.length>0&&hint('Измерено за сеанс · '+measured.length)}
 </>}
 </>}
 {btn(details?'Скрыть настройки':'Настройки',()=>show(!details),busy)}
 </PanelSection>
 {details&&s&&<PanelSection title="Happ Decky · 0.3.2">
 {hint('happd · '+s.service+' / Xray · '+s.core)}
 {hint(s.info+' · Трей '+(s.bridge?'временный':s.tray?'системный':'отсутствует'))}
 {s.menu&&btn('Обновить серверы',()=>execute(-4))}
 {(s.bridge||s.tray===false)&&btn(s.bridge?'Выключить временный трей':'Включить временный трей',()=>execute(s.bridge?-3:-2))}
 {hint('Временный трей может влиять на значки других приложений.')}
 {btn('Обновить',()=>{msg('');void refresh()})}
 </PanelSection>}
 </>;
}
export default definePlugin(()=>({name:'Happ Decky',icon:<svg width="1em" height="1em" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 3 21 7v5q0 6-9 10-9-4-9-10V7Z"/><path d="M8 8v8m8-8v8m-8-4h8"/></svg>,content:<Panel/>}));
