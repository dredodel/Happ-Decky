import time
import asyncio
import json
import os
import pwd
import re
import subprocess
from pathlib import Path

APP = Path('/home/deck/.local/opt/happ/bin/Happ')
MENU = 'com.canonical.dbusmenu'
COMMANDS = {'connect':'Подключить','подключить':'Подключить','подключиться':'Подключить',
            'disconnect':'Отключить','отключить':'Отключить','отключиться':'Отключить',
            'reconnect':'Переподключить','переподключить':'Переподключить'}
GROUPS = {'servers','server','profiles','profile','сервер','серверы','профиль','профили',
          'выбрать сервер','select server','proxies','прокси','список серверов','выбор сервера','сменить сервер',
          'выбрать профиль','выбор профиля','конфигурации','конфигурация','серверы прокси',
          'server list','change server','select profile','configurations','configs','proxy servers'}

def run(*args):
    try:
        p = subprocess.run(args, timeout=2, capture_output=True, text=True, errors='replace')
        return p.stdout.strip() if p.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None

def bus(*args):
    # End option parsing before the verb. GetLayout uses signed depth -1.
    if 'call' in args:
        i=args.index('call')
        args=(*args[:i], '--', *args[i:])
    return run('/usr/bin/busctl','--user','--no-pager','--timeout=1s',*args)

def unwrap(x):
    return x['data'] if isinstance(x,dict) and 'data' in x else x

def is_group(key):
    return key.split(':',1)[0].strip() in GROUPS

def folders(root):
    for child in unwrap(root)[2]:
        ident,props,kids=unwrap(child)
        if not unwrap(props.get('visible',True)):
            continue
        label=unwrap(props.get('label','')).replace('&','').strip()
        if kids or unwrap(props.get('children-display',''))=='submenu':
            yield ident,label

def populate(source,ids):
    name,path=source.split()
    for ident in [0,*ids[:5]]:
        bus('call',name,path,MENU,'AboutToShow','i',str(ident))

def parse(layout):
    rows = []
    def walk(node, group=False, parent=True):
        ident, props, children = unwrap(node)
        get = lambda key, default: unwrap(props.get(key,default))
        if not get('visible',True):
            return
        enabled = parent and get('enabled',True)
        label = get('label','').replace('&','').strip()
        key = label.casefold().rstrip('…:. ')
        if children:
            for child in children:
                walk(child, group or is_group(key), enabled)
        elif label and ident and (group or key in COMMANDS):
            if group and ('toggle-state' not in props or key in COMMANDS):
                return
            if '://' in label or len(label)>100 or get('type','')=='separator':
                return
            rows.append(dict(id=ident, label=label if group else COMMANDS[key],
                             profile=group, checked=get('toggle-state',0)==1, enabled=bool(enabled)))
    walk(layout)
    return rows

def core_status():
    group=run('/usr/bin/systemctl','--no-pager','show','-p','ControlGroup','--value','happd.service')
    if not group or not group.endswith('/happd.service'):
        return 'нет данных'
    try:
        for pid in (Path('/sys/fs/cgroup')/group.lstrip('/')/'cgroup.procs').read_text().split():
            if Path('/proc',pid,'comm').read_text().strip().lower()=='xray':
                return 'запущен'
        return 'не обнаружен в службе'
    except OSError:
        return 'нет данных'

def app_pids():
    found=set()
    for path in Path('/proc').glob('[0-9]*/exe'):
        try:
            if path.parent.stat().st_uid==os.getuid() and path.samefile(APP):
                found.add(path.parent.name)
        except OSError:
            pass
    return found

def display_env():
    keys=('DISPLAY','XAUTHORITY','WAYLAND_DISPLAY')
    for path in Path('/proc').glob('[0-9]*/comm'):
        try:
            if path.parent.stat().st_uid!=os.getuid() or path.read_text().strip()!='steam':
                continue
            values={}
            for raw in (path.parent/'environ').read_bytes().split(b'\0'):
                k,_,v=raw.partition(b'=')
                if k.decode(errors='replace') in keys and v:
                    values[k.decode()]=os.fsdecode(v)
            if values.get('DISPLAY'):
                return values
        except OSError:
            pass
    return {k:os.environ[k] for k in keys if os.environ.get(k)}

def failure(log):
    log=(log or '').lower()
    for pattern,reason in [('could not connect to display','Qt не открыл экран'),
                           ('authorization required','Нет доступа к экрану'),
                           ('platform plugin','Ошибка платформы Qt'),
                           ('shared libraries','Не найдена библиотека'),
                           ('permission denied','Нет прав на запуск'),
                           ('already exists','Служба запуска уже существует'),
                           ('failed to connect to bus','Недоступен пользовательский D-Bus'),
                           ('core-dump','Аварийное завершение')]:
        if pattern in log:
            return reason
    code=re.search(r'status=([0-9]+)',log)
    return 'Код выхода '+code[1] if code else 'Процесс Happ не найден'

