import pygame
import random
import math
import sys

# --- CONSTANTS & DESIGN TOKENS ---
WIDTH, HEIGHT = 1200, 900
FPS = 60

BG_DEPTH = (2, 2, 8)       
DEITY_GOLD = (255, 215, 0) 
VOID_PURPLE = (120, 0, 200)
AURA_CYAN = (0, 255, 255)  
CRIMSON = (220, 20, 60)    
PURE_WHITE = (255, 255, 255)
DARK_GRAY = (30, 30, 30)   
ULTIMATE_COLOR = (180, 50, 255) # Bright purple for the Ultimate ability

# --- CLASSES ---

class ParticleSystem:
    """Manages visual effects for impacts and movement."""
    def __init__(self):
        self.particles = []

    def emit(self, x, y, color, count=1, speed=5, life=255, size_range=(2, 6)):
        for _ in range(count):
            self.particles.append({
                "pos": [x, y],
                "vel": [random.uniform(-speed, speed), random.uniform(-speed, speed)],
                "color": color,
                "life": life,
                "max_life": life,
                "size": random.randint(size_range[0], size_range[1])
            })

    def update(self):
        for p in self.particles[:]:
            p["pos"][0] += p["vel"][0]
            p["pos"][1] += p["vel"][1]
            p["life"] -= 4
            if p["life"] <= 0:
                self.particles.remove(p)

    def draw(self, surface, ox=0, oy=0):
        for p in self.particles:
            alpha = p["life"]
            s = pygame.Surface((p["size"], p["size"]))
            s.set_alpha(alpha)
            s.fill(p["color"])
            surface.blit(s, (p["pos"][0] + ox, p["pos"][1] + oy))

class LaserBeam:
    """A warning line that turns into a lethal beam."""
    def __init__(self, x, y, angle, color=PURE_WHITE, is_tracking=False):
        self.pos = [x, y]
        self.angle = angle
        self.timer = 0
        self.telegraph_time = 70 
        self.active_time = 40    
        self.color = color
        self.width = 0
        self.is_tracking = is_tracking 

    def update(self, boss_pos, player_pos, time_stopped):
        # Lasers freeze logic
        if time_stopped and self.timer > self.telegraph_time:
            return

        self.timer += 1
        self.pos = list(boss_pos) 
        
        if self.is_tracking and self.timer < self.telegraph_time - 10:
            target_angle = math.atan2(player_pos[1] - self.pos[1], player_pos[0] - self.pos[0])
            diff = (target_angle - self.angle + math.pi) % (2 * math.pi) - math.pi
            self.angle += diff * 0.05

        if self.timer < self.telegraph_time:
            self.width = 1 + (self.timer / self.telegraph_time) * 3
        elif self.timer < self.telegraph_time + self.active_time:
            self.width = 80 
        else:
            self.width = 0

    def check_collision(self, player_rect):
        if self.telegraph_time < self.timer < self.telegraph_time + self.active_time:
            px, py = player_rect.center
            dx, dy = px - self.pos[0], py - self.pos[1]
            cos_a, sin_a = math.cos(self.angle), math.sin(self.angle)
            proj = dx * cos_a + dy * sin_a
            if proj > 0:
                closest_x = self.pos[0] + proj * cos_a
                closest_y = self.pos[1] + proj * sin_a
                dist = math.hypot(px - closest_x, py - closest_y)
                if dist < self.width / 2 + 8:
                    return True
        return False

class BossProjectile:
    """Enemy bullets with different flight patterns."""
    def __init__(self, x, y, vx, vy, p_type="normal", color=VOID_PURPLE):
        self.pos = [x, y]
        self.vel = [vx, vy]
        self.type = p_type
        self.color = color
        self.timer = 0

    def update(self, player_pos, time_stopped):
        if time_stopped: return # Frozen in time!

        self.timer += 1
        if self.type == "orbit":
            speed = math.hypot(self.vel[0], self.vel[1])
            angle = math.atan2(self.vel[1], self.vel[0]) + 0.05
            self.vel[0] = math.cos(angle) * (speed + 0.02)
            self.vel[1] = math.sin(angle) * (speed + 0.02)
        elif self.type == "boomerang":
            self.vel[0] *= 0.98
            self.vel[1] *= 0.98
        
        self.pos[0] += self.vel[0]
        self.pos[1] += self.vel[1]

