"""
daisy_field.py — حقل أقحوان ليلي مرسوم بحروف ASCII
Python + NumPy + Pygame

التشغيل:
    pip install pygame numpy
    python daisy_field.py

التحكم:
    SPACE  إيقاف / تشغيل
    S      حفظ صورة من الشاشة
    R      حقل جديد (توزيع زهور مختلف)
    ESC    خروج
"""
import math
import time
import numpy as np
import pygame

# ============================================================
#  الإعدادات — عدّلي هنا براحتك
# ============================================================
WIDTH, HEIGHT = 1280, 720   # حجم النافذة
FONT_SIZE = 14              # حجم الحرف (أصغر = تفاصيل أكثر وأبطأ)
FPS = 30
SIGNATURE = "@shahad.ascii" # توقيعك أسفل الشاشة

RAMP = " .,:;'\"*+%#@"     # الحروف من الأغمق للأسطع
HORIZON = 0.55              # مكان الأفق (0 فوق، 1 تحت)
CAM_H = 0.12                # ارتفاع الكاميرا عن الأرض
MOON_POS = (0.66, 0.17)     # مكان القمر (x, y)
MOON_R = 0.045              # نصف قطر القمر

N_DAISIES = 450             # عدد الزهور
DAISY_SIZE = 0.04           # حجم الزهرة
N_FIREFLIES = 18            # عدد اليراعات
DRIFT = 0.25                # سرعة التقدم للأمام (0 = ثابت)
WIND = 1.0                  # قوة الرياح
FOG_DIST = 9.0              # كل ما قل، زاد الضباب
BG_DIM = 0.28               # قوة اللون تحت الحروف (0 = حروف بس)
SEED = 7

# الألوان (r, g, b) من 0 إلى 1
SKY_TOP = np.array([0.02, 0.04, 0.16], np.float32)
SKY_HOR = np.array([0.16, 0.27, 0.60], np.float32)
MOON = np.array([1.00, 0.98, 0.92], np.float32)
MOON_GLOW = np.array([0.55, 0.65, 1.00], np.float32)
CLOUD = np.array([0.55, 0.62, 0.90], np.float32)
TREE = np.array([0.02, 0.06, 0.06], np.float32)
GRASS = np.array([0.14, 0.55, 0.28], np.float32)
HAZE = np.array([0.16, 0.26, 0.50], np.float32)
PETAL = np.array([0.95, 0.96, 1.00], np.float32)
CENTER = np.array([1.00, 0.80, 0.25], np.float32)
STEM = np.array([0.20, 0.55, 0.28], np.float32)
FIRE = np.array([0.85, 1.00, 0.45], np.float32)

EXTRA = "o|/\\O+-"            # حروف إضافية للزهور واليراعات
CHARS = "".join(dict.fromkeys(RAMP + EXTRA + "*"))


