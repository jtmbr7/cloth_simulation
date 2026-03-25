import math
import random
import sys
import pygame


WIDTH = 600
HEIGHT = 600
FPS = 60

GRAVITY = 0.05
dt = 0.5
SUBSTEPS = 3

SCALE = 2
VIEW_X = WIDTH // 2
VIEW_Y = HEIGHT // 2

DATA_MODE = False
SEED = 0

WIND_ENABLED = True
WIND_STRENGTH = 0.1
WIND_SHIFT = 0.01

DRAW_FABRIC = False
DRAW_SPRINGS = True


def project3(x, y, z):
    sx = VIEW_X + x * SCALE
    sy = VIEW_Y + y * SCALE
    return sx, sy


def compute_wind(t):
    if not WIND_ENABLED:
        return 0.0, 0.0, 0.0
    
    t = t * WIND_SHIFT

    wx = WIND_STRENGTH * (
        1.2 * math.sin(0.45 * t) +
        0.6 * math.sin(0.11 * t + 1.1)
    )
    wy = WIND_STRENGTH * (
        0.25 * math.sin(0.37 * t + 0.8)
    )
    wz = WIND_STRENGTH * (
        1.0 * math.cos(0.31 * t + 0.4) +
        0.5 * math.sin(0.07 * t + 2.0)
    )
    return wx, wy, wz


class Spring:
    def __init__(self, p1, p2, rest_length, force, lock, broken, spring_type=0):
        self.p1 = p1
        self.p2 = p2
        self.l = rest_length
        self.force = force
        self.damper_force = 0.25
        self.lock = lock
        self.broken = broken
        self.spring_type = spring_type

    def tick(self):
        dx = self.p2.x - self.p1.x
        dy = self.p2.y - self.p1.y
        dz = self.p2.z - self.p1.z

        d = math.sqrt(dx * dx + dy * dy + dz * dz)
        if d == 0:
            return

        if ((self.lock == -1 and d < self.l) or
            (self.lock == 1 and d > self.l) or
                self.lock == 0):
            nx = dx / d
            ny = dy / d
            nz = dz / d

            fx = self.force * nx * (d - self.l) + self.damper_force * (self.p2.fx - self.p1.fx)
            fy = self.force * ny * (d - self.l) + self.damper_force * (self.p2.fy - self.p1.fy)
            fz = self.force * nz * (d - self.l) + self.damper_force * (self.p2.fz - self.p1.fz)

            self.p1.acx += fx
            self.p1.acy += fy
            self.p1.acz += fz

            self.p2.acx -= fx
            self.p2.acy -= fy
            self.p2.acz -= fz


class Point:
    def __init__(self, x, y, z=0.0):
        self.x = x
        self.y = y
        self.z = z

        self.fx = 0.0
        self.fy = 0.0
        self.fz = 0.0

        self.acx = 0.0
        self.acy = 0.0
        self.acz = 0.0

        self.broken = {}

    def tick(self):
        margin = 40

        min_x = -(VIEW_X - margin) / SCALE
        max_x = (VIEW_X - margin) / SCALE
        min_y = -(VIEW_Y - margin) / SCALE
        max_y = (VIEW_Y - margin) / SCALE

        if self.y >= max_y:
            self.fy = 0.0
            self.y = max_y
        elif self.y < min_y:
            self.y = min_y
            self.fy = 0.0

        if self.x < min_x:
            self.fx = 0.0
            self.x = min_x
        elif self.x > max_x:
            self.x = max_x
            self.fx = 0.0

        if self.z < -260:
            self.z = -260
            self.fz = 0.0
        elif self.z > 260:
            self.z = 260
            self.fz = 0.0

        self.fx += self.acx * dt
        self.fy += (self.acy + GRAVITY) * dt
        self.fz += self.acz * dt

        self.x += self.fx * dt
        self.y += self.fy * dt
        self.z += self.fz * dt

        if self.y >= max_y:
            self.fy = 0.0
            self.y = max_y
        elif self.y < min_y:
            self.y = min_y
            self.fy = 0.0

        if self.x < min_x:
            self.fx = 0.0
            self.x = min_x
        elif self.x > max_x:
            self.x = max_x
            self.fx = 0.0

    def state_dict(self):
        return {
            "x": self.x,
            "y": self.y,
            "z": self.z,
            "vx": self.fx,
            "vy": self.fy,
            "vz": self.fz,
        }