class GameEngine:
    """Main controller for the game."""
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("DEITY WRATH: CHRONOS OVERDRIVE")
        self.clock = pygame.time.Clock()
        self.particles = ParticleSystem()
        
        self.title_font = pygame.font.SysFont("Garamond", 60, bold=True)
        self.ui_font = pygame.font.SysFont("Verdana", 18, bold=True)
        
        self.reset_game()

    def reset_game(self):
        # Player attributes
        self.player_pos = [WIDTH//2, HEIGHT - 150]
        self.player_hp = 500
        self.player_max_hp = 500
        self.player_rect = pygame.Rect(0, 0, 20, 20)
        
        # Movement
        self.is_dashing = False
        self.dash_timer = 0
        self.dash_cooldown = 0
        self.dash_direction = [0, 0]

        # Ultimate Ability (Time Stop)
        self.ultimate_charge = 0
        self.ultimate_max = 1000
        self.is_ultimate_active = False
        self.ultimate_timer = 0
        
        # Boss attributes
        self.boss_hp = 2500000 
        self.boss_max_hp = 2500000
        self.boss_pos = [WIDTH//2, -200] 
        self.boss_target_pos = [WIDTH//2, 250]
        self.boss_timer = 0
        self.boss_phase = 0 
        self.is_invulnerable = True
        
        self.bullets = []
        self.lasers = []
        self.player_bullets = []
        
        self.screen_shake = 0
        self.flash_alpha = 0
        self.game_over = False
        self.win = False

        self.weapon = "BLADE"
        self.swing_timer = 0
        self.shoot_timer = 0

    def trigger_shake(self, amt):
        self.screen_shake = max(self.screen_shake, amt)

    def handle_input(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if self.game_over and event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                self.reset_game()
            
            # Activate Ultimate Ability
            if event.type == pygame.KEYDOWN and event.key == pygame.K_q:
                if self.ultimate_charge >= self.ultimate_max and not self.is_ultimate_active:
                    self.activate_ultimate()

        if self.game_over: return

        keys = pygame.key.get_pressed()
        move_dir = [0, 0]
        if keys[pygame.K_w]: move_dir[1] -= 1
        if keys[pygame.K_s]: move_dir[1] += 1
        if keys[pygame.K_a]: move_dir[0] -= 1
        if keys[pygame.K_d]: move_dir[0] += 1

        mag = math.hypot(move_dir[0], move_dir[1])
        if mag != 0:
            move_dir[0] /= mag
            move_dir[1] /= mag

        if not self.is_dashing:
            speed = 8
            if keys[pygame.K_LSHIFT]: speed = 4 
            
            self.player_pos[0] += move_dir[0] * speed
            self.player_pos[1] += move_dir[1] * speed

            if keys[pygame.K_SPACE] and self.dash_cooldown <= 0:
                self.is_dashing = True
                self.dash_timer = 8   
                self.dash_cooldown = 40 
                self.dash_direction = move_dir if mag != 0 else [0, -1]
                self.particles.emit(self.player_pos[0], self.player_pos[1], PURE_WHITE, 30, 8)
                self.trigger_shake(5)

        self.player_pos[0] = max(50, min(WIDTH - 50, self.player_pos[0]))
        self.player_pos[1] = max(50, min(HEIGHT - 50, self.player_pos[1]))

        if pygame.mouse.get_pressed()[0]:
            if self.weapon == "BLADE" and self.swing_timer <= 0:
                self.swing_timer = 25 
            elif self.weapon == "BLASTERS" and self.shoot_timer <= 0:
                self.shoot_timer = 5 
                mx, my = pygame.mouse.get_pos()
                ang = math.atan2(my - self.player_pos[1], mx - self.player_pos[0])
                self.player_bullets.append({"pos": list(self.player_pos), "vel": [math.cos(ang)*22, math.sin(ang)*22]})

        if keys[pygame.K_1]: self.weapon = "BLADE"
        if keys[pygame.K_2]: self.weapon = "BLASTERS"

    def activate_ultimate(self):
        """Triggers the Chronos Overdrive."""
        self.is_ultimate_active = True
        self.ultimate_timer = 180 # 3 seconds of stopped time
        self.ultimate_charge = 0
        self.flash_alpha = 255
        self.trigger_shake(20)
        # Emit a huge pulse of purple particles
        self.particles.emit(self.player_pos[0], self.player_pos[1], ULTIMATE_COLOR, 100, 15)

    def update_boss_ai(self):
        if self.is_ultimate_active: return # Boss frozen during ultimate

        self.boss_timer += 1
        hp_pct = self.boss_hp / self.boss_max_hp

        if self.boss_phase == 0:
            self.boss_pos[1] += (self.boss_target_pos[1] - self.boss_pos[1]) * 0.02
            if abs(self.boss_pos[1] - self.boss_target_pos[1]) < 5:
                self.boss_phase = 1
                self.is_invulnerable = False
                self.flash_alpha = 255 

        elif self.boss_phase == 1:
            self.boss_pos[0] = WIDTH//2 + math.sin(self.boss_timer * 0.02) * 350
            if self.boss_timer % 90 == 0:
                self.lasers.append(LaserBeam(self.boss_pos[0], self.boss_pos[1], 0, DEITY_GOLD, True))
            if self.boss_timer % 12 == 0:
                ang = self.boss_timer * 0.15
                self.bullets.append(BossProjectile(self.boss_pos[0], self.boss_pos[1], math.cos(ang)*7, math.sin(ang)*7, "normal", AURA_CYAN))
            
            if hp_pct < 0.8:
                self.boss_phase = 2
                self.is_invulnerable = True
                self.boss_target_pos = [WIDTH//2, 150]
                self.flash_alpha = 255

        elif self.boss_phase == 2:
            self.boss_pos[0] += (self.boss_target_pos[0] - self.boss_pos[0]) * 0.05
            self.boss_pos[1] += (self.boss_target_pos[1] - self.boss_pos[1]) * 0.05
            
            if self.boss_timer % 100 == 0:
                gap = random.randint(200, WIDTH-200) 
                for x in range(0, WIDTH, 40):
                    if abs(x - gap) > 120:
                        self.bullets.append(BossProjectile(x, -50, 0, 6, "normal", CRIMSON))
            
            if self.boss_timer % 700 == 0:
                self.is_invulnerable = False 
                if hp_pct < 0.55: 
                    self.boss_phase = 3
                    self.flash_alpha = 255
        
        elif self.boss_phase == 3:
            self.boss_pos[0] = WIDTH//2 + math.cos(self.boss_timer * 0.01) * 450
            self.boss_pos[1] = 300 + math.sin(self.boss_timer * 0.025) * 180
            
            if self.boss_timer % 160 == 0:
                for i in range(6):
                    ang = (math.pi/3) * i + (self.boss_timer * 0.01)
                    self.lasers.append(LaserBeam(self.boss_pos[0], self.boss_pos[1], ang, VOID_PURPLE, False))
            
            if hp_pct < 0.3:
                self.boss_phase = 4
                self.flash_alpha = 255

        elif self.boss_phase == 4:
            if self.boss_hp < self.boss_max_hp:
                self.boss_hp += 800
                if self.boss_timer % 10 == 0:
                    self.particles.emit(self.boss_pos[0], self.boss_pos[1], (100, 255, 100), 1, 2)
            
            if self.boss_timer % 140 == 0:
                self.boss_pos = [self.player_pos[0] + random.randint(-150, 150), 250]
                self.trigger_shake(15)
                for i in range(32):
                    ang = (math.pi*2 / 32) * i
                    self.bullets.append(BossProjectile(self.boss_pos[0], self.boss_pos[1], math.cos(ang)*9, math.sin(ang)*9, "orbit", PURE_WHITE))
            
            if self.boss_timer % 70 == 0:
                self.lasers.append(LaserBeam(self.boss_pos[0], self.boss_pos[1], math.pi/2, DEITY_GOLD, True))

    def update(self):
        if self.game_over: return

        # Ultimate Logic
        if self.is_ultimate_active:
            self.ultimate_timer -= 1
            if self.ultimate_timer <= 0:
                self.is_ultimate_active = False
        else:
            # Charge ultimate slowly over time, faster when not shooting
            self.ultimate_charge = min(self.ultimate_max, self.ultimate_charge + 1)

        # Player Movement
        if self.is_dashing:
            self.player_pos[0] += self.dash_direction[0] * 12
            self.player_pos[1] += self.dash_direction[1] * 12
            self.dash_timer -= 1
            self.particles.emit(self.player_pos[0], self.player_pos[1], AURA_CYAN, 2, 2)
            if self.dash_timer <= 0:
                self.is_dashing = False
        
        if self.dash_cooldown > 0: self.dash_cooldown -= 1
        if self.swing_timer > 0: self.swing_timer -= 1
        if self.shoot_timer > 0: self.shoot_timer -= 1
        
        self.player_rect.center = self.player_pos
        self.particles.update()
        self.update_boss_ai()

        # Damage Multiplier during Ultimate
        dmg_mult = 2.5 if self.is_ultimate_active else 1.0

        for l in self.lasers[:]:
            l.update(self.boss_pos, self.player_pos, self.is_ultimate_active)
            if l.check_collision(self.player_rect) and not self.is_dashing and not self.is_ultimate_active:
                self.player_hp -= 4
                self.trigger_shake(4)
            if l.timer > l.telegraph_time + l.active_time + 20:
                self.lasers.remove(l)

        for pb in self.player_bullets[:]:
            pb["pos"][0] += pb["vel"][0]
            pb["pos"][1] += pb["vel"][1]
            dist = math.hypot(pb["pos"][0] - self.boss_pos[0], pb["pos"][1] - self.boss_pos[1])
            if dist < 85: 
                if not self.is_invulnerable:
                    self.boss_hp -= (850 * dmg_mult)
                    self.ultimate_charge = min(self.ultimate_max, self.ultimate_charge + 5)
                    self.particles.emit(pb["pos"][0], pb["pos"][1], AURA_CYAN, 5, 3)
                self.player_bullets.remove(pb)
            elif pb["pos"][1] < -200 or pb["pos"][1] > HEIGHT + 200:
                self.player_bullets.remove(pb)

        if self.weapon == "BLADE" and self.swing_timer == 15: 
            dist = math.hypot(self.player_pos[0] - self.boss_pos[0], self.player_pos[1] - self.boss_pos[1])
            if dist < 230:
                if not self.is_invulnerable:
                    self.boss_hp -= (12000 * dmg_mult)
                    self.ultimate_charge = min(self.ultimate_max, self.ultimate_charge + 100)
                    self.trigger_shake(18)
                    self.particles.emit(self.boss_pos[0], self.boss_pos[1], DEITY_GOLD, 40, 12)

        for b in self.bullets[:]:
            b.update(self.player_pos, self.is_ultimate_active)
            if self.player_rect.collidepoint(b.pos):
                if not self.is_dashing and not self.is_ultimate_active:
                    self.player_hp -= 20
                    self.trigger_shake(8)
                    self.particles.emit(self.player_pos[0], self.player_pos[1], CRIMSON, 12, 6)
                    self.bullets.remove(b)
            elif b.pos[1] > HEIGHT + 150 or b.pos[1] < -600:
                self.bullets.remove(b)

        if self.flash_alpha > 0: self.flash_alpha -= 4
        if self.screen_shake > 0: self.screen_shake -= 1
        
        if self.player_hp <= 0: self.game_over = True
        if self.boss_hp <= 0: 
            self.boss_hp = 0
            self.game_over = True
            self.win = True

    def draw(self):
        ox = random.randint(-self.screen_shake, self.screen_shake)
        oy = random.randint(-self.screen_shake, self.screen_shake)
        
        # Desaturate background during time stop
        bg_color = (20, 20, 30) if self.is_ultimate_active else BG_DEPTH
        self.screen.fill(bg_color)
        
        for x in range(0, WIDTH, 100):
            pygame.draw.line(self.screen, (15, 15, 45), (x+ox, 0), (x+ox, HEIGHT))
        for y in range(0, HEIGHT, 100):
            pygame.draw.line(self.screen, (15, 15, 45), (0, y+oy), (WIDTH, y+oy))

        self.particles.draw(self.screen, ox, oy)

        for l in self.lasers:
            lx, ly = l.pos[0] + ox, l.pos[1] + oy
            ex = lx + math.cos(l.angle) * 2000
            ey = ly + math.sin(l.angle) * 2000
            l_col = l.color if not self.is_ultimate_active else (150, 150, 150)
            if l.timer < l.telegraph_time:
                pygame.draw.line(self.screen, l_col, (lx, ly), (ex, ey), max(1, int(l.width)))
            else:
                pygame.draw.line(self.screen, l_col, (lx, ly), (ex, ey), int(l.width))
                pygame.draw.line(self.screen, PURE_WHITE, (lx, ly), (ex, ey), int(l.width//2))

        # Draw Boss
        bx, by = self.boss_pos[0] + ox, self.boss_pos[1] + oy
        pulse = math.sin(self.boss_timer * 0.1) * 20
        aura_color = VOID_PURPLE if not self.is_invulnerable else (70, 70, 70)
        if self.is_ultimate_active: aura_color = (100, 100, 100)
        
        pygame.draw.circle(self.screen, aura_color, (int(bx), int(by)), int(110 + pulse), 5)
        pygame.draw.circle(self.screen, PURE_WHITE, (int(bx), int(by)), 65)
        pygame.draw.circle(self.screen, DEITY_GOLD, (int(bx), int(by)), 55, 12)
        
        for i in range(3):
            r_ang = self.boss_timer * 0.06 + (i * 2.1)
            rx = bx + math.cos(r_ang) * 130
            ry = by + math.sin(r_ang) * 130
            pygame.draw.circle(self.screen, DEITY_GOLD, (int(rx), int(ry)), 18)

        for b in self.bullets:
            b_col = b.color if not self.is_ultimate_active else (100, 100, 100)
            pygame.draw.circle(self.screen, b_col, (int(b.pos[0]+ox), int(b.pos[1]+oy)), 12)
            pygame.draw.circle(self.screen, PURE_WHITE, (int(b.pos[0]+ox), int(b.pos[1]+oy)), 5)
            
        for pb in self.player_bullets:
            pygame.draw.rect(self.screen, AURA_CYAN, (pb["pos"][0]-6+ox, pb["pos"][1]-6+oy, 12, 12))

        # Draw Player
        px, py = self.player_pos[0] + ox, self.player_pos[1] + oy
        p_color = AURA_CYAN
        if self.is_ultimate_active: p_color = ULTIMATE_COLOR
        elif self.is_dashing: p_color = PURE_WHITE
        
        # Player body
        pygame.draw.rect(self.screen, p_color, (px-10, py-10, 20, 20))
        if self.is_ultimate_active:
            # Ultimate aura glow
            pygame.draw.rect(self.screen, PURE_WHITE, (px-12, py-12, 24, 24), 2)

        if self.weapon == "BLADE" and self.swing_timer > 0:
            ang = -180 + (25 - self.swing_timer) * 16
            rad = math.radians(ang)
            wx = px + math.cos(rad) * 160
            wy = py + math.sin(rad) * 160
            pygame.draw.line(self.screen, DEITY_GOLD, (px, py), (wx, wy), 10)

        # --- UI ELEMENTS ---
        # Boss health
        pygame.draw.rect(self.screen, DARK_GRAY, (200, 30, 800, 25))
        bh_w = (self.boss_hp / self.boss_max_hp) * 800
        pygame.draw.rect(self.screen, CRIMSON, (200, 30, bh_w, 25))
        pygame.draw.rect(self.screen, DEITY_GOLD, (200, 30, 800, 25), 3)
        
        # Player health
        pygame.draw.rect(self.screen, DARK_GRAY, (50, HEIGHT-40, 300, 15))
        ph_w = (self.player_hp / self.player_max_hp) * 300
        pygame.draw.rect(self.screen, (0, 255, 100), (50, HEIGHT-40, ph_w, 15))

        # Ultimate bar
        pygame.draw.rect(self.screen, DARK_GRAY, (50, HEIGHT-65, 300, 15))
        ult_w = (self.ultimate_charge / self.ultimate_max) * 300
        pygame.draw.rect(self.screen, ULTIMATE_COLOR, (50, HEIGHT-65, ult_w, 15))
        if self.ultimate_charge >= self.ultimate_max:
            pygame.draw.rect(self.screen, PURE_WHITE, (50, HEIGHT-65, 300, 15), 2)
            self.screen.blit(self.ui_font.render("ULTIMATE READY [Q]", True, PURE_WHITE), (50, HEIGHT-95))
        
        # Phase info
        phases = ["ARRIVAL", "THE DIVINE RADIANCE", "THE STELLAR GATE", "MIRRORED REALITY", "COSMIC COLLAPSE"]
        phase_txt = self.title_font.render(phases[self.boss_phase], True, PURE_WHITE)
        self.screen.blit(phase_txt, (WIDTH//2 - phase_txt.get_width()//2, 70))
        
        info = f"WEAPON: {self.weapon} [1/2] | DASH: {'READY' if self.dash_cooldown == 0 else '...'} [SPACE]"
        self.screen.blit(self.ui_font.render(info, True, PURE_WHITE), (50, HEIGHT-125))

        if self.flash_alpha > 0:
            f = pygame.Surface((WIDTH, HEIGHT)); f.set_alpha(self.flash_alpha); f.fill(PURE_WHITE)
            self.screen.blit(f, (0,0))

        if self.game_over:
            msg = "DIVINITY CONQUERED" if self.win else "YOU PERISHED"
            end_txt = self.title_font.render(msg, True, PURE_WHITE)
            self.screen.blit(end_txt, (WIDTH//2 - end_txt.get_width()//2, HEIGHT//2))
            self.screen.blit(self.ui_font.render("PRESS R TO RESTART", True, PURE_WHITE), (WIDTH//2 - 100, HEIGHT//2 + 80))

    def run(self):
        while True:
            self.handle_input()
            self.update()
            self.draw()
            pygame.display.flip()
            self.clock.tick(FPS)

if __name__ == "__main__":
    GameEngine().run()
