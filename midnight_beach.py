"""
midnight_beach.py — شاطئ بمنتصف الليل مرسوم بحروف ASCII
بدر مكتمل · انعكاسه على البحر · موج يتحرك بلطف
Python + NumPy + Pygame

التشغيل:
    pip install pygame numpy
    python midnight_beach.py

التحكم:
    SPACE  إيقاف / تشغيل
    S      حفظ صورة من الشاشة
    ESC    خروج
"""
import math
import time
import numpy as np
import pygame

# ============================================================
#  الإعدادات — عدّلي هنا براحتك
# ============================================================
WIDTH, HEIGHT = 1280, 720
FONT_SIZE = 14
FPS = 30
SIGNATURE = "@shahad.ascii"

HORIZON = 0.46              # خط الأفق
SHORE = 0.76                # مكان خط الشاطئ (حد الماء مع الرمل)
CAM_H = 0.10                # ارتفاع الكاميرا عن سطح البحر
MOON_POS = (0.50, 0.19)     # مكان البدر
MOON_R = 0.075              # حجم البدر
WAVE_SPEED = 1.0            # سرعة الموج
WAVE_HEIGHT = 1.0           # قوة الموج
TIDE = 0.025                # قد إيش الموج يطلع وينزل على الرمل
TIDE_SPEED = 0.55           # سرعة المد والجزر الخفيف
GLITTER = 1.0               # لمعان انعكاس القمر
FOG_DIST = 14.0
BG_DIM = 0.32               # قوة اللون تحت الحروف
EXPOSURE = 1.15             # سطوع المشهد كله
GLYPH_GAIN = 1.4            # سطوع الحروف نفسها
SEED = 11

# حروف كل منطقة (من الأغمق للأسطع)
SKY_RAMP = " .,:'*+%#@"
SEA_RAMP = " .-~=+*#@"      # خطوط أفقية = إحساس الماء
SAND_RAMP = " .,:;'\"*+"

# الألوان (r, g, b) من 0 إلى 1
SKY_TOP = np.array([0.01, 0.02, 0.08], np.float32)
SKY_HOR = np.array([0.10, 0.18, 0.42], np.float32)
MOON = np.array([1.00, 1.00, 1.00], np.float32)       # أبيض صافي
MOON_GLOW = np.array([0.70, 0.78, 1.00], np.float32)
CLOUD = np.array([0.45, 0.50, 0.75], np.float32)
SEA_DEEP = np.array([0.02, 0.06, 0.16], np.float32)
SEA_LIT = np.array([0.24, 0.42, 0.78], np.float32)
REFLECT = np.array([1.00, 0.99, 0.95], np.float32)
FOAM = np.array([0.85, 0.92, 1.00], np.float32)
SAND = np.array([0.62, 0.55, 0.42], np.float32)
WET_SAND = np.array([0.22, 0.22, 0.26], np.float32)

CHARS = "".join(dict.fromkeys(SKY_RAMP + SEA_RAMP + SAND_RAMP))


# ============================================================
#  Noise
# ============================================================
def hash2(i, j):
    h = np.sin(i * 127.1 + j * 311.7) * 43758.5453
    return h - np.floor(h)


def vnoise(x, y):
    xi, yi = np.floor(x), np.floor(y)
    xf, yf = x - xi, y - yi
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
    a, b = hash2(xi, yi), hash2(xi + 1, yi)
    c, d = hash2(xi, yi + 1), hash2(xi + 1, yi + 1)
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v


def fbm(x, y, octaves=4):
    s, amp, f = 0.0, 0.5, 1.0
    for _ in range(octaves):
        s = s + amp * vnoise(x * f, y * f)
        f *= 2.03
        amp *= 0.5
    return s / (1 - 0.5 ** octaves)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


