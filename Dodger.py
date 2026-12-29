import math
import random
from pathlib import Path

import pygame

WIDTH, HEIGHT = 540, 720
FPS = 60
SHIP_Y = HEIGHT - 90
LIVES = 3
BULLET_SPEED = 12
FIRE_DELAY = 12  # frames between shots

# Notebooks have no __file__, so save in the current folder there.
FOLDER = Path(__file__).parent if "__file__" in globals() else Path.cwd()
BEST_FILE = FOLDER / "best_score.txt"


def next_difficulty(level, seconds_since_hit, was_hit):
    """Ease off after a crash. Push harder the longer you survive."""
    if was_hit:
        return max(1.0, level - 1.5)
    if seconds_since_hit > 0 and seconds_since_hit % 5 == 0:
        return min(10.0, level + 0.6)
    return level


def read_best():
    try:
        return int(BEST_FILE.read_text())
    except (OSError, ValueError):
        return 0


# ---------- artwork ----------
def make_background():
    """Deep space: a dark gradient, soft coloured clouds and faint stars."""
    surface = pygame.Surface((WIDTH, HEIGHT))
    for y in range(HEIGHT):
        t = y / HEIGHT
        pygame.draw.line(surface, (int(4 + 10 * t), int(5 + 6 * t), int(18 + 22 * t)),
                         (0, y), (WIDTH, y))
    for colour in ((70, 30, 110), (20, 70, 110), (90, 30, 70)):
        cx, cy = random.randint(60, WIDTH - 60), random.randint(60, HEIGHT - 60)
        for _ in range(70):
            radius = random.randint(30, 90)
            cloud = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(cloud, (*colour, 7), (radius, radius), radius)
            surface.blit(cloud, (cx + random.gauss(0, 70) - radius,
                                 cy + random.gauss(0, 50) - radius))
    for _ in range(220):
        shade = random.randint(60, 150)
        surface.set_at((random.randrange(WIDTH), random.randrange(HEIGHT)),
                       (shade, shade, shade + 30))
    return surface


