"""Color engine: blending and color order. No clock, files or devices here."""
import random


def rgb(value):
    return value >> 16, (value >> 8) & 255, value & 255


def gradient(colors, t):
    """Blend along a palette from its first color (t=0) to its last (t=1)."""
    t = min(1, max(0, t)) * (len(colors) - 1)
    i = int(t)
    a, b = rgb(colors[i]), rgb(colors[min(i + 1, len(colors) - 1)])
    return tuple(round(x + (y - x) * (t - i)) for x, y in zip(a, b))


def sample(palette, phase):
    position = (phase % 1) * len(palette)
    index = int(position)
    fraction = position - index
    first = palette[index]
    second = palette[(index + 1) % len(palette)]
    return tuple(
        round(((first >> shift) & 255) * (1 - fraction) + ((second >> shift) & 255) * fraction)
        for shift in (16, 8, 0)
    )


class ColorOrder:
    """Choose targets independently of the clock and the way colors blend."""
    def __init__(self):
        self.rng = random.Random()
        self.states = {}
        self.fixed = {}
        self.previous = {}

    def next_index(self, colors, i, shuffle):
        if not shuffle or (shuffle < 1 and self.rng.random() >= shuffle):
            return (i+1) % len(colors)
        alternatives = list(dict.fromkeys(c for c in colors if c != colors[i]))
        return colors.index(self.rng.choice(alternatives)) if alternatives else i

    def step(self, key, colors, phase, shuffle, blend='linear'):
        t = phase * len(colors) if blend == 'linear' else phase
        n = int(t)
        last = self.states.get(key)
        if last is None or last[0] != tuple(colors) or n < last[1]:
            a = self.rng.randrange(len(colors)) if shuffle else n % len(colors)
            b = self.next_index(colors, a, shuffle)
        else:
            _, old, a, b = last
            if n > old:
                a = b
                b = self.next_index(colors, a, shuffle)
        self.states[key] = (tuple(colors), n, a, b)
        u = t-n
        if blend == 'hold':
            return sample([colors[a]], 0)
        if blend == 'fade':
            u = min(1, u*3)
            u = u*u*(3-2*u)
        return sample([colors[a], colors[b]], u/2)

    def pixel(self, key, colors, phase, offset, config, independent):
        if config.get('constant',False):
            seed = config.get('constant_seed',0)
            source = key if config.get('per_key',True) else (0,0)
            signature = (seed,source,tuple(colors))
            last = self.fixed.get(key)
            if last is None or last[0] != signature:
                unique = list(dict.fromkeys(colors))
                rng = random.Random(f'constant:{source}')
                rng.shuffle(unique)
                target = unique[seed % len(unique)]
                rgb = sample([target],0)
                last = (signature,target,self.previous.get(key,rgb),phase)
                self.fixed[key] = last
            _,target,origin,start = last
            t = min(1,max(0,phase-start)) if phase>=start else 1
            u = t*t*(3-2*t)
            result = tuple(round(a+(b-a)*u) for a,b in zip(origin,sample([target],0)))
        else:
            self.fixed.pop(key,None)
            result = self.moving(key,colors,phase,offset,config,independent)
        self.previous[key] = result
        return result

    def moving(self, key, colors, phase, offset, config, independent):
        shuffle = config.get('randomness',100)/100 if config.get('random_next',True) else 0
        if config.get('hold',False):
            source = key if config.get('per_key',True) else 'all'
            return self.step(('steps',source),colors,phase,shuffle,'fade' if config.get('fade') else 'hold')
        if config.get('independent',True):
            return independent.color(key,colors,phase,shuffle)
        if not shuffle:
            return sample(colors,phase+offset)
        return self.step(('cycle',key),colors,phase+offset,shuffle)


class IndependentKeys:
    """One random sequence and transition clock per LED, in units of average fade time."""
    def __init__(self):
        self.keys = {}
        self.order = ColorOrder()

    def color(self, key, palette, t, shuffle=True):
        if getattr(self,'last_palette',None)!=tuple(palette):
            self.keys.clear()
            self.last_palette=tuple(palette)
        if key not in self.keys:
            rng = random.Random(47477 + key[0]*1009 + key[1])
            duration = rng.uniform(.65, 1.35)
            begin = t - duration*rng.random()
            first = rng.randrange(len(palette))
            second = self.order.next_index(palette, first, shuffle)
            self.keys[key] = (rng, begin, duration, first, second)
        rng, begin, duration, first, second = self.keys[key]
        if t < begin or t - begin > 5:
            begin = t
        while t >= begin + duration:
            begin += duration
            duration = rng.uniform(.65, 1.35)
            first = second
            second = self.order.next_index(palette, first, shuffle)
        self.keys[key] = (rng, begin, duration, first, second)
        u = (t-begin)/duration
        u = u*u*(3-2*u)
        a,b = palette[first],palette[second]
        return tuple(round(((a>>s)&255)*(1-u)+((b>>s)&255)*u) for s in (16,8,0))


def key_offsets(rows, cols):
    rng = random.Random(47477)
    offsets = {}
    for row in range(rows):
        for col in range(cols):
            options = [rng.random() for _ in range(12)]
            neighbors = [offsets[key] for key in ((row - 1, col), (row, col - 1)) if key in offsets]

            def separation(phase):
                return min((abs((phase - other + 0.5) % 1 - 0.5) for other in neighbors), default=0)

            offsets[row, col] = max(options, key=separation)
    return offsets
