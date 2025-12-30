import pygame
import random

# =====================
# CONSTANTS
# =====================
WIDTH, HEIGHT = 800, 600
FPS = 60

GRAVITY = 0.6
ACCELERATION = 0.5
FRICTION = -0.12
BASE_MAX_SPEED = 6
SPRINT_MULTIPLIER = 1.5
JUMP_STRENGTH = -16

SLIDE_BOOST = 16
SLIDE_DURATION = 15
SLIDE_COOLDOWN = 3
SLIDE_HEIGHT = 30
NORMAL_HEIGHT = 50

MAX_JUMP_GAP = 260
MAX_HEIGHT_CHANGE = 150
PLATFORM_WIDTH_RANGE = (120, 220)
GENERATION_DISTANCE = 1000
DESPAWN_DISTANCE = 500

VOID_SPEED = 2.2
VOID_WIDTH = 120
VOID_START_X = -500

# Power-up constants
POWERUP_DURATION = 10 * FPS  # 10 seconds

# =====================
# PYGAME SETUP
# =====================
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Void Chase Platformer")
clock = pygame.time.Clock()
font = pygame.font.SysFont(None, 36)

# =====================
# PLATFORM
# =====================
class Platform(pygame.sprite.Sprite):
    id_counter = 0

    def __init__(self, x, y, w, h):
        super().__init__()
        self.image = pygame.Surface((w, h))
        self.image.fill((60, 60, 255))  # Blue initially
        self.rect = self.image.get_rect(topleft=(x, y))
        self.platform_id = Platform.id_counter
        Platform.id_counter += 1
        self.counted = False

    def mark_counted(self):
        self.counted = True
        self.image.fill((255, 255, 0))  # Yellow when counted

# =====================
# VOID WALL
# =====================
class VoidWall:
    def __init__(self):
        self.reset()

    def reset(self):
        self.x = VOID_START_X

    def update(self):
        self.x += VOID_SPEED

    def get_rect(self):
        return pygame.Rect(self.x, -2000, VOID_WIDTH, 4000)

    def draw(self, surface, camera_x):
        pygame.draw.rect(
            surface,
            (40, 0, 0),
            pygame.Rect(self.x - camera_x, -2000, VOID_WIDTH, 4000)
        )

# =====================
# BULLETS
# =====================
class Bullet(pygame.sprite.Sprite):
    def __init__(self, x, y, direction):
        super().__init__()
        self.image = pygame.Surface((8, 4))
        self.image.fill((255, 0, 0))
        self.rect = self.image.get_rect(center=(x, y))
        self.vel = direction * 25  # speed

    def update(self):
        self.rect.x += self.vel.x
        self.rect.y += self.vel.y
        if self.rect.right < 0 or self.rect.left > 2000 or self.rect.bottom < -2000 or self.rect.top > 2000:
            self.kill()

bullets = pygame.sprite.Group()

