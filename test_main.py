import unittest
from unittest.mock import patch
import main

def node(i,label,children=None,**props):
    return {'type':'(ia{sv}av)','data':[i,{'label':{'type':'s','data':label},**props},children or []]}

class Tests(unittest.TestCase):
    def setUp(self):
        self.items=main.parse(node(0,'',[
          node(1,'&Connect'),node(2,'Выход'),node(3,'Профили',[
          node(4,'A',**{'toggle-state':1}),node(5,'Добавить'),node(6,'B',enabled=False,**{'toggle-state':0})]),
          node(7,'Disconnect',visible=False)]))
    def test_menu(self):
        self.assertEqual([x['id'] for x in self.items],[1,4,6])
        self.assertTrue(self.items[1]['checked'])
    @patch('main.bus',return_value='')
    @patch('main.inspect_app')
    def test_event(self,state,bus):
        source=':1.10 /MenuBar'
        state.return_value=dict(info='',source=source,items=self.items)
        for args in [(source,2,'Выход'),(source,6,'B'),(source,4,'old'),('stale',4,'A')]:
            main.perform(*args)
        bus.assert_not_called()
        main.perform(source,4,'A')
        bus.assert_called_once_with('call',':1.10','/MenuBar',main.MENU,'Event','isvu','4','clicked','i','0','0')
    @patch('main.run',return_value=None)
    def test_unavailable(self,run):
        self.assertEqual(main.core_status(),'нет данных')

    def test_log(self):
        self.assertEqual(main.failure('secret could not connect to display :0'),'Qt не открыл экран')
        self.assertEqual(main.failure('status=127/UNKNOWN'),'Код выхода 127')
        self.assertNotIn('secret',main.failure('secret'))

    @patch('main.display_env',return_value={'DISPLAY':':1'})
    @patch('main.subprocess.run')
    @patch('main.time.sleep')
    @patch('main.app_pids')
    @patch('main.run',return_value='status=1')
    def test_launch(self,run,pids,sleep,sub,env):
        sub.return_value.returncode=0
        sub.return_value.stderr=''
        pids.return_value=set()
        self.assertIn('Код выхода 1',main.launch())
        self.assertIn('--setenv=DISPLAY=:1',sub.call_args.args[0])
        pids.return_value={'512'}
        self.assertIn('обнаружен',main.launch())
        sub.return_value.returncode=1
        self.assertNotIn('обнаружен',main.launch())

    def test_watcher(self):
        import sys
        sys.path.insert(0,'py_modules')
        import tray
        w=tray.watcher_interface()
        self.assertTrue(w.IsStatusNotifierHostRegistered)
        self.assertEqual(w.ProtocolVersion,0)
        self.assertEqual(w.name,main.WATCH)

    @patch('main.bus')
    def test_direct(self,bus):
        import json
        bus.side_effect=[None,json.dumps({'data':[1,node(0,'',[node(3,'Disconnect')])['data']]})]
        s=main.menu_state({},':1.23 123 Happ\n:1.24 456 Other',{'123'})
        self.assertEqual(s['source'],':1.23 /MenuBar')
        self.assertFalse(s['tray'])
        self.assertEqual(s['items'][0]['label'],'Отключить')

    @patch('main.bus')
    def test_other(self,bus):
        s=main.menu_state({},main.WATCH+' 234 tray\n:1.45 99 Other',{'123'})
        self.assertTrue(s['tray'])
        self.assertEqual(s['clients'],0)
        bus.assert_not_called()

    def test_isolated(self):
        import subprocess
        self.assertEqual(subprocess.check_output(['/usr/bin/python3','-IS',str(main.tray_path()),'--check'],cwd='/tmp'),b'CHECKED\n')

    def test_cleanup(self):
        import subprocess
        proc=subprocess.Popen(['/usr/bin/python3','-IS','-c','import sys;print("READY",flush=True);sys.stdin.read()'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        with patch('main.subprocess.Popen',return_value=proc):
            bridge,msg=main.spawn_tray()
            self.assertTrue(bridge.connected)
            bridge.disconnect()
            self.assertEqual(proc.returncode,0)

    def test_module(self):
        import subprocess
        proc=subprocess.Popen(['/usr/bin/python3','-IS','-c','print("MODULE example")'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        with patch('main.subprocess.Popen',return_value=proc):
            bridge,msg=main.spawn_tray()
            self.assertIsNone(bridge)
            self.assertIn('example',msg)

    @patch('main.run')
    def test_busctl_options(self,run):
        run.side_effect=['o "/MenuBar"',None,None]
        state=main.menu_state({},':1.23 123 Happ',{'123'})
        args=run.call_args_list[1].args
        self.assertEqual(args[args.index('--json=short'):args.index('6')],
          ('--json=short','--','call',':1.23','/MenuBar',main.MENU,'GetLayout','iias','0','-1'))
        self.assertEqual(state['detail'],'Путь меню объявлен')
        self.assertEqual(state['info'],'Нет ответа GetLayout')

    @patch('main.bus')
    def test_unknown_menu(self,bus):
        import json
        bus.side_effect=[None,json.dumps({'data':[1,node(0,'',[node(8,'Hidden text')])['data']]}),None]
        s=main.menu_state({},':1.23 123 Happ',{'123'})
        self.assertTrue(s['menu'])
        self.assertEqual(s['detail'],'Пунктов сверху · 1 | Действий · 0')
        self.assertNotIn('Hidden text',str(s))

    def test_connection(self):
        def state(cmd,core):
            return main.connection(dict(items=main.parse(node(0,'',[node(1,cmd)])),core=core))
        self.assertEqual(state('Disconnect','запущен'),'on')
        self.assertEqual(state('Connect','не обнаружен в службе'),'off')
        self.assertEqual(state('Disconnect','нет данных'),'unknown')
        self.assertEqual(state('Connect','запущен'),'unknown')

    def test_servers(self):
        root=node(0,'',[node(4,'Выбор сервера: A',[node(5,'A',**{'toggle-state':1}),node(6,'Настройки')])])
        self.assertEqual(list(main.folders(root)),[(4,'Выбор сервера: A')])
        self.assertEqual([x['id'] for x in main.parse(root)],[5])

    @patch('main.bus')
    def test_lazy(self,bus):
        main.populate(':1.17 /MenuBar',[4])
        self.assertEqual([c.args[-1] for c in bus.call_args_list],['0','4'])

    @patch('main.asyncio.sleep')
    @patch('main.spawn_tray')
    @patch('main.perform',return_value='OK')
    @patch('main.inspect_app',return_value=dict(app=False,tray=False))
    def test_auto(self,inspect,perform,spawn,sleep):
        import asyncio
        spawn.return_value=(object(),'')
        async def test():
            p=main.Plugin()
            await p._main()
            self.assertEqual(await p.action('',-1,''),'OK')
        asyncio.run(test())
        spawn.assert_called_once()
        perform.assert_called_once()

def connected(name):
    return dict(core='запущен',items=[dict(profile=False,label='Отключить',enabled=True),
        *[dict(profile=True,label=n,enabled=True,checked=n==name) for n in ('A','B')]])

class Latency(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.p=main.Plugin()
        self.p.scores={}
        self.p.stop=False
        self.p.running=True

    async def test_old_batch_calls_rejected(self):
        await self.p._main()
        self.p.running=False
        with patch('main.perform') as perform,patch('main.sample') as sample:
            for mode in ('all','stars'):
                self.assertIn('отключён',await self.p.measure(mode))
            perform.assert_not_called()
            sample.assert_not_called()

    @patch('main.perform')
    @patch('main.read_state',return_value=connected('A'))
    @patch('main.device',return_value='tun0')
    @patch('main.sample',side_effect=[21,300,17])
    async def test_read_only(self,sample,dev,read,perform):
        await self.p._main()
        self.p.running=False
        self.p.scores={'B':44}
        self.assertEqual(await self.p.measure('one'),'')
        await self.p.job
        self.assertEqual(self.p.scores,{'A':21,'B':44})
        self.assertFalse(self.p.running)
        perform.assert_not_called()

    @patch('main.perform')
    @patch('main.read_state',return_value=connected('B'))
    @patch('main.sample',return_value=100)
    async def test_changed_profile(self,sample,read,perform):
        await self.p._bench('A','tun0')
        self.assertFalse(self.p.scores)
        perform.assert_not_called()

    @patch('main.perform')
    async def test_stop(self,perform):
        self.p.stop=True
        await self.p._bench('A','tun0')
        self.assertFalse(self.p.running)
        perform.assert_not_called()

    @patch('main.device',return_value=None)
    @patch('main.read_state',return_value=connected('A'))
    async def test_no_route(self,read,dev):
        self.p.lock=main.asyncio.Lock()
        self.p.running=False
        self.assertIn('TUN',await self.p.measure('one'))
        self.assertFalse(self.p.running)

    @patch('main.device',return_value='tun0')
    @patch('main.subprocess.run')
    async def test_curl(self,run,dev):
        run.return_value.returncode=0
        run.return_value.stdout='200 0.145'
        self.assertEqual(main.sample('tun0'),145)
        self.assertIn('if!tun0',run.call_args.args[0])
        run.return_value.stdout='403 0.010'
        self.assertIsNone(main.sample('tun0'))
        self.assertIsNone(main.sample('tun1'))

    async def test_old_preferences(self):
        self.p=main.Plugin()
        import tempfile
        with tempfile.TemporaryDirectory() as d,patch('main.prefs_path',return_value=main.Path(d)/'choices.json'):
            self.assertEqual(main.settings(),{'stars':[]})
            main.save({'stars':['Германия'],'auto':True,'boot':'old'})
            self.assertEqual(main.settings(),{'stars':['Германия']})
            with patch('main.asyncio.create_task') as task,patch('main.launch') as launch,patch('main.perform') as perform:
                await self.p._main()
                await self.p._unload()
                task.assert_not_called()
                launch.assert_not_called()
                perform.assert_not_called()

    async def test_manual_connect(self):
        self.p=main.Plugin()
        await self.p._main()
        with patch('main.perform',return_value='OK') as perform:
            self.assertEqual(await self.p.action(':1.10 /MenuBar',1,'Подключить'),'OK')
            perform.assert_called_once_with(':1.10 /MenuBar',1,'Подключить')
