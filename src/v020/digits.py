"""Emit the private 0.2.2 display methods using the shared AVM2 assembler.

All measurements are relative to the top right at size 48. Bars have a
two-unit black outer edge. Only the final rectangle coordinates are scaled.
"""
ADD, SUB, MUL, DIV = 0xa0, 0xa1, 0xa2, 0xa3
FALSE = 0x12

# Geometry expressed independently of the study's seven-bit readback decoder.
TOP=(0,0,26,6)
UR=(20,0,6,22)
LR=(20,22,6,22)
BASE=(0,38,26,6)
LL=(0,22,6,22)
UL=(0,0,6,22)
MID=(0,19,26,6)
SHAPES={
    '0':(TOP,UR,LR,BASE,LL,UL),
    '1':(UR,LR),
    '2':(TOP,UR,MID,LL,BASE),
    '3':(TOP,UR,MID,LR,BASE),
    '4':(UL,MID,UR,LR),
    '5':(TOP,UL,MID,LR,BASE),
    '6':(TOP,UL,MID,LL,LR,BASE),
    '7':(TOP,UR,LR),
    '8':(TOP,UR,LR,BASE,LL,UL,MID),
    '9':(TOP,UR,LR,BASE,UL,MID),
    ':':((0,10,6,6),(0,28,6,6)),
    # Label strokes share the clock's outline, scale and solid-backing option.
    'C':((0,8,20,4),(0,8,4,28),(0,32,20,4)),
    'G':((0,8,20,4),(0,8,4,28),(0,32,20,4),(16,21,4,15),(10,21,10,4)),
    'a':((0,16,18,4),(14,16,4,20),(0,24,18,4),(0,24,4,12),(0,32,18,4)),
    'm':((0,16,26,4),(0,16,4,20),(11,16,4,20),(22,16,4,20)),
    'e':((0,16,18,4),(0,16,4,20),(0,24,18,4),(14,16,4,12),(0,32,18,4)),
    'A':((0,8,20,4),(0,8,4,28),(16,8,4,28),(0,20,20,4)),
    'P':((0,8,20,4),(0,8,4,28),(16,8,4,16),(0,20,20,4)),
    'M':((0,8,4,28),(20,8,4,28),(4,8,4,8),(16,8,4,8),
         (7,14,4,7),(13,14,4,7),(10,19,4,6))
}


def enabled(c,i):
    c.option(i); c.text('1'); c.emit(0xac)


def setup(c):
    c.local(); c.option(3); c.emit(0x73); c.integer(48); c.emit(DIV); c.put('rcScale')


def changed(t):
    # Cache only after dispatching a complete new painting operation.
    t.prop('rcLast'); t.local(3); t.jump(0x19,'end')
    t.local(); t.local(3); t.call('rcPaint',1,True)
    t.local(); t.local(3); t.put('rcLast')


def build(Code,corners=False):
    # rcPaint(text). Clear the preceding glyphs exactly once. Black underlay
    # precedes all white strokes so no later outline cuts a white joint.
    p=Code(); p.begin()
    p.integer(146)
    for i,delta in ((2,82),(1,66)):
        skip='skip'+str(i)
        enabled(p,i); p.jump(FALSE,skip)
        p.integer(delta); p.emit(ADD); p.label(skip)
    p.save(2)
    p.prop('graphics'); p.call('clear',0,True)
    # rcRow is the vertical offset in unscaled units. Align the time columns
    # and colons, including the AM/PM suffix, independently of label width.
    p.local(); p.integer(0); p.put('rcRow')
    p.option(4); p.text('Both'); p.emit(0xac); p.jump(FALSE,'single')
    p.local(1); p.text('|'); p.call('split',1); p.save(3)
    p.local(2); p.integer(132); p.emit(ADD); p.save(2)

    def row(key,labels,offset):
        if offset:
            p.local(); p.integer(offset); p.put('rcRow')
        enabled(p,5); p.jump(FALSE,'edge'+key)
        p.local(); p.local(2); p.emit(0x90); p.integer(offset); p.local(2)
        p.integer(48); p.integer(0); p.integer(0); p.call('rcBox',6,True)
        p.jump(0x10,'face'+key)
        for pad,layer in ((2,'edge'),(0,'face')):
            p.label(layer+key)
            def ink():
                p.integer(pad)
                if pad:p.integer(0)
                else:p.text('0xFFFFFF'); p.emit(0x74)
            p.local()
            if labels:p.local(3); p.get(key)
            else:p.local(1)
            p.local(2); p.emit(0x90)
            if labels:p.integer(132); p.emit(ADD)
            ink(); p.call('rcLine',4,True)
            for letter,x in labels:
                p.local(); p.text(letter); p.integer(x); p.local(2); p.emit(SUB)
                ink(); p.call('rcGlyph',4,True)
    row('0',[('P',56),('C',82),(':',108)],0)
    p.local(3); p.get('1'); p.jump(FALSE,'place')
    row('1',[('G',2),('a',28),('m',52),('e',84),(':',108)],56)
    p.jump(0x10,'place')
    p.label('single')
    row('single',[],0)
    p.label('place')
    if corners:
        p.local();p.local(2);p.call('rcPlace',1,True)
    p.ret()

    # rcLine(text, left, padding, color). The suffix is always at the right.
    line=Code(); line.begin()
    def letter(index,x,absolute=False):
        line.local(); line.local(1)
        for n in (index,index+1):
            line.integer(abs(n))
            if n<0:line.emit(0x90)
        line.call('slice',2)
        if absolute:
            line.integer(-x); line.emit(0x90)
        else:
            line.local(2); line.integer(x); line.emit(ADD)
        line.local(3); line.local(4); line.call('rcGlyph',4,True)
    for i,x in enumerate((2,36,70,84,118)):letter(i,x)
    enabled(line,2); line.jump(FALSE,'suffix')
    for i,x in enumerate((152,166,200),5):letter(i,x)
    line.label('suffix')
    enabled(line,1); line.jump(FALSE,'end')
    letter(-2,-54,True)
    line.local(); line.text('M'); line.integer(26); line.emit(0x90)
    line.local(3); line.local(4); line.call('rcGlyph',4,True)
    line.label('end'); line.ret()

    # rcGlyph(character, x, padding, color). No font, field or filter path.
    g=Code(); g.begin()
    for character,bars in SHAPES.items():
        g.local(1); g.text(character); g.emit(0xac); g.jump(FALSE,character)
        for x,y,w,h in bars:
            g.local(); g.local(2); g.integer(x); g.emit(ADD)
            g.integer(y+2); g.prop("rcRow"); g.emit(ADD); g.integer(w); g.integer(h)
            g.local(3); g.local(4); g.call('rcBox',6,True)
        g.ret(); g.label(character)
    g.ret()

    # rcBox(x,y,width,height,padding,color). Give every rectangle a separate
    # fill as on the verified white indicator. Overlapping bars stay solid.
    b=Code(); b.begin()
    b.prop('graphics'); b.local(6); b.call('beginFill',1,True)
    b.prop('graphics')
    for i,origin in ((1,1120),(2,4),(3,None),(4,None)):
        b.local(i); b.local(5)
        if origin is None:
            b.integer(2); b.emit(MUL); b.emit(ADD)
        else:
            b.emit(SUB)
        b.prop('rcScale'); b.emit(MUL)
        if origin is not None:
            b.integer(origin); b.emit(ADD)
    b.call('drawRect',4,True)
    b.prop('graphics'); b.call('endFill',0,True); b.ret()
    return [('rcPaint',p,1,4),('rcLine',line,4,5),('rcGlyph',g,4,5),('rcBox',b,6,7)]