# =====================
# PLAYER
# =====================
class Player(pygame.sprite.Sprite):
    def __init__(self, spawn_platform):
        super().__init__()
        self.spawn_platform = spawn_platform
        self.image = pygame.Surface((40, NORMAL_HEIGHT))
        self.image.fill((0, 200, 0))
        self.rect = self.image.get_rect()
        self.reset()

    def reset(self):
        self.rect.midbottom = (
            self.spawn_platform.rect.centerx,
            self.spawn_platform.rect.top
        )
        self.vel_x = 0
        self.vel_y = 0
        self.on_ground = True

        self.sliding = False
        self.slide_timer = 0
        self.last_slide_time = -SLIDE_COOLDOWN * FPS

        self.platform_count = 0

        self.rect.height = NORMAL_HEIGHT
        self.image = pygame.Surface((40, NORMAL_HEIGHT))
        self.image.fill((0, 200, 0))

        # Power-ups
        self.current_power_up = None
        self.shotgun_bullets = 0
        self.dash_count = 0
        self.can_dash = False
        self.power_up_active = False
        self.power_up_timer = 0
        self.shoot_cooldown = 0

    def activate_power_up(self, power):
        self.current_power_up = power
        self.power_up_active = True
        self.power_up_timer = POWERUP_DURATION

        if power == 'shotgun':
            self.shotgun_bullets = 8
        elif power == 'dash':
            self.dash_count = 3
            self.can_dash = True

    def update(self):
        keys = pygame.key.get_pressed()
        frame = pygame.time.get_ticks() // (1000 // FPS)

        sprinting = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
        max_speed = BASE_MAX_SPEED * (SPRINT_MULTIPLIER if sprinting else 1)

        # Power-up timer
        if self.power_up_active:
            self.power_up_timer -= 1
            if self.power_up_timer <= 0:
                self.power_up_active = False
                self.current_power_up = None
                self.shotgun_bullets = 0
                self.dash_count = 0
                self.can_dash = False

        # Slide
        if (
            keys[pygame.K_s]
            and sprinting
            and self.on_ground
            and not self.sliding
            and frame - self.last_slide_time >= SLIDE_COOLDOWN * FPS
        ):
            self.sliding = True
            self.slide_timer = SLIDE_DURATION
            self.last_slide_time = frame
            self.vel_x += SLIDE_BOOST if self.vel_x >= 0 else -SLIDE_BOOST

            old_bottom = self.rect.bottom
            self.rect.height = SLIDE_HEIGHT
            self.image = pygame.Surface((40, SLIDE_HEIGHT))
            self.image.fill((0, 200, 0))
            self.rect.bottom = old_bottom

        if not self.sliding:
            if keys[pygame.K_a]:
                self.vel_x -= ACCELERATION
            elif keys[pygame.K_d]:
                self.vel_x += ACCELERATION
            else:
                self.vel_x += self.vel_x * FRICTION
            self.vel_x = max(-max_speed, min(self.vel_x, max_speed))
        else:
            self.slide_timer -= 1
            if self.slide_timer <= 0:
                self.sliding = False
                old_bottom = self.rect.bottom
                self.rect.height = NORMAL_HEIGHT
                self.image = pygame.Surface((40, NORMAL_HEIGHT))
                self.image.fill((0, 200, 0))
                self.rect.bottom = old_bottom

        # Jump
        if (keys[pygame.K_w] or keys[pygame.K_SPACE]) and self.on_ground:
            self.vel_y = JUMP_STRENGTH
            self.on_ground = False

        if not (keys[pygame.K_w] or keys[pygame.K_SPACE]) and self.vel_y < 0:
            self.vel_y *= 0.5

        # Dash (mid-air or ground)
        if self.current_power_up == 'dash' and self.can_dash and self.dash_count > 0:
            if keys[pygame.K_e]:
                self.dash_count -= 1
                if keys[pygame.K_a]:
                    self.vel_x = -20
                elif keys[pygame.K_d]:
                    self.vel_x = 20
                else:
                    self.vel_x = 20 if self.vel_x >= 0 else -20

        # Shotgun firing (opposite cursor)
        if self.current_power_up == 'shotgun' and self.shotgun_bullets > 0:
            if self.shoot_cooldown > 0:
                self.shoot_cooldown -= 1

            if pygame.mouse.get_pressed()[0] and self.shoot_cooldown == 0:
                self.shoot_cooldown = 10  # cooldown frames
                self.shotgun_bullets -= 1

                # Get mouse position relative to screen
                mx, my = pygame.mouse.get_pos()
                world_mx = mx + camera_x
                world_my = my

                # Vector from player to cursor
                mouse_vector = pygame.math.Vector2(
                    world_mx - self.rect.centerx,
                    world_my - self.rect.centery
                )
                if mouse_vector.length() == 0:
                    mouse_vector = pygame.math.Vector2(1, 0)
                direction = -mouse_vector.normalize()  # opposite direction

                # Apply stronger recoil in opposite direction
                self.vel_x += direction.x * 20
                self.vel_y += direction.y * 20

                # Spawn bullet moving in opposite direction
                b = Bullet(self.rect.centerx, self.rect.centery, direction)
                bullets.add(b)

                if self.shotgun_bullets <= 0:
                    self.current_power_up = None
                    self.power_up_active = False

        self.vel_y += GRAVITY
        self.rect.x += self.vel_x
        self.collide_horizontal()
        self.rect.y += self.vel_y
        self.on_ground = False
        self.collide_vertical()

    def collide_horizontal(self):
        for p in platforms:
            if self.rect.colliderect(p.rect):
                if self.vel_x > 0:
                    self.rect.right = p.rect.left
                elif self.vel_x < 0:
                    self.rect.left = p.rect.right
                self.vel_x = 0

    def collide_vertical(self):
        for p in platforms:
            if self.rect.colliderect(p.rect):
                if self.vel_y > 0:
                    self.rect.bottom = p.rect.top
                    self.vel_y = 0
                    self.on_ground = True
                    if not p.counted:
                        self.platform_count += 1
                        p.mark_counted()
                        if self.platform_count % 10 == 0:
                            power = random.choice(['shotgun', 'dash'])
                            self.activate_power_up(power)
                elif self.vel_y < 0:
                    self.rect.top = p.rect.bottom
                    self.vel_y = 0

