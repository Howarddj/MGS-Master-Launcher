import os
import sys
import math
import time
import json
import tempfile
from datetime import datetime

try:
    import pygame
except Exception as e:
    print('ERROR: pygame could not be imported.')
    print(type(e).__name__ + ':', e)
    input('Press ENTER to close...')
    raise SystemExit(1)

def get_base_dir():
    """Folder for logs: next to the .exe (or .py). Never a temp folder."""
    if getattr(sys, 'frozen', False):
        candidates = [os.path.dirname(os.path.abspath(sys.argv[0])),
                      os.path.dirname(os.path.abspath(sys.executable))]
    else:
        candidates = [os.path.dirname(os.path.abspath(__file__))]
    tmp = os.path.normcase(os.path.abspath(tempfile.gettempdir()))
    for c in candidates:
        if os.path.normcase(c).startswith(tmp):
            continue                            # PyInstaller / zip temp folder
        try:
            test = os.path.join(c, '.write_test')
            with open(test, 'w') as f:
                f.write('x')
            os.remove(test)
            return c
        except Exception:
            continue
    # Last resort: a visible, permanent folder
    return os.path.join(os.path.expanduser('~'), 'Documents', 'MGS_Controller_Mapper')


BASE = get_base_dir()
LOG_DIR = os.path.join(BASE, 'controller_logs')
os.makedirs(LOG_DIR, exist_ok=True)

# (label, action, short title, hint)
TESTS = [
    ('D-PAD UP', 'up', 'Press D-PAD UP', 'Press only that direction.'),
    ('D-PAD DOWN', 'down', 'Press D-PAD DOWN', 'Press only that direction.'),
    ('D-PAD LEFT', 'left', 'Press D-PAD LEFT', 'Press only that direction.'),
    ('D-PAD RIGHT', 'right', 'Press D-PAD RIGHT', 'Press only that direction.'),
    ('CONFIRM / LAUNCH', 'launch', 'Press CONFIRM / LAUNCH',
     'Press the button you want to use to confirm (A on an Xbox pad).'),
    ('LEFT SHOULDER / FILTER PREVIOUS', 'filter_prev', 'Press LEFT SHOULDER',
     'The bumper on the top left of the controller.'),
    ('RIGHT SHOULDER / FILTER NEXT', 'filter_next', 'Press RIGHT SHOULDER',
     'The bumper on the top right of the controller.'),
    ('SORT / MENU / START', 'sort', 'Press START / MENU',
     'The small button right of centre.'),
    ('CLOSE / BACK / SELECT', 'close', 'Press BACK / SELECT',
     'The small button left of centre.'),
]

# Which part of the drawn controller each action is shown on
ACTION_PART = {
    'up': 'up', 'down': 'down', 'left': 'left', 'right': 'right',
    'launch': 'face_bottom', 'filter_prev': 'lb', 'filter_next': 'rb',
    'sort': 'start', 'close': 'select',
}

JOY_REMOVED = getattr(pygame, 'JOYDEVICEREMOVED', -10002)
TIMEOUT = 90
NEUTRAL_TIME = 0.25

W, H = 980, 740
CX, CY = W // 2, 305


# Colours
BG = (18, 20, 28)
PANEL = (30, 33, 44)
BODY = (58, 63, 80)
BODY_EDGE = (88, 95, 120)
PART = (96, 103, 128)
TEXT = (232, 235, 245)
DIM = (140, 146, 165)
ACCENT = (64, 156, 255)
AMBER = (255, 190, 60)
GREEN = (70, 205, 120)
RED = (225, 90, 90)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def safe(v):
    try:
        return str(v)
    except Exception:
        return 'N/A'


def controller_info(js):
    def get(fn, default='N/A'):
        try:
            return fn()
        except Exception:
            return default
    return {
        'name': get(js.get_name, 'Unknown Controller'),
        'guid': get(js.get_guid, 'N/A'),
        'device_id': get(js.get_id, 'N/A'),
        'instance_id': get(js.get_instance_id, 'N/A'),
        'axes': get(js.get_numaxes, 0),
        'buttons': get(js.get_numbuttons, 0),
        'hats': get(js.get_numhats, 0),
        'balls': get(js.get_numballs, 0),
    }