# ============================================================
#  المشهد
# ============================================================
class Beach:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("midnight beach · ASCII")
        mono = "consolas,menlo,dejavusansmono,couriernew,monospace"
        self.font = pygame.font.SysFont(mono, FONT_SIZE)
        self.hud = pygame.font.SysFont(mono, 13)
        self.cw, self.ch = self.font.size("M")
        self.C, self.R = WIDTH // self.cw, HEIGHT // self.ch
        self.screen = pygame.display.set_mode((self.C * self.cw, self.R * self.ch))
        self.clock = pygame.time.Clock()
        self.aspect = (self.C * self.cw) / (self.R * self.ch)
        self.build_glyphs()
        self.build_static()

    def build_glyphs(self):
        G = np.zeros((len(CHARS), self.ch, self.cw), np.float32)
        for k, c in enumerate(CHARS):
            surf = self.font.render(c, True, (255, 255, 255), (0, 0, 0))
            a = pygame.surfarray.array3d(surf)[:, :, 0].T.astype(np.float32) / 255
            h, w = min(a.shape[0], self.ch), min(a.shape[1], self.cw)
            G[k, :h, :w] = a[:h, :w]
        self.G = G
        self.ramps = {n: np.array([CHARS.index(c) for c in r])
                      for n, r in (("sky", SKY_RAMP), ("sea", SEA_RAMP), ("sand", SAND_RAMP))}
        self.ci = {c: CHARS.index(c) for c in CHARS}

    def build_static(self):
        R, C = self.R, self.C
        rng = np.random.default_rng(SEED)
        self.X = ((np.arange(C) + 0.5) / C)[None, :].repeat(R, 0)
        self.Y = ((np.arange(R) + 0.5) / R)[:, None].repeat(C, 1)
        X, Y = self.X, self.Y
        self.sky = Y <= HORIZON
        dy = np.maximum(Y - HORIZON, 1e-3)
        self.z = CAM_H / dy                              # عمق البحر (بعيد عند الأفق)
        self.gx = (X - 0.5) * self.aspect * self.z
        self.fog = np.exp(-self.z / FOG_DIST)
        # شكل خط الشاطئ (ثابت) — الموج يتحرك فوقه
        self.shore = SHORE + 0.014 * np.sin(X * 7 + 0.5) + 0.008 * np.sin(X * 17 + 2)
        self.stars = (rng.random((R, C)) < 0.014) & self.sky
        self.star_ph = rng.uniform(0, math.tau, (R, C))
        self.dither = (hash2(X * 917.0, Y * 613.0) - 0.5) * 0.14
        self.grain = fbm(X * 90, Y * 45, 2)              # حبيبات الرمل
        mx, my = MOON_POS
        self.moon_d = np.hypot((X - mx) * self.aspect, Y - my)
        # البدر بدقة البكسل: دائرة ناعمة بيضاء + هالة
        Hp, Wp = R * self.ch, C * self.cw
        px = ((np.arange(Wp) + 0.5) / Wp)[None, :]
        py = ((np.arange(Hp) + 0.5) / Hp)[:, None]
        d = np.hypot((px - mx) * self.aspect, py - my)
        disc = np.clip((MOON_R - d) / 0.0018, 0, 1)
        tex = 0.95 + 0.05 * fbm(px * 40 + py * 0, py * 40, 3)       # بقع خفيفة جداً
        halo = np.exp(-np.maximum(d - MOON_R, 0) * 55) * 0.55
        self.moon_a = disc[..., None].astype(np.float32)
        self.moon_px = (MOON * (disc * tex)[..., None] + MOON_GLOW * (halo * (1 - disc))[..., None]).astype(np.float32)

    # ---------- السماء ----------
    def render_sky(self, t):
        X, Y = self.X, self.Y
        k = np.clip(Y / HORIZON, 0, 1)[..., None]
        col = mix(SKY_TOP, SKY_HOR, k ** 1.4)
        d = self.moon_d
        disc = np.clip((MOON_R - d) / 0.004, 0, 1)
        self.moon_disc = disc
        glow = np.exp(-d * 6) * 0.55 + np.exp(-d * 16) * 0.6
        c = fbm(X * 2.2 + t * 0.008, Y * 10 + 3.0, 4)      # غيوم رفيعة ممدودة
        cm = smoothstep(0.58, 0.80, c) * (Y < HORIZON - 0.04)
        col = col + MOON_GLOW * glow[..., None] * 0.5
        col = mix(col, CLOUD * (0.35 + 1.2 * glow)[..., None], (cm * 0.7)[..., None])
        self.twinkle = self.stars * (0.45 + 0.55 * np.sin(t * 2.5 + self.star_ph)) * (1 - cm) * (glow < 0.3)
        return col

    # ---------- البحر ----------
    def waves(self, gx, gz, t):
        s = t * WAVE_SPEED
        h = (0.50 * np.sin(gz * 1.7 + s * 1.1 + gx * 0.35)
             + 0.30 * np.sin(gz * 3.3 + s * 1.7 - gx * 0.8)
             + 0.20 * np.sin(gz * 5.9 + s * 2.4 + gx * 1.4)
             + 0.45 * (fbm(gx * 0.9 + s * 0.05, gz * 0.9 + s * 0.25, 2) - 0.5))
        return h * WAVE_HEIGHT

    def render_sea(self, t):
        X, z, gx, fog = self.X, self.z, self.gx, self.fog
        h = self.waves(gx, z, t)
        slope = self.waves(gx, z + 0.06, t) - h            # ميل الموجة
        amp = fog ** 0.7                                   # الموج يهدأ بالبعيد
        tone = 0.45 + 0.35 * h * amp + 0.9 * np.clip(slope, 0, None) * amp
        col = mix(SEA_DEEP, SEA_LIT, np.clip(tone, 0, 1.2)[..., None] * 0.8)
        # انعكاس السماء قرب الأفق
        col = mix(SKY_HOR * 1.1, col, (fog ** 0.5)[..., None])
        # طريق القمر على الماء: يتسع كل ما قرب منك
        dx = (X - MOON_POS[0]) * self.aspect
        width = 0.03 + 0.045 / np.sqrt(z)
        path = np.exp(-(dx / width) ** 2)
        sp = (np.sin(z * 9 + t * 2.6 + gx * 4) * np.sin(z * 14 - t * 1.9 - gx * 3)) * 0.5 + 0.5
        sparkle = smoothstep(0.35, 0.95, sp + 0.35 * slope + 0.15 * h)
        refl = path * (0.18 + 1.3 * sparkle) * GLITTER
        col = col + REFLECT * refl[..., None] * (0.6 + 0.4 * fog[..., None])
        # لمعة خفيفة عند الأفق تحت القمر مباشرة
        col = col + REFLECT * (np.exp(-(dx / 0.05) ** 2) * np.exp(-(self.Y - HORIZON) * 60) * 0.6)[..., None]
        return col

    # ---------- الرمل والموج على الشاطئ ----------
    def render_shore(self, t, sea, sand_mask):
        X, Y = self.X, self.Y
        wash = TIDE * math.sin(t * TIDE_SPEED)             # الماء يطلع وينزل
        edge = self.shore + wash + 0.006 * np.sin(X * 23 + t * 0.9)
        water = Y < edge
        # الرمل
        moonlit = 0.55 + 0.5 * np.exp(-np.abs(X - MOON_POS[0]) * 2.5)
        ripples = 0.85 + 0.15 * np.sin(Y * 180 + np.sin(X * 9) * 3)
        sand = SAND * (moonlit * (0.6 + 0.5 * self.grain) * ripples)[..., None]
        # الرمل المبلول (أغمق ويعكس القمر شوي)
        wet = smoothstep(edge + 0.07, edge, Y) * (~water)
        dx = (X - MOON_POS[0]) * self.aspect
        wet_refl = np.exp(-(dx / 0.16) ** 2) * 0.35
        sand = mix(sand, WET_SAND + REFLECT * wet_refl[..., None], (wet * 0.8)[..., None])
        col = np.where(water[..., None], sea, sand)
        # زبد الموج على الحافة
        foam_n = 0.45 + 0.55 * fbm(X * 35 + t * 0.2, Y * 8 + t * 0.4, 2)
        foam = np.exp(-((Y - edge) / 0.010) ** 2) * foam_n
        # موجة صغيرة جاية للشاطئ وتنكسر
        p = (t * 0.09 * WAVE_SPEED) % 1.0
        roll_y = edge - 0.11 * (1 - p)
        roll = np.exp(-((Y - roll_y) / 0.006) ** 2) * math.sin(math.pi * p) * foam_n * 0.8
        foam = np.clip(foam + roll * water, 0, 1)
        col = mix(col, FOAM, foam[..., None] * 0.9)
        self.is_sand = (~water) & sand_mask
        self.is_sea = water | (~sand_mask)
        return col

    def render(self, t):
        R, C = self.R, self.C
        sky = self.render_sky(t)
        sea = self.render_sea(t)
        below = ~self.sky
        lower = self.render_shore(t, sea, below)
        col = (np.where(self.sky[..., None], sky, lower) * EXPOSURE).astype(np.float32)

        # اختيار الحرف حسب السطوع، بحروف مختلفة لكل منطقة
        lum = col @ np.array([0.3, 0.59, 0.11], np.float32)
        lv = np.clip(lum ** 0.55 + self.dither, 0, 0.999)
        idx = np.empty((R, C), np.int32)
        for name, mask in (("sky", self.sky), ("sea", below & self.is_sea), ("sand", self.is_sand)):
            r = self.ramps[name]
            idx[mask] = r[(lv[mask] * len(r)).astype(np.int32)]

        glyph = col.copy()
        # مكان البدر نخليه فاضي — البدر نفسه يترسم بالبكسل فوق (أنعم وأصفى)
        moon = self.moon_disc > 0
        idx[moon] = self.ci[" "]
        stars = self.twinkle > 0.15
        idx[stars] = np.where(self.twinkle[stars] > 0.7, self.ci["+"], self.ci["."])
        glyph[stars] = np.array([0.9, 0.93, 1.0], np.float32) * self.twinkle[stars][:, None]
        self.compose(glyph, col, idx)

    def compose(self, glyph, bg, idx):
        R, C, ch, cw = self.R, self.C, self.ch, self.cw
        g = self.G[idx]
        img = g[..., None] * glyph[:, :, None, None, :] * GLYPH_GAIN + bg[:, :, None, None, :] * BG_DIM
        img = img.transpose(0, 2, 1, 3, 4).reshape(R * ch, C * cw, 3)
        img = img * (1 - self.moon_a) + self.moon_px
        arr = np.clip(img * 255, 0, 255).astype(np.uint8)
        pygame.surfarray.blit_array(self.screen, arr.transpose(1, 0, 2))

    def draw_hud(self, fps, t):
        tide = "rising" if math.cos(t * TIDE_SPEED) > 0 else "falling"
        lines = [SIGNATURE,
                 f"moon 100% · full     tide {tide}     waves calm",
                 f"letters {self.R * self.C:,}"]
        y = self.screen.get_height() - 22 * len(lines) - 10
        for i, s in enumerate(lines):
            surf = self.hud.render(s, True, (170, 190, 230) if i else (230, 235, 255))
            self.screen.blit(surf, (16, y + i * 22))
        s = self.hud.render(f"● running · {fps:.0f} fps", True, (230, 200, 120))
        self.screen.blit(s, (self.screen.get_width() - s.get_width() - 16, 12))

    def run(self):
        t, paused, running = 0.0, False, True
        while running:
            dt = self.clock.tick(FPS) / 1000
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    running = False
                elif e.type == pygame.KEYDOWN:
                    if e.key == pygame.K_ESCAPE:
                        running = False
                    elif e.key == pygame.K_SPACE:
                        paused = not paused
                    elif e.key == pygame.K_s:
                        pygame.image.save(self.screen, f"beach_{int(time.time())}.png")
            if not paused:
                t += dt
            self.render(t)
            self.draw_hud(self.clock.get_fps(), t)
            pygame.display.flip()
        pygame.quit()


if __name__ == "__main__":
    Beach().run()