# =====================
# WORLD SETUP
# =====================
platforms = pygame.sprite.Group()
void_wall = VoidWall()

def reset_world():
    global platforms, last_platform, camera_x
    platforms.empty()
    Platform.id_counter = 0

    first = Platform(200, 420, 180, 20)
    platforms.add(first)

    player.spawn_platform = first
    player.reset()

    last_platform = first
    camera_x = 0
    void_wall.reset()

# Initial world
first_platform = Platform(200, 420, 180, 20)
platforms.add(first_platform)
last_platform = first_platform
player = Player(first_platform)
camera_x = 0

def generate_platforms(camera_x):
    global last_platform
    while last_platform.rect.right < camera_x + 1000:
        width = random.randint(120, 220)
        gap = random.randint(80, MAX_JUMP_GAP)
        new_x = last_platform.rect.right + gap

        height_change = random.randint(-MAX_HEIGHT_CHANGE, MAX_HEIGHT_CHANGE)
        new_y = max(150, min(last_platform.rect.y + height_change, HEIGHT - 100))

        p = Platform(new_x, new_y, width, 20)
        platforms.add(p)
        last_platform = p

def cleanup_platforms(camera_x):
    for p in list(platforms):
        if p.rect.right < camera_x - 500:
            platforms.remove(p)

def apply_camera(rect, camera_x):
    return rect.move(-camera_x, 0)

# =====================
# GAME LOOP
# =====================
running = True
while running:
    clock.tick(FPS)
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    player.update()
    bullets.update()
    void_wall.update()
    camera_x = max(0, player.rect.centerx - WIDTH // 2)
    camera_y = 0

    if player.rect.colliderect(void_wall.get_rect()) or player.rect.top > camera_y + HEIGHT:
        reset_world()

    for p in list(platforms):
        if void_wall.get_rect().colliderect(p.rect):
            platforms.remove(p)

    generate_platforms(camera_x)
    cleanup_platforms(camera_x)

    screen.fill((235, 235, 235))
    for p in platforms:
        screen.blit(p.image, apply_camera(p.rect, camera_x))
    for b in bullets:
        screen.blit(b.image, apply_camera(b.rect, camera_x))
    screen.blit(player.image, apply_camera(player.rect, camera_x))
    void_wall.draw(screen, camera_x)

    ui = font.render(f"Platforms: {player.platform_count}", True, (0, 0, 0))
    screen.blit(ui, (20, 20))
    if player.current_power_up:
        text = font.render(f"Power-Up: {player.current_power_up}", True, (255, 215, 0))
        screen.blit(text, (20, 60))
        if player.current_power_up == 'shotgun':
            bullets_text = font.render(f"Bullets: {player.shotgun_bullets}", True, (255, 0, 0))
            screen.blit(bullets_text, (20, 100))
        elif player.current_power_up == 'dash':
            dash_text = font.render(f"Dashes: {player.dash_count}", True, (0, 255, 255))
            screen.blit(dash_text, (20, 100))

    pygame.display.flip()

pygame.quit()
