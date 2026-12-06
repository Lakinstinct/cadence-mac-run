import re,sys
p='Sources/CadenceUI/Tempo/TempoRenderer.swift'
s=open(p).read()
a='        return (rise, opacity)'
assert a in s, 'TempoRenderer pattern not found'
s=s.replace(a,'        return (CGFloat(rise), opacity)'); open(p,'w').write(s)
p='Sources/CadenceUI/Sheets/WrapUpSheet.swift'
s=open(p).read()
i=s.index('struct SignalTile: View')
head,t=s[:i],s[i:]
t=t.replace('    var body: some View {\n        HStack(spacing: CadenceSpace.s8) {','    private var base: some View {\n        HStack(spacing: CadenceSpace.s8) {',1)
m1='        .contentShape(RoundedRectangle'
assert m1 in t, 'contentShape marker not found'
t=t.replace(m1,'    }\n\n    private var interactive: some View {\n        base\n'+m1,1)
m2='        .contextMenu {'
assert m2 in t, 'contextMenu marker not found'
t=t.replace(m2,'    }\n\n    var body: some View {\n        interactive\n'+m2,1)
open(p,'w').write(head+t)
