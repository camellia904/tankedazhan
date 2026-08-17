# -*- coding: utf-8 -*-
"""
坦克大战 Tank Battle
操作说明：
    - W/A/S/D 或 方向键：控制玩家坦克移动
    - 空格键：发射炮弹
    - ESC 键：退出游戏
    - R 键：游戏结束后重新开始
"""

import sys
import random
import time

# ========== 依赖检测 ==========
try:
    import pygame
except ImportError:
    print("=" * 60)
    print("错误：未检测到 pygame 库！")
    print("请先运行以下命令安装依赖：")
    print("    pip install pygame")
    print("=" * 60)
    sys.exit(1)

# ========== 初始化 pygame ==========
pygame.init()
pygame.mixer.init()

# ========== 游戏常量 ==========
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
FPS = 60
TILE_SIZE = 40

# 颜色定义
COLOR_BG = (30, 30, 50)
COLOR_PLAYER = (80, 200, 120)       # 科幻青绿
COLOR_PLAYER_DARK = (40, 120, 80)
COLOR_ENEMY = (220, 80, 80)         # 科幻红
COLOR_ENEMY_DARK = (140, 40, 40)
COLOR_BULLET_PLAYER = (120, 255, 180)
COLOR_BULLET_ENEMY = (255, 120, 120)
COLOR_BRICK = (180, 100, 60)
COLOR_BRICK_DARK = (120, 70, 40)
COLOR_STEEL = (150, 150, 170)
COLOR_STEEL_DARK = (100, 100, 120)
COLOR_BASE = (255, 215, 0)
COLOR_BASE_DARK = (200, 170, 0)
COLOR_TEXT = (240, 240, 255)
COLOR_GLOW = (100, 200, 255)

# 方向
DIR_UP = 0
DIR_RIGHT = 1
DIR_DOWN = 2
DIR_LEFT = 3

DIR_VECTORS = {
    DIR_UP: (0, -1),
    DIR_RIGHT: (1, 0),
    DIR_DOWN: (0, 1),
    DIR_LEFT: (-1, 0),
}


# ========== 坦克类型（射速 / 攻击力 / HP / 速度 贴合自身属性） ==========
TANK_TYPES = {
    "assault": {
        "key": "assault", "name": "突击战车",
        "color": (80, 224, 160), "color_dark": (42, 138, 92),
        "hp": 1, "speed": 4.2, "shoot_cooldown": 350, "damage": 1,
        "description": "移速最快，射速高（轻炮快速连射）",
    },
    "defense": {
        "key": "defense", "name": "重甲战车",
        "color": (255, 204, 102), "color_dark": (102, 136, 68),
        "hp": 3, "speed": 2.4, "shoot_cooldown": 900, "damage": 2,
        "description": "3 血厚甲，重炮（单发 2 伤）射速较慢",
    },
    "laser": {
        "key": "laser", "name": "激光战车",
        "color": (255, 221, 85), "color_dark": (160, 134, 40),
        "hp": 2, "speed": 3.4, "shoot_cooldown": 600, "damage": 1,
        "description": "中速中射，激光弹（可穿透多个目标）",
    },
}

ENEMY_TYPES = {
    "scout": {
        "key": "scout", "name": "轻型",
        "color": (255, 209, 102), "color_dark": (138, 111, 28),
        "hp": 1, "speed": 2.7, "shoot_cooldown": 820, "damage": 1, "score": 100, "weight": 0.45,
    },
    "normal": {
        "key": "normal", "name": "标准",
        "color": (255, 91, 107), "color_dark": (122, 26, 35),
        "hp": 1, "speed": 2.0, "shoot_cooldown": 900, "damage": 1, "score": 200, "weight": 0.40,
    },
    "heavy": {
        "key": "heavy", "name": "重甲",
        "color": (179, 136, 255), "color_dark": (74, 47, 138),
        "hp": 2, "speed": 1.4, "shoot_cooldown": 1170, "damage": 2, "score": 400, "weight": 0.15,
    },
}


def _pick_enemy_type():
    rnd = random.random()
    acc = 0.0
    for defi in ENEMY_TYPES.values():
        acc += defi["weight"]
        if rnd < acc:
            return defi
    return ENEMY_TYPES["normal"]


