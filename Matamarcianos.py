import pygame
import cv2
import mediapipe as mp
import numpy as np
import random
import time
import math
# Player (cube)


# ---------------------------
# CONFIG / INITIALIZATION
# ---------------------------
pygame.init()
WINDOW_WIDTH, WINDOW_HEIGHT = 1280, 720
screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
pygame.display.set_caption("Matamarcianos")
clock = pygame.time.Clock()

# ---------------------------
# MUSIC FILES
# ---------------------------
MUSIC_MENU = "assets/sounds/menu.mp3"
MUSIC_W1_3 = "assets/sounds/wav1-3.mp3"
MUSIC_W4_7 = "assets/sounds/wav4-7.mp3"
MUSIC_W8P  = "assets/sounds/wav7+.mp3"


cube_size = 20
cube_x = WINDOW_WIDTH // 2
cube_y = WINDOW_HEIGHT - 150
cube_color = (255, 0, 0)

# Boss (center ship)
ship_x = WINDOW_WIDTH // 2
ship_y = WINDOW_HEIGHT // 2
ship_color = (30, 30, 40)
ship_max_health = 100
ship_health = ship_max_health

# Wave + difficulty baseline
wave = 1
fire_rate = 1.2

enemy_bullets = []
player_bullets = []
delayed_bullets = []

enemy_bullet_speed_min = 1.0
enemy_bullet_speed_max = 2.5

player_bullet_speed = 8
last_player_shot = time.time()

last_enemy_shot = time.time()
last_pattern_choice = None

start_time = time.time()
score = 0
font = pygame.font.SysFont("Arial", 28)
big_font = pygame.font.SysFont("Arial", 48)
game_over = False

# Mediapipe
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7)
mp_draw = mp.solutions.drawing_utils

cap = cv2.VideoCapture(0)
is_pinching = False
spiral_angle = 0.0

game_state = "TITLE"   # TITLE → GAME


pygame.mixer.init()

# Load sprites
try:
    # Player sprite
    player_sprite = pygame.image.load(r"assets/PNG/Nave_Principal.png").convert_alpha()
    player_sprite = pygame.transform.scale(player_sprite, (cube_size * 2, cube_size * 2))
    
    # Mothership/boss sprite
    boss_sprite = pygame.image.load(r"assets\PNG\Nodriza.png").convert_alpha()
    boss_sprite = pygame.transform.scale(boss_sprite, (80, 80))  # Adjust size as needed
    
    # Bullet sprites
    enemy_bullet_sprite = pygame.image.load("assets\PNG\Disparo.png").convert_alpha()
    player_bullet_sprite = pygame.image.load("assets\PNG\Disparo.png").convert_alpha()
    
    # For delayed bombs
    bomb_sprite = pygame.image.load(r"assets\PNG\Efecto_disparo.png").convert_alpha()
    
    print("Sprites loaded successfully")
except pygame.error as e:
    print(f"Unable to load sprites: {e}")
    # Fallback to colored shapes if sprites fail to load
    player_sprite = None
    boss_sprite = None
    enemy_bullet_sprite = None
    player_bullet_sprite = None
    bomb_sprite = None

# Load background image
try:
    # Load the background image
    bg_image = pygame.image.load("assets\PNG\Fondo.jpg").convert()
    # Scale it to fit the window
    bg_image = pygame.transform.scale(bg_image, (WINDOW_WIDTH, WINDOW_HEIGHT))
    print("Background loaded successfully")
except pygame.error as e:
    print(f"Unable to load background image: {e}")
    # Set to None if loading fails, so we can fall back to a solid color
    bg_image = None



current_music = None  # tracks what is playing


def play_music(file, fade_ms=200):
    """
    Smoothly fades out current music and fades in new track.
    """
    global current_music

    if current_music == file:
        return  # already playing

    # Fade out the current track
    pygame.mixer.music.fadeout(fade_ms)

    # Load new track
    pygame.mixer.music.load(file)

    # Fade in
    pygame.mixer.music.play(-1, fade_ms=fade_ms)

    current_music = file