def launch():
    env=display_env()
    unit='happ-decky-'+str(time.monotonic_ns())+'.service'
    opts=['--setenv='+k+'='+v for k,v in env.items()]
    if 'DISPLAY' in env:
        opts.append('--setenv=QT_QPA_PLATFORM=xcb')
    screen=env.get('DISPLAY','сеанс systemd')
    if not re.fullmatch(r':\d+(?:\.\d+)?',screen) and 'DISPLAY' in env:
        screen='X11'
    try:
        p=subprocess.run(['/usr/bin/systemd-run','--user','--collect','--service-type=exec',
                          '--unit='+unit,'--working-directory='+str(APP.parent),*opts,str(APP)],
                         capture_output=True,text=True,errors='replace',timeout=5)
    except subprocess.TimeoutExpired:
        return 'Истекло время запуска. Проверь статус перед повтором'
    except OSError:
        return 'Не удалось вызвать systemd-run'
    if not p.returncode:
        time.sleep(2)
        if app_pids():
            return 'Процесс Happ обнаружен · '+screen
    log=run('/usr/bin/journalctl','--user','-b','--no-pager','-o','cat','-n','25','-u',unit)
    reason=failure(p.stderr+'\n'+(log or ''))
    return f'{reason} · {screen} · systemd-run {p.returncode}'


WATCH='org.kde.StatusNotifierWatcher'

def menu_state(state,listing,pids):
    rows=[line.split() for line in listing.splitlines() if line.strip()]
    names=[r[0] for r in rows if len(r)>1 and r[1] in pids and re.fullmatch(r':\d+\.\d+',r[0])]
    state.update(tray=any(r[0]==WATCH and len(r)>1 and r[1].isdigit() for r in rows),
                 clients=len(names))
    if not pids:
        return state
    state['info']='Нет ответа GetLayout' if names else 'Happ запущен · нет клиента D-Bus'
    state['detail']='Путь меню не объявлен' if names else ''
    for name in names[:6]:
        prop=bus('get-property',name,'/StatusNotifierItem','org.kde.StatusNotifierItem','Menu')
        paths=['/MenuBar','/menu']
        if prop and re.fullmatch(r'o "/[A-Za-z0-9_/]+"',prop):
            if not state.get('menu'):
                state['detail']='Путь меню объявлен'
            paths.insert(0,prop.split('"')[1])
        for path in dict.fromkeys(paths):
            layout=bus('--json=short','call',name,path,MENU,'GetLayout','iias','0','-1','6',
                       'label','type','enabled','visible','toggle-state','children-display')
            if not layout:
                continue
            try:
                root=json.loads(layout)['data'][1]
                items=parse(root)
                count=len(unwrap(root)[2])
                groups=list(folders(root))
                state['groupIds']=[i for i,t in groups if is_group(t.casefold().rstrip('…:. '))]
                state['folders']=[t[:38] for i,t in groups if t and '://' not in t and '@' not in t][:10]
            except (ValueError,TypeError,KeyError,IndexError,AttributeError):
                state['info']='Меню найдено · ошибка чтения'
                continue
            state['detail']=f'Пунктов сверху · {count} | Действий · {len(items)}'
            state.update(menu=True,items=items,source=name+' '+path,
                         info='Меню Happ доступно' if items else 'В меню нет знакомых команд')
            if items:
                return state
    return state

def tray_path():
    import sys
    roots=[getattr(sys.modules.get('decky'),'DECKY_PLUGIN_DIR',None),
           os.getenv('DECKY_PLUGIN_DIR'),Path(__file__).resolve().parent]
    for root in roots:
        if root and (Path(root)/'tray.pyz').is_file():
            return Path(root)/'tray.pyz'
    raise FileNotFoundError('tray.pyz')

class Bridge:
    def __init__(self,proc):
        self.proc=proc

    @property
    def connected(self):
        return self.proc.poll() is None

    def disconnect(self):
        self.proc.stdin.close()
        try:
            self.proc.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.proc.stdout.close()

