"""Copy hatlib.js into ../beat.html between its two marker lines. usage: python inline.py"""
import os
here = os.path.dirname(os.path.abspath(__file__)); page = os.path.join(here, '..', 'beat.html')
lib = open(os.path.join(here, 'hatlib.js')).read().rstrip() + '\n'; s = open(page).read(); a, b = '// HATLIB-BEGIN\n', '// HATLIB-END\n'
if a not in s: s = s.replace('// ---- the player ----', a + b + '\n// ---- the player ----', 1)
i, j = s.index(a) + len(a), s.index(b); open(page, 'w').write(s[:i] + lib + s[j:]); print('inlined %d bytes' % len(lib))