# ============================================================
#  Noise (ضوضاء ناعمة) — أساس الغيوم والعشب والرياح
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
class Field:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("liminal field · ASCII")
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
        self.reseed(SEED)

    # كل حرف يتحول لمصفوفة (قناع) نضربها في اللون — هذا سر السرعة
    def build_glyphs(self):
        G = np.zeros((len(CHARS), self.ch, self.cw), np.float32)
        for k, c in enumerate(CHARS):
            surf = self.font.render(c, True, (255, 255, 255), (0, 0, 0))
            a = pygame.surfarray.array3d(surf)[:, :, 0].T.astype(np.float32) / 255
            h, w = min(a.shape[0], self.ch), min(a.shape[1], self.cw)
            G[k, :h, :w] = a[:h, :w]
        self.G = G
        self.ramp_idx = np.array([CHARS.index(c) for c in RAMP])
        self.ci = {c: CHARS.index(c) for c in CHARS}

    # أشياء ما تتغير مع الوقت: الإحداثيات، خط الأشجار، النجوم
    def build_static(self):
        R, C = self.R, self.C
        self.X = ((np.arange(C) + 0.5) / C)[None, :].repeat(R, 0)
        self.Y = ((np.arange(R) + 0.5) / R)[:, None].repeat(C, 1)
        X, Y = self.X, self.Y
        x1 = X[0]
        top = HORIZON - (0.015 + 0.03 * fbm(x1 * 8, 3.3, 3) + 0.022 * vnoise(x1 * 90, 1.7) ** 2)
        self.trees = (Y > top[None, :]) & (Y <= HORIZON)
        self.sky = Y <= HORIZON
        self.ground = Y > HORIZON
        dy = np.maximum(Y - HORIZON, 1e-3)
        self.z = CAM_H / dy                         # العمق: كل ما قربنا للأفق يبعد
        self.gx = (X - 0.5) * self.aspect * self.z  # إحداثي الأرض الأفقي
        self.dither = (hash2(X * 917.0, Y * 613.0) - 0.5) * 0.16

    def reseed(self, seed):
        rng = np.random.default_rng(seed)
        self.rng = rng
        z = rng.uniform(0.35, 25, N_DAISIES)
        self.dz = z
        self.dx = rng.uniform(-1, 1, N_DAISIES) * 0.6 * self.aspect * z
        self.dph = rng.uniform(0, math.tau, N_DAISIES)
        self.stars = (rng.random((self.R, self.C)) < 0.012) & self.sky
        self.star_ph = rng.uniform(0, math.tau, (self.R, self.C))
        self.ff = rng.uniform(0, 1, (N_FIREFLIES, 5))
        self.ff[:, 0] = (self.ff[:, 0] - 0.5) * 1.2   # x
        self.ff[:, 1] = 0.5 + self.ff[:, 1] * 3       # z
        self.ff[:, 3] *= math.tau                     # phase
        self.ff[:, 4] = 1.5 + self.ff[:, 4] * 2.5     # سرعة الوميض

    # ---------- رسم الطبقات ----------
    def render_sky(self, t):
        X, Y = self.X, self.Y
        k = np.clip(Y / HORIZON, 0, 1)[..., None]
        col = mix(SKY_TOP, SKY_HOR, k ** 1.6)
        mx, my = MOON_POS
        d = np.hypot((X - mx) * self.aspect, Y - my)
        disc = np.clip((MOON_R - d) / 0.006, 0, 1)
        glow = np.exp(-d * 9) * 0.55 + np.exp(-d * 30) * 0.4
        c = fbm(X * 3 + t * 0.012, Y * 7 + 2.0, 5)
        cm = smoothstep(0.45, 0.72, c) * (Y < HORIZON - 0.06)
        col = col + MOON_GLOW * glow[..., None] * 0.6
        cloud = CLOUD * (0.55 + 1.3 * glow)[..., None]
        col = mix(col, cloud, (cm * 0.85)[..., None])
        col = mix(col, MOON, (disc * (1 - cm * 0.6))[..., None])
        self.twinkle = self.stars * (0.45 + 0.55 * np.sin(t * 3 + self.star_ph)) * (1 - cm) * (glow < 0.35)
        sky_tex = 0.85 + 0.3 * fbm(X * 14, Y * 30 + t * 0.05, 2)
        return col * sky_tex[..., None]

    def render_ground(self, t):
        z, gx = self.z, self.gx
        gz = z + t * DRIFT
        mottle = fbm(gx * 1.3, gz * 1.3, 3)
        gust = fbm(gx * 0.35 - t * 0.5 * WIND, gz * 0.35 - t * 0.25 * WIND, 2) ** 2
        tone = (0.25 + 1.1 * mottle) * (0.65 + 1.1 * gust)
        moonlit = 0.6 + 0.5 * np.exp(-np.abs(self.X - MOON_POS[0]) * 3)
        grass = GRASS * (tone * moonlit)[..., None]
        fog = np.exp(-z / FOG_DIST)[..., None]
        col = mix(HAZE, grass, fog)
        mist = np.exp(-(self.Y - HORIZON) * 22)[..., None] * 0.35
        return col + HAZE * mist

    def render(self, t):
        R, C = self.R, self.C
        col = np.where(self.sky[..., None], self.render_sky(t), self.render_ground(t))
        tv = 0.8 + 0.4 * vnoise(self.X * 60, self.Y * 20)
        col = np.where(self.trees[..., None], TREE * tv[..., None], col).astype(np.float32)

        ov_idx = np.full((R, C), -1, np.int32)
        ov_col = np.zeros((R, C, 3), np.float32)
        stars = self.twinkle > 0.15
        ov_idx[stars] = np.where(self.twinkle[stars] > 0.7, self.ci["+"] if "+" in self.ci else self.ci["*"], self.ci["."])
        ov_col[stars] = (np.array([0.9, 0.93, 1.0], np.float32) * self.twinkle[stars][:, None])
        self.draw_daisies(t, ov_idx, ov_col)
        self.draw_fireflies(t, col, ov_idx, ov_col)

        # اختيار الحرف حسب سطوع اللون
        lum = col @ np.array([0.3, 0.59, 0.11], np.float32)
        lv = np.clip(lum ** 0.6 + self.dither, 0, 0.999)
        idx = self.ramp_idx[(lv * len(RAMP)).astype(np.int32)]
        m = ov_idx >= 0
        idx[m] = ov_idx[m]
        glyph = col.copy()
        glyph[m] = ov_col[m]
        self.compose(glyph, col, idx)

    # يكتب حرف في خانة معينة
    def put(self, ov_idx, ov_col, r, c, ch, color):
        r, c = int(round(r)), int(round(c))
        if 0 <= r < self.R and 0 <= c < self.C:
            ov_idx[r, c] = self.ci[ch]
            ov_col[r, c] = color

    def draw_daisies(self, t, ov_idx, ov_col):
        R, C = self.R, self.C
        ratio = self.ch / self.cw
        dirs = ["-", "\\", "|", "/"]
        for k in np.argsort(-self.dz):              # البعيد أول، القريب فوقه
            z = self.dz[k]
            x = self.dx[k] + math.sin(t * 1.6 + self.dph[k] + self.dx[k] * 0.7) * 0.03 * WIND
            sy = HORIZON + CAM_H / z
            if sy > 1.05:
                continue
            cy, cx = sy * R, (0.5 + x / (z * self.aspect)) * C
            rr = DAISY_SIZE / z * R                 # نصف القطر بالصفوف
            fog = math.exp(-z / FOG_DIST)
            petal, center = mix(HAZE, PETAL, fog), mix(HAZE, CENTER, fog)
            if rr < 0.55:
                self.put(ov_idx, ov_col, cy, cx, "." if rr < 0.3 else "*", petal * 0.85)
                continue
            if rr < 1.4:
                for dr, dc in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                    self.put(ov_idx, ov_col, cy + dr * 0.6, cx + dc * ratio * 0.8, "*", petal)
                self.put(ov_idx, ov_col, cy, cx, "o", center)
                continue
            # زهرة قريبة: ساق + بتلات بالاتجاه + قلب أصفر
            for s in np.arange(rr * 0.6, rr * 2.0, 1.0):
                self.put(ov_idx, ov_col, cy + s, cx, "|", STEM * fog)
            n = max(10, int(rr * 6))
            for a in np.linspace(0, math.tau, n, endpoint=False):
                ch = dirs[int((a % math.pi) / math.pi * 4 + 0.5) % 4]
                for s in np.arange(rr * 0.35, rr, 0.5):
                    shade = 1.0 - 0.25 * (s / rr)
                    self.put(ov_idx, ov_col, cy + math.sin(a) * s * 0.6,
                             cx + math.cos(a) * s * ratio, ch, petal * shade)
            cr = rr * 0.3
            for dr in np.arange(-cr * 0.6, cr * 0.6 + 0.01, 1.0):
                for dc in np.arange(-cr * ratio, cr * ratio + 0.01, 1.0):
                    self.put(ov_idx, ov_col, cy + dr, cx + dc, "@", center)

    def draw_fireflies(self, t, col, ov_idx, ov_col):
        R, C = self.R, self.C
        n_on = 0
        for x0, z, _, ph, f in self.ff:
            x = x0 + math.sin(t * 0.4 + ph) * 0.15
            z2 = z + math.sin(t * 0.3 + ph * 2) * 0.2
            h = 0.035 + 0.02 * math.sin(t * 0.9 + ph * 2)
            sy = HORIZON + (CAM_H - h) / z2
            sx = 0.5 + x / (z2 * self.aspect)
            b = max(0.0, math.sin(t * f + ph)) ** 3
            if b < 0.05:
                continue
            n_on += 1
            r, c = int(sy * R), int(sx * C)
            col[max(r - 1, 0):r + 2, max(c - 2, 0):c + 3] += FIRE * 0.18 * b
            self.put(ov_idx, ov_col, r, c, "*", FIRE * (0.4 + 0.8 * b))
        self.fireflies_on = n_on

    # تحويل (حرف + لون) لكل خانة إلى صورة كاملة بعملية NumPy وحدة
    def compose(self, glyph, bg, idx):
        R, C, ch, cw = self.R, self.C, self.ch, self.cw
        g = self.G[idx]                                    # (R, C, ch, cw)
        img = g[..., None] * glyph[:, :, None, None, :] * 1.25 + bg[:, :, None, None, :] * BG_DIM
        img = img.transpose(0, 2, 1, 3, 4).reshape(R * ch, C * cw, 3)
        arr = np.clip(img * 255, 0, 255).astype(np.uint8)
        pygame.surfarray.blit_array(self.screen, arr.transpose(1, 0, 2))

    def draw_hud(self, fps):
        lines = [SIGNATURE,
                 f"daisies {N_DAISIES}     moon 100%     fireflies {self.fireflies_on}",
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
                        pygame.image.save(self.screen, f"field_{int(time.time())}.png")
                    elif e.key == pygame.K_r:
                        self.reseed(int(time.time()))
            if not paused:
                t += dt
                self.dz -= DRIFT * dt                      # الزهور تقرب منك
                gone = self.dz < 0.3
                if gone.any():                             # اللي عدّت ترجع للبعيد
                    n = gone.sum()
                    self.dz[gone] = self.rng.uniform(20, 25, n)
                    self.dx[gone] = self.rng.uniform(-1, 1, n) * 0.6 * self.aspect * self.dz[gone]
            self.render(t)
            self.draw_hud(self.clock.get_fps())
            pygame.display.flip()
        pygame.quit()


if __name__ == "__main__":
    Field().run()
