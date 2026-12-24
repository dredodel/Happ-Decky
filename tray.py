import asyncio, sys
WATCH='org.kde.StatusNotifierWatcher'
def watcher_interface():
    from dbus_next.service import ServiceInterface,method,dbus_property
    from dbus_next.constants import PropertyAccess
    class Watcher(ServiceInterface):
        @dbus_property(access=PropertyAccess.READ)
        def IsStatusNotifierHostRegistered(self)->'b':
            return True

        @dbus_property(access=PropertyAccess.READ)
        def ProtocolVersion(self)->'i':
            return 0

        @dbus_property(access=PropertyAccess.READ)
        def RegisteredStatusNotifierItems(self)->'as':
            return []

        @method()
        def RegisterStatusNotifierItem(self,service:'s'):
            pass

        @method()
        def RegisterStatusNotifierHost(self,service:'s'):
            pass
    return Watcher(WATCH)

async def start_watcher():
    interface=watcher_interface()
    from dbus_next.aio import MessageBus
    from dbus_next.constants import NameFlag,RequestNameReply
    conn=await MessageBus().connect()
    try:
        conn.export('/StatusNotifierWatcher',interface)
        if await conn.request_name(WATCH,NameFlag.DO_NOT_QUEUE)==RequestNameReply.PRIMARY_OWNER:
            return conn
    except BaseException:
        conn.disconnect()
        raise
    conn.disconnect()
    return None


async def serve():
    if '--check' in sys.argv:
        watcher_interface()
        print('CHECKED',flush=True)
        return
    conn=await asyncio.wait_for(start_watcher(),4)
    if conn is None:
        print('BUSY',flush=True)
        return
    loop=asyncio.get_running_loop()
    stop=asyncio.Event()
    loop.add_reader(0,stop.set)
    try:
        print('READY',flush=True)
        await stop.wait()
    finally:
        loop.remove_reader(0)
        conn.disconnect()

if __name__=='__main__':
    try:
        asyncio.run(serve())
    except ModuleNotFoundError as e:
        print('MODULE '+str(e.name),flush=True)
    except Exception as e:
        print('FAIL '+type(e).__name__,flush=True)