def make_asteroid(radius):
    """A rocky, uneven shape lit from the top left, with craters."""
    size = radius * 2 + 4
    centre = size / 2
    outline = []
    for i in range(14):
        angle = i / 14 * math.tau
        r = radius * random.uniform(0.75, 1.0)
        outline.append((centre + r * math.cos(angle), centre + r * math.sin(angle)))

    shaded = pygame.Surface((size, size), pygame.SRCALPHA)
    base = random.choice([(125, 108, 92), (110, 104, 100), (132, 100, 80)])
    for step in range(10):  # brighter and smaller layers towards the light
        scale = 1 - step * 0.085
        light = 0.45 + step * 0.085
        shift = radius * step * 0.028
        points = [(centre + (x - centre) * scale - shift,
                   centre + (y - centre) * scale - shift) for x, y in outline]
        pygame.draw.polygon(shaded, [min(255, int(c * light * 1.15)) for c in base], points)

    for _ in range(max(3, radius // 5)):
        angle, distance = random.uniform(0, math.tau), random.uniform(0, radius * 0.6)
        x = centre + distance * math.cos(angle)
        y = centre + distance * math.sin(angle)
        r = random.uniform(radius * 0.08, radius * 0.2)
        pygame.draw.circle(shaded, [int(c * 0.5) for c in base], (x, y), r)
        pygame.draw.circle(shaded, [min(255, int(c * 1.2)) for c in base], (x + 1, y + 1), r, 1)

    for _ in range(radius * 4):  # grain
        x, y = random.randrange(size), random.randrange(size)
        colour = shaded.get_at((x, y))
        if colour.a:
            change = random.randint(-22, 22)
            shaded.set_at((x, y), [max(0, min(255, c + change)) for c in colour[:3]])
    return shaded


def make_ship():
    ship = pygame.Surface((64, 72), pygame.SRCALPHA)
    draw = pygame.draw.polygon
    draw(ship, (90, 104, 130), [(32, 18), (2, 58), (6, 64), (32, 52)])     # left wing
    draw(ship, (130, 146, 174), [(32, 18), (62, 58), (58, 64), (32, 52)])  # right wing
    draw(ship, (170, 184, 208), [(32, 2), (22, 30), (20, 62), (32, 66)])   # body, shade side
    draw(ship, (222, 231, 245), [(32, 2), (42, 30), (44, 62), (32, 66)])   # body, lit side
    pygame.draw.ellipse(ship, (30, 90, 160), (26, 20, 12, 22))             # cockpit
    pygame.draw.ellipse(ship, (140, 215, 255), (28, 23, 5, 10))
    for x in (4, 56):
        pygame.draw.rect(ship, (225, 70, 70), (x, 54, 4, 10))
    pygame.draw.rect(ship, (60, 66, 80), (24, 64, 16, 6))                  # engine
    return ship


def make_glow(radius, colour):
    glow = pygame.Surface((radius * 2, radius * 2))
    for r in range(radius, 0, -1):
        power = (1 - r / radius) ** 2
        pygame.draw.circle(glow, [int(c * power) for c in colour], (radius, radius), r)
    return glow


class Game:
    def __init__(self, screen):
        self.screen = screen
        self.background = make_background()
        self.ship = make_ship()
        self.engine_glow = make_glow(26, (255, 150, 60))
        self.spark_glow = make_glow(7, (255, 190, 90))
        self.font = pygame.font.SysFont("arial", 22, bold=True)
        self.big_font = pygame.font.SysFont("arial", 48, bold=True)
        self.stars = [[random.uniform(0, WIDTH), random.uniform(0, HEIGHT),
                       random.choice([1, 1, 1, 2, 2, 3])] for _ in range(90)]
        self.best = read_best()
        self.reset()
        self.state = "start"

    def reset(self):
        self.x, self.speed_x = WIDTH / 2, 0.0
        self.rocks = []
        self.bullets = []  # [x, y]
        self.cooldown = self.bonus = self.over_frames = 0
        self.particles = []  # [x, y, speed x, speed y, life]
        self.lives = LIVES
        self.frames = self.calm_frames = self.safe_frames = 0
        self.difficulty = 1.0
        self.shake = 0
        self.state = "playing"

    @property
    def score(self):
        return self.frames // 6 + self.bonus

    def handle_key(self, key):
        if key == pygame.K_SPACE and (self.state == "start" or
                                     (self.state == "over" and self.over_frames > FPS)):
            self.reset()
            self.cooldown = FIRE_DELAY
        elif key == pygame.K_p and self.state in ("playing", "paused"):
            self.state = "paused" if self.state == "playing" else "playing"

    def spawn_rock(self):
        radius = random.randint(16, 46)
        self.rocks.append({
            "x": random.uniform(radius, WIDTH - radius), "y": -radius, "r": radius,
            "vx": random.uniform(-0.7, 0.7),
            "hp": 1 if radius < 28 else 2 if radius < 38 else 3,
            "vy": 1.8 + self.difficulty * 0.5 + random.random() * 1.5,
            "angle": 0.0, "spin": random.uniform(-2, 2), "image": make_asteroid(radius)})

    def burst(self, x, y, count):
        for _ in range(count):
            angle, speed = random.uniform(0, math.tau), random.uniform(1, 7)
            self.particles.append([x, y, speed * math.cos(angle), speed * math.sin(angle),
                                   random.randint(20, 45)])

    def move_bullets(self):
        for bullet in self.bullets[:]:
            bullet[1] -= BULLET_SPEED
            if bullet[1] < -20:
                self.bullets.remove(bullet)
                continue
            for rock in self.rocks:
                if math.dist(bullet, (rock["x"], rock["y"])) < rock["r"] * 0.9:
                    self.bullets.remove(bullet)
                    self.hit_rock(rock)
                    break

    def hit_rock(self, rock):
        rock["hp"] -= 1
        if rock["hp"] > 0:
            self.burst(rock["x"], rock["y"], 8)
            return
        self.rocks.remove(rock)
        self.burst(rock["x"], rock["y"], rock["r"])
        self.bonus += rock["r"] // 2

    def update(self, left, right, fire=False):
        # Explosions keep moving after the game ends.
        for p in self.particles:
            p[0] += p[2]
            p[1] += p[3]
            p[4] -= 1
        self.particles = [p for p in self.particles if p[4] > 0]
        self.shake = max(0, self.shake - 1)
        if self.state == "over":
            self.over_frames += 1
        if self.state != "playing":
            return

        self.cooldown = max(0, self.cooldown - 1)
        if fire and not self.cooldown:
            self.bullets.append([self.x, SHIP_Y - 36])
            self.cooldown = FIRE_DELAY

        self.frames += 1
        self.calm_frames += 1
        self.safe_frames = max(0, self.safe_frames - 1)

        # Thrust and drift, so the ship has some weight.
        self.speed_x = (self.speed_x + (right - left) * 1.0) * 0.88
        self.x = max(32, min(WIDTH - 32, self.x + self.speed_x))

        if self.calm_frames % FPS == 0:
            self.difficulty = next_difficulty(self.difficulty, self.calm_frames // FPS, False)
        if random.random() < 0.014 + 0.006 * self.difficulty:
            self.spawn_rock()

        for rock in self.rocks:
            rock["x"] += rock["vx"]
            rock["y"] += rock["vy"]
            rock["angle"] += rock["spin"]
        self.rocks = [r for r in self.rocks if r["y"] - r["r"] < HEIGHT]
        self.move_bullets()

        if not self.safe_frames:
            for rock in self.rocks:
                if math.dist((rock["x"], rock["y"]), (self.x, SHIP_Y)) < rock["r"] * 0.85 + 18:
                    self.crash(rock)
                    break

    def crash(self, rock):
        self.rocks.remove(rock)
        self.burst(rock["x"], rock["y"], 70)
        self.lives -= 1
        self.calm_frames = 0
        self.safe_frames = 90
        self.shake = 20
        self.difficulty = next_difficulty(self.difficulty, 0, True)
        if self.lives == 0:
            self.state = "over"
            self.burst(self.x, SHIP_Y, 120)
            if self.score > self.best:
                self.best = self.score
                BEST_FILE.write_text(str(self.best))

    def write(self, words, x, y, font=None, colour=(235, 240, 255), anchor="center"):
        image = (font or self.font).render(words, True, colour)
        self.screen.blit(image, image.get_rect(**{anchor: (x, y)}))

    def draw(self):
        dx = random.randint(-self.shake, self.shake) // 2
        dy = random.randint(-self.shake, self.shake) // 2
        self.screen.blit(self.background, (dx, dy))

        for star in self.stars:  # nearer stars are bigger and faster
            if self.state != "paused":
                star[1] = (star[1] + star[2] * 0.9) % HEIGHT
            shade = 90 + star[2] * 55
            pygame.draw.line(self.screen, (shade, shade, 255),
                             (star[0], star[1]), (star[0], star[1] + star[2] * 2), 1)

        for x, y in self.bullets:
            self.screen.blit(self.spark_glow, (x - 7 + dx, y - 7 + dy), special_flags=pygame.BLEND_ADD)
            pygame.draw.line(self.screen, (150, 255, 220), (x + dx, y + dy), (x + dx, y + 12 + dy), 4)

        for rock in self.rocks:
            image = pygame.transform.rotate(rock["image"], rock["angle"])
            self.screen.blit(image, image.get_rect(center=(rock["x"] + dx, rock["y"] + dy)))

        if self.state != "over" and self.safe_frames % 10 < 5:
            x, flame = self.x + dx, random.randint(18, 34)
            self.screen.blit(self.engine_glow, (x - 26, SHIP_Y + 10 + dy),
                             special_flags=pygame.BLEND_ADD)
            pygame.draw.polygon(self.screen, (255, 140, 40),
                                [(x - 7, SHIP_Y + 32), (x + 7, SHIP_Y + 32), (x, SHIP_Y + 32 + flame)])
            pygame.draw.polygon(self.screen, (255, 240, 180),
                                [(x - 3, SHIP_Y + 32), (x + 3, SHIP_Y + 32), (x, SHIP_Y + 32 + flame / 2)])
            tilted = pygame.transform.rotate(self.ship, -self.speed_x * 1.6)
            self.screen.blit(tilted, tilted.get_rect(center=(x, SHIP_Y + dy)))

        for x, y, *_ in self.particles:
            self.screen.blit(self.spark_glow, (x - 7, y - 7), special_flags=pygame.BLEND_ADD)

        self.write(f"Score {self.score}   Best {max(self.best, self.score)}", 14, 12,
                   anchor="topleft")
        self.write(f"Difficulty {self.difficulty:.1f}", 14, 40, colour=(255, 209, 102),
                   anchor="topleft")
        for i in range(self.lives):
            icon = pygame.transform.smoothscale(self.ship, (24, 27))
            self.screen.blit(icon, (WIDTH - 36 - i * 30, 12))

        middle = HEIGHT // 2
        if self.state == "start":
            self.write("SPACE DODGER", WIDTH // 2, middle - 90, self.big_font)
            self.write("Left / Right to fly    Space to shoot    P to pause", WIDTH // 2, middle - 20)
            self.write("Press SPACE to start", WIDTH // 2, middle + 30, colour=(255, 209, 102))
        elif self.state == "paused":
            self.write("PAUSED", WIDTH // 2, middle, self.big_font)
        elif self.state == "over":
            self.write("GAME OVER", WIDTH // 2, middle - 60, self.big_font, (255, 110, 110))
            self.write(f"Score {self.score}", WIDTH // 2, middle)
            self.write("Press SPACE to play again", WIDTH // 2, middle + 45)


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Space Dodger")
    clock = pygame.time.Clock()
    game = Game(screen)
    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                game.handle_key(event.key)
        keys = pygame.key.get_pressed()
        game.update(keys[pygame.K_LEFT], keys[pygame.K_RIGHT], keys[pygame.K_SPACE])
        game.draw()
        pygame.display.flip()
        clock.tick(FPS)
    pygame.quit()


if __name__ == "__main__":
    main()