def spawn_tray():
    import select
    try:
        archive=tray_path()
    except FileNotFoundError:
        return None,'Нет tray.pyz в папке плагина'
    env={k:v for k,v in os.environ.items() if k in
         ('HOME','PATH','DBUS_SESSION_BUS_ADDRESS','XDG_RUNTIME_DIR','LANG')}
    try:
        proc=subprocess.Popen(['/usr/bin/python3','-I','-S',str(archive)],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env)
    except OSError as exc:
        return None,'Запуск python3 · '+type(exc).__name__
    bridge=Bridge(proc)
    try:
        line=(proc.stdout.readline(150).decode(errors='replace').strip()
              if select.select([proc.stdout],[],[],6)[0] else 'TIMEOUT')
        if line=='READY' and bridge.connected:
            return bridge,''
    except Exception:
        bridge.disconnect()
        raise
    bridge.disconnect()
    if line=='BUSY':
        return None,'Трей уже занят'
    if line.startswith('MODULE '):
        return None,'Нет модуля · '+line[7:]
    return None,'Ошибка трея · '+(line or 'python3, код '+str(proc.returncode))

def inspect_app():
    state = dict(core=core_status(),service=run('/usr/bin/systemctl','--no-pager','show','-p','ActiveState',
                             '--value','happd.service') or 'unknown',
                 app=False, menu=False, items=[], source='', info='Нет связи с D-Bus')
    if os.getuid()==0 or pwd.getpwuid(os.getuid()).pw_name!='deck':
        state['info']='Нужен пользователь deck'
        return state
    os.environ.setdefault('XDG_RUNTIME_DIR','/run/user/'+str(os.getuid()))
    os.environ.setdefault('DBUS_SESSION_BUS_ADDRESS','unix:path='+os.environ['XDG_RUNTIME_DIR']+'/bus')
    pids = app_pids()
    state['app']=bool(pids)
    if not pids:
        state['info']='Процесс Happ не найден' if APP.is_file() else 'Не найден файл Happ'
    listing=bus('--no-legend','list')
    return menu_state(state,listing,pids) if listing else state

def perform(source,ident,label):
    state=inspect_app()
    if state['info']=='Нужен пользователь deck':
        return state['info']
    if ident==-1:
        if state['app'] or not APP.is_file():
            return state['info']
        return launch()
    if not source or source!=state['source'] or not any(
        item['id']==ident and item['label']==label and item['enabled'] for item in state['items']):
        return 'Меню изменилось. Повтори выбор'
    name,path=source.split()
    result=bus('call',name,path,MENU,'Event','isvu',str(ident),'clicked','i','0','0')
    return 'Команда отправлена' if result is not None else 'Ошибка D-Bus'

def connection(state):
    labels={i['label'] for i in state['items'] if not i['profile'] and i['enabled']}
    if 'Отключить' in labels and 'Подключить' not in labels and state['core']=='запущен':
        return 'on'
    if 'Подключить' in labels and 'Отключить' not in labels and state['core']=='не обнаружен в службе':
        return 'off'
    return 'unknown'

def prefs_path():
    import sys
    root=getattr(sys.modules.get('decky'),'DECKY_PLUGIN_SETTINGS_DIR',None) or os.getenv('DECKY_PLUGIN_SETTINGS_DIR')
    return (Path(root) if root else Path.home()/'.config'/'happ-decky')/'choices.json'

def settings():
    try:
        data=json.loads(prefs_path().read_text())
        if isinstance(data,dict) and isinstance(data.get('stars'),list):
            return dict(stars=data['stars'])
    except (OSError,ValueError):
        pass
    return dict(stars=[])

def save(data):
    path=prefs_path()
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    with tmp.open('w') as f:
        json.dump(data,f)
    os.replace(tmp,path)

def profiles(s):
    return [i for i in s['items'] if i['profile']]

def current(s):
    selected=[i['label'] for i in profiles(s) if i['checked']]
    return selected[0] if len(selected)==1 else None

def device():
    raw=run('/usr/bin/ip','-j','-4','route','get','1.1.1.1')
    try:
        dev=json.loads(raw)[0]['dev']
        if not re.fullmatch(r'[A-Za-z0-9._-]{1,15}',dev):
            return None
        if int((Path('/sys/class/net')/dev/'tun_flags').read_text(),0)&1:
            return dev
    except (ValueError,TypeError,KeyError,IndexError,OSError):
        pass
    return None

def sample(dev):
    if not dev or device()!=dev:
        return None
    try:
        p=subprocess.run(['/usr/bin/curl','-q','--silent','--noproxy','*','--interface','if!'+dev,
            '--max-time','4','--output','/dev/null','--write-out','%{http_code} %{time_starttransfer}',
            'https://1.1.1.1/cdn-cgi/trace'],capture_output=True,timeout=5,text=True)
        code,elapsed=p.stdout.split()
        if not p.returncode and code=='200' and device()==dev and float(elapsed)>0:
            return max(1,round(float(elapsed)*1000))
    except (OSError,ValueError,subprocess.TimeoutExpired):
        pass
    return None

async def read_state():
    return await asyncio.to_thread(inspect_app)

