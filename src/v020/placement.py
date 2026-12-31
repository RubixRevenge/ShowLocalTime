"""Emit movie-owned layout for 0.2.3. Width includes the two optional suffixes."""
ADD, SUB, MUL, DIV = 0xa0, 0xa1, 0xa2, 0xa3
FALSE, TRUE, LT, JUMP = 0x12, 0x11, 0x15, 0x10


def build(Code,q):
    # rcPlace(widthAt48). Only the clock is moved. Parent and bounds are
    # temporary locals. An old six-field marker means native X/Y placement.
    c=Code(); c.begin()
    c.prop('rcOptions'); c.get('length'); c.integer(9); c.emit(0xac); c.jump(FALSE,'done')
    for corner in ('TL','TR','BL','BR'):
        c.option(6); c.text(corner); c.emit(0xac); c.jump(TRUE,'view')
    c.jump(JUMP,'done')
    c.label('view')
    c.prop('parent'); c.save(2)
    c.local(2); c.jump(FALSE,'fallback')
    c.emit(0x60,q('flash.system.ApplicationDomain')); c.get('currentDomain'); c.save(3)
    c.local(3); c.jump(FALSE,'fallback')
    c.local(3); c.text('scaleform.gfx.Extensions'); c.call('hasDefinition',1); c.jump(FALSE,'fallback')
    c.local(3); c.text('scaleform.gfx.Extensions'); c.call('getDefinition',1); c.save(3)
    c.local(3); c.jump(FALSE,'fallback')
    c.local(3); c.get('visibleRect'); c.save(3)
    c.local(3); c.jump(FALSE,'fallback')
    # Convert through the parent, never the already-transformed child.
    for attr,slot in [('topLeft',4),('bottomRight',5)]:
        c.local(2); c.local(3); c.get(attr); c.call('globalToLocal',1); c.save(slot)
        c.local(slot); c.jump(FALSE,'fallback')
    for attr,slot in [('x',6),('y',7)]:
        c.local(4); c.get(attr); c.save(slot)
        c.local(5); c.get(attr); c.local(slot); c.emit(SUB); c.save(slot+2)
    # Positive tests also reject NaN. Allow translated, non-zero visible origins.
    for slot,lo,hi in [(6,-32767,32767),(7,-32767,32767),(8,0,32767),(9,0,32767)]:
        c.integer(abs(lo))
        if lo<0:c.emit(0x90)
        c.local(slot); c.jump(LT,'low'+str(slot)); c.jump(JUMP,'fallback')
        c.label('low'+str(slot))
        c.local(slot); c.integer(hi); c.jump(LT,'high'+str(slot)); c.jump(JUMP,'fallback')
        c.label('high'+str(slot))
    c.jump(JUMP,'place')
    c.label('fallback')
    # 1920 x 1080 HUD, loader origin (1884 - 1120, 36 - 4).
    for slot,n in enumerate((-764,-32,1920,1080),6):
        c.integer(abs(n))
        if n<0:c.emit(0x90)
        c.save(slot)
    c.label('place')
    c.local(9); c.integer(1080); c.emit(DIV); c.save(10)
    c.local(1); c.prop('rcScale'); c.emit(MUL); c.local(10); c.emit(MUL); c.save(11)
    # A tall, narrow window can be narrower than the full AM/PM + seconds
    # layout. Reduce both axes together only if the digits would overflow.
    c.local(8); c.local(11); c.jump(LT,'shrink'); c.jump(JUMP,'size')
    c.label('shrink')
    c.local(10); c.local(8); c.emit(MUL); c.local(11); c.emit(DIV); c.save(10)
    c.local(8); c.save(11)
    c.label('size')
    c.option(3); c.emit(0x73); c.local(10); c.emit(MUL); c.save(12)

    # Locate the padded box from its selected edge, then shift the digits.
    # X is right-positive, Y is up-positive in all four corners.
    for axis,far in enumerate((('TR','BR'),('BL','BR'))):
        key='xy'[axis]
        c.local(8+axis); c.local(11+axis)
        if axis:
            # Reserve 48 + 8 + 48 units, but keep one digit height of padding.
            c.option(4); c.text('Both'); c.emit(0xac); c.jump(FALSE,'height')
            c.integer(104); c.emit(MUL); c.integer(48); c.emit(DIV)
            c.label('height')
        c.emit(SUB); c.save(15)
        for corner in far:
            c.option(6); c.text(corner); c.emit(0xac); c.jump(TRUE,'far'+key)
        c.local(12); c.jump(JUMP,'shift'+key)
        c.label('far'+key); c.local(15); c.local(12); c.emit(SUB)
        c.label('shift'+key)
        c.option(7+axis); c.emit(0x73); c.local(10); c.emit(MUL)
        c.emit(SUB if axis else ADD); c.save(13+axis)
        c.local(13+axis); c.integer(0); c.jump(LT,'min'+key)
        c.local(15); c.local(13+axis); c.jump(LT,'max'+key)
        c.jump(JUMP,'next'+key)
        c.label('min'+key); c.integer(0); c.save(13+axis); c.jump(JUMP,'next'+key)
        c.label('max'+key); c.local(15); c.save(13+axis)
        c.label('next'+key)
    # Existing drawing coordinates are right/top anchored at (1120,4).
    for slot,edge in [(13,1120),(14,4)]:
        c.local(slot); c.local(slot-7); c.emit(ADD)
        if slot==13:c.local(11); c.emit(ADD)
        c.integer(edge); c.local(10); c.emit(MUL); c.emit(SUB); c.save(slot)
    for name,slot in [('scaleX',10),('scaleY',10),('x',13),('y',14)]:
        c.prop(name); c.local(slot); c.emit(0xac); c.jump(TRUE,'skip'+name)
        c.local(); c.local(slot); c.put(name)
        c.label('skip'+name)
    c.label('done'); c.ret()
    return 'rcPlace',c,1,16
