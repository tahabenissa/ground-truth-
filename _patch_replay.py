p = 'src/sensorguard/processing/detector_s/replay.py'
s = open(p, encoding='utf-8').read()
old = '        earlier = list(train_blocks)'
new = '        earlier = list(params["train_blocks"])'
assert s.count(old) == 1, s.count(old)
open(p, 'w', encoding='utf-8').write(s.replace(old, new))
print('patched replay.py')