def neutral(js):
    # Buttons and hats only. Analog axes are ignored on purpose because some
    # controllers (e.g. Switch Pro) report non-zero values while idle.
    try:
        for i in range(js.get_numbuttons()):
            if js.get_button(i):
                return False
        for i in range(js.get_numhats()):
            if tuple(js.get_hat(i)) != (0, 0):
                return False
        return True
    except Exception:
        return False


def requested_hat(label):
    return {
        'D-PAD UP': (0, 1),
        'D-PAD DOWN': (0, -1),
        'D-PAD LEFT': (-1, 0),
        'D-PAD RIGHT': (1, 0),
    }.get(label)


def save(info, tests):
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    name = ''.join(c if c.isalnum() or c in ' _-' else '_' for c in safe(info['name'])).strip() or 'Unknown_Controller'
    stem = name + '_' + stamp
    data = {'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'controller': info, 'tests': tests}
    jp = os.path.join(LOG_DIR, stem + '.json')
    tp = os.path.join(LOG_DIR, stem + '.txt')
    with open(jp, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4)
    with open(tp, 'w', encoding='utf-8') as f:
        f.write('MGS CONTROLLER MAPPING LOG\n' + '=' * 68 + '\n')
        for k, v in info.items():
            f.write('%s: %s\n' % (k, v))
        f.write('\nINPUT RESULTS\n' + '=' * 68 + '\n')
        for t in tests:
            f.write('\nREQUESTED: %s\nACTION:    %s\nRESULT:    %s\nDETECTED:  %s\n'
                    % (t['requested'], t['action'], t['result'], t['detected']))
    return jp, tp


class App:
    def __init__(self):
        pygame.init()
        pygame.joystick.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption('MGS Controller Mapper')
        self.clock = pygame.time.Clock()

        names = 'segoeui,arial,helvetica,dejavusans'
        self.f_big = pygame.font.SysFont(names, 40, bold=True)
        self.f_med = pygame.font.SysFont(names, 24)
        self.f_small = pygame.font.SysFont(names, 18)
        self.f_tiny = pygame.font.SysFont(names, 15)

        self.running = True
        self.js = None
        self.info = None
        self.message = ''
        self.state = 'find'   # find | release | prompt | flash | done
        self.reset_run()
        self.saved = None

    # ---------- state helpers ----------
    def reset_run(self):
        self.idx = 0
        self.tests = []
        self.results = {}      # action -> result string
        self.detail = {}       # action -> raw text
        self.saved = None
        self.last_raw = ''

    def begin_test(self):
        self.state = 'release'
        self.neutral_since = None
        self.deadline = None

    def record(self, status, detected):
        label, action = TESTS[self.idx][0], TESTS[self.idx][1]
        self.tests.append({'requested': label, 'action': action, 'result': status, 'detected': detected})
        self.results[action] = status
        self.detail[action] = detected['raw'] if detected else status.upper()

    def finish(self):
        try:
            self.saved = save(self.info, self.tests)
        except Exception as e:
            self.saved = None
            self.message = 'Could not save log: %s' % e
        self.state = 'done'

    def request_exit(self):
        if self.state in ('release', 'prompt') and self.info:
            self.record('exit', None)
            self.finish()
        self.running = False

    def on_removed(self):
        if self.state in ('release', 'prompt') and self.info:
            self.record('removed', None)
            self.finish()
        self.js = None
        self.info = None
        self.message = 'Controller disconnected. Connect a controller to start again.'
        self.reset_run()
        self.state = 'find'

    # ---------- input checking ----------
    def check_input(self, joy_events):
        js = self.js
        label = TESTS[self.idx][0]
        action = TESTS[self.idx][1]
        wanted_hat = requested_hat(label)
        button_test = wanted_hat is None
        try:
            use_hat = js.get_numhats() > 0 if wanted_hat is not None else False
        except Exception:
            use_hat = False

        for e in joy_events:
            if e.type == pygame.JOYBUTTONDOWN:
                if button_test or (wanted_hat is not None and not use_hat):
                    return {'event': 'JOYBUTTONDOWN', 'button': int(e.button),
                            'raw': 'Button %d' % int(e.button)}
            elif e.type == pygame.JOYHATMOTION:
                if wanted_hat is not None and use_hat:
                    value = tuple(e.value)
                    if value == wanted_hat:
                        return {'event': 'JOYHATMOTION', 'hat': int(e.hat), 'value': list(value),
                                'raw': 'Hat %d %s' % (int(e.hat), value)}
            # JOYAXISMOTION is ignored on purpose so stick movement can't create mappings.

        try:
            if wanted_hat is not None and not use_hat:
                for i in range(js.get_numbuttons()):
                    if js.get_button(i):
                        return {'event': 'JOYBUTTONSTATE', 'button': i, 'raw': 'Button %d' % i}
            if wanted_hat is not None and use_hat:
                for i in range(js.get_numhats()):
                    if tuple(js.get_hat(i)) == wanted_hat:
                        return {'event': 'JOYHATSTATE', 'hat': i, 'value': list(wanted_hat),
                                'raw': 'Hat %d %s' % (i, wanted_hat)}
        except Exception:
            self.on_removed()
        return None

    def live_text(self):
        js = self.js
        if not js:
            return ''
        try:
            parts = []
            for i in range(js.get_numbuttons()):
                if js.get_button(i):
                    parts.append('Button %d' % i)
            for i in range(js.get_numhats()):
                v = tuple(js.get_hat(i))
                if v != (0, 0):
                    parts.append('Hat %d %s' % (i, v))
            return ', '.join(parts)
        except Exception:
            return ''

    # ---------- update ----------
    def update(self):
        now = time.monotonic()
        joy_events = []
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                self.request_exit()
                return
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    self.request_exit()
                    return
                if e.key == pygame.K_s and self.state in ('prompt', 'release'):
                    self.record('skipped', None)
                    self.advance()
                    return
                if e.key == pygame.K_r and self.state == 'done':
                    self.reset_run()
                    self.begin_test()
                    return
            if e.type == JOY_REMOVED and self.js:
                try:
                    if e.instance_id == self.js.get_instance_id():
                        self.on_removed()
                        return
                except Exception:
                    self.on_removed()
                    return
            if e.type in (pygame.JOYBUTTONDOWN, pygame.JOYHATMOTION, pygame.JOYAXISMOTION):
                joy_events.append(e)

        if self.state == 'find':
            try:
                count = pygame.joystick.get_count()
            except Exception:
                count = 0
            for index in range(count):
                try:
                    js = pygame.joystick.Joystick(index)
                    js.init()
                    self.js = js
                    self.info = controller_info(js)
                    self.message = ''
                    self.reset_run()
                    self.begin_test()
                    break
                except Exception as ex:
                    self.message = 'Could not open controller %d: %s' % (index, ex)

        elif self.state == 'release':
            if neutral(self.js):
                if self.neutral_since is None:
                    self.neutral_since = now
                elif now - self.neutral_since >= NEUTRAL_TIME:
                    self.state = 'prompt'
                    self.deadline = now + TIMEOUT
            else:
                self.neutral_since = None

        elif self.state == 'prompt':
            result = self.check_input(joy_events)
            if self.state != 'prompt':
                return
            if result:
                self.record('matched', result)
                self.state = 'flash'
                self.flash_until = now + 0.8
            elif now > self.deadline:
                self.record('timeout', None)
                self.advance()

        elif self.state == 'flash':
            if now >= self.flash_until:
                self.advance()

        if self.js and self.state != 'find':
            self.last_raw = self.live_text()

    def advance(self):
        self.idx += 1
        if self.idx >= len(TESTS):
            self.idx = len(TESTS) - 1
            self.finish()
        else:
            self.begin_test()

    # ---------- drawing ----------
    def text(self, s, font, color, pos, anchor='topleft'):
        surf = font.render(s, True, color)
        r = surf.get_rect()
        setattr(r, anchor, pos)
        self.screen.blit(surf, r)
        return r

    def part_color(self, action, pulse):
        if self.state in ('release', 'prompt') and TESTS[self.idx][1] == action:
            base = ACCENT if self.state == 'prompt' else AMBER
            return lerp(PART, base, 0.5 + 0.5 * pulse), True
        if self.state == 'flash' and TESTS[self.idx][1] == action:
            return GREEN, False
        res = self.results.get(action)
        if res == 'matched':
            return GREEN, False
        if res in ('timeout', 'skipped'):
            return lerp(PART, RED, 0.6), False
        return PART, False

    def ring_rect(self, rect, pulse, color, radius=10):
        g = int(4 + pulse * 6)
        pygame.draw.rect(self.screen, color, rect.inflate(g * 2, g * 2), width=3, border_radius=radius + g)

    def ring_circle(self, center, r, pulse, color):
        pygame.draw.circle(self.screen, color, center, int(r + 5 + pulse * 7), width=3)

    def draw_controller(self, now):
        s = self.screen
        pulse = (math.sin(now * 6) + 1) / 2
        ring_col = ACCENT if self.state == 'prompt' else AMBER
        dark = (44, 48, 62)

        # bumpers (moved in from the edges)
        for action, label, x in (('filter_prev', 'LB', CX - 205), ('filter_next', 'RB', CX + 85)):
            rect = pygame.Rect(x, CY - 128, 120, 30)
            col, active = self.part_color(action, pulse)
            pygame.draw.rect(s, col, rect, border_radius=12)
            if active:
                self.ring_rect(rect, pulse, ring_col, 12)
            self.text(label, self.f_small, TEXT, rect.center, 'center')

        # guide button (decorative)
        pygame.draw.circle(s, dark, (CX, CY - 62), 17)
        pygame.draw.circle(s, PART, (CX, CY - 62), 11)

        # sticks (decorative): left upper-left, right lower-centre, like an Xbox pad
        for c in ((CX - 165, CY - 40), (CX + 85, CY + 12)):
            pygame.draw.circle(s, dark, c, 32)
            pygame.draw.circle(s, PART, c, 22)
            pygame.draw.circle(s, BODY_EDGE, c, 32, width=2)

        # d-pad (lower-centre left)
        dx, dy = CX - 85, CY + 12
        pygame.draw.circle(s, dark, (dx, dy), 42)
        arms = {
            'up': pygame.Rect(dx - 12, dy - 40, 24, 28),
            'down': pygame.Rect(dx - 12, dy + 12, 24, 28),
            'left': pygame.Rect(dx - 40, dy - 12, 28, 24),
            'right': pygame.Rect(dx + 12, dy - 12, 28, 24),
        }
        pygame.draw.rect(s, PART, pygame.Rect(dx - 12, dy - 12, 24, 24))
        for action, rect in arms.items():
            col, active = self.part_color(action, pulse)
            pygame.draw.rect(s, col, rect, border_radius=5)
            if active:
                self.ring_rect(rect, pulse, ring_col, 5)

        # face buttons (upper right)
        fx, fy = CX + 165, CY - 40
        faces = {
            'Y': (fx, fy - 30),
            'X': (fx - 30, fy),
            'B': (fx + 30, fy),
            'A': (fx, fy + 30),
        }
        for letter, c in faces.items():
            col, active = self.part_color('launch' if letter == 'A' else 'face_' + letter, pulse)
            pygame.draw.circle(s, col, c, 15)
            if active:
                self.ring_circle(c, 15, pulse, ring_col)
            self.text(letter, self.f_tiny, TEXT, c, 'center')

        # back / start
        for action, x, name in (('close', CX - 48, 'BACK'), ('sort', CX + 48, 'START')):
            c = (x, CY - 40)
            col, active = self.part_color(action, pulse)
            pygame.draw.circle(s, col, c, 10)
            if active:
                self.ring_circle(c, 10, pulse, ring_col)
            self.text(name, self.f_tiny, DIM, (x, CY - 54), 'midbottom')

    def draw_steps(self):
        top = 545
        cols = 3
        cw, ch = 300, 34
        x0 = (W - cols * cw - (cols - 1) * 10) // 2
        for i, (label, action, title, hint) in enumerate(TESTS):
            col_i, row_i = i % cols, i // cols
            r = pygame.Rect(x0 + col_i * (cw + 10), top + row_i * (ch + 8), cw, ch)
            current = (i == self.idx and self.state in ('release', 'prompt', 'flash'))
            pygame.draw.rect(self.screen, PANEL, r, border_radius=8)
            res = self.results.get(action)
            if current:
                pygame.draw.rect(self.screen, ACCENT if self.state != 'release' else AMBER, r, width=2, border_radius=8)
            dot = DIM
            if res == 'matched':
                dot = GREEN
            elif res in ('timeout', 'skipped', 'removed', 'exit'):
                dot = RED
            pygame.draw.circle(self.screen, dot, (r.x + 16, r.centery), 6)
            short = label.split(' / ')[0]
            self.text('%d. %s' % (i + 1, short), self.f_small, TEXT if (current or res) else DIM, (r.x + 32, r.centery), 'midleft')
            if res:
                self.text(self.detail.get(action, res), self.f_tiny, dot, (r.right - 12, r.centery), 'midright')

    def draw(self):
        now = time.monotonic()
        s = self.screen
        s.fill(BG)

        # header
        self.text('MGS Controller Mapper', self.f_med, DIM, (24, 18))
        if self.info:
            self.text(safe(self.info['name']), self.f_small, DIM, (W - 24, 22), 'topright')

        if self.state == 'find':
            self.text('Waiting for controller...', self.f_big, TEXT, (W // 2, 230), 'center')
            self.text('Plug in or pair a controller, then press any button.', self.f_med, DIM, (W // 2, 285), 'center')
            if self.message:
                self.text(self.message, self.f_small, AMBER, (W // 2, 330), 'center')
            self.text('ESC to quit', self.f_small, DIM, (W // 2, H - 30), 'center')
            return

        label, action, title, hint = TESTS[self.idx]

        # progress bar
        done_count = len([t for t in self.tests if t['result'] != 'exit'])
        bar = pygame.Rect(24, 56, W - 48, 8)
        pygame.draw.rect(s, PANEL, bar, border_radius=4)
        frac = done_count / float(len(TESTS))
        if frac > 0:
            pygame.draw.rect(s, GREEN, pygame.Rect(bar.x, bar.y, int(bar.w * frac), bar.h), border_radius=4)

        # banner
        if self.state == 'done':
            self.text('All done!', self.f_big, GREEN, (W // 2, 92), 'center')
            self.text('Mapping results saved.', self.f_med, DIM, (W // 2, 138), 'center')
        elif self.state == 'flash':
            self.text('Got it!  ' + self.detail.get(action, ''), self.f_big, GREEN, (W // 2, 92), 'center')
            self.text('Step %d of %d' % (self.idx + 1, len(TESTS)), self.f_med, DIM, (W // 2, 138), 'center')
        elif self.state == 'release':
            self.text('Release all controls...', self.f_big, AMBER, (W // 2, 92), 'center')
            self.text('Next up: ' + label, self.f_med, DIM, (W // 2, 138), 'center')
        else:
            self.text(title, self.f_big, TEXT, (W // 2, 92), 'center')
            self.text('Step %d of %d  -  %s' % (self.idx + 1, len(TESTS), hint), self.f_med, DIM, (W // 2, 138), 'center')

        self.draw_controller(now)

        # live input readout
        live = self.last_raw or '-'
        self.text('Live input: ' + live, self.f_small, DIM, (W // 2, 505), 'center')
        if self.state == 'prompt' and self.deadline:
            left = max(0, int(self.deadline - now))
            self.text('%ds left' % left, self.f_tiny, DIM, (W - 24, 58 + 14), 'topright')

        self.draw_steps()

        if self.state == 'done':
            if self.saved:
                self.text('Saved to: ' + LOG_DIR, self.f_small, DIM, (W // 2, H - 52), 'center')
            self.text('R = test again    ESC = close    (or unplug to test another controller)',
                      self.f_small, TEXT, (W // 2, H - 28), 'center')
        else:
            self.text('S = skip this step    ESC = quit    (stick movement is ignored)',
                      self.f_small, DIM, (W // 2, H - 28), 'center')

    def run(self):
        while self.running:
            self.update()
            if not self.running:
                break
            self.draw()
            pygame.display.flip()
            self.clock.tick(60)


def main():
    try:
        app = App()
    except Exception as e:
        print('Could not start the visual mapper:', type(e).__name__, e)
        return 1
    try:
        app.run()
        return 0
    except KeyboardInterrupt:
        return 0
    except Exception as e:
        print('\nMGS CONTROLLER MAPPER ERROR')
        print(type(e).__name__ + ':', e)
        return 1
    finally:
        try:
            pygame.quit()
        except Exception:
            pass


if __name__ == '__main__':
    code = main()
    if code:
        print('\nThe program stopped with an error code:', code)
        try:
            input('Press ENTER to close...')
        except Exception:
            pass
    sys.exit(code)