class Cloth:
    def __init__(self, x, y, w, h, l, rng):
        self.w = w
        self.h = h
        self.points = []
        self.springs = []
        self.rng = rng

        self.builds = [
            {
                "force": 0.1,
                "matrix": [[1, 0, 0, "a"], [1, 1, 0, "b"], [0, 1, 0, "c"], [-1, 1, 0, "d"]],
                "lock": 1,
            },
            {
                "force": 0.05,
                "matrix": [[-2, 2, 0], [0, 2, 0], [2, 2, 0], [2, 0, 0]],
                "lock": -1,
            }
        ]

        for i in range(w):
            row = []
            for q in range(h):
                z = 20 * math.sin(i * 0.35) + self.rng.uniform(-2.0, 2.0)
                p = Point(x + l * i, y + l * q, z)

                p.fx = self.rng.uniform(-0.05, 0.05)
                p.fy = self.rng.uniform(-0.05, 0.05)
                p.fz = self.rng.uniform(-0.05, 0.05)

                row.append(p)
            self.points.append(row)

        for i in range(w):
            for q in range(h):
                for build_idx, build in enumerate(self.builds):
                    for m in build["matrix"]:
                        x0 = i + m[0]
                        y0 = q + m[1]
                        if x0 < 0 or y0 < 0 or x0 > w - 1 or y0 > h - 1:
                            continue

                        if len(m) > 3 and m[3] is not None:
                            self.points[i][q].broken[m[3]] = False

                        rest_length = (q / 15) ** 2 + math.sqrt(
                            (l * m[0]) ** 2 +
                            (l * m[1]) ** 2 +
                            (l * (m[2] if len(m) > 2 else 0)) ** 2
                        )

                        self.springs.append(
                            Spring(
                                self.points[i][q],
                                self.points[x0][y0],
                                rest_length,
                                build["force"],
                                build["lock"],
                                m[3] if len(m) > 3 else None,
                                spring_type=build_idx
                            )
                        )

    def tick(self, t):
        wx, wy, wz = compute_wind(t)

        for i, row in enumerate(self.points):
            for q, point in enumerate(row):
                point.acx = 0.0
                point.acy = 0.0
                point.acz = 0.0

                spatial = 1.0 + 0.15 * math.sin(0.35 * i + 0.22 * q + 0.6 * t)
                point.acx += wx * spatial
                point.acy += wy * spatial
                point.acz += wz * spatial

        for spring in self.springs:
            spring.tick()

        for i in range(len(self.points)):
            for q in range(1, len(self.points[i])):
                self.points[i][q].tick()

    def draw_matrix(self, screen):
        for spring in self.springs:
            x1, y1 = project3(spring.p1.x, spring.p1.y, spring.p1.z)
            x2, y2 = project3(spring.p2.x, spring.p2.y, spring.p2.z)

            if spring.spring_type == 0:
                color = (40, 120, 255)   # blue
                width = 2
            else:
                color = (40, 180, 90)    # green
                width = 1

            pygame.draw.line(screen, color, (x1, y1), (x2, y2), width)

    def draw_fabric(self, screen):
        tris = []

        for i in range(self.w - 1):
            for q in range(self.h - 1):
                p00 = self.points[i][q]
                p10 = self.points[i + 1][q]
                p11 = self.points[i + 1][q + 1]
                p01 = self.points[i][q + 1]

                if not p00.broken.get("a", True) and not p00.broken.get("b", True):
                    tris.append(((p00.z + p10.z + p11.z) / 3.0, p00, p10, p11))

                if not p00.broken.get("b", True) and not p00.broken.get("c", True):
                    tris.append(((p00.z + p11.z + p01.z) / 3.0, p00, p11, p01))

        tris.sort(key=lambda t: t[0], reverse=True)

        for _, a, b, c in tris:
            pa = project3(a.x, a.y, a.z)
            pb = project3(b.x, b.y, b.z)
            pc = project3(c.x, c.y, c.z)

            pygame.draw.polygon(
                screen,
                (120, 170, 255),
                [(pa[0], pa[1]), (pb[0], pb[1]), (pc[0], pc[1])]
            )

    def draw(self, screen):
        if DRAW_FABRIC:
            self.draw_fabric(screen)
        if DRAW_SPRINGS:
            self.draw_matrix(screen)

    def get_points_flat(self):
        flat = []
        for row in self.points:
            for point in row:
                flat.append(point)
        return flat

    def get_state(self):
        return [p.state_dict() for p in self.get_points_flat()]

    def get_edges(self):
        point_to_idx = {}
        flat = self.get_points_flat()
        for idx, p in enumerate(flat):
            point_to_idx[id(p)] = idx

        edges = []
        for spring in self.springs:
            i = point_to_idx[id(spring.p1)]
            j = point_to_idx[id(spring.p2)]
            edges.append((i, j))
        return edges