def update_music_for_wave(wave):
    """
    Pick the correct music for the wave and crossfade into it.
    """
    if wave <= 3:
        play_music(MUSIC_W1_3)
    elif wave <= 7:
        play_music(MUSIC_W4_7)
    else:
        play_music(MUSIC_W8P)


# ---------------------------
# DRAWING FUNCTIONS WITH SPRITES
# ---------------------------
def draw_player():
    if player_sprite:
        # Center the sprite on the player's position
        player_rect = player_sprite.get_rect(center=(cube_x, cube_y))
        screen.blit(player_sprite, player_rect)
    else:
        # Fallback to original rectangle if sprite fails to load
        pygame.draw.rect(screen, cube_color,
                         (cube_x - cube_size//2, cube_y - cube_size//2,
                          cube_size, cube_size))

def draw_boss():
    if boss_sprite:
        # Center the sprite on the boss's position
        boss_rect = boss_sprite.get_rect(center=(ship_x, ship_y))
        screen.blit(boss_sprite, boss_rect)
    else:
        # Fallback to original circle if sprite fails to load
        pygame.draw.circle(screen, ship_color, (ship_x, ship_y), 36)

def draw_bullets():
    # Draw enemy bullets
    for b in enemy_bullets:
        if enemy_bullet_sprite:
            # Scale sprite based on bullet radius
            scaled_bullet = pygame.transform.scale(
                enemy_bullet_sprite, 
                (b[5] * 2, b[5] * 2)
            )
            bullet_rect = scaled_bullet.get_rect(center=(int(b[0]), int(b[1])))
            screen.blit(scaled_bullet, bullet_rect)
        else:
            # Fallback to original circle
            pygame.draw.circle(screen, b[6], (int(b[0]), int(b[1])), b[5])
    
    # Draw delayed bombs
    for db in delayed_bullets:
        if bomb_sprite:
            bomb_rect = bomb_sprite.get_rect(center=(int(db[0]), int(db[1])))
            screen.blit(bomb_sprite, bomb_rect)
        else:
            # Fallback to original circle
            pygame.draw.circle(screen, (120,120,255), (int(db[0]), int(db[1])), 5)
    
    # Draw player bullets
    for pb in player_bullets:
        if player_bullet_sprite:
            bullet_rect = player_bullet_sprite.get_rect(center=(int(pb[0]), int(pb[1])))
            screen.blit(player_bullet_sprite, bullet_rect)
        else:
            # Fallback to original circle
            pygame.draw.circle(screen, (255,100,100), (int(pb[0]), int(pb[1])), 4)

# ---------------------------
# HELPERS
# ---------------------------
def hand_is_over_button(cube_x, cube_y, bx, by, bw, bh):
    return (bx <= cube_x <= bx + bw and by <= cube_y <= by + bh)

def reset_game():
    global enemy_bullets, player_bullets, delayed_bullets
    global wave, ship_health, ship_max_health, fire_rate
    global enemy_bullet_speed_min, enemy_bullet_speed_max
    global start_time, score, game_over, cube_x, cube_y
    global last_enemy_shot, last_player_shot

    enemy_bullets = []
    player_bullets = []
    delayed_bullets = []

    wave = 1
    ship_max_health = 100
    ship_health = ship_max_health

    fire_rate = 1.2
    enemy_bullet_speed_min = 1.0
    enemy_bullet_speed_max = 2.5

    cube_x, cube_y = WINDOW_WIDTH // 2, WINDOW_HEIGHT - 150
    start_time = time.time()
    score = 0
    game_over = False
    last_enemy_shot = time.time()
    last_player_shot = time.time()

def draw_health_bar():
    bar_w = 300
    bar_h = 22
    x = WINDOW_WIDTH//2 - bar_w//2
    y = 40
    fill = int((ship_health / ship_max_health) * bar_w)
    pygame.draw.rect(screen, (100,100,100), (x, y, bar_w, bar_h))
    pygame.draw.rect(screen, (200, 40, 40), (x, y, bar_w, bar_h))
    pygame.draw.rect(screen, (40, 220, 40), (x, y, fill, bar_h))
    pygame.draw.rect(screen, (0,0,0), (x, y, bar_w, bar_h), 2)

