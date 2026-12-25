"""限制测试机器人消息写操作到指定KOOK服务器，未知写接口默认拒绝。"""


class ScopeDenied(ValueError):pass


async def event_in_scope(gate,event,guild):
    from khl import api
    try:
        channel=event.body.get('channel_id') or event.body.get('target_id')
        if not channel:return False
        data=await gate.exec_req(api.Channel.view(target_id=str(channel)))
        return str(data.get('guild_id') or '')==str(guild)
    except Exception:return False


def install_scope(gate,guild):
    original=gate.request

    async def check_channel(channel):
        if not channel:raise ScopeDenied('测试版拒绝未指定频道的写操作。')
        data=await original('GET','channel/view',params={'target_id':str(channel)})
        if str(data.get('guild_id') or '')!=str(guild):
            raise ScopeDenied('测试版禁止向正式服务器或其他服务器写入消息。')

    async def scoped(method,route,**params):
        method=method.upper()
        if method not in ('GET','HEAD'):
            payload=params.get('json') or params.get('data') or {}
            if route=='message/create':
                await check_channel(payload.get('target_id'))
            elif route in ('message/update','message/delete','message/add-reaction','message/delete-reaction'):
                msg_id=payload.get('msg_id')
                if not msg_id:raise ScopeDenied('测试版拒绝未指定消息的写操作。')
                message=await original('GET','message/view',params={'msg_id':msg_id})
                await check_channel(message.get('target_id'))
            else:raise ScopeDenied('测试版未开放此写接口：'+route)
        return await original(method,route,**params)

    gate.request=scoped