class Plugin:
    running=False
    job=None
    note=''
    async def preference(self,key,value):
        async with self.lock:
            cfg=settings()
            if key=='star' and value and current(await read_state())==value:
                stars=cfg['stars']
                if value in stars:
                    stars.remove(value)
                else:
                    stars.append(value)
            else:
                return 'Сначала выбери сервер'
            try:
                save(cfg)
            except OSError:
                return 'Настройки не сохранены'
            return ''

    async def measure(self,mode):
        if mode=='stop':
            self.stop=True
            return ''
        async with self.lock:
            if mode!='one':
                return 'Автоматический перебор отключён'
            if self.running:
                return 'Проверка уже идёт'
            self.note=''
            s=await read_state()
            first=current(s)
            if connection(s)!='on' or not first:
                return 'Сначала подключись к серверу'
            dev=await asyncio.to_thread(device)
            if not dev:
                return 'Нет маршрута TUN к 1.1.1.1. Проверь режим TUN в Happ'
            pool=profiles(s)
            names=[i['label'] for i in pool]
            if names.count(first)!=1:
                return 'Имя выбранного профиля повторяется'
            self.running=True
            self.stop=False
            self.note='Проверяю текущий сервер…'
            self.scores.pop(first,None)
            self.job=asyncio.create_task(self._bench(first,dev))
            return ''

    async def _bench(self,name,dev):
        try:
            values=[]
            for n in range(3):
                if self.stop:
                    self.note='Проверка остановлена'
                    return
                self.note=f'{name} · замер {n+1}/3'
                value=await asyncio.to_thread(sample,dev)
                state=await read_state()
                if self.stop:
                    self.note='Проверка остановлена'
                    return
                if current(state)!=name or connection(state)!='on' or await asyncio.to_thread(device)!=dev:
                    self.note='Профиль или маршрут изменился. Замер отменён'
                    return
                if value is None:
                    self.note='Нет результата от 1.1.1.1 через TUN'
                    return
                values.append(value)
            self.scores[name]=sorted(values)[1]
            self.note=f'{name} · {self.scores[name]} мс'
        except Exception:
            self.note='Не удалось измерить задержку'
        finally:
            self.running=False

    async def _main(self):
        self.lock=asyncio.Lock()
        self.scores={}

    watcher=None

    async def _unload(self):
        if self.running:
            self.stop=True
            await self.job
        await self._close_bridge()

    async def _close_bridge(self):
        if self.watcher:
            self.watcher.disconnect()
            self.watcher=None

    async def status(self):
        async with self.lock:
            state=await asyncio.to_thread(inspect_app)
            state['connection']=connection(state)
            cfg=settings()
            state.update(stars=cfg['stars'],scores=self.scores.copy(),
                         running=self.running,note=self.note)
            state['bridge']=bool(self.watcher and self.watcher.connected)
            return state

    async def action(self,source,ident,label):
        async with self.lock:
            if self.running:
                return 'Сначала останови проверку'
            self.note=''
            return await self._action(source,ident,label)

    async def _action(self,source,ident,label):
            if ident==-3:
                await self._close_bridge()
                return 'Временный трей выключен'
            if ident==-4:
                state=await asyncio.to_thread(inspect_app)
                if not source or source!=state['source']:
                    return 'Меню недоступно'
                await asyncio.to_thread(populate,source,state.get('groupIds',[]))
                await asyncio.sleep(.35)
                updated=await asyncio.to_thread(inspect_app)
                count=sum(i['profile'] for i in updated['items'])
                return f'Доступно вариантов · {count}' if count else 'В меню нет распознанных профилей'
            if ident==-1:
                before=await asyncio.to_thread(inspect_app)
                if before['app'] or before.get('tray') is not False:
                    return await asyncio.to_thread(perform,source,ident,label)
            if ident in (-2,-1):
                if self.watcher and self.watcher.connected:
                    return 'Временный трей уже включён'
                if self.watcher:
                    await self._close_bridge()
                state=await asyncio.to_thread(inspect_app)
                if state.get('tray') is not False:
                    return 'Трей уже есть или D-Bus недоступен'
                try:
                    self.watcher,error=await asyncio.to_thread(spawn_tray)
                except ModuleNotFoundError as exc:
                    return "Нет модуля Decky · "+str(exc.name)
                except Exception as exc:
                    return 'Ошибка трея · '+type(exc).__name__
                if not self.watcher:
                    return error
                await asyncio.sleep(1)
                if ident==-1:
                    return await asyncio.to_thread(perform,source,ident,label)
                return 'Трей включён. Если меню не появилось, запусти Happ заново с включённым треем.'
            return await asyncio.to_thread(perform,source,ident,label)

if __name__=='__main__':
    s=inspect_app()
    print(s['service'],s['info'],'Пунктов:',len(s['items']))