def point_in_cube(px, py, cx, cy, size):
    return (px > cx - size/2 and px < cx + size/2 and py > cy - size/2 and py < cy + size/2)

def dist(a,b,c,d):
    return math.hypot(a-c, b-d)

# ---------------------------
# ENEMY PATTERNS
# ---------------------------
def spawn_ring(num_bullets=None):
    if num_bullets is None:
        num_bullets = max(6, 6 + wave)
    base = random.uniform(0, 2*math.pi)
    for i in range(num_bullets):
        angle = base + i*(2*math.pi/num_bullets) + random.uniform(-0.12, 0.12)
        speed = random.uniform(enemy_bullet_speed_min + 0.0*wave, enemy_bullet_speed_max + 0.1*wave)
        drift = random.uniform(-0.03, 0.03)
        r = random.randint(4,7)
        color = (0, 80, 255)
        enemy_bullets.append([ship_x, ship_y, angle, speed, drift, r, color])

def spawn_spiral():
    global spiral_angle
    bullets = 8 + (wave//2)
    speed = random.uniform(1.6 + 0.05*wave, 3.0 + 0.08*wave)
    for i in range(bullets):
        angle = spiral_angle + (2*math.pi/bullets)*i + random.uniform(-0.05, 0.05)
        drift = random.uniform(-0.01, 0.02)
        r = 5
        color = (180, 60, 220)
        enemy_bullets.append([ship_x, ship_y, angle, speed, drift, r, color])
    spiral_angle += 0.18 + 0.02*wave

def spawn_flower():
    petals = 10 + (wave//2)
    base = random.uniform(0, 2*math.pi)
    for i in range(petals):
        angle = base + i*(2*math.pi/petals) + random.uniform(-0.08, 0.08)
        speed = 1.8 + math.sin(i)*0.4 + 0.06*wave
        drift = random.uniform(-0.02, 0.02)
        r = 5
        color = (255, 120, 60)
        enemy_bullets.append([ship_x, ship_y, angle, speed, drift, r, color])

def spawn_aimed():
    count = random.choice([1,1,2])
    for i in range(count):
        dx = cube_x - ship_x
        dy = cube_y - ship_y
        base_ang = math.atan2(dy, dx)
        spread = random.uniform(-0.15, 0.15)
        angle = base_ang + spread
        speed = random.uniform(2.0 + 0.05*wave, 3.2 + 0.08*wave)
        drift = random.uniform(-0.02, 0.02)
        r = 6
        color = (220, 20, 20)
        enemy_bullets.append([ship_x, ship_y, angle, speed, drift, r, color])

def spawn_delayed_bomb():
    base_angle = random.uniform(0, 2*math.pi)
    delay = 0.9 + random.uniform(0.0, 0.6)
    delayed_bullets.append([ship_x + random.uniform(-6,6), ship_y + random.uniform(-6,6),
                            base_angle, time.time(), delay])

def choose_and_spawn_pattern():
    r = random.random()
    if r < 0.22:
        spawn_spiral()
    elif r < 0.45:
        spawn_flower()
    elif r < 0.65:
        spawn_ring()
    elif r < 0.85:
        spawn_aimed()
    else:
        spawn_delayed_bomb()


# ---------------------------
# TITLE SCREEN
# ---------------------------
def title_screen():
    global game_state, cube_x, cube_y

    play_music(MUSIC_MENU)  # <<< PLAY MENU MUSIC

    button_w = 300
    button_h = 80
    button_x = WINDOW_WIDTH//2 - button_w//2
    button_y = WINDOW_HEIGHT//2 + 40

    hover_start_time = None

    running = True
    while running and game_state == "TITLE":
        if bg_image:
            screen.blit(bg_image, (0, 0))
        else:
            screen.fill((230, 230, 240))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                quit()

        # CAMERA
        ret, frame = cap.read()
        if ret:
            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = hands.process(rgb_frame)

            if results and results.multi_hand_landmarks:
                for hand_landmarks in results.multi_hand_landmarks:
                    index_tip = hand_landmarks.landmark[8]
                    cube_x = int(index_tip.x * WINDOW_WIDTH)
                    cube_y = int(index_tip.y * WINDOW_HEIGHT)

                    mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            else:
                cube_x, cube_y = -999, -999

        hovering = hand_is_over_button(cube_x, cube_y, button_x, button_y, button_w, button_h)

        if hovering:
            if hover_start_time is None:
                hover_start_time = time.time()
            elif time.time() - hover_start_time > 0.6:
                game_state = "GAME"
                return
        else:
            hover_start_time = None

        title = big_font.render("MATAMARCIANOS", True, (20, 20, 60))
        screen.blit(title, (WINDOW_WIDTH//2 - title.get_width()//2, 160))

        how1 = font.render("Dedos índice y pulgar juntos para controlar.", True, (40,40,70))
        how2 = font.render("Esquiva las balas y destruye el Nexo", True, (40,40,70))
        how3 = font.render("Daniel H. Juan C Cano. Miguel Arias.", True, (40,40,70))
        screen.blit(how1, (WINDOW_WIDTH//2 - how1.get_width()//2, 240))
        screen.blit(how2, (WINDOW_WIDTH//2 - how2.get_width()//2, 270))
        screen.blit(how3, (WINDOW_WIDTH//2 - how3.get_width()//2, 300))

        color = (80, 200, 120) if hovering else (40, 150, 80)
        pygame.draw.rect(screen, color, (button_x, button_y, button_w, button_h), border_radius=16)

        start_label = big_font.render("COMENZAR", True, (255,255,255))
        screen.blit(start_label, (button_x + button_w//2 - start_label.get_width()//2,
                                  button_y + button_h//2 - start_label.get_height()//2))

        if hovering:
            if player_sprite:
                scaled_cursor = pygame.transform.scale(player_sprite, (28, 28))
                cursor_rect = scaled_cursor.get_rect(center=(cube_x, cube_y))
                screen.blit(scaled_cursor, cursor_rect)
            else:
                pygame.draw.circle(screen, (255, 50, 50), (cube_x, cube_y), 14)
        else:
            if player_sprite:
                scaled_cursor = pygame.transform.scale(player_sprite, (20, 20))
                cursor_rect = scaled_cursor.get_rect(center=(cube_x, cube_y))
                screen.blit(scaled_cursor, cursor_rect)
            else:
                pygame.draw.circle(screen, (200, 40, 40), (cube_x, cube_y), 10)

        pygame.display.flip()
        clock.tick(60)

        cv2.imshow("Camera", frame)
        cv2.waitKey(1)

# ---------------------------
# MAIN GAME LOOP
# ---------------------------
def main_loop():
    global cube_x, cube_y, is_pinching
    global last_enemy_shot, last_player_shot, start_time, score, game_over
    global wave, ship_health, ship_max_health, fire_rate
    global enemy_bullet_speed_min, enemy_bullet_speed_max
    global game_state

    update_music_for_wave(wave)

    running = True
    while running:
        dt = clock.tick(60) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    reset_game()
                    update_music_for_wave(wave)

                if event.key == pygame.K_q:
                    pygame.mixer.music.stop()
                    game_state = "TITLE"
                    return

        # CAMERA
        ret, frame = cap.read()
        if not ret:
            frame = np.zeros((480,640,3), dtype=np.uint8)
            results = None
        else:
            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = hands.process(rgb_frame)

        if not game_over and results and results.multi_hand_landmarks:
            for hand_landmarks in results.multi_hand_landmarks:
                thumb_tip = hand_landmarks.landmark[4]
                index_tip = hand_landmarks.landmark[8]
                distance = math.hypot(thumb_tip.x - index_tip.x, thumb_tip.y - index_tip.y)
                if distance < 0.05:
                    is_pinching = True
                    cube_x = int(index_tip.x * WINDOW_WIDTH)
                    cube_y = int(index_tip.y * WINDOW_HEIGHT)
                else:
                    is_pinching = False
                mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

        # ENEMY FIRE
        if not game_over:
            if time.time() - last_enemy_shot > fire_rate:
                choose_and_spawn_pattern()
                if random.random() < min(0.25, 0.05 + wave*0.02):
                    choose_and_spawn_pattern()
                last_enemy_shot = time.time()

        # DELAYED
        for db in delayed_bullets[:]:
            if time.time() - db[3] >= db[4]:
                pieces = 10 + wave
                base = db[2]
                for i in range(pieces):
                    ang = base + i*(2*math.pi/pieces) + random.uniform(-0.06,0.06)
                    speed = random.uniform(1.8 + 0.05*wave, 3.0 + 0.08*wave)
                    drift = random.uniform(-0.02,0.02)
                    r = 5
                    color = (120, 200, 255)
                    enemy_bullets.append([db[0], db[1], ang, speed, drift, r, color])
                delayed_bullets.remove(db)

        # MOVE BULLETS
        for b in enemy_bullets:
            b[2] += b[4]
            b[0] += math.cos(b[2]) * b[3]
            b[1] += math.sin(b[2]) * b[3]

        for pb in player_bullets:
            pb[1] -= player_bullet_speed

        enemy_bullets[:] = [b for b in enemy_bullets if -30<b[0]<WINDOW_WIDTH+30 and -30<b[1]<WINDOW_HEIGHT+30]
        player_bullets[:] = [pb for pb in player_bullets if pb[1] > -20]

        # COLLISIONS
        if not game_over:
            for b in enemy_bullets:
                if point_in_cube(b[0], b[1], cube_x, cube_y, cube_size):
                    game_over = True
                    break

        # SHOOT
        if not game_over:
            if time.time() - last_player_shot > 0.22:
                player_bullets.append([cube_x, cube_y - cube_size//2])
                last_player_shot = time.time()

        # BOSS DAMAGE
        for pb in player_bullets[:]:
            if dist(pb[0], pb[1], ship_x, ship_y) < 40:
                try:
                    player_bullets.remove(pb)
                except:
                    pass
                ship_health -= 8
                if ship_health <= 0:
                    wave += 1
                    update_music_for_wave(wave)

                    ship_max_health += 50
                    ship_health = ship_max_health

                    enemy_bullets.clear()
                    player_bullets.clear()
                    delayed_bullets.clear()

                    fire_rate = max(0.5, fire_rate - 0.07)
                    enemy_bullet_speed_min += 0.25
                    enemy_bullet_speed_max += 0.35

                    label = big_font.render(f"WAVE {wave}", True, (20,20,200))
                    screen.blit(label, (WINDOW_WIDTH//2 - label.get_width()//2,
                                        WINDOW_HEIGHT//2 - 40))
                    pygame.display.flip()
                    pygame.time.wait(900)
                    last_enemy_shot = time.time()
                    break

        if not game_over:
            score = int((time.time() - start_time) * 10)

        # DRAW
        # Draw the background first
        if bg_image:
            screen.blit(bg_image, (0, 0))
        else:
            # Fallback to the original color if the image didn't load
            screen.fill((245,245,245))

        draw_boss()

        # Draw health bar
        draw_health_bar()

        # Draw all bullets
        draw_bullets()

        # Draw player
        draw_player()

        score_label = font.render(f"Puntuación: {score}", True, (20,20,20))
        wave_label = font.render(f"Oleada: {wave}", True, (20,20,20))
        instr = font.render("R = Reiniciar    Q = Menu", True, (80,80,80))
        screen.blit(score_label, (16, 12))
        screen.blit(wave_label, (16, 44))
        screen.blit(instr, (WINDOW_WIDTH - 290, 12))

        if game_over:
            over = big_font.render("Moriste", True, (200, 30, 30))
            restart = font.render("R para reiniciar", True, (60,60,60))
            screen.blit(over, (WINDOW_WIDTH//2 - over.get_width()//2, WINDOW_HEIGHT//2 - 60))
            screen.blit(restart, (WINDOW_WIDTH//2 - restart.get_width()//2, WINDOW_HEIGHT//2 + 6))

        pygame.display.flip()

        if 'frame' in locals():
            cv2.imshow("Camera", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                pygame.mixer.music.stop()
                game_state = "TITLE"
                return

    cap.release()
    cv2.destroyAllWindows()
    pygame.quit()


# ---------------------------
# MAIN
# ---------------------------
if __name__ == "__main__":
    while True:
        if game_state == "TITLE":
            title_screen()
            reset_game()

        if game_state == "GAME":
            main_loop()
            game_state = "TITLE"