# ========== 子弹类 ==========
class Bullet:
    def __init__(self, x, y, direction, team, speed=8, damage=1, is_laser=False):
        self.size = 8
        self.direction = direction
        self.team = team  # "player" or "enemy"
        self.speed = speed
        self.damage = max(1, int(damage or 1))
        self.is_laser = bool(is_laser)
        # 激光：可穿透 3 个目标（非激光为 0）
        self.pierce_left = 3 if self.is_laser else 0
        self.active = True

        dx, dy = DIR_VECTORS[direction]
        # 从坦克中心出发
        self.rect = pygame.Rect(
            x + TILE_SIZE // 2 - self.size // 2 + dx * (TILE_SIZE // 2),
            y + TILE_SIZE // 2 - self.size // 2 + dy * (TILE_SIZE // 2),
            self.size, self.size
        )

    def update(self):
        dx, dy = DIR_VECTORS[self.direction]
        self.rect.x += dx * self.speed
        self.rect.y += dy * self.speed

        # 出界销毁
        if (self.rect.right < 0 or self.rect.left > SCREEN_WIDTH or
                self.rect.bottom < 0 or self.rect.top > SCREEN_HEIGHT):
            self.active = False

    def draw(self, surface):
        if self.is_laser:
            color = (255, 245, 150)
        else:
            color = COLOR_BULLET_PLAYER if self.team == "player" else COLOR_BULLET_ENEMY
        # 发光效果
        glow_rect = self.rect.inflate(6, 6)
        glow_surf = pygame.Surface(glow_rect.size, pygame.SRCALPHA)
        pygame.draw.circle(glow_surf, (*color, 80),
                           (glow_rect.width // 2, glow_rect.height // 2),
                           glow_rect.width // 2)
        surface.blit(glow_surf, glow_rect.topleft)
        # 子弹本体
        pygame.draw.rect(surface, color, self.rect, border_radius=3)


# ========== 坦克类 ==========
class Tank:
    def __init__(self, x, y, team, speed=3, tank_type=None):
        self.x = x
        self.y = y
        self.team = team  # "player" or "enemy"
        self.speed = speed
        self.direction = DIR_UP if team == "player" else DIR_DOWN
        self.size = TILE_SIZE
        self.active = True
        self.last_shot_time = 0
        self.shoot_cooldown = 600  # 毫秒（按坦克类型覆盖）
        self.hp = 1
        self.max_hp = 1
        self.damage = 1

        # 坦克类型：玩家用 TANK_TYPES，敌方用 ENEMY_TYPES
        self.type_key = None
        self.type_def = None
        if team == "player" and tank_type in TANK_TYPES:
            self.type_key = tank_type
            self.type_def = TANK_TYPES[tank_type]
            self.hp = self.max_hp = int(self.type_def["hp"])
            self.shoot_cooldown = int(self.type_def["shoot_cooldown"])
            self.speed = float(self.type_def["speed"])
            self.damage = int(self.type_def["damage"])
        elif team == "enemy" and isinstance(tank_type, dict):
            # 敌方：直接传 ENEMY_TYPES 的 dict 作为 type_def
            self.type_def = tank_type
            self.type_key = tank_type.get("key")
            self.hp = self.max_hp = int(tank_type.get("hp", 1))
            self.shoot_cooldown = int(tank_type.get("shoot_cooldown", 900))
            self.speed = float(tank_type.get("speed", speed))
            self.damage = int(tank_type.get("damage", 1))
        self.score = self.type_def.get("score", 100) if self.type_def else 100

        # 激光战车：子弹是激光（可穿透）
        self.is_laser = bool(self.type_def and self.type_def.get("key") == "laser")

        # AI 相关
        self.ai_move_timer = 0
        self.ai_shot_timer = 0
        self.ai_direction_change_interval = random.randint(800, 2000)

    @property
    def rect(self):
        return pygame.Rect(self.x, self.y, self.size, self.size)

    def can_shoot(self):
        now = pygame.time.get_ticks()
        return (now - self.last_shot_time) >= self.shoot_cooldown

    def shoot(self):
        if not self.can_shoot():
            return None
        self.last_shot_time = pygame.time.get_ticks()
        speed = 11 if self.is_laser else 8
        return Bullet(self.x, self.y, self.direction, self.team, speed=speed,
                      damage=self.damage, is_laser=self.is_laser)

    def take_hit(self, damage=1):
        """受到伤害，返回 True 表示死亡"""
        d = max(1, int(damage or 1))
        self.hp -= d
        if self.hp <= 0:
            self.active = False
            return True
        return False

    def try_move(self, direction, obstacles, other_tanks):
        """尝试移动，若与障碍物或其他坦克碰撞则不移动"""
        self.direction = direction
        dx, dy = DIR_VECTORS[direction]
        new_x = self.x + dx * self.speed
        new_y = self.y + dy * self.speed

        # 边界检查
        if new_x < 0 or new_x + self.size > SCREEN_WIDTH:
            return False
        if new_y < 0 or new_y + self.size > SCREEN_HEIGHT:
            return False

        candidate_rect = pygame.Rect(new_x, new_y, self.size, self.size)

        # 检查障碍物碰撞
        for obs in obstacles:
            if obs.active and candidate_rect.colliderect(obs.rect):
                return False

        # 检查与其他坦克碰撞
        for t in other_tanks:
            if t is not self and t.active and candidate_rect.colliderect(t.rect):
                return False

        self.x = new_x
        self.y = new_y
        return True

    def ai_update(self, obstacles, all_tanks, player_tank):
        """简单敌方 AI：随机移动 + 朝玩家射击"""
        now = pygame.time.get_ticks()

        # 定时换方向或被挡住时换方向
        if now - self.ai_move_timer > self.ai_direction_change_interval:
            self.direction = random.choice([DIR_UP, DIR_RIGHT, DIR_DOWN, DIR_LEFT])
            self.ai_move_timer = now
            self.ai_direction_change_interval = random.randint(800, 2000)

        # 尝试朝当前方向移动，若失败则随机换方向
        moved = self.try_move(self.direction, obstacles, all_tanks)
        if not moved:
            self.direction = random.choice([DIR_UP, DIR_RIGHT, DIR_DOWN, DIR_LEFT])

        # AI 射击：有一定概率射击，且如果面对玩家方向更容易射击
        should_shoot = random.random() < 0.02  # 每帧约2%基础概率
        if player_tank and player_tank.active:
            # 判断是否面向玩家方向
            dx_p = player_tank.x - self.x
            dy_p = player_tank.y - self.y
            facing = False
            if self.direction == DIR_UP and dy_p < 0 and abs(dx_p) < self.size * 2:
                facing = True
            elif self.direction == DIR_DOWN and dy_p > 0 and abs(dx_p) < self.size * 2:
                facing = True
            elif self.direction == DIR_LEFT and dx_p < 0 and abs(dy_p) < self.size * 2:
                facing = True
            elif self.direction == DIR_RIGHT and dx_p > 0 and abs(dy_p) < self.size * 2:
                facing = True
            if facing:
                should_shoot = should_shoot or (random.random() < 0.08)

        return self.shoot() if should_shoot else None

    def draw(self, surface):
        if not self.active:
            return

        # 根据自身坦克类型决定颜色（玩家 TANK_TYPES / 敌方 ENEMY_TYPES 都支持）
        if self.type_def and "color" in self.type_def:
            main_color = self.type_def["color"]
            dark_color = self.type_def.get("color_dark") or (
                tuple(max(0, c - 80) for c in main_color)
            )
        else:
            main_color = COLOR_PLAYER if self.team == "player" else COLOR_ENEMY
            dark_color = COLOR_PLAYER_DARK if self.team == "player" else COLOR_ENEMY_DARK

        rect = self.rect

        # 坦克底盘（履带）
        track_w = 8
        pygame.draw.rect(surface, dark_color,
                         pygame.Rect(rect.x, rect.y, track_w, rect.height),
                         border_radius=3)
        pygame.draw.rect(surface, dark_color,
                         pygame.Rect(rect.right - track_w, rect.y, track_w, rect.height),
                         border_radius=3)

        # 履带细节
        for i in range(5):
            yy = rect.y + 4 + i * (rect.height - 8) // 4
            pygame.draw.line(surface, (60, 60, 60),
                             (rect.x + 2, yy), (rect.x + track_w - 2, yy), 2)
            pygame.draw.line(surface, (60, 60, 60),
                             (rect.right - track_w + 2, yy), (rect.right - 2, yy), 2)

        # 坦克主体（车身）
        body_rect = pygame.Rect(rect.x + track_w, rect.y + 4,
                                rect.width - track_w * 2, rect.height - 8)
        pygame.draw.rect(surface, main_color, body_rect, border_radius=4)
        # 车身内部高光
        highlight = pygame.Rect(body_rect.x + 3, body_rect.y + 3,
                                body_rect.width - 6, 4)
        pygame.draw.rect(surface, (*main_color[:3], 255), highlight, border_radius=2)

        # 炮塔
        turret_size = self.size // 2
        turret_x = rect.centerx - turret_size // 2
        turret_y = rect.centery - turret_size // 2
        pygame.draw.circle(surface, dark_color, rect.center, turret_size // 2 + 2)
        pygame.draw.circle(surface, main_color, rect.center, turret_size // 2)

        # 炮管
        barrel_len = self.size // 2 + 4
        barrel_w = 6
        dx, dy = DIR_VECTORS[self.direction]
        start = rect.center
        end = (start[0] + dx * barrel_len, start[1] + dy * barrel_len)
        # 用粗线绘制炮管
        if dx != 0:
            barrel_rect = pygame.Rect(
                min(start[0], end[0]) - barrel_w // 2,
                start[1] - barrel_w // 2,
                barrel_len + barrel_w,
                barrel_w
            )
        else:
            barrel_rect = pygame.Rect(
                start[0] - barrel_w // 2,
                min(start[1], end[1]) - barrel_w // 2,
                barrel_w,
                barrel_len + barrel_w
            )
        pygame.draw.rect(surface, dark_color, barrel_rect, border_radius=2)
        # 炮管发光线
        inner_rect = barrel_rect.inflate(-2, -2)
        pygame.draw.rect(surface, COLOR_GLOW, inner_rect, border_radius=1)

        # 玩家坦克：头顶 HP 条
        if self.team == "player" and self.max_hp > 0:
            ratio = max(0.0, min(1.0, self.hp / self.max_hp))
            bar_w = int(self.size * 0.85)
            bar_h = 4
            bx = rect.x + (self.size - bar_w) // 2
            by = rect.y - 10
            # 底框
            pygame.draw.rect(surface, (0, 0, 0),
                             pygame.Rect(bx - 1, by - 1, bar_w + 2, bar_h + 2),
                             border_radius=1)
            # 内条
            if ratio > 0.6:
                fill = (80, 224, 128)
            elif ratio > 0.3:
                fill = (252, 192, 64)
            else:
                fill = (255, 90, 90)
            pygame.draw.rect(surface, fill,
                             pygame.Rect(bx, by, int(bar_w * ratio), bar_h),
                             border_radius=1)
            # HP 文字
            try:
                font = pygame.font.SysFont("microsoftyahei,simhei,arial", 12, bold=True)
            except Exception:
                font = pygame.font.Font(None, 14)
            text = font.render(f"{self.hp}/{self.max_hp}", True, (255, 255, 255))
            tx = rect.x + (self.size - text.get_width()) // 2
            ty = by - 14
            surface.blit(text, (tx, ty))


# ========== 障碍物类 ==========
OBSTACLE_BRICK = "brick"   # 可被子弹摧毁
OBSTACLE_STEEL = "steel"   # 不可摧毁
OBSTACLE_BASE = "base"     # 基地（被摧毁则游戏失败）


class Obstacle:
    def __init__(self, x, y, obstacle_type):
        self.x = x
        self.y = y
        self.type = obstacle_type
        self.size = TILE_SIZE
        self.active = True
        if obstacle_type == OBSTACLE_BASE:
            self.hp = 5
            self.max_hp = 5
        elif obstacle_type == OBSTACLE_BRICK:
            self.hp = 1
            self.max_hp = 1
        else:
            self.hp = 999
            self.max_hp = 999

    @property
    def rect(self):
        return pygame.Rect(self.x, self.y, self.size, self.size)

    def hit(self, damage=1, is_laser=False):
        d = max(1, int(damage or 1))
        if self.type == OBSTACLE_BRICK:
            self.hp -= d
            if self.hp <= 0:
                self.active = False
                return True  # 被摧毁
        elif self.type == OBSTACLE_BASE:
            # 基地：子弹每次命中扣 damage HP（第 5 下被摧毁）
            self.hp -= d
            if self.hp <= 0:
                self.active = False
                return True
        elif self.type == OBSTACLE_STEEL:
            # 钢墙：激光才能造成伤害
            if is_laser:
                self.hp -= d
                if self.hp <= 0:
                    self.active = False
                    return True
        return False

    def draw(self, surface):
        if not self.active:
            return

        rect = self.rect

        if self.type == OBSTACLE_BRICK:
            pygame.draw.rect(surface, COLOR_BRICK, rect)
            # 砖块纹理
            for row in range(2):
                for col in range(2):
                    bx = rect.x + col * (self.size // 2)
                    by = rect.y + row * (self.size // 2)
                    bw = self.size // 2 - 1
                    bh = self.size // 2 - 1
                    pygame.draw.rect(surface, COLOR_BRICK_DARK,
                                     pygame.Rect(bx, by, bw, bh), 1, border_radius=2)

        elif self.type == OBSTACLE_STEEL:
            pygame.draw.rect(surface, COLOR_STEEL, rect, border_radius=3)
            # 金属高光
            pygame.draw.rect(surface, (200, 200, 220),
                             pygame.Rect(rect.x + 3, rect.y + 3, rect.width - 6, 3),
                             border_radius=2)
            # 交叉线
            pygame.draw.line(surface, COLOR_STEEL_DARK, rect.topleft, rect.bottomright, 2)
            pygame.draw.line(surface, COLOR_STEEL_DARK, rect.topright, rect.bottomleft, 2)

        elif self.type == OBSTACLE_BASE:
            # 基地 - 金色闪烁的堡垒
            pulse = (pygame.time.get_ticks() // 200) % 2
            if pulse:
                pygame.draw.rect(surface, COLOR_BASE, rect, border_radius=4)
            else:
                pygame.draw.rect(surface, COLOR_BASE_DARK, rect, border_radius=4)
            # 基地图标（星星/旗帜）
            cx, cy = rect.center
            points = [
                (cx, cy - 12),
                (cx + 4, cy - 4),
                (cx + 12, cy - 4),
                (cx + 6, cy + 2),
                (cx + 8, cy + 12),
                (cx, cy + 6),
                (cx - 8, cy + 12),
                (cx - 6, cy + 2),
                (cx - 12, cy - 4),
                (cx - 4, cy - 4),
            ]
            pygame.draw.polygon(surface, (80, 40, 0), points)


# ========== 爆炸特效 ==========
class Explosion:
    def __init__(self, x, y, size=40):
        self.x = x
        self.y = y
        self.size = size
        self.max_life = 30
        self.life = self.max_life
        self.active = True

    def update(self):
        self.life -= 1
        if self.life <= 0:
            self.active = False

    def draw(self, surface):
        if not self.active:
            return
        progress = 1 - self.life / self.max_life
        current_size = int(self.size * (0.5 + progress * 1.0))
        alpha = int(255 * (1 - progress))

        # 多层爆炸
        for i, (r, g, b) in enumerate([
            (255, 255, 180),  # 核心白黄
            (255, 160, 60),   # 橙
            (255, 80, 40),    # 红
        ]):
            layer_size = int(current_size * (1.0 - i * 0.25))
            if layer_size <= 0:
                continue
            surf = pygame.Surface((layer_size * 2, layer_size * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (r, g, b, max(0, alpha - i * 50)),
                               (layer_size, layer_size), layer_size)
            surface.blit(surf, (self.x - layer_size, self.y - layer_size))


# ========== 游戏主类 ==========
class Game:
    def __init__(self):
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("坦克大战 Tank Battle")
        self.clock = pygame.time.Clock()
        self.running = True
        self.state = "playing"  # playing / win / lose

        # 生成简单发射音效
        try:
            self.sound_shoot = self._generate_beep(880, 50)
            self.sound_explode = self._generate_beep(120, 150)
        except Exception:
            self.sound_shoot = None
            self.sound_explode = None

        self.reset()

    def _generate_beep(self, freq, duration_ms):
        """生成简单的蜂鸣音效"""
        import array
        import math
        sample_rate = 44100
        n_samples = int(sample_rate * duration_ms / 1000)
        buf = array.array('h', [0] * n_samples)
        for i in range(n_samples):
            t = i / sample_rate
            # 衰减正弦波
            env = max(0, 1 - i / n_samples)
            buf[i] = int(32767 * env * 0.3 * math.sin(2 * math.pi * freq * t))
        sound = pygame.mixer.Sound(buffer=buf)
        sound.set_volume(0.2)
        return sound

    def reset(self):
        """重置游戏状态"""
        self.state = "playing"
        self.bullets = []
        self.explosions = []
        self.enemies_destroyed = 0
        self.total_enemies = 5
        self.wave_spawned = 0
        self.max_enemies_on_screen = 3
        self.score = 0

        # 创建玩家坦克（突击战车：默认高机动高射速）
        self.player = Tank(
            x=SCREEN_WIDTH // 2 - TILE_SIZE // 2,
            y=SCREEN_HEIGHT - TILE_SIZE * 2,
            team="player",
            speed=3,
            tank_type="assault",
        )

        # 创建敌方坦克
        self.enemies = []
        self._spawn_initial_enemies()

        # 创建障碍物（地图）
        self.obstacles = []
        self._build_map()

    def _spawn_initial_enemies(self):
        spawn_points = [
            (TILE_SIZE, TILE_SIZE),
            (SCREEN_WIDTH // 2 - TILE_SIZE // 2, TILE_SIZE),
            (SCREEN_WIDTH - TILE_SIZE * 2, TILE_SIZE),
        ]
        count = min(3, self.total_enemies)
        for i in range(count):
            x, y = spawn_points[i]
            tdef = _pick_enemy_type()
            enemy = Tank(x, y, team="enemy", speed=float(tdef["speed"]), tank_type=tdef)
            enemy.direction = DIR_DOWN
            self.enemies.append(enemy)
            self.wave_spawned += 1

    def _build_map(self):
        """构建关卡地图"""
        # 砖墙区域
        brick_layout = [
            # 左侧区域
            (2, 2), (2, 3), (2, 4),
            (3, 3),
            (4, 2), (4, 3), (4, 4),
            # 中间上方
            (7, 2), (8, 2), (9, 2), (10, 2), (11, 2),
            (7, 3), (11, 3),
            (7, 4), (8, 4), (9, 4), (10, 4), (11, 4),
            # 中间下方
            (7, 7), (8, 7), (9, 7), (10, 7), (11, 7),
            (8, 8), (10, 8),
            (8, 9), (10, 9),
            # 右侧区域
            (15, 2), (15, 3), (15, 4),
            (16, 3),
            (17, 2), (17, 3), (17, 4),
            # 基地周围保护墙
            (8, 12), (9, 12), (10, 12), (11, 12),
            (8, 13), (11, 13),
        ]
        for col, row in brick_layout:
            self.obstacles.append(Obstacle(col * TILE_SIZE, row * TILE_SIZE, OBSTACLE_BRICK))

        # 钢铁墙
        steel_layout = [
            (5, 6), (6, 6), (13, 6), (14, 6),
            (0, 8), (19, 8),
        ]
        for col, row in steel_layout:
            self.obstacles.append(Obstacle(col * TILE_SIZE, row * TILE_SIZE, OBSTACLE_STEEL))

        # 基地（玩家出生点上方，需要保护）
        base_x = SCREEN_WIDTH // 2 - TILE_SIZE // 2
        base_y = SCREEN_HEIGHT - TILE_SIZE * 2 - TILE_SIZE
        self.base = Obstacle(base_x, base_y, OBSTACLE_BASE)
        self.obstacles.append(self.base)

    def _play_sound(self, sound):
        if sound:
            try:
                sound.play()
            except Exception:
                pass

    def _handle_input(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                    return
                if event.key == pygame.K_r and self.state != "playing":
                    self.reset()
                    return
                # 空格射击（用KEYDOWN防止长按连发过多，但冷却机制也能防止）
                if event.key == pygame.K_SPACE and self.state == "playing" and self.player.active:
                    bullet = self.player.shoot()
                    if bullet:
                        self.bullets.append(bullet)
                        self._play_sound(self.sound_shoot)

        # 持续移动用按键状态
        if self.state == "playing" and self.player.active:
            keys = pygame.key.get_pressed()
            all_tanks = [self.player] + self.enemies
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                self.player.try_move(DIR_UP, self.obstacles, all_tanks)
            elif keys[pygame.K_s] or keys[pygame.K_DOWN]:
                self.player.try_move(DIR_DOWN, self.obstacles, all_tanks)
            elif keys[pygame.K_a] or keys[pygame.K_LEFT]:
                self.player.try_move(DIR_LEFT, self.obstacles, all_tanks)
            elif keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                self.player.try_move(DIR_RIGHT, self.obstacles, all_tanks)

    def _update_bullets(self):
        # 移动子弹
        for bullet in self.bullets:
            bullet.update()

        # 子弹 vs 障碍物（激光支持穿透）
        for bullet in self.bullets:
            if not bullet.active:
                continue
            for obs in self.obstacles:
                if not obs.active:
                    continue
                if bullet.rect.colliderect(obs.rect):
                    if obs.type == OBSTACLE_BASE:
                        # 基地：命中扣 damage HP，子弹消失（即使激光也不穿基地）
                        destroyed = obs.hit(bullet.damage, bullet.is_laser)
                        self.explosions.append(Explosion(
                            obs.rect.centerx + random.randint(-6, 6),
                            obs.rect.centery + random.randint(-6, 6),
                            30 if not destroyed else 80))
                        self._play_sound(self.sound_explode)
                        bullet.active = False
                        if destroyed:
                            self.state = "lose"
                        return
                    destroyed = obs.hit(bullet.damage, bullet.is_laser)
                    if destroyed:
                        self.explosions.append(Explosion(obs.rect.centerx, obs.rect.centery, 30))
                        self._play_sound(self.sound_explode)
                    # 普通子弹命中消失，激光扣除穿透次数
                    if not bullet.is_laser:
                        bullet.active = False
                        break
                    else:
                        bullet.pierce_left -= 1
                        # 激光对钢墙造成伤害时：若钢墙没破，子弹停下避免连续穿透同一块
                        if obs.type == OBSTACLE_STEEL and obs.active:
                            bullet.active = False
                            break
                        if bullet.pierce_left <= 0:
                            bullet.active = False
                            break
                        dx, dy = DIR_VECTORS[bullet.direction]
                        bullet.rect.x += dx * 3
                        bullet.rect.y += dy * 3

        # 子弹 vs 坦克
        for bullet in self.bullets:
            if not bullet.active:
                continue
            # 敌方子弹打玩家
            if bullet.team == "enemy" and self.player.active:
                if bullet.rect.colliderect(self.player.rect):
                    bullet.active = False
                    died = self.player.take_hit(bullet.damage)
                    if died:
                        self.explosions.append(Explosion(
                            self.player.rect.centerx, self.player.rect.centery, 60))
                        self._play_sound(self.sound_explode)
                        self.state = "lose"
                    else:
                        self.explosions.append(Explosion(
                            self.player.rect.centerx, self.player.rect.centery, 24))
                        self._play_sound(self.sound_explode)
                    continue
            # 我方子弹打敌人（激光可穿透多个敌人）
            if bullet.team == "player":
                for enemy in self.enemies:
                    if not enemy.active or not bullet.active:
                        continue
                    if bullet.rect.colliderect(enemy.rect):
                        died = enemy.take_hit(bullet.damage)
                        if died:
                            self.enemies_destroyed += 1
                            gained = int(getattr(enemy, "score", 100) or 100)
                            self.score += gained
                            self.explosions.append(Explosion(
                                enemy.rect.centerx, enemy.rect.centery, 50))
                            self._play_sound(self.sound_explode)
                        else:
                            self.explosions.append(Explosion(
                                enemy.rect.centerx, enemy.rect.centery, 22))
                            self._play_sound(self.sound_explode)
                        # 普通子弹命中消失，激光继续穿
                        if not bullet.is_laser:
                            bullet.active = False
                            break
                        else:
                            bullet.pierce_left -= 1
                            if bullet.pierce_left <= 0:
                                bullet.active = False
                                break
                            dx, dy = DIR_VECTORS[bullet.direction]
                            bullet.rect.x += dx * 3
                            bullet.rect.y += dy * 3

        # 子弹 vs 子弹（抵消）
        for i in range(len(self.bullets)):
            for j in range(i + 1, len(self.bullets)):
                b1, b2 = self.bullets[i], self.bullets[j]
                if b1.active and b2.active and b1.team != b2.team:
                    if b1.rect.colliderect(b2.rect):
                        b1.active = False
                        b2.active = False

        # 清理失活子弹
        self.bullets = [b for b in self.bullets if b.active]

    def _update_enemies(self):
        all_tanks = [self.player] + self.enemies
        for enemy in self.enemies:
            if not enemy.active:
                continue
            bullet = enemy.ai_update(self.obstacles, all_tanks, self.player)
            if bullet:
                self.bullets.append(bullet)
                self._play_sound(self.sound_shoot)

    def _try_spawn_enemy(self):
        """如果屏幕上敌人不足，尝试补充新敌人"""
        active_enemies = sum(1 for e in self.enemies if e.active)
        if (active_enemies < self.max_enemies_on_screen and
                self.wave_spawned < self.total_enemies):
            spawn_points = [
                (TILE_SIZE, TILE_SIZE),
                (SCREEN_WIDTH // 2 - TILE_SIZE // 2, TILE_SIZE),
                (SCREEN_WIDTH - TILE_SIZE * 2, TILE_SIZE),
            ]
            # 找一个空的出生点
            for x, y in random.sample(spawn_points, len(spawn_points)):
                candidate = pygame.Rect(x, y, TILE_SIZE, TILE_SIZE)
                conflict = False
                for t in [self.player] + self.enemies:
                    if t.active and candidate.colliderect(t.rect):
                        conflict = True
                        break
                for obs in self.obstacles:
                    if obs.active and candidate.colliderect(obs.rect):
                        conflict = True
                        break
                if not conflict:
                    tdef = _pick_enemy_type()
                    enemy = Tank(x, y, team="enemy", speed=float(tdef["speed"]), tank_type=tdef)
                    enemy.direction = DIR_DOWN
                    self.enemies.append(enemy)
                    self.wave_spawned += 1
                    return

    def _check_win(self):
        """胜利条件：所有敌人全部被消灭"""
        if (self.enemies_destroyed >= self.total_enemies and
                all(not e.active for e in self.enemies)):
            self.state = "win"

    def _update(self):
        if self.state != "playing":
            # 更新爆炸特效
            for exp in self.explosions:
                exp.update()
            self.explosions = [e for e in self.explosions if e.active]
            return

        self._handle_input()
        if not self.running:
            return
        self._update_enemies()
        self._update_bullets()
        self._try_spawn_enemy()
        self._check_win()

        # 更新爆炸特效
        for exp in self.explosions:
            exp.update()
        self.explosions = [e for e in self.explosions if e.active]

    def _draw_grid(self):
        """绘制背景网格（科幻感）"""
        for x in range(0, SCREEN_WIDTH, TILE_SIZE):
            pygame.draw.line(self.screen, (45, 45, 70), (x, 0), (x, SCREEN_HEIGHT))
        for y in range(0, SCREEN_HEIGHT, TILE_SIZE):
            pygame.draw.line(self.screen, (45, 45, 70), (0, y), (SCREEN_WIDTH, y))

        # 边框发光
        pygame.draw.rect(self.screen, COLOR_GLOW,
                         pygame.Rect(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), 3)

    def _draw_hud(self):
        """绘制顶部信息栏"""
        font = pygame.font.SysFont(None, 24, bold=True)

        # 击杀数
        kill_text = font.render(
            f"敌方坦克: {self.enemies_destroyed}/{self.total_enemies}", True, COLOR_TEXT)
        self.screen.blit(kill_text, (TILE_SIZE // 2, 8))

        # 状态
        if self.player.active:
            status_text = font.render("状态: 作战中", True, (80, 255, 120))
        else:
            status_text = font.render("状态: 已阵亡", True, (255, 80, 80))
        self.screen.blit(status_text, (SCREEN_WIDTH // 2 - status_text.get_width() // 2, 8))

        # 操作提示
        tip_text = font.render("WASD/方向键移动  空格射击  ESC退出", True, (180, 180, 220))
        self.screen.blit(tip_text, (SCREEN_WIDTH - tip_text.get_width() - TILE_SIZE // 2, 8))

    def _draw_game_over(self):
        """绘制游戏结束画面"""
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        self.screen.blit(overlay, (0, 0))

        title_font = pygame.font.SysFont(None, 72, bold=True)
        sub_font = pygame.font.SysFont(None, 36)
        tip_font = pygame.font.SysFont(None, 28)

        if self.state == "win":
            title = title_font.render("胜 利 !", True, (80, 255, 150))
            subtitle = sub_font.render(
                f"成功摧毁所有敌方坦克 ({self.enemies_destroyed}/{self.total_enemies})",
                True, COLOR_TEXT)
        else:
            title = title_font.render("游戏结束", True, (255, 80, 80))
            if not self.base.active:
                reason = "基地被摧毁"
            elif not self.player.active:
                reason = "玩家坦克被击毁"
            else:
                reason = "任务失败"
            subtitle = sub_font.render(f"失败原因: {reason}", True, COLOR_TEXT)

        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 60))
        subtitle_rect = subtitle.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 10))

        # 标题发光
        glow = title.copy()
        glow.fill((100, 200, 255, 100), special_flags=pygame.BLEND_RGBA_ADD)
        for dx in (-3, 3):
            for dy in (-3, 3):
                self.screen.blit(glow, (title_rect.x + dx, title_rect.y + dy))

        self.screen.blit(title, title_rect)
        self.screen.blit(subtitle, subtitle_rect)

        tip = tip_font.render("按 R 键重新开始  |  按 ESC 退出", True, (200, 200, 230))
        tip_rect = tip.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 80))
        self.screen.blit(tip, tip_rect)

    def _draw(self):
        self.screen.fill(COLOR_BG)
        self._draw_grid()

        # 障碍物
        for obs in self.obstacles:
            obs.draw(self.screen)

        # 坦克
        self.player.draw(self.screen)
        for enemy in self.enemies:
            enemy.draw(self.screen)

        # 子弹
        for bullet in self.bullets:
            bullet.draw(self.screen)

        # 爆炸特效
        for exp in self.explosions:
            exp.draw(self.screen)

        # HUD
        self._draw_hud()

        # 游戏结束画面
        if self.state != "playing":
            self._draw_game_over()

        pygame.display.flip()

    def run(self):
        """主游戏循环"""
        while self.running:
            self._update()
            self._draw()
            self.clock.tick(FPS)

        pygame.quit()
        sys.exit(0)


# ========== 入口 ==========
if __name__ == "__main__":
    print("=" * 60)
    print("  坦克大战 Tank Battle - 启动中...")
    print("  操作: WASD/方向键移动  空格射击  ESC退出  R键重玩")
    print("=" * 60)
    try:
        game = Game()
        game.run()
    except KeyboardInterrupt:
        print("\n游戏已退出。")
        pygame.quit()
        sys.exit(0)