def pick_point_from_mouse(cloth, mx, my):
    best = None
    best_dist = 1e9

    for i in range(cloth.w):
        for q in range(cloth.h):
            point = cloth.points[i][q]
            px, py = project3(point.x, point.y, point.z)
            d = math.hypot(mx - px, my - py)
            if d < 12 and d < best_dist:
                best_dist = d
                best = point

    return best


def build_cloth(rng):
    return Cloth(-100, -120, 10, 10, 10, rng)


def main():
    random.seed(SEED)
    rng = random.Random(SEED)

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("3D Cloth Spring-Mass Simulation")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("Arial", 20)

    cloths = [build_cloth(rng)]
    cloth = cloths[0]

    held_point = None
    held_offset_x = 0.0
    held_offset_y = 0.0

    sim_time = 0.0

    running = True
    while running:
        clock.tick(FPS)
        mx, my = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif not DATA_MODE and event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    picked = pick_point_from_mouse(cloth, event.pos[0], event.pos[1])
                    if picked is not None:
                        held_point = picked
                        px, py = project3(held_point.x, held_point.y, held_point.z)
                        held_offset_x = px - event.pos[0]
                        held_offset_y = py - event.pos[1]

            elif not DATA_MODE and event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    held_point = None

        if not DATA_MODE and held_point is not None:
            target_screen_x = mx + held_offset_x
            target_screen_y = my + held_offset_y

            held_point.x = (target_screen_x - VIEW_X) / SCALE
            held_point.y = (target_screen_y - VIEW_Y) / SCALE
            held_point.fx = 0.0
            held_point.fy = 0.0
            held_point.fz = 0.0

        for _ in range(SUBSTEPS):
            sim_time += dt
            for c in cloths:
                c.tick(sim_time)

        screen.fill((255, 255, 255))

        for c in cloths:
            c.draw(screen)

        wx, wy, wz = compute_wind(sim_time)

        fps_text = font.render(f"FPS: {clock.get_fps():.1f}", True, (0, 0, 0))
        mode_text = font.render(f"DATA_MODE: {DATA_MODE}", True, (0, 0, 0))
        wind_text = font.render(f"WIND_ENABLED: {WIND_ENABLED}", True, (0, 0, 0))
        wind_vec = font.render(f"wind=({wx:.3f}, {wy:.3f}, {wz:.3f})", True, (0, 0, 0))
        view_text = font.render(f"FABRIC: {DRAW_FABRIC}  SPRINGS: {DRAW_SPRINGS}", True, (0, 0, 0))

        screen.blit(fps_text, (WIDTH - 140, 20))
        screen.blit(mode_text, (WIDTH - 190, 45))
        screen.blit(wind_text, (WIDTH - 220, 70))
        screen.blit(wind_vec, (WIDTH - 260, 95))
        screen.blit(view_text, (20, 20))

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